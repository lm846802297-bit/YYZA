# -*- coding: utf-8 -*-
"""麦卡托 _ti/_fe 去背后亮度对齐到 _ne（L 32 → 30 档）

去背只是去掉白底，但这 2 张原本是「白底合成」出的图，去背后人物仍比同组亮 5~6 个 L
（_ti=35 / _fe=36，同组 30~33）。这里按 _ne 做 CDF 匹配，与全库其余组同一套方法。
"""
import hashlib
import os
import shutil
import sys

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr")
TAG = ".bak_tonefix_20261024"
APPLY = "--apply" in sys.argv

BASE = "spr_makkato_01_ne.png"
TARGETS = ["spr_makkato_01_ti.png", "spr_makkato_01_fe.png"]


def _verify_written(path, expect_size, expect_mode="RGBA", prev_md5=None):
    im = Image.open(path)
    if tuple(im.size) != tuple(expect_size):
        raise RuntimeError("写后自检失败：尺寸 %s != %s" % (im.size, expect_size))
    if im.mode != expect_mode:
        raise RuntimeError("写后自检失败：模式 %s != %s" % (im.mode, expect_mode))
    md5 = hashlib.md5(open(path, "rb").read()).hexdigest()
    if prev_md5 and md5 == prev_md5:
        raise RuntimeError("写后自检失败：md5 未变化")
    px = im.size[0] * im.size[1]
    print("     [自检] numstat size=%dx%d px=%d mode=%s md5=%s  文件=%d B"
          % (im.size[0], im.size[1], px, im.mode, md5[:8], os.path.getsize(path)))
    return md5


def luma(rgb):
    return rgb[..., 0] * .299 + rgb[..., 1] * .587 + rgb[..., 2] * .114


def ol(a):
    m = a[:, :, 3] >= 250
    return luma(a[:, :, :3][m].astype(np.float32))


def l50(a):
    m = a[:, :, 3] >= 250
    lab = cv2.cvtColor(a[:, :, :3][:, :, ::-1], cv2.COLOR_BGR2LAB)
    return float(np.median(lab[:, :, 0][m]))


def cdf_lut(src, dst, n=256):
    sh, _ = np.histogram(src, bins=n, range=(0, 256))
    dh, _ = np.histogram(dst, bins=n, range=(0, 256))
    sc = np.cumsum(sh).astype(float); sc /= max(sc[-1], 1)
    dc = np.cumsum(dh).astype(float); dc /= max(dc[-1], 1)
    lut = np.array([min(np.searchsorted(dc, sc[i]), n - 1) for i in range(n)], float)
    k = np.array([1, 2, 3, 2, 1], float); k /= k.sum()
    return np.convolve(np.pad(lut, 2, mode="edge"), k, mode="valid")


def apply_lut(rgba, lut):
    bgr = rgba[:, :, :3][:, :, ::-1].copy()
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    L = lab[:, :, 0].astype(np.float64)
    lab[:, :, 0] = np.clip(np.interp(L, np.arange(256), lut), 0, 255).astype(np.uint8)
    out = rgba.copy()
    out[:, :, :3] = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)[:, :, ::-1]
    z = rgba[:, :, 3] == 0
    out[z] = rgba[z]
    return out


def main():
    base = np.array(Image.open(os.path.join(E, BASE)).convert("RGBA"))
    tgt = ol(base)
    print("模式: %s ｜ 基准 %s L=%.0f" % ("APPLY" if APPLY else "DRY-RUN", BASE, l50(base)))
    for fn in TARGETS:
        p = os.path.join(E, fn)
        a = np.array(Image.open(p).convert("RGBA"))
        fixed = apply_lut(a, cdf_lut(ol(a), tgt))
        print("  %-26s L %2.0f → %2.0f ｜ alpha改动 %d"
              % (fn, l50(a), l50(fixed), int((fixed[:, :, 3] != a[:, :, 3]).sum())))
        if APPLY:
            bak = p + TAG
            if not os.path.exists(bak):
                shutil.copy2(p, bak)
            tmp = p + ".tmp_write"
            Image.fromarray(fixed, "RGBA").save(tmp, "PNG")
            prev = hashlib.md5(open(p, "rb").read()).hexdigest()
            os.replace(tmp, p)
            _verify_written(p, fixed.shape[1::-1], "RGBA", prev)
    print("DONE" if APPLY else "DRY-RUN 完成，加 --apply 才真写")


if __name__ == "__main__":
    main()
