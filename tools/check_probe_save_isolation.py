#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""探针副本 save_directory 隔离筛查器（判据 ⑳）。

背景（2026-11-21 实证）：`tests/` 里 copytree 型探针默认继承生产
`config.save_directory = "WingedDarkness-1788970333"`，于是
① 探针 persistent／存档写进**玩家真实目录**；② 多个探针共享同一份 ⇒ 结果随运行顺序漂移。
本器只做一件事：列出「会 copytree 却**没有**调用 `isolate_probe_saves()`」的探针脚本。

退出码：0＝全部已隔离｜1＝有未隔离候选（人工复核）｜2＝扫描面为空（不可信，⛔ 别当绿）。
"""
import argparse
import glob
import os
import sys

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOT = os.path.join(os.path.dirname(HERE), "tests")

SKIP_PREFIX = ("_ab_old", "_tmp")
SKIP_EXACT = ("_probe_helpers.py",)


def scan(root):
    probes, isolated, cand = [], [], []
    for path in sorted(glob.glob(os.path.join(root, "*.py"))):
        name = os.path.basename(path)
        if name in SKIP_EXACT or name.startswith(SKIP_PREFIX):
            continue
        try:
            txt = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        # 「探针副本脚本」的特征：会 copytree，且工程变量指向 YYZA
        if "copytree(" not in txt or ("YYZA" not in txt and "SRC" not in txt):
            continue
        probes.append(name)
        if "isolate_probe_saves(" in txt:
            isolated.append(name)
        else:
            cand.append(name)
    return probes, isolated, cand


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="筛查 tests/ 下 copytree 型探针是否隔离了 config.save_directory（判据 ⑳）")
    ap.add_argument("--root", default=DEFAULT_ROOT, help="要扫描的目录（默认 tests/）")
    ap.add_argument("--quiet", action="store_true", help="只打印结论行")
    args = ap.parse_args(argv)

    probes, isolated, cand = scan(os.path.abspath(args.root))
    if not args.quiet:
        print("扫描根：%s ｜ 探针副本脚本 %d 个 ｜ 已隔离 %d ｜ 未隔离 %d"
              % (os.path.abspath(args.root), len(probes), len(isolated), len(cand)))
    if not probes:
        print("RESULT: UNTRUSTED（扫描面为空：0 个探针副本脚本 ⇒ ⛔ 不算绿）")
        return 2
    if cand:
        if not args.quiet:
            for n in cand:
                print("   · %s ← 未调用 isolate_probe_saves()" % n)
        print("RESULT: REVIEW（%d 个探针未隔离 save_directory；判据 ⑳）" % len(cand))
        return 1
    print("RESULT: PASS（全部探针副本已隔离 save_directory）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
