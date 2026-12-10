#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_tmp_script_lifetime.py —— 「`tools/_tmp_*` 一次性脚本的存活期」筛查器（判据 35vy）

问题（2026-10-28 主人 m01387 ⑤ 点名）：
    `tools/` 根躺着大量 `_tmp_*` 一次性脚本——**跑了就忘、谁也不埋**。实证：磁盘上 **63 个**，
    其中**只有 2 个进过 git**（`_tmp_rp3fix_verify_20261016.py`／`_tmp_trigaudit_20261016.py`），
    其余 61 个既没跟踪、也**被 `.gitignore` 吃掉** ⇒
      · `git status` 里看不见（所以没人顺手清理）
      · 判据 35ws 的 `check_untracked_abandon.py` 也看不见（它取的是 `--exclude-standard` 之后的清单）
    ⇒ 这就是「只管生不管埋」：**没有到期机制的地方，就是会持续膨胀的地方**。

口径（三档，按 mtime 距今；目录按其**最新**文件计）：
    · ≤ 7 天   —— 新鲜（可能在用）⇒ ⛔ 不点名
    · 7 ~ 30 天 —— 观察期 ⇒ 只报数
    · > 30 天  —— **弃项候选**（`STALE_DAYS`）⇒ 逐条点名，rc=1 进 REVIEW
    另有**总量护栏** `CAP_ITEMS`：`_tmp_*` 总量超过 50 个 ⇒ 即使全都新鲜也算 REVIEW
    （膨胀本身就是问题：根目录是给人看的，不是缓冲池）。

⛔ 本器只**报告**，绝不删除、绝不搬动（判据 35ba：建议≠动手；退役走 `tools/trash_retire.py` 或
   按《文件存放规范》§六 移进 `tools/_archive_products_<日期>/`，两者都要主人点头）。

用法：
    python tools/check_tmp_script_lifetime.py             # 扫描 tools/ 顶层 `_tmp_*`
    python tools/check_tmp_script_lifetime.py --selftest   # 自检（注入式夹具，⛔ 不碰真仓库文件）
    python tools/check_tmp_script_lifetime.py --json
