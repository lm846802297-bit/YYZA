#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_untracked_abandon.py —— 「未跟踪脚本静默超 48 小时 ⇒ 视为弃项可接管」筛查器（判据 35ws）

问题（2026-10-28 主人 m00896 ③ 点名）：
    并行会话留下的**未跟踪** `.py` 会一直挂在 `git status` 里。别人（我）看见它只会问一句
    「是不是对方在途？」——没有任何到期机制 ⇒ **无限悬置**。
    实证：`tools/fill_nohu_audio_gaps.py` 从 10-26 00:22 挂到 10-28，**41 小时**无人认领；
    我连着两轮报告都只能写「等对方提交」，这就是判据 35wl（在途降级 30 分钟窗）之外的**长尾**。

口径（三档，按 mtime 距今）：
    · ≤30 分钟  —— 在途（与 `tools/check_write_guard.py` 的 35wl 窗口一致）⇒ ⛔ 不点名
    · 30 分钟 ~ 48 小时 —— 观察期 ⇒ 只报数，不点名
    · > 48 小时 —— **弃项可接管**（`ABANDON_HOURS`）⇒ 逐条点名，rc=1 进 REVIEW

⛔ 本器只**报告**，绝不删除、绝不 `git add`、绝不改内容——
   「可接管」＝授权判据，动手仍须主人点头（判据 35ba：建议≠动手）。

用法：
    python tools/check_untracked_abandon.py            # 扫描 tools/*.py
    python tools/check_untracked_abandon.py --selftest # 自检（注入式夹具，⛔ 不碰真仓库文件）
    python tools/check_untracked_abandon.py --json
