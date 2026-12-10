# -*- coding: utf-8 -*-
"""
make_logo_mono_icon.py — Logo 黑白版 + 窗口图标候选生成（仅产出，不实装）
依据美术圣经讨论条目「10. Logo」：
  - 小尺寸必须可读，黑白也能用
输入：
  YYZA/game/images/ui/ui_title_logo_gothic.png  主 logo（1811x864 透明底）
输出（全部落 outputs/logo_mono/，不改引擎任何文件）：
  ui_logo_gothic_mono.png          黑白（灰度）版主 logo
  window_icon_candidate_A.png/.ico 候选A：黑底 + 暗金描边框 + 金色「翼」字
  window_icon_candidate_B.png/.ico 候选B：暗金底 + 黑色「翼」字（反转高对比款）
  ../logo_mono_preview.png         对比验收图
"""
from PIL import Image, ImageDraw, ImageOps, ImageFont
import numpy as np
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "YYZA", "game", "images", "ui", "ui_title_logo_gothic.png")
OUT = os.path.join(ROOT, "outputs", "logo_mono")
os.makedirs(OUT, exist_ok=True)

# ---------- 1. 黑白（灰度）版主 logo ----------
src = Image.open(SRC).convert("RGBA")
r, g, b, a = src.split()
# 亮度法灰度（ITU-R 601），保留 alpha
gray = ImageOps.grayscale(Image.merge("RGB", (r, g, b)))
mono = Image.merge("RGBA", (gray, gray, gray, a))
mono.save(os.path.join(OUT, "ui_logo_gothic_mono.png"))
print("mono logo saved:", mono.size)

# ---------- 2. 裁「翼」字（连通域过滤去涡卷残片） ----------
# 原图内翼字区（目测三校准）：(585,315)-(920,665)，再用 alpha bbox 收紧
YI_BOX = (585, 315, 920, 665)
yi_raw = src.crop(YI_BOX)


def filter_fragments(im, keep_ratio=0.06):
    """按 4 邻域连通域面积过滤小残片：保留面积 >= 最大域*keep_ratio 的域"""
    a = np.array(im.getchannel("A"))
    h, w = a.shape
    labels = np.zeros((h, w), dtype=np.int32)
    sizes = {}
    cur = 0
    for sy in range(h):
        for sx in range(w):
            if a[sy, sx] > 30 and labels[sy, sx] == 0:
                cur += 1
                stack = [(sy, sx)]
                labels[sy, sx] = cur
                n = 0
                while stack:
                    y, x = stack.pop()
                    n += 1
                    for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                        if 0 <= ny < h and 0 <= nx < w and a[ny, nx] > 30 and labels[ny, nx] == 0:
                            labels[ny, nx] = cur
                            stack.append((ny, nx))
                sizes[cur] = n
    if not sizes:
        return im
    mx = max(sizes.values())
    keep = {k for k, v in sizes.items() if v >= mx * keep_ratio}
    mask = np.isin(labels, list(keep)).astype(np.uint8) * 255
    new_a = np.minimum(a, mask).astype(np.uint8)
    out = im.copy()
    out.putalpha(Image.fromarray(new_a))
    return out


yi = filter_fragments(yi_raw)
arr = np.array(yi.getchannel("A"))
ys, xs = np.where(arr > 30)
yi = yi.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
print("yi glyph crop:", yi.size)

