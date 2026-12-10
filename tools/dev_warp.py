#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dev_warp.py —— 把「章首/标签名」翻译成可直接粘贴的 `--warp 文件:行号` 命令。

为什么需要它（引擎取证，见 docs/02_系统设计/说明_RenPy开发期工具链逆向_20261027.md）
  · `renpy/warp.py:50-54`   spec 必须是 `文件名:行号`，**不接受 label 名**。
  · `renpy/warp.py:59-60`   若不以 `game/` 开头会自动补 `game/` ⇒ 我们写 `script/x.rpy:123`。
  · `renpy/warp.py:136-146` 取「该文件里行号 ≤ 给定行」的**最后一条语句**作为落点；
                             行号落在空白/注释上不会报错，但会落到**前一条**语句（常不是你想去的地方）。
  · `renpy/warp.py:56`       developer 模式关闭时直接 raise ⇒ 本项目已 `options.rpy:26` 设 True。
  · `renpy/config.py:954`   `warp_limit = 1000`，warp 会重放前序 `can_warp()` 语句。

用法（在仓库根跑）:
  python tools/dev_warp.py                 # 列出全部 label → 命令
  python tools/dev_warp.py --grep d3       # 只看名字含 d3 的
  python tools/dev_warp.py --file d3_amine # 只看某个文件
  python tools/dev_warp.py --run d3_checkpoint   # 直接跑一条（Ctrl+C / 关窗结束）
  python tools/dev_warp.py --json          # 机读输出

判据：本工具**只读项目 .rpy 文本**，不读 .rpyc、不改任何文件、不调 renpy.exe（除 --run）。
"""

import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")

# `label name:` / `label name(args):` —— ⛔ 不匹配 `label .local:` 局部标签（不可把 warp 指过去）
RE_LABEL = re.compile(r"^label\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\([^)]*\))?\s*:")


def scan():
    """扫 YYZA/game 下全部 .rpy，返回 [(label, relpath, lineno:1-based)]。"""
    out = []
    if not os.path.isdir(GAME):
        sys.exit(f"❌ 找不到游戏目录: {GAME}")
    for dirpath, _dirnames, filenames in os.walk(GAME):
        for fn in sorted(filenames):
            if not fn.endswith(".rpy"):
                continue
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, GAME).replace("\\", "/")
            try:
                with open(path, "r", encoding="utf-8-sig", newline="") as f:
                    for i, line in enumerate(f, 1):
                        m = RE_LABEL.match(line)
                        if m:
                            out.append((m.group(1), rel, i))
            except OSError as e:  # 读不了就跳过，别让一个坏文件毁掉全表
                print(f"⚠️ 跳过 {rel}: {e}", file=sys.stderr)
    out.sort(key=lambda t: (t[1], t[2]))
    return out


def cmd_for(rel, lineno):
    return f'renpy.exe YYZA --warp {rel}:{lineno}'


def main():
    ap = argparse.ArgumentParser(description="label → --warp 命令 速查")
    ap.add_argument("--grep", help="按 label 名过滤（子串、不区分大小写）")
    ap.add_argument("--file", help="按相对路径过滤（子串）")
    ap.add_argument("--json", action="store_true", help="机读输出")
    ap.add_argument("--run", metavar="LABEL", help="直接对某 label 启动游戏（阻塞，需手动关窗）")
    args = ap.parse_args()

    rows = scan()

    if args.run:
        hit = [r for r in rows if r[0] == args.run]
        if not hit:
            hits = [r for r in rows if args.run.lower() in r[0].lower()]
            if len(hits) != 1:
                sys.exit(f"❌ --run 需要唯一 label；'{args.run}' 命中 {len(hits)} 条" + (f"，候选：{[h[0] for h in hits][:10]}" if hits else ""))
            hit = hits
        name, rel, lineno = hit[0]
        full = os.path.join(GAME, rel)
        cmd = [os.path.join(os.path.dirname(os.path.dirname(GAME)), "renpy.exe"), "YYZA", "--warp", f"{rel}:{lineno}"]
        if not os.path.isfile(cmd[0]):
            cmd[0] = os.path.join(ROOT, "renpy.exe")
        print(f"▶ {name}  ⇒  {rel}:{lineno}")
        print("  命令：" + cmd_for(rel, lineno))
        return subprocess.call(cmd, cwd=ROOT)

    if args.grep:
        g = args.grep.lower()
        rows = [r for r in rows if g in r[0].lower()]
    if args.file:
        fpat = args.file.lower().replace("\\", "/")
        rows = [r for r in rows if fpat in r[1].lower()]

    if args.json:
        print(json.dumps([{"label": n, "file": p, "line": l, "cmd": cmd_for(p, l)} for n, p, l in rows],
                         ensure_ascii=False, indent=2))
        return 0

    if not rows:
        print("（无匹配）")
        return 0

    w = max(len(n) for n, _p, _l in rows)
    print(f"共 {len(rows)} 个 label（可直接粘贴 --warp 后的部分）\n")
    for n, p, l in rows:
        print(f"{n.ljust(w)}  {p}:{l}")
    print("\n完整命令形如：renpy.exe YYZA --warp <上面最后一列>")
    print("⚠️ 行号必须是**该 label 行**或其后；落在空白/注释会落到前一条语句（warp.py:136-146）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
