#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_staged_hunks.py —— 提交前「夹带」筛查器（判据 35zb 机器化）

🔴 为什么有它（2026-10-29 实录 · 我自己的事故）：
    我用 `GIT_INDEX_FILE` 独立索引、显式 `git add` 只加自己的文件，仍把别人**同一文件内**
    的 15 行未提交改动一起提交了（`d2_encounter.rpy` 实际 +32/−13，我只改了 5 行）。
    根因：`git add <file>` 是**整文件粒度**——独立索引只防「跨文件夹带」，
    管不住「同一文件内的他人 hunk」。

    项目里已有 `check_registry_commit.py`（管新建器是否登记）、`check_write_guard.py`
    （管脚本写后自检），**没有一件管「这次暂存到底是谁的改动」**。本器补这一格。

用法（⛔ 不进 run_checks 常驻——它只在提交前那一刻有意义）：
    python tools/check_staged_hunks.py                 # 只看，列出每个文件的增删行数
    python tools/check_staged_hunks.py --expect 5:YYZA/game/script/x.rpy --expect 9:YYZA/game/images_cg.rpy
                                                       # 逐文件核对「我实际改了几行」
    python tools/check_staged_hunks.py --since HEAD~1  # 已提交的，事后复核

判据：
  ① 给了 `--expect N:path` ⇒ 该文件暂存的「增+删」必须 == N，否则 FAIL（点名差额）；
  ② 未给 `--expect` ⇒ 只列清单（REVIEW），并**主动标红**「单文件改动 > 200 行」——
     这类多半是整文件重写（行尾被归一，见 35q/35za），值得先看一眼；
  ③ `--expect` 指向的文件必须真的在暂存区，否则 FAIL（防路径写错导致空转）。

退出码：0＝通过 ｜ 1＝有夹带/超量 ｜ 2＝射程不成立（不在 git 仓库 / 无暂存内容）

⛔ 判据边界：本器**不判断**「某个 hunk 是谁写的」——那需要作者信息，事后不可得。
   它只做**数量对账**：你自己说改了几行，暂存里就得是几行。对不上就必须人工看。
