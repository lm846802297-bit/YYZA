# -*- coding: utf-8 -*-
"""全库表情差分亮度对齐（22 组向 01，2 组向组内中位）

═══ 主人 2026-10-24 拍板：分流方案 ═══
 · 22 组：01 与其余表情**同底稿**（人物包围盒归一化后掩膜 IoU 0.94~1.00）⇒ 向 01 对齐
 · 2 组（山部民生 IoU 0.82 / 夕颜 0.84）：01 与其余**景别/姿势不同**
   （山部高宽比跨度 1.35~2.34）⇒ 不向 01，改向**组内中位**，避免强行改观感

═══ 判据与修法（沿用 35rm / 35rn 定型）═══
 · 亮度量：alpha>=250 区 CIELAB **L 通道中位数**
 · 修法：L 通道 CDF 直方图匹配，**a/b 一位不动**（色相饱和度零改动）
 · **alpha 一位不动**、尺寸不动、alpha=0 不可见区还原
 · 验收用**归一化对比度**（grad/mean、local std/mean，应守恒），⛔ 不用绝对梯度

═══ 三层筛（35ro）═══
 S1 ★全部立绘总览 硬链接汇总 —— 跳过
 S2 _重出_ / _旧版备份_ / _发色分析报告_预览 —— 跳过（不在役）
 S3 成果包主目录 —— 处理

═══ 自检（35rc：判据先跑阴性对照）═══
 已对齐过的组（麦卡托 0.0 / 有马 3.0 / 静马 0.0 等）应保持不动 —— 幂等。

用法：
  python tools/fix_spr_tone_align_all_20261024.py            # dry-run
  python tools/fix_spr_tone_align_all_20261024.py --apply
"""
import hashlib
import os
import sys

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "美术", "透明底人物立绘")
OUT = os.path.join(ROOT, "tools", "_dbg_tone_all")
TAG = ".bak_tonealign_all_20261024"
def _verify_written(path, expect_size, expect_mode="RGBA", prev_md5=None):
    """写后自检（check_write_guard 要求）：读回复核尺寸/模式/md5。

    PNG 是二进制 ⇒ wb_io.write_checked 的行数/CRLF 判据不适用，
    改用「尺寸 + 模式 + md5 确实变化」三项等价自检。
    """
    import hashlib
    im = Image.open(path)
    if tuple(im.size) != tuple(expect_size):
        raise RuntimeError("写后自检失败：尺寸 %s != 期望 %s" % (im.size, expect_size))
    if im.mode != expect_mode:
        raise RuntimeError("写后自检失败：模式 %s != %s" % (im.mode, expect_mode))
    md5 = hashlib.md5(open(path, "rb").read()).hexdigest()
    if prev_md5 and md5 == prev_md5:
        raise RuntimeError("写后自检失败：md5 未变化，写入可能未生效")
    # numstat 等价物（图片无行数概念，用尺寸/像素数/md5 代替）
    px = im.size[0] * im.size[1]
    print("     [自检] numstat size=%dx%d px=%d mode=%s md5=%s  文件=%d B"
          % (im.size[0], im.size[1], px, im.mode, md5[:8],
             os.path.getsize(path)))
    return md5


APPLY = "--apply" in sys.argv
THRESH = 3.0          # 最大偏离 <=3 判一致，不动

# 01 与其余景别/姿势不同 ⇒ 不向 01，改向组内中位
TO_MEDIAN = {"山部民生", "夕颜"}


def find_groups():
    out = []
    for dirpath, dirnames, files in os.walk(ART):
        pngs = [f for f in files if f.endswith(".png") and ".bak" not in f]
        if not any(f.startswith("01_") for f in pngs):
            continue
        others = sorted(f for f in pngs if f[:2] in
                        ("02", "03", "04", "05", "06", "07", "08"))
        if len(others) >= 5:
            out.append((dirpath, sorted(f for f in pngs if f.startswith("01_"))[0], others))
    return sorted(out)


def tier_of(dirpath):
    rel = os.path.relpath(dirpath, ART).replace("\\", "/")
    parts = rel.split("/")
    for seg in parts:
        if seg.startswith("★"):
            return "S1"
        if seg.startswith("_重出_") or seg.startswith("_旧版备份_") \
                or seg.startswith("_发色分析报告"):
            return "S2"
    return "S3"


def load(p):
    return np.array(Image.open(p).convert("RGBA"))


def luma(rgb):
    return rgb[..., 0] * .299 + rgb[..., 1] * .587 + rgb[..., 2] * .114


def opaque_luma(arr):
    m = arr[:, :, 3] >= 250
    return luma(arr[:, :, :3][m].astype(np.float32))


def lab_l50(arr):
    m = arr[:, :, 3] >= 250
    if m.sum() < 10000:
        return None
    lab = cv2.cvtColor(arr[:, :, :3][:, :, ::-1], cv2.COLOR_BGR2LAB)
    return float(np.median(lab[:, :, 0][m]))