退出码：0＝全部新鲜且未超量；1＝有弃项候选或超量（REVIEW）；2＝用法错；3＝ENV（tools/ 不存在）
"""
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")            # check_encoding_guard 核 B（判据 35ld）

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WATCH_DAYS = 7.0                                    # 新鲜 / 观察期的分界
STALE_DAYS = 30.0                                   # 弃项候选的到期线
CAP_ITEMS = 50                                      # 总量护栏：超过就 Review（根目录不是缓冲池）
CAP_WARN_RATIO = 0.20                               # 余量 ≤ 护栏的 20% ⇒ 摘要行提前提醒（判据 35vy·补）
PREFIX = "_tmp_"                                    # 射程＝tools/ 顶层以 `_tmp_` 开头的条目
EXCLUDE_DIR_MARKERS = ("_archive_", ".trash", "probes_archive", "_ctrl_samples")


def classify_tmp(rows, now=None, watch_days=WATCH_DAYS, stale_days=STALE_DAYS):
    """把 `[(rel, mtime_epoch)]` 分档 ⇒ `{"fresh": [(rel, days)], "watching": [...], "stale": [...]}`。

    纯函数（便于对照注入 `now`）。🔴 分档用**未取整**的天数（判据 35ws 踩过：先 `round(d,1)`
    再比较，会把「30 天 40 分」四舍五入回「30.0 天」而错判回观察期）。
    缺 mtime／mtime 在未来 ⇒ 归 watching 且 days=None（时间不可信时按「不知道」处理，判据 35pd）。
    """
    _now = time.time() if now is None else float(now)
    out = {"fresh": [], "watching": [], "stale": []}
    for rel, mt in rows:
        days = None
        raw_days = None
        try:
            if mt is not None and float(mt) <= _now:
                secs = _now - float(mt)
                raw_days = secs / 86400.0               # 🔴 比较用未取整值
                days = round(raw_days, 1)               # ⛔ days 只用于显示
        except (TypeError, ValueError):
            raw_days = days = None
        if raw_days is None:
            out["watching"].append((rel, None))
        elif raw_days <= watch_days:                    # 闭区间：恰 7 天仍算新鲜
            out["fresh"].append((rel, days))
        elif raw_days <= stale_days:                    # 闭区间：恰 30 天仍是观察期（尚未到期）
            out["watching"].append((rel, days))
        else:
            out["stale"].append((rel, days))
    out["stale"].sort(key=lambda x: -(x[1] or 0.0))
    out["watching"].sort(key=lambda x: -(x[1] or 0.0))
    return out


def cap_state(n, cap=CAP_ITEMS):
    """总量护栏 ⇒ `(over, msg)`。纯函数，便于对照注入。"""
    n = int(n or 0)
    cap = int(cap or 0)
    if n > cap:
        return True, "⛔ `_tmp_*` 总量 %d 个 > 护栏 %d ⇒ 根目录已变缓冲池（与「是否新鲜」无关）" % (n, cap)
    return False, "✅ `_tmp_*` 总量 %d 个 ≤ 护栏 %d" % (n, cap)


def resolve_cap(env=None):
    """护栏总量可被 `YYZA_TMP_CAP` 覆盖（2026-10-29 主人 m01785 ⑤）。

    ⛔ 非法值/<=0 ⇒ 回落到 `CAP_ITEMS`（静默用 0 会让「全绿」变假绿）。
    """
    env = os.environ if env is None else env
    raw = env.get("YYZA_TMP_CAP")
    if raw is None or str(raw).strip() == "":
        return CAP_ITEMS
    try:
        val = int(str(raw).strip())
    except (TypeError, ValueError):
        return CAP_ITEMS
    return val if val > 0 else CAP_ITEMS


def cap_headroom(n, cap=CAP_ITEMS):
    """距护栏还有几个 ⇒ `(remaining, level)`；level ∈ ok／near／over。

    `near`＝余量 ≤ max(1, 20% 护栏)（默认 50 ⇒ 余量 ≤10 就提醒），目的是**不必每次都手看**：
    量要涨到护栏前，摘要行就已经在说话了。
    """
    n = int(n or 0)
    cap = max(1, int(cap or 1))
    remaining = cap - n
    if remaining < 0:
        return remaining, "over"
    near_band = max(1, int(round(cap * CAP_WARN_RATIO)))
    return remaining, ("near" if remaining <= near_band else "ok")


SESSION_ROOT = os.path.join(os.path.expanduser("~"), ".dsh", "sessions")
# DSH 会话目录名里的 `~6709~7FFC~...` ＝去掉连字符的 UUID（4 位 hex 一组）。
# 🔴 必须用**前瞻**（`(?=[~-])`）而不是把尾随分隔符吃进匹配 —— 否则相邻段会被跳过
#    （`~dead~beef~` 用 `~([0-9A-Fa-f]{4})~` 只能匹配到 `dead` 和 `0000`，中间的 `beef` 丢了）。
_SESSION_DIR_RE = re.compile(r"~([0-9A-Fa-f]{4})(?=[~-])")


def session_label(dirname):
    """从 DSH 会话目录名里取短名。

    🔴 transcript 文件名恒为 `session.v4.jsonl.zstd`（**不含 id**）⇒ id 只能从目录名取。
    没有 hex 段（如 `--C-Users-...-default-workspace--`）⇒ 退回目录名前 12 个字符。
    """
    hexes = _SESSION_DIR_RE.findall(dirname)
    if hexes:
        return "-".join(hexes).lower()
    return dirname[:12].lower()


def session_labels(root=None):
    """扫 DSH 会话 transcript ⇒ `[(mtime, 短名)]`（按 mtime 升序）。

    每个会话目录取**最新** transcript 的 mtime。⛔ 扫不动／目录不存在／没有 transcript
    ⇒ `[]`（调用方降级为「不归属」，⛔ 不猜、不编）。
    """
    root = root or SESSION_ROOT
    out = []
    if not os.path.isdir(root):
        return out
    newest = {}
    for dirpath, _dirnames, filenames in os.walk(root):
        top = os.path.relpath(dirpath, root).split(os.sep)[0]
        if top == ".":
            continue
        for fn in filenames:
            if not fn.endswith(".jsonl.zstd"):
                continue
            try:
                mt = os.stat(os.path.join(dirpath, fn)).st_mtime
            except OSError:
                continue
            if top not in newest or mt > newest[top]:
                newest[top] = mt
    for _name, _mt in newest.items():
        out.append((_mt, session_label(_name)))
    out.sort()
    return out


def attribute_session(mtime, sessions):
    """把一个 mtime 就近归给「当时在跑的会话」＝时间差最小的 transcript。

    ⛔ 启发式：transcript 的 mtime 是**最后写入**、不是创建时刻 ⇒ 调用方必须标
    「非确证」。`mtime` 缺失／会话表为空 ⇒ None（⛔ 不猜）。
    """
    if mtime is None or not sessions:
        return None
    return min(sessions, key=lambda s: abs(s[0] - float(mtime)))[1]


def tmp_entries(root=None):
    if root is None:
        root = ROOT
    """扫 `tools/` **顶层**的 `_tmp_*` 条目 ⇒ `[(rel, mtime_or_None, size, is_dir)]`。

    目录按**最新文件的 mtime** 计（一个 40 天前的目录里若有昨天刚写的文件，就不该判弃项）。
    取不到 `tools/` ⇒ None（＝ENV，⛔ 别当「零候选」）。
    """
    base = os.path.join(root, "tools")
    if not os.path.isdir(base):
        return None
    out = []
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return None
    for name in names:
        if not name.startswith(PREFIX):
            continue
        p = os.path.join(base, name)
        rel = "tools/" + name
        if any(m in p.replace("\\", "/") for m in EXCLUDE_DIR_MARKERS):
            continue
        try:
            st = os.stat(p)
        except OSError:
            out.append((rel, None, 0, os.path.isdir(p)))
            continue
        if os.path.isdir(p):
            size, newest = 0, st.st_mtime
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = [d for d in dirnames if not any(m in d for m in EXCLUDE_DIR_MARKERS)]
                for fn in filenames:
                    fp = os.path.join(dirpath, fn)
                    try:
                        fst = os.stat(fp)
                    except OSError:
                        continue
                    size += fst.st_size
                    newest = max(newest, fst.st_mtime)
            out.append((rel, newest, size, True))
        else:
            out.append((rel, st.st_mtime, st.st_size, False))
    return out


def scan(root=None):
    if root is None:
        root = ROOT
    """返回 `(payload, rc)`；payload 带三档明细，便于 `--json` 与对照消费。"""
    entries = tmp_entries(root)
    if entries is None:
        return {"error": "扫不到 tools/ 目录"}, 3
    rows = [(rel, mt) for rel, mt, _sz, _d in entries]
    payload = classify_tmp(rows)
    sizes = {rel: sz for rel, _mt, sz, _d in entries}
    payload["sizes"] = sizes
    payload["n_total"] = len(entries)
    payload["watch_days"] = WATCH_DAYS
    payload["stale_days"] = STALE_DAYS
    # 判据 35vy·补2（2026-11-02 · 主人 m06202⑤）：给每个 `_tmp_*` 就近归一个会话
    #   （**启发式·非确证**）——transcript 的 mtime 是最后写入，⛔ 不是创建时刻。
    _sess = session_labels()
    payload["session_root"] = SESSION_ROOT
    payload["session_count"] = len(_sess)
    payload["session_attribution"] = {rel: (attribute_session(mt, _sess) or "")
                                      for rel, mt in rows}
    cap = resolve_cap()
    over, msg = cap_state(len(entries), cap)
    remaining, level = cap_headroom(len(entries), cap)
    payload["cap_items"] = cap
    payload["cap_default"] = CAP_ITEMS
    payload["over_cap"] = over
    payload["cap_message"] = msg
    payload["cap_remaining"] = remaining
    payload["cap_level"] = level
    fresh = payload.get("fresh") or []
    payload["oldest_fresh"] = fresh[-1] if fresh else None      # classify_tmp 已按天数升序
    return payload, (1 if (payload["stale"] or over) else 0)


def _selftest():
    """注入式自检：三条分档边界 ＋ 时间不可信 ＋ 总量护栏（⛔ 全程不碰真仓库文件）。"""
    print("=" * 78)
    print("check_tmp_script_lifetime.py --selftest（判据 35vy 分档口径）")
    print("=" * 78)
    now = 1_800_000_000.0
    d = 86400.0
    rows = [
        ("tools/_tmp_a_fresh.py", now - 1 * d),          # 1 天 ⇒ 新鲜
        ("tools/_tmp_b_edge7.py", now - 7 * d),          # 恰 7 天 ⇒ 仍新鲜（≤）
        ("tools/_tmp_c_watch.py", now - 8 * d),          # 8 天 ⇒ 观察期
        ("tools/_tmp_d_edge30.py", now - 30 * d),        # 恰 30 天 ⇒ 仍是观察期（≤）
        ("tools/_tmp_e_stale.py", now - 31 * d),         # 31 天 ⇒ 弃项候选
        ("tools/_tmp_f_roundtrap.py", now - (30 * d + 3600)),  # 30 天 1 小时 ⇒ 弃项（⛔ 别被 round 拉回观察期）
        ("tools/_tmp_g_future.py", now + 2 * d),         # 未来 mtime ⇒ 不可信 ⇒ 观察期
        ("tools/_tmp_h_nomtime", None),                  # 无 mtime ⇒ 观察期
        ("tools/_tmp_i_old", now - 200 * d),             # 200 天 ⇒ 弃项且排最前
    ]
    got = classify_tmp(rows, now=now)
    fresh = [r for r, _ in got["fresh"]]
    stale = [r for r, _ in got["stale"]]
    watching = [r for r, _ in got["watching"]]
    fails = []
    if fresh != ["tools/_tmp_a_fresh.py", "tools/_tmp_b_edge7.py"]:
        fails.append("新鲜档应含 a（1 天）与 b（恰 7 天），实得 %r" % (fresh,))
    if stale != ["tools/_tmp_i_old", "tools/_tmp_e_stale.py", "tools/_tmp_f_roundtrap.py"]:
        fails.append("弃项档应含 i（200 天，最前）、e（31 天）、f（30 天 1 小时），实得 %r" % (stale,))
    if sorted(watching) != ["tools/_tmp_c_watch.py", "tools/_tmp_d_edge30.py",
                            "tools/_tmp_g_future.py", "tools/_tmp_h_nomtime"]:
        fails.append("观察期应为 c（8 天）／d（恰 30 天）／g（未来）／h（无 mtime），实得 %r" % (watching,))
    if got["stale"] and got["stale"][0][1] != 200.0:
        fails.append("弃项应按天数降序，最前应为 200.0，实得 %r" % (got["stale"][0][1],))
    if (WATCH_DAYS, STALE_DAYS, CAP_ITEMS) != (7.0, 30.0, 50):
        fails.append("护栏常量应＝(7.0, 30.0, 50)，实得 (%r, %r, %r)"
                     % (WATCH_DAYS, STALE_DAYS, CAP_ITEMS))
    for n, want in ((49, False), (50, False), (51, True)):
        over, _msg = cap_state(n)
        if over is not want:
            fails.append("总量护栏 %d 个应判 over=%r，实得 %r" % (n, want, over))
    # 判据 35vy·补：护栏可覆盖（YYZA_TMP_CAP）＋提醒带三态
    for env, want in ((None, 50), ({}, 50), ({"YYZA_TMP_CAP": ""}, 50),
                      ({"YYZA_TMP_CAP": "abc"}, 50), ({"YYZA_TMP_CAP": "0"}, 50),
                      ({"YYZA_TMP_CAP": "-3"}, 50), ({"YYZA_TMP_CAP": "80"}, 80)):
        got_cap = resolve_cap(env)
        if got_cap != want:
            fails.append("resolve_cap(%r) 应为 %r，实得 %r" % (env, want, got_cap))
    for n, want_level, want_rem in ((0, "ok", 50), (39, "ok", 11), (40, "near", 10),
                                    (41, "near", 9), (50, "near", 0), (51, "over", -1)):
        rem, level = cap_headroom(n, 50)
        if (level, rem) != (want_level, want_rem):
            fails.append("cap_headroom(%d,50) 应为 (%r,%r)，实得 (%r,%r)"
                         % (n, want_level, want_rem, level, rem))
    if CAP_WARN_RATIO != 0.20:
        fails.append("提醒带比例应为 0.20，实得 %r" % (CAP_WARN_RATIO,))
    # 判据 35vy·补2（2026-11-02 · 主人 m06202⑤）：按 mtime 就近归属会话
    #   —— 🔴 反向钉：mtime 缺失／会话表为空 ⇒ **必须不归属**（⛔ 不猜）；
    #      就近口径用**非对称**取值（4.0 与 7.0），避免「两侧等距 ⇒ min 取首个」的假通过。
    if attribute_session(None, [(1.0, "aaaa0001")]) is not None:
        fails.append("mtime 缺失时必须不归属（None）")
    if attribute_session(5.0, []) is not None:
        fails.append("会话表为空时必须不归属（None）")
    _ss = [(1.0, "aaaa0001"), (9.0, "bbbb0002")]
    if attribute_session(4.0, _ss) != "aaaa0001":
        fails.append("4.0 应就近归 aaaa0001，实得 %r" % (attribute_session(4.0, _ss),))
    if attribute_session(7.0, _ss) != "bbbb0002":
        fails.append("7.0 应就近归 bbbb0002，实得 %r" % (attribute_session(7.0, _ss),))
    import tempfile
    _st = tempfile.mkdtemp(prefix="_pt_sess_")
    _sd = os.path.join(_st, "--ws-~dead~beef~0000~1111~--")
    os.makedirs(_sd)
    _sp = os.path.join(_sd, "session.v4.jsonl.zstd")
    try:
        _mt = 1_600_000_000.0
        with open(_sp, "wb") as _f:
            _f.write(b"x")
        os.utime(_sp, (_mt, _mt))
        # check_write_guard：夹具文件也必须写后自检（判据 35ug）
        if os.path.getsize(_sp) != 1:
            fails.append("夹具写入失败：session.v4.jsonl.zstd 应为 1 字节，实为 %d"
                         % os.path.getsize(_sp))
        # 🔴 transcript 文件名恒为 `session.v4.jsonl.zstd`（不含 id）⇒ 短名必须从目录名取
        _lab = session_labels(_st)
        if len(_lab) != 1 or _lab[0][1] != "dead-beef-0000-1111" or abs(_lab[0][0] - _mt) > 1e-6:
            fails.append("session_labels 夹具应得 [(1.6e9,'dead-beef-0000-1111')]，实得 %r" % (_lab,))
        if session_labels(os.path.join(_st, "nope")) != []:
            fails.append("会话目录不存在 ⇒ 必须 []（⛔ 不猜）")
        if session_label("--C-Users-84680-.dsh-bot-workspace--") != "--c-users-84":
            fails.append("目录名无 hex 段 ⇒ 应退回前 12 字符，实得 %r"
                         % session_label("--C-Users-84680-.dsh-bot-workspace--"))
    finally:
        try:
            os.remove(_sp)
        except OSError:
            pass
        os.rmdir(_sd)
        os.rmdir(_st)
    for f in fails:
        print("   ❌ " + f)
    if fails:
        print("SELFTEST FAIL")
        return 1
    print("   ✅ 新鲜（≤7 天）／观察期（含时间不可信、恰 30 天）／弃项（>30 天，降序）三档全对")
    print("   ✅ 30 天 1 小时不被 round 拉回观察期（判据 35ws 的取整陷阱）")
    print("   ✅ 总量护栏：49／50 不报、51 报；YYZA_TMP_CAP 覆盖与非法值回落（判据 35vy·补）")
    print("   ✅ 提醒带三态：余量 ≤20% 护栏 ⇒ near，超了 ⇒ over")
    print("   ✅ 归属会话（判据 35vy·补2）：就近口径＋缺失/空表不归属＋目录缺失⇒[]")
    print("SELFTEST PASS")
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        return _selftest()
    as_json = "--json" in args
    payload, rc = scan()
    if rc == 3:
        if as_json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            print("⚠️ ENV（判据 35st）：%s" % payload.get("error"))
        return 3
    if as_json:
        payload["rc"] = rc
        out = dict(payload)
        out.pop("sizes", None)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return rc
    print("`tools/_tmp_*` 存活期普查（判据 35vy）：%d 个（tools/ 顶层）" % payload["n_total"])
    print("  新鲜 ≤%.0f 天 %d 个｜观察期 %.0f~%.0f 天 %d 个｜弃项候选 >%.0f 天 %d 个"
          % (WATCH_DAYS, len(payload["fresh"]), WATCH_DAYS, STALE_DAYS,
             len(payload["watching"]), STALE_DAYS, len(payload["stale"])))
    print("  " + payload["cap_message"])
    # 判据 35vy·补（主人 m01785 ⑤）：护栏不只在「超了」那天说话——余量、最老新鲜件都摆在摘要行，
    # 免得每次都要自己去数「离 50 还有几个」。
    _rem = payload["cap_remaining"]
    _head = ("余量 %d 个" % _rem) if _rem >= 0 else ("已超 %d 个" % (-_rem))
    _suffix = ""
    if payload["cap_items"] != payload["cap_default"]:
        _suffix = "（由 YYZA_TMP_CAP 覆盖，默认 %d）" % payload["cap_default"]
    print("  📏 距护栏 %d 个%s：%s／%d%s"
          % (max(_rem, 0), "（⚠️ 已进入提醒带）" if payload["cap_level"] == "near" else "",
             payload["n_total"], payload["cap_items"], _suffix))
    print("     %s" % _head)
    if payload.get("oldest_fresh"):
        _rel, _days = payload["oldest_fresh"]
        print("     🕐 最老的新鲜件 %.1f 天：%s（再不动就要进观察期）" % (_days or 0.0, _rel))
    if payload["cap_level"] == "near":
        print("   ⚠️ 提醒带：余量 ≤ %.0f%% 护栏（判据 35vy·补）。先按 35tu 退役 / 去前缀转正，⛔ 别等超了才动。"
              % (CAP_WARN_RATIO * 100))
    # 判据 35vy·补2（2026-11-02 · 主人 m06202⑤）：给 `_tmp_*` 按 mtime 就近归一个会话
    #   —— 「这些是谁的」以前只能靠文件名猜。⚠️ **启发式·非确证**：transcript 的 mtime
    #   是**最后写入**（不是创建时刻），且会话可能并发；扫不到会话目录 ⇒ 不归属（⛔ 不猜）。
    _attr = payload.get("session_attribution") or {}
    if payload.get("watching"):
        _by = {}
        for _rel, _days in payload["watching"]:
            _by.setdefault(_attr.get(_rel) or "（不可归）", []).append(_rel)
        print()
        print("ℹ️ 观察期 %d 个 `_tmp_*` 按 mtime 就近归属会话（判据 35vy·补2 · 主人 m06202⑤ ｜ "
              "启发式·⛔ 非确证）：" % len(payload["watching"]))
        for _sid in sorted(_by):
            _rs = _by[_sid]
            print("    · %-12s ×%d：%s%s"
                  % (_sid, len(_rs),
                     "、".join(os.path.basename(r) for r in _rs[:4]),
                     "…" if len(_rs) > 4 else ""))
        if not payload.get("session_count"):
            print("    ↳ 会话目录扫不到（`%s`）⇒ ⛔ 一律「（不可归）」，不猜。"
                  % payload.get("session_root"))
    if payload["stale"]:
        print()
        print("⏰ 弃项候选（静默 >%.0f 天；⛔ 本器只报告，动手须主人点头）：" % STALE_DAYS)
        for rel, days in payload["stale"]:
            sz = payload["sizes"].get(rel, 0)
            print("   🔴 %-52s %6.1f 天  %8.1f KB" % (rel, days or 0.0, sz / 1024.0))
        print("   ⇒ 处置三选一：① 确属废料 ⇒ 主人点头后按 35tu 走 `tools/trash_retire.py`"
              " ② 还要留 ⇒ 按《文件存放规范》§六 移进 `tools/_archive_products_<日期>/`"
              " ③ 有长期价值 ⇒ 去掉 `_tmp_` 前缀转正成正式器（不许躺在临时名下当常驻）")
    if rc:
        print()
        print("RESULT: REVIEW（%d 个弃项候选；超量=%s）" % (len(payload["stale"]), payload["over_cap"]))
    else:
        print()
        print("RESULT: PASS（无静默超 %.0f 天的 `_tmp_*`，且未超总量护栏）" % STALE_DAYS)
    return rc


if __name__ == "__main__":
    sys.exit(main())
