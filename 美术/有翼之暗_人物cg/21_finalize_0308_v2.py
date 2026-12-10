# -*- coding: utf-8 -*-
"""03/08 二次重画收尾：备份 v1 -> 去水印+缩 1400/q90 -> 覆盖正式名；生成 v1vs_v2vs_基准 对照 + 角部核验。"""
import os, shutil
import cv2
import numpy as np

PROJ = r"c:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
SRC  = os.path.join(PROJ, "21_重画结果", "麦卡托鲇")
DST  = os.path.join(PROJ, "21_重画结果_去水印", "麦卡托鲇")
REF  = os.path.join(PROJ, "17_立绘_去水印版", "麦卡托鲇", "麦卡托鲇_01_玄关扶帽檐.jpg")
MAXEDGE = 1400
WM_ROI = (0.85, 0.93, 1.00, 1.00)

NEW = {
    "03": os.path.join(SRC, "Blend_edit__KEEP_image1_s_exac_2026-09-10T14-00-48.png"),
    "08": os.path.join(SRC, "Blend_edit__KEEP_image1_s_exac_2026-09-10T14-01-12.png"),
}
OUTNAME = {
    "03": "麦卡托鲇_03_沙龙壁炉讥诮.jpg",
    "08": "麦卡托鲇_08_礼拜堂长椅.jpg",
}

def imread_u(p):
    return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)

def save_jpg(path, img, q=90):
    cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tofile(path)

def clean_and_resize(img):
    h, w = img.shape[:2]
    y0, y1 = int(h * WM_ROI[1]), h
    x0, x1 = int(w * WM_ROI[0]), w
    mask = np.zeros((h, w), np.uint8); mask[y0:y1, x0:x1] = 1
    out = cv2.inpaint(img, mask, 7, cv2.INPAINT_TELEA)
    pad = int(min(h, w) * 0.03)
    yy0, xx0 = max(0, y0 - pad), max(0, x0 - pad)
    sub = out[yy0:y1, xx0:x1]
    sub = cv2.bilateralFilter(sub, 5, 25, 25)
    out[yy0:y1, xx0:x1] = sub
    h2, w2 = out.shape[:2]
    s = MAXEDGE / max(h2, w2)
    if s < 1:
        out = cv2.resize(out, (int(round(w2 * s)), int(round(h2 * s))), interpolation=cv2.INTER_AREA)
    return out

def hstack_imgs(imgs, labels, h_target=900, border=14):
    rs = []
    for im, lb in zip(imgs, labels):
        h, w = im.shape[:2]
        sc = h_target / h
        im = cv2.resize(im, (int(round(w * sc)), h_target))
        # label bar
        bar = np.full((46, im.shape[1], 3), (20, 20, 24), np.uint8)
        cv2.putText(bar, lb, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (235, 235, 235), 2)
        rs.append(np.vstack([bar, im]))
    W = sum(r.shape[1] for r in rs) + border * (len(rs) - 1)
    H = h_target + 46
    canvas = np.full((H, W, 3), 255, np.uint8)
    x = 0
    for r in rs:
        canvas[:, x:x + r.shape[1]] = r
        x += r.shape[1] + border
    return canvas

os.makedirs(DST, exist_ok=True)
ref = imread_u(REF)

for k in ("03", "08"):
    raw = imread_u(NEW[k])
    if raw is None:
        print("READ_FAIL", NEW[k]); continue
    # 备份 v1
    v1path = os.path.join(DST, OUTNAME[k])
    bak = os.path.join(DST, OUTNAME[k][:-4] + "_v1.jpg")
    if os.path.exists(v1path) and not os.path.exists(bak):
        shutil.copy(v1path, bak)
    # 收尾 -> 覆盖正式名
    out = clean_and_resize(raw)
    save_jpg(v1path, out)
    # 角部核验
    ch, cw = out.shape[:2]
    crop = out[int(ch * 0.85):, int(cw * 0.75):]
    crop = cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
    cv2.imencode('.png', crop)[1].tofile(
        os.path.join(DST, "_check_0308_v2_%s_corner.png" % k))
    # 对照 v1 vs v2 vs 基准
    v1 = imread_u(bak) if os.path.exists(bak) else out
    ref_s = cv2.resize(ref, None, fx=out.shape[0]/ref.shape[0], fy=out.shape[0]/ref.shape[0], interpolation=cv2.INTER_AREA)
    mont = hstack_imgs([v1, out, ref_s], ["v1(旧重画)", "v2(本次)", "基准01"])
    save_jpg(os.path.join(DST, "_对照_03v08_%s_v1v2ref.jpg" % k, ), mont) if False else None
    cv2.imencode('.jpg', mont, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tofile(
        os.path.join(DST, "_对照_0308_%s_v1v2ref.jpg" % k))
    print("%s -> %dx%d  (v1 backed up: %s)" % (k, out.shape[1], out.shape[0], os.path.exists(bak)))

print("\nDone. DST =", DST)