def fit_glyph(glyph, box_px, pad_ratio=0.20):
    """等比缩放字形到 box 内，居中"""
    s = min((box_px * (1 - 2 * pad_ratio)) / glyph.width,
            (box_px * (1 - 2 * pad_ratio)) / glyph.height)
    gw, gh = int(glyph.width * s), int(glyph.height * s)
    g2 = glyph.resize((gw, gh), Image.LANCZOS)
    canvas = Image.new("RGBA", (box_px, box_px), (0, 0, 0, 0))
    canvas.paste(g2, ((box_px - gw) // 2, (box_px - gh) // 2), g2)
    return canvas

GOLD_DARK = (184, 146, 74, 255)     # 暗金 #B8924A
GOLD_BRIGHT = (232, 196, 118, 255)  # 提亮暗金（金字主体）
BLACK_BG = (13, 11, 16, 255)

def make_icon_A(size):
    """候选A：黑底 + 暗金圆角描边 + 金色翼字"""
    im = Image.new("RGBA", (size, size), BLACK_BG)
    d = ImageDraw.Draw(im)
    m = max(2, size // 16)  # 边距
    d.rounded_rectangle([m, m, size - m, size - m], radius=size // 8,
                        outline=GOLD_DARK, width=max(2, size // 32))
    glyph = fit_glyph(yi, size)
    # 金色渐隐：直接用暗金染色
    gold_glyph = Image.new("RGBA", glyph.size, GOLD_BRIGHT)
    gold_glyph.putalpha(glyph.getchannel("A"))
    im.alpha_composite(gold_glyph)
    return im

def make_icon_B(size):
    """候选B：暗金底 + 黑色翼字（小尺寸对比更强）"""
    im = Image.new("RGBA", (size, size), GOLD_DARK)
    d = ImageDraw.Draw(im)
    m = max(2, size // 16)
    d.rounded_rectangle([m, m, size - m, size - m], radius=size // 8,
                        outline=(90, 68, 34, 255), width=max(2, size // 32))
    glyph = fit_glyph(yi, size)
    black_glyph = Image.new("RGBA", glyph.size, (13, 11, 16, 255))
    black_glyph.putalpha(glyph.getchannel("A"))
    im.alpha_composite(black_glyph)
    return im

SIZES = [256, 64, 32, 16]
iconA256 = make_icon_A(256)
iconB256 = make_icon_B(256)
iconA256.save(os.path.join(OUT, "window_icon_candidate_A.png"))
iconB256.save(os.path.join(OUT, "window_icon_candidate_B.png"))
# .ico 多尺寸打包
iconA256.save(os.path.join(OUT, "window_icon_candidate_A.ico"),
              sizes=[(s, s) for s in [256, 64, 48, 32, 16]])
iconB256.save(os.path.join(OUT, "window_icon_candidate_B.ico"),
              sizes=[(s, s) for s in [256, 64, 48, 32, 16]])
print("icons saved")

# ---------- 3. 对比验收图 ----------
F = "C:/Windows/Fonts/msyh.ttc"
def font(sz):
    return ImageFont.truetype(F, sz)

W = 1900
pad = 30
row1_h = 430   # 主 logo 原图 vs 黑白版
row2_h = 340   # 白底印刷模拟
row3_h = 460   # 图标候选（多尺寸）
H = pad + row1_h + row2_h + row3_h + pad * 5
canvas = Image.new("RGB", (W, H), (24, 22, 27))
d = ImageDraw.Draw(canvas)

def label(xy, text, sz=22, color=(200, 190, 170)):
    d.text(xy, text, font=font(sz), fill=color)

def paste_on(im, box, bg=(16, 14, 18)):
    """透明图贴到指定 box（先合成底色）"""
    tgt = Image.new("RGB", (box[2] - box[0], box[3] - box[1]), bg)
    t = im.copy()
    t.thumbnail((tgt.width - 20, tgt.height - 20), Image.LANCZOS)
    tgt.paste(t, ((tgt.width - t.width) // 2, (tgt.height - t.height) // 2), t)
    canvas.paste(tgt, (box[0], box[1]))

y = pad
label((pad, y), "① 主 logo 原图（现状 · 暗金）", 24)
paste_on(src, (pad, y + 40, W // 2 - pad, y + row1_h))
label((W // 2 + pad, y), "② 黑白版 ui_logo_gothic_mono.png（新产出）", 24)
paste_on(mono, (W // 2 + pad, y + 40, W - pad, y + row1_h))

y += row1_h + pad
label((pad, y), "③ 黑白版 · 黑字白底模拟（单色印刷场景验证「黑白也能用」）", 24)
# 黑字白底：RGB 用深浅墨（原亮度反相），alpha 沿用原字形 alpha（透明区不会显形）
arr_m = np.array(mono)
lum = arr_m[..., :3].mean(axis=2)
ink = np.clip(255 - lum * 1.15, 18, 235).astype(np.uint8)  # 字亮部→浓墨，字暗部→淡墨
black_on_white = Image.fromarray(
    np.stack([ink, ink - 2, ink + 2, arr_m[..., 3]], axis=2).astype(np.uint8), "RGBA")
white = Image.new("RGB", (W - pad * 2, row2_h - 50), (245, 243, 238))
t = black_on_white.copy()
t.thumbnail((white.width - 40, white.height - 20), Image.LANCZOS)
white.paste(t, ((white.width - t.width) // 2, (white.height - t.height) // 2), t)
canvas.paste(white, (pad, y + 40))

y += row2_h + pad
label((pad, y), "④ 窗口图标候选（翼字款 · 各尺寸可读性预览，不实装）", 24)
gy = y + 44
col_w = (W - pad * 2) // 2
for idx, (icon, name) in enumerate([(iconA256, "候选A 黑底金字"),
                                    (iconB256, "候选B 暗金底黑字")]):
    x0 = pad + idx * col_w
    label((x0 + 10, gy), f"{name}", 20, (184, 146, 74))
    xx = x0 + 10
    for s in SIZES:
        ic = icon.resize((s, s), Image.LANCZOS)
        # 任务栏模拟底
        cell = Image.new("RGB", (s + 16, s + 16), (40, 40, 44))
        cell.paste(ic, (8, 8), ic)
        canvas.paste(cell, (xx, gy + 34))
        label((xx, gy + 44 + s), f"{s}px", 14)
        xx += s + 16 + 18
    label((x0 + 10, gy + 175), "→ outputs/logo_mono/window_icon_candidate_%s.ico" % ("A" if idx == 0 else "B"), 16)

canvas.save(os.path.join(ROOT, "outputs", "logo_mono_preview.png"))
print("preview saved:", canvas.size)
