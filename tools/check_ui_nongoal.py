#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_ui_nongoal.py —— UI 权威文档 §9.1「不做清单」⟷ 实际 UI 资产 对账门禁（2026-10-23 立）

## 为什么需要它（判据 35po 的机器化）
2026-10-23 我做 UI 资产体检时，发现「快捷栏 16 个按钮在显示文字」，把它读成「缺素材该补」，
自造 17 张图标并接线，被主人当场驳回 —— 而 `design/art-bible/v3.6_phase4_UI总设计_20260912.md`
§9.1 不做清单里当时并没有快捷栏这一条，只在 §3.1.3 的「美术交付规格」表里列着图标清单。

这条门禁把「会不会再犯」变成可机械检查的：
  **凡 §9.1 表里标 ❌ 不做的品类，其指向的资产文件不得出现在 `YYZA/game/images/ui/` 下。**
出现即 SUSPECT ⇒ 要么删/移该资产，要么先在 §9.1 里改裁定（⛔ 不许两边都留着含糊）。

## 判定口径
1. 只认权威文档 §9.1 表格（`## §9 Non-goals` 下第一个 `### 9.x` 表），逐行：
   - 状态列含 `❌` 视为「不做」；
   - 从「品类典型系统」与「项目内实际承担者」两列里抽**资产名 token**：
     · 反引号内的内容：`icon_item_*`／`icon_back`／`ui_mainmenu_bg.png` 等；
     · 括号里的文件式字面量：`（icon_item_*）`；
   - 不含文件式 token 的行跳过（只看能落到目录里的东西）。
2. 扫描面＝`YYZA/game/images/ui/` **递归**（`icons/` 在内）。
3. 匹配：token 带 `*` ⇒ 通配（`icon_item_*` 命中 `icon_item_1.png`）；否则按 **basename 全等**（`icon_back` 命中 `icon_back.png`）。
4. 退出码：`0` 通过 ／ `1` 有 SUSPECT（清单说不做，目录里却在）／ `2` 射程自检失败（文档缺失／表格行 < MIN_ROWS／UI 目录缺失 ⇒ 同 35pd：不知道也要判红）。

## 用法
    python tools/check_ui_nongoal.py            # 只读检查
    python tools/check_ui_nongoal.py --verbose  # 逐行列出解析到的 token
    python tools/check_ui_nongoal.py --root DIR # 沙箱根（对照件用）

