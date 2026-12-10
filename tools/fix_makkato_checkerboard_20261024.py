# -*- coding: utf-8 -*-
"""麦卡托鲇 05~08 棋盘点阵残留 —— 落盘（一次性，可重跑安全）

🔴 可重跑设计（判据 35f）：备份只在「.bak 不存在」时创建 ⇒ 重跑不会把备份覆盖成修复版。
🔴 备份 tag：.bak_checkerboard_20261024
"""
import hashlib
import os
import shutil
import sys

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "美术", "透明底人物立绘", "本轮成果-麦卡托-香月", "表情差分_麦卡托鲇")
TAG = ".bak_checkerboard_20261024"
TARGETS = ["05_困惑_去背.png", "06_傲慢_去背.png", "07_自信_去背.png", "08_冷静_去背.png"]
WIN = (655, 760, 905, 1160)
MN_FLOOR, CH_CAP, MIN_AREA = 185, 45, 8000
CLR_MN, CLR_CH = 150, 55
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


def residue_mask(arr, win=WIN):
    x0, y0, x1, y1 = win
    sub = arr[y0:y1, x0:x1]
    a = sub[:, :, 3]
    rgb = sub[:, :, :3].astype(np.int16)
    mn = rgb.min(axis=2)
    ch = rgb.max(axis=2) - mn
    nearW = ((mn >= MN_FLOOR) & (ch <= CH_CAP) & (a > 0)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(nearW, connectivity=8)
    out = np.zeros(arr.shape[:2], bool)
    if n > 1:
        cid = 1 + int(np.argmax(st[1:, 4]))
        if st[cid, 4] >= MIN_AREA:
            out[y0:y1, x0:x1] = ndimage.binary_fill_holes(lab == cid)
    return out


def main():
    print("模式: %s" % ("APPLY（真落盘）" if APPLY else "DRY-RUN（只读）"))
    for fn in TARGETS:
        p = os.path.join(D, fn)
        arr = np.array(Image.open(p).convert("RGBA"))
        h, w = arr.shape[:2]
        a = arr[:, :, 3]
        rgb = arr[:, :, :3].astype(np.int16)
        mn = rgb.min(axis=2)
        ch = rgb.max(axis=2) - mn

        msk = residue_mask(arr)
        clr = msk & (a > 0) & (mn >= CLR_MN) & (ch <= CLR_CH)
        assert (clr & (mn < 120)).sum() == 0, "护栏：清理集含深色像素"
        assert (clr & (ch > 55)).sum() == 0, "护栏：清理集含暖色像素"

        before = (int((a > 0).sum()), int((a >= 250).sum()), int((a == 0).sum()))
        out = arr.copy()
        out[clr, 3] = 0
        after = (int((out[:, :, 3] > 0).sum()), int((out[:, :, 3] >= 250).sum()),
                 int((out[:, :, 3] == 0).sum()))
        print("  %s  清 %d px  alive %d->%d  solid %d->%d  trans %d->%d"
              % (fn, clr.sum(), before[0], after[0], before[1], after[1],
                 before[2], after[2]))
        if not APPLY:
            continue

        bak = p + TAG
        if os.path.exists(bak):
            print("     备份已存在，保持不动（可重跑安全）")
        else:
            shutil.copy2(p, bak)
            print("     备份 -> %s" % os.path.basename(bak))
        tmp = p + ".tmp_write"
        Image.fromarray(out, "RGBA").save(tmp, "PNG")
        prev = hashlib.md5(open(p, "rb").read()).hexdigest()
        os.replace(tmp, p)
        _verify_written(p, out.shape[1::-1], "RGBA", prev)
        print("     已落盘 (%dx%d)" % (w, h))

    print("DONE" if APPLY else "DRY-RUN 完成，加 --apply 才真写")


if __name__ == "__main__":
    main()
