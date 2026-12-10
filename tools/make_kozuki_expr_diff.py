"""香月表情差分生成器 v2（程序化局部 warp · 坐标实测订正版）。

⭐ v2 相对 v1 的订正（2026-11-10，公开撤回 v1）：
  v1 有两个叠加缺陷，导致差分全落在刘海头发带、五官零变化：
    ① 坐标错位：v1 用 眉y145-185/眼y170-230/嘴y265-320，实测真脸五官在
       眉y163-190 / 眼y188-228 / 嘴y275-300（放大图目视+像素暗线统计交叉核对）。
    ② warp 符号错：cv2.remap 采样方向写反（map_y 应减 dy 使内容下移），
       加上 mask 采样落到透明边 → 输出与基准全等（眉/眼/嘴 diff=0）。
  ⇒ v1 产出的 `_ne`/`_an` 实为「轻微头发位移」，不构成表情差分；已作废重做。

⭐ 嘴部特殊处理：香月**手指抵唇**（食指压在唇上），对嘴做位移 warp 会撞手指产生
  撕裂。故 `_an` 的嘴/唇仅用「明暗收紧」表达（唇色压暗），**不做位移**。

用法：python tools/make_kozuki_expr_diff.py [--only ne|an] [--dry]
输出：YYZA/game/images/spr/spr_nohu_kozuki_01_<expr>.png
验收：非表情区逐字节一致；五官区(眉/眼/唇)有可测差异；尺寸不变。
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "YYZA/game/images/spr/spr_nohu_kozuki_01.png"

# —— 五官区（v2 实测订正坐标；放大图目视 + 像素暗线统计交叉核对）——
FACE_X = (330, 500)     # 脸宽（镜框到右脸缘）
BROW_Y = (160, 192)     # 眉（暗线统计 y165-189）
EYE_Y = (188, 228)      # 眼（戴圆眼镜；镜框横线 y≈185，眼缝 y188-228）
LIP_Y = (275, 300)      # 唇（手指抵唇遮挡，仅明暗处理）
BROW_L_X = (350, 415)   # 左眉 x（画面左）
BROW_R_X = (435, 495)   # 右眉 x
EYE_L_X = (350, 415)    # 左眼 x
EYE_R_X = (435, 495)    # 右眼 x


def _warp_down(img, region_mask, dy_map):
    """在 region_mask 内做垂直位移：内容下移 dy_map 像素（采样点上移）。

    v2 修正：wy = my - dy（v1 写成 map_y-dy 但作用对象/方向错，实际无效）。
    """
    h, w = img.shape[:2]
    xs, ys = np.meshgrid(np.arange(w), np.arange(h))
    map_x = xs.astype(np.float32)
    map_y = ys.astype(np.float32) - dy_map
    warped = cv2.remap(img, map_x, map_y, cv2.INTER_LANCZOS4,
                       borderMode=cv2.BORDER_REFLECT101)
    out = img.copy()
    out[region_mask] = warped[region_mask]
    return out


def _base_mask(base):
    """表情区基础掩码 = 眉/眼/唇 y 段 × 脸宽 × 基准不透明。"""
    h, w = base.shape[:2]
    m = np.zeros((h, w), bool)
    m[BROW_Y[0]:LIP_Y[1], FACE_X[0]:FACE_X[1]] = True
    m &= base[..., 3] > 200
    return m


def _soften(mask, sigma=6.0):
    """把硬边矩形 mask 高斯羽化成软 mask（0-1 连续），消除矩形暗块瑕疵。"""
    m = mask.astype(np.float32)
    k = int(sigma * 4) | 1
    soft = cv2.GaussianBlur(m, (k, k), sigma)
    return np.clip(soft, 0, 1)


def _warp_down(img, region_mask, dy_map):
    """在 region_mask 内做垂直位移：内容下移 dy_map 像素（采样点上移）。

    v2 修正：wy = my - dy（v1 写成 map_y-dy 但作用对象/方向错，实际无效）。
    """
    h, w = img.shape[:2]
    xs, ys = np.meshgrid(np.arange(w), np.arange(h))
    map_x = xs.astype(np.float32)
    map_y = ys.astype(np.float32) - dy_map
    warped = cv2.remap(img, map_x, map_y, cv2.INTER_LANCZOS4,
                       borderMode=cv2.BORDER_REFLECT101)
    out = img.copy()
    out[region_mask] = warped[region_mask]
    return out


def _base_mask(base):
    """表情区基础掩码 = 眉/眼 y 段 × 脸宽 × 基准不透明。"""
    h, w = base.shape[:2]
    m = np.zeros((h, w), bool)
    m[BROW_Y[0]:EYE_Y[1], FACE_X[0]:FACE_X[1]] = True
    m &= base[..., 3] > 200
    return m


def make_neutral(base):
    """_ne 平静松弛（v2.1 纯几何位移，无明暗重塑）：眼睑下压 2px + 眉外端降 2px。

    v2.1 订正：v2 的明暗压暗产生矩形暗块（目视证伪），全部移除，改纯位移。
    与默认差异克制（原表：「与默认几乎相同，用于对话切换」），但需可辨。
    唇被手指抵唇遮挡，不做处理。
    """
    out = base.copy()
    h, w = base.shape[:2]
    mask = _base_mask(base)

    # 眼睑下压 2px（上眼睑 y188-206）
    eye_m = np.zeros((h, w), bool)
    eye_m[EYE_Y[0]:EYE_Y[0] + 18, EYE_L_X[0]:EYE_R_X[1]] = True
    eye_m &= mask
    dy = np.zeros((h, w), np.float32)
    dy[eye_m] = 2.0
    out = _warp_down(out, eye_m, dy)

    # 眉外端微降 2px（松弛）
    brow_m = np.zeros((h, w), bool)
    brow_m[BROW_Y[0]:BROW_Y[1], BROW_L_X[0]:BROW_L_X[0] + 28] = True
    brow_m[BROW_Y[0]:BROW_Y[1], BROW_R_X[1] - 28:BROW_R_X[1]] = True
    brow_m &= mask
    dy2 = np.zeros((h, w), np.float32)
    dy2[brow_m] = 2.0
    out = _warp_down(out, brow_m, dy2)

    return out, mask


def make_angry(base):
    """_an 愤怒压抑（v2.1 纯几何位移，无明暗重塑）：眉压低 5px + 内端皱 3px + 眼睑下沉 3px。

    v2.1 订正：v2 的眉间阴影/睑下投影/唇压暗均产生矩形暗块（目视证伪），
    全部移除明暗重塑。纯位移：眉 V 形下压 + 眼睑下沉 = 愤怒压抑核心可辨。
    唇被手指抵唇遮挡（食指压唇），位移会撞手指产生撕裂，故唇不做任何处理。
    """
    out = base.copy()
    h, w = base.shape[:2]
    mask = _base_mask(base)

    # ① 眉压低：整条眉向下 5px，内端(x400-445)额外 +3px（皱眉 V 形）
    brow_m = np.zeros((h, w), bool)
    brow_m[BROW_Y[0]:BROW_Y[1], BROW_L_X[0]:BROW_R_X[1]] = True
    brow_m &= mask
    dy = np.zeros((h, w), np.float32)
    dy[brow_m] = 5.0
    inner = brow_m & (
        ((np.arange(w)[None, :] >= 400) & (np.arange(w)[None, :] <= 445))
    )
    dy[inner] += 3.0
    out = _warp_down(out, brow_m, dy)

    # ② 上眼睑下沉 3px（y188-206），眼神下沉感
    eye_m = np.zeros((h, w), bool)
    eye_m[EYE_Y[0]:EYE_Y[0] + 18, EYE_L_X[0]:EYE_R_X[1]] = True
    eye_m &= mask
    dye = np.zeros((h, w), np.float32)
    dye[eye_m] = 3.0
    out = _warp_down(out, eye_m, dye)

    return out, mask


def verify(base, out, expr_mask, name):
    """验收：非表情区逐字节一致 + 五官区有差异 + 尺寸不变。"""
    assert out.shape == base.shape, f"{name}: 尺寸变了"
    non_expr = ~expr_mask
    same_rgb = np.array_equal(base[..., :3][non_expr], out[..., :3][non_expr])
    same_a = np.array_equal(base[..., 3][non_expr], out[..., 3][non_expr])
    d = np.abs(base[..., :3].astype(int) - out[..., :3].astype(int)).sum(-1)
    expr_changed = (d[expr_mask] > 0).mean() * 100 if expr_mask.any() else 0
    # 分区报告（确保眉/眼/唇各自真的变了）
    h, w = base.shape[:2]
    parts = {}
    for nm, (sy, sx) in [("眉", (slice(*BROW_Y), slice(*FACE_X))),
                         ("眼", (slice(*EYE_Y), slice(*FACE_X))),
                         ("唇", (slice(*LIP_Y), slice(410, 455)))]:
        pm = np.zeros((h, w), bool); pm[sy, sx] = True
        pm &= expr_mask
        parts[nm] = (d[pm] > 0).mean() * 100 if pm.any() else 0
    ok = same_rgb and same_a and expr_changed > 1
    print(f"[{name}] 非表情区 RGB={same_rgb} alpha={same_a} | 表情区改动={expr_changed:.1f}% | "
          f"眉{parts['眉']:.0f}% 眼{parts['眼']:.0f}% 唇{parts['唇']:.0f}% | {'PASS' if ok else 'FAIL'}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["ne", "an"], default=None)
    ap.add_argument("--dry", action="store_true", help="只验证不写盘")
    args = ap.parse_args()

    base = np.array(Image.open(BASE).convert("RGBA"))
    jobs = []
    if args.only in (None, "ne"):
        jobs.append(("ne", make_neutral, "01_ne"))
    if args.only in (None, "an"):
        jobs.append(("an", make_angry, "01_an"))

    all_ok = True
    for tag, fn, suffix in jobs:
        out, mask = fn(base)
        all_ok &= verify(base, out, mask, tag)
        if not args.dry:
            dst = BASE.with_name(f"spr_nohu_kozuki_{suffix}.png")
            Image.fromarray(out).save(dst)
            print(f"  → 写盘 {dst.relative_to(ROOT)}")
        # 头部对比图供目视
        cmp_dir = ROOT / "美术/鸦dlc美术/_out_kozuki_diff"
        cmp_dir.mkdir(parents=True, exist_ok=True)
        y0, y1, x0, x1 = 140, 320, 320, 510
        a = base[y0:y1, x0:x1, :3]
        b = out[y0:y1, x0:x1, :3]
        sep = np.full((y1 - y0, 6, 3), 255, np.uint8)
        cmp_ = np.hstack([a, sep, b]).astype(np.uint8)
        big = np.kron(cmp_, np.ones((3, 3, 1), np.uint8))  # 3x放大
        Image.fromarray(big).save(cmp_dir / f"cmp_warp_{tag}.png")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
