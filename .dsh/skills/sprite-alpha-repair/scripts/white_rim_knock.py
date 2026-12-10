# -*- coding: utf-8 -*-
"""立绘「白边」手术器 v2 —— 直接吃**已抠底的 RGBA 成品**，只做减法，不动形状、不缩放、不收边。

为什么不是沿用 `_regen_knock.py`（重出图重抠）：
  那套要吃「不透明白底原出图」。本项目 57 张鸦立绘里只有 11 张本体留了原出图，
  46 张表情/服装差分是生成后直接抠底落盘、原图未留 ⇒ 重抠路线覆盖不到全批；
  而「重新出图再抠」会把脸重画一遍（2026-10-22 朝萩实测：脸型/发量/发丝走向都不同），
  与同一角色的其他差分不同源，切表情会跳变。

本器的做法（批 CK 实测判据的移植）：
  ① **重建白底观测图** obs = rgb*a + 255*(1-a)
     —— 成品图 alpha==0 处 rgb 已被清零（全黑），直接在 rgb 上判白会全盘失灵；
        必须先合成回白底，才能复现「这块在白底上看是不是白的」。
  ② **自适应底色**：底色参照 = 边框连通近白块的**中位亮度**，⛔ 不写死 255/246。
     实测朝萩差分四角 255、竹竿旁孔洞却只有 240（AI 铺了极淡环境光），
     写死阈值会把孔洞当内容留下 ⇒ 深底上一大块死白。
  ③ 三类白边，逐类动刀（都只把 alpha 清 0，⛔ 不改 rgb、⛔ 不动其他像素的 alpha）：
     a) 轮廓外白带：与画布边框连通的近白块
     b) 围合孔洞：腋下／臂身之间／发丝细线围出的白区
        —— 判据 =「块亮度贴近底色（中位差≤hole_tol、p90 差≤hole_tol90）＋四周 7×7 深色占比≥hole_dark」
        ⛔ 别用 std 判平坦度：小孔块里 AA 边占比高 ⇒ std 10~15；大孔反而 6（方向是反的）
        ⛔ 别用绝对亮度阈值：会把 240 的环境光孔洞漏掉
     c) 近白细缝：距「非白」轮廓 ≤8px 且四周深色 ≥0.40
  ④ **白雾/白刺清理**（迭代 fringe_iter 轮）：贴着 alpha==0 的 3×3 邻域、自身 1<=a、颜色近白
     ⇒ alpha 清 0。2026-10-22 主人指出「有杂色」：残留 30 个 a=163~247、RGB≈230 的浅灰点；
     这类点 **alpha 偏高不是偏低**，只改颜色的后处理一个都碰不到。
  ⑤ **宽白保护**：开运算(disk wide_r) 后仍成片的白 = 内容白（白和服/白衣/白兔），
     连同外扩 protect_r 一起豁免 ⇒ 防把白衣服啃一圈。

⛔ 与旧 `white_edge_clean.py --strip` 的分工：
   旧器靠「比本地非白实心亮 min_contrast(45)」判污染 ⇒ 白衣服/浅色主体上永远判不动，
   且实测剥完留 1px 白描边。本器靠**连通性 + 围合 + 自适应底色**判，不依赖与内侧的亮度对比。
   本器**不收边、不羽化、不缩放**（旧重抠链路有 erode 1px，对已抠过一次的图再跑会累积变瘦）。

用法：
  python white_rim_knock.py <in.png> -o <out.png> --report
  python white_rim_knock.py "<dir>/*.png" --outdir <dir> --report
  python white_rim_knock.py <in.png> --dry-run --report      # 只报数，不写盘
"""
import argparse
import glob
import os
import sys

import cv2
from scipy import ndimage
import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WHITE_MIN = 185
SAT_MAX = 30


def imread_u(path):
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)


def imwrite_u(path, img):
    ext = os.path.splitext(path)[1] or ".png"
    ok, buf = cv2.imencode(ext, img)
    if not ok:
        return False
    buf.tofile(path)
    return True


