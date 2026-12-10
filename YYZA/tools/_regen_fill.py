# -*- coding: utf-8 -*-
"""YYZA-T23 · 方案 B：把 ui_name_box_fill.png 内部 alpha 由 234 降到 200，
让下层 gui.dialog_bg 略透过来；外部透明边距保持 (0,0,0,0)。

规格（YYZA/game/images/ui/ui_name_box_fill.png，132×56）：
  - 内部像素 (rows 2-53 × cols 2-129，共 6564 px)：alpha 234 → 200
    RGB 保持不变（原为深褐 (18,15,9) 附近的抗锯齿梯度）
  - 外 2px 透明边距（rows 0-1 / 54-55、cols 0-1 / 130-131）：保持 (0,0,0,0)

用法：python tools/_regen_fill.py
输出：就地覆盖 ui_name_box_fill.png；打印前后统计。
"""
from pathlib import Path
from PIL import Image

BASE = Path(__file__).resolve().parent.parent / "game" / "images" / "ui"
TARGET = BASE / "ui_name_box_fill.png"

OLD_ALPHA = 234
NEW_ALPHA = 200


def hist(im):
    """返回 {alpha: count} 直方图。"""
    px = im.load()
    w, h = im.size
    h_map = {}
    for y in range(h):
        for x in range(w):
            a = px[x, y][3]
            h_map[a] = h_map.get(a, 0) + 1
    return h_map


def main():
    if not TARGET.exists():
        print(f"[FATAL] missing {TARGET}")
        return 1

    im = Image.open(TARGET).convert("RGBA")
    w, h = im.size
    before = hist(im)

    px = im.load()
    changed = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == OLD_ALPHA:
                px[x, y] = (r, g, b, NEW_ALPHA)
                changed += 1

    im.save(TARGET, "PNG")
    after = hist(Image.open(TARGET))

    print(f"target: {TARGET}")
    print(f"size  : {w}x{h}")
    print(f"changed alpha={OLD_ALPHA} → {NEW_ALPHA}: {changed} px")
    print("alpha histogram BEFORE:")
    for a, cnt in sorted(before.items(), key=lambda kv: -kv[1]):
        print(f"  alpha={a}: {cnt}")
    print("alpha histogram AFTER:")
    for a, cnt in sorted(after.items(), key=lambda kv: -kv[1]):
        print(f"  alpha={a}: {cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
