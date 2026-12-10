# -*- coding: utf-8 -*-
"""生成立绘去背：仅从四缘 flood 清除高亮度低彩度的浅色棋盘/白底（不做内部洞删除，
避免误删白领/皮肤）；边缘 1px 羽化 + 外缘 unmultiply + 低 alpha 清零。erode=0。"""
import sys, io, os
if not getattr(sys.stdout, "_utf8_wrapped", False):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stdout._utf8_wrapped = True
import numpy as np
from PIL import Image, ImageFilter
from collections import deque


def flood_from_edge(bgmask):
    h, w = bgmask.shape
    seen = np.zeros_like(bgmask, bool)
    dq = deque()
    for x in range(w):
        for y in (0, h-1):
            if bgmask[y, x] and not seen[y, x]: seen[y, x] = 1; dq.append((y, x))
    for y in range(h):
        for x in (0, w-1):
            if bgmask[y, x] and not seen[y, x]: seen[y, x] = 1; dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((-1,0),(1,0),(0,-1),(0,1)):
            ny, nx = y+dy, x+dx
            if 0 <= ny < h and 0 <= nx < w and bgmask[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = 1; dq.append((ny, nx))
    return seen


def internal_bg_holes(bg, ext, V, SP, min_area=800, mv=235, msp=8):
    """清除被人物包围的背景洞：浅色候选且未与边缘连通，连通块需同时满足
    面积>=min_area、均亮度>=mv、均彩度<=msp（白领/皮肤因彩度或面积不达标而保留）。"""
    internal = bg & ~ext
    h, w = bg.shape
    lab = np.zeros_like(bg, np.int32); kill = np.zeros_like(bg, bool); cid = 0
    for y in range(h):
        for x in range(w):
            if internal[y, x] and lab[y, x] == 0:
                cid += 1; lab[y, x] = cid
                dq = deque([(y, x)]); ys = []; xs = []
                while dq:
                    cy, cx = dq.popleft(); ys.append(cy); xs.append(cx)
                    for dy, dx in ((-1,0),(1,0),(0,-1),(0,1)):
                        ny, nx = cy+dy, cx+dx
                        if 0 <= ny < h and 0 <= nx < w and internal[ny, nx] and lab[ny, nx] == 0:
                            lab[ny, nx] = cid; dq.append((ny, nx))
                area = len(ys)
                if area >= min_area and V[ys, xs].mean() >= mv and SP[ys, xs].mean() <= msp:
                    kill[ys, xs] = True
    return kill


def cutout(im, v_th=212, sp_th=22, feather=1):
    im = im.convert("RGBA")
    arr = np.array(im, dtype=np.float32)
    rgb = arr[..., :3]; h, w = rgb.shape[:2]
    V = rgb.mean(2); SP = rgb.max(2)-rgb.min(2)
    bg = (V >= v_th) & (SP <= sp_th)
    ext = flood_from_edge(bg)
    hole = internal_bg_holes(bg, ext, V, SP)
    clear = ext | hole
    alpha = np.where(clear, 0.0, 255.0).astype(np.uint8)
    if feather:
        alpha = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(feather)), dtype=np.float32)
    else:
        alpha = alpha.astype(np.float32)
    # 外缘半透 unmultiply（按近白背景 245 反混合），仅 alpha 8..245
    an = alpha/255.0
    semi = (alpha > 8) & (alpha < 245)
    t = np.clip(an, 0.02, 1.0)[..., None]
    dc = np.clip((rgb-245.0*(1-t))/t, 0, 255)
    out = arr.copy()
    for c in range(3):
        out[..., c] = np.where(semi, dc[..., c], rgb[..., c])
    out[..., 3] = alpha
    low = alpha < 8
    out[low] = 0
    return Image.fromarray(out.astype(np.uint8), "RGBA")


if __name__ == "__main__":
    # 原型：对暂存图去背并输出深底预览
    IN = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\tools\_gen_arima"
    OUT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\tools\_gen_arima\prev"
    os.makedirs(OUT, exist_ok=True)
    for n in ["01", "02"]:
        im = Image.open(os.path.join(IN, n+".png"))
        co = cutout(im)
        co.save(os.path.join(OUT, n+"_cut.png"), "PNG")
        a = np.array(co)[..., 3]
        print(n, "透明占比 %.3f"%(a == 0).mean(), "半透占比 %.4f"%(((a >= 8)&(a < 245)).mean()))
        dark = Image.alpha_composite(Image.new("RGBA", co.size, (24,24,30,255)), co).convert("RGB")
        dark.save(os.path.join(OUT, n+"_dark.jpg"), quality=90)
        green = Image.alpha_composite(Image.new("RGBA", co.size, (58,138,88,255)), co).convert("RGB")
        green.save(os.path.join(OUT, n+"_green.jpg"), quality=90)
    print("previews ->", OUT)