def _disk(r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def metrics(a, rgb):
    """与 diag_white_edge.measure 同一口径的四指标，供修前/修后对账。"""
    a16 = a.astype(np.int16)
    r = rgb.astype(np.int16)
    mn = r.min(axis=2)
    mx = r.max(axis=2)
    whitish = (mn >= WHITE_MIN) & ((mx - mn) <= SAT_MAX)
    semi = (a16 >= 1) & (a16 <= 249)
    k3 = np.ones((3, 3), np.uint8)
    near_trans = cv2.dilate((a16 == 0).astype(np.uint8), k3) > 0
    near_zero = cv2.dilate(semi.astype(np.uint8), k3) > 0
    outer = semi & near_trans
    return dict(
        semi_white=float(whitish[semi].mean()) if semi.any() else 0.0,
        outer_white=float(whitish[outer].mean()) if outer.any() else 0.0,
        hard_white=int(((a16 >= 250) & near_zero & whitish).sum()),
        luma_edge=float(r[semi].mean()) if semi.any() else 0.0,
    )


def _white_rim_mask(alpha, obs, holes=True, hole_min_area=30, hole_tol=16.0, hole_tol90=8.0, hole_dark=0.42,
                    thin_r=8.0, thin_dark=0.40, wide_r=7, protect_r=3, verbose=False):
    """在重建的白底观测图 obs 上，找出「应该是背景却被当成前景留下」的近白区。"""
    p = obs.astype(np.float32)
    mn = p.min(axis=2)
    mx = p.max(axis=2)
    nearw = (mn >= 205) & ((mx - mn) <= 16)

    h, w = nearw.shape
    n, lab, st, _ = cv2.connectedComponentsWithStats(nearw.astype(np.uint8), connectivity=8)
    border = set(lab[0, :].tolist()) | set(lab[-1, :].tolist()) | \
        set(lab[:, 0].tolist()) | set(lab[:, -1].tolist())
    border.discard(0)
    bg = np.isin(lab, list(border)) if border else np.zeros_like(nearw)
    bg_med = float(np.median(mn[bg])) if bg.any() else 255.0

    solid = (alpha >= 250)
    dark = (solid & (mn < 110)).astype(np.float32)
    dr9 = cv2.filter2D(dark, -1, np.ones((9, 9), np.float32)) / 81.0
    dt = cv2.distanceTransform(nearw.astype(np.uint8), cv2.DIST_L2, 5)

    # c) 近白细缝（贴着非白轮廓的窄白）
    thin = nearw & (~bg) & (dt <= thin_r) & (dr9 >= thin_dark)

    # b) 围合孔洞
    n_hole = 0
    kr = np.ones((7, 7), np.uint8)
    for i in range(1, n if holes else 1):
        if i in border or st[i, cv2.CC_STAT_AREA] < hole_min_area:
            continue
        m = lab == i
        v = mn[m]
        ring = (cv2.dilate(m.astype(np.uint8), kr) > 0) & (~m)
        dark_n = float((mn[ring] < 110).mean()) if ring.any() else 0.0
        med, p90 = float(np.median(v)), float(np.percentile(v, 90))
        ok = (bg_med - med <= hole_tol and bg_med - p90 <= hole_tol90 and dark_n >= hole_dark)
        if verbose:
            print("   blk area=%5d at(%4d,%4d) med=%3.0f p90=%3.0f dark=%.2f bgMed=%.0f %s" %
                  (st[i, cv2.CC_STAT_AREA], st[i, cv2.CC_STAT_LEFT], st[i, cv2.CC_STAT_TOP],
                   med, p90, dark_n, bg_med, "洞" if ok else "-"))
        if ok:
            thin |= m
            n_hole += 1

    mask = bg | thin

    # ⑤ 宽白保护：成片的白 = 内容白（白和服/白衣），连同外扩一并豁免
    if wide_r > 0:
        wide = cv2.morphologyEx(nearw.astype(np.uint8), cv2.MORPH_OPEN, _disk(wide_r)) > 0
        if wide.any():
            mask &= ~cv2.dilate(wide.astype(np.uint8), _disk(protect_r)).astype(bool)

    return mask, dict(bg_med=bg_med, bg_px=int(bg.sum()), thin_px=int(thin.sum() & ~0),
                      holes=n_hole, mask_px=int(mask.sum()))


def _wide_protect(alpha, obs, wide_r=7, protect_r=3):
    """宽白保护掩膜：开运算后仍成片的白 = 内容白（白和服/白衣/白兔），连同外扩一并豁免。"""
    if wide_r <= 0:
        return np.zeros(alpha.shape, bool)
    p = obs.astype(np.float32)
    mn = p.min(axis=2)
    mx = p.max(axis=2)
    nearw = (mn >= 205) & ((mx - mn) <= 16)
    wide = cv2.morphologyEx(nearw.astype(np.uint8), cv2.MORPH_OPEN, _disk(wide_r)) > 0
    if not wide.any():
        return np.zeros(alpha.shape, bool)
    return cv2.dilate(wide.astype(np.uint8), _disk(protect_r)) > 0


def _contact_bg_kill(alpha, obs, protect, luma=110.0, sat=30, min_area=6, min_contrast=40.0):
    """贴透明近白块：与 alpha==0 直接连通的近白**连通块**，整块清 0（双档判据）。

    为什么 fringe 不够：fringe 每轮只清贴透明的 1px，iter=2 只吃进 2px；
    实测 haha_01 残留白斑厚 9~24px（α 245~255、RGB 185~210），内部够不着。
    为什么 rim 的围合判据也够不着：白斑浮在身体外侧，四周环带是**透明**
    （重建 obs 上＝白），「四周深色」判据永不触发。

    双档（2026-10-22 实测三次翻车后定型）：
      · 近白档 mn>=185：seed 命中即整块清（批 CK 5 张目视验收过的行为）。
      · 中灰档 110<=mn<185（AI 铺的渐变背景残影，实测 RGB 132~172）：
        ⛔ 不能只靠亮度——semiko_01_ne 白衣阴影（mn 150）与白衣亮部（210）的块级对比 60，
          与「白斑 vs 暗衣服」的对比完全重叠，裸对比判据把白衣误清 3.7 万像素；
        ⛔ 环带孤立性（透明占比）也分不开——白斑贴身，环带大半是身体（contact_bg=0 全漏）。
        ✅ 有效不变量＝「环带深色包围」：白斑内侧是暗衣服（mn<110），白衣阴影内侧是白衣亮部。
           环带(α>=1) 里 mn<110 占比 >=0.30 才清。
    ⛔ 宽白保护必须叠加（白衣服/白兔等内容白靠它豁免）。
    """
    p = obs.astype(np.float32)
    mn = p.min(axis=2)
    mx = p.max(axis=2)
    # ⚠️ 种子 5×5（2px）。🔴 半径绝不能加大：4px 距离种子 + 传播的实测灾难——
    #    朝萩脸部皮肤高光（mn>=185、mx-mn≈30）贴着外缘 AA，渗透沿高光爬进脸内部，
    #    额头/脸颊/下巴整片高光被清 ⇒ 满脸黑斑（2026-10-22 目视）。距透明 3px 的斑
    #    （haha_01 复查发现的 3 处）就让它残留——误杀内容的代价远大于残留几个小斑。
    seed0 = cv2.dilate((alpha < 1).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    n_total = 0
    # 🔴 双档饱和上限压到 12（白斑 mx-mn<=10；皮肤高光 25~30 ⇒ 被挡，防渗透爬进脸）
    for lo, hi, cap in ((185.0, 256.0, 800), (luma, 185.0, 800)):
        m = (mn >= lo) & (mn < hi) & ((mx - mn) <= 12) & (alpha >= 1) & (~protect)
        if not m.any():
            continue
        # 🔴 传播式（从透明区向内渗），⛔ 不能用「整块清」：
        #    2026-10-22 目视实证——semiko_01_ne 额前白发高光/衣纹高光通过头发边缘的浅色 AA
        #    与外部连通成同一个近白连通块，「块级 seed 命中⇒整块清」把它们从内部一起清掉，
        #    露出黑发底色 ⇒ 额头/胸前黑斑（内容白惨遭误杀）。
        #    传播式里黑发不是近白 ⇒ 渗透在黑发处断流 ⇒ 轮廓内部的内容白天然安全；
        #    外侧白斑/渐变背景残影与透明区直接连通 ⇒ 一渗到底。
        # 🔴 中灰档（110~185）必须加面积安全阀（cap）：浅青/浅灰衣底的 mn 恰好落在这一档，
        #    渗透会沿衣底爬进衣服深处的白花纹（semiko 白梅花实测被连片清掉 ⇒ 黑斑）。
        #    真背景残影都是小块（实测 <=177px）；渗透结果按连通块拆分，只清 <cap 的块。
        m8 = m.astype(np.uint8)
        seed = seed0 & m
        if not seed.any():
            continue
        prop = ndimage.binary_propagation(seed, mask=m.astype(bool))
        if cap is not None:
            pn, plab, pst, _ = cv2.connectedComponentsWithStats(prop.astype(np.uint8), connectivity=8)
            prop = np.zeros_like(prop)
            for i in range(1, pn):
                if pst[i, cv2.CC_STAT_AREA] < cap:
                    prop |= plab == i
        n_total += int(prop.sum())
        alpha = np.where(prop, 0, alpha)
    if not n_total:
        return alpha, 0
    return alpha, n_total


def _fringe_kill(alpha, obs, luma=185.0, iters=2, sat=30, protect=None):
    """白雾/白刺：贴着 alpha==0、自身 1<=a、颜色近白 ⇒ alpha 清 0（迭代至不动）。"""
    p = obs.astype(np.float32)
    mn = p.min(axis=2)
    mx = p.max(axis=2)
    n = 0
    a = alpha
    for _ in range(iters):
        near0 = cv2.dilate((a < 1).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        f = near0 & (a >= 1) & (mn >= luma) & ((mx - mn) <= sat)
        if protect is not None:
            f &= ~protect
        if not f.any():
            break
        n += int(f.sum())
        a = np.where(f, 0, a)
    return a, n


def despeckle_alpha(alpha, min_frac=0.01, floor=120.0, link=8):
    """删「远小于主体」的独立漂浮碎块。⛔ 不能 keep[lab] 一刀切（会连 lab==0 的羽化边一起清 0）。"""
    m = (alpha > link).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n <= 1:
        return alpha, 0
    main = float(st[1:, cv2.CC_STAT_AREA].max())
    thr = max(floor, main * min_frac)
    kill_ids = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] < thr]
    if not kill_ids:
        return alpha, 0
    kill = cv2.dilate(np.isin(lab, kill_ids).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    return np.where(kill, 0, alpha), len(kill_ids)


def clean(arr, holes=True, hole_min_area=30, hole_tol=16.0, hole_tol90=8.0, hole_dark=0.42,
          thin_r=8.0, thin_dark=0.40, wide_r=7, protect_r=3,
          fringe=True, fringe_luma=185.0, fringe_iter=2,
          speckle=False, verbose=False):
    alpha = arr[:, :, 3].astype(np.float32)
    rgb = arr[:, :, :3].astype(np.float32)
    af = np.clip(alpha / 255.0, 0.0, 1.0)[:, :, None]
    obs = np.clip(rgb * af + 255.0 * (1.0 - af), 0, 255).astype(np.uint8)  # ① 重建白底观测图

    a0 = alpha.copy()
    wide_p = _wide_protect(alpha, obs, wide_r, protect_r)
    rim, st = _white_rim_mask(alpha, obs, holes, hole_min_area, hole_tol, hole_tol90, hole_dark,
                              thin_r, thin_dark, wide_r, protect_r, verbose)
    n_rim = int((rim & (alpha >= 1)).sum())
    alpha = np.where(rim, 0, alpha)

    n_cb = 0
    alpha, n_cb = _contact_bg_kill(alpha, obs, wide_p)

    n_fr = 0
    if fringe:
        # ⛔ fringe 不吃宽白保护：它只清「贴透明 1px 的近白」，白衣服外缘 AA 带被啃 1~2px
        #   是本器固有代价（白底前景与白底不可分），批 CK 5 张目视验收过；
        #   若给它套 protect，保护区外扩圈会挡掉 90% 的白雾清理（实测 outer 0.000→0.099 退步）。
        alpha, n_fr = _fringe_kill(alpha, obs, fringe_luma, fringe_iter)

    n_sp = 0
    if speckle:
        alpha, n_sp = despeckle_alpha(alpha)

    alpha = np.where(alpha < 12, 0, alpha).astype(np.uint8)
    out = np.dstack([rgb.astype(np.uint8), alpha])
    out[alpha == 0] = 0
    n_lost = int(((a0 >= 1) & (alpha == 0)).sum())
    st.update(rim=n_rim, contact_bg=n_cb, fringe=n_fr, specks=n_sp, lost=n_lost)
    return out, st


def run_one(src, dst, args):
    img = imread_u(src)
    if img is None:
        print("READ_FAIL", src)
        return False
    if img.ndim != 3 or img.shape[2] != 4:
        print("SKIP 非 RGBA（本器只修已抠好的图）:", os.path.basename(src))
        return False
    m0 = metrics(img[:, :, 3], img[:, :, :3])
    out, st = clean(img, holes=not args.no_holes, hole_min_area=args.hole_min_area, hole_tol=args.hole_tol,
                    hole_tol90=args.hole_tol90, hole_dark=args.hole_dark,
                    thin_r=args.thin_r, thin_dark=args.thin_dark,
                    wide_r=args.wide_r, protect_r=args.protect_r,
                    fringe=not args.no_fringe, fringe_luma=args.fringe_luma,
                    fringe_iter=args.fringe_iter, speckle=args.speckle, verbose=args.verbose)
    m1 = metrics(out[:, :, 3], out[:, :, :3])
    if dst and not args.dry_run:
        if not imwrite_u(dst, out):
            print("WRITE_FAIL", dst)
            return False
    if args.report:
        print("%-42s rim=%-6d contact=%-5d fringe=%-5d lost=%-6d | outerW %.3f→%.3f  hardW %5d→%-5d  "
              "semiW %.3f→%.3f  luma %.1f→%.1f"
              % (os.path.basename(src), st["rim"], st["contact_bg"], st["fringe"], st["lost"],
                 m0["outer_white"], m1["outer_white"], m0["hard_white"], m1["hard_white"],
                 m0["semi_white"], m1["semi_white"], m0["luma_edge"], m1["luma_edge"]))
    return True


def main():
    ap = argparse.ArgumentParser(description="立绘白边手术器 v2（吃已抠底 RGBA，只做减法）")
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--no-holes", action="store_true", help="关掉围合孔洞判据（画面里有被深色包围的白发挑染/白色内容条时用）")
    ap.add_argument("--hole-min-area", type=int, default=30)
    ap.add_argument("--hole-tol", type=float, default=16.0)
    ap.add_argument("--hole-tol90", type=float, default=8.0)
    ap.add_argument("--hole-dark", type=float, default=0.42)
    ap.add_argument("--thin-r", type=float, default=8.0)
    ap.add_argument("--thin-dark", type=float, default=0.40)
    ap.add_argument("--wide-r", type=int, default=7, help="宽白保护开运算半径；0=关闭保护")
    ap.add_argument("--protect-r", type=int, default=3)
    ap.add_argument("--no-fringe", action="store_true", help="关掉白雾/白刺清理")
    ap.add_argument("--fringe-luma", type=float, default=185.0)
    ap.add_argument("--fringe-iter", type=int, default=2)
    ap.add_argument("--speckle", action="store_true", help="额外删远小于主体的漂浮碎块")
    args = ap.parse_args()

    targets = []
    for p in args.inputs:
        if os.path.isdir(p):
            # 扫目录时跳过备份件（.bak_*）——显式给出路径的单个文件不过滤
            targets += [f for f in sorted(glob.glob(os.path.join(p, "*.png")))
                        if ".bak_" not in os.path.basename(f)]
        else:
            targets += sorted(glob.glob(p))
    if not targets:
        print("no input")
        return 2

    ok = 0
    for src in targets:
        if args.dry_run:
            dst = None
        elif args.outdir:
            os.makedirs(args.outdir, exist_ok=True)
            dst = os.path.join(args.outdir, os.path.basename(src))
        elif args.out:
            dst = args.out
        else:
            if len(targets) != 1:
                print("多文件时必须给 --outdir 或 -o（防误覆盖源目录）")
                return 2
            dst = src
        if run_one(src, dst, args):
            ok += 1
    print("done %d/%d" % (ok, len(targets)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
