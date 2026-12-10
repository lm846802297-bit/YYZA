# -*- coding: utf-8 -*-
"""麦卡托 _ti/_fe 白底去背 —— 落盘（正式脚本）

🔴 背景（本轮偶然发现，比亮度问题严重得多）：
全库 329 张游戏侧立绘里，只有这 2 张 **alpha 全 255、零透明像素**
⇒ 游戏里是**白底方块**。它们被 3 处剧本 show（d5_makkato:910 / d6_kagamigi:436 / manor:2821），
真实在役。素材库里**没有**透明底源图（只有 10-07「新生成补漏」的白底版）。

⭐ 怎么发现的：查亮度一致性时看到麦卡托 `_fe` L=196（同组其他 30~33，高 6 倍）、
   `_ti` L=160 —— 白底把亮度中位数整体拉高了。
   ⇒ **亮度判据本身看不出「缺透明」，只会显示「偏亮」**，这是判据盲区（已记 35ru）。

🔴 去背 v1 的错（本人踩过）：
用「与画布边界连通的近白区」当背景 ⇒ **手杖与身体之间的空隙**（37809px）被当前景保留
⇒ 全身图出现白色三角/白边。内部封闭的**纯背景孔洞**同样是背景。
v1 我误判成「白描边残留」，其实是我的判据漏了孔洞背景。

v2 判据：
  背景 = 边界连通 ∪ 内部「纯白且 ≥800px」的封闭区
         纯白 = mn>=248 且 chroma<=10（真背景是均匀纯白；白衣有织物纹理与阴影，不会这么纯）
  过渡 = 背景邻域且 mn>=232 的像素，按白度羽化 alpha
  去白边 = 对 0<alpha<255 的边缘做 unpremultiply 反推真色

实测质量：
  · 前景（alpha=255）**RGB 最大改动 = 0**（完全不碰人物）
  · 白底残留 0 px / 15 px（15px = 0.0011%）
  · 透明区 47.9% / 49.5%，与同组 ne（49.3%）同一量级

用法：
  python tools/fix_makkato_whitebg_20261024.py            # dry-run
  python tools/fix_makkato_whitebg_20261024.py --apply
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
E = os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr")
OUT = os.path.join(ROOT, "tools", "_dbg_gate")
TAG = ".bak_whitebg_20261024"
APPLY = "--apply" in sys.argv

TARGETS = ["spr_makkato_01_ti.png", "spr_makkato_01_fe.png"]


def _verify_written(path, expect_size, expect_mode="RGBA", prev_md5=None):
    """写后自检（check_write_guard）：读回复核尺寸/模式/md5。"""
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


def load(p):
    return np.array(Image.open(p).convert("RGBA"))


def do_deback(a, lo=232, hi=250, pure=248, chroma_max=10, min_area=800):
    rgb = a[:, :, :3].astype(np.int16)
    mn = rgb.min(axis=2)
    ch = rgb.max(axis=2) - mn
    purew = ((mn >= pure) & (ch <= chroma_max)).astype(np.uint8)
    n, lab = cv2.connectedComponents(purew, connectivity=8)
    border = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1])
    bg = np.isin(lab, [c for c in border if c != 0])
    # 内部封闭的纯背景孔洞（手杖与身体之间等）
    for c in range(1, n):
        if c in border:
            continue
        if int((lab == c).sum()) >= min_area:
            bg |= (lab == c)

    out = a.copy()
    alpha = np.full(mn.shape, 255, np.float32)
    alpha[bg] = 0
    soft = (~bg) & (ndimage.binary_dilation(bg, np.ones((3, 3))) > 0) & (mn >= lo)
    if soft.any():
        alpha[soft] = np.clip((hi - mn[soft]) / (hi - lo) * 255, 0, 255)
    out[:, :, 3] = alpha.astype(np.uint8)

    # 去白边：反预乘
    al = out[:, :, 3].astype(np.float32) / 255.0
    rgbf = out[:, :, :3].astype(np.float32)
    edge = (al > 0.02) & (al < 0.98)
    if edge.any():
        for c in range(3):
            v = (rgbf[:, :, c][edge] - 255.0 * (1 - al[edge])) / np.maximum(al[edge], 1e-3)
            rgbf[:, :, c][edge] = np.clip(v, 0, 255)
    out[:, :, :3] = rgbf.astype(np.uint8)
    return out, int(bg.sum())


def composite(arr, bgc=(32, 34, 40)):
    im = Image.fromarray(arr, "RGBA")
    b = Image.new("RGB", im.size, bgc)
    b.paste(im, (0, 0), im)
    return b


def main():
    os.makedirs(OUT, exist_ok=True)
    print("模式: %s" % ("APPLY" if APPLY else "DRY-RUN"))
    for fn in TARGETS:
        p = os.path.join(E, fn)
        if not os.path.exists(p):
            print("  缺 %s" % fn)
            continue
        a = load(p)
        fixed, nbg = do_deback(a)
        al = fixed[:, :, 3]
        fg = al == 255
        diff = np.abs(fixed[:, :, :3].astype(np.int16) - a[:, :, :3].astype(np.int16)).max(axis=2)
        mn = fixed[:, :, :3].min(axis=2)
        ch = fixed[:, :, :3].max(axis=2) - mn
        resid = int(((al > 200) & (mn >= 240) & (ch <= 10)).sum())
        print("  %-28s 背景 %5.1f%% ｜ 透明区 %5.1f%% ｜ 前景RGB最大改动 %d ｜ 白底残留 %d px"
              % (fn, nbg / al.size * 100, (al == 0).mean() * 100, int(diff[fg].max()), resid))

        if APPLY:
            bak = p + TAG
            if not os.path.exists(bak):
                shutil.copy2(p, bak)
            tmp = p + ".tmp_write"
            Image.fromarray(fixed, "RGBA").save(tmp, "PNG")
            prev = hashlib.md5(open(p, "rb").read()).hexdigest()
            os.replace(tmp, p)
            _verify_written(p, fixed.shape[1::-1], "RGBA", prev)

        tag = fn.split("_")[2]
        full = [composite(x) for x in (a, fixed)]
        full = [im.resize((im.width // 3, im.height // 3), Image.LANCZOS) for im in full]
        w, h = full[0].size
        c = Image.new("RGB", (w * 2 + 8, h), (118, 118, 122))
        c.paste(full[0], (0, 0))
        c.paste(full[1], (w + 8, 0))
        c.save(os.path.join(OUT, "whitebg_%s.png" % tag))
    print("DONE" if APPLY else "DRY-RUN 完成，加 --apply 才真写")


if __name__ == "__main__":
    main()
