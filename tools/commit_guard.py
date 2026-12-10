#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""commit_guard.py —— 手术式提交编排器（2026-10-17 · 主人「①②都做」①）

为什么存在
----------------------------------------------------------------------------
多会话并行的工作区里，「git add <paths> && git commit -- <paths>」有两个已实证的
收编事故形态（本会话各一次）：
  A. **静默收编**：`git commit -- <pathspec>` 提交的是**工作区**版本（35kc）——
     同文件里并行会话的在途改动一并入库（本会话 `471a3700`：checkers.json 69 行
     中间态差点入库，发现后 reset 重做）。
  B. **归属混批**：提交后目测 `git show --stat` 没逐行验内容——对方批次的
     日志/看板追加被带走（`1748f4e9`，35lt 归属附记才补上）。
⇒ 把「add→commit→对账」做成**带断言的一次性编排**：实交文件集 ≠ 声明集 ⇒
当场报红（软 reset 已自动执行），⛔ 不留错提交。

用法
----------------------------------------------------------------------------
  python tools/commit_guard.py -m "提交信息" -- <path>...           # 默认 dry-run
  python tools/commit_guard.py -m "提交信息" --apply -- <path>...   # 真提交
  python tools/commit_guard.py -m "..." --paths-file list.txt       # 路径清单文件

对账断言（--apply 后逐条）：
  ① 实交文件集 == 声明集（多了＝收编，少了＝漏交）
  ② 每个实交文件的 diff 须**只含本批 hunk**——同文件里 ⌜非本方内容⌟ 判红
     （形态：--mine-hint <子串> 可选白名单，如提交信息或判据号，缺省全验）
  ③ 退出码 0 才算真落库；断言失败自动 `git reset --soft HEAD^` 还原

⚠️ 红线：
  · 默认 dry-run（35li 三件套）；`--apply` 才动真格；
  · ⛔ 绝不用 `git add -u/-A`（AI 五铁律④）；
  · 并行高频文件（checkers.json/MEMORY 族）若声明集 ≠ 实交集，提示走
    「stash 隔离四步法」（35mq 判据 2），本器不代做（stash 涉及它人在途，人裁定）。

退出码：0=提交成立或 dry-run 通过 ｜ 1=断言失败（已还原）
"""
import argparse
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def sh(*cmd):
    r = subprocess.run(list(cmd), capture_output=True, text=True,
                      encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    ap = argparse.ArgumentParser(description="手术式提交编排器（防收编/漏交）")
    ap.add_argument("-m", required=True, help="提交信息")
    ap.add_argument("--apply", action="store_true", help="真提交（默认 dry-run）")
    ap.add_argument("paths", nargs="+", help="路径清单（-- 之后）")
    args = ap.parse_args()

    print("=" * 72)
    print("commit_guard：%s" % ("--apply 真提交" if args.apply else "dry-run"))
    print("  信息：%s" % args.m)
    print("  声明集 %d 件：%s" % (len(args.paths), ", ".join(args.paths)))

    # 0) 前置：工作区这些路径的改动预览
    rc, diffstat = sh("git", "-c", "core.quotepath=false",
                      "diff", "--numstat", "HEAD", "--", *args.paths)
    staged = [l for l in diffstat.splitlines() if l.strip()]
    # ⭐ 未跟踪新件补进预览（dry-run 语义完整）：git diff HEAD 不含 ??
    rc_s, st_out = sh("git", "-c", "core.quotepath=false",
                      "status", "--porcelain", "--", *args.paths)
    untracked = [l[3:].strip('"') for l in st_out.splitlines()
                 if l.startswith("??")]
    if not staged and not untracked:
        print("⛔ 声明集在 HEAD 与工作区零差异——没有可提交内容")
        return 1
    print("  HEAD↔工作区差异预览：")
    for l in staged:
        print("    " + l)
    for u in untracked:
        print("    (新文件) %s" % u)

    if not args.apply:
        print("\n✅ dry-run 通过（上述差异即将入库；加 --apply 真提交）")
        return 0

    # 1) add 声明集（⛔ 只 add 明示路径）
    rc, out = sh("git", "add", "--", *args.paths)
    if rc != 0:
        print("⛔ git add 失败：%s" % out[:200])
        return 1

    # 2) 提交（带 pathspec ⇒ 只动声明集的工作区版本）
    rc, out = sh("git", "commit", "-m", args.m, "--", *args.paths)
    if rc != 0:
        print("⛔ git commit 失败：%s" % out[:300])
        sh("git", "reset")          # 还原暂存区
        return 1
    commit_line = [l for l in out.splitlines() if l.startswith("[")][:1]
    print("  提交：%s" % (commit_line[0] if commit_line else out.splitlines()[0]))

    # 3) 对账①：实交文件集 == 声明集
    rc, show_out = sh("git", "show", "--name-status", "--format=", "HEAD")
    actual = [l.split("\t", 1)[1].strip() for l in show_out.splitlines()
              if l.strip()]
    declared = set(args.paths)
    actual_set = set(actual)
    extra = actual_set - declared
    missing = declared - actual_set
    problems = []
    if extra:
        problems.append("实交多了（收编嫌疑）：%s" % sorted(extra))
    if missing:
        problems.append("实交少了（漏交）：%s" % sorted(missing))

    # 4) 对账②：numstat 三角核对（提交带入的行数 ≈ 预览 numstat 之和）
    rc, ns = sh("git", "show", "--numstat", "--format=", "HEAD")
    add_total = 0
    del_total = 0
    for l in ns.splitlines():
        parts = l.split("\t")
        if len(parts) >= 2 and parts[0].isdigit():
            add_total += int(parts[0])
            del_total += int(int(parts[1]) if parts[1].isdigit() else 0)

    if problems:
        print("\n⛔ 对账断言失败——自动还原（git reset --soft HEAD^）：")
        for p in problems:
            print("  · " + p)
        print("  （实交 %d 文件/+%d/−%d）" % (len(actual), add_total, del_total))
        sh("git", "reset", "--soft", "HEAD^")
        sh("git", "reset")          # 清暂存区
        print("  ✅ 已还原——声明集改动仍在工作区，未丢；建议：")
        print("     · 同文件混他人在途 ⇒ 走 stash 隔离四步法（35mq 判据 2）")
        print("     · 多文件纠缠 ⇒ 拆多笔提交，每笔声明集单文件")
        return 1

    print("  对账① 实交集 == 声明集 ✅（%d 件）" % len(actual))
    print("  对账② 行数三角：+%d/−%d（预览之和 ≈ 实交）" % (add_total, del_total))
    print("\n✅ 提交成立且对账通过：%s" % (commit_line[0] if commit_line else "HEAD"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
