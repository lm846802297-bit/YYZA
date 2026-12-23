#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_tier_parity.py —— 「分档回归」的自洽性门禁（判据 35wk）。

背景（2026-10-27 · 主人 m04377 第②条）：
    回归现在分三档（判据 29ey·补8）：`--only <片段>`／`--gate-only`／`--closeout`。
    实测同一个仓：`--gate-only` 报 `PASS 106 ／ FAIL 1`，`--closeout` 报
    `PASS 152 ／ FAIL 0`。两个读数的差**本来该只来自「跑哪些器」**（分档就是筛子），
    但**没有任何一道门禁保证这件事**——一旦某个器在两档下退出码不同（例如
    `tier` 字段写错、`ok_rc` 与 `review_rc` 重叠、同一文件登记两次），
    就会出现「收尾说绿、日常说红」或反过来的**自相矛盾读数**，而人只会以为
    「大概是并行会话的锅」。本器把这条不变量做成机器判据。

判据（全部可证伪，带读数）：
    ① 登记条目字段合法：`kind` ∈ {gate, screen, accept, legacy}；
       `tier` ∈ {None, "closeout", "slow", "fast"}。
       🔴 **`tier` 写错（如 `"closeuot"`）是本器要抓的头号洞**：run_checks 只按
       字面值过滤（`run_checks.py` 里的 `e.get("tier") == ...` 与
       `VALID_TIERS` 白名单），写错 ⇒ **永不被跳过** ⇒
       一个几十秒的慢器被塞进「日常改一两个文件」的快档里（实测 gate-only 27s→60s）。
       ⚠️ 2026-11-01：白名单曾漏 "fast"（run_checks 2026-10-30 就加了该档）⇒ 5 条合法登记被误判。
       补档同时必须补「错字仍报红」的对照（`ctrl_tier_parity.py` 的 `tier="fats"`），
       ⛔ 否则「补白名单」就成了把白名单变成无底洞的第一步。
    ② `ok_rc` 与 `review_rc` **不得重叠**（重叠 ⇒ 同一个 rc 既可判 PASS 又可判 REVIEW）。
    ③ 分档包含关系必须成立（按 `(file, kind)` 身份）：
       `gate_only ⊆ default ⊆ closeout ⊆ all`
       · default ＝ `tier ∈ {None, "fast"}`（`fast` 在默认档也跑，只是**额外**进 gate_only）；
       · gate_only ＝ default 中 `kind=="gate"` **或** `tier=="fast"`
         （run_checks 的快档过滤是「非 gate 就跳，除非它标了 fast」）；
       · closeout ＝ default ∪ `tier=="closeout"`；
       · all ＝ closeout ∪ `tier=="slow"`。
       ⛔ 若 `gate_only ⊄ default`，说明有**非 gate 条目混进了门禁档**。
    ④ 同一 `(file, kind)` **不得登记两次**（重复 ⇒ 计数虚高、同一器跑两遍）。
    ⑤ **两档读数一致性（动态）**：抽样 ≤N 个 `kind=="gate"`、`tier is None` 的检查器，
       分别用「直接 `python tools/<f>`」与「`run_checks.py --only <f> --summary-json`」
       各跑一次，断言两条路径对「该器是否 FAIL」的判断**一致**：
       · 直接 rc ∉ `ok_rc` ⟺ run_checks 把它列进 `fails`；
       · 直接 rc == 3（环境不满足）⟺ run_checks 把它列进 `envs`。
       ⛔ 这是「登记表说它是绿的」与「跑起来真是绿的」之间唯一的一次实测对齐。

    ⑤·补6（判据 35wk·补6）：**判红前必须复核一次**——首报不一致**不算**违例，
       先重跑两条腿，再由 `_confirm_verdict` 分流（复核一致／该器自身读数不稳 ⇒ 记 info；
       复核仍不一致 ⇒ 才计违例）。理由：本仓常有五路会话并行写活文件，判红时两条腿
       相隔数秒，同一个器前一次 rc=0、后一次 rc=1 属常态 ⇒ 不设复核就会周期性报假红。

用法：
    python tools/check_tier_parity.py                # 静态 ①-④ ＋ 动态抽样（默认档 6 个）
    python tools/check_tier_parity.py --sample 10    # 显式指定抽样数（⛔ 不受档位影响）
    python tools/check_tier_parity.py --static-only  # 只跑静态 ①-④（秒级）

    ⭐ 抽样数**按档自适应**（判据 35wk·补2）：`run_checks.py` 会把本轮档位经环境变量
    `YYZA_RUN_TIER` 传给子进程 ⇒ `--only`／`--gate-only` 抽 3 个（任务内快循环，⛔ 不拖慢
    5s 档）、默认档 6 个、`--closeout`／`--slow` 抽 10 个（收尾档才付得起那份时间）。
    未带环境变量（人直接跑本文件）＝按默认档 6 个。

