# -*- coding: utf-8 -*-
"""麦卡托鲇 03_惊讶 —— 纯白假 alpha 白边修复（v3 · 最终方案）

🔴 v1/v2 都已回滚，失败原因记在此处免得重走：
  v1「13×13 最暗 30% 分位当参照色」：窗口跨部位 ⇒ 修出方块状色斑
  v2「全部贴边半透明都反解」：下调 12943 px ⇒ 把杖身和衣摆削成锯齿

v3 的窄射程（这是关键）：
  候选 = alpha∈[1,249] 且 **luma>=240（纯白）** 且 贴透明<=3px
  实测 1551 px（v2 是 18173 px，射程收窄 91.5%）
  依据：该图纯白像素的 alpha 全落在 100~249，**没有一个 <100**
        ⇒ 真 AA 的 alpha 应趋 0，而这些是白底混入的「假 alpha」

反解（白底混色 C = a·F + (1−a)·255）：
  a_true = median_c (C_c − 255) / (F_c − 255)
  F = 最近实心(alpha>=250)像素的颜色
  实测：C=(255,255,255) 处 a_true=**0.000**、std=**0.000**（三通道完全一致）
  ⇒ 数学上就是纯白底，正确 alpha 就是 0

动作：alpha := round(a_true*255)（只降不升）＋ RGB := F
⭐ 不设 ALPHA_FLOOR：这里的 a_true 有 std=0 支撑，不是「反解不可靠」那一类；
   v1 之所以要 floor，是因为它把不可靠反解也拿去改 alpha 了。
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
OUT = os.path.join(ROOT, "tools", "_dbg_makkato")
TARGETS = [(D, "03_惊讶_去背.png"), (E, "spr_makkato_01_su.png")]
TAG = ".bak_whiteedge_v3_20261024"
BAND_NEAR = 7
LUMA_WHITE = 240
MAX_DIST = 8
STD_MAX = 0.20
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


def build_mask(alpha, rgb):
    trans = (alpha == 0).astype(np.uint8)
    near = cv2.dilate(trans, np.ones((BAND_NEAR, BAND_NEAR), np.uint8)) > 0
    return (alpha >= 1) & (alpha <= 249) & near & (luma(rgb) >= LUMA_WHITE)


def nearest_solid(rgb, alpha, y, x):
    h, w = alpha.shape
    solid = alpha >= 250
    for r in range(1, MAX_DIST + 1):
        y0, y1 = max(0, y - r), min(h, y + r + 1)
        x0, x1 = max(0, x - r), min(w, x + r + 1)
        ss = solid[y0:y1, x0:x1]
        if ss.any():
            yy, xx = np.nonzero(ss)
            d2 = (yy + y0 - y) ** 2 + (xx + x0 - x) ** 2
            k = int(np.argmin(d2))
            return rgb[yy[k] + y0, xx[k] + x0]
    return None


def process(base, target):
    p = os.path.join(base, target)
    arr = np.array(Image.open(p).convert("RGBA"))
    h, w = arr.shape[:2]
    alpha = arr[:, :, 3].copy()
    rgb = arr[:, :, :3].astype(np.float32)

    mask = build_mask(alpha, rgb)
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        print("  候选 0 个 ⇒ 已干净，跳过（幂等）")
        return
    print("  候选（纯白 luma>=%d 且贴透明<=3px 且半透明）%d 个" % (LUMA_WHITE, len(ys)))

    out_alpha = alpha.copy()
    out_rgb = rgb.copy()
    changed = skipped = 0
    a_true_vals = []
    touched = np.zeros(alpha.shape, bool)     # 第一轮真正处理过的位置

    for y, x in zip(ys, xs):
        F = nearest_solid(rgb, alpha, y, x)
        if F is None:
            skipped += 1
            continue
        C = rgb[y, x]
        den = F - 255.0
        ok = np.abs(den) > 1e-3
        if ok.sum() < 2:
            skipped += 1
            continue
        ratios = (C[ok] - 255.0) / den[ok]
        a_true = float(np.median(ratios))
        std = float(np.std(ratios))
        if std >= STD_MAX or not (0.0 <= a_true <= 1.0):
            skipped += 1
            continue
        cur = alpha[y, x] / 255.0
        new = min(a_true, cur)          # 只降不升
        out_alpha[y, x] = int(round(new * 255))
        out_rgb[y, x] = F
        changed += 1
        touched[y, x] = True
        a_true_vals.append(a_true)

    # 第二轮：孤立纯白簇（最近实心邻域本身也是纯白 ⇒ 分母为 0，反解不可用）
    # 实测这三块周围全为 alpha==0 或深色，是背景残留白点 ⇒ 直接清 0
    remain = mask & ~touched
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(remain.astype(np.uint8), connectivity=8)
    orphan_cleared = 0
    orphan_blocks = 0
    for cid in range(1, n2):
        blk = lab2 == cid
        yy, xx = np.nonzero(blk)
        all_white = True
        for y, x in zip(yy, xx):
            F = nearest_solid(rgb, alpha, y, x)
            if F is None or float(luma(F[None, :])[0]) < 240:
                all_white = False
                break
        if all_white:
            out_alpha[blk] = 0
            out_rgb[blk] = 0
            orphan_cleared += int(blk.sum())
            orphan_blocks += 1
    if orphan_cleared:
        print("  孤立纯白簇清 0：%d 块 / %d px" % (orphan_blocks, orphan_cleared))
    else:
        print("  孤立纯白簇：0 块（第一轮已全部覆盖）")

    # 第三轮：贴边纯白小簇（邻域参照不可用 ⇒ 反解跳过的那批）
    # 判据三条同时成立（实测 6 块全中）：RGBmin>=235 且 面积<=64 且 四周透明比>=0.45
    remain2 = mask & ~touched
    n3, lab3, st3, _ = cv2.connectedComponentsWithStats(remain2.astype(np.uint8), connectivity=8)
    tiny_cleared = tiny_blocks = 0
    for cid in range(1, n3):
        blk = lab3 == cid
        area = int(blk.sum())
        if area > 64:
            continue
        if float(rgb[blk].min()) < 235:
            continue
        ring = (cv2.dilate(blk.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & ~blk
        if not ring.any() or (alpha[ring] == 0).mean() < 0.45:
            continue
        out_alpha[blk] = 0
        out_rgb[blk] = 0
        tiny_cleared += area
        tiny_blocks += 1
    if tiny_cleared:
        print("  贴边纯白小簇清 0：%d 块 / %d px" % (tiny_blocks, tiny_cleared))

    av = np.array(a_true_vals) if a_true_vals else np.array([0.0])
    print("  下调 alpha %d px ｜ 跳过 %d px" % (changed, skipped))
    print("  a_true 分布：中位 %.3f  p90 %.3f  max %.3f"
          % (np.median(av), np.percentile(av, 90), av.max()))

    d_alpha = out_alpha != alpha
    print("  alpha 改动 %d（升高 %d / 降低 %d）｜ 实心像素 %d -> %d"
          % (d_alpha.sum(), (out_alpha > alpha).sum(), (out_alpha < alpha).sum(),
             int((alpha >= 250).sum()), int((out_alpha >= 250).sum())))
    m2 = build_mask(out_alpha, out_rgb)
    print("  复检：候选 %d -> %d" % (len(ys), int(m2.sum())))

    def over_white(rgbf, af):
        k = af[..., None] / 255.0
        return rgbf * k + 255.0 * (1 - k)
    d = np.abs(luma(over_white(rgb, alpha)) - luma(over_white(out_rgb, out_alpha.astype(np.float32))))
    print("  白底保真：luma 差>15 占比 %.4f%%（应≈0，因为纯白在白底上不可见）"
          % ((d > 15).mean() * 100))

    out = np.dstack([np.clip(out_rgb, 0, 255).astype(np.uint8), out_alpha.astype(np.uint8)])
    box = (600, 700, 960, 1200)
    def comp(a8):
        im = Image.fromarray(a8, "RGBA").crop(box)
        c = Image.new("RGB", im.size, (32, 34, 40))
        c.paste(im, (0, 0), im)
        return c
    b1, b2 = comp(arr), comp(out)
    canvas = Image.new("RGB", (b1.width * 2 + 10, b1.height), (120, 120, 125))
    canvas.paste(b1, (0, 0))
    canvas.paste(b2, (b1.width + 10, 0))
    os.makedirs(OUT, exist_ok=True)
    tag = target.replace(".png", "")
    canvas.save(os.path.join(OUT, "%s_v3_ba.png" % tag))
    print("  1:1 对照 -> tools/_dbg_makkato/%s_v3_ba.png" % tag)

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
        print("-" * 72)
        print("目标: %s" % target)
        process(base, target)
    print("DONE" if APPLY else "DRY-RUN 完成，加 --apply 才真写")


if __name__ == "__main__":
    main()
