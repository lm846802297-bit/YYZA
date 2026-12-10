# -*- coding: utf-8 -*-
"""游戏内 spr 木更津（今镜雾绘）表情差分系列去水印（2026-10-20 · 主人裁定）。

背景
----
审计（outputs/去水印水位核对_20261020.md）组共模确认：`YYZA/game/images/spr/`
的 `spr_mitsue_01*` 系列（655x1400，真 alpha PNG）9 张带固定「元宝／AI生成」
浅色水印（右下角），已实装进游戏（images_spr_png.rpy 声明、d3_amine.rpy 使用）
⇒ 玩家可见，须清除。全仓无干净源（⛔ 无 spr_mitsue_01 副本）⇒ 用 inpaint。

方法
----
1) 水印 mask：按 wm_remove_art.py 的归一化几何（右下 ROI：宽 0.0781*短边、
   高 0.0462*短边、距右 0.0269*短边、距下 0.0306*短边），取 ROI 内
   「亮且低饱和」(mn>118, mx-mn<58) 且 alpha>=128 的像素，跨 9 张投票取
   共模足印（votes>=ceil(0.55*9)=5）→ 该足印即水印像素（固定位置、跨图共有）。
2) 对共模足印做形态学膨胀 3px 覆盖抗锯齿边缘，并交 alpha>=128。
3) 只对 BGR 三通道 cv2.inpaint(Telea, radius=5)；alpha 通道 ⛔ 不动。
4) apply 前先备份到 assets_archive/spr_wm_bak_20261020/（原字节不动）。
   写盘用 cv2.imencode(IMWRITE_PNG_COMPRESSION=6) + tofile（CJK 路径安全）。

用法
----
    wm env python tools/wm_fix_spr_mitsue.py scan     # 只读：打印水印足印与每张 f_roi
    wm env python tools/wm_fix_spr_mitsue.py dry      # 干跑：写到 _tmp_wm_out/spr_mitsue + 拼图
    wm env python tools/wm_fix_spr_mitsue.py apply    # 备份后覆盖原图
    wm env python tools/wm_fix_spr_mitsue.py verify   # 复核：再测每张 f_roi（应≈0）
"""
from __future__ import annotations
import os
import shutil
import sys
import argparse
import datetime as dt

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
import cv2

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPR = os.path.join(BASE, "YYZA", "game", "images", "spr")
ARCHIVE = os.path.join(BASE, "assets_archive", "spr_wm_bak_20261020")
TMP = os.path.join(BASE, "_tmp_wm_out", "spr_mitsue")
CHECK = os.path.join(BASE, "_tmp_wm_out", "spr_mitsue_check.png")

W_RATIO, H_RATIO = 0.0781, 0.0462
MR_RATIO, MB_RATIO = 0.0269, 0.0306
BRIGHT_MIN, SAT_MAX = 118, 58
C_SUP = 0.40          # 逐图 support 阈值（与审计探针一致）
DILATE = 3            # 膨胀像素（覆盖抗锯齿边缘）
RADIUS = 5            # inpaint 邻域半径
THR = 0.55            # 共模投票阈值比例

# 9 张（组共模确认带水印；base + 8 表情差分）
FILES = ["spr_mitsue_01.png"] + [
    "expr/spr_mitsue_01_%s.png" % s for s in ["cg", "cl", "fe", "ne", "sa", "sh", "sm", "su"]
]


def imread_any(path):
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)


def imwrite_png(path, img):
    ok, buf = cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, 6])
    if not ok:
        raise RuntimeError("encode failed: %s" % path)
    buf.tofile(path)


def wm_roi(w, h):
    s = min(w, h)
    ww, hh = int(round(W_RATIO * s)), int(round(H_RATIO * s))
    x1 = w - int(round(MR_RATIO * s))
    y1 = h - int(round(MB_RATIO * s))
    return (x1 - ww, y1 - hh, x1, y1)


def bright_lowsat(bgr):
    mn = bgr.min(axis=2)
    mx = bgr.max(axis=2)
    return (mn > BRIGHT_MIN) & ((mx - mn) < SAT_MAX)


