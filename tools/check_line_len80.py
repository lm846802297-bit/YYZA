#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/check_line_len80.py —— 台词行长门禁（≤80 可见字）

## 为什么需要它

对话框在 1.75 档（最大字号档）实测正文宽 1548px、字 33×1.75≈57.75px
⇒ **每行约 27 字**，3 行 ≈ 81 字；第 4 行会压到快捷栏（顶≈1013）上，不可读。
2026-11-19 实拍硬证：4 行文本被快捷栏压死（`tools/_archive_products_20261119/_zz_probe100_4line.png`）。

因此 2026-11-19 主人拍板「长句拆到 ≤80 字」（方案②），全库 259 条 >80 字台词
已由 `_zz_split80` 按均衡切分拆成两屏（逐文件核对可见字符总数相等，0 mismatch）。
本器是它的**防回潮门禁**：以后新写的台词若 >80 字，回归即红。

## 判据

只判**台词行**（Ren'Py say 语句）：整行形如 `<前缀标识符…>"文本"`。
可见字数 = 去掉 `{…}` 文本标签与 `[…]` 变量插值后的字符数（\u4e00 等宽汉字按 1 计）。

    可见字数 ≤ 80 ⇒ 通过；> 80 ⇒ 违规

## 例外（必须逐条写理由）

行尾带 `# L80-OK: <理由>` 的行豁免（例：不可拆的引文／拟声长句）。
豁免**会计数并在汇总里点名**，⛔ 不静默放过（判据 35gw）。

## 盲区（⛔ 不静默）

- `centered` / `extend` / `voice` 等语句不判（非普通对话框正文；`extend` 依附上一句）。
- screen 内的 UI 文本（`text "…"`、`textbutton` 等）不判：那不是对话框正文。
- `[…]` 插值按 0 字计 ⇒ 若变量展开很长，实测长度可能超过本器读数（已知低估）。
- 只扫 `*.rpy`，`.bak_*`／`_zz_*` 探针件跳过。

## 用法

    python tools/check_line_len80.py                 # 扫 YYZA/game
    python tools/check_line_len80.py --root <dir>    # 扫指定 game 根（阳性对照沙箱用）

输出：违规行 `❌ <相对路径>:<行>  <字数> 字  <摘录>`，末行 `RESULT: PASS|FAIL`。
退出码＝0 通过 / 1 有违规（⛔ 不返回违规数：门禁只认「干净」与否）。
⛔ 只读，绝不改工作区（判据 35fw）。
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import os
import re
import pathlib

MAX = 80

# 非台词语句 / UI 语句：这些行虽然形如 `xxx "文本"`，但不是对话框正文
BLACK = {
    "voice", "play", "queue", "stop", "show", "scene", "image", "define", "default",
    "transform", "style", "screen", "init", "label", "call", "jump", "return", "menu",
    "if", "elif", "else", "while", "python", "window", "pause", "with", "hide", "nvl",
    "centered", "extend", "music", "sound", "audio", "movie", "renpy",
    # screen 语言
    "text", "textbutton", "imagebutton", "button", "add", "bar", "vbar", "key",
    "tooltip", "input", "hotspot", "use", "vbox", "hbox", "frame", "grid", "fixed",
    "viewport", "vpgrid", "side", "imagemap", "drag", "mousearea", "timer",
}

SAY_RE = re.compile(r'^(\s*)((?:[A-Za-z_][A-Za-z0-9_]*\s+)*)"((?:[^"\\]|\\.)*)"(\s*)$')
TAG_RE = re.compile(r'\{[^}]*\}')
VAR_RE = re.compile(r'\[[^\]]*\]')


def strip_comment(line):
    """切掉字符串外的 `#` 注释（字符串内的 # 保留）。"""
    in_str = False
    esc = False
    for idx, ch in enumerate(line):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "#":
                return line[:idx]
    return line


def visible_len(text):
    return len(VAR_RE.sub("", TAG_RE.sub("", text)))


def is_exempt(line):
    return "# L80-OK" in line


def scan(root):
    root = pathlib.Path(root)
    offenders, exempt, files, blocks = [], [], 0, 0
    if not root.exists():
        print(f"❌ 目标不存在：{root}")
        return None
    for f in sorted(root.rglob("*.rpy")):
        name = f.name
        if ".bak" in name or name.startswith("_zz_"):
            continue
        files += 1
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            print(f"⚠️ 读取失败 {f}: {exc}")
            continue
        for i, raw_line in enumerate(text.splitlines(), 1):
            line = strip_comment(raw_line)
            m = SAY_RE.match(line)
            if not m:
                continue
            prefix = m.group(2).strip()
            first = prefix.split()[0].lower() if prefix else ""
            if first in BLACK:
                continue
            blocks += 1
            body = m.group(3)
            n = visible_len(body)
            if n <= MAX:
                continue
            rel = f.relative_to(root)
            if is_exempt(raw_line):
                exempt.append((rel, i, n, body[:16]))
                continue
            offenders.append((rel, i, n, body[:16]))
    return offenders, exempt, files, blocks


def main():
    args = sys.argv[1:]
    root = None
    if "--root" in args:
        idx = args.index("--root")
        if idx + 1 < len(args):
            root = args[idx + 1]
    if root is None:
        here = pathlib.Path(__file__).resolve().parent.parent
        root = here / "YYZA" / "game"

    print("=" * 68)
    print(f"check_line_len80.py ｜ 目标 {root}")
    print(f"  阈值：台词可见字数 ≤ {MAX}（1.75 档 3 行容量 ≈81 字）")
    res = scan(root)
    if res is None:
        print("RESULT: FAIL")
        return 1
    offenders, exempt, files, blocks = res
    print(f"  扫描 {files} 文件 / {blocks} 个台词块")
    for rel, line, n, head in offenders:
        print(f"  ❌ {rel}:{line}  {n} 字  {head}…")
    for rel, line, n, head in exempt:
        print(f"  ↪ 豁免 {rel}:{line}  {n} 字  {head}…")
    if offenders:
        print(f"  🔴 违规 {len(offenders)} 条（> {MAX} 字，会压快捷栏）｜豁免 {len(exempt)} 条")
        print("RESULT: FAIL")
        return 1
    print(f"  ✅ PASS —— 全部台词 ≤{MAX} 字（豁免 {len(exempt)} 条）")
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
