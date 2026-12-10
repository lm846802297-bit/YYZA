# -*- coding: utf-8 -*-
"""山部民生 / 夕颜：取消中位分流，改为向 01 对齐（为升 gate 铺路）

═══ 为什么要改（判据 35km：判据被项目固有状态恒红则不可达）═══
上一轮我对这两组用「组内中位」，理由是「01 与其余景别不同」。
本轮实测**推翻了这个理由**：
 · 目视 8 张同高对比：8 张是**同一角色的不同姿势**（山部搓帽/抱臂/扶帽，夕颜扶帽/垂手），
   不是景别不同。
 · 按 `_SPR_FIG` 等比缩放后，**全部 8 张人物显示高精确等于 800px** ⇒ 游戏端已消除占位差异，
   剩下的「人物宽/高 0.43~0.74」是姿势差异（抱臂窄、扶帽宽），本就该不同。
 · 亮度上 02~08 组内高度一致（山部全部 p50=48，夕颜 35~36），只是整体比 01 高 8~9 / 4~5
   ⇒ **纯亮度漂移**，正是这个门禁该抓的。

⇒ 结论：这两组没有「不能向 01 对齐」的技术理由，应与其他 20 组一视同仁。
   对齐后 MEDIAN_GROUPS 可清空 ⇒ 门禁可从 screen 升 gate。
"""
import hashlib
import os
import shutil
import sys

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "美术", "透明底人物立绘")
TAG = ".bak_tone01_20261024"
APPLY = "--apply" in sys.argv

GROUPS = [
    os.path.join(ART, "本轮成果_山部_木更津", "山部民生", "表情差分"),
    os.path.join(ART, "夕颜_透明底_成果包", "表情差分"),
]


def _verify_written(path, expect_size, expect_mode="RGBA", prev_md5=None):
    """写后自检（check_write_guard 要求）：读回复核尺寸/模式/md5。"""
    im = Image.open(path)
    if tuple(im.size) != tuple(expect_size):
        raise RuntimeError("写后自检失败：尺寸 %s != 期望 %s" % (im.size, expect_size))
    if im.mode != expect_mode:
        raise RuntimeError("写后自检失败：模式 %s != %s" % (im.mode, expect_mode))
    md5 = hashlib.md5(open(path, "rb").read()).hexdigest()
    if prev_md5 and md5 == prev_md5:
        raise RuntimeError("写后自检失败：md5 未变化，写入可能未生效")
    px = im.size[0] * im.size[1]
    print("     [自检] numstat size=%dx%d px=%d mode=%s md5=%s  文件=%d B"
          % (im.size[0], im.size[1], px, im.mode, md5[:8],
             os.path.getsize(path)))
    return md5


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


def main():
    print("模式: %s" % ("APPLY" if APPLY else "DRY-RUN"))
    for d in GROUPS:
        if not os.path.isdir(d):
            print("缺目录 %s" % d)
            continue
        f01 = sorted(f for f in os.listdir(d) if f.startswith("01_"))[0]
        base = load(os.path.join(d, f01))
        tgt = opaque_luma(base)
        print("=" * 92)
        print("%s ｜ 01=%s L中位=%.1f" % (os.path.basename(os.path.dirname(d)), f01, lab_l50(base)))
        for fn in sorted(f for f in os.listdir(d)
                         if f.endswith(".png") and ".bak" not in f and not f.startswith("01_")):
            p = os.path.join(d, fn)
            a = load(p)
            src = opaque_luma(a)
            fixed = apply_lut_L(a, cdf_lut(src, tgt))
            n0, c0 = norm_contrast(a)
            n1, c1 = norm_contrast(fixed)
            print("  %-20s L %5.1f → %5.1f ｜ norm %.0f%% lc %.0f%% ｜ alpha改动 %d"
                  % (fn, lab_l50(a), lab_l50(fixed),
                     n1 / max(n0, 1e-9) * 100, c1 / max(c0, 1e-9) * 100,
                     int((fixed[:, :, 3] != a[:, :, 3]).sum())))
            if APPLY:
                bak = p + TAG
                if not os.path.exists(bak):
                    shutil.copy2(p, bak)
                tmp = p + ".tmp_write"
                Image.fromarray(fixed, "RGBA").save(tmp, "PNG")
                prev = hashlib.md5(open(p, "rb").read()).hexdigest()
                os.replace(tmp, p)
                _verify_written(p, fixed.shape[1::-1], "RGBA", prev)


if __name__ == "__main__":
    main()