def load(path):
    img = imread_any(path)
    if img is None or img.ndim != 3 or img.shape[2] != 4:
        raise RuntimeError("非 4 通道 PNG（真 alpha）: %s shape=%s" % (path, None if img is None else img.shape))
    bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    return bgr, img[:, :, 3], img


def f_roi(bgr, alpha, box):
    x0, y0, x1, y1 = box
    m = bright_lowsat(bgr[y0:y1, x0:x1])
    sa = alpha[y0:y1, x0:x1] >= 128
    n = int(sa.sum())
    if n == 0:
        return -1.0, 0
    return float((m & sa).sum()) / n, int((m & sa).sum())


def build_masks():
    """返回 (roi, common_mask(全图坐标), per_file_info)。"""
    dims = {}
    infos = []
    for rel in FILES:
        p = os.path.join(SPR, rel)
        bgr, alpha, _ = load(p)
        dims[(bgr.shape[1], bgr.shape[0])] = dims.get((bgr.shape[1], bgr.shape[0]), 0) + 1
        infos.append((rel, p, bgr, alpha))
    assert len(dims) == 1, "尺寸不一致: %s" % dims
    w, h = dims.popitem()[0]
    box = wm_roi(w, h)
    x0, y0, x1, y1 = box
    votes = np.zeros((y1 - y0, x1 - x0), np.int32)
    for rel, p, bgr, alpha in infos:
        m = bright_lowsat(bgr[y0:y1, x0:x1]) & (alpha[y0:y1, x0:x1] >= 128)
        votes += m.astype(np.int32)
    thr = max(2, int(np.ceil(THR * len(infos))))
    common = votes >= thr
    foot = np.zeros((h, w), np.uint8)
    foot[y0:y1, x0:x1] = common.astype(np.uint8)
    if DILATE > 0:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * DILATE + 1, 2 * DILATE + 1))
        foot = cv2.dilate(foot, k)
    return box, foot, infos, int(common.sum())


def scan():
    box, foot, infos, ncommon = build_masks()
    x0, y0, x1, y1 = box
    area = foot[y0:y1, x0:x1].size
    print("水印共模足印: 尺寸=%dx%d bbox=(%d,%d)-(%d,%d) 占ROI=%.3f"
          % (x1 - x0, y1 - y0, x0, y0, x1, y1, ncommon / area))
    print("共模阈值=votes>=%d（9 张投票，位置固定 ⇒ 该足印即水印）" % max(2, int(np.ceil(THR * 9))))
    for rel, p, bgr, alpha in infos:
        f, sup = f_roi(bgr, alpha, box)
        cm = foot[y0:y1, x0:x1] > 0
        m = bright_lowsat(bgr[y0:y1, x0:x1]) & (alpha[y0:y1, x0:x1] >= 128)
        cov = float((m & cm).sum()) / max(1, int(cm.sum()))
        print("  f_roi=%5.3f 对足印覆盖率=%.2f  -> %s"
              % (f, cov, "疑似水印" if cov >= C_SUP else "干净(内容差异)"))
    return box, foot, infos


