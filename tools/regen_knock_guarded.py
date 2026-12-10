# -*- coding: utf-8 -*-
"""重出图抠底（带旧图 alpha 约束）—— 修「浅色衣料被当背景抠掉」

问题：`_regen_knock.py` 用 mn>=205 判近白 ⇒ 白蕾丝/米白衣料（mn 125~244）
      被当背景抠掉，实测 5 张各丢 1.8~2.8% 不透明面积，
      肉眼可见：发带白蕾丝缺一块、左肩荷叶边缺一块。

思路：同构图重出 ⇒ 旧图 alpha 是可靠的「人物轮廓真值」。
      用它做**必须保留**约束：旧图不透明的像素，新图一律不许判为背景。
      只在**旧图透明**的区域里自由抠背景（那里才是真背景）。

用法： python tools/regen_knock_guarded.py <new_flat_white.png> <old_sprite.png> <out.png>

与 _regen_knock.py 的差别：多了「旧图 alpha 必须保留」约束 + 「先对齐再抠底」顺序，
专治「浅色衣料（白蕾丝/米白衣）被当背景整块抠掉」的缺陷。
判据 2026-10-23：加奈绘 5 张重出时发作——发带白蕾丝与左肩荷叶边各缺一块，
不透明面积少了 2.6~2.8%；用本脚本后降到 0.9~1.0%（余下是 1px 描边，正常）。
"""
import sys
import numpy as np
import cv2

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def imread_u(p):
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_UNCHANGED)


def imwrite_u(p, img):
    ok, buf = cv2.imencode(".png", img)
    buf.tofile(p)
    return ok


def bbox(a):
    m = (a > 16).astype(np.uint8)
    if m.any():
        n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        if n > 1:
            m = (lab == (1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])))).astype(np.uint8)
    ys, xs = np.nonzero(m > 0)
    if len(ys) == 0:
        return None
    return xs.min(), ys.min(), xs.max(), ys.max()


def knock_guarded(bgr, keep_mask, alpha_tol=0.62):
    """keep_mask: 旧图 alpha 归一化 0~1，>0 表示「这里是人，不许当背景」"""
    p = bgr.astype(np.float32)
    mn = p.min(axis=2)
    mx = p.max(axis=2)
    nearw = (mn >= 205) & ((mx - mn) <= 16)

    h, w = nearw.shape
    n, lab, st, _ = cv2.connectedComponentsWithStats(nearw.astype(np.uint8), connectivity=8)
    border = set(lab[0, :].tolist()) | set(lab[-1, :].tolist())
    border |= set(lab[:, 0].tolist()) | set(lab[:, -1].tolist())
    border.discard(0)
    bg = np.isin(lab, list(border)) if border else np.zeros_like(nearw)

    # 🔴 核心约束：旧图判定为「人」的地方，撤掉背景判定
    protect = keep_mask > alpha_tol
    n_prot = int((bg & protect).sum())
    bg = bg & (~protect)

    alpha = np.where(bg, 0, 255).astype(np.uint8)
    alpha = cv2.erode(alpha, np.ones((3, 3), np.uint8), iterations=1)
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0.6)
    alpha = np.where(alpha < 12, 0, alpha).astype(np.float32)

    # 反预乘（白底）
    af = np.clip(alpha / 255.0, 1 / 255, 1.0)[:, :, None]
    C = np.clip((p - (1.0 - af) * 255.0) / af, 0, 255)
    C[alpha < 1] = 0
    return np.dstack([C.astype(np.uint8), alpha.astype(np.uint8)]), n_prot


def fit(new_rgba, old_rgba):
    ob = bbox(new_rgba[:, :, 3])
    ob_old = bbox(old_rgba[:, :, 3])
    if not ob or not ob_old:
        raise RuntimeError("bbox 缺失")
    nh = ob[3] - ob[1] + 1
    oh = ob_old[3] - ob_old[1] + 1
    s = oh / float(nh)
    H, W = old_rgba.shape[:2]
    rs = cv2.resize(new_rgba,
                    (max(1, int(round(new_rgba.shape[1] * s))),
                     max(1, int(round(new_rgba.shape[0] * s)))),
                    interpolation=cv2.INTER_LANCZOS4)
    nb = bbox(rs[:, :, 3])
    dx = int(round((ob_old[0] + ob_old[2]) / 2.0 - (nb[0] + nb[2]) / 2.0))
    dy = int(round(ob_old[3] - nb[3]))
    canvas = np.zeros((H, W, 4), np.uint8)
    xs0, ys0 = max(0, dx), max(0, dy)
    xs1, ys1 = min(W, dx + rs.shape[1]), min(H, dy + rs.shape[0])
    if xs1 <= xs0 or ys1 <= ys0:
        raise RuntimeError("贴合越界")
    canvas[ys0:ys1, xs0:xs1] = rs[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
    return canvas, dict(scale=round(s, 4), dx=dx, dy=dy)


def align_new_to_old(new_rgb, old_rgba):
    """先把新图（RGB）几何对齐到旧画布：内容框同高、同底边、同中心 x。
    返回与旧图同尺寸的 RGB，以及有效区域标记。"""
    H, W = old_rgba.shape[:2]
    # 新图内容框（非白）
    m = (new_rgb.min(axis=2) < 246).astype(np.uint8)
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        raise RuntimeError("新图内容为空")
    nh = ys.max() - ys.min() + 1
    nw = xs.max() - xs.min() + 1

    ob = bbox(old_rgba[:, :, 3])
    oh = ob[3] - ob[1] + 1
    s = oh / float(nh)
    rs = cv2.resize(new_rgb, (max(1, int(round(W * s))), max(1, int(round(H * s)))),
                    interpolation=cv2.INTER_LANCZOS4)
    m2 = (rs.min(axis=2) < 246).astype(np.uint8)
    ys2, xs2 = np.nonzero(m2)
    dx = int(round((ob[0] + ob[2]) / 2.0 - (xs2.min() + xs2.max()) / 2.0))
    dy = int(round(ob[3] - ys2.max()))

    canvas = np.full((H, W, 3), 255, np.uint8)
    xs0, ys0 = max(0, dx), max(0, dy)
    xs1, ys1 = min(W, dx + rs.shape[1]), min(H, dy + rs.shape[0])
    if xs1 <= xs0 or ys1 <= ys0:
        raise RuntimeError("贴合越界")
    canvas[ys0:ys1, xs0:xs1] = rs[ys0 - dy:ys1 - dy, xs0 - dx:xs1 - dx]
    return canvas, dict(scale=round(s, 4), dx=dx, dy=dy)


if __name__ == "__main__":
    pos = [a for a in sys.argv[1:] if not a.startswith("--")]
    src, oldp, out = pos[0], pos[1], pos[2]
    new = imread_u(src)
    old = imread_u(oldp)

    # ① 先对齐（新图 → 旧画布坐标系）
    newA, ft = align_new_to_old(new[:, :, :3], old)

    # ② 在已对齐的坐标系里抠底，用旧 alpha 保护（此时像素一一对应，无错位）
    keep = old[:, :, 3].astype(np.float32) / 255.0
    rgba, n_prot = knock_guarded(newA, keep)

    # ③ 直接用（尺寸已等于旧画布）
    imwrite_u(out, rgba)
    print("OK %s | 保护像素=%d | 对齐 %s" % (
        out.split("/")[-1].split("\\")[-1], n_prot, ft))
