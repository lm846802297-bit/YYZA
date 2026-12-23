#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《有翼之暗》一键回归 —— 按 tools/checkers.json 登记表跑全部检查器。

用法：
    python tools/run_checks.py                 # 跑全部门禁+筛查器，输出汇总表
    python tools/run_checks.py --gate-only     # 只跑 gate 类（快，用于提交前）
    python tools/run_checks.py --all           # 含 accept / legacy
    python tools/run_checks.py --json          # 机器可读输出（⭐ stdout **只含 JSON**，人类可读行走 stderr）
    python tools/run_checks.py --summary-json  # ⭐ 只输出**计数行**（JSON 对象到 stdout）——分诊时不必再 tail
    python tools/run_checks.py --list          # 只列登记表内容
    python tools/run_checks.py --quiet         # ⭐ 摘要模式（省 token，退出码语义不变）
    python tools/run_checks.py --jobs N        # N 个并行 worker（默认 16；串行用 --jobs 1）
    python tools/run_checks.py --only eol,redlines  # ⭐ 定向：只跑 file/用途匹配的器（日常小改，秒级）
    python tools/run_checks.py --only eol --only redlines   # ⭐ 可重复，多值累加（2026-10-29 修，勿写成只认最后一个）
    python tools/run_checks.py --selftest-only  # ⭐ 只自检 --only 解析（10 例，不跑任何检查器）
    python tools/run_checks.py --closeout      # ⭐ 连「收尾档」一起跑（tier=closeout 的慢器/元判据）

🔴 分档（2026-10-26 主人 m02026：「缩短回归时长 ＋ 限定触发时机，不要每个任务都全量回归」）：
    · 登记表条目可标 `"tier": "closeout"` —— 慢器或元判据（check_gate_controls 34s、
      check_eol_drift 33s、check_hc_click_probe 31s …）⇒ **默认跳过**，`--closeout`/`--all` 才跑。
    · 日常改动走 `--only <片段>`；提交前 `--gate-only`；**收尾仍须全量**（35ac）。
    · ⛔ 分档只改「何时跑」，不改任何判据强度；⛔ 不用降频代替修器（35ss）。

退出码：
    0 = 全部门禁 PASS（筛查器可有候选）
    1 = 有门禁 FAIL
    2 = 登记表缺失/损坏

🔴 设计要点（为什么不能简单「rc≠0 即失败」）：
    本项目检查器退出码语义**不统一**（已实测取证）：
      0 = 通过 ｜ 1 = 有候选（≠失败）｜ 2 = 没查到/仅提示 ｜ N = 违规数
      🟡 3 = 环境不满足（缺 numpy/cv2/PIL 等依赖；判据 35st）
    ⇒ 必须按 checkers.json 里逐条声明的 ok_rc / review_rc / env_rc 判定，
      否则会产生大量假报警，真失败反而被淹没。
    ⭐ env_rc 命中的器判 **ENV**：单列明细、⛔ 不计 FAIL、⛔ 不拦退出码 ——
      因为「本机没装库」不是代码缺陷，旧的判法让它每次都占一个假红灯（35st/35ss）。
