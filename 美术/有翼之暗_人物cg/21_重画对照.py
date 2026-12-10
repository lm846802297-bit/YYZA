# -*- coding: utf-8 -*-
"""生成重画对照图 + 量化核验（面部明度/饱和度 vs 基准）。
输出：_对照_麦卡托_重画9宫格.jpg / _对照_麦卡托_原vs新.jpg / _对照_夕颜14_前后基准.jpg
"""
import os
import sys

import cv2
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')

PROJ = r"c:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
OLD = os.path.join(PROJ, "17_立绘_去水印版")
NEW = os.path.join(PROJ, "21_重画结果_去水印")
OUT = NEW

MCC = {
    '03': '麦卡托鲇_03_沙龙壁炉讥诮', '04': '麦卡托鲇_04_中庭喷水池',
    '06': '麦卡托鲇_06_雪地查脚印', '08': '麦卡托鲇_08_礼拜堂长椅',
    '10': '麦卡托鲇_10_塔顶血月俯瞰', '17': '麦卡托鲇_17_湖畔望向小船',
    '19': '麦卡托鲇_19_房间内独坐沉思', '20': '麦卡托鲇_20_礼拜堂十字架前惊愕',
}
MCC_REF = os.path.join(OLD, '麦卡托鲇', '麦卡托鲇_01_玄关扶帽檐.jpg')
YUY_REF = os.path.join(OLD, '今镜夕颜', '今镜夕颜_01_肖像画前.jpg')
YUY_OLD14 = os.path.join(OLD, '今镜夕颜', '今镜夕颜_14_静马死后卧床憔悴.jpg')


def imread_u(p):
    return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)


def fit(img, W, H, bg=28):
    h, w = img.shape[:2]
    s = min(W / w, H / h)
    r = cv2.resize(img, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    c = np.full((H, W, 3), bg, np.uint8)
    y = (H - r.shape[0]) // 2
    x = (W - r.shape[1]) // 2
    c[y:y + r.shape[0], x:x + r.shape[1]] = r
    return c


def label(img, text, scale=0.9):
    cv2.putText(img, text, (10, 32), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, text, (10, 32), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 2, cv2.LINE_AA)
    return img


def save(path, img):
    cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(path)


def face_stats(img):
    """头肩区（y 0.02-0.42, x 0.16-0.84）的面部明度/饱和度中位数。"""
    h, w = img.shape[:2]
    top = img[int(h * 0.02):int(h * 0.42), int(w * 0.16):int(w * 0.84)]
    hsv = cv2.cvtColor(top, cv2.COLOR_BGR2HSV)
    v = hsv[:, :, 2].astype(np.float32)
    s = hsv[:, :, 1].astype(np.float32)
    g = cv2.cvtColor(top, cv2.COLOR_BGR2GRAY).astype(np.float32)
    m = (v > 60) & (s < 110)
    if m.sum() < 50:
        return float(np.median(v)), float(np.median(s))
    return float(np.median(v[m])), float(np.median(s[m]))


def hstack_gap(cells, H, gap=8):
    parts = []
    for i, c in enumerate(cells):
        parts.append(c)
        if i < len(cells) - 1:
            parts.append(np.full((H, gap, 3), 28, np.uint8))
    return np.hstack(parts)


def main():
    # ---- A. 麦卡托 9 宫格 ----
    CW, CH, GAP = 340, 520, 8
    cells = [fit(label(imread_u(MCC_REF), 'REF 01'), CW, CH)]
    for k in ['03', '04', '06', '08', '10', '17', '19', '20']:
        p = os.path.join(NEW, '麦卡托鲇', MCC[k] + '.jpg')
        cells.append(fit(label(imread_u(p), k), CW, CH))
    rows = [hstack_gap(cells[i:i + 3], CH, GAP) for i in range(0, 9, 3)]
    grid = np.vstack([np.vstack([r, np.full((GAP, r.shape[1], 3), 28, np.uint8)]) for r in rows])
    save(os.path.join(OUT, '_对照_麦卡托_重画9宫格.jpg'), grid)
    print('A 麦卡托9宫格:', grid.shape)

    # ---- B. 麦卡托 原 vs 新（两排） ----
    CW2, CH2 = 240, 360
    tops, bots = [], []
    for k in ['03', '04', '06', '08', '10', '17', '19', '20']:
        o = imread_u(os.path.join(OLD, '麦卡托鲇', MCC[k] + '.jpg'))
        n = imread_u(os.path.join(NEW, '麦卡托鲇', MCC[k] + '.jpg'))
        tops.append(fit(label(o, 'OLD ' + k), CW2, CH2))
        bots.append(fit(label(n, 'NEW ' + k), CW2, CH2))
    rowt = hstack_gap(tops, CH2, 6)
    rowb = hstack_gap(bots, CH2, 6)
    sep = np.full((10, rowt.shape[1], 3), 28, np.uint8)
    save(os.path.join(OUT, '_对照_麦卡托_原vs新.jpg'), np.vstack([rowt, sep, rowb]))
    print('B 麦卡托原vs新:', rowt.shape[1], 'x', rowt.shape[0] * 2)

    # ---- C. 夕颜 14 前后 + 基准 ----
    o14 = fit(label(imread_u(YUY_OLD14), 'BEFORE 14'), CW, CH)
    r01 = fit(label(imread_u(YUY_REF), 'REF 01'), CW, CH)
    n14 = fit(label(imread_u(os.path.join(NEW, '今镜夕颜', '今镜夕颜_14_静马死后卧床憔悴.jpg')), 'AFTER 14'), CW, CH)
    save(os.path.join(OUT, '_对照_夕颜14_前后基准.jpg'), hstack_gap([o14, r01, n14], CH, GAP))
    print('C 夕颜14对照: ok')

    # ---- 量化核验 ----
    print('\n--- 面部明度(V)/饱和度(S) 中位数：新图 vs 基准 01 ---')
    rv, rs = face_stats(imread_u(MCC_REF))
    print('麦卡托 基准01: V=%.1f S=%.1f' % (rv, rs))
    for k in ['03', '04', '06', '08', '10', '17', '19', '20']:
        v, s = face_stats(imread_u(os.path.join(NEW, '麦卡托鲇', MCC[k] + '.jpg')))
        ov, os_ = face_stats(imread_u(os.path.join(OLD, '麦卡托鲇', MCC[k] + '.jpg')))
        print('  %s  原 V=%.1f S=%.1f  ->  新 V=%.1f S=%.1f  (ΔV=%+.1f ΔS=%+.1f)'
              % (k, ov, os_, v, s, v - rv, s - rs))
    yv, ys = face_stats(imread_u(YUY_REF))
    ov, osx = face_stats(imread_u(YUY_OLD14))
    nv, ns = face_stats(imread_u(os.path.join(NEW, '今镜夕颜', '今镜夕颜_14_静马死后卧床憔悴.jpg')))
    print('夕颜 基准01: V=%.1f S=%.1f' % (yv, ys))
    print('  14  原 V=%.1f S=%.1f  ->  新 V=%.1f S=%.1f  (ΔV=%+.1f ΔS=%+.1f)'
          % (ov, osx, nv, ns, nv - yv, ns - ys))


if __name__ == '__main__':
    main()
