# -*- coding: utf-8 -*-
"""绿幕色键去背：背景为鲜绿(~47,200,65)。仅当 G 显著高于 R、B 才判绿，
白裙(R≈G≈B)/苍白皮肤/深色头发均不会被误删；边缘 flood + 内部绿洞清除 + 去绿溢色(unmultiply/despill)。"""
import sys, io, os
if not getattr(sys.stdout, "_utf8_wrapped", False):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8'); sys.stdout._utf8_wrapped = True
import numpy as np
from PIL import Image, ImageFilter
from collections import deque

BG_GREEN = np.array([47., 200., 65.])  # 采样背景绿


def _flood_edge(mask):
    h, w = mask.shape
    seen = np.zeros_like(mask, bool); dq = deque()
    for x in range(w):
        for y in (0, h-1):
            if mask[y, x] and not seen[y, x]: seen[y, x] = 1; dq.append((y, x))
    for y in range(h):
        for x in (0, w-1):
            if mask[y, x] and not seen[y, x]: seen[y, x] = 1; dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((-1,0),(1,0),(0,-1),(0,1)):
            ny, nx = y+dy, x+dx
            if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = 1; dq.append((ny, nx))
    return seen


def _internal_green(green, ext, min_area=120):
    internal = green & ~ext
    h, w = green.shape
    lab = np.zeros_like(green, np.int32); kill = np.zeros_like(green, bool); cid = 0
    for y in range(h):
        for x in range(w):
            if internal[y, x] and lab[y, x] == 0:
                cid += 1; lab[y, x] = cid; dq = deque([(y, x)]); ys = []; xs = []
                while dq:
                    cy, cx = dq.popleft(); ys.append(cy); xs.append(cx)
                    for dy, dx in ((-1,0),(1,0),(0,-1),(0,1)):
                        ny, nx = cy+dy, cx+dx
                        if 0 <= ny < h and 0 <= nx < w and internal[ny, nx] and lab[ny, nx] == 0:
                            lab[ny, nx] = cid; dq.append((ny, nx))
                if len(ys) >= min_area:
                    kill[ys, xs] = True
    return kill


def green_cutout(im, g_margin=45, g_min=120, feather=1):
    im = im.convert("RGBA")
    arr = np.array(im, dtype=np.float32)
    rgb = arr[..., :3]; h, w = rgb.shape[:2]
    R, G, B = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    green = (G > g_min) & (G - np.maximum(R, B) > g_margin)
    ext = _flood_edge(green)
    hole = _internal_green(green, ext)
    clear = ext | hole
    alpha = np.where(clear, 0.0, 255.0).astype(np.uint8)
    if feather:
        alpha = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(feather)), np.float32)
    else:
        alpha = alpha.astype(np.float32)
    an = (alpha/255.0)[..., None]
    semi = ((alpha > 8) & (alpha < 245))[..., None]
    # 按背景绿反混合
    t = np.clip(an, 0.02, 1.0)
    dc = np.clip((rgb - BG_GREEN*(1-t))/t, 0, 255)
    out = arr.copy()
    out[..., :3] = np.where(semi, dc, rgb)
    # despill：所有保留像素彻底去绿反光，G 不得高于 R/B 最大值
    oR, oG, oB = out[..., 0], out[..., 1], out[..., 2]
    out[..., 1] = np.minimum(oG, np.maximum(oR, oB))
    out[..., 3] = alpha
    out[alpha < 8] = 0
    return Image.fromarray(out.astype(np.uint8), "RGBA")


if __name__ == "__main__":
    IN = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\tools\_gen_wuhui"
    OUT = os.path.join(IN, "prev"); os.makedirs(OUT, exist_ok=True)
    for n in ["01", "04"]:
        im = Image.open(os.path.join(IN, n+".png")); co = green_cutout(im)
        co.save(os.path.join(OUT, n+"_cut.png"), "PNG")
        a = np.array(co)[..., 3]
        print(n, "透明 %.3f 半透 %.4f"%((a == 0).mean(), ((a >= 8)&(a < 245)).mean()))
        for bgname, col in [("dark",(24,24,30)), ("gray",(128,128,128)), ("green",(47,200,65))]:
            c = Image.alpha_composite(Image.new("RGBA", co.size, (*col, 255)), co).convert("RGB")
            c.save(os.path.join(OUT, f"{n}_{bgname}.jpg"), quality=90)
    print("ok", OUT)
