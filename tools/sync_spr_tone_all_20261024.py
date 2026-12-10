# -*- coding: utf-8 -*-
"""把美术侧（成果包）已对齐的表情差分同步到游戏侧 —— 全库批量

🔴 为什么有这个脚本（35rt 同族 / 「只改一端＝没改」）：
2026-10-24 上一轮我把 13 组只改了**美术侧**，只有山部/夕颜额外做了游戏侧同步，
就宣布完成了。本轮复核发现**游戏侧 8 组共 64 张仍是旧文件**（加奈绘差 29.1、万里绘差 34.8、
伊都 9.8、椎月 11.5、畝傍 13.4、河原町 8.9、辻村 11.2、菅彦 5.5）。
⇒ 玩家看的是游戏侧，美术侧改完不同步 = 白改。

映射规则：⭐ **按 alpha 掩膜 IoU 做 1:1 最优分配**，⛔ 不按文件名猜（35md/35rt）。
   已踩过坑：`06_紧张` 实际是 `_ns` 不是 `_sh`。

跳过：★全部立绘总览（硬链接汇总）/ _重出_ / _旧版备份_ / _发色分析报告预览

用法：
  python tools/sync_spr_tone_all_20261024.py            # dry-run
  python tools/sync_spr_tone_all_20261024.py --apply
"""
import cv2
import hashlib
import os
import shutil
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "美术", "透明底人物立绘")
E = os.path.join(ROOT, "YYZA", "game", "images", "spr", "expr")
TAG = ".bak_tonesync_all_20261024"
APPLY = "--apply" in sys.argv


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


def mask_norm(path, size=(256, 256)):
    a = np.array(Image.open(path).convert("RGBA"))
    m = a[:, :, 3] >= 128
    if not m.any():
        return None
    ys, xs = np.nonzero(m)
    sub = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(np.uint8) * 255
    return cv2.resize(sub, size, interpolation=cv2.INTER_NEAREST) > 0


def iou(a, b):
    return float((a & b).sum()) / max((a | b).sum(), 1)


def l50(p):
    a = np.array(Image.open(p).convert("RGBA"))
    m = a[:, :, 3] >= 250
    if m.sum() < 10000:
        return None
    lab = cv2.cvtColor(a[:, :, :3][:, :, ::-1], cv2.COLOR_BGR2LAB)
    return float(np.median(lab[:, :, 0][m]))


def find_art_groups():
    out = []
    for d in sorted(os.listdir(ART)):
        p = os.path.join(ART, d)
        if not os.path.isdir(p) or d.startswith("★"):
            continue
        for dirpath, dirnames, files in os.walk(p):
            if os.path.basename(dirpath) != "表情差分":
                continue
            if "_bak" in dirpath or "_重出" in dirpath or "_旧版" in dirpath:
                continue
            pngs = [f for f in files if f.endswith(".png") and ".bak" not in f]
            if sum(1 for f in pngs if f[:2] in ("02", "03", "04", "05", "06", "07", "08")) >= 5:
                out.append(dirpath)
    return sorted(out)


def main():
    print("模式: %s" % ("APPLY" if APPLY else "DRY-RUN"))
    games = {f: os.path.join(E, f) for f in os.listdir(E)
             if f.endswith(".png") and ".bak" not in f}
    gmask = {f: mask_norm(p) for f, p in games.items()}

    total_groups = total_files = 0
    for g in find_art_groups():
        arts = sorted(f for f in os.listdir(g) if f.endswith(".png") and ".bak" not in f)
        amask = {f: mask_norm(os.path.join(g, f)) for f in arts}

        # ① 找该组对应哪个游戏侧系列（先定位 01 的强匹配）
        best = None
        for gf, gm in gmask.items():
            if gm is None:
                continue
            sc = np.mean([iou(amask[f], gm) for f in arts if amask[f] is not None])
            if best is None or sc > best[0]:
                best = (sc, gf)
        if not best or best[0] < 0.85:
            continue
        prefix = best[1].rsplit("_", 1)[0] + "_"
        series = {f: p for f, p in games.items() if f.startswith(prefix)}
        if len(series) != len(arts):
            print("  ⚠️ %-52s 系列数不符（成果包 %d / 游戏 %d），跳过"
                  % (os.path.relpath(g, ART), len(arts), len(series)))
            continue

        # ② 组内 1:1 最优分配（IoU）
        cand = []
        for af, av in amask.items():
            if av is None:
                continue
            for gf, gv in gmask.items():
                if gv is None or not gf.startswith(prefix):
                    continue
                cand.append((iou(av, gv), af, gf))
        cand.sort(reverse=True)
        used_a, used_g, pairs = set(), set(), []
        for s, af, gf in cand:
            if af in used_a or gf in used_g:
                continue
            used_a.add(af)
            used_g.add(gf)
            pairs.append((af, gf, s))
        pairs.sort()
        if len(pairs) != len(arts) or min(p[2] for p in pairs) < 0.90:
            print("  ⚠️ %-52s 映射不确定（最弱 IoU %.3f），跳过"
                  % (os.path.relpath(g, ART), min(p[2] for p in pairs) if pairs else 0))
            continue

        # ③ 逐张比对亮度并同步
        dirty = []
        for af, gf, s in pairs:
            va = l50(os.path.join(g, af))
            vg = l50(games[gf])
            if va is None or vg is None:
                continue
            if abs(va - vg) > 1.0:
                dirty.append((af, gf, va, vg, s))
        if not dirty:
            print("  ✅ %-52s 已一致" % os.path.relpath(g, ART))
            continue

        total_groups += 1
        print("  🔧 %-52s 同步 %d 张" % (os.path.relpath(g, ART), len(dirty)))
        for af, gf, va, vg, s in dirty:
            print("     %-20s → %-26s L %4.0f → %4.0f  (IoU %.3f)"
                  % (af, gf, vg, va, s))
            if APPLY:
                dst = games[gf]
                bak = dst + TAG
                if not os.path.exists(bak):
                    shutil.copy2(dst, bak)
                prev = hashlib.md5(open(dst, "rb").read()).hexdigest()
                shutil.copy2(os.path.join(g, af), dst)
                _verify_written(dst, Image.open(dst).size, "RGBA", prev)
                total_files += 1

    print("=" * 92)
    print("本次同步 %d 组 / %d 个文件" % (total_groups, total_files))
    print("DONE" if APPLY else "DRY-RUN 完成，加 --apply 才真写")


if __name__ == "__main__":
    main()
