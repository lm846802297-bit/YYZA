#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/import_makkato_expr_whitebg_20261024.py —— 把麦卡托 09/10 表情纳入美术成果包

═══ 为什么要做（让美术侧成为唯一事实源）═══
麦卡托 `_ti`(疲惫) / `_fe`(惊恐) 是 2026-10-07「新生成补漏」的产物，
**只存在于游戏侧**，而且只有**白底整图**（alpha 全 255）。
本轮已用 `tools/deback_whitebg.py` 在游戏侧去背 + 亮度对齐，
但美术成果包里**没有这两张的透明底源图** —— 下次若重出/重炼，只能再从白底反推，重复劳动且风险相同。

⇒ 按命名规范 `{序号:02}_{中文表情}_去背.png` 补进：
    表情差分_麦卡托鲇/09_疲惫_去背.png
    表情差分_麦卡托鲇/10_惊恐_去背.png

⭐ **存哪一版**：存「去背 + 亮度对齐」后的版本，与同组其余 8 张**处理状态一致**
   （其余 8 张都已做过 L 通道对齐）。若存去背后的原始版，会出现
   「美术侧组内亮度不一致、但游戏侧一致」的诡异状态（35rt 的同族坑）。

⛔ 若目标文件已存在则拒绝覆盖（防手滑）。

用法：
  python tools/import_makkato_expr_whitebg_20261024.py            # dry-run
  python tools/import_makkato_expr_whitebg_20261024.py --apply
"""
import argparse
import hashlib
import os
import shutil
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)

try:
    import cv2
    import numpy as np
    from PIL import Image
except Exception as e:
    print("环境不满足：缺 cv2/numpy/Pillow（%s）" % e)
    sys.exit(2)

GAME = os.path.join(WS, "YYZA", "game", "images", "spr", "expr")
ART = os.path.join(WS, "美术", "透明底人物立绘", "本轮成果-麦卡托-香月", "表情差分_麦卡托鲇")

# (游戏侧源, 美术侧目标名, 说明)
PAIRS = [
    ("spr_makkato_01_ti.png", "09_疲惫_去背.png", "疲惫"),
    ("spr_makkato_01_fe.png", "10_惊恐_去背.png", "惊恐"),
]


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


def l50(arr):
    m = arr[:, :, 3] >= 250
    if m.sum() < 10000:
        return None
    lab = cv2.cvtColor(arr[:, :, :3][:, :, ::-1], cv2.COLOR_BGR2LAB)
    return float(np.median(lab[:, :, 0][m]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    if not os.path.isdir(ART):
        print("美术成果包目录不存在：%s" % ART)
        return 1
    print("模式: %s" % ("APPLY" if args.apply else "DRY-RUN"))
    print("来源: %s" % os.path.relpath(GAME, WS))
    print("目标: %s" % os.path.relpath(ART, WS))

    # 组内基准亮度（美术侧 01）
    base_p = os.path.join(ART, "01_普通_去背.png")
    base_L = l50(np.array(Image.open(base_p).convert("RGBA")))
    print("组内基准 01 的 L 中位 = %.0f" % base_L)
    print("-" * 86)

    ok = 0
    for src_fn, dst_fn, cn in PAIRS:
        src = os.path.join(GAME, src_fn)
        dst = os.path.join(ART, dst_fn)
        if not os.path.exists(src):
            print("  ❌ 缺源文件 %s" % src_fn)
            continue
        if os.path.exists(dst):
            print("  ⛔ 目标已存在，拒绝覆盖：%s" % dst_fn)
            continue
        arr = np.array(Image.open(src).convert("RGBA"))
        al = arr[:, :, 3]
        zero_pct = float((al == 0).mean() * 100)
        v = l50(arr)
        print("  %-14s → %-20s L=%s（与01差 %.0f）｜ 透明区 %.1f%%"
              % (src_fn, dst_fn, ("%.0f" % v) if v else "-",
                 abs(v - base_L) if v else -1, zero_pct))
        if zero_pct < 1.0:
            print("     ⛔ 源文件无透明区，先去背再导入（tools/deback_whitebg.py）")
            continue
        if args.apply:
            tmp = dst + ".tmp_write"
            Image.fromarray(arr, "RGBA").save(tmp, "PNG")
            os.replace(tmp, dst)
            _verify_written(dst, arr.shape[1::-1], "RGBA", None)
        ok += 1

    print("-" * 86)
    print("%s %d 张" % ("已导入" if args.apply else "将导入", ok))
    if not args.apply:
        print("（DRY-RUN：加 --apply 才真写）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
