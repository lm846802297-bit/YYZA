# -*- coding: utf-8 -*-
"""夕颜 01_普通（全身重出稿）：去水印 → 白底去背（走 tools/deback_whitebg.py）→ 统一尺寸。

🔴 v1 教训：用 rembg(u2net) 抠这张 ⇒ 裙摆整段被当背景挖掉（张图成半身）。
   白底图必须走 deback_whitebg.py（边界连通 flood fill + 过渡羽化），⛔ 别用语义分割模型。
"""
import glob
import os
import subprocess
import sys

from PIL import Image

WS = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
GEN = os.path.join(WS, "tools", "_gen_yugao_01")
TMP = os.path.join(WS, "tools", "_tmp_gen01")
PREV = os.path.join(WS, "tools", "_tmp_halo_preview")
WMDIR = os.path.join(WS, "美术", "透明底人物立绘", "夕颜_透明底_成果包", "表情差分")
PY = sys.executable

WM = (-128, -114, -26, -10)   # 水印 bbox 相对 (W,H)（2026-10-24 目视定位：x 896~998, y 1422~1526 @1024x1536）


def strip_wm(im):
    im = im.convert("RGB")
    W, H = im.size
    px = im.load()
    x0, y0, x1, y1 = W + WM[0], H + WM[1], W + WM[2], H + WM[3]
    n = 0
    for y in range(max(0, y0), min(H, y1)):
        row_ref = None
        for xx in range(x0 - 1, max(0, x0 - 60), -1):
            c = px[xx, y]
            if min(c) < 245:      # 非背景
                row_ref = c
                break
        if row_ref is None:
            continue
        for x in range(max(0, x0), min(W, x1)):
            c = px[x, y]
            if min(c) >= 246:      # 背景白不动
                continue
            px[x, y] = row_ref
            n += 1
    return im, n


def main():
    os.makedirs(TMP, exist_ok=True)
    src = sorted(glob.glob(os.path.join(GEN, "*.png")))[-1]
    print("源：", os.path.basename(src))
    im, n = strip_wm(Image.open(src))
    print("  去水印 %d px" % n)
    step1 = os.path.join(TMP, "step1_nowm.png")
    im.save(step1)

    # 2) 白底去背（项目既有工具，参数保守：只抠纯白背景，不碰内部孔洞）
    r = subprocess.run([PY, os.path.join(WS, "tools", "deback_whitebg.py"), step1,
                        "--apply", "--no-holes", "--quiet"],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    print("  deback rc=%d" % r.returncode)
    print("  " + (r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""))

    out = Image.open(step1).convert("RGBA")
    p = out.load()
    W, H = out.size
    for y in range(H):
        for x in range(W):
            rr, gg, bb, a = p[x, y]
            if a < 6:
                p[x, y] = (0, 0, 0, 0)
    # 3) 边缘反污染：半透明/边沿线像素的 RGB 用内侧实心像素颜色替代（去白描边）
    px2 = out.load()
    W2, H2 = out.size
    fixed = 0
    for y in range(H2):
        for x in range(W2):
            r, g, b, a = px2[x, y]
            if a == 0 or a >= 250:
                continue
            best = None
            for d in range(1, 5):
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                    nx, ny = x + dx * d, y + dy * d
                    if 0 <= nx < W2 and 0 <= ny < H2:
                        c = px2[nx, ny]
                        if c[3] >= 250:
                            best = c[:3]
                            break
                if best:
                    break
            if best and (0.114 * r + 0.587 * g + 0.299 * b) > (0.114 * best[0] + 0.587 * best[1] + 0.299 * best[2]) + 12:
                px2[x, y] = (best[0], best[1], best[2], a)
                fixed += 1
    print("  边缘反污染 %d px" % fixed)

    # 4) 轮廓白线（alpha=255 但 RGB 白）：轮廓带内亮中性像素改用向内 5px 的颜色
    from PIL import ImageFilter as _IF
    al = out.split()[3]
    trans = al.point(lambda v: 255 if v == 0 else 0)
    band = trans.filter(_IF.MaxFilter(5))          # 距透明 <=2px 的带
    bp = band.load()
    fixed2 = 0
    for y in range(H2):
        for x in range(W2):
            if not bp[x, y]:
                continue
            r, g, b, a = px2[x, y]
            if a == 0:
                continue
            lum = 0.114 * r + 0.587 * g + 0.299 * b
            if lum < 110 or (max(r, g, b) - min(r, g, b)) > 25:
                continue
            # 向内找 4~7px 的实心像素中位色
            cand = []
            for d in (4, 5, 6, 7):
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                    nx, ny = x + dx * d, y + dy * d
                    if 0 <= nx < W2 and 0 <= ny < H2:
                        c = px2[nx, ny]
                        if c[3] >= 250 and not bp[nx, ny]:
                            cand.append(c[:3])
                if len(cand) >= 3:
                    break
            if cand:
                rr = sorted(c[0] for c in cand)[len(cand) // 2]
                gg = sorted(c[1] for c in cand)[len(cand) // 2]
                bb = sorted(c[2] for c in cand)[len(cand) // 2]
                if 0.114 * rr + 0.587 * gg + 0.299 * bb < lum - 25:
                    px2[x, y] = (rr, gg, bb, a)
                    fixed2 += 1
    print("  轮廓白线修正 %d px" % fixed2)

    canvas = Image.new("RGBA", (1024, 1400), (0, 0, 0, 0))
    scale = 1400.0 / H
    nw = int(round(W * scale))
    rs = out.resize((nw, 1400), Image.LANCZOS)
    if nw <= 1024:
        canvas.paste(rs, ((1024 - nw) // 2, 0), rs)
    else:
        canvas = rs.crop(((nw - 1024) // 2, 0, (nw - 1024) // 2 + 1024, 1400))
    dst = os.path.join(WMDIR, "01_普通_去背_候选.png")
    canvas.save(dst)
    bgv = Image.new("RGBA", canvas.size, (20, 22, 30, 255))
    bgv.alpha_composite(canvas)
    bgv.convert("RGB").save(os.path.join(PREV, "new01b_dark.jpg"), quality=92)
    print("  写出：", dst, canvas.size)


if __name__ == "__main__":
    main()