"""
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
BIG_LINE = 200
MANY_FILES = 6   # 单次提交文件数警戒线（⛔ 非判据线，只提示）


def _git(*args, **kw):
    # 🔴 2026-10-30 修（中文路径假红）：git 默认把非 ASCII 路径转义成 "docs/03_è´..."，
    #   与调用方传入的真实路径对不上 ⇒ --expect 永远判「不在暂存区」。
    #   加 -c core.quotepath=false 让 git 原样输出。
    return subprocess.run(["git", "-c", "core.quotepath=false"] + list(args), cwd=ROOT,
                          capture_output=True,
                          text=True, encoding="utf-8", errors="replace", **kw)


def staged_numstat(ref=None):
    """返回 [(path, added, deleted)]；ref 为 None 时看暂存区（对 HEAD）。"""
    if ref:
        r = _git("diff", "--numstat", ref)
    else:
        r = _git("diff", "--cached", "--numstat")
    if r.returncode != 0:
        return None, r.stderr.strip()
    rows = []
    for line in r.stdout.split("\n"):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        a, d, path = parts[0], parts[1], parts[2]
        # 二进制文件 git 给 "-"；记 0 但标出来
        rows.append((path, a, d))
    return rows, None


def run(expects=None, ref=None, quiet=False):
    chk = _git("rev-parse", "--is-inside-work-tree")
    if chk.returncode != 0:
        print("❌ 射程不成立：不在 git 仓库内")
        return 2
    rows, err = staged_numstat(ref)
    if rows is None:
        print("❌ 射程不成立：git diff 失败：%s" % err)
        return 2
    if not rows:
        # 🔴 35pd：空暂存 ⛔ 不能读成「没问题」。给了 --expect 却无内容 ⇒ 声明的一个都没兑现，
        #   必须 FAIL；没给 --expect 才是纯「没材料可查」，退 2。
        if expects:
            print("❌ %s 没有内容，但已声明 %d 个 --expect —— 声明一个都没兑现"
                  "（漏 add？或区间写错？）" % ("该提交" if ref else "暂存区", len(expects)))
            return 1
        print("ℹ️ 射程提示：%s 没有内容（⛔ 空暂存不代表「没问题」，只代表没材料可查）"
              % ("该提交" if ref else "暂存区"))
        return 2

    if not quiet:
        print("=" * 88)
        print("提交前夹带筛查（判据 35zb）｜范围：%s" % (ref or "暂存区 vs HEAD"))
        print("=" * 88)
        print("%7s %7s %7s  %s" % ("+", "-", "合计", "文件"))

    big = []
    total = 0
    for path, a, d in rows:
        ai = int(a) if a.isdigit() else 0
        di = int(d) if d.isdigit() else 0
        s = ai + di
        total += s
        if s > BIG_LINE:
            big.append((path, s))
        if not quiet:
            print("%7s %7s %7d  %s%s" % (a, d, s, path, "  ← 超 %d 行，先确认是不是整文件重写" % BIG_LINE
                                          if s > BIG_LINE else ""))
    if not quiet:
        print("-" * 88)
        print("文件 %d 个｜改动合计 %d 行" % (len(rows), total))

    bad = 0
    if expects:
        byname = {p: (int(a) if a.isdigit() else 0) + (int(d) if d.isdigit() else 0)
                  for p, a, d in rows}
        print("\n逐文件对账（--expect）：")
        for want, path in expects:
            got = byname.get(path)
            if got is None:
                print("  ❌ %s：**不在暂存区**（路径写错？或漏 add？）" % path)
                bad += 1
            elif got != want:
                print("  ❌ %s：声明 %d 行，实际 %d 行（差 %+d）—— 逐 hunk 看有没有夹带"
                      % (path, want, got, got - want))
                bad += 1
            else:
                print("  ✅ %s：%d 行，与声明一致" % (path, want))

    # 🔴 2026-10-30 加（判据 35zt · 由一次**破坏性夹带**催生）：
    #   独立的数量警戒——不看内容，只看「这次改了几个文件」。
    #   事故：我一次提交含 10 个文件，其中只有 3 个是我的（其余含 2 个被**删除**的工具）。
    #   当时 --numstat 只报「有 2 个文件 >200 行」，没报「文件数量本身异常」。
    #   ⛔ 这不是精确判据（合法的大改也会多文件），只是**提醒你逐个数一遍**。
    if len(rows) > MANY_FILES:
        print("")
        print("⚠️ 本次涉及 %d 个文件（>%d）—— 逐个核：每一个都确实是我改的吗？"
              % (len(rows), MANY_FILES))
        print("   ⛔ 尤其警惕「删除」（numstat 里 - 行数 = 原文件行数）与「整文件重写」：")
        print("      破坏性夹带比新增夹带严重得多（会毁掉别人的成果，判据 35zt）。")
    if big and not expects:
        print("\n⚠️ 有 %d 个文件单文件改动 > %d 行：先看是不是「行尾被归一成整文件重写」"
              "（判据 35q/35za），或夹带了他人 hunk（35zb）" % (len(big), BIG_LINE))

    if bad:
        print("\nRESULT: FAIL（%d 个文件与声明不符）" % bad)
        return 1
    print("\nRESULT: %s" % ("PASS（全部与声明一致）" if expects else "REVIEW（仅列清单，未给 --expect）"))
    return 0


def _parse(argv):
    expects = []
    ref = None
    for i, a in enumerate(argv):
        if a == "--expect" and i + 1 < len(argv):
            v = argv[i + 1]
            if ":" not in v:
                print("❌ --expect 格式须为 N:path，收到 %r" % v)
                return None, None, 2
            n, path = v.split(":", 1)
            if not n.isdigit():
                print("❌ --expect 的行数须为整数，收到 %r" % n)
                return None, None, 2
            expects.append((int(n), path))
        elif a == "--since" and i + 1 < len(argv):
            ref = argv[i + 1]
    return expects, ref, 0


if __name__ == "__main__":
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        sys.exit(0)
    _e, _r, _rc = _parse(sys.argv[1:])
    if _rc:
        sys.exit(_rc)
    sys.exit(run(expects=_e, ref=_r, quiet="--quiet" in sys.argv))
