# -*- coding: utf-8 -*-
"""轮廓白线去除（color decontamination）—— 正式版

问题：人物轮廓外侧有 1~5px 的亮白带（白底去背后残留 / 生成时的白描边）。
      alpha 几乎满值、RGB 被白底污染，在深色背景上表现为一圈白色轮廓光。

做法：
  1) 参考亮度 refL：透明区填值后做中值滤波（窗口内白边只占少数 -> 中位落在真实内部色）
  2) 白线定位：距透明区 <= D_MAX 且 L > refL + DELTA
  3) 取色：最近邻的「非白线不透明像素」颜色（不混合，避免灰痕）
  4) alpha 不动 —— 轮廓不缩水；仅清掉 D<=2 且 alpha<=12 的不可见孤立点

双端（美术成果包 / 游戏侧）各自独立处理，互不覆盖。
"""
import argparse
import os
import sys

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import wb_io  # noqa: E402

ART_DIR = os.path.join(ROOT, "美术", "透明底人物立绘", "夕颜_透明底_成果包")
GAME_SPR = os.path.join(ROOT, "YYZA", "game", "images", "spr")

MED_K = 15
D_MAX = 5
DELTA = 25
SEED_ALPHA = 200
TOPHAT_SEED_MAX = 6
L_MIN = 130          # 绝对亮度门槛：帽檐反光约 95，真白边 130~240
TAG = "rimline_20261024"

# 表情差分：美术名 -> 游戏侧相对 GAME_SPR 的路径
EXPR = [
    ("表情差分/01_普通_去背.png", "expr/spr_yugao_01_ne.png"),
    ("表情差分/02_微笑_去背.png", "expr/spr_yugao_01_sm.png"),
    ("表情差分/03_悲伤_去背.png", "expr/spr_yugao_01_sa.png"),
    ("表情差分/04_愤怒_去背.png", "expr/spr_yugao_01_an.png"),
    ("表情差分/05_惊讶_去背.png", "expr/spr_yugao_01_su.png"),
    ("表情差分/06_娇羞_去背.png", "expr/spr_yugao_01_sh.png"),
    ("表情差分/07_恐惧_去背.png", "expr/spr_yugao_01_fe.png"),
    ("表情差分/08_冷静_去背.png", "expr/spr_yugao_01_cl.png"),
]
SCENE = [
    ("今镜夕颜_03_长桌冷眼旁观.png", "spr_yugao_03.png"),
]


def luma(rgb):
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def dist_map(A):
    """到最近透明像素的距离。⚠️ 画布外框也算透明边界：
    否则贴着图片边缘的像素（如裙摆底缘）距离为无穷大，白边永远检测不到。"""
    pad = 3
    ap = np.pad(A, pad, constant_values=0)
    trans = (ap == 0).astype(np.uint8)
    d = cv2.distanceTransform(1 - trans, cv2.DIST_L2, 5)
    return d[pad:pad + A.shape[0], pad:pad + A.shape[1]]


def fill_transparent(val, mask, rounds=60):
    out = val.astype(np.float32).copy()
    out[~mask] = 0.0
    w = mask.astype(np.float32)
    known = mask.copy()
    k3 = np.ones((3, 3), np.float32)
    for _ in range(rounds):
        if known.all():
            break
        s = cv2.filter2D(out, -1, k3, borderType=cv2.BORDER_REPLICATE)
        wc = cv2.filter2D(w, -1, k3, borderType=cv2.BORDER_REPLICATE)
        cand = (wc > 0.5) & (~known)
        if not cand.any():
            break
        out = np.where(cand, s / np.maximum(wc, 1e-6), out)
        w = np.where(cand, 1.0, w)
        known = known | cand
    return out