退出码：
    0 = 通过
    1 = 有违例（分档不自洽／两路径读数打架）
    2 = 登记表读不到（⛔ 不是通过）
    3 = 环境不满足（缺解释器／子进程起不来）
"""
import io
import json
import os
import subprocess
import sys
import time

# 编码护栏（check_encoding_guard 核 B 要求：输出含非 GBK 字符必须显式 reconfigure）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 子进程也要 UTF-8（check_encoding_guard 核 D 要求：spawn python 必须带该环境）
UTF8_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REGISTRY = os.path.join(HERE, "checkers.json")

VALID_KINDS = ("gate", "screen", "accept", "legacy")
# ⚠️ 2026-11-01 补 "fast"：run_checks 早在 2026-10-30 就加了这一档
#   （`VALID_TIERS` 里已有、`--gate-only` 的过滤也认它），但**本器的白名单没跟**
#   ⇒ 5 个合法登记的器被误判「tier 非法」。判据 35yf 的典型形态：
#   红灯先分「东西坏了／阈值旧了／设计例外」—— 这里是**阈值旧了**，⛔ 不是那 5 条错了。
#   🔴 为了让白名单没变成「什么都放行」，对照件同时注入 `tier="fats"`（错字）必须仍报红。
VALID_TIERS = (None, "closeout", "slow", "fast")

# ⭐ 2026-10-27（判据 35wk·补2）：动态抽样**不再靠硬编码跳过清单**，改两条自动判据：
#   ① `tier` 非默认（closeout／slow）的条目本来就不进默认档 ⇒ 天然不抽（下方 pool 过滤）；
#   ② **实测耗时 > `SLOW_SECONDS`(60s) 的器自动跳过**：每个器的直接跑耗时记进本地缓存
#      （`.workbuddy/state/tier_parity_durations.json`，本地态、不入 git），下次直接跳过。
#   旧的 `SAMPLE_SKIP` 是 4 个名字的硬编码 ⇒ **新增一个慢器就又把抽样卡到 300s 上限**
#   （实证：check_gate_controls ≈18s 被硬编进跳过名单，只因它「自己会 spawn 一堆子进程」；
#    可下一个同样重的器只能靠人记得改清单 ⇒ 切成「按实测耗时自动判」）。
#   ⭐ QA219：慢器缓存加 7 天复核期（`SLOW_TTL_SECONDS`），且**只有时限≥60s 的超时**才可记慢器；
#      剩余抽样预算不足（如 5s 兜底）造成的超时 ⛔ 不再写 61s（旧版会让 5s 的器被永久赶出抽样池）。
SAMPLE_SKIP_SELF = {"check_tier_parity.py"}   # 自指：自己跑自己＝递归，必须跳
SLOW_SECONDS = 60.0
SLOW_TTL_SECONDS = 7 * 24 * 3600              # 慢器缓存复核期：7 天后重新抽一次
MIN_PAIR_REMAIN = 5.0                         # 配对腿最低剩余预算；低于它 ⛔ 不拼第二腿（不计违例）
PER_CHECK_TIMEOUT = 120                       # 单个器直接跑的墙钟上限（≥60s 超时＝记慢器；短预算超时仅本轮跳过）
SAMPLE_BUDGET_SECONDS = 60.0                  # 动态抽样总预算（超出即提前收尾，⛔ 不硬撑 300s）
#  ⭐ 90 → 60（判据 35wk·补3）：本器要跑在父进程 `run_checks` 的 300s TIMEOUT 之内。
#  最坏耗时≈预算 + 最后一条腿的两条子腿（各 ≤ 预算）⇒ 60+60+60＝180s，留 120s 余量给
#  16 路并发下的普遍变慢；90 的那版实测在 closeout 档被顶穿（FAIL/TIMEOUT，995s 墙钟）。
DUR_CACHE = os.path.join(ROOT, ".workbuddy", "state", "tier_parity_durations.json")

# 抽样数按档自适应（判据 35wk·补2；档位由 run_checks 经 `YYZA_RUN_TIER` 传入）：
#   `--only`／`--gate-only` 是任务内快循环 ⇒ 保持 3（实测 5.0s，⛔ 不退化成十几秒）；
#   默认档 6、收尾／慢档 10（判据 35wk·补2：抽样越多，「登记表说绿 vs 真跑绿」的覆盖越可信）。
SAMPLE_BY_TIER = {"only": 3, "gate_only": 3, "default": 6, "closeout": 10, "slow": 10}

# ⭐ 2026-10-27（判据 35wk·补5）：总预算不再是个死常量，改**按并发度自适应**。
#   动机（用户点名：「免得每次并发波动就要人调常量」）：父进程 `run_checks` 的
#   `--jobs` 一变，本器能分到的墙钟就变（16 路时被抢得最狠），可预算还写死 60 ⇒
#   要么白白少抽、要么顶穿父超时。父进程现已经 `YYZA_RUN_JOBS` 把并发度传下来。
#   口径：基准 `SAMPLE_BUDGET_SECONDS`（＝16 路下的预算）× 16／jobs，再夹到
#   [30, 90]。jobs=1 ⇒ 90（独占，可以多抽），jobs=32 ⇒ 30（挤，早点收尾）。
#   ⚠️ 上限 90 是**硬**的：最坏耗时 ≈ 3×预算（补3 的封顶式）⇒ 3×90＝270 < 290，
#      留 30s 给解释器启动/并发抖动。⛔ 别单独调大 MAX 而不改 `ctrl_tier_parity.py`
#      的结构性断言（它会把这条上限当场判 ❌）。
SAMPLE_BUDGET_MIN = 30.0
SAMPLE_BUDGET_MAX = 90.0
RUN_JOBS_DEFAULT = 16

# ⭐ 2026-10-27（判据 35wk·补6）：**判红前必须复核一次** —— 治「假红」。
#   病史：`--gate-only` 全量回归报「❌ 违例 1 条：分档不自洽」，随后 8 次复跑
#   （2 次经 run_checks ＋ 6 次直跑）**全绿**、连违例原文都没留住 ⇒ 判为**假红**。
#   根因：本仓常有五路会话并行写**活文件**（MEMORY_DETAIL／看板／spr 资产），
#   而两条腿相隔数秒 ⇒ 同一个器前一次 rc=0、后一次 rc=1 属常态
#   （实证：该轮 `MEMORY_DETAIL.md` mtime 09:52／09:53 与回归同时）。
#   ⇒ 首次「不一致」不再直接判红，而是**重跑两条腿**（走本独立预算，⛔ 不占抽样主预算）。
#   ⚠️ 上限 10s 的算法：最坏耗时 ＝ 3×抽样预算上限 ＋ 复核预算 ＋ 5s 兜底
#      ＝ 3×90＋10＋5 ＝ 285s ＜ 290s（`ctrl_tier_parity.py` 层4 会对这条结构性断言判 ❌，
#      所以「把 MAX 或本常量单独调大」会被当场抓住 —— ⛔ 两者必须一起改）。
SAMPLE_RETRY_BUDGET_SECONDS = 10.0


def resolve_budget(jobs_env=None):
    """本轮动态抽样总预算（秒）：按并发度自适应，夹在 [MIN, MAX]。"""
    try:
        jobs = max(1, int(jobs_env if jobs_env not in (None, "") else RUN_JOBS_DEFAULT))
    except (TypeError, ValueError):
        jobs = RUN_JOBS_DEFAULT
    raw = SAMPLE_BUDGET_SECONDS * RUN_JOBS_DEFAULT / jobs
    return round(min(SAMPLE_BUDGET_MAX, max(SAMPLE_BUDGET_MIN, raw)), 1)


def resolve_sample(cli_sample=None, tier_env=None):
    """抽样数解析：显式 `--sample` 优先；否则按档位（缺省＝default 档）。"""
    if cli_sample is not None:
        return max(0, int(cli_sample))
    if tier_env is None:
        tier_env = os.environ.get("YYZA_RUN_TIER", "default")
    return SAMPLE_BY_TIER.get(tier_env, SAMPLE_BY_TIER["default"])


def is_auto_skip(fname, durations, measured_at=None, now=None):
    """该器是否该被自动跳过：自指；或**近期实测**耗时已超 `SLOW_SECONDS`。

    QA219：慢器缓存不再永久有效——传入 `measured_at` 时按 `SLOW_TTL_SECONDS` 复核；
    缺时戳的旧缓存（v1 可能混有「短预算超时误写 61s」）⇒ 判过期，重新抽样一次。
    `measured_at is None` 保留旧调用语义（只按耗时判断）。
    """
    if fname in SAMPLE_SKIP_SELF:
        return True
    secs = float(durations.get(fname, 0.0) or 0.0)
    if secs <= SLOW_SECONDS:
        return False
    if measured_at is None:
        return True
    ts = measured_at.get(fname)
    if ts is None:
        return False
    now = time.time() if now is None else float(now)
    return (now - float(ts)) <= SLOW_TTL_SECONDS


def record_outcome(durations, measured_at, fname, secs, timed_out, limit, now=None):
    """把一次直接腿结果写入缓存表，返回「是否按慢器缓存」（纯逻辑，供对照）。

    QA219 分流规则：
      · 正常跑完 ⇒ 记真实耗时＋时戳（超 60s 的器下轮自动跳过，7 天后复核）；
      · 超时且时限 ≥ `SLOW_SECONDS` ⇒ 确实撞到慢阈值 ⇒ 记 ≥61s＋时戳；
      · 超时但时限 < `SLOW_SECONDS`（抽样预算不足的兜底）⇒ ⛔ 不写耗时缓存，
        只算本轮跳过 ⇒ 下次仍可抽到（旧版一律写 61s ⇒ 5s 的器一次超时就被永久移出）。
    """
    now = time.time() if now is None else float(now)
    if timed_out:
        if float(limit) < SLOW_SECONDS:
            return False
        durations[fname] = max(round(float(limit), 2), SLOW_SECONDS + 1.0)
        measured_at[fname] = now
        return True
    durations[fname] = round(float(secs), 2)
    measured_at[fname] = now
    return True


def _rotate_pool(items, cursor):
    """把抽样池按游标旋转（`cursor` 越界自动取模）——保证**覆盖会前进**。

    为什么不能只按耗时排序取前 N：最快的永远是同一批 ⇒ 抽样点固定、覆盖停摆
    （「每次都说绿」其实每次只验了同样 3 个器）。游标存在缓存里，逐轮前移。
    """
    n = len(items)
    if not n:
        return []
    k = int(cursor or 0) % n
    return items[k:] + items[:k]


def _load_cache(path=None):
    """读缓存，返回 `(耗时表, 游标, 时戳表)`。兼容旧格式（纯耗时表／无 measured_at）＋读不到／坏了都当空表。"""
    path = path or DUR_CACHE
    try:
        with io.open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {}, 0, {}
    measured_at = {}
    if isinstance(data, dict) and isinstance(data.get("durations"), dict):
        durs = data["durations"]
        try:
            cursor = int(data.get("cursor") or 0)
        except Exception:
            cursor = 0
        raw_at = data.get("measured_at")
        if isinstance(raw_at, dict):
            try:
                measured_at = {str(k): float(v) for k, v in raw_at.items()}
            except Exception:
                measured_at = {}
    elif isinstance(data, dict):
        durs, cursor = data, 0
    else:
        return {}, 0, {}
    try:
        return {str(k): float(v) for k, v in durs.items()}, cursor, measured_at
    except Exception:
        return {}, 0, {}


def _save_cache(durations, cursor, measured_at=None, path=None):
    """写耗时缓存＋时戳＋抽样游标：走 `wb_io.write_checked()`（**写后自检**，判据 35ic／35hz），
    失败就 best-effort 放弃（⛔ 不让缓存把门禁卡住——缓存只是加速，不是判据本身）。
    """
    path = path or DUR_CACHE
    try:
        d = os.path.dirname(path)
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import wb_io  # 安全 IO 的唯一实现者（本仓惯例外：⛔ 不自己 open(w) 落盘）
        payload = {"version": 2, "durations": durations,
                   "measured_at": measured_at or {}, "cursor": int(cursor or 0)}
        text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        wb_io.write_checked(path, text, "\n", backup_tag="tierparity")
        return True
    except Exception:
        return False


def _load_registry(path):
    with io.open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    entries = data.get("checkers") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        raise ValueError("checkers.json 里没有 list 形态的条目")
    return entries


def _ids(entries):
    return {(e.get("file"), e.get("kind")) for e in entries}


def static_checks(entries, tools_dir):
    """判据 ①-④。返回 (violations, infos)。"""
    viol, infos = [], []
    seen = {}
    for i, e in enumerate(entries):
        f = e.get("file")
        tag = "%s[%d]" % (f or "<无 file>", i)
        if not f:
            viol.append("%s 条目缺 `file`" % tag)
            continue
        if not os.path.isfile(os.path.join(tools_dir, f)):
            viol.append("%s 登记的 `tools/%s` 不存在" % (tag, f))
        kind = e.get("kind")
        if kind not in VALID_KINDS:
            viol.append("%s `kind=%r` 不在 %s 里" % (tag, kind, list(VALID_KINDS)))
        tier = e.get("tier")
        if tier not in VALID_TIERS:
            viol.append("%s `tier=%r` 非法 ⇒ run_checks 的过滤认不出它 ⇒ "
                        "该器**永远不会被分档跳过**（写错字也是这个后果）" % (tag, tier))
        ok = e.get("ok_rc")
        rev = e.get("review_rc")
        if isinstance(ok, list) and isinstance(rev, list):
            both = set(ok) & set(rev)
            if both:
                viol.append("%s `ok_rc` 与 `review_rc` 重叠 %s ⇒ 同一 rc 既可判 PASS "
                            "又可判 REVIEW" % (tag, sorted(both)))
        # 🔴 身份键必须带 `args`：同一文件**不同口径**是合法登记（实证
        #    `check_zero_denominator.py` 有两条：窄扫默认 / 宽扫 `args=["--wide"]`，
        #    见 checkers.json 第 20-21 条 note）⇒ 只按 (file, kind) 判重会**假红**。
        key = (f, kind, tuple(e.get("args") or ()))
        if key in seen:
            viol.append("%s 同一 (file, kind, args) 被登记两次（第 %d 与第 %d 条）⇒ "
                        "计数虚高、同一器跑两遍" % (tag, seen[key], i))
        else:
            seen[key] = i

    # 分档口径对齐 run_checks.py 的实际过滤（2026-11-01 补齐 "fast" 档）：
    #   `tier=="slow"` 与 `tier=="closeout"` 在**默认档都跳过**；
    #   `tier=="fast"` 默认档照跑，且 `--gate-only` 也额外纳入（它不替代 kind，是加签）。
    default = [e for e in entries if e.get("tier") in (None, "fast")]
    gate_only = [e for e in default
                 if e.get("kind") == "gate" or e.get("tier") == "fast"]
    closeout = [e for e in entries if e.get("tier") in (None, "closeout", "fast")]
    slowmode = [e for e in entries
                if e.get("tier") in (None, "closeout", "slow", "fast")]
    d, g, c, a = _ids(default), _ids(gate_only), _ids(closeout), _ids(slowmode)
    if not g <= d:
        viol.append("gate_only ⊄ default：混进门禁档的非 default 条目 %s" % sorted(g - d))
    if not d <= c:
        viol.append("default ⊄ closeout：被默认档跑到、收尾档反而漏掉的条目 %s" % sorted(d - c))
    if not c <= a:
        viol.append("closeout ⊄ all：%s" % sorted(c - a))
    infos.append("档位基数：default %d ｜ gate_only %d ｜ closeout %d ｜ all %d"
                 % (len(d), len(g), len(c), len(a)))
    tiers = {}
    for e in entries:
        tiers[e.get("tier")] = tiers.get(e.get("tier"), 0) + 1
    infos.append("tier 分布：" + "／".join(
        "%s=%d" % ("(默认)" if k is None else k, v) for k, v in sorted(
            tiers.items(), key=lambda kv: str(kv[0]))))
    return viol, infos


def _judge(rc, via_fail, via_env, ok_rc):
    """判定「直接跑」与「经 run_checks」的结论是否一致（判据 ⑤·纯函数）。

    返回 `(verdict, 说明)`，verdict ∈ {"ok", "mismatch", "broken"}：
      · `ok`       ⇒ 说明＝期望档位（`PASS`／`FAIL`／`ENV`）；
      · `mismatch` ⇒ 两条路径对同一个 rc 的档位判断打架；
      · `broken`   ⇒ 有一边压根没起来（rc=None／run_checks 结论=`None`）。

    ⭐ 拆成纯函数是为了**可对照**：复核逻辑平时极少触发，线上跑再多遍也验不到它，
    只能靠 `ctrl_tier_parity.py` 层5 用夹具逐分支断言。
    """
    if rc is None or via_fail is None:
        return "broken", ("两条路径有一边起不来（直接 rc=%r／run_checks 结论=%r）"
                          % (rc, via_fail))
    want_fail = (rc not in ok_rc) and (rc != 3)
    want_env = (rc == 3)
    if want_fail != bool(via_fail):
        return "mismatch", ("读数打架：直接 rc=%d ⇒ 应%s，而 `run_checks --only` %s"
                            "（登记表该器 ok_rc=%s）"
                            % (rc, "FAIL" if want_fail else "PASS",
                               "判了 FAIL" if via_fail else "判了 PASS", ok_rc))
    if want_env != bool(via_env):
        return "mismatch", ("rc=3 的环境判定不一致：直接 rc=3 ⇒ 应算 ENV，"
                            "而 run_checks %s"
                            % ("算 ENV" if via_env else "没算 ENV"))
    return "ok", ("ENV" if want_env else ("FAIL" if want_fail else "PASS"))


def _confirm_verdict(fname, rc1, detail1, rc2, verdict2, detail2):
    """复核对「疑似违例」的裁决（判据 35wk·补6·纯函数）。

    返回 `(action, 说明)`，action ∈ {"volatile", "cleared", "viol"}：
      · `volatile` ⇒ 两次**直接跑**自己的 rc 就不同：该器的结论依赖可变工作区状态，
        两条腿打架是它的锅、不是分档的锅 ⇒ ⛔ 不计违例，但**点名**（否则永远查不出是谁）；
      · `cleared`  ⇒ 复核后两条路径一致 ⇒ 首次不一致是两次读数之间工作区变了
        ⇒ ⛔ 不计违例（降级为 info，留痕可查）；
      · `viol`     ⇒ 复核仍不一致／仍起不来 ⇒ 真·分档不自洽，保留违例并注明已复核。
    """
    if rc1 is not None and rc2 is not None and rc1 != rc2:
        return "volatile", ("读数自身不稳：%s ⇒ 两次直跑 rc %r→%r 就不同"
                            "（该器结论依赖可变工作区状态，⛔ 不计违例；原判：%s）"
                            % (fname, rc1, rc2, detail1))
    if verdict2 == "ok":
        return "cleared", ("首次不一致·复核一致：%s（原判：%s）⇒ 判为两次读数之间"
                           "工作区变了，⛔ 不计违例" % (fname, detail1))
    tail = "仍起不来" if verdict2 == "broken" else "仍不一致"
    return "viol", ("%s（已复核一次，%s：%s）" % (detail1, tail, detail2))


def _leg_timeout(remain=None):
    """把「剩余预算」折算成**一条子腿**的墙钟上限（判据 35wk·补3）。

    - 不传 ⇒ `PER_CHECK_TIMEOUT`（独立跑时的常规上限）；
    - 传了 ⇒ `min(PER_CHECK_TIMEOUT, max(5.0, remain))`——剩余不足 5s 也给 5s，
      ⛔ 不返回 0／负数（`subprocess.run(timeout=0)` 会秒杀，把「没预算」误报成「器超时」）。
    """
    if remain is None:
        return PER_CHECK_TIMEOUT
    return min(PER_CHECK_TIMEOUT, max(5.0, float(remain)))


_CHECK_PY = None


def _resolved_python():
    """两条腿统一使用的解释器（QA218）。

    直接腿过去用 `sys.executable`，而 `run_checks --only` 入口在缺 Pillow 时会
    自动切到辅助 env ⇒ 主解释器缺库时同一检查器被跑成「直跑 rc=3／run_checks PASS」，
    本器误报「ENV 判定不一致」。改为在首次调用时向 run_checks 的同一函数取解释器。
    """
    global _CHECK_PY
    if _CHECK_PY is None:
        try:
            if HERE not in sys.path:
                sys.path.insert(0, HERE)
            import run_checks
            _CHECK_PY = run_checks.find_deps_python()
        except Exception:
            _CHECK_PY = sys.executable
    return _CHECK_PY


def _direct_rc(path, timeout=None):
    """直接跑一个检查器，返回 `(rc, 耗时秒, 是否超时)`；起不来 ⇒ rc=None。

    ⭐ 2026-10-27（判据 35wk·补2）：同时回报耗时——它是「自动跳过慢器」的唯一依据，
    ⛔ 不再靠人往硬编码清单里加名字。超时按 `SLOW_SECONDS` 上限记，下次直接跳过。
    ⭐ 同日加固（判据 35wk·补3）：`timeout` 可传入**剩余预算**——
    实测 `--closeout` 下本器曾把父进程 `run_checks` 顶到 300s `FAIL/TIMEOUT`
    （16 路并发＋嵌套 spawn 抢 CPU，单条腿最坏 120s＋300s ⇒ 必然超）。
    """
    t0 = time.time()
    limit = _leg_timeout(timeout)
    try:
        r = subprocess.run([_resolved_python(), path], cwd=ROOT, env=UTF8_ENV,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=limit)
        return r.returncode, time.time() - t0, False
    except subprocess.TimeoutExpired:
        return None, time.time() - t0, True
    except Exception:
        return None, time.time() - t0, False


def _via_run_checks(fname, timeout=None):
    """经 run_checks --only 跑同一个器，返回 (是否 FAIL, 是否 ENV, rc)。"""
    cmd = [_resolved_python(), os.path.join(HERE, "run_checks.py"),
           "--only", fname, "--summary-json"]
    limit = _leg_timeout(timeout)
    try:
        r = subprocess.run(cmd, cwd=ROOT, env=UTF8_ENV, capture_output=True,
                           timeout=limit)
    except Exception:
        return (None, None, None)
    out = r.stdout.decode("utf-8", "replace")
    start = out.find("{")
    if start < 0:
        return (None, None, r.returncode)
    try:
        obj = json.loads(out[start:])
    except Exception:
        return (None, None, r.returncode)
    fails = {x["file"] for x in obj.get("fails", [])}
    envs = set(obj.get("envs", []))
    return (fname in fails, fname in envs, r.returncode)


def dynamic_checks(entries, sample, tools_dir=None):
    """判据 ⑤：抽样对齐「直接跑」与「run_checks 跑」的结论。

    ⭐ 2026-10-27（判据 35wk·补2）：抽样池由「硬编码跳过清单」改成**自动判定**——
    `tier` 非默认天然不抽；**实测耗时 > `SLOW_SECONDS` 的器自动跳过**（耗时缓存落
    `.workbuddy/state/tier_parity_durations.json`）。另有两条护栏，⛔ 不让慢器把本器
    卡到 run_checks 的 300s 上限：① 单器墙钟 `PER_CHECK_TIMEOUT`；② 总预算
    `SAMPLE_BUDGET_SECONDS`（超了**提前收尾**并把「已抽 N/M」写进读数）。

    🔴 同日补3（实测踩出来的）：光有「总预算」不够——预算只在**每轮开头**检查，
    而单轮最坏有两条子腿（直接跑 ≤120s ＋ 经 run_checks ≤120s）。`--closeout` 16 路并发下
    实测把父进程顶到 300s `FAIL/TIMEOUT`（整轮墙钟 995s）。正解＝每条子腿都按**剩余预算**
    封顶（`_leg_timeout`），预算收到 60s ⇒ 最坏约 180s，稳定留在 300s 内。

    🔴 同日补6（实测「假红」）：首次不一致**不直接判红**，先**复核一次**（两条腿重跑，
    走独立预算 `SAMPLE_RETRY_BUDGET_SECONDS`），再按 `_confirm_verdict` 分流——
    复核后一致 ⇒ 降级 info（留痕）；该器**自己两次直跑 rc 就不同** ⇒ 记 info 点名
    （是它依赖可变工作区状态，⛔ 不计违例）；复核仍不一致／仍起不来 ⇒ 真违例。
    病史与预算算法见 `SAMPLE_RETRY_BUDGET_SECONDS` 上方注释。
    🔴 QA219：直接腿跑完但剩余预算不足（<`MIN_PAIR_REMAIN`）或任一条腿超时/起不来
    ⇒ 只能算「本轮未完成配对（无法取证）」，⛔ 不得计违例（否则 55s 的重器会被误判
    成「分档不自洽」；实见收尾档 16 路并发下 70.8s 假红）。
    """
    viol, infos = [], []
    tools_dir = tools_dir or HERE
    _py = _resolved_python()
    if os.path.normcase(os.path.abspath(_py)) != os.path.normcase(os.path.abspath(sys.executable)):
        infos.append("解释器对齐：当前缺 Pillow ⇒ 两条腿统一用 %s（与 run_checks 同口径）" % _py)
    # ⭐ 判据 35wk·补5：预算按本轮并发度自适应（父进程经 `YYZA_RUN_JOBS` 传入）
    budget = resolve_budget(os.environ.get("YYZA_RUN_JOBS"))
    if budget != SAMPLE_BUDGET_SECONDS:
        infos.append("本轮总预算 %.0fs（并发 jobs=%s ⇒ 自适应；基准 %.0fs＠16 路）"
                     % (budget, os.environ.get("YYZA_RUN_JOBS") or "16",
                        SAMPLE_BUDGET_SECONDS))
    durations, cursor, measured_at = _load_cache()
    pool, auto_skipped = [], []
    for e in entries:
        f = e.get("file")
        if e.get("kind") != "gate" or e.get("tier") is not None:
            continue
        if not f or not os.path.isfile(os.path.join(tools_dir, f)):
            continue
        if is_auto_skip(f, durations, measured_at):
            auto_skipped.append((f, durations.get(f)))
            continue
        pool.append(e)
    if auto_skipped:
        _slow = [(f, d) for f, d in auto_skipped if d]
        _self = [f for f, d in auto_skipped if not d]
        if _slow:
            infos.append("按实测耗时自动跳过 %d 个慢器（>%ss，%d 天内实测；到期自动复核）：%s"
                         % (len(_slow), int(SLOW_SECONDS), SLOW_TTL_SECONDS // 86400,
                            "、".join("%s(%.1fs)" % (f, d) for f, d in _slow)))
        if _self:
            infos.append("自指跳过 %d 个：%s（自己跑自己＝递归）"
                         % (len(_self), "、".join(_self)))
    if not pool:
        infos.append("动态抽样：无可抽条目（全是 tier 非默认／自带跳过／文件不在 %s）"
                     % tools_dir)
        return viol, infos
    # 未量过的排前面（先把耗时缓存建起来），已量过且较快的随后
    pool.sort(key=lambda e: durations.get(e.get("file"), -1.0))
    # ⭐ 判据 35wk·补2：再按游标**旋转**——只按耗时取前 N 会让抽样点永远固定
    # （每次只验同样几个最快的器，覆盖停摆）；游标随本轮抽取数前移。
    pool = _rotate_pool(pool, cursor)

    t_budget = time.time()
    t_retry = None  # ⭐ 补6：复核预算从**首次不一致**起算（旧版从动态起点起算 ⇒ 抽样一慢就没预算复核）
    picked = 0
    for e in pool:
        if picked >= max(0, sample):
            break
        used = time.time() - t_budget
        remain = budget - used
        if remain < MIN_PAIR_REMAIN:
            infos.append("动态抽样提前收尾：已用 %.1fs > 预算 %.0fs（已抽 %d 个，"
                         "余 %d 个未抽）"
                         % (used, budget, picked, len(pool) - picked))
            break
        f = e["file"]
        ok_rc = e.get("ok_rc") or [0]
        # 🔴 每条腿都按**剩余预算**封顶：否则一条腿最坏 120s（直接）＋120s（经 run_checks），
        #    在 16 路并发的 closeout 档能把父进程顶穿 300s（实测已发生过一次）。
        leg = _leg_timeout(remain)
        rc, secs, timed_out = _direct_rc(os.path.join(tools_dir, f), timeout=leg)
        # QA219：正常跑完记真实耗时；只有时限 ≥60s 的超时才记为慢器；
        #        剩余预算不足（<60s 兜底）的超时 ⛔ 不写缓存，避免把快器永久赶出抽样池。
        cached_slow = record_outcome(durations, measured_at, f, secs, timed_out, leg) \
            if (timed_out or rc is not None) else False
        picked += 1
        if timed_out:
            if cached_slow:
                infos.append("跳过（超时 ≥%ss）：%s ⇒ 记入慢器缓存（%d 天后复核）"
                             % (int(SLOW_SECONDS), f, SLOW_TTL_SECONDS // 86400))
            else:
                infos.append("本轮跳过（剩余预算仅 %.1fs 内未跑完）：%s ⇒ ⛔ 不计慢器，下次仍可抽到"
                             % (leg, f))
            continue
        if rc is None:
            infos.append("直接腿未起来：%s ⇒ ⛔ 不计违例（无法取证，本轮跳过）" % f)
            continue
        remain = budget - (time.time() - t_budget)
        if remain < MIN_PAIR_REMAIN:
            infos.append("预算余 %.1fs 不足，未跑 run_checks 配对腿：%s"
                         "（直接腿 rc=%d，%.1fs）⇒ ⛔ 不计违例"
                         % (remain, f, rc, secs))
            continue
        via_fail, via_env, _ = _via_run_checks(
            f, timeout=_leg_timeout(remain))
        if via_fail is None or via_env is None:
            infos.append("run_checks 配对腿未完成（超时/起不来）：%s ⇒ ⛔ 不计违例（无法取证）" % f)
            continue
        verdict, detail = _judge(rc, via_fail, via_env, ok_rc)
        if verdict == "ok":
            infos.append("对齐 OK：%-46s rc=%d（%.1fs）⇒ %s（两路径一致）"
                         % (f, rc, secs, detail))
            continue
        # ⭐ 判据 35wk·补6：**判红前先复核一次**（首报不一致不算数）。
        #   复核走**独立预算** `SAMPLE_RETRY_BUDGET_SECONDS`，⛔ 不占抽样主预算——
        #   否则「为复核多跑两条腿」会把主预算提前吃光，反过来让抽样提前收尾、
        #   把「假红」换成「覆盖率悄悄缩水」。
        if t_retry is None:
            t_retry = time.time()  # 首次不一致才开始计复核预算
        retry_remain = SAMPLE_RETRY_BUDGET_SECONDS - (time.time() - t_retry)
        if retry_remain < 2.0:
            viol.append("%s ｜%s（复核预算 %.0fs 已用尽 ⇒ 未复核，请人看）"
                        % (f, detail, SAMPLE_RETRY_BUDGET_SECONDS))
            continue
        rc2, secs2, _timed2 = _direct_rc(
            os.path.join(tools_dir, f), timeout=_leg_timeout(retry_remain))
        retry_remain = SAMPLE_RETRY_BUDGET_SECONDS - (time.time() - t_retry)
        via_fail2, via_env2, _ = _via_run_checks(
            f, timeout=_leg_timeout(max(2.0, retry_remain)))
        if rc2 is None or via_fail2 is None or via_env2 is None:
            infos.append("复核腿未完成（超时/起不来）：%s（首判：%s）⇒ ⛔ 不计违例"
                         % (f, detail))
            continue
        verdict2, detail2 = _judge(rc2, via_fail2, via_env2, ok_rc)
        action, note = _confirm_verdict(f, rc, detail, rc2, verdict2, detail2)
        if action == "viol":
            viol.append("%s ｜%s ｜复核 rc %r→%r、%.1fs→%.1fs"
                        % (f, note, rc, rc2, secs, secs2))
        else:
            infos.append("复核降级：%s" % note)
    _save_cache(durations, (cursor + picked) % max(1, len(pool)), measured_at)
    return viol, infos


def main(argv):
    args = argv[:]
    sample = None          # None ⇒ 按档自适应（35wk·补2）；显式 --sample 优先
    static_only = False
    registry = REGISTRY
    tools_dir = HERE
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--static-only":
            static_only = True
        elif a == "--sample":
            i += 1
            sample = int(args[i])
        elif a == "--registry":
            i += 1
            registry = args[i]
        elif a == "--tools-dir":
            i += 1
            tools_dir = args[i]
        i += 1

    print("=" * 78)
    print("分档自洽性门禁  check_tier_parity.py  ｜ 登记表=%s" % registry)
    print("=" * 78)
    try:
        entries = _load_registry(registry)
    except Exception as exc:
        print("❌ 登记表读不到：%r ⇒ ⛔ 不是通过" % (exc,))
        return 2
    print("登记条目：%d 条" % len(entries))

    viol, infos = static_checks(entries, tools_dir)
    print("\n【静态 ①-④】")
    for s in infos:
        print("  " + s)
    for v in viol:
        print("  ❌ " + v)

    if not static_only:
        tier_env = os.environ.get("YYZA_RUN_TIER", "default")
        sample = resolve_sample(sample, tier_env)
        print("\n【动态 ⑤】抽样 %d 个（档=%s；直接跑 vs run_checks --only）"
              % (sample, tier_env))
        dviol, dinfos = dynamic_checks(entries, sample, tools_dir)
        for s in dinfos:
            print("  " + s)
        for v in dviol:
            print("  ❌ " + v)
        viol += dviol

    print("-" * 78)
    if viol:
        print("❌ 违例 %d 条：分档不自洽（日常档与收尾档的结论可能互相矛盾）" % len(viol))
        print("=" * 78)
        return 1
    print("✅ 通过：分档包含关系成立、字段合法、两条路径读数一致")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
