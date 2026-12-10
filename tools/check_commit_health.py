#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_commit_health.py —— 提交健康检查：登记在册的器是否都还在（判据 35zt·补）

🔴 为什么有它（2026-10-30 事故链）：
    本会话一次提交（7c63d7f8）因 `git read-tree HEAD` 读到**过期 HEAD**，
    夹带删除了 2 个别人刚建的工具、看板整节、并整篇改写了一个 1250 行的文件。
    事后只能靠人肉逐文件 md5 才确认「磁盘没坏、只是索引被写错」。

    同一坑在仓库里**至少发生过 3 次**：
      · 9b9c024a / f7d32cf1 两次「恢复被误删的 check_audio_spread.py（HEAD 竞态）」
      · 本次 7c63d7f8
    ⇒ 需要一件**随时可跑**的体检器，而不是每次靠"恰好发现"。

判据（两档，只有第 1 档进退出码）：
  ❌ FAIL ①：`tools/checkers.json` 登记了某器，但 `tools/<file>` **不在盘上**
        ⇒ 登记表在承诺一个不存在的能力（回归会跑不到它，且不报错）。
  ⚠️ WARN ②：近 N 个提交里某个 `tools/check_*|ctrl_*` 被删除，
        既无同族名（改名）也未登记 ⇒ **可能**是误删。只提示，⛔ 不判红
        （合法退役也会长这样，如 `check_route_*` 回滚伪分支）。

⛔ 判据边界：本器**不判断**「该不该删」——只回答「登记表说的东西还在不在」。

用法：
    python tools/check_commit_health.py            # 体检（rc=0 健康 / 1 有缺 / 2 射程不成立）
    python tools/check_commit_health.py --warn-deleted   # 附带近 40 提交的删除提示

退出码：0＝登记表与磁盘一致 ｜ 1＝有登记却缺失 ｜ 2＝射程不成立（无 checkers.json / tools 目录）
"""
import json
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
CHECKERS = os.path.join(TOOLS, "checkers.json")
MIN_ENTRIES = 60          # 射程自检：登记数过少说明解析失败
SCAN_COMMITS = 40


def _git(*args):
    return subprocess.run(["git", "-c", "core.quotepath=false"] + list(args), cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def load_entries():
    if not os.path.isfile(CHECKERS):
        return None, "找不到 checkers.json"
    try:
        d = json.load(open(CHECKERS, encoding="utf-8"))
    except Exception as e:
        return None, "checkers.json 解析失败：%r" % (e,)
    ents = d.get("checkers") or d.get("entries")
    if not isinstance(ents, list):
        return None, "checkers.json 缺 checkers 列表"
    return ents, None


def fam(stem):
    """同族名（改名识别）：ctrl_check_X ↔ ctrl_X ↔ check_X 视为同一件。"""
    out = {stem}
    for pre in ("ctrl_check_", "ctrl_", "check_"):
        if stem.startswith(pre):
            b = stem[len(pre):]
            out |= {"ctrl_check_" + b, "ctrl_" + b, "check_" + b}
    return out


def run(warn_deleted=False):
    ents, err = load_entries()
    if err:
        print("❌ 射程不成立：%s" % err)
        return 2
    if len(ents) < MIN_ENTRIES:
        print("❌ 射程不成立：只解析出 %d 条登记（<%d）" % (len(ents), MIN_ENTRIES))
        return 2
    if not os.path.isdir(TOOLS):
        print("❌ 射程不成立：tools/ 不存在")
        return 2

    print("=" * 84)
    print("提交健康检查 · 登记表 vs 磁盘（判据 35zt·补）")
    print("=" * 84)
    print("登记条目：%d" % len(ents))

    missing = []
    for e in ents:
        f = (e.get("file") or "").strip()
        if not f:
            continue
        if not os.path.isfile(os.path.join(TOOLS, f)):
            missing.append(f)

    if missing:
        print("\n🔴 登记了但盘上没有（回归跑不到它、也不报错）：")
        for f in missing:
            print("   · %s" % f)
        print("\n⛔ 两种可能，须人工判断：① 文件被误删（恢复）；② 已退役但忘了注销（从登记表移除）")
    else:
        print("\n✅ 登记表 %d 条，对应文件全部在盘上" % len(ents))

    if warn_deleted:
        print("\n" + "-" * 84)
        print("近 %d 提交内被删除的 check_*/ctrl_*（⛔ 只提示，合法退役也长这样）："
              % SCAN_COMMITS)
        head = _git("ls-tree", "-r", "HEAD", "--name-only").stdout
        Hs = set(x for x in head.split("\n") if x)
        stems = {os.path.splitext(os.path.basename(p))[0] for p in Hs}
        regs = {(e.get("file") or "") for e in ents}
        log = _git("log", "--diff-filter=D", "--name-only",
                   "--format=__C__%h", "-%d" % SCAN_COMMITS).stdout
        cur, rows = None, []
        for line in log.split("\n"):
            if line.startswith("__C__"):
                cur = line[5:]
            elif line.strip():
                rows.append((cur, line.strip()))
        sus = []
        for c, f in rows:
            if not re.match(r"tools/(?:check|ctrl)_\w+\.py$", f):
                continue
            if f in Hs:
                continue
            stem = os.path.splitext(os.path.basename(f))[0]
            if fam(stem) & stems:      # 有同族 ⇒ 改名
                continue
            if os.path.basename(f) in regs:
                continue               # 仍登记 ⇒ 归第 ① 档
            sus.append((c, f))
        if sus:
            print("   %d 个：无同族名、也未登记" % len(sus))
            for c, f in sus[:12]:
                print("     %s  %s" % (c, f))
        else:
            print("   （无）")

    if missing:
        print("\nRESULT: FAIL（%d 个登记项缺文件）" % len(missing))
        return 1
    print("\nRESULT: PASS（登记表与磁盘一致）")
    return 0


if __name__ == "__main__":
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        sys.exit(0)
    sys.exit(run(warn_deleted="--warn-deleted" in sys.argv))