def nearest_color(seed, rgb):
    """返回每个像素最近 seed 像素的颜色（最近邻，不混合）。"""
    inv = (~seed).astype(np.uint8)
    _dist, labels = cv2.distanceTransformWithLabels(
        inv, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    coords = np.argwhere(seed)
    if len(coords) == 0:
        return rgb.astype(np.float32)
    idx = labels.astype(np.int64) - 1
    # cv2 按行优先从 1 开始编号，与 argwhere 顺序一致
    idx = np.clip(idx, 0, len(coords) - 1)
    ys = coords[idx, 0]
    xs = coords[idx, 1]
    return rgb.astype(np.float32)[ys, xs]


def propagate_color(seed, rgb, rounds=12):
    """由 seed 向外加权扩散取色（平滑，无跨区硬边）。"""
    ref = rgb.astype(np.float32).copy()
    ref[~seed] = 0.0
    w = seed.astype(np.float32)
    known = seed.copy()
    k3 = np.ones((3, 3), np.float32)
    for _ in range(rounds):
        ch = [cv2.filter2D(ref[..., i], -1, k3, borderType=cv2.BORDER_REPLICATE)
              for i in range(3)]
        wc = cv2.filter2D(w, -1, k3, borderType=cv2.BORDER_REPLICATE)
        cand = (wc > 0.5) & (~known)
        if not cand.any():
            break
        for i in range(3):
            ref[..., i] = np.where(cand, ch[i] / np.maximum(wc, 1e-6), ref[..., i])
        w = np.where(cand, 1.0, w)
        known = known | cand
    return ref, known


def process(arr, dmax=D_MAX, delta=DELTA, med_k=MED_K):
    A = arr[..., 3].astype(np.int32)
    rgb = arr[..., :3].astype(np.float32)
    L = luma(rgb)
    D = dist_map(A)
    opq = A > 0

    # 参考亮度：透明区填值后做中值滤波。
    # 窗口内白边只占少数 -> 中位落在真实内部色；成片白（头纱/珍珠）窗口内居多 -> 仍为白，天然受保护。
    Lfill = fill_transparent(np.where(opq, L, 0.0), opq)
    refL = cv2.medianBlur(np.clip(Lfill, 0, 255).astype(np.uint8), med_k).astype(np.float32)

    band = (D <= dmax) & opq
    # 双判据：既要「比内侧亮 DELTA」，又要「绝对够亮」。
    # 只用相对判据会把帽檐的暖色反光（L≈95，与内侧同色）一起清掉 -> 出现硬边。
    bright = band & (L > refL + delta) & (L >= L_MIN)

    # 取色种子：非白线的不透明像素，由内向外加权扩散（平滑，避免跨区取色产生硬边）
    seed = opq & (~bright) & (A >= SEED_ALPHA)
    refrgb, known = propagate_color(seed, rgb)

    out = arr.copy()
    bright = bright & known
    out[..., :3][bright] = np.clip(refrgb[bright], 0, 255).astype(np.uint8)
    low = (D <= 2) & opq & (A <= 12)
    out[..., 3][low] = 0

    stats = dict(band=int(band.sum()), bright=int(bright.sum()), low=int(low.sum()),
                 d0=float(np.clip(L - refL, 0, 255)[band].sum()),
                 d1=float(np.clip(luma(out[..., :3].astype(np.float32)) - refL, 0, 255)[band].sum()))
    return out, stats


def composite(arr, bg=(56, 60, 66)):
    a01 = arr[..., 3:4].astype(np.float32) / 255.0
    b = np.array(bg, np.float32)
    return (arr[..., :3].astype(np.float32) * a01 + b * (1 - a01)).astype(np.uint8)


def write_png(path, data):
    """二进制写盘：备份 → 临时文件 → os.replace（判据 30c / 35oe）。"""
    wb_io.backup(path, TAG)
    tmp = path + ".tmp_wb"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def rim_stat(arr):
    """贴合本任务的量化：贴轮廓的浅色低饱和像素（＝白边）。"""
    A = arr[..., 3].astype(np.int32)
    rgb = arr[..., :3].astype(np.int32)
    L = luma(rgb.astype(np.float32))
    D = dist_map(A)
    ch = rgb.max(axis=2) - rgb.min(axis=2)
    near = (D <= 3) & (A > 0)
    return int((near & (L >= 150) & (ch <= 25)).sum()), int((near & (L >= 200)).sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--only", default="", help="只处理名称含该子串的文件")
    args = ap.parse_args()

    targets = []
    for a, g in EXPR:
        targets.append(os.path.join(ART_DIR, a))
        targets.append(os.path.join(GAME_SPR, g))
    for a, g in SCENE:
        targets.append(os.path.join(ART_DIR, a))
        targets.append(os.path.join(GAME_SPR, g))

    print("=" * 104)
    print("轮廓白线去除 ｜ D_MAX=%d DELTA=%d L_MIN=%d MED_K=%d ｜ %s"
          % (D_MAX, DELTA, L_MIN, MED_K, "APPLY" if args.apply else "dry-run"))
    print("=" * 104)
    print("%-40s %5s %6s %13s %13s" % ("文件", "带", "处理px", "白边 前→后", "刺眼白 前→后"))
    print("-" * 104)
    tb = tp = 0
    for path in targets:
        name = os.path.basename(path)
        if args.only and args.only not in name:
            continue
        if not os.path.exists(path):
            print("%-40s ⛔ 不存在" % name)
            continue
        arr = np.asarray(Image.open(path).convert("RGBA"))
        out, st = process(arr)
        tb += st["band"]
        tp += st["bright"]
        s0, v0 = rim_stat(arr)
        s1, v1 = rim_stat(out)
        print("%-40s %5d %6d %6d->%-6d %6d->%-6d"
              % (name, st["band"], st["bright"], s0, s1, v0, v1))
        if args.apply and st["bright"]:
            import io
            buf = io.BytesIO()
            Image.fromarray(out, "RGBA").save(buf, format="PNG", optimize=True)
            write_png(path, buf.getvalue())
    print("-" * 104)
    print("%-40s %5d %6d" % ("合计", tb, tp))
    if not args.apply:
        print("\n[dry-run] 加 --apply 才写盘")
    return 0


if __name__ == "__main__":
    sys.exit(main())
