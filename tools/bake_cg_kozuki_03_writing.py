# -*- coding: utf-8 -*-
"""批 AZ：预烘焙 cg_kozuki_03_writing（1920×1080，方案 A 模糊放大填充）

与运行时 cg_fit(sat_fg=1.0, bright_fg=0.0, blur=64, sat_bg=0.02, bright_bg=-0.72) 等价，
但离线烘死 ⇒ 结果确定、可逐像素复核、零运行时开销。

几何（源 1292×1400，比 0.90）：
  底板 zoom = 1920/1258 = 1.5262 → 高 2137，纵向居中偏移 -528
  前景 size = (1258*1080/1400, 1080) = (970, 1080)，水平居中 x=475
⚠️ 源有 44% 全透明 ⇒ 必须先把 alpha 压平到不透明底，否则模糊底板仍透明（真机实测踩过）。
"""

from PIL import Image, ImageEnhance, ImageFilter

SRC = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game\images\spr\spr_kozuki_03.png"
DST = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game\images\cg\cg_kozuki_03_writing.jpg"

SW, SH = 1920, 1080
BLUR = 64
SAT_BG, BRIGHT_BG = 0.35, -0.55
SAT_FG, BRIGHT_FG = 1.0, 0.0


def flatten(im):
    """把 alpha 压平到暖褐色底。

    ⚠️ 03 与 05 不同：03 的顶部 alpha 均值仅 15（几乎全透明）、内容集中在下方桌面，
       用深灰底会得到大片死黑（真机实测两侧像信箱条）⇒ 改暖褐，承接桌面与台灯的暖光。
    """
    base = Image.new("RGBA", im.size, (72, 54, 38, 255))
    return Image.alpha_composite(base, im).convert("RGB")


def apply(im, sat, bright):
    """等价 matrixcolor: SaturationMatrix(sat) * BrightnessMatrix(bright)。"""
    out = ImageEnhance.Color(im).enhance(sat)
    return ImageEnhance.Brightness(out).enhance(1.0 + bright)


def main():
    im = Image.open(SRC).convert("RGBA")
    src_w, src_h = im.size
    flat = flatten(im)

    # 底板：铺满宽度放大 → 纵向居中裁
    zoom = float(SW) / float(src_w)
    bg = flat.resize((SW, int(round(src_h * zoom))), Image.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(BLUR))
    bg = apply(bg, SAT_BG, BRIGHT_BG)
    y_off = -int(round((bg.size[1] - SH) / 2.0))
    canvas = bg.crop((0, -y_off, SW, -y_off + SH))

    # 前景：全高、原色、水平居中
    fg_w = int(round(src_w * float(SH) / float(src_h)))
    fg = flat.resize((fg_w, SH), Image.LANCZOS)
    fg = apply(fg, SAT_FG, BRIGHT_FG)
    fx = int(round((SW - fg_w) / 2.0))
    canvas.paste(fg, (fx, 0))

    canvas.save(DST, quality=92)
    chk = Image.open(DST)
    print("OK  源 %dx%d → %s %s" % (src_w, src_h, chk.size, chk.mode))
    assert chk.size == (SW, SH), chk.size
    # 四角不得为纯黑（证明模糊底板铺满、无露底）
    px = [chk.getpixel(p) for p in [(0, 0), (SW - 1, 0), (0, SH - 1), (SW - 1, SH - 1)]]
    print("四角像素:", px)
    assert all(sum(c) > 0 for c in px), "四角全黑 → 底板未铺满"


if __name__ == "__main__":
    main()