"""
import json
import os
import re
import subprocess
import sys
import shutil
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError  # 修B：等待阶段超时用

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

REGISTRY = os.environ.get("YYZA_CHECKERS") or os.path.join("tools", "checkers.json")
# ⭐ `YYZA_CHECKERS` 环境变量只为「注册期校验的阳性对照」而存在：
#    指向一份临时登记表即可验证硬校验真的会拒，⛔ 不改变正常路径（默认仍是 tools/checkers.json）。
PY = sys.executable
TIMEOUT = 300

# 🔴 2026-10-13 加（判据 35hk 的**根因修复**）：子进程 stdout 被 `capture_output` 管道抓走，
#    而 Windows 下不设 PYTHONIOENCODING 时子进程 stdout 落到 **GBK**
#    ⇒ 门禁只要 print `✅/❌/⛔` 就 UnicodeEncodeError 自崩、被本文件的 `Traceback` 判据
#      判成 CRASH（实测 6 个 `ctrl_*` 阳性对照因此假红，见 check_gate_controls.py ⑤）。
#    ⛔ 这里**不改**「rc≠0 即失败」的判定语义，只在**调用层**给子进程一个 UTF-8 环境。
CHILD_ENV = dict(os.environ, PYTHONIOENCODING="utf-8")

# 🔴 2026-11-08 加（Git 目录注入 · 判据 35ss 附带）：有些运行环境里 PATH 被裁剪
#    （agent 运行时、服务化/IDE 子进程、计划任务），`git` 解析不到；而
#    `gen_doc_map.py` 取不到跟踪列表就退化成「收录全部本机文件」（817 docs vs 跟踪口径 643）
#    ⇒ `check_gen_drift` 判出**假漂移**。实测三处对照：机器级 PATH 有 Git、
#    用户普通 shell 能解析、但本运行时进程 env 一条 Git 都没有。
#    ⇒ 这里只在 **spawn 子进程前**把常见安装位补进 `CHILD_ENV["PATH"]`：
#      ⛔ 不改父进程环境、⛔ 不改系统/用户环境变量、⛔ 找不到就静默跳过
#      （不在这里抛异常：缺 git 的后果是「该器退化并自己报」，不该变成回归崩溃）。
def _git_search_dirs():
    pf = os.environ.get("ProgramFiles") or r"C:\Program Files"
    pf86 = os.environ.get("ProgramFiles(x86)") or r"C:\Program Files (x86)"
    lad = os.environ.get("LOCALAPPDATA") or ""
    cands = [
        os.path.join(pf, "Git", "cmd"),
        os.path.join(pf86, "Git", "cmd"),
        os.path.join(lad, "Programs", "Git", "cmd") if lad else "",
    ]
    return [p for p in cands
            if p and os.path.isdir(p) and os.path.exists(os.path.join(p, "git.exe"))]


def _with_git_on_path(env):
    dirs = _git_search_dirs()
    if not dirs:
        return env
    cur = env.get("PATH", "")
    have = [p for p in cur.split(os.pathsep) if p] if cur else []
    missing = [p for p in dirs if p not in have]
    if missing:
        env = dict(env)
        env["PATH"] = os.pathsep.join(have + missing) if have else os.pathsep.join(missing)
    return env


CHILD_ENV = _with_git_on_path(CHILD_ENV)

# 🔴 2026-10-25 加（判据 35ss）：**真崩溃**的唯一形态 —— Python 未捕获异常的首行。
#    旧口径是 `"Traceback" in err or "Traceback" in out`（子串包含），
#    于是一个只会**转述**别人 traceback 的检查器也会被判 CRASH（实测
#    `check_gate_controls.py` 全量模式被误判 CRASH、耗时 19.4s，实际 rc=1「有候选」）。
#    ⇒ 只认**行首**（`re.M`）；缩进/带前缀的「   Traceback …」＝转述，⛔ 不算崩溃。
CRASH_RE = re.compile(r"^Traceback \(most recent call last\):", re.M)

# 🔴 2026-10-26 加（判据 35ss·补4）：**内存压力假红**的识别形态。
#   实证（本轮）：默认档 16 并发、同时另一条回归/真机探针也在跑 ⇒ 重扫描器在
#   `import`／解码大文件时被 OOM 顶死，Python 只能打印下面几种**不代表缺陷**的信息
#   ⇒ 判据＝**串行单跑一次**看是否转好；⛔ 不重试其它任何 FAIL 形态。
MEM_HINT_RE = re.compile(
    r"MemoryError|lost sys\.stderr|Unable to allocate|memory allocation failed"
    r"|Cannot allocate memory|out of memory", re.I)

# 🔴 2026-11-19 加（判据 35ss·补4 续）：**无输出的进程级内存崩溃**。
#   实证（本轮 `--closeout`）：三个检查器 rc=3221225773（0xC000012D 提交内存耗尽）
#   ／rc=3221225477（0xC0000005 访问冲突），tail **完全为空** ⇒ 旧的
#   `MEM_HINT_RE` 匹配不到，被当三条真 FAIL；单跑却全 rc=0。
#   ⇒ 判据扩到「退出码本身就是崩溃码」，仍只重试、⛔ 不改 ok_rc/review_rc 语义。
#   ⚠️ Windows 上 subprocess 可能给无符号或带符号值，两种都收。
MEM_CRASH_RC = frozenset((
    0xC000012D, 0xC0000005,            # 提交内存耗尽／访问冲突
    -1073741523, -1073741819,         # 上两者的带符号形态
))


def is_mem_crash(status, rc, tail):
    """判定是否「内存／解释器崩溃」型假红（判据 35ss·补4）。

    ⛔ 只认两种证据：① tail 命中 `MEM_HINT_RE`；② 退出码是 `MEM_CRASH_RC`
    （此形态 tail 常为空）。⛔ 普通 FAIL 的 rc=1／2 一律不重试（会掩盖缺陷）。
    """
    if status not in ("FAIL", "CRASH"):
        return False
    if MEM_HINT_RE.search(tail or ""):
        return True
    try:
        return int(rc) in MEM_CRASH_RC
    except (TypeError, ValueError):
        return False

# 🔴 2026-10-27 加（判据 35wk·补4）：**AUTO-INDEX 型漂移的自愈**判别。
#   病症（本轮实证 · 连吃两次）：`check_gen_drift.py` 报的漂移**只**是
#     `tools/gen_memory_index.py` 的产物 `.workbuddy/memory/MEMORY_DETAIL.md`
#     头部 AUTO-INDEX 区（节索引行号）。
#   根因：本项目长期多会话并行，**任何**一个会话往 DETAIL 追加一节，索引行号立刻滞后
#     ⇒ 下一个会话跑收尾回归必红，**人人手工 `--fix` 一次**（纯重复劳动）。
#   判法（⛔ 不自动修一切漂移，那会掩盖真漂移）：
#     ① 只在「串行复跑**仍**红」之后才进入本支；
#     ② 只在读数命中 `AUTO-INDEX`／`gen_memory_index` 时才真修；
#     ③ 修完**再复跑一次**，转 PASS 才降级 REVIEW 并写明「已自动重建索引」，
#        仍红 ⇒ 保持 FAIL（真漂移一条不漏）。
AUTOINDEX_RE = re.compile(r"AUTO-INDEX|gen_memory_index")
AUTOHEAL_FILES = frozenset(("check_gen_drift.py",))


def heal_record(fname, was, now, fix_ok=None):
    """自愈记录（判据 35wk·补4）——**统一成 dict**，⛔ 不再用位置元组。

    🔴 2026-10-27 踩坑实证：`_healed` 原本 append 3 元组、`--summary-json` 却按
    4 元组解包 ⇒ `ValueError: not enough values to unpack (expected 4, got 3)`，
    而且**只有真自愈过一次时才炸**（空列表走不进解包），`--gate-only` 全绿也照不出来。
    ⇒ 判据：**跨「打印 / JSON」两处消费的记录，一律 dict**；`fix_ok` 由 `now==0` 推出。
    """
    ok = (now == 0) if fix_ok is None else bool(fix_ok)
    return {"file": str(fname), "was": int(was), "now": int(now), "fix_ok": ok}


def is_autoindex_drift(tail):
    """该 FAIL 读数是否指向 AUTO-INDEX（MEMORY_DETAIL 节索引）漂移。"""
    return bool(tail) and bool(AUTOINDEX_RE.search(str(tail)))


def selfheal_autoindex():
    """跑一次 `check_gen_drift.py --fix` 重建生成物（⛔ 只碰生成物，⛔ 不改任何源）。

    返回 (ok, 末行读数)。失败不抛：自愈是 best-effort，喂给调用方决定是否还红。
    """
    path = os.path.join("tools", "check_gen_drift.py")
    try:
        r = subprocess.run([PY, path, "--fix"], capture_output=True,
                           timeout=TIMEOUT, env=CHILD_ENV)
    except subprocess.TimeoutExpired:
        return False, f"超时 {TIMEOUT}s"
    out = (r.stdout or b"").decode("utf-8", "replace")
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    return (r.returncode == 0), (lines[-1][:80] if lines else "")


# 🔴 2026-10-29 加（主人 m03524 第③条 · 判据 35lt·补）：**自愈也要先判归属**。
#    病：`check_gen_drift.py --fix` 会把**所有**漂移的生成物按生成器重排一遍。
#        实测 2026-10-29 我判出「属他人在途」之后仍跑了 --fix ⇒ 重写了别会话工作区里
#        带 ` M` 的 `背景库存索引_20261021.md` 与 `开发进度.md`（其索引段被重建）。
#        没丢内容，但「产物漂移 ≠ 我可以重生」——产物上的手改会被静默吃掉。
#    做法：从 `tools/generators.json` 取该生成器登记的**产物路径**，跑一次
#        `git status --porcelain -uall -- <产物>`；脏 ⇒ **拒绝 --fix**，把该 FAIL 降级 REVIEW
#        并在备注里点名是哪些产物（人一眼知道该找谁）。
#    ⛔ 取不到登记表 / 取不到 git ⇒ 视为「未知」，**保持原行为**（宁可自愈，也不静默漏判）。
GENERATORS_JSON = os.path.join("tools", "generators.json")


def generator_products(gen_file, root=None, registry=None):
    """`tools/generators.json` 里该生成器登记的产物路径列表（可能多条）；取不到 ⇒ []。"""
    root = root or ROOT
    path = registry or os.path.join(root, GENERATORS_JSON)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:                     # noqa: BLE001 —— 登记表读不到 ⇒ 视为未知
        return []
    base = os.path.basename(str(gen_file or ""))
    out = []
    for g in (data.get("generators") or []):
        if os.path.basename(str(g.get("gen") or "")) != base:
            continue
        for key in ("out", "outs"):
            v = g.get(key)
            if isinstance(v, str) and v:
                out.append(v)
            elif isinstance(v, list):
                out.extend([str(x) for x in v if x])
    return out


def dirty_paths(paths, root=None):
    """一次 `git status --porcelain -uall -- <paths>` ⇒ 脏路径列表；取不到 ⇒ None（未知）。"""
    paths = [p for p in (paths or []) if p]
    if not paths:
        return []
    root = root or ROOT
    try:
        # `-c core.quotepath=false`：否则非 ASCII 路径会被转成 "\350\203\214…" 八进制串，
        # 备注里点名「谁的产物在途」就变成乱码（⛔ 只影响本次调用，不改用户全局配置）。
        r = subprocess.run(["git", "-c", "core.quotepath=false", "status", "--porcelain", "-uall", "--"] + paths,
                           cwd=root, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60,
                           env=CHILD_ENV)   # 与子进程门禁同一份 env（含 Git 目录注入）
    except Exception:                     # noqa: BLE001
        return None
    if r.returncode != 0:
        return None
    out = []
    for line in (r.stdout or "").splitlines():
        line = line.rstrip()
        if len(line) > 3:
            out.append(line[3:].strip().strip('"'))    # 兼容旧格式（quotepath=true 时会带引号）
    return out


def products_dirty(gen_file, root=None):
    """返回 (known, dirty)：known=False ⇒ 没有产物登记（或 git 取不到）⇒ 调用方保持原行为。"""
    prods = generator_products(gen_file, root=root)
    if not prods:
        return False, []
    d = dirty_paths(prods, root=root)
    if d is None:
        return False, []
    return True, d


AUTOINDEX_GEN = "tools/gen_memory_index.py"
GEN_NAME_RE = re.compile(r"(gen_[A-Za-z0-9_]+\.py)")


def autoindex_generators(tail):
    """从漂移读数里认出**该查哪些生成器的产物**（判据 35lt·补）。

    AUTO-INDEX 漂移的读数形如「`tools/gen_memory_index.py` 产物 … 漂移」——
    一律并上 `gen_memory_index.py`（节索引的唯一产物方）；读数里点名的
    `gen_xxx.py` 也一并纳入（同一个 `--fix` 会把它们一起重写）。
    """
    gens = [AUTOINDEX_GEN]
    for name in GEN_NAME_RE.findall(str(tail or "")):
        rel = "tools/" + name
        if rel not in gens:
            gens.append(rel)
    return gens


def products_dirty_multi(gens, dirty_fn=None):
    """任一生成器的产物在工作区有未提交改动 ⇒ (known, dirty_paths)。

    `known=False` 表示**判不出来**（没有产物登记／git 取不到）⇒ 调用方保持原行为。
    """
    dirty_fn = dirty_fn or products_dirty
    known_any, dirty_all = False, []
    for g in gens or []:
        try:
            known, dirty = dirty_fn(g)
        except Exception:
            known, dirty = False, []
        known_any = known_any or bool(known)
        for d in dirty or []:
            if d not in dirty_all:
                dirty_all.append(d)
    return known_any, dirty_all


def maybe_autoheal_gen_drift(entry, tail, runner=None, healer=None, dirty_fn=None):
    """AUTO-INDEX 型漂移的**自愈一步**（判据 35wk·补4）；返回 (handled, rc, note)。

    `handled=True` ⇒ 调用方把该 FAIL 改列 REVIEW。⛔ 只在
    「文件是 check_gen_drift.py」且「读数指向 AUTO-INDEX／gen_memory_index」时才动手，
    修完**必须再复跑一次**并以复跑结果为准（仍红 ⇒ handled=False，FAIL 保留）。

    `runner`／`healer`／`dirty_fn` 均可注入（阳性对照用：`ctrl_gen_drift.py` 用假 runner
    驱动本函数，⛔ 不必真跑一遍全仓生成器）。

    🔴 归属先判（判据 35lt·补 · 2026-10-29）：**产物在工作区有未提交改动时拒绝 --fix**，
    直接降级 REVIEW 并把「谁的产物在途」写进备注。理由是实测教训——我曾对别会话在途的
    `背景库存索引`／`开发进度` 跑过 `--fix`，把别人正要提交的产物重写了一遍。
    产物归属从**读数文本里点名的 `gen_xxx.py`** ＋ `tools/gen_memory_index.py` 反查
    `tools/generators.json`（⛔ 不靠猜文件名），judged 不到 ⇒ `known=False` ⇒ 保持原行为。
    """
    if (entry or {}).get("file") not in AUTOHEAL_FILES or not is_autoindex_drift(tail):
        return False, None, ""
    _gens = autoindex_generators(tail)
    _known, _dirty = products_dirty_multi(_gens, dirty_fn=dirty_fn)
    if _known and _dirty:
        return True, None, (
            "[拒绝自愈·产物在途] 生成物在工作区有未提交改动（%s；查了 %s）⇒ ⛔ 未跑 --fix，"
            "已降级 REVIEW；请产物主人提交或重跑后自然转绿｜原读数：%s"
            % ("、".join(_dirty[:2]), "、".join(_gens), str(tail)[:60]))
    runner = runner or run_one
    healer = healer or selfheal_autoindex
    ok_fix, note_fix = healer()
    st3, rc3, _d3, _t3 = runner(entry)
    if st3 != "PASS":
        return False, None, ""
    note = (f"[自动自愈·AUTO-INDEX] 已跑 check_gen_drift.py --fix 重建节索引"
            f"（{'成功' if ok_fix else '未报成功'}：{note_fix}）→ 复跑 PASS"
            f"｜原读数：{str(tail)[:60]}")
    return True, rc3, note


# 🔴 2026-10-27 加（判据 35wk·补1）：登记表 `kind`／`tier` 的**白名单式注册期校验**。
#    背景：`tier` 只有两个有效字面值（closeout／slow），本文件的分档过滤（下方 main 里的
#    `e.get("tier") == "closeout"` 两行）**只认字面值** ⇒ 写成 `"closeuot"`（错字）的条目
#    **永远不会被跳过** ⇒ 一个几十秒的慢器静默混进「日常改一两个文件」的快档，
#    而人只会以为「大概是并行会话的锅」。`check_tier_parity.py`（35wk 静态①）能查出，
#    但**那要等人想起来跑它** ⇒ 本条把同一判据前移到**加载登记表这一步**：错字当场炸（rc=2），
#    ⛔ 不进入任何检查器（形态与 35uy 的命名校验完全一致，见 `naming_violations()`）。
VALID_KINDS = ("gate", "screen", "accept", "legacy")
VALID_TIERS = (None, "closeout", "slow", "fast")
# tier="fast"（2026-10-30 加）：kind 仍是 screen（rc=1 只算 REVIEW、不硬拦），
#   但**--gate-only 也纳入** —— 给「快、判定明确、与常改路径相关」的筛查器用。
#   来由：原规则 `gate_only and k != "gate"` 把 85 个 screen 全跳过，
#   我新增的 6 个器因此在 --gate-only 里从未执行，但我报了「门禁全绿」。


def field_violations(entries):
    """注册期硬校验（判据 35wk·补1）：`kind`／`tier` 必须是白名单里的字面值。

    返回 [(文件, 说明)]；空列表＝干净。⛔ 只校验**取值合法性**，不校验语义
    （「这个器该不该是 closeout」是人的判断，归 check_tier_parity 的静态③管）。
    """
    bad = []
    for i, e in enumerate(entries):
        f = str(e.get("file") or "<第%d条无 file>" % i)
        k = e.get("kind")
        if k not in VALID_KINDS:
            bad.append((f, "kind=%r 不在 %s 里" % (k, list(VALID_KINDS))))
        t = e.get("tier")
        if t not in VALID_TIERS:
            bad.append((f, "tier=%r 不在 %s 里 ⇒ 分档过滤认不出它、"
                           "该器**永远不会被跳过**（写错字也是这个后果）"
                        % (t, [x for x in VALID_TIERS if x])))
    return bad


def naming_violations(entries):
    """注册期硬校验（判据 35uy · `game-bug-hunt` §四·19）：对照件命名必须能被推导出来。

    `check_gate_controls.ctrl_for()` 按约定从 gate 名推导 `<ctrl_文件名>`：`check_X.py` → `ctrl_X.py`。
    若对照件叫成 `ctrl_check_X.py`（多一层 `check_` 前缀），**推导不出来** ⇒ 元门禁报「②未覆盖」，
    而那时已经跑完 100+ 个器了。⇒ 在**加载登记表**这一步就当场拒绝（rc=2），⛔ 不进入任何检查器。

    只查 `file` 字段的文件名（⛔ 不扫目录：`.bak_*` 备份与未登记文件不归本校验管）。
    """
    bad = []
    for e in entries:
        f = os.path.basename(str(e.get("file") or ""))
        if f.startswith("ctrl_check_") and f.endswith(".py"):
            bad.append((f, "应改名 " + "ctrl_" + f[len("ctrl_check_"):]))
    return bad


def load_registry():
    if not os.path.exists(REGISTRY):
        print(f"!! 登记表不存在: {REGISTRY}")
        return None
    with open(REGISTRY, encoding="utf-8") as f:
        reg = json.load(f)
    bad = naming_violations(reg.get("checkers") or [])
    if bad:
        print("⛔ 登记表命名违规（判据 35uy：对照件一律不带 `check_` 前缀）：")
        for f, hint in bad:
            print(f"   {f}  ⇒  {hint}")
        print(f"   ⛔ 已中止：未运行任何检查器（登记表 {REGISTRY}）")
        return None
    # ⭐ 2026-10-27（判据 35wk·补1）：`kind`／`tier` 白名单校验，同为**注册期**硬拒。
    badf = field_violations(reg.get("checkers") or [])
    if badf:
        print("⛔ 登记表字段违规（判据 35wk·补1：`kind`／`tier` 只认白名单字面值）：")
        for f, hint in badf:
            print(f"   {f}  ⇒  {hint}")
        print(f"   ⛔ 已中止：未运行任何检查器（登记表 {REGISTRY}）")
        return None
    return reg


def run_one(entry):
    """跑一个检查器，返回 (status, rc, secs, tail)。

    status ∈ {PASS, REVIEW, ENV, FAIL, SKIP, CRASH}（ENV＝环境不满足，判据 35st）
    """
    f = entry["file"]
    path = os.path.join("tools", f)
    if not os.path.exists(path):
        return "SKIP", None, 0.0, "文件不存在"

    t0 = time.time()
    try:
        # ⭐ 2026-10-16：支持 `args`（同一文件多口径条目，如
        #    check_zero_denominator.py 的窄面 ＋ `--wide` 宽面）。
        #    ⛔ 缺省 [] ⇒ 既有语义完全不变（selftest_checkers 的 run-checks 用例无 args 字段）。
        cmd = [PY, path] + list(entry.get("args") or [])
        r = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT,
                           env=CHILD_ENV)
    except subprocess.TimeoutExpired:
        # 🔴 2026-10-29 加（主人点名：TIMEOUT 时看不出是「环境」还是「缺陷」）
        #    背景：本机桌面端给每个 python 装了审计钩子，每次 rmtree 都同步打本地 guard
        #    服务；该服务按内容计费且会过载 ⇒ `check_gate_controls` 的 ⑤ 段实跑对照
        #    在 jobs≥2 时大量超时/报错（实测分布：串行 0%｜1 路 5%｜2 路 80%｜4 路 68%｜6 路 99%）。
        #    ⚠️ 关键：**同一时刻** `--static` 只需 ~11s 且能给出结构层结论。
        #    ⇒ 超时后**自动补跑一次 `--static`**：
        #        静态过 ⇒ 判「环境受限」（仍记 FAIL，但尾巴写明结构层正常，⛔ 不许当缺陷改判据）
        #        静态也不过 ⇒ 结构层真有问题，如实报出来
        #    ⛔ 不改退出码语义（TIMEOUT 依旧算 FAIL），只补一条**可判读的尾巴**。
        _tail = f"超时 {TIMEOUT}s"
        try:
            _st = time.time()
            _r2 = subprocess.run(cmd + ["--static"], capture_output=True,
                                 timeout=180, env=CHILD_ENV)
            _out2 = (_r2.stdout or b"").decode("utf-8", "replace")
            _dt2 = time.time() - _st
            if _r2.returncode == 0:
                _tail += (" ｜ 🟡 环境受限（非缺陷）：同刻 `--static` 通过（%.0fs）"
                          "⇒ 结构层正常，实跑受本地 guard 服务并发上限限制；"
                          "⛔ 勿据此改判据，验收请在无 guard 的机器上跑" % _dt2)
            else:
                _lasts = [l.strip() for l in _out2.splitlines() if l.strip()][-2:]
                _tail += (" ｜ 🔴 结构层也失败（%s）：%s"
                          % ("rc=%d" % _r2.returncode, " | ".join(_lasts)[:80]))
        except subprocess.TimeoutExpired:
            _tail += " ｜ ⚠️ `--static` 复核也超时 ⇒ 无法区分环境/缺陷，须人工排查"
        except Exception as _e:                     # noqa: BLE001
            _tail += " ｜ ⚠️ `--static` 复核异常：%s" % type(_e).__name__
        return "FAIL", "TIMEOUT", time.time() - t0, _tail
    dt = time.time() - t0

    out = (r.stdout or b"").decode("utf-8", "replace")
    err = (r.stderr or b"").decode("utf-8", "replace")
    rc = r.returncode

    # 崩溃优先判 FAIL（⛔ 不可因看不懂输出就放过）
    # 🔴 2026-10-25 收紧（判据 35ss）：只认行首 `Traceback (most recent call last):`
    #    （stderr 或 stdout 皆可，见模块级 CRASH_RE 的注释）。
    if CRASH_RE.search(err) or CRASH_RE.search(out):
        last = [l for l in err.splitlines() if l.strip()]
        return "CRASH", rc, dt, (last[-1][:70] if last else "Traceback")

    ok = entry.get("ok_rc", [0])
    rev = entry.get("review_rc", [])
    # 🟡 判据 35st：`env_rc` ＝「环境不满足」（缺 numpy/cv2/PIL 等依赖 ⇒ 3）。
    #    ⇒ 判 **ENV**：⛔ 不计 FAIL、⛔ 不拦退出码，单列明细供人换解释器复跑。
    #    ⛔ 别把它塞进 review_rc：那会让「缺库」混进「有候选」、掩盖真候选。
    env = entry.get("env_rc", [])

    # 汇总输出尾部（供人看）
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    tail = " | ".join(lines[-2:])[:90] if lines else "(无输出)"
    # 📮 归属块收门禁自报的 `📌 归属：` 行（协议式）；存进模块级表，
    #    ⛔ 不动本函数的返回元数（35wk·补4：加字段会让位置解包静默错位）。
    try:
        _PATHS_OF[entry.get("file")] = paths_in(out)
        _UNCLASSIFIED_OF[entry.get("file")] = unclassified_in(out)
    except Exception:                     # noqa: BLE001
        pass

    if rc in ok:
        return "PASS", rc, dt, tail
    if rc in rev:
        return "REVIEW", rc, dt, tail
    if rc in env:
        return "ENV", rc, dt, tail
    return "FAIL", rc, dt, tail


def eol_stale_hint(hours=6):
    """判据 35ug·补3（2026-10-29 主人 m02197 ③）：行尾漂移 FAIL 时当场给出批量修法。

    ⛔ 只在 `check_eol_drift.py` 真 FAIL 时调（一次全仓比对 ≈1s），别塞进常规路径；
    取不到读数就退回静态命令 —— ⛔ 别假装知道「能修几个」。
    """
    out = ""
    try:
        p = subprocess.run([PY, "tools/check_eol_drift.py", "--fix-stale", str(hours)],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=TIMEOUT, env=CHILD_ENV)
        out = (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.SubprocessError):
        out = ""
    m = re.search(r"漂移\s*(\d+)\s*个.*?可修\s*(\d+).*?在途跳过\s*(\d+)", out, re.S)
    cmd = "python tools/check_eol_drift.py --fix-stale %d --apply" % hours
    if not m:
        return "💡 行尾漂移的修法：" + cmd + "（只修 ≥%d 小时没再动的；窗口内视作在途，⛔ 不碰）" % hours
    return ("💡 行尾漂移 %s 个：可修 %s 个｜在途跳过 %s 个 ⇒ " % (m.group(1), m.group(2), m.group(3))
            + cmd + "（窗口内视作在途，⛔ 不碰）")


def remind_lesson_sink(quiet=False):
    """软提醒：当日日志有「踩坑/误判/改错」痕迹，但 MEMORY 当日无改动 ⇒ 提示核对。

    ⛔ 设计原则（2026-10-10 主人裁定）：
      · **不阻塞、不改退出码** —— 只是提醒，判定权在人。
      · **不做结论** —— 只陈述"日志有痕迹 / MEMORY 当日是否改过"两个事实。
      · 依据：MEMORY 35aw（教训该进 MEMORY 还是 skill）＋ AGENTS.md §〇·二 第 4/5 条。

    🔴 2026-10-10 修（**我自己造的第一版判据是弱的**）：
      第一版用「MEMORY.md 里出现今天日期的次数 > 0」判断"已沉淀"。
      ⚠️ 实测：MEMORY.md 含当日日期的行有 **26 行**，其中**真正当日新增只有 5 行**
      —— 旧条目也带日期 ⇒ **恒 >0 ⇒ 永远报 ✅ ⇒ 永不告警**（假绿）。
      ⭐ 这违背我自己写的 35u（判据须能区分真绿与假绿）⇒ 改用 **mtime 判据**。
    """
    from datetime import date, datetime
    try:
        today = date.today().strftime("%Y-%m-%d")
        log = os.path.join(ROOT, ".workbuddy", "memory", f"{today}.md")
        mem = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY.md")
        detail = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY_DETAIL.md")
        if not os.path.exists(log) or not os.path.exists(mem):
            return

        # ① 日志里有没有"我犯错了"的痕迹词？
        log_txt = open(log, encoding="utf-8", errors="replace").read()
        MARKS = ("踩坑", "误判", "改错", "我错", "返工", "错误", "修正自己", "我犯")
        hits = [w for w in MARKS if w in log_txt]
        if not hits:
            return                       # 日志无痕迹 ⇒ 不打扰

        # ② MEMORY（或 DETAIL）**当日是否被改过**？—— 用 mtime，⛔ 不用"日期文本出现次数"
        #    理由：旧条目也带日期 ⇒ 文本判据恒真（见 docstring 的 35u 教训）。
        now = datetime.now()
        changed = []
        for label, path in (("MEMORY.md", mem), ("MEMORY_DETAIL.md", detail)):
            if not os.path.exists(path):
                continue
            mt = datetime.fromtimestamp(os.path.getmtime(path))
            if mt.date() == now.date():
                changed.append("%s（%s）" % (label, mt.strftime("%H:%M")))

        if quiet:                        # ⭐ 摘要模式：软提醒也压成一行（⛔ 判定语义不变、仍不阻塞）
            if not changed:
                print("🔔 软提醒（--quiet）：日志有踩坑痕迹，但 MEMORY/DETAIL 当日未改动 ⇒ "
                      "按 AGENTS.md §〇·二 第 4/5 条自问并沉淀（非摘要模式有完整指引）")
            else:
                print("🔔 软提醒（--quiet）：MEMORY/DETAIL 当日已有改动（%s）"
                      % "、".join(changed))
            return
        print()
        print("─" * 118)
        print("🔔 软提醒（⛔ 不阻塞 · 不改退出码）：本轮教训沉淀了吗？")
        print("─" * 118)
        print(f"   日志 .workbuddy/memory/{today}.md 含痕迹词：{'、'.join(hits)}")
        print(f"   MEMORY/DETAIL 当日改动：{'、'.join(changed) if changed else '（无）'}")
        if not changed:
            print("   ⚠️ 日志有踩坑痕迹，但 MEMORY/DETAIL **当日未改动** ⇒ 请按 AGENTS.md §〇·二 第 4/5 条自问：")
            print("      ① 本轮犯了什么错？按 MEMORY 35aw 分工线沉淀：")
            print("         · 跨任务通用的一句话判据 ⇒ MEMORY.md（＋细则下沉 MEMORY_DETAIL.md）")
            print("         · 某类任务的检查步骤     ⇒ 对应 skill 的清单（如 .dsh/skills/reachability-audit/）")
            print("      ② 对应 skill 需要优化吗？（四条判据见 §〇·二 第 5 条）")
            print("      ⛔ 只看日志不算沉淀 —— 开场「日志只读末节」，不进 MEMORY/skill 的教训≈不会被读到。")
            print("      ⚠️ 追加 35xx 前先查重，且**判重别用编号**（并行会话会占用；用内容特征）。")
        else:
            print(f"   ✅ MEMORY/DETAIL 当日已有改动（{'、'.join(changed)}）—— 看起来已沉淀。")
    except Exception:
        pass                              # ⛔ 软提醒自身出错绝不影响回归


MEM_ALERT_HEADROOM = 800     # 提醒线（⛔ 不是硬闸：硬闸是 mem_sink 的 600）
MEM_AUTOWRITE_HEADROOM = 600  # 自动落库线（判据 35wr·补4 · 主人 m04937⑤）
OVERDUE_PATH_RE = re.compile(r"(?:YYZA/|game/)?(?:[A-Za-z0-9_\u4e00-\u9fff().\-]+/)*"
                             r"[A-Za-z0-9_][A-Za-z0-9_.\-]*\.(?:rpy|png|jpg)")
OVERDUE_SKIP = (".bak", ".trash", "_archive_", "_retire_", "__pycache__")


def overdue_rel(raw, root=None):
    """把检查器读数里的路径片段还原成**相对仓库根**的路径；认不出 ⇒ 空串。

    检查器打印的形态很杂（`YYZA/game/script/x.rpy`／`script/x.rpy`／裸 `x.rpy`），
    这里只做**保守**归一：能落到真实文件才返回，⛔ 不猜。
    """
    root = root or ROOT
    s = str(raw or "").strip().strip('`"\'')
    # 🔴 协议行是 `📌 归属：<rel>（原因）` —— **先剥掉括号原因**再归一。
    #    本轮实测：不剥 ⇒ `os.path.isfile` 落空 ⇒ `paths_in()` 恒空 ⇒ 📮 只剩 tail 兜底的 1 条。
    for _cut in ("（", "(", "｜", "⇒", "\t"):
        if _cut in s:
            s = s.split(_cut, 1)[0].strip()
    s = s.strip("`\"'·,，。:：")
    if not s or any(m in s for m in OVERDUE_SKIP):
        return ""
    cands = [s]
    if not s.startswith("YYZA/"):
        if s.startswith("game/"):
            cands.append("YYZA/" + s)
        elif s.startswith("script/") or "/" not in s:
            cands.append("YYZA/game/" + ("" if s.startswith("script/") else "script/") + s)
    for c in cands:
        if os.path.isfile(os.path.join(root, c.replace("/", os.sep))):
            return c.replace("\\", "/")
    return ""


_PATHS_OF = {}          # {检查器文件名: [它自己声明要归作者的路径, …]}（📌 协议行）
OVERDUE_MAX_PATHS = 8


OWNER_PREFIX = "📌 归属："


def paths_in(text, cap=OVERDUE_MAX_PATHS):
    """收**门禁自己声明的**归属行（协议式，判据 35lt·补3）。

    形如 `📌 归属：YYZA/game/script/x.rpy（未提交且已过窗口）`。
    🔴 **⛔ 别退回「从输出里正则抽路径」**：本轮实测两版启发式都误归
    （`d2_encounter.rpy`／`nohu_ch09.rpy`／`d7_church.rpy` 全是注记里提到的名字，
    真正的漂移行是 `d8_l4_reveal.rpy`／`epilogue.rpy`）。谁该归作者，只有门禁自己知道。
    """
    out = []
    for line in str(text or "").splitlines():
        s = line.strip()
        if not s.startswith(OWNER_PREFIX):
            continue
        rel = overdue_rel(s[len(OWNER_PREFIX):].strip())
        if rel and rel not in out:
            out.append(rel)
        if len(out) >= cap:
            break
    return out


UNCLASSIFIED_PREFIX = "📌 未分类："
_UNCLASSIFIED_OF = {}   # {检查器文件名: [未分类红对照名, …]}（与 `_PATHS_OF` 同族）


def unclassified_in(text, cap=OVERDUE_MAX_PATHS):
    """收**门禁自己声明的**「未分类红」名单（判据 35lt·补9·补2 · 主人 m06202③）。

    形如 `📌 未分类：tools/ctrl_x.py（对照实跑红 rc=1 ⇒ is_control_defect 判不出原因…）`。
    与 `📌 归属：` 同族 —— ⛔ 纯输出协议，只有门禁自己知道哪个红是「判不出原因的兜底」。
    """
    out = []
    for line in str(text or "").splitlines():
        s = line.strip()
        if not s.startswith(UNCLASSIFIED_PREFIX):
            continue
        name = s[len(UNCLASSIFIED_PREFIX):].strip().split("（")[0].strip()
        if name and name not in out:
            out.append(name)
        if len(out) >= cap:
            break
    return out


def collect_overdue_owners(fails, dirty=None, gi=None):
    """把「过窗硬判的红灯」汇成 [(rel, age_min, 检查器文件名)]（判据 35lt·补4 · 主人 m04021 ②）。

    纯汇总 ⛔ 不打印：`remind_overdue_owners` 负责「说人话」，`--summary-json` 的
    `owners` 字段负责「给机器」——两处消费同一份，⛔ 别让两处各查一遍。
    """
    if gi is None:
        try:
            import gate_inflight as _gi
        except Exception:                     # noqa: BLE001
            return []
        gi = _gi
    dirty = gi.git_dirty() if dirty is None else dirty
    if not dirty:
        return []
    rows, seen = [], set()
    for e, _st, _rc, tail in fails or []:
        # ⚠️ 先看本跑从**整段输出**抽到的表（tail 只有末两行，抓不到读数里的剧本名）；
        #    抓不到再退回 tail（有些器只在收尾行点名文件）。
        cands = list(_PATHS_OF.get(e.get("file")) or [])
        for raw in OVERDUE_PATH_RE.findall(str(tail or "")):
            rel = overdue_rel(raw)
            if rel and rel not in cands:
                cands.append(rel)
        for rel in cands:
            if not rel or rel in seen:
                continue
            state, age = gi.inflight_state(rel, dirty=dirty)
            if state != "stale":          # inflight＝窗口内（已在别处降级）；clean＝不是它
                continue
            seen.add(rel)
            rows.append((rel, age, e.get("file")))
    rows.sort(key=lambda r: -(r[1] or 0))
    return rows


def remind_overdue_owners(fails, quiet=False, limit=6, rows=None):
    """📮 把「明显属于别人的红灯」点名归作者（判据 35lt·补3 · 主人 m03747 第①条）。

    只认一种情形：检查器读数点名的文件**在工作区有未提交改动**、且 mtime **已过
    在途窗口**（默认 30 分钟，`YYZA_INFLIGHT_MINUTES` 可调）。此时窗口不再降级
    （35wl 的口径：过窗必判红），但红是别人的 —— 收尾里要给出「该谁改、改完跑什么」。

    ⛔ 纯输出：不改 fail／review 计数、不改退出码、⛔ 不碰任何文件。
    """
    if rows is None:
        rows = collect_overdue_owners(fails)
    if not rows:
        return
    print()
    print("📮 归改动者（判据 35lt·补3：门禁自报 `📌 归属：` ＋ 文件确有未提交改动 且 已过窗口）：")
    for rel, age, who in rows[:limit]:
        print("   %s（%s前改过）← 红灯来自 %s" % (rel, _fmt_age(age), who))
        print("      ⇒ 由该文件的改动者提交后重跑：python tools/%s" % who)
    if len(rows) > limit:
        print("   …另有 %d 个同类文件（--quiet 摘要模式只列前 %d）" % (len(rows) - limit, limit))


def _fmt_age(age_min):
    """分钟数 → 人话（`3.2 小时`／`35 分钟`）。"""
    if age_min is None:
        return "mtime 不可信"
    if age_min >= 120:
        return "%.1f 小时" % (age_min / 60.0)
    return "%.0f 分钟" % age_min


def remind_mem_headroom(quiet=False, limit=9400, reserve=MEM_ALERT_HEADROOM,
                        autowrite=MEM_AUTOWRITE_HEADROOM):
    """MEMORY.md 余量软提醒（判据 35wr·补2／·补3／·补4 · 主人 m03524 ④、m03747 ②、m04937⑤）。

    🔴 **三条线别混**：
      · 硬闸 `MEM_LIMIT - MEM_RESERVE = 9400 - 600`（`mem_sink.py` 里，写不进去就 rc=5）；
      · 提醒线 `MEM_ALERT_HEADROOM = 800`（本器）——实测余量 639→346 **只用了几小时**，
        等到 <600 才报已经太晚（那时下一条判据就会撞线）；
      · 自动落库线 `MEM_AUTOWRITE_HEADROOM = 600`（判据 35wr·补4）——**余量 <600 时写入规范⑧
        本来就要求下沉**，此时不该再让人手工跑一遍（`--auto-plan` 只出草案、`--spec` 才落库，
        两段分开跑 ⇒ 每次 closeout 都打印一段没用的草案）。
    余量 ≥ reserve ⇒ 只在「不 quiet」时打一行读数；
    余量 < reserve ⇒ 跑 `tools/mem_sink.py --auto-plan --plan-out <tmp.json>`：
        · `余量 < autowrite` 且 **非 quiet** ⇒ **直接 `--spec` 落库**（含 `--retry 3` 扛在途窗口）；
        · 否则（含 `quiet=True`：日常回归 `--gate-only --quiet`）⇒ 只打草案摘要＋照抄命令
          （⛔ 不落库：改 MEMORY.md 是会改仓库状态的动作，⛔ 不该被日常回归顺手做掉）。
    """
    path = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY.md")
    try:
        text = open(path, "r", encoding="utf-8", newline="").read()
    except Exception:                     # noqa: BLE001
        return
    headroom = limit - len(text)
    if headroom >= reserve:
        if not quiet:
            print("🔔 软提醒：MEMORY.md %d 字符／余量 %d（≥ %d，够用）" % (len(text), headroom, reserve))
        return
    print("🔴 MEMORY.md 余量告急：%d 字符／余量 %d < %d ⇒ 建议先下沉再取号"
          % (len(text), headroom, reserve))
    plan = os.path.join("tools", "mem_sink.py")
    tmp_spec = os.path.join(tempfile.gettempdir(),
                            "mem_sink_autoplan_%d.json" % os.getpid())
    try:
        r = subprocess.run([PY, plan, "--auto-plan", "--plan-out", tmp_spec],
                           capture_output=True, timeout=120, env=CHILD_ENV)
        out = (r.stdout or b"").decode("utf-8", "replace")
    except Exception as exc:              # noqa: BLE001
        print("   ⚠ 跑 mem_sink --auto-plan 失败：%s" % exc)
        return
    lines = [l.rstrip() for l in out.splitlines() if l.strip()]
    for line in lines[-6:]:
        print("   " + line[:150])
    if headroom >= autowrite or not os.path.exists(tmp_spec) or quiet:
        # ⛔ `quiet`（日常回归 `--gate-only --quiet`）不自动落库：改 MEMORY.md 是
        # 会改变仓库状态的动作，不该被日常回归顺手做掉（主人 m05170 ②）。
        print("   ⇒ 定稿后：python tools/mem_sink.py --auto-plan --plan-out <spec.json>"
              " → --spec <spec.json> --dry → --spec（并发窗口内可用 --retry 4）")
        return
    # ── 余量 < 600 ⇒ 写入规范⑧ 已要求下沉 ⇒ 本器直接落库（判据 35wr·补4）──
    print("   🔧 余量 %d < %d ⇒ 写入规范⑧ 已要求下沉 ⇒ 本器直接落库（判据 35wr·补4 · 主人 m04937⑤）"
          % (headroom, autowrite))
    try:
        r2 = subprocess.run([PY, plan, "--spec", tmp_spec, "--retry", "3"],
                            capture_output=True, timeout=300, env=CHILD_ENV)
        out2 = (r2.stdout or b"").decode("utf-8", "replace")
        for line in [l.rstrip() for l in out2.splitlines() if l.strip()][-8:]:
            print("   " + line[:150])
        if r2.returncode != 0:
            print("   ⚠ mem_sink --spec rc=%d（在途窗口挡了就重跑；⛔ 别手工改 MEMORY.md）"
                  % r2.returncode)
    except Exception as exc:              # noqa: BLE001
        print("   ⚠ 落库失败：%s" % exc)
    finally:
        try:
            os.remove(tmp_spec)
        except OSError:
            pass


def remind_allow_aging(quiet=False, strict=False):
    """软提醒：放行表（allowlist／exempt／waive）是不是在悄悄老化？（2026-11-03 · 主人 m01068 第②③条）

    🔴 为什么需要它：`check_allow_aging.py` 是 **screen 类**（默认档不跑）⇒
       「超期／失效／未登记／缺 owner」四类腐烂只有人主动跑才看得见；本函数把它压成一行读数
       接进回归尾部（与 `remind_scale_allow` 同一范式，判据 35wu）。
    ⛔ 同其余 remind_*：不阻塞、不改退出码、⛔ 不扫全仓（只读 10 张表 ＋ sidecar，毫秒级）。
    ⭐ `strict`（**收尾档自动带** · 主人 m01068 第③条）：缺 `checked`／缺 owner 也计入 rc=1
       ⇒ 收尾时看得见，日常档不吵。
    """
    cmd = [PY, os.path.join(ROOT, "tools", "check_allow_aging.py"), "--quiet"]
    if strict:
        cmd.append("--strict")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=CHILD_ENV, timeout=120)
    except Exception:                     # noqa: BLE001
        return
    out = r.stdout or ""
    line = next((ln for ln in out.splitlines() if ln.startswith("汇总: 放行表")), "")
    if not line:
        return
    print(("📋 放行表（--quiet%s）：" % ("·收尾档 strict" if strict else ""))
          + line[len("汇总: "):])
    if r.returncode != 0:
        for ln in out.splitlines():
            if ln.strip().startswith("⛔"):
                print("   " + ln.strip()[:150])
        print("   ⇒ 明细：python tools/check_allow_aging.py"
              "｜新表登记与判定日期见 tools/allow_aging.json（--stamp-owner 自动盖会话号）")


def remind_scale_allow(quiet=False):
    """软提醒：`check_scale_claims` 白名单条目 N 条 · 失效 M · 超期 K（2026-10-29 · 主人 m00732 第①条）。

    🔴 为什么需要它：白名单（`tools/scale_claims_allow.json`）登记的是「判定当时」合规的行，
       放着不复核＝悄悄老化；而失效条目只有跑阳性对照/本体才看得见 ⇒ 平时回归里静默。
    ⛔ 设计原则（同其余 remind_*）：不阻塞、不改退出码、不做结论，只报读数。
    ⛔ 不扫全仓：走 `check_scale_claims.py --allow-status`，只读白名单点名的 38 个文件（毫秒级）。
    """
    try:
        r = subprocess.run(
            [PY, os.path.join(ROOT, "tools", "check_scale_claims.py"), "--allow-status"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=CHILD_ENV, timeout=120)
    except Exception:                     # noqa: BLE001
        return
    out = r.stdout or ""
    line = next((ln for ln in out.splitlines() if ln.startswith("白名单状态:")), "")
    if not line:
        return
    msg = "📋 " + line.replace("白名单状态: ", "白名单：")
    if quiet:
        print("📋 白名单（--quiet）：" + line.replace("白名单状态: ", ""))
    else:
        print(msg)
    if r.returncode != 0:
        for ln in out.splitlines():
            if ln.strip().startswith("⛔ 失效") or ln.strip().startswith("🕐 超期"):
                print("   " + ln.strip()[:150])
        print("   ⇒ 明细：python tools/check_scale_claims.py --allow-status"
              "｜按当前实测重判后更新 tools/scale_claims_allow.json")


def remind_bak_archive(quiet=False, threshold=1):
    """软提醒：有没有「按归档策略已经可以搬走」的 `.bak*`（判据 35wg·补 · 2026-10-27）。

    ⛔ 设计原则（同 remind_lesson_sink）：不阻塞、不改退出码、不做结论，只报「有几个可搬」。
    🔴 为什么不数全仓 `.bak*`：实测全仓 2166 个而 `archive_baks.plan()` 只判 **10 个**可搬
       —— 多出来的绝大多数是「每宿主保留 keep=3」的正常留档（含 `.box-agent-scratch` 沙箱）。
       用「全仓计数」当判据会永远报警（假红），故改问归档器本人：`archive_baks.py --count`。
    🔴 为什么需要它：AGENTS §〇·二 第 3 条与《文件存放规范》§六 早写了「清备份」，
       但实测半年仍积到 7782 个 / 1.4 GB —— **靠人记得 ≈ 没做**。
    """
    try:
        import subprocess
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "archive_baks.py"), "--count"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=env, timeout=120)
        if r.returncode != 0:
            return
        n = int((r.stdout or "0").strip().splitlines()[-1])
        if n < threshold:
            return
        if quiet:
            print("🔔 软提醒（--quiet）：%d 个 `.bak*` 已可归档 ⇒ "
                  "`python tools/archive_baks.py`（干跑）→ `--apply`。" % n)
            return
        print()
        print("🔔 软提醒（⛔ 不阻塞 · 不改退出码）：备份该归档了")
        print(f"   按归档策略已可搬走 **{n}** 个 `.bak*`（keep=3／龄>7 天／⛔ 并行在途不动）")
        print("   ⇒ `python tools/archive_baks.py`（默认干跑，先看清单）")
        print("     确认后 `python tools/archive_baks.py --apply` → `tools/_archive_bak_<日期>/`")
        print("   ⇒ 归档后跑 `python tools/check_archive_expiry.py`，防归档区变第二个 .trash")
    except Exception:
        pass                              # ⛔ 软提醒自身出错绝不影响回归


def archive_region_count():
    """归档区（`tools/_archive_bak_*`）里的**文件项数**（判据 35wm · 2026-10-27 主人 m04377 第⑤条）。

    ⛔ 不是「待归档数」（那是 `archive_baks.py --count`），而是**已经搬进归档区的存量**。
    为什么要它：`_archive_bak_<日期>/` 只进不出，没有读数 ⇒ 它会静默长成**第二个 `.trash`**
    （`.trash/` 就是这么长到要被 `trash_retire.py` 定期清退的）。本函数只报一个数字，
    ⛔ 不判超期、⛔ 不改退出码；超期判定归 `check_archive_expiry.py`。
    """
    import glob
    total = 0
    for d in glob.glob(os.path.join(ROOT, "tools", "_archive_bak_*")):
        if not os.path.isdir(d):
            continue
        for _r, _dirs, files in os.walk(d):
            total += len(files)
    return total


def _time_cache_path():
    """上次各检查器耗时的缓存路径（OS 临时目录，⛔ 不进仓）。"""
    import tempfile
    return os.path.join(tempfile.gettempdir(), "yyza_run_checks_times.json")


def _load_time_cache():
    """读耗时缓存；缺失/损坏一律当空（＝按登记表原顺序，⛔ 不因缓存故障改变判定）。"""
    try:
        with open(_time_cache_path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_time_cache(rows):
    """记本轮实测耗时（只用于下轮 LPT 排序；⛔ 写入失败静默忽略）。"""
    if os.environ.get("YYZA_NO_TIME_CACHE"):
        return
    try:
        d = {}
        for e, _st, _rc, dt, _tail in rows:
            prev = float(d.get(e["file"], 0.0) or 0.0)
            # 取较大值：池内耗时会被同跑任务抬高的方向是「变大」，
            # 而 LPT 只需要「谁大体更慢」——高估慢的比低估安全（早提交不亏）。
            d[e["file"]] = round(max(prev, dt), 2)
        with open(_time_cache_path(), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, sort_keys=True)
    except Exception:
        pass


def retry_memory_false_reds(rows, quiet=False):
    """把「内存压力假红」**串行单跑一次**复核（判据 35ss·补4）。

    返回 `(rows2, retried)`；`retried` ＝ `[(file, 原状态, 新状态), ...]`。

    🔴 为什么需要：默认档 16 并发时，重扫描器（`check_big_files.py`／
    `check_nohu_dlc.py`／`check_bg_visibility.py`／`check_audio_mixers.py`）在
    import 或解码大文件阶段被 OOM 顶死，Python 只打得出 `MemoryError`／
    `lost sys.stderr` ⇒ 报成 FAIL，人再去逐个人工复跑＝白烧时间（本轮实证 5 个）。
    ⛔ 只认 `MEM_HINT_RE`／`MEM_CRASH_RC` 那几种形态；⛔ 不重试普通 FAIL／CRASH（会掩盖缺陷）。
    ⛔ 只跑一次，不做无限重试循环。
    """
    if not any(is_mem_crash(st, r, t) for _e, st, r, _d, t in rows):
        return rows, []
    retried = []
    new_rows = []
    for row in rows:
        e, st, rc, dt, tail = row
        if is_mem_crash(st, rc, tail):
            st2, rc2, dt2, tail2 = run_one(e)
            if st2 not in ("FAIL", "CRASH"):
                retried.append((e["file"], st, st2))
            row = (e, st2, rc2, dt + dt2, tail2)
        new_rows.append(row)
    if retried and not quiet:
        print(f"🔁 内存压力假红重试 {len(retried)} 个（池空后串行单跑，已转好）："
              + "、".join(f"{f} {a}→{b}" for f, a, b in retried))
    return new_rows, retried


def unmatched_patterns(patterns, checkers):
    """返回「一个检查器都没命中」的片段（2026-10-29 · 主人 m02427 第③条）。

    为什么单独成判据：`--only` 写错一个字，旧行为是**照常跑剩下的、报告写「定向 X 片段」**
    —— 人看到汇总 PASS 就以为验过了。片段级零命中必须**显式拦下**（rc=2），
    ⛔ 不许静默降级成「没匹配就没匹配」。
    """
    miss = []
    for p0 in patterns or []:
        p = str(p0).strip().lower()
        if not p:
            continue
        hit = False
        for e in checkers:
            blob = (str(e.get("file", "")) + " " + str(e.get("desc", ""))).lower()
            if p in blob:
                hit = True
                break
        if not hit:
            miss.append(p)
    return miss


def parse_only_patterns(args):
    """把 argv 里的 `--only` 片段**全部**收下来（2026-10-29 · 主人 m02297 第①条）。

    ⛔ 旧实现是「赋值而非累加」：`--only A --only B` 后一个把前一个覆盖掉，
    实测 `run_checks.py --only registry_tracked --only archive_refs --only output_contract`
    只跑了 1 个器（output_contract），另两个静默没跑 —— **假绿**，比不跑更危险。

    支持三种写法，且可混用：`--only a` / `--only a,b` / `--only=a,b`；
    去重保序（同一片段写两遍只跑一次）。
    """
    out = []
    for i, a in enumerate(args):
        chunk = None
        if a == "--only":
            # 后面必须真有值，且别把下一个开关当值（`--only --gate-only` 这种笔误）
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                chunk = args[i + 1]
        elif a.startswith("--only="):
            chunk = a.split("=", 1)[1]
        if chunk is None:
            continue
        for p in chunk.split(","):
            p = p.strip().lower()
            if p and p not in out:
                out.append(p)
    return out


def _selftest_only():
    """`parse_only_patterns` 的自检例（⛔ 不跑任何检查器、不读登记表）。"""
    cases = [
        ([], []),
        (["--only", "eol"], ["eol"]),
        (["--only", "eol", "--only", "redlines"], ["eol", "redlines"]),
        (["--only", "a", "--only", "b", "--only", "c"], ["a", "b", "c"]),
        (["--only=a,redlines"], ["a", "redlines"]),
        (["--only", "EOL", "--only=eol"], ["eol"]),
        (["--only", "eol, ", "--gate-only"], ["eol"]),
        (["--only"], []),
        (["--only", "--gate-only"], []),
        (["--gate-only", "--only", "x"], ["x"]),
    ]
    ok = 0
    for argv, want in cases:
        got = parse_only_patterns(argv)
        if got == want:
            ok += 1
        else:
            print(f"❌ only-parse {argv!r} ⇒ {got!r}，期望 {want!r}")

    # 片段级零命中（第③条）：命中判定用的是 file＋desc 子串，这里用假登记表验。
    fake = [{"file": "check_alpha.py", "desc": "甲"},
            {"file": "check_beta.py", "desc": "乙 含「丙」义"}]
    miss_cases = [
        (["alpha"], []),
        (["ALPHA", "beta"], []),
        (["丙"], []),
        (["gamma"], ["gamma"]),
        (["alpha", "gamma"], ["gamma"]),
        ([], []),
    ]
    for pats, want in miss_cases:
        got = unmatched_patterns(pats, fake)
        if got == want:
            ok += 1
        else:
            print(f"❌ only-miss {pats!r} ⇒ {got!r}，期望 {want!r}")

    total = len(cases) + len(miss_cases)

    # 内存/解释器崩溃判据（2026-11-19）：无输出但退出码是崩溃码，也必须认。
    mem_cases = [
        ("FAIL", 3221225773, "", True),          # 0xC000012D 提交内存耗尽
        ("FAIL", 3221225477, "", True),          # 0xC0000005 访问冲突
        ("FAIL", -1073741819, "", True),         # 带符号形态
        ("CRASH", 1, "MemoryError", True),
        ("FAIL", 1, "", False),                  # 普通 FAIL ⛔ 不重试
        ("PASS", 0, "", False),
        ("REVIEW", 3221225773, "", False),       # 只有 FAIL/CRASH 才判
        ("FAIL", None, None, False),
    ]
    for st, rc, tail, want in mem_cases:
        if is_mem_crash(st, rc, tail) == want:
            total += 1
            ok += 1
        else:
            total += 1
            print(f"❌ mem-crash ({st},{rc},{tail!r}) ⇒ {is_mem_crash(st, rc, tail)}，期望 {want}")

    # 阳性／阴性对照（2026-11-19）：不只验谓词，还要验「重试真的把假红救回来、
    #   且绝不碰普通 FAIL」。用假 run_one 注入，⛔ 不起子进程。
    _fake_e = {"file": "fake_mem.py", "kind": "gate", "desc": "假"}
    _orig_run_one = globals().get("run_one")
    try:
        globals()["run_one"] = lambda _e: ("PASS", 0, 0.1, "ok")
        _rows, _ret = retry_memory_false_reds(
            [(_fake_e, "FAIL", 3221225773, 0.1, "")], quiet=True)
        _ctrl_ok = (_rows[0][1] == "PASS" and _ret and _ret[0][0] == "fake_mem.py")
        _rows2, _ret2 = retry_memory_false_reds(
            [(_fake_e, "FAIL", 1, 0.1, "real defect")], quiet=True)
        _ctrl_ok2 = (_rows2[0][1] == "FAIL" and not _ret2)
    finally:
        globals()["run_one"] = _orig_run_one
    total += 2
    if _ctrl_ok:
        ok += 1
    else:
        print("❌ 阳性对照失败：崩溃型 FAIL 未被串行重试救回")
    if _ctrl_ok2:
        ok += 1
    else:
        print("❌ 阴性对照失败：普通 FAIL 被误重试")

    print(f"SELFTEST(only): {ok}/{total} 通过"
          f"（含内存崩溃判据 {len(mem_cases)} 例＋重试对照 2 例）")
    return 0 if ok == total else 1


def ensure_git_on_path():
    """把 git 所在目录前插到 PATH（若原本没有 git）。

    为什么：本机 git 装在 C:/Program Files/Git/cmd，默认**不在 PATH**。
    46 个检查器直接 `subprocess.run(["git", ...])` ⇒ 无 PATH 时一律 FileNotFoundError ⇒
    门禁集体误红（2026-11-06 实测 4 个 FAIL：check_gen_drift / check_registry_commit /
    check_my_text_style …，加 PATH 后全绿）。
    ⭐ 修在这里而不是改 46 个器：子进程继承本进程 PATH ⇒ 一处覆盖全部，
       且**不改任何检查器的判定语义**。
    """
    if shutil.which("git"):
        return None
    for cand in (r"C:\Program Files\Git\cmd\git.exe",
                 r"C:\Program Files (x86)\Git\cmd\git.exe",
                 r"C:\Program Files\Git\bin\git.exe"):
        if os.path.exists(cand):
            d = os.path.dirname(cand)
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            # 🔴 子检查器走的是 `env=CHILD_ENV`（模块级、main 之前就固定）⇒
            #    只改 os.environ 对它们**无效**（2026-11-06 实测：注入生效但 5 个器照旧 WinError 2）。
            global CHILD_ENV
            CHILD_ENV["PATH"] = os.environ["PATH"]
            return d
    return None


# ── 2026-11-09（判据 36bm·补）：缺依赖的解释器会把若干检查器的**整条判定链**摘掉。
#    rc=3 按 env_rc 计 ENV、不计 FAIL ⇒ 那些器红了也看不见，且门禁照样报「FAIL 0」。
#    实测：主 `python` 缺 Pillow ⇒ 6 个器 + `check_gen_drift` 的漂移判定全部退出，
#    PASS 144／ENV 6；换装 PIL 的解释器整跑 ⇒ PASS 149／REVIEW 1／ENV 0。
#    ⇒ 入口先自检：缺 Pillow 就自动换到本机已装 PIL 的辅助解释器整跑，⛔ 不依赖人记得。
_AUX_PYS = (
    # 🔴 2026-12-10：WorkBuddy 的 default/imgproc/wm/ocr 四个 env 目录**已不存在**
    #   （见 AGENTS.md §四 2026-11-22 实测）⇒ 旧表永远命中 0 个，run_checks 每轮
    #   都误报「缺 Pillow 且未找到可用辅助解释器」，11 个 ENV 门禁被永久跳过。
    #   本机唯一可用的是 TTS env（numpy/PIL/scipy；无 cv2）⇒ 必须排在旧路径之前。
    r"C:\yyza_tts\.venv\Scripts\python.exe",
    r"C:\Users\84680\.workbuddy\binaries\python\envs\default\Scripts\python.exe",
    r"C:\Users\84680\.workbuddy\binaries\python\envs\imgproc\Scripts\python.exe",
    r"C:\Users\84680\.workbuddy\binaries\python\envs\wm\Scripts\python.exe",
    r"C:\Users\84680\.workbuddy\binaries\python\envs\ocr\Scripts\python.exe",
)
_REEXEC_ENV = "YZY_RUNCHECKS_REEXEC"


def _has_module(name):
    try:
        __import__(name)
        return True
    except Exception:
        return False


def find_deps_python():
    """返回「会用来实际跑检查器」的解释器（判据 36bm·补 单一来源）。

    当前解释器能 import PIL ⇒ 返回 ``sys.executable``（不切换）；
    否则按 ``_AUX_PYS`` 顺序找本机首个能 import PIL 的辅助解释器 ⇒ 返回它；
    都找不到 ⇒ 返回 ``sys.executable``（调用方按 ENV 盲区处理，⛔ 不假装已验）。

    ⭐ QA218：``check_tier_parity.py`` 的直接腿也调本函数取同一解释器——
    否则「主解释器缺 Pillow」时，直跑腿得 rc=3（ENV）、``run_checks`` 腿却
    自动切到辅助 env 跑成 PASS，分档自洽器会把同一检查器误判成「ENV 判定不一致」。
    """
    if _has_module("PIL"):
        return sys.executable
    for cand in _AUX_PYS:
        if not os.path.isfile(cand):
            continue
        try:
            probe = subprocess.run([cand, "-c", "import PIL"], capture_output=True,
                                   timeout=60)
        except (OSError, subprocess.SubprocessError):
            continue
        if probe.returncode == 0:
            return cand
    return sys.executable


def _reexec_with_deps():
    """缺 Pillow ⇒ 换辅助解释器重跑本脚本。返回 None＝未切换；返回 int＝子进程退出码。"""
    if os.environ.get(_REEXEC_ENV):        # ⛔ 防环：二次进入不再切换
        return None
    if _has_module("PIL"):
        return None
    diag = sys.stderr if {"--json", "--summary-json"}.intersection(sys.argv[1:]) else sys.stdout
    cand = find_deps_python()
    if cand != sys.executable:
        env = dict(os.environ)
        env[_REEXEC_ENV] = "1"
        print("ℹ️ 当前解释器缺 Pillow ⇒ 自动切到辅助解释器整跑（判据 36bm·补）：%s" % cand, file=diag)
        diag.flush()
        return subprocess.call([cand, os.path.abspath(__file__)] + sys.argv[1:], env=env)
    print("⚠️ 缺 Pillow 且未找到可用辅助解释器 ⇒ 相关器将以 ENV(rc=3) 跳过，"
          "本轮读数按**盲区**对待，⛔ 不得宣称该维度已验", file=diag)
    return None


def main():
    _rc = _reexec_with_deps()
    if _rc is not None:
        return _rc
    _gitdir = ensure_git_on_path()
    if _gitdir:
        print("ℹ️ git 未在 PATH，已临时注入：%s" % _gitdir)
    args = sys.argv[1:]
    if "--selftest-only" in args:
        return _selftest_only()
    reg = load_registry()
    if reg is None:
        return 2

    checkers = reg["checkers"]
    if "--list" in args:
        print(f"{'类别':8} {'文件':40} {'ok_rc':10} 档/用途")
        print("─" * 118)
        for e in checkers:
            # ⭐ 2026-10-26（m02026／m02334）：`tier=closeout`／`tier=slow` 的条目默认不跑
            #     ⇒ 列表里标出来，⛔ 别让人以为「--list 有它、回归就跑它」。
            _tier = e.get("tier")
            mark = {"closeout": "★收尾 ", "slow": "★★慢  "}.get(_tier, "")
            print(f"{e['kind']:8} {e['file']:40} {str(e.get('ok_rc')):10} "
                  f"{mark}{e['desc'][:52]}")
        return 0

    gate_only = "--gate-only" in args
    include_all = "--all" in args
    as_json = "--json" in args
    # ⭐ 2026-10-15 新增 `--quiet`（主人 m01148「省 token」）：回归跑动 100+ 个检查器时，
    #    逐行表格本身就在烧上下文（本会话实测输出侧 439K tokens）。摘要模式只印
    #    **汇总行 + 非 PASS 明细（各截 90 字符）**，典型 300 行 → 12 行。
    #    ⛔ 退出码语义与完整模式**完全一致**（1 iff 有 FAIL/CRASH）⇒ 可直接用于 CI/自证。
    quiet = "--quiet" in args
    # 🔴 2026-10-25（判据 35ss 补充）：`--json` ⇒ **stdout 只留 JSON**。
    #   旧行为＝印完 JSON 数组后**仍继续印**人类可读行（软提醒／「⛔ 回归未通过」／汇总行）
    #   ⇒ 机器端必须 `json.JSONDecoder().raw_decode()` 截尾巴才解析得出，稍一疏忽就 parse 失败
    #     （实测踩点：分诊脚本写 `json.loads(stdout)` 直接 ValueError）。
    #   ✅ 新口径＝`--json` 时人类可读行一律改走 **stderr**，stdout 全文可 `json.loads()` 一次吃下；
    #     交互用户仍看得到汇总（终端里 stderr 同屏），退出码语义不变。
    _real_stdout = sys.stdout
    # ⭐ 2026-10-25 新增 `--summary-json`（判据 35ss·补）：分诊时只需要「计数行＋红名单」，
    #    旧做法是 `--quiet | tail -22` 再人肉截取。本开关让 stdout 直接给一个 JSON 对象
    #    （scope／counts／secs／serial_sum／fails／reviews／envs／exit），人类可读行照旧走 stderr。
    #    ⚠️ 与 `--json`（逐器明细数组）同时给出时，**只印对象**（避免 stdout 出现两段 JSON）。
    summary_json = "--summary-json" in args
    if as_json or summary_json:
        sys.stdout = sys.stderr
    # ⭐ 2026-10-17 新增 `--jobs`（主人要求优化门禁耗时）：检查器之间相互独立，
    #    全为 subprocess 调用 ⇒ 可并行。默认 16＝2026-10-19 复测最优（主人 m03530
    #    「优化门禁时间」）：全量 gate 84 条 jobs=8 实跑 11.95s、jobs=16 实跑 10.08s
    #    （16 核机；jobs=24 无再增益 ⇒ 临界路径＝最慢单器 check_gate_controls ≈7.6s）。
    #    原始记录：2026-10-17 同日实测 4→8 全量 22.1s→更快、元门禁 10.3s→7.1s。
    jobs = 16
    for i, a in enumerate(args):
        if a in ("--jobs", "-j") and i + 1 < len(args):
            try:
                jobs = max(1, int(args[i + 1]))
            except ValueError:
                print(f"!! --jobs 需要整数，得：{args[i+1]!r}，回退默认 16")
                jobs = 16
        elif a.startswith("--jobs="):
            try:
                jobs = max(1, int(a.split("=", 1)[1]))
            except ValueError:
                print(f"!! --jobs 需要整数，得：{a!r}，回退默认 16")
                jobs = 16

    # ── 🔴 修B（2026-11-13 · 主人 m0closeout「以后也这么长时间怎么办」）：全局墙钟看门狗
    #    病症：`--closeout` 265 器，最慢单器 110s，撞重负载时结果缓冲不刷新 → 日志停在
    #      表头像死机；实测空载 600s 都跑不完（EXIT=124 被 timeout 掐）。
    #    修法：给整轮回归一个**全局墙钟上限**（默认 900s）。超时即停、如实报出
    #      「哪些器未跑完」（单列 WALLCUT，⛔ 不算 PASS 也不算 FAIL），⛔ 不静默装作全绿。
    #    ⭐ 判据 35ss：这是「何时停」的护栏，⛔ 不以降频代替修器——慢器仍要靠修 A 缓存治本。
    WALL_DEFAULT = 900
    wall_limit = float(WALL_DEFAULT)
    for i, a in enumerate(args):
        if a == "--wall" and i + 1 < len(args):
            try:
                wall_limit = max(10.0, float(args[i + 1]))
            except ValueError:
                print(f"!! --wall 需要秒数，得：{args[i+1]!r}，回退默认 {WALL_DEFAULT}s")
                wall_limit = float(WALL_DEFAULT)
        elif a.startswith("--wall="):
            try:
                wall_limit = max(10.0, float(a.split("=", 1)[1]))
            except ValueError:
                print(f"!! --wall 需要秒数，得：{a!r}，回退默认 {WALL_DEFAULT}s")
                wall_limit = float(WALL_DEFAULT)

    # ⭐ 2026-10-26 加（主人 m02026「缩短回归时长 ＋ 限定触发时机」）：
    #    ① `--only <pat[,pat]>` 定向跑——按 `file`／`desc` **子串**匹配（忽略大小写），
    #       命中即跑，且**绕过 kind/tier 过滤**（定向是人的显式指令，不再二次筛选）。
    #    ② 登记表条目可标 `"tier": "closeout"`／`"tier": "slow"` ⇒ 默认跳过：
    #       · closeout ＝ 元判据／环境探测／收尾自检（几十秒级，收尾必须知道）
    #       · slow     ＝ 真机探针／重资产扫描（十秒~分钟级，只在明确要验真机/资产时跑）
    #       `--closeout` 含 closeout；`--slow` 含 slow **且含 closeout**；`--all` 全含。
    #    ⚠️ 分档只改「何时跑」；⛔ 不改任何 ok_rc/review_rc 语义、⛔ 不以降频代替修器（35ss）。
    #    🔴 2026-10-29 修（主人 m02297 第①条）：`--only` **可重复**，多值须累加不覆盖。
    #       旧写法在循环里 `only_patterns = [...]` 赋值 ⇒ 最后一个 `--only` 把前面全吃掉，
    #       实测三个片段只跑 1 个器（静默漏跑 ⇒ 假绿）。解析逻辑抽成 `parse_only_patterns()`，
    #       自检：`python tools/run_checks.py --selftest-only`（10 例，含重复/逗号/笔误）。
    only_patterns = parse_only_patterns(args)
    include_slow = ("--slow" in args) or include_all
    include_closeout = ("--closeout" in args) or include_slow

    # ⭐ 2026-10-27（判据 35wk·补2）：把「本轮跑的是哪一档」**传给子进程**
    #    （`YYZA_RUN_TIER` ∈ only／gate_only／default／closeout／slow）。
    #    动机：分档相关的器需要按档调自己的深度（首用＝`check_tier_parity.py` 的抽样数：
    #    快循环 3 个、默认 6 个、收尾 10 个）。⛔ 不去 checkers.json 里再加一条
    #    同文件不同 args 的双登——那会让「同一器两种口径」的计数与耗时都翻倍。
    #    ⚠️ 只影响读数深度，⛔ 不改任何 ok_rc/review_rc 语义。
    _tier_name = ("only" if only_patterns
                  else "slow" if include_slow
                  else "closeout" if include_closeout
                  else "gate_only" if gate_only
                  else "default")
    CHILD_ENV["YYZA_RUN_TIER"] = _tier_name
    # ⭐ 2026-10-27（判据 35wk·补5）：把**并发度**也传给子进程（`YYZA_RUN_JOBS`）。
    #    动机：子器自己的「总预算」若是个常量，就会和本进程的并发度脱钩——
    #    16 路并发时子器的墙钟被抢得最狠，却仍在用同一个预算 ⇒ 要么顶穿父超时、
    #    要么白白少抽。让子器按 `YYZA_RUN_JOBS` 自适应（首用＝`check_tier_parity.py`）。
    CHILD_ENV["YYZA_RUN_JOBS"] = str(jobs)

    targets = []
    # 🔴 2026-10-29（主人 m02427 第③条）：片段级零命中必须显式拦下 —— 写错片段名时
    #    旧行为是「照常跑剩下的、汇总照样 PASS」，人以为验过了。rc=2 与「没匹配」同码，
    #    但消息里点名是**哪**个片段没命中（一条命令里错一个也别放过）。
    if only_patterns:
        _miss = unmatched_patterns(only_patterns, checkers)
        if _miss:
            print("⛔ --only 片段未命中任何检查器：%s"
                  % "、".join(_miss))
            print("   ⛔ 别当成「已经跑过」；查登记表：python tools/run_checks.py --list")
            return 2
    for e in checkers:
        k = e["kind"]
        if only_patterns:
            blob = (str(e.get("file", "")) + " " + str(e.get("desc", ""))).lower()
            if any(p in blob for p in only_patterns):
                targets.append(e)
            continue
        # 默认只跑 gate + screen：
        #   · legacy = 一次性/已被取代
        #   · accept = 依赖真机截图产物的验收器（无产物时 FAIL 属预期，非代码缺陷）
        # 两者都只在 --all 时纳入，避免「假红灯」淹没真问题。
        if k in ("legacy", "accept") and not include_all:
            continue
        if gate_only and k != "gate" and e.get("tier") != "fast":
            # ⚠️ tier="fast" 的 screen 器在快档也跑（判据 36ad）：
            #    它们 rc=1 仍只算 REVIEW、不升级为硬拦，语义不变。
            continue
        # ⭐ 分档（tier=closeout／tier=slow）：默认跳过 —— 见上方 300 行的口径注释。
        if e.get("tier") == "slow" and not include_slow:
            continue
        if e.get("tier") == "closeout" and not include_closeout:
            continue
        targets.append(e)

    if not targets:
        print("⛔ 没有匹配的检查器（检查 --only 片段 / 登记表 " + REGISTRY + "）")
        return 2

    # ── 判据 29ey·补9（2026-10-26 主人 m02426「不要每个任务都跑一遍全量回归」）：
    #    全量/慢档**只在交付·收尾跑一次**；任务内的改动循环一律 --only／--gate-only。
    #    ⛔ 只提醒、不改语义（该跑的照样跑完）；**--quiet 也印**（否则常驻规则只在完整模式可见）。
    if include_closeout or include_slow:
        print(f"   ⏱ 全量档{'＋慢档' if include_slow else ''}：按口径**只在交付/收尾跑一次**；"
              "任务内循环请用 `--only <file|用途片段>` 或 `--gate-only`。")
    if not quiet:
        _scope_bits = []
        if gate_only:
            _scope_bits.append("仅门禁")
        if include_all:
            _scope_bits.append("含 legacy/accept")
        if only_patterns:
            _scope_bits.append("定向 " + ",".join(only_patterns))
        if not include_closeout and not only_patterns:
            _scope_bits.append("不含收尾档")
        if not include_slow and not include_all and not only_patterns:
            _scope_bits.append("不含慢档")
        _scope_bits.append(f"墙钟上限 {wall_limit:.0f}s")
        print("=" * 118)
        print(f"《有翼之暗》一键回归   （{len(targets)} 个检查器"
              + (f" · {' · '.join(_scope_bits)}" if _scope_bits else "")
              + "）")
        print("=" * 118)
        print("", flush=True)   # 修B：表头立即刷新，别让人以为卡在启动
        # ── 判据 29ey·补9（2026-10-26 主人 m02426「不要每个任务都跑一遍全量回归」）：
        #    全量/慢档**只在交付·收尾跑一次**；任务内的改动循环一律 --only／--gate-only。
        #    ⛔ 这里只提醒、不改语义（该跑的照样跑完）。
        if include_closeout or include_slow:
            _why = "＋慢档" if include_slow else ""
            print(f"   ⏱ 全量档{_why}：按口径**只在交付/收尾跑一次**；"
                  "任务内循环请用 `--only <file|用途片段>` 或 `--gate-only`。")
            print("─" * 118)

    rows = []
    t_all = time.time()
    icon_map = {"PASS": "✅", "REVIEW": "🔍", "ENV": "🟡", "FAIL": "❌",
                "CRASH": "💥", "SKIP": "⏭️", "WALLCUT": "⏱️"}   # 修B：墙钟超时未跑完
    # ── 判据 35ss·补3（2026-10-25）：**试过把元门禁 ⑤ 段的 98 个对照拆进本文件的 worker 池**
    #    （`--flatten-gate-controls` ＋ 元门禁的 `--emit-controls`／`--child-results`），
    #    机制等价（FAIL 集合与 rc 逐条一致）但墙钟 **3/3 不更快**（base 15.8/15.9/16.7s ↔
    #    扁平 21.5/17.2/37.7s）⇒ **已撤除，只留本条记录**。⭐ 原因＝摊进同一个池没减少超订
    #    （对照自身还起子进程，重活 8.7s/8.8s 始终在关键路径）。⇒ 提速只能把各检查器本身改快。
    if jobs == 1 or len(targets) <= 1:
        # 串行路径：与旧行为完全一致，便于调试
        _wallcut_serial = []   # 修B：墙钟超时未跑完的器
        for e in targets:
            # 修B：跑之前先看墙钟，超了就别再起下一个（当前这个跑完即停）
            if time.time() - t_all > wall_limit:
                _wallcut_serial.append(e)
                continue
            st, rc, dt, tail = run_one(e)
            rows.append((e, st, rc, dt, tail))
            if quiet:
                continue
            icon = icon_map.get(st, "?")
            print(f"{icon} {st:6} rc={str(rc):>7} {dt:>5.1f}s  {e['file']:36} {tail[:58]}",
                  flush=True)   # 修B：逐器刷新，不再攒缓冲
        # 修B：把墙钟超时未跑完的器记成 WALLCUT，如实进 rows（不算 PASS 也不算 FAIL）
        for e in _wallcut_serial:
            rows.append((e, "WALLCUT", None, 0.0, f"全局墙钟 {wall_limit:.0f}s 超时，未跑（⛔ 不算 PASS 也不算 FAIL）"))
    else:
        # 并行路径：ThreadPoolExecutor，结果按 targets 顺序排序后输出
        # 🔴 2026-10-26 加（判据 29ey·补8）：**LPT 调度**——按上次实测耗时**降序**提交。
        #   默认按登记表顺序提交时，最慢的 `check_lint.py`（引擎 lint ≈3.2s）常被排到
        #   后半段才开跑 ⇒ 尾巴决定墙钟。降序提交让长任务先占 worker（⛔ 不改任何判定）。
        #   耗时缓存落 OS 临时目录（⛔ 不进仓、不改 git status）；缺失按 0 排（＝原顺序）。
        _est = _load_time_cache()
        _order = sorted(range(len(targets)),
                        key=lambda i: -float(_est.get(targets[i]["file"], 0.0)))
        results = {}
        _wallcut_par = []   # 修B：墙钟超时未提交的器
        with ThreadPoolExecutor(max_workers=min(jobs, len(targets))) as pool:
            future_to_idx = {}
            # 修B：提交阶段就查墙钟——超了就不再提交新任务，已提交的让它们跑完
            for i in _order:
                if time.time() - t_all > wall_limit and future_to_idx:
                    # 已有任务在跑，剩余的标记 WALLCUT（不再提交）
                    _wallcut_par.append(targets[i])
                else:
                    future_to_idx[pool.submit(run_one, targets[i])] = i
            # 修B：等待阶段也查墙钟——原裸 as_completed 会无限阻塞：提交阶段超时后
            #   停止提交新任务，但已提交慢任务（最慢器 110s）还在跑，主进程卡在等待循环。
            #   → as_completed 带剩余预算超时，超时捕 TimeoutError ⇒ os._exit 强制退。
            #   ⚠️ 必须 os._exit：with __exit__ 会 shutdown(wait=True) 等所有非 daemon
            #   worker 跑完（最慢器 110s）⇒ 普通 return/raise 照样卡满 timeout。先 flush
            #   输出再强制退，绕过 __exit__ 与线程汇合，真正在 wall_limit 处断。
            try:
                for fut in as_completed(future_to_idx,
                                        timeout=max(1.0, wall_limit - (time.time() - t_all))):
                    i = future_to_idx[fut]
                    results[i] = fut.result()
            except TimeoutError:
                # 等待阶段超时：未返回器记 WALLCUT，打印结果后 os._exit(4) 强制退
                rows = []
                for i2, e in enumerate(targets):
                    if i2 in results:
                        rows.append((e,) + results[i2])
                    else:
                        rows.append((e, "WALLCUT", None, 0.0,
                                     f"全局墙钟 {wall_limit:.0f}s 超时，未跑（⛔ 不算 PASS 也不算 FAIL）"))
                _wall_exit = 4
                if any(r[1] == "FAIL" for r in rows):
                    _wall_exit = 1
                if not quiet:
                    for e, st, rc, dt, tail in rows:
                        icon = icon_map.get(st, "?")
                        print(f"{icon} {st:6} rc={str(rc):>7} {dt:>5.1f}s  {e['file']:36} {tail[:58]}",
                              flush=True)
                sys.stdout.flush(); sys.stderr.flush()
                os._exit(_wall_exit)
        # 结果按 targets 顺序排序后输出；未跑的器补 WALLCUT
        rows = []
        for i, e in enumerate(targets):
            if i in results:
                rows.append((e,) + results[i])
            else:
                rows.append((e, "WALLCUT", None, 0.0,
                             f"全局墙钟 {wall_limit:.0f}s 超时，未跑（⛔ 不算 PASS 也不算 FAIL）"))
        _save_time_cache([r for r in rows if r[1] != "WALLCUT"])
        if not quiet:
            for e, st, rc, dt, tail in rows:
                icon = icon_map.get(st, "?")
                print(f"{icon} {st:6} rc={str(rc):>7} {dt:>5.1f}s  {e['file']:36} {tail[:58]}",
                      flush=True)   # 修B：逐器刷新

    # ── 🔴 2026-10-26 新增（判据 35ss·补4）：**内存压力假红**自动串行重试 ────────────
    #   病症（本轮实证）：并发 16 跑默认档、同时另一条回归/探针也在跑 ⇒
    #   `check_big_files.py`／`check_nohu_dlc.py`／`check_bg_visibility.py`／
    #   `check_audio_mixers.py`／`ctrl_audio_diagnostics_loudness.py` 等重扫描器返回
    #   `MemoryError`／`lost sys.stderr`（解释器在 import/解码期就崩）⇒ **假红**。
    #   判据：⛔ 只对「内存/解释器崩解」这几种 tail／退出码形态重试一次，且**串行**（池已空）；
    #   （2026-11-19 续）退出码 0xC000012D／0xC0000005 即便 tail 为空也算崩溃型假红。
    #   ⛔ 绝不重试真 FAIL（那会掩盖缺陷）、⛔ 不改任何 ok_rc/review_rc 语义。
    mem_retry = []
    rows, mem_retry = retry_memory_false_reds(rows, quiet)

    dt_all = time.time() - t_all
    if not quiet:
        print("=" * 118)

    fails = [(e, st, rc, t) for e, st, rc, d, t in rows if st in ("FAIL", "CRASH")]
    reviews = [(e, st, rc, t) for e, st, rc, d, t in rows if st == "REVIEW"]
    envs = [(e, st, rc, t) for e, st, rc, d, t in rows if st == "ENV"]
    passes = [r for r in rows if r[1] == "PASS"]

    # ── 🔴 2026-10-25 新增（判据 35ra／35ss 族）：「并行在途」判别 ────────────────
    #   病症（本轮实证）：这三条**单跑全绿、全量必红** ——
    #     `check_gen_drift` 单跑 rc=0「✅ 无漂移 11」，全量 rc=1；
    #     `check_registry_commit` 单跑 rc=0「本批无新建器 ⇒ 不适用」，全量 rc=1；
    #     `_verify_progress_doc` 单跑连跑 3 次都是 **rc=3**（其 rc 语义＝**漂移处数**，
    #       见 `tools/_verify_progress_doc.py:10` 自述），全量那一轮却是 **rc=7**。
    #   根因：它们把**磁盘瞬时状态**（生成物 md5／git 登记／看板行号）当判据，
    #     而本项目**长期多会话并行**，`run_checks` 默认 16 线程跑（:234）＋别处会话正在写盘
    #     ⇒ 读到「写了一半」的中间态。⛔ 不是检查器失效，也不是真违规。
    #   判法选择（⛔ 不用「git 有未提交改动就降级」——本仓几乎时刻有未提交改动，
    #     那样做等于把这三条**永久关掉**，真漂移再也发现不了）：
    #     **串行复跑自证** —— 全量里 FAIL 的，串行单独再跑一次；复跑落回 ok_rc ⇒
    #     判定为「并行在途」改列 REVIEW（附证据），复跑仍红 ⇒ **保持 FAIL**。
    #   这样：假红被降级，真红一条不漏，且判定依据写在输出里可复核。
    _FLAKY = frozenset(("check_gen_drift.py", "check_registry_commit.py",
                        "_verify_progress_doc.py"))
    _rechecked = []
    _healed = []
    _heal_refused = []
    if jobs != 1 and fails:
        for e, st, rc, t in list(fails):
            if e["file"] not in _FLAKY:
                continue
            st2, rc2, _d2, t2 = run_one(e)          # 串行、独占重跑一次
            if st2 == "PASS":
                fails.remove((e, st, rc, t))
                note = (f"[并行在途·已复跑] 全量 rc={rc} → 串行单跑 rc={rc2} 通过"
                        f"｜原读数：{t[:60]}")
                reviews.append((e, "REVIEW", rc2, note))
                _rechecked.append((e["file"], rc, rc2))
                continue
            # 🔴 2026-10-27（判据 35wk·补4）：串行复跑**仍**红，且形态是 AUTO-INDEX
            #    （MEMORY_DETAIL 节索引滞后）⇒ 真修一次再复跑。见模块级注释。
            handled, rc3, note3 = maybe_autoheal_gen_drift(e, t)
            if handled:
                fails.remove((e, st, rc, t))
                reviews.append((e, "REVIEW", rc3, note3))
                if str(note3 or "").startswith("[拒绝自愈"):
                    _heal_refused.append((e["file"], rc, note3))
                else:
                    _healed.append(heal_record(e["file"], rc, rc3))

    if _rechecked or _healed:
        print()
    if _rechecked:
        print("🔁 并行在途判别（串行复跑通过 ⇒ 改列 REVIEW，⛔ 不当真违规）：")
        for f, rc_a, rc_b in _rechecked:
            print(f"   {f}  全量 rc={rc_a} → 串行 rc={rc_b} PASS")
    if _heal_refused:
        print("🚧 自愈被拒（产物在工作区有未提交改动 ⇒ ⛔ 未跑 --fix，已降级 REVIEW —— 判据 35lt·补）：")
        for _f, _rc_a, _note in _heal_refused:
            print(f"   {_f}  原 rc={_rc_a}｜{_note}")
    if _healed:
        print("🔧 AUTO-INDEX 自动自愈（多会话追加导致节索引滞后 ⇒ 已重建并复跑）：")
        for _h in _healed:
            print(f"   {_h['file']}  全量 rc={_h['was']} → 已跑 --fix 重建节索引 → 复跑 rc={_h['now']} PASS")

    _noted = []
    for _e, _st, _rc, _d, _t in rows:
        for _seg in (_t or "").split(" | "):
            _seg = _seg.strip()
            if _seg.startswith("NOTE:"):
                _noted.append((_seg[len("NOTE:"):].strip(), _e["file"]))

    n_arch = archive_region_count()
    scope = (f"{len(targets)} 个检查器{' · 仅门禁' if gate_only else ''}"
             f"{' · 含 legacy/accept' if include_all else ''}"
             f"{' · 定向 ' + ','.join(only_patterns) if only_patterns else ''}"
             f"{' · 含收尾档' if (include_closeout and not only_patterns) else ''}")
    _wallcuts = [(e, st, rc, t) for e, st, rc, d, t in rows if st == "WALLCUT"]
    print(f"✅ PASS {len(passes)}   🔍 REVIEW {len(reviews)}   "
          f"🟡 ENV {len(envs)}   ❌ FAIL {len(fails)}"
          + (f"   ⏱️ WALLCUT {len(_wallcuts)}" if _wallcuts else "")
          + f"   总耗时 {dt_all:.1f}s"
          + (f"   （{scope}｜--quiet 摘要模式）" if quiet else "")
          + (("  📝 备注 " + str(len(_noted)) + " 条") if _noted else ""))
    # ── ⏱ 慢器清单（2026-10-29 加 · 主人点名「13 个收尾器看不出谁最慢」）──────
    #    只在「跑到了慢器」时打印：--closeout / --all / --slow / 定向 --only。
    #    ⛔ 日常档不打印（那时根本没收尾器参与，印了是噪声）。
    #    ⛔ 只报读数，不改任何判定/退出码（判据 35ss：分档只改「何时跑」）。
    _ran_slow = any((e.get("tier") in ("closeout", "slow")) for e, _s, _r, _d, _t in rows)
    if _ran_slow and rows:
        _top = sorted((r for r in rows if r[3] > 0), key=lambda r: -r[3])[:8]
        if _top:
            print("⏱ 最慢 %d 个（本轮实测；⛔ 仅读数，不影响判定）:" % len(_top))
            for e, st, rc, dt, tail in _top:
                _tier = e.get("tier") or "default"
                print("   %5.1f s  %-38s tier=%s  rc=%s"
                      % (dt, e["file"], _tier, rc))
            # ⚠️ 并行时「各器耗时之和」会**大于墙钟**（多进程重叠）⇒ ⛔ 不能拿它算占比，
            #    否则会出现 >100% 的荒谬读数（本轮实测 117%，即此坑）。
            #    ✅ 改为报「串行和」与「墙钟」，并明确两者关系，⛔ 不做百分比换算。
            _slow_sum = sum(r[3] for r in rows if (r[0].get("tier") in ("closeout", "slow")))
            _serial = sum(r[3] for r in rows)
            print("   └ 收尾/慢档串行和 %.1f s ｜ 全部器串行和 %.1f s ｜ 墙钟 %.1f s"
                  "（并行多进程重叠 ⇒ 串行和 > 墙钟属正常，⛔ 勿当异常）"
                  % (_slow_sum, _serial, dt_all))
            _to = [r[0]["file"] for r in rows if str(r[2]) == "TIMEOUT"]
            if _to:
                print("   ⚠️ 本轮超时 %d 个（⛔ 是「超时」不是「慢」，须单独看）: %s"
                      % (len(_to), ", ".join(_to)))

    # 🗂 归档区存量（判据 35wm）：只报数字，⛔ 不判超期、⛔ 不改退出码。
    if n_arch:
        print(f"🗂 归档区：`tools/_archive_bak_*/` 共 **{n_arch}** 项"
              f"（已搬走的备份存量，⛔ 不是新违规；超期判定归 `check_archive_expiry.py`）")

    # ── 📝 备注块（2026-10-27 加 · 判据 35vs）──────────────────────────────
    #   病症：检查器「有候选」与「本来就没候选」在摘要里长得一样 ——
    #     例：`check_ctrl_mirror_census.py` 打印「18 对已裁定无害｜待查 0」，rc=0；
    #     而「一次都没跑过」也是 rc=0。摘要只剩 `✅ PASS rc=0`，人看不出谁在守着。
    #   做法：检查器把话说成一行 `NOTE: …`（⛔ 必须在**末两行**内，见 :156 的 tail 取末两行），
    #     本器把这些行原样汇到「📝 备注」块 —— ⛔ 不进 fail/review/env 计数、⛔ 不改退出码。
    if _noted:
        print()
        print("📝 备注（检查器自报的事实，⛔ 不计入 PASS/REVIEW/FAIL、⛔ 不拦退出码）：")
        for _s, _f in _noted:
            print(f"   {_s}   [{_f}]")

    if reviews:
        print()
        print("🔍 需人工复核（退出码语义＝「有候选」，⛔ 不算失败）：")
        for e, st, rc, t in reviews:
            print(f"   rc={rc}  {e['file']}")
            if not quiet:
                print(f"          {t[:100]}")
            else:
                print(f"          {t[:90]}")
    if _wallcuts:
        print()
        print(f"⏱️ 墙钟超时未跑完（{len(_wallcuts)} 个 —— ⛔ 不算 PASS 也不算 FAIL，"
              "本轮结论**不完整**，须重跑或调大 --wall）：")
        for e, st, rc, t in _wallcuts:
            print(f"   {e['file']}  tier={e.get('tier') or 'default'}")
    if envs:
        print()
        print("🟡 环境不满足（判据 35st：缺依赖 ⇒ rc=3，⛔ 不计 FAIL、⛔ 不拦退出码）：")
        for e, st, rc, t in envs:
            print(f"   rc={rc}  {e['file']}")
            print(f"          {t[:90]}")
        print("   ⇒ 这些不是违规。换装了 requirements.txt 的解释器即可复跑；"
              "先 python tools/env_doctor.py【5】／tools/check_deps.py 看哪个 python 有库。")
    if fails:
        print()
        print("❌ 必须修复：")
        for e, st, rc, t in fails:
            print(f"   rc={rc}  {e['file']}")
            print(f"          {t[:100]}")

    # 📮 归改动者（判据 35lt·补3 · 主人 m03747 第①条）：过窗硬判的红灯点名归属。
    #    ⛔ 纯输出：不改计数、不改退出码、⛔ 不碰文件。
    # 判据 35lt·补4：归属名单只汇一次，打印与 --summary-json 消费同一份。
    _owner_rows = collect_overdue_owners(fails) if fails else []
    if fails:
        remind_overdue_owners(fails, quiet=quiet, rows=_owner_rows)

    # 判据 35ug·补3：行尾漂移器不论落 FAIL 还是 REVIEW（它是筛查器），
    # 都把「能批量修几个」当场算出来 —— 报数→给动作（同 35wq 口径）。
    if any(e.get("file") == "check_eol_drift.py" for e, _st, _rc, _t in (fails + reviews)):
        print("   " + eol_stale_hint())

    if as_json and not summary_json:
        print(json.dumps([{"file": e["file"], "kind": e["kind"], "status": st,
                           "rc": rc, "secs": round(d, 2), "tail": t}
                          for e, st, rc, d, t in rows], ensure_ascii=False, indent=2),
              file=_real_stdout)

    # ⭐ `--summary-json`：只给计数行（判据 35ss·补）。`serial_sum` 是**抗噪**口径
    #   （逐器耗时求和，不受并行抢机影响），分诊提速时看它比看墙钟可靠。
    if summary_json:
        print(json.dumps({
            "scope": {"checkers": len(targets), "gate_only": gate_only, "all": include_all,
                      "only": only_patterns, "closeout": include_closeout,
                      "slow": include_slow,
                      "jobs": jobs, "quiet": quiet,
                      # ⭐ 35wk·补2：本轮档位名（子进程经 `YYZA_RUN_TIER` 收到同一值）
                      "run_tier": _tier_name,
                      # ⭐ 35ss·补4：内存压力假红重试记录（空数组＝本跑没有需要重试的）
                      "mem_retry": [{"file": f, "was": a, "now": b} for f, a, b in mem_retry],
                      # ⭐ 35wk·补4：AUTO-INDEX 型漂移的自愈记录（空数组＝本跑没自愈过）
                      #   🔴 2026-10-27 修：曾按 4 元组解包、实际存 3 元组 ⇒ 只有
                      #   「真的自愈过」时才 ValueError（空列表不显形）⇒ 改 dict，⛔ 别再按位置解包。
                      "autoheal": list(_healed),
                       "autoheal_refused": [{"file": f, "was": w, "note": n}
                                           for f, w, n in _heal_refused]},
            "counts": {"pass": len(passes), "review": len(reviews),
                       "env": len(envs), "fail": len(fails)},
            "archive_region": n_arch,
            "secs": round(dt_all, 1),
            "serial_sum": round(sum(r[3] for r in rows), 1),
            "fails": [{"file": e["file"], "rc": rc, "tail": t[:160]}
                      for e, st, rc, t in fails],
            "reviews": [e["file"] for e, st, rc, t in reviews],
            "envs": [e["file"] for e, st, rc, t in envs],
            # ⭐ 35lt·补4：📮 归属名单给机器（空数组＝本跑没有「过窗＋未提交」红灯）
            "owners": [{"file": rel, "age_min": (None if a is None else round(a, 1)),
                        "checker": who} for rel, a, who in _owner_rows],
            # ⭐ 35lt·补9·补2（2026-11-02 · 主人 m06202③）：未分类红对照的名单
            #   —— `is_control_defect` 的 fail-closed 兜底（判据 35jf）仍在，攒几次
            #   就能看到「还有多少对照没归类」。
            "unclassified": [{"checker": k, "items": v}
                             for k, v in _UNCLASSIFIED_OF.items() if v],
            "exit": 1 if fails else 0,
        }, ensure_ascii=False), file=_real_stdout)

    # ── 软提醒：本轮教训是否沉淀？（2026-10-10 主人裁定 · ⛔ 不阻塞、不改退出码）──
    remind_lesson_sink(quiet)
    # ── 软提醒：MEMORY.md 余量是否告急？（2026-10-29 · 判据 35wr·补2 · ⛔ 同样不阻塞）──
    remind_mem_headroom(quiet)
    # ── 软提醒：备份是否该归档了？（2026-10-27 · 判据 35wh · ⛔ 同样不阻塞）──
    #    ⚠️ 只在 `--gate-only` / 收尾档提醒：`--only` 是任务内循环（实测 0.4s），
    #       为 0.3s 的目录遍历拖慢它不划算，且那条路径上人不打算提交（判据 35wh）。
    if not only_patterns:
        remind_bak_archive(quiet)
        # ── 软提醒：规模断言白名单是否失效/超期？（2026-10-29 · 主人 m00732 第①条 · ⛔ 不阻塞）──
        remind_scale_allow(quiet)
        # ── 软提醒：放行表是否老化/失责？（2026-11-03 · 主人 m01068 第②③条 · ⛔ 不阻塞）──
        remind_allow_aging(quiet, strict=include_closeout)

    print()
    if fails:
        print(f"⛔ 回归未通过（{len(fails)} 个门禁 FAIL）——按 35ac「任务完成判据」，"
              f"⛔ 不可带着红灯进下一项。")
        return 1
    if _wallcuts:
        # 修B：墙钟超时 ⇒ 本轮结论**不完整**。⛔ 不许报「全绿 return 0」（会掩盖未跑完的器）。
        # 用 rc=4（⭐ 与 rc=3=ENV 区分；判据 35st 的 ENV 只在登记表 env_rc 里声明）。
        print(f"⏱️ 回归**未跑完**（全局墙钟 {wall_limit:.0f}s 到期，{len(_wallcuts)} 个器未执行）"
              "——⛔ 不是全绿，也不算 FAIL；请重跑（可用 --wall 调大，或 --only 定向补跑）：")
        print("   " + "、".join(e["file"] for e, *_ in _wallcuts))
        return 4
    print("✅ 全部门禁 PASS"
          + (f"（{len(reviews)} 个筛查器有候选，须人工复核）" if reviews else "")
          + (f"（{len(envs)} 个环境不满足已跳过：缺依赖，⛔ 非违规）" if envs else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
