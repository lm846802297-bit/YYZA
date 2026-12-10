# -*- coding: utf-8 -*-
"""鸦 DLC 美术去水印重制（按幅面分组 -> 组内共模掩码 -> Telea inpaint）。

方法（2026-10-14 定案，见 §方法）：
  水印「元宝 / AI生成」双行灰白半透明字，位置随图幅短边等比缩放：
      宽 = 0.0781*short   高 = 0.0462*short
      距右 = 0.0269*short 距下 = 0.0306*short
  它是同幅面组内**唯一共模**的叠加物 => 组内多图取交即可得到纯水印足印
  （逐图内容不同会互相抵消）。判据 = 「亮且低饱和」(mn>118 且 mx-mn<58) 在
  组内 >=70% 的图上成立。得到 tight mask 后 5x5 膨胀 ~2px，用 cv2.inpaint
  TELEA r=3 填充（⛔ 不掩矩形 ROI、⛔ 不用大圆盘 —— 两者都会糊掉画面细节）。

用法（必须用 wm env 解释器，主解释器无 cv2，判据 35hx）：
  & "C:\\Users\\84680\\.workbuddy\\binaries\\python\\envs\\wm\\Scripts\\python.exe" tools/wm_remove_art.py --scan
  ... --dry      # 输出到 tools/_tmp_wm_out2/
  ... --apply    # 输出到 美术/鸦dlc美术/去水印重制_20261014/
"""
import os
import sys
import argparse

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
import cv2

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
SRC = os.path.join(ROOT, r"美术\鸦dlc美术\带水印原图")
OUT_DRY = os.path.join(ROOT, "tools", "_tmp_wm_out2")
OUT_APPLY = os.path.join(ROOT, r"美术\鸦dlc美术\去水印重制_20261014")

EXCLUDE_DIRS = ("原图备份_", "_备用未指定")   # 立绘备份（主人 m37317：立绘不做）＋白须 ALT（禁落位）
EXTS = (".jpg", ".jpeg", ".png", ".webp")

W_RATIO, H_RATIO = 0.0781, 0.0462      # 水印宽高 / 短边
MR_RATIO, MB_RATIO = 0.0269, 0.0306    # 距右 / 距下
VOTE_RATIO = 0.70                      # 组内共模投票阈值
BRIGHT_MIN, SAT_MAX = 118, 58          # 「亮且低饱和」
PAD_RATIO = 0.02                       # 搜索窗外扩 / 短边
DILATE = 5                             # 掩码膨胀核（≈2px）
INPAINT_RADIUS = 3


def imread_any(path):
    """按内容解码（⛔ 不看扩展名：源侧 95 个 .jpg 实为 PNG 字节）。"""
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)


def imwrite_any(path, img, force_jpeg_q=None):
    ext = os.path.splitext(path)[1].lower()
    if force_jpeg_q is not None or ext in (".jpg", ".jpeg"):
        q = force_jpeg_q if force_jpeg_q is not None else 95
        ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), q])
    else:
        ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise RuntimeError("encode failed: %s" % path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    buf.tofile(path)


def wm_bbox(w, h):
    """水印理论 bbox（含搜索窗外扩）。"""
    s = min(w, h)
    ww, hh = int(round(W_RATIO * s)), int(round(H_RATIO * s))
    x1 = w - int(round(MR_RATIO * s))
    y1 = h - int(round(MB_RATIO * s))
    x0, y0 = x1 - ww, y1 - hh
    pad = int(round(PAD_RATIO * s))
    return (max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad), min(h, y1 + pad)), (x0, y0, x1, y1)


def collect():
    items = []
    for dp, dn, fn in os.walk(SRC):
        rel = os.path.relpath(dp, SRC)
        if any(rel.startswith(e) or rel == e for e in EXCLUDE_DIRS):
            continue
        for f in sorted(fn):
            if f.lower().endswith(EXTS):
                items.append(os.path.relpath(os.path.join(dp, f), SRC))
    return sorted(items)


def bright_lowsat(bgr):
    mn = bgr.min(axis=2)
    mx = bgr.max(axis=2)
    return ((mn > BRIGHT_MIN) & ((mx - mn) < SAT_MAX)).astype(np.uint8)


