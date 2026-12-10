#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_check_qed.py —— 为「证明结束符」挑选有字形的替代符号。

背景：`∎`（U+220E，QED 结束符）在项目 **全部 4 款字体里都缺字形** → 渲染成豆腐块。
      推理链 L3 视图、卡面「证」视图、档案「解答」页三处都受影响。
候选（视觉上等价或更常见）：
  ■ U+25A0 BLACK SQUARE ｜ □ U+25A1 WHITE SQUARE ｜ ▪ U+25AA SMALL BLACK SQUARE
  ● U+25CF ｜ ◼ U+25FC ｜ ⬛ ｜ ⊥（已用于矛盾，不可混）｜ Q.E.D. 纯文字
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
FONTS = [
    ROOT / "YYZA/game/fonts/SourceHanSansCN-Regular.otf",
    ROOT / "YYZA/game/fonts/SourceHanSerifSC-Regular.otf",
    ROOT / "YYZA/game/fonts/simhei.ttf",
]
CANDS = {
    "∎": "\u220e",   # 现状（缺）
    "■": "\u25a0",
    "□": "\u25a1",
    "▪": "\u25aa",
    "◼": "\u25fc",
    "●": "\u25cf",
    "★": "\u2605",
}


def render(font, ch, size=40):
    img = Image.new("L", (size * 2, size * 2), 0)
    ImageDraw.Draw(img).text((4, 4), ch, font=font, fill=255)
    return img.tobytes()


def main():
    for fp in FONTS:
        if not fp.exists():
            continue
        f = ImageFont.truetype(str(fp), 40)
        base = render(f, "\ue000")
        row = []
        for name, ch in CANDS.items():
            row.append(f"{name}={'有' if render(f, ch) != base else '缺'}")
        print(f"{fp.name[:34]:36s} " + "  ".join(row))
    return 0


if __name__ == "__main__":
    sys.exit(main())