def build_sheet(before, after, box, sample=None):
    """before/after 拼图：水印 bbox 放大对比（便于目检）。"""
    h0, w0 = before[0].shape[:2]
    x0, y0, x1, y1 = box
    pad = 12
    cx0, cy0 = max(0, x0 - pad), max(0, y0 - pad)
    cx1, cy1 = min(w0, x1 + pad), min(h0, y1 + pad)
    scale = 6
    tiles = []
    for rel, b, a in zip(FILES, before, after):
        bb = b[cy0:cy1, cx0:cx1]
        aa = a[cy0:cy1, cx0:cx1]
        bb = cv2.resize(bb, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
        aa = cv2.resize(aa, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
        pair = np.concatenate([bb, np.full((bb.shape[0], 3, 3), 255, np.uint8), aa], axis=1)
        cv2.putText(pair, rel.split("/")[-1][:22], (4, 16),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 255), 1, cv2.LINE_AA)
        tiles.append(pair)
    th = max(t.shape[0] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, th - t.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=(40, 40, 40)) for t in tiles]
    rows = [np.concatenate(tiles[i:i + 3], axis=1) for i in range(0, len(tiles), 3)]
    tw = max(r.shape[1] for r in rows)
    rows = [cv2.copyMakeBorder(r, 0, 0, 0, tw - r.shape[1], cv2.BORDER_CONSTANT, value=(40, 40, 40)) for r in rows]
    sheet = np.concatenate(rows, axis=0)
    cv2.putText(sheet, "BEFORE | AFTER   crop=(%d,%d)-(%d,%d) scale x%d"
                % (cx0, cy0, cx1, cy1, scale), (6, th + 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 1, cv2.LINE_AA)
    return sheet


def process_one(bgr, alpha, foot):
    """只 inpaint BGR 的水印区域；alpha 不动。返回处理后的 4 通道图。"""
    m = (foot > 0) & (alpha >= 128)
    if int(m.sum()) == 0:
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
    out = bgr.copy()
    out[m] = cv2.inpaint(bgr, m.astype(np.uint8), RADIUS, cv2.INPAINT_TELEA)[m]
    return cv2.cvtColor(out, cv2.COLOR_BGR2BGRA)


def dry():
    box, foot, infos = scan()
    os.makedirs(TMP, exist_ok=True)
    before, after = [], []
    for rel, p, bgr, alpha in infos:
        clean = process_one(bgr, alpha, foot)
        dst = os.path.join(TMP, os.path.basename(rel))
        imwrite_png(dst, clean)
        f, _ = f_roi(bgr, alpha, box)
        cbg, ca = clean[:, :, :3], clean[:, :, 3]
        fc, _ = f_roi(cbg, ca, box)
        before.append(bgr)
        after.append(cbg)
        print("  dry %-34s f_roi %.3f -> %.3f  bytes=%d"
              % (os.path.basename(rel), f, fc, os.path.getsize(dst)))
    sheet = build_sheet(before, after, box)
    imwrite_png(CHECK, sheet)
    print("干跑产物: %s  （对比拼图: %s）" % (TMP, CHECK))


def apply():
    box, foot, infos = scan()
    os.makedirs(ARCHIVE, exist_ok=True)
    stamp = dt.datetime.now().strftime("%H%M%S")
    for rel, p, bgr, alpha in infos:
        clean = process_one(bgr, alpha, foot)
        bak = os.path.join(ARCHIVE, "%s.%s.bak" % (os.path.basename(rel), stamp))
        with open(p, "rb") as fh:
            raw = fh.read()
        shutil.copy2(p, bak)  # 备份走 shutil.copy2（判据 35hz：⛔ 不裸 open(...,"wb") 写盘）
        imwrite_png(p, clean)
        f, _ = f_roi(bgr, alpha, box)
        cbg, ca = clean[:, :, :3], clean[:, :, 3]
        fc, _ = f_roi(cbg, ca, box)
        print("  apply %-34s %d -> %d bytes  f_roi %.3f -> %.3f  备份=%s"
              % (os.path.basename(rel), len(raw), os.path.getsize(p), f, fc, os.path.basename(bak)))
    print("备份目录: %s" % ARCHIVE)


def verify():
    box, foot, infos = scan()
    bad = 0
    for rel, p, bgr, alpha in infos:
        f, _ = f_roi(bgr, alpha, box)
        flag = "OK" if f < 0.02 else "STILL"
        if f >= 0.02:
            bad += 1
        print("  verify %-34s f_roi=%.4f %s" % (os.path.basename(rel), f, flag))
    print("仍带水印: %d / %d" % (bad, len(infos)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["scan", "dry", "apply", "verify"])
    a = ap.parse_args()
    if a.mode == "scan":
        scan()
    elif a.mode == "dry":
        dry()
    elif a.mode == "apply":
        apply()
    else:
        verify()


if __name__ == "__main__":
    main()