2026-10-23 立 · 主人 m04202 批（「把这条规矩机械化」）
"""

import argparse
import fnmatch
import os
import re
import sys

try:  # 中文 Windows：stdout/stderr 默认 GBK，箭头字符会炸
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DOC_REL = "design/art-bible/v3.6_phase4_UI总设计_20260912.md"
UI_DIR_REL = "YYZA/game/images/ui"
IMG_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".avif")
MIN_ROWS = 5          # §9.1 至少应有 5 条 ❌ 行（射程自检）
MIN_FILES = 1         # UI 目录至少应有 1 个图片文件

TICK = "`"

# 反引号 token 里允许出现的字符（资产名/通配/扩展名）
TOKEN_RE = re.compile(r"^[A-Za-z0-9_./\-*{}.%]+$")
EXT_HINT_RE = re.compile(r"\.(png|jpe?g|webp|svg|avif)$", re.I)


def find_section(text, heading_prefix):
    """截取 `## §9` 到下一个 `## ` 之间的正文。"""
    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith(heading_prefix):
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## "):
            end = j
            break
    return lines[start:end]


def parse_nongoal_rows(lines):
    """从 §9 段里取第一个 markdown 表格，返回 [(行文本, [token...])]。"""
    table = []
    for ln in lines:
        s = ln.strip()
        if s.startswith("|") and s.endswith("|"):
            table.append(s)
        elif table and not s:
            break
    rows = []
    for s in table:
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 3:
            continue
        if set(s.replace("|", "").strip()) <= set("-: "):   # 分隔行
            continue
        if cells[0] in ("品类典型系统", "品类", "系统"):
            continue
        status = cells[1] if len(cells) > 1 else ""
        if "❌" not in status:
            continue
        toks = []
        # ⚠️ 只从「品类典型系统」列抽 token：
        #    「项目内实际承担者」列写的是**替代物**（例：独立证据图鉴 ❌ 不做，承担者＝手帐 H 栏 `icon_clue_h`），
        #    那个图标是**该存在的**（2026-10-23 实测：把它算进来会报假 SUSPECT）。
        for cell in (cells[0],):
            for m in re.finditer(r"`([^`]+)`", cell):
                cand = m.group(1).strip()
                if not cand or not TOKEN_RE.match(cand):
                    continue
                # 纯概念词（背包/地图/成就…）没有扩展名也不是 icon_/ui_/bg_ 前缀 ⇒ 跳过
                base = cand.split("/")[-1]
                if (not EXT_HINT_RE.search(base)) and ("*" not in base) and (
                    not re.match(r"^(icon|ui|bg|cg|spr|fx|cursor)_", base)
                ):
                    continue
                toks.append(base)
        rows.append((s, toks))
    return rows


def scan_ui_files(root):
    out = []
    base = os.path.join(root, UI_DIR_REL)
    if not os.path.isdir(base):
        return None
    for dirpath, _dirnames, filenames in os.walk(base):
        for fn in filenames:
            if fn.lower().endswith(IMG_EXTS):
                out.append(os.path.join(dirpath, fn))
    return out


def matches(token, filename):
    if "*" in token:
        return fnmatch.fnmatch(filename.lower(), token.lower())
    stem = filename
    for ext in IMG_EXTS:
        if stem.lower().endswith(ext):
            stem = stem[: -len(ext)]
            break
    return stem.lower() == token.lower()


def main():
    ap = argparse.ArgumentParser(
        description="UI 权威文档 §9.1「不做清单」⟷ 实际 UI 资产 对账门禁",
        epilog=(
            "退出码：0 = 通过 ／ 1 = 有 SUSPECT（清单说不做，目录里却在）\n"
            "        2 = **射程自检失败**（权威文档缺失／§9.1 表行数 < MIN_ROWS／UI 目录缺失）\n"
            "🔴 退出码 2 是「不知道也要判红」（判据 35pd）。\n"
            "⚠️ 若你在看的是 `ctrl_ui_nongoal.py` 的输出，那里的「射程自检失败：UI 目录缺失」是"
            "**注入用例的正常打印**，不代表本门禁不报——判本门禁先单跑它自己（判据 35vo）。"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--root", default=".")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    root = os.path.abspath(args.root)

    doc_path = os.path.join(root, DOC_REL)
    if not os.path.isfile(doc_path):
        print("⛔ 射程自检失败：权威文档缺失 %s" % DOC_REL)
        return 2
    with open(doc_path, "rb") as fh:
        text = fh.read().decode("utf-8", "replace")

    sec = find_section(text, "## §9 Non-goals")
    if sec is None:
        print("⛔ 射程自检失败：文档里找不到 `## §9 Non-goals` 段")
        return 2

    rows = parse_nongoal_rows(sec)
    if len(rows) < MIN_ROWS:
        print("⛔ 射程自检失败：§9.1 解析到的 ❌ 行仅 %d 条（下限 %d）——表格格式可能变了"
              % (len(rows), MIN_ROWS))
        return 2

    files = scan_ui_files(root)
    if files is None:
        print("⛔ 射程自检失败：UI 目录缺失 %s" % UI_DIR_REL)
        return 2
    if len(files) < MIN_FILES:
        print("⛔ 射程自检失败：UI 目录里图片仅 %d 个（下限 %d）" % (len(files), MIN_FILES))
        return 2

    names = [os.path.basename(p) for p in files]
    suspects = []
    token_total = 0
    for row, toks in rows:
        token_total += len(toks)
        for tok in toks:
            hits = [n for n in names if matches(tok, n)]
            if hits:
                suspects.append((row, tok, sorted(hits)))
        if args.verbose:
            print("  · 行 token：%s" % (", ".join(toks) if toks else "（无可落到目录的资产名，跳过）"))

    print("射程：§9.1 ❌ 行 = %d ｜ 资产名 token = %d ｜ 扫描 UI 图片 = %d 个（递归）"
          % (len(rows), token_total, len(files)))

    if suspects:
        print("")
        for row, tok, hits in suspects:
            print("⚠ SUSPECT：清单标 ❌ 不做，但目录里有 %s" % ", ".join(hits))
            print("    └ 来自行：%s" % row[:160])
        print("")
        print("RESULT: FAIL —— %d 处「清单说不做 / 目录里有」" % len(suspects))
        return 1

    print("✅ 无冲突：§9.1 标 ❌ 的品类，其资产一个都不在 %s 下" % UI_DIR_REL)
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
