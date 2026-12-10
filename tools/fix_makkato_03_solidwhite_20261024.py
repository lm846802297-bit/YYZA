# -*- coding: utf-8 -*-
"""麦卡托鲇 03_惊讶 —— 残余实心白块清理（v3 第四轮补充）

背景：v3 主轮只处理 alpha∈[1,249] 的半透明纯白，剩下两块 alpha≈250 的**实心**白块：
  (777,793) 约 22px、alpha 248~252，四周 52.6% 透明
  (698,877) 约 7px、alpha 250~255，四周 80% 透明
判据（与干净对照 04 同位置比对，这是决定性证据）：
  04 在 (777,793) 处 luma 最大 63、近白像素 **0**；
  04 在 (698,877) 处 alpha 最大 **0**（完全透明）
  ⇒ 03 这两块是 03 特有的白残留，不是原画内容。
动作：**清 alpha（保留 RGB 不动则更保守，但这里 RGB 本身是纯白 255 ⇒ 一并清 0）**
⚠️ 35rb 说「⛔ 表 alpha 会掏洞」——那条针对的是**被前景包围**的白块（清了会露底）。
   本处两块四周围 53~80% 是透明区，是「贴在轮廓外的孤立白点」，
   清掉只是把本应透明的区域恢复透明，不产生洞。已用 04 同位置对照确认。
"""
import hashlib
import os
import shutil
import sys

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "美术", "透明底人物立绘", "本轮成果-麦卡托-香月", "表情差分_麦卡托鲇")
E = os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr")
TARGETS = [(D, "03_惊讶_去背.png"), (E, "spr_makkato_01_su.png")]
TAG = ".bak_solidwhite_20261024"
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


def luma(px):
    return px[..., 0] * 0.299 + px[..., 1] * 0.587 + px[..., 2] * 0.114


def process(base, target):
    p = os.path.join(base, target)
    arr = np.array(Image.open(p).convert("RGBA"))
    h, w = arr.shape[:2]
    alpha = arr[:, :, 3].copy()
    rgb = arr[:, :, :3].astype(np.float32)

    # 候选：实心(>=240) 且纯白(luma>=240) 且 RGBmin>=235
    mn = rgb.min(axis=2)
    cand = (alpha >= 240) & (luma(rgb) >= 240) & (mn >= 235)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cand.astype(np.uint8), connectivity=8)
    clear = np.zeros(alpha.shape, bool)
    detail = []
    for cid in range(1, n):
        blk = lab == cid
        area = int(blk.sum())
        if area > 64:
            continue                    # 大块是真内容（白衬衫/手套）
        ring = (cv2.dilate(blk.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & ~blk
        if not ring.any():
            continue
        trans_ratio = float((alpha[ring] == 0).mean())
        if trans_ratio < 0.45:
            continue                    # 被不透明前景包住 ⇒ 可能是内容，不动
        clear |= blk
        detail.append((int(st[cid, 0]), int(st[cid, 1]), area, trans_ratio))

    if not clear.any():
        print("  无候选 ⇒ 已干净（幂等）")
        return
    for x, y, a, tr in detail:
        print("  (%d,%d) area=%d 四周透明比=%.2f" % (x, y, a, tr))
    print("  合计清 %d px" % int(clear.sum()))

    out = arr.copy()
    out[clear, 3] = 0
    out[clear, 0:3] = 0
    print("  alpha 改动 %d ｜ 实心像素 %d -> %d"
          % (int((out[:, :, 3] != alpha).sum()),
             int((alpha >= 250).sum()), int((out[:, :, 3] >= 250).sum())))

    if APPLY:
        bak = p + TAG
        if not os.path.exists(bak):
            shutil.copy2(p, bak)
            print("  备份 -> %s" % os.path.basename(bak))
        tmp = p + ".tmp_write"
        Image.fromarray(out, "RGBA").save(tmp, "PNG")
        prev = hashlib.md5(open(p, "rb").read()).hexdigest()
        os.replace(tmp, p)
        _verify_written(p, out.shape[1::-1], "RGBA", prev)
        print("  已落盘 (%dx%d)" % (w, h))


def main():
    print("模式: %s" % ("APPLY" if APPLY else "DRY-RUN"))
    for base, target in TARGETS:
        print("-" * 66)
        print(target)
        process(base, target)


if __name__ == "__main__":
    main()