def build_group_mask(paths, shape, win):
    x0, y0, x1, y1 = win
    n = len(paths)
    votes = np.zeros(shape[:2], np.uint8)
    for p in paths:
        img = imread_any(os.path.join(SRC, p))
        if img is None:
            continue
        bgr = img[:, :, :3] if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        votes += bright_lowsat(bgr)
    thr = max(1, int(np.ceil(VOTE_RATIO * n)))
    m = np.zeros(shape[:2], np.uint8)
    m[y0:y1, x0:x1] = (votes[y0:y1, x0:x1] >= thr).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    cnt, lab, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if cnt <= 1:
        return None, 0
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    m = np.where(lab == i, 255, 0).astype(np.uint8)
    area = int(stats[i, cv2.CC_STAT_AREA])
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (DILATE, DILATE)))
    return m, area


def contrast(gray, sigma):
    return gray.astype(np.float32) - cv2.GaussianBlur(gray.astype(np.float32), (0, 0), sigma)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--group", default=None, help="只处理某尺寸组，如 1920x1080")
    args = ap.parse_args()
    if not (args.scan or args.dry or args.apply):
        ap.error("need one of --scan/--dry/--apply")

    items = collect()
    groups = {}
    metas = {}
    for rel in items:
        img = imread_any(os.path.join(SRC, rel))
        if img is None:
            print("⚠️ 解码失败：%s" % rel)
            continue
        h, w = img.shape[:2]
        groups.setdefault((w, h), []).append(rel)
        metas[rel] = (w, h, img.ndim, None if img.ndim == 2 else img.shape[2])

    print("=== 分组（%d 件）===" % len(items))
    for k in sorted(groups, key=lambda t: -len(groups[t])):
        print("  %4dx%-5d ×%d" % (k[0], k[1], len(groups[k])))

    out_root = OUT_APPLY if args.apply else OUT_DRY
    total_skip = 0
    for (w, h), rels in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        gname = "%dx%d" % (w, h)
        if args.group and args.group != gname:
            continue
        img0 = imread_any(os.path.join(SRC, rels[0]))
        win, theo = wm_bbox(w, h)
        mask, area = build_group_mask(rels, img0.shape, win)
        print("\n=== 组 %s（%d 件）===" % (gname, len(rels)))
        print("  理论水印 bbox=%s；搜索窗=%s" % (str(theo), str(win)))
        if mask is None:
            print("  ⚠️ 组内未取到共模掩码 ⇒ 全组跳过（需人工）")
            total_skip += len(rels)
            continue
        ys, xs = np.nonzero(mask)
        print("  共模掩码 area=%d（投票前），膨胀后 bbox=(%d,%d)-(%d,%d) %dx%d"
              % (area, xs.min(), ys.min(), xs.max(), ys.max(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1))
        sigma = max(3.0, w * 0.010)
        ring = cv2.dilate(mask, np.ones((9, 9), np.uint8)) & ~cv2.dilate(mask, np.ones((25, 25), np.uint8), iterations=1)
        for rel in sorted(rels):
            img = imread_any(os.path.join(SRC, rel))
            bgr = img[:, :, :3] if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
            c = contrast(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), sigma)
            d = float(c[mask > 0].mean()) - float(c[ring > 0].mean()) if ring.sum() else float(c[mask > 0].mean())
            state = "🔴水印" if d > 4.0 else "✅干净"
            if d <= 4.0:
                total_skip += 1
            print("   %s d=%6.2f  %s" % (state, d, rel))
            if args.scan or d <= 4.0:
                continue
            fixed = cv2.inpaint(bgr, mask, INPAINT_RADIUS, cv2.INPAINT_TELEA)
            if img.ndim == 3 and img.shape[2] == 4:
                fixed = np.dstack([fixed, img[:, :, 3]])
            elif img.ndim == 2:
                fixed = cv2.cvtColor(fixed, cv2.COLOR_BGR2GRAY)
            imwrite_any(os.path.join(out_root, rel), fixed)

    if args.dry or args.apply:
        print("\n→ 输出根：%s（跳过 %d 件）" % (out_root, total_skip))


if __name__ == "__main__":
    main()
