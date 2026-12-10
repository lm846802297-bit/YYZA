#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_cg_dark_corner.py —— 「贴边纯黑残块」判据的阳性/阴性双档对照（判据 36ar）。

🔴 为什么必须有它（2026-11-06 立 · 由两轮判据失效触发）：
    把「CG 右下角笔直黑块」判据并入 `check_cg_white_frame.py` 时，我连写坏两版：
      · 首版「该区全部近黑像素的外接框 + 填充率」⇒ **4/4 全漏报**：
        真黑块 269x76，但同区另有零散暗像素（甲胄阴影），外接框被撑到 621x486，
        填充率稀释成 0.068，够不到 0.85。
      · 二版「自边缘找整行近黑>90% 的连续行」⇒ **4/4 全漏报**：
        黑块只占子区宽度 31%，整行近黑率仅 0.311，永远够不到 0.90。
      · 三版「角点出发沿两边界取连续黑段」⇒ 4/4 命中，但**暗场图误报 1 张**：
        anastasia 左下 118x41 自然暗部（std=2.02、纯0仅 13.8%）被当成残块。
      · 四版（定稿）加「纯黑均匀度 ≥60%」⇒ **阳性 4/4、阴性 4/4，零漏零误**。
    ⇒ **判据正确性不能靠「当前全库跑过一遍没报错」来证明**，必须用固定样本双向自证。

本器做什么
----------------------------------------------------------------------------
用**合成样本**（⛔ 不依赖任何真实资产，避免资产被换掉后自证失效）验证判据：
  阳性 P1：正常画面 + 右下贴一块 269x76 纯黑矩形           ⇒ 必须命中
  阳性 P2：正常画面 + 左上贴一块 200x120 纯黑矩形           ⇒ 必须命中
  阳性 P3：贴角黑块但仅 15x15（小于 MINPX）                 ⇒ 必须**不**命中（尺寸门槛）
  阴性 N1：正常画面（有纹理、无黑块）                        ⇒ 必须不命中
  阴性 N2：整幅极暗空镜（近黑 95%，但纯黑不达标、有渐变）    ⇒ 必须**不**命中（防误报）
  阴性 N3：贴角处是**有起伏的自然暗部**（std 高、纯0 低）      ⇒ 必须**不**命中（死黑均匀度门槛）
  阴性 N4：贴角处是**6px 高的细黑边条**（肉眼不可见）        ⇒ 必须**不**命中（尺寸门槛）

退出码：0 = 全部符合预期 ｜ 1 = 有对照不符（判据已失效，⛔ 不可放行）

用法：
    python tools/ctrl_cg_dark_corner.py
    python tools/ctrl_cg_dark_corner.py -v     # 打印每条判定细节
"""
import importlib.util
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)

try:
    import numpy as np
except Exception as e:      # pragma: no cover
    print("环境不满足：缺少 numpy（%s）" % e)
    sys.exit(3)


def _load_checker():
    p = os.path.join(HERE, "check_cg_white_frame.py")
    spec = importlib.util.spec_from_file_location("_cwf_for_ctrl", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _canvas(w=1920, h=1080, base=(70, 62, 55), noise=6, seed=0):
    """造一张「有纹理的正常画面」（带噪声，避免纯色被判成死黑）。"""
    rng = np.random.default_rng(seed)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    arr[:] = base
    arr += rng.normal(0, noise, (h, w, 3))
    # 加一点低频起伏，模拟真实画面的明暗变化
    yy = np.linspace(0, 3.14, h)[:, None]
    arr += (np.sin(yy) * 12)[:, :, None].astype(np.float32)
    return np.clip(arr, 0, 255).astype(np.uint8)


def _paste_black(arr, x0, y0, bw, bh, pure=True):
    out = arr.copy()
    if pure:
        out[y0:y0 + bh, x0:x0 + bw] = 0
    return out


def _paste_dark_gradient(arr, x0, y0, bw, bh, seed=1):
    """贴一块「有起伏的自然暗部」：亮度 0..8 随机抖动，不是均匀死黑。"""
    rng = np.random.default_rng(seed)
    out = arr.copy()
    blk = rng.integers(0, 9, (bh, bw, 1)).astype(np.uint8)
    out[y0:y0 + bh, x0:x0 + bw] = np.repeat(blk, 3, axis=2)
    return out


def main():
    verbose = "-v" in sys.argv
    cwf = _load_checker()
    H, W = 1080, 1920

    cases = []

    # ---- 阳性 ----
    a = _paste_black(_canvas(seed=1), W - 269, H - 76, 269, 76)
    cases.append(("P1 右下 269x76 纯黑块", a, True))
    a = _paste_black(_canvas(seed=2), 0, 0, 200, 120)
    cases.append(("P2 左上 200x120 纯黑块", a, True))
    a = _paste_black(_canvas(seed=3), W - 15, H - 15, 15, 15)
    cases.append(("P3 15x15 过小（尺寸门槛）", a, False))

    # ---- 阴性 ----
    cases.append(("N1 正常有纹理画面", _canvas(seed=4), False))

    # N2：整幅极暗但仍有渐变（模拟 cg_l5_corner_shadow 这类暗场空镜）
    rng = np.random.default_rng(9)
    dark = (rng.integers(0, 4, (H, W, 3))).astype(np.uint8)
    cases.append(("N2 整幅极暗空镜（有渐变）", dark, False))

    # N3：贴角是「有起伏的自然暗部」
    a = _paste_dark_gradient(_canvas(seed=5), W - 269, H - 76, 269, 76)
    cases.append(("N3 贴角自然暗部（非死黑）", a, False))

    # N4：贴角只有 6px 高的细黑边条
    a = _paste_black(_canvas(seed=6), 0, H - 6, 700, 6)
    cases.append(("N4 6px 细黑边条（不可见）", a, False))

    print("=" * 74)
    print("贴边纯黑残块判据 · 阳性/阴性双档对照（ctrl_cg_dark_corner）")
    print("=" * 74)

    fails = 0
    for label, arr, want_hit in cases:
        hits = cwf.find_dark_corner_blocks(arr)
        got = bool(hits)
        ok = (got == want_hit)
        if not ok:
            fails += 1
        mark = "✅" if ok else "❌"
        expect = "应命中" if want_hit else "应不命中"
        print("  %s %-34s %s  →  实际%s" % (mark, label, expect, "命中" if got else "不命中"))
        if verbose and hits:
            for name, n, bw, bh, fill, pure0 in hits:
                print("       %s %dx%d 填充%.3f 纯0占比%.3f" % (name, bw, bh, fill, pure0))

    print("-" * 74)
    print("对照 %d 项 ｜ 符合预期 %d ｜ 不符 %d" % (len(cases), len(cases) - fails, fails))
    if fails:
        print("\n❌ 判据已失效：请对照本文件头「算法演进」四条，检查是否退回了旧实现。")
        return 1
    print("\n✅ 判据有效（阳性可检出、阴性不误报）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
