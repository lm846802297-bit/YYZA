# -*- coding: utf-8 -*-
"""
全角色画风排查 · 对照图生成
- 自动定位面部（肤色最大连通域），统一裁切 + 等尺寸
- 每角色输出一张 5x4 面部网格 + 一张 5x4 全身网格
"""
import os, re, glob, json
import numpy as np
import cv2

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\立绘\有翼之暗_立绘项目"
SRC = os.path.join(ROOT, "17_立绘_去水印版")
OUT = os.path.join(ROOT, "19_全角色画风排查")


def imread(p):
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite(p, img, q=92):
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), q])
    if ok:
        buf.tofile(p)
    return ok


def num_of(p):
    m = re.search(r"_(\d{2})_", os.path.basename(p))
    return m.group(1) if m else "??"


def face_box(img):
    """自动定位面部：上半部肤色最大连通域 -> 返回 (cx, cy, side)；失败返回 None"""
    h, w = img.shape[:2]
    top = img[: int(h * 0.72)]
    ycrcb = cv2.cvtColor(top, cv2.COLOR_BGR2YCrCb)
    Y, Cr, Cb = [ycrcb[:, :, i] for i in range(3)]
    m = ((Cr >= 133) & (Cr <= 180) & (Cb >= 77) & (Cb <= 132) & (Y > 40)).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(m, 8)
    if n <= 1:
        return None
    idx = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    area = stats[idx, cv2.CC_STAT_AREA]
    if area < (h * w) * 0.0025:      # 太小 -> 认为没找到脸（远景/背身）
        return None
    cx, cy = cent[idx]
    bw, bh = stats[idx, cv2.CC_STAT_WIDTH], stats[idx, cv2.CC_STAT_HEIGHT]
    side = int(max(bw, bh) * 2.4)
    return cx, cy, side, area / float(h * w)


def crop_square(img, box, size):
    h, w = img.shape[:2]
    if box is None:
        # 兜底：固定取头肩区
        x0, y0, x1, y1 = int(w * .20), int(h * .02), int(w * .80), int(h * .48)
    else:
        cx, cy, side, _ = box
        x0 = int(cx - side / 2); x1 = x0 + side
        y0 = int(cy - side * 0.62); y1 = y0 + side
    # 裁剪并 padding（越界补黑）
    px0, py0 = max(0, -x0), max(0, -y0)
    x0c, y0c = max(0, x0), max(0, y0)
    x1c, y1c = min(w, x1), min(h, y1)
    sub = img[y0c:y1c, x0c:x1c]
    if sub.size == 0:
        sub = img[: h // 2, :]
    return cv2.resize(sub, (size, size), interpolation=cv2.INTER_AREA)


def paste(canvas, tile, r, c, tsize, pad, label, bg):
    y = pad + r * (tsize + pad + 22)
    x = pad + c * (tsize + pad)
    canvas[y:y + tsize, x:x + tsize] = tile
    cv2.rectangle(canvas, (x, y + tsize), (x + tsize, y + tsize + 22), bg, -1)
    cv2.putText(canvas, label, (x + 6, y + tsize + 17),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)


def grid(paths, boxes_meta, size, cols, title, outfile, mode="face"):
    rows = int(np.ceil(len(paths) / cols))
    pad = 8
    H = 42 + rows * (size + pad + 22) + pad
    W = cols * (size + pad) + pad
    canvas = np.full((H, W, 3), 24, np.uint8)
    cv2.putText(canvas, title, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.72,
                (235, 225, 200), 1, cv2.LINE_AA)
    for i, p in enumerate(paths):
        r, c = divmod(i, cols)
        img = imread(p)
        box = boxes_meta[os.path.basename(p)]
        if mode == "face":
            tile = crop_square(img, box, size)
            mark = "" if box else " *"
        else:
            h, w = img.shape[:2]
            tw = size
            th = int(tw * h / w)
            tile = cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA)
            if th > size:
                tile = tile[:size]
            canvas_t = np.full((size, size, 3), 16, np.uint8)
            yoff = (size - tile.shape[0]) // 2
            xoff = (size - tile.shape[1]) // 2
            canvas_t[yoff:yoff + tile.shape[0], xoff:xoff + tile.shape[1]] = tile
            tile = canvas_t
            mark = ""
        paste(canvas, tile, r, c, size, pad, num_of(p) + mark, (46, 46, 46))
    imwrite(outfile, canvas)
    return outfile


def main():
    chars = sorted(os.listdir(SRC))
    meta = {}
    for ch in chars:
        d = os.path.join(SRC, ch)
        paths = sorted(glob.glob(os.path.join(d, "*.jpg")))
        if not paths:
            continue
        boxes = {}
        for p in paths:
            img = imread(p)
            boxes[os.path.basename(p)] = face_box(img)
        meta[ch] = {k: (None if v is None else [float(v[0]), float(v[1]), int(v[2]), float(v[3])])
                    for k, v in boxes.items()}
        grid(paths, boxes, 216, 5, "%s  FACE GRID (auto-crop)" % ch,
             os.path.join(OUT, "%s_面部网格.jpg" % ch), "face")
        grid(paths, boxes, 216, 5, "%s  FULL BODY GRID" % ch,
             os.path.join(OUT, "%s_全身网格.jpg" % ch), "full")
        print("done", ch, len(paths))
    with open(os.path.join(OUT, "face_boxes.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
