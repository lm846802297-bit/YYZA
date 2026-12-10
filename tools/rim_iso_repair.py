# -*- coding: utf-8 -*-
"""rim_iso_repair.py —— 修 rim_white_fix_safe 本轮引入的孤立点瑕疵。

背景：rim_white_fix_safe 用 bfs_fill（最近内邻取色）回填白边残留。两处副作用：
  ① 孤立暗点：某些白边块内侧是暗色，BFS 把暗色带进本该白的区域 ⇒ 亮区上出现
     孤立深色小脏点（对比 150-184，1:1 可见，集中在 nohu 系列）。
  ② 孤立亮点：个别像素从更亮内邻取到纯白 255，退化为深底上的孤立白点。

判据（只修「我本轮改过且修后新成孤立点」的像素，不碰其他）：
  候选 = (a>=128) 且 [ (亮点: max>=230 且 chroma<=60) 或 (暗点: luma<80) ]
         且该像素连通块面积<=3px 且修前该像素不是这种孤立点（即孤立是我引入/加重的）。
  修法 = 在该像素 5x5 邻域内取「非孤立点的本体像素」中值重填 RGB（alpha 零改动）。

用法：python tools/rim_iso_repair.py [--apply]
  默认干跑（列出将修的图/像素数）；--apply 才写盘。修前对每张 .bak_iso_<TAG>。
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import json
import shutil
import numpy as np
from PIL import Image
from scipy import ndimage

TAG = "iso20261106"
MANIFEST = os.path.join(ROOT, "tools", "_rim_white_game.json")


def count_iso(lab):
    """返回 <=3px 连通块的像素总数。"""
    if lab.max() == 0:
        return 0
    sizes = ndimage.sum(np.ones_like(lab), lab, range(1, lab.max() + 1))
    return int((np.array(sizes) <= 3).sum())


def iso_mask(arr, kind):
    a = arr[:, :, 3]
    if kind == "bright":
        mn = arr[:, :, :3].min(axis=2)
        mx = arr[:, :, :3].max(axis=2)
        return (a >= 128) & (mx >= 230) & ((mx - mn) <= 60)
    L = 0.114 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.299 * arr[:, :, 2]
    return (a >= 128) & (L < 80)


def find_bad(arr_old, arr_new):
    """找「修后新成孤立亮点、修前不是」的像素坐标。

    只修亮点（深底上 2-3px 纯白点 = 我 BFS 引入的真瑕疵）。
    暗点不修：暗点 mask（luma<80）会把白衣服上的暗纹、阴影颗粒也算进去，
    那是立绘既有常态；且用邻域中值填暗点会在深色区误伤、反向造亮/暗点。
    """
    bad = []
    kind = "bright"
    lab_n = ndimage.label(iso_mask(arr_new, kind))[0]
    lab_o = ndimage.label(iso_mask(arr_old, kind))[0]
    sizes_n = (ndimage.sum(np.ones_like(lab_n), lab_n,
                           range(1, max(lab_n.max(), 1) + 1))
               if lab_n.max() else np.array([]))
    for y, x in zip(*np.where(lab_n > 0)):
        l = lab_n[y, x]
        if l == 0 or sizes_n[l - 1] > 3:
            continue
        lo = lab_o[y, x]
        if lo > 0:
            sz_o = int((lab_o == lo).sum())
            if sz_o <= 3:
                continue  # 修前已是孤立点 ⇒ 既有，不碰
        bad.append((y, x, kind))
    return bad


def local_median_fill(arr, y, x, kind, rad=4):
    """在 (rad*2+1)^2 邻域内取「非同类孤立点的本体像素」中值。"""
    h, w = arr.shape[:2]
    y0, y1 = max(0, y - rad), min(h, y + rad + 1)
    x0, x1 = max(0, x - rad), min(w, x + rad + 1)
    patch = arr[y0:y1, x0:x1].astype(np.float64)
    lab_n = ndimage.label(iso_mask(arr, kind))[0]
    pl = lab_n[y0:y1, x0:x1]
    pa = patch[:, :, 3]
    # 候选：本体(alpha>=128) 且不属于任何 <=3px 孤立块
    cand = (pa >= 128)
    for l in np.unique(pl):
        if l == 0:
            continue
        if (pl == l).sum() <= 3:
            cand &= (pl != l)
    cand &= ~((np.arange(y0, y1)[:, None] == y) & (np.arange(x0, x1)[None, :] == x))
    if cand.sum() < 3:
        return None
    vals = patch[cand][:, :3]
    return np.median(vals, axis=0)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="实写（默认干跑）")
    args = ap.parse_args()

    data = json.load(open(MANIFEST, encoding="utf-8"))
    safe = list(data["safe_hit"].keys())
    print("=" * 70)
    print("rim_iso_repair —— 修 rim_white_fix_safe 引入的孤立点（干跑/实写）")
    print("=" * 70)

    import gc
    total_bad = 0
    fixed_imgs = 0
    # 逐图处理、即时释放，避免累积大数组（1400x1024x4 整数数组内存敏感）
    for rel in safe:
        p = os.path.join(ROOT, rel.replace("/", os.sep))
        bak = p + ".bak_sprfix20261106"
        if not (os.path.exists(p) and os.path.exists(bak)):
            continue
        old = np.array(Image.open(bak))
        new = np.array(Image.open(p))
        bad = find_bad(old, new)
        del old
        gc.collect()
        if not bad:
            del new
            gc.collect()
            continue
        total_bad += len(bad)
        if not args.apply:
            print("   %3d px  %s" % (len(bad), os.path.basename(rel)))
            del new
            gc.collect()
            continue
        shutil.copy2(p, p + ".bak_" + TAG)
        nfix = 0
        for y, x, kind in bad:
            fill = local_median_fill(new, y, x, kind)
            if fill is not None:
                new[y, x, :3] = fill.astype(new.dtype)
                nfix += 1
        Image.fromarray(new).save(p)
        fixed_imgs += 1
        print("  修 %s：填 %d/%d" % (os.path.basename(rel), nfix, len(bad)))
        del new
        gc.collect()
    print("\n待修合计 %d px；实写 %d 张" % (total_bad, fixed_imgs))
    if not args.apply:
        print("（干跑，未写盘；加 --apply 实写）")
        return 1 if total_bad else 0
    print("实写完成：%d 张（备份 tag=%s）" % (fixed_imgs, TAG))
    return 0


if __name__ == "__main__":
    sys.exit(main())