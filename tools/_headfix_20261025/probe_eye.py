# -*- coding: utf-8 -*-
"""试探：能否从立绘里稳定定位双眼，并用「瞳距/脸宽」做拉伸判据。

思路：立绘是透明底 RGBA，脸部区域在发顶→肩线之间。眼睛通常在脸的
上半部偏暗（瞳孔）。用灰度 + 形态学找暗色小区域，取左右对称的一对。
"""
import sys
import numpy as np
import cv2

def load_rgba(p):
    """🔴 不能用 cv2.imread：它在 Windows 上读不了**含中文的路径**。
    改用 numpy 读字节 + cv2.imdecode（实测可行）。"""
    data = np.fromfile(p, dtype=np.uint8)
    im = cv2.imdecode(data, cv2.IMREAD_UNCHANGED)
    if im is None:
        return None
    if im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
    elif im.shape[2] == 3:
        im = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
    return im

def face_band(rgba, top_frac=0.0, bot_frac=0.55):
    """返回 (bgr, alpha, y0, y1)：人物主体纵向切片。"""
    a = rgba[:, :, 3]
    ys = np.where((a > 8).any(axis=1))[0]
    if len(ys) == 0:
        return None
    y0, y1 = ys[0], ys[-1]
    h = y1 - y0 + 1
    b = y0 + int(h * top_frac)
    e = y0 + int(h * bot_frac)
    return rgba[b:e], a[b:e], b, e

def find_eyes(rgba):
    band = face_band(rgba)
    if band is None:
        return None
    sub, a, y0, y1 = band
    bgr = sub[:, :, :3]
    alpha = sub[:, :, 3]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    gray[alpha < 200] = 255
    # 眼睛是暗区：阈值取暗于 25% 分位
    vals = gray[alpha > 200]
    if vals.size == 0:
        return None
    thr = max(20, int(np.percentile(vals, 6)))
    dark = (gray < thr).astype(np.uint8) * 255
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(dark, 8)
    if n < 3:
        return None
    # 候选：面积适中、接近水平对称、位于上半部
    H, W = dark.shape
    cands = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < 30 or area > 0.02 * W * H:
            continue
        cy = cent[i][1]
        if cy > H * 0.62:
            continue
        cands.append((cent[i][0], cy, area, w, h))
    if len(cands) < 2:
        return None
    # 找左右一对：面积相近、y 相近、分居中线两侧
    cx0 = W / 2.0
    cands.sort(key=lambda c: -c[2])
    best = None
    for i in range(len(cands)):
        for j in range(i + 1, len(cands)):
            L, R = cands[i], cands[j]
            if (L[0] - cx0) * (R[0] - cx0) >= 0:
                continue
            area_r = min(L[2], R[2]) / float(max(L[2], R[2]))
            dy = abs(L[1] - R[1]) / float(H)
            if area_r < 0.35 or dy > 0.12:
                continue
            d = abs(L[0] - R[0])
            score = area_r - dy * 2
            if best is None or score > best[0]:
                best = (score, L, R, d)
    if not best:
        return None
    _, L, R, d = best
    return {"pupil_dx": d, "W": W, "y0": y0, "iris_y": (L[1] + R[1]) / 2.0, "band_h": H}

if __name__ == "__main__":
    import glob, os
    BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        "美术", "透明底人物立绘")
    GROUPS = [("辻村警部","本轮成果_祗圆_辻村/辻村警部/表情差分"),
              ("山部民生","本轮成果_山部_木更津/山部民生/表情差分"),
              ("夕颜","夕颜_透明底_成果包/表情差分"),
              ("麦卡托鲇","本轮成果-麦卡托-香月/表情差分_麦卡托鲇"),
              ("今镜伊都","本轮成果_伊都_加奈绘/今镜伊都/表情差分"),
              ("河原町祗圆","本轮成果_祗圆_辻村/河原町祗圆/表情差分"),
              ("今镜菅彦","本轮成果_菅彦_雾绘/今镜菅彦/表情差分")]
    for t, rel in GROUPS:
        d = os.path.join(BASE, rel)
        if not os.path.isdir(d): continue
        fs = sorted(p for p in glob.glob(os.path.join(d,"0*.png")) if ".bak" not in p)
        print("\n===", t)
        for p in fs:
            rgba = load_rgba(p)
            if rgba is None: continue
            r = find_eyes(rgba)
            if r:
                print("  %-20s 瞳距=%3d 脸带宽=%d 比=%.4f  眼y=%.0f"
                      % (os.path.basename(p)[:18], r["pupil_dx"], r["W"],
                         r["pupil_dx"]/float(r["W"]), r["iris_y"]))
            else:
                print("  %-20s 未检出" % os.path.basename(p)[:18])