def cdf_lut(src, dst, n=256):
    sh, _ = np.histogram(src, bins=n, range=(0, 256))
    dh, _ = np.histogram(dst, bins=n, range=(0, 256))
    sc = np.cumsum(sh).astype(float); sc /= max(sc[-1], 1)
    dc = np.cumsum(dh).astype(float); dc /= max(dc[-1], 1)
    lut = np.array([min(np.searchsorted(dc, sc[i]), n - 1) for i in range(n)], float)
    k = np.array([1, 2, 3, 2, 1], float); k /= k.sum()
    return np.convolve(np.pad(lut, 2, mode="edge"), k, mode="valid")


def apply_lut_L(rgba, lut):
    bgr = rgba[:, :, :3][:, :, ::-1].copy()
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    L = lab[:, :, 0].astype(np.float64)
    lab[:, :, 0] = np.clip(np.interp(L, np.arange(256), lut), 0, 255).astype(np.uint8)
    out = rgba.copy()
    out[:, :, :3] = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)[:, :, ::-1]
    z = rgba[:, :, 3] == 0
    out[z] = rgba[z]
    return out


def norm_contrast(arr):
    m = arr[:, :, 3] >= 250
    L = luma(arr[:, :, :3].astype(np.float32))
    if m.sum() < 10000:
        return None, None
    mean = float(L[m].mean())
    g = cv2.cvtColor(arr[:, :, :3][:, :, ::-1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    grad = float(np.sqrt(gx ** 2 + gy ** 2).mean())
    mf = cv2.blur(L, (9, 9)); L2 = cv2.blur(L * L, (9, 9))
    sd = np.sqrt(np.maximum(L2 - mf * mf, 0))
    lc = float((sd / np.maximum(mf, 1.0))[m].mean())
    return grad / max(mean, 1e-6), lc


def median_target(arrs):
    """组内中位分布（逐分位取中位数），反推代表样本供 CDF 匹配"""
    qs = np.linspace(0, 100, 256)
    lums = [opaque_luma(a) for a in arrs]
    curve = np.median(np.array([np.percentile(l, qs) for l in lums]), axis=0)
    return np.interp(np.linspace(0, 1, 200000), np.linspace(0, 1, 256), curve)


def main():
    os.makedirs(OUT, exist_ok=True)
    print("模式: %s ｜ 阈值: 最大偏离 <=%.0f 判一致" % ("APPLY" if APPLY else "DRY-RUN", THRESH))
    print("=" * 104)

    n_done = n_skip_tier = n_aligned = 0
    report = []
    for dirpath, f01, others in find_groups():
        tier = tier_of(dirpath)
        if tier != "S3":
            n_skip_tier += 1
            continue
        rel = os.path.relpath(dirpath, ART)
        key = rel.split("\\")[-2] if rel.count("\\") >= 2 else rel
        to_med = any(t in rel for t in TO_MEDIAN)

        base = load(os.path.join(dirpath, f01))
        v1 = lab_l50(base)
        arrs = [(f, load(os.path.join(dirpath, f))) for f in others]
        vals = [lab_l50(a) for _, a in arrs]
        dev = max(abs(v - v1) for v in vals)
        if dev <= THRESH:
            n_done += 1
            print("  ✅ %-52s 最大偏离 %.1f ≤ %.0f ⇒ 跳过（已一致）" % (rel, dev, THRESH))
            continue

        mode = "向组内中位" if to_med else "向01"
        if to_med:
            tgt = median_target([base] + [a for _, a in arrs])
        else:
            tgt = opaque_luma(base)

        print("  🔧 %-52s 最大偏离 %.1f ⇒ %s" % (rel, dev, mode))
        n_aligned += 1
        sub = []
        for f, a in arrs:
            src = opaque_luma(a)
            lut = cdf_lut(src, tgt)
            fixed = apply_lut_L(a, lut)
            n0, c0 = norm_contrast(a)
            n1, c1 = norm_contrast(fixed)
            before, after = lab_l50(a), lab_l50(fixed)
            da = int((fixed[:, :, 3] != a[:, :, 3]).sum())
            sub.append((f, before, after, n1 / max(n0, 1e-9), c1 / max(c0, 1e-9), da))
            if APPLY:
                p = os.path.join(dirpath, f)
                bak = p + TAG
                if not os.path.exists(bak):
                    import shutil
                    shutil.copy2(p, bak)
                tmp = p + ".tmp_write"
                Image.fromarray(fixed, "RGBA").save(tmp, "PNG")
                prev = hashlib.md5(open(p, "rb").read()).hexdigest()
                os.replace(tmp, p)
                _verify_written(p, fixed.shape[1::-1], "RGBA", prev)
        for f, b, af, nr, cr, da in sub:
            print("       %-20s L %5.1f → %5.1f ｜ norm %.0f%% lc %.0f%% ｜ alpha改动 %d"
                  % (f, b, af, nr * 100, cr * 100, da))
        report.append((rel, mode, sub))

    print("=" * 104)
    print("已一致跳过 %d 组 ｜ 本次对齐 %d 组 ｜ 跳过 S1/S2 目录 %d 个"
          % (n_done, n_aligned, n_skip_tier))
    if report:
        w = 0
        for _, _, sub in report:
            w += len(sub)
        print("共处理文件 %d 个" % w)
    print("DONE" if APPLY else "DRY-RUN 完成，加 --apply 才真写")


if __name__ == "__main__":
    main()