退出码：0＝无弃项；1＝有弃项（REVIEW）；2＝用法错/取不到 git 清单；3＝ENV（无 git）
"""
import json
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")            # check_encoding_guard 核 B（判据 35ld）

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

INFLIGHT_MINUTES = 30.0                             # 与 check_write_guard 的 35wl 窗口对齐
ABANDON_HOURS = 48.0                                # 判据 35ws 的到期线
PATTERNS = ("tools/*.py",)                          # 射程：tools/ 下的 python 脚本
# 🔴 首版实测踩到（判据 35ws 的实施细节）：git 的 `tools/*.py` pathspec **会跨目录匹配**，
#   一次扫出 558 个（其中 500+ 是 `_archive_products_*` 归档树里本来就**故意不提交**的一次性脚本）
#   ⇒ 那不是「弃项待认领」，只是归档区没入 git。故只认 **tools/ 顶层**（深度 1）的脚本。
MAX_DEPTH = 1
EXCLUDE_DIR_MARKERS = ("_archive_", "probes_archive", "_stale", "_ctrl_samples", "_kis_archive")


def filter_scope(rels):
    """只留 **tools/ 顶层**（深度 1）的 `.py`，并剔除归档树（纯函数，便于对照注入）。

    🔴 为什么必须有这一步：git 的 `tools/*.py` pathspec **会跨目录匹配**（`*` 不守 `/`），
    首版直接用它 ⇒ 一次扫出 558 个、其中 500+ 是 `_archive_products_*` 里**故意不入 git** 的
    一次性脚本。那类文件不是「弃项待认领」而是「归档区本来就不提交」——
    把它们算进 REVIEW 等于把门禁变成噪声源（判据 35ws 实施细节）。
    """
    keep = []
    for rel in rels:
        rel = (rel or "").replace("\\", "/").strip()
        if not rel or not rel.endswith(".py"):
            continue
        if rel.count("/") > MAX_DEPTH:
            continue
        if any(m in rel for m in EXCLUDE_DIR_MARKERS):
            continue
        keep.append(rel)
    return keep


def untracked_scripts(root=None, patterns=PATTERNS):
    if root is None:
        root = ROOT
    """取**未跟踪**的脚本相对路径（相对仓库根，正斜杠）。

    ⛔ 一次批量调用（判据 35mk：门禁不许 N 次子进程）；取不到返回 None（＝ENV，⛔ 别当「零候选」）。
    """
    try:
        r = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--"]
                           + list(patterns), cwd=root, capture_output=True)
    except OSError:
        return None
    if r.returncode != 0:
        return None
    out = (r.stdout or b"").decode("utf-8", "replace")
    return filter_scope([ln for ln in out.splitlines() if ln.strip()])


def classify_abandon(rows, now=None, inflight_minutes=INFLIGHT_MINUTES, abandon_hours=ABANDON_HOURS):
    """把 `[(rel, mtime_epoch)]` 分档 ⇒ `{"inflight": [(rel, hours)], "watching": [...], "abandon": [...]}`。

    纯函数（便于对照注入 `now`）。缺 mtime／mtime 在未来 ⇒ 归 watching 且 hours=None
    （⛔ 不判弃项：时间不可信时按「不知道」处理，判据 35pd）。
    """
    _now = time.time() if now is None else float(now)
    out = {"inflight": [], "watching": [], "abandon": []}
    for rel, mt in rows:
        hours = None
        mins = None
        try:
            if mt is not None and float(mt) <= _now:
                secs = _now - float(mt)
                mins = secs / 60.0                      # 🔴 分档用**未取整**的分钟数
                hours = round(secs / 3600.0, 1)         # ⛔ hours 只用于显示
        except (TypeError, ValueError):
            mins = hours = None
        if mins is None:
            out["watching"].append((rel, None))
        elif mins <= inflight_minutes:                  # 闭区间：恰 30 分钟仍算在途
            out["inflight"].append((rel, hours))
        elif mins / 60.0 >= abandon_hours:              # 闭区间：恰 48 小时即弃项
            out["abandon"].append((rel, hours))
        else:
            out["watching"].append((rel, hours))
    out["abandon"].sort(key=lambda x: -(x[1] or 0.0))
    out["watching"].sort(key=lambda x: -(x[1] or 0.0))
    return out


def scan(root=None):
    if root is None:
        root = ROOT
    """返回 `(payload, rc)`；payload 里带每类明细，便于 `--json` 与对照消费。"""
    rels = untracked_scripts(root)
    if rels is None:
        return {"error": "取不到 git 未跟踪清单（无 git 或不在仓库里）"}, 3
    rows = []
    for rel in rels:
        p = os.path.join(root, rel.replace("/", os.sep))
        try:
            mt = os.path.getmtime(p)
        except OSError:
            mt = None
        rows.append((rel, mt))
    payload = classify_abandon(rows)
    payload["n_untracked"] = len(rows)
    payload["inflight_minutes"] = INFLIGHT_MINUTES
    payload["abandon_hours"] = ABANDON_HOURS
    return payload, (1 if payload["abandon"] else 0)


def _selftest():
    """注入式自检：三条分档边界 ＋ 时间不可信 ＋ 排序（⛔ 全程不碰真仓库文件）。"""
    print("=" * 78)
    print("check_untracked_abandon.py --selftest（判据 35ws 分档口径）")
    print("=" * 78)
    now = 1_800_000_000.0
    h = 3600.0
    rows = [
        ("tools/a_inflight.py", now - 5 * 60),          # 5 分钟 ⇒ 在途
        ("tools/b_edge30.py", now - 30 * 60),           # 恰 30 分钟 ⇒ 仍在途（≤）
        ("tools/c_watch.py", now - 2 * h),              # 2 小时 ⇒ 观察期
        ("tools/d_abandon.py", now - 49 * h),           # 49 小时 ⇒ 弃项
        ("tools/e_edge48.py", now - 48 * h),            # 恰 48 小时 ⇒ 弃项（>=）
        ("tools/f_future.py", now + 5 * h),             # 未来 mtime ⇒ 不可信 ⇒ 观察期
        ("tools/g_nomtime.py", None),                   # 无 mtime ⇒ 观察期
        ("tools/h_old.py", now - 200 * h),              # 更旧 ⇒ 弃项且排最前
    ]
    got = classify_abandon(rows, now=now)
    inflight = [r for r, _ in got["inflight"]]
    abandon = [r for r, _ in got["abandon"]]
    watching = [r for r, _ in got["watching"]]
    fails = []
    if inflight != ["tools/a_inflight.py", "tools/b_edge30.py"]:
        fails.append("30 分钟档应含 a（5 分钟）与 b（恰 30 分钟），实得 %r" % (inflight,))
    if abandon != ["tools/h_old.py", "tools/d_abandon.py", "tools/e_edge48.py"]:
        fails.append("48 小时档应含 h（200h，最前）、d（49h）、e（恰 48h），实得 %r" % (abandon,))
    if sorted(watching) != ["tools/c_watch.py", "tools/f_future.py", "tools/g_nomtime.py"]:
        fails.append("观察期应为 c／f（未来）／g（无 mtime），实得 %r" % (watching,))
    if got["abandon"] and got["abandon"][0][1] != 200.0:
        fails.append("弃项应按小时数降序，最前应为 200.0，实得 %r" % (got["abandon"][0][1],))
    if (INFLIGHT_MINUTES, ABANDON_HOURS) != (30.0, 48.0):
        fails.append("护栏常量应＝(30.0, 48.0)，实得 (%r, %r)" % (INFLIGHT_MINUTES, ABANDON_HOURS))
    for f in fails:
        print("   ❌ " + f)
    if fails:
        print("SELFTEST FAIL")
        return 1
    print("   ✅ 在途（≤30 分钟）／观察期（含时间不可信）／弃项（≥48 小时，降序）三档全对")
    print("   ✅ 边界取闭区间：恰 30 分钟仍在途、恰 48 小时即弃项")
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
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return rc
    print("未跟踪脚本普查（判据 35ws）：%d 个（tools/*.py）" % payload["n_untracked"])
    print("  在途 ≤%.0f 分钟 %d 个｜观察期 %.0f 分钟~%.0f 小时 %d 个｜弃项 >%.0f 小时 %d 个"
          % (INFLIGHT_MINUTES, len(payload["inflight"]),
             INFLIGHT_MINUTES, ABANDON_HOURS, len(payload["watching"]),
             ABANDON_HOURS, len(payload["abandon"])))
    if payload["abandon"]:
        print()
        print("⏰ 弃项可接管（未跟踪 ＋ 静默 >%.0f 小时；⛔ 本器只报告，动手须主人点头）："
              % ABANDON_HOURS)
        for rel, hours in payload["abandon"]:
            print("   🔴 %-52s 静默 %.1f 小时" % (rel, hours))
        print("   ⇒ 处置三选一：① 主人点头后接管定性（先读内容＋`git add` 显式路径）"
              "② 交回原作者 ③ 判无用则按 35tu 走 `tools/trash_retire.py`")
        print()
        print("RESULT: REVIEW（%d 个弃项待认领）" % len(payload["abandon"]))
    else:
        print()
        print("RESULT: PASS（无静默超 %.0f 小时的未跟踪脚本）" % ABANDON_HOURS)
    return rc


if __name__ == "__main__":
    sys.exit(main())
