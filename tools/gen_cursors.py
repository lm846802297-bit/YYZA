# -*- coding: utf-8 -*-
"""生成 5 张鼠标指针 PNG（Phase 5 · v3.6 §3.2）—— Pillow 直接绘制"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PIL import Image, ImageDraw
import os

OUT = os.path.join(os.path.dirname(__file__), '..', 'YYZA', 'game', 'images', 'ui')
os.makedirs(OUT, exist_ok=True)

GOLD = (184, 146, 74)
GOLD_HOVER = (232, 207, 154)
WHITE = (236, 231, 221)
SIZE = 48  # 48x48 像素

def save(img, name):
    path = os.path.join(OUT, name)
    img.save(path, 'PNG')
    print(f'  ✅ {name} ({os.path.getsize(path)/1024:.1f} KB)')

# ---- 1. cursor_default: 标准箭头 ----
img = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# 箭头路径 (48px 版)
pts = [(6, 3), (6, 32), (14, 24), (20, 39), (26, 36), (20, 22), (32, 22)]
d.polygon(pts, fill=WHITE, outline=GOLD)
# 描边加粗
for i in range(len(pts)):
    p1, p2 = pts[i], pts[(i+1) % len(pts)]
    d.line([p1, p2], fill=GOLD, width=2)
save(img, 'cursor_default.png')

# ---- 2. cursor_button: 指向手 ----
img = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# 食指
d.rounded_rectangle([19, 5, 29, 19], radius=5, fill=WHITE, outline=GOLD)
# 手掌
d.rounded_rectangle([13, 19, 35, 39], radius=6, fill=WHITE, outline=GOLD)
# 拇指
d.arc([5, 21, 17, 33], 0, 180, fill=GOLD, width=2)
d.line([(13, 22), (10, 27)], fill=WHITE, width=3)
# 中指
d.rounded_rectangle([29, 13, 37, 23], radius=4, fill=WHITE, outline=GOLD)
save(img, 'cursor_button.png')

# ---- 3. cursor_text: I 形文本光标 ----
img = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# 顶部横线
d.rectangle([10, 8, 38, 12], fill=WHITE, outline=GOLD)
# 中间竖线
d.rectangle([21, 10, 27, 38], fill=WHITE, outline=GOLD)
# 底部横线
d.rectangle([10, 36, 38, 40], fill=WHITE, outline=GOLD)
save(img, 'cursor_text.png')

# ---- 4. cursor_link: 链接链 ----
img = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# 上链环
d.arc([13, 6, 35, 22], 180, 360, fill=GOLD, width=3)
d.line([(13, 14), (13, 18)], fill=GOLD, width=3)
d.line([(35, 14), (35, 18)], fill=GOLD, width=3)
# 下链环
d.arc([13, 26, 35, 42], 0, 180, fill=GOLD, width=3)
d.line([(13, 30), (13, 26)], fill=GOLD, width=3)
d.line([(35, 30), (35, 26)], fill=GOLD, width=3)
# 连接段
d.line([(18, 18), (18, 30)], fill=WHITE, width=3)
d.line([(30, 18), (30, 30)], fill=WHITE, width=3)
save(img, 'cursor_link.png')

# ---- 5. cursor_touch: 触摸圆点 ----
img = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# 外圈半透明
d.ellipse([14, 14, 34, 34], fill=(184, 146, 74, 150))
# 内圆
d.ellipse([19, 19, 29, 29], fill=WHITE, outline=GOLD, width=2)
save(img, 'cursor_touch.png')

print(f'\n输出目录: {OUT}')
print('完成！')