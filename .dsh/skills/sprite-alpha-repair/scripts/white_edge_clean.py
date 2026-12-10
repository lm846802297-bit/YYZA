# -*- coding: utf-8 -*-
"""立绘「白边」清除器 —— 专治白底抠底后遗症（半透明雾 + 不透明白条/白缝）。

为什么需要本器：`sprite-alpha-repair` 原版「边缘去污」只改 `1<=alpha<=250` 的过渡带 RGB，
而白底抠底还有另一种病——**alpha=255 的亮条**：
  · 轮廓外一圈厚 2~8px 的白带（发梢、衣褶外沿）
  · 发丝之间 / 臂腿之间「被围住但没抠掉」的背景白缝（= 封闭白洞的白色版）
这些像素 alpha=255，落在「过渡带」判据之外，旧方法一个都碰不到 ⇒ 深色底上一圈白边。
实测 `spr_nohu_asahagi_01.png`：不透明白 1533px，其中半透明近白占比 12.1%、边缘亮线 12.8%。

两段式：
  ① 反白解混（unpremultiply）—— **默认只做这一步**，纯改色、不动形状，安全
  ② 剥白硬条（`--strip` 显式开启，见 _rim_mask 四道闸）—— ⚠️ 实测会留下 1px 白描边，
     厚白条修不净；只在"白条很淡/很小"时值得试。注意：：对「比内层明显更亮」的半透明像素做 F=(C-(1-a)*255)/a。
     数学上把「白背景混入」那部分在预乘空间扣掉 ⇒ 白底合成结果不变、深底不再发白。
     ⛔ 只对亮于内层 +20 的像素做，否则会把本来干净的边压暗成黑边。
   ⛔ **不要指望本器修厚白条**（2026-10-22 实测：剥完留白圈，连外环重建会变黑斑；
     自动重抠 GrabCut 更差，主人判定「更差了」）—— 见 SKILL.md 0n / 0r。

⛔ 铁律修订（2026-10-22）：原「alpha>=250 一个不动」→ 改为「alpha>=250 的**非亮**像素一个不动」。
   亮白硬条必须允许剥离，否则这类白边永远修不掉；每次剥离量必须记账（--report 打印 rim px）。

用法：
  python white_edge_clean.py <in.png> --outdir <dir> --report     # 批量输出到目录并打对账行
  python white_edge_clean.py <in.png> <out.png>                   # 单图原地（先自己备份！）
  python white_edge_clean.py "<dir>/*.png" --outdir <dir> --report
参数：
  --luma 170       「亮白」亮度门槛（Mean RGB）；纯白 255、典型残留 190~240、深色抗锯齿<150
  --sat 45         「亮白」饱和宽上限 (max-min)；白色残留低饱和，彩色高光会被挡住
  --wide-r 7       宽白保护开运算半径：白和服/白兔等「内容白」的保护门槛（越大越保守）
  --protect-r 3    宽白保护圈外扩半径
  --min-contrast 45 与「本地非白实心」的最小亮度差（低于此不算污染）
  --thin-r 10      围合白缝允许的最大半宽（px）
  --dark-ring .35  围合白缝要求的 9x9 深色占比下限
  --dark-cap 120   本地非白实心的亮度上限：⛔ 只在「贴深色主体」处动手（浅色画面上白边本就看不出）
  --min-area 30    白边连通块最小面积（防把小高光当白边剥）
  --min-white-luma 195 白边连通块自身平均亮度下限
  --min-contact .35 白边连通块边界贴深色的最小占比
  --strip          ⚠️ 额外剥不透明白条（默认关：会留白描边，厚白条修不净）
  --no-unpremul    只剥白硬条，不做反白解混
"""
import os
import sys
import glob
import argparse

import cv2
import numpy as np
from scipy import ndimage

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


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
    """白边量化：供修前/修后对账（1:1 像素级）。"""
    a16 = a.astype(np.int16)
    r = rgb.astype(np.int16)
    mn = r.min(axis=2)
    mx = r.max(axis=2)
    whitish = (mn >= 185) & ((mx - mn) <= 30)
    semi = (a16 >= 1) & (a16 <= 249)
    k3 = np.ones((3, 3), np.uint8)
    near_trans = cv2.dilate((a16 == 0).astype(np.uint8), k3) > 0
    near_zero = cv2.dilate(((a16 >= 1) & (a16 <= 249)).astype(np.uint8), k3) > 0
    outer = semi & near_trans
    return dict(
        semi_white=float(whitish[semi].mean()) if semi.any() else 0.0,
        outer_white=float(whitish[outer].mean()) if outer.any() else 0.0,
        hard_white=int(((a16 >= 250) & near_zero & whitish).sum()),
        opaque=int((a16 >= 250).sum()),
        luma_edge=float(r[semi].mean()) if semi.any() else 0.0,
    )


def _rim_mask(a, luma, bright, wide_r=7, protect_r=3, min_contrast=45, thin_r=10, dark_ring=0.35,
              dark_cap=120, min_area=30, min_white_luma=195, min_contact=0.35):
    """不透明白边候选。四道闸一起用，缺一误伤：

    ① 宽白保护：`开运算(disk wide_r)` 只留「宽白」⇒ 白和服/白兔等**内容白**；
       再外扩 protect_r 护住它们自己的轮廓（⛔ 否则白衣服边缘被啃一圈）。
    ② 背景侧两条通路（满足其一）：
       a) 连通背景——在亮白掩膜里，从「贴着 alpha==0」的种子做形态学重建（轮廓外的白带）；
       b) 围合细白——`dt<=thin_r` 且 9x9 深色占比>=dark_ring（发丝间/臂腿间被围住的背景白缝）。
          ⚠️ 旧 `fillholes` 只抓 min>238 的纯白，抓不到 190~236 的灰白条，故需本支路。
    ③ 亮度对比：像素比「本地非白实心」亮 min_contrast 以上才算污染
       （白衣服的内核也是白的，对比不足 ⇒ 自动出局）。
    ④ 只在 alpha>=250 上判定：半透明带交给 ② 的反白解混，不在这里删形。
    """
    wide = cv2.morphologyEx(bright.astype(np.uint8), cv2.MORPH_OPEN, _disk(wide_r)) > 0
    protect = cv2.dilate(wide.astype(np.uint8), _disk(protect_r)) > 0

    seed = (cv2.dilate((a == 0).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) & bright
    bgconn = ndimage.binary_propagation(seed, mask=bright) if seed.any() else np.zeros_like(bright)

    dark = ((a >= 250) & (luma < 110)).astype(np.float32)
    dr = cv2.filter2D(dark, -1, np.ones((9, 9), np.float32)) / 81.0
    dt = cv2.distanceTransform(bright.astype(np.uint8), cv2.DIST_L2, 5)
    enclosed_thin = (dt <= thin_r) & (dr >= dark_ring)

    core = ((a >= 250) & ~bright).astype(np.float32)
    k = np.ones((15, 15), np.float32)
    num = cv2.filter2D((luma * core).astype(np.float32), -1, k, borderType=cv2.BORDER_REPLICATE)
    den = cv2.filter2D(core, -1, k, borderType=cv2.BORDER_REPLICATE)
    core_luma = np.where(den >= 8, num / np.maximum(den, 1e-6), 255.0)   # 无参考 ⇒ 判不动（保守）

    m = (bright & (bgconn | enclosed_thin) & (~protect)
         & (core_luma <= np.minimum(luma - min_contrast, dark_cap)))

    # ⑤ 连通块级复核（逐块过三关）：面积 / 自身亮度 / 边界贴深色占比
    #    这一步专杀「白高光小点」——忙碌画面上满地都是几十 px 的浅色高光，
    #    逐像素判据会把它们一起剥掉（实测 naganase_01 逐像素 4522px → 逐块仅 430px）。
    m8 = m.astype(np.uint8)
    n_lab, lab, st, _ = cv2.connectedComponentsWithStats(m8, connectivity=8)
    keep = np.zeros(n_lab, bool)
    if n_lab > 1:
        bnd = m8.astype(bool) & (cv2.erode(m8, np.ones((3, 3), np.uint8)) == 0)
        dil_dark = cv2.dilate(dark.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        for i in range(1, n_lab):
            if st[i, cv2.CC_STAT_AREA] < min_area:
                continue
            sel = lab == i
            if luma[sel].mean() < min_white_luma:
                continue
            b = sel & bnd
            nb = int(b.sum())
            if nb and float((b & dil_dark).sum()) / nb < min_contact:
                continue
            keep[i] = True
    m = keep[lab] if keep.any() else np.zeros_like(m)

    return m.astype(bool), dict(opaque_white=int(bright.sum()), wide_white=int(wide.sum()),
                                rim_bg=int((m & bgconn).sum()), rim_enclosed=int((m & ~bgconn).sum()))


def clean(arr, luma_t=170, sat=45, wide_r=7, protect_r=3, min_contrast=45,
          thin_r=10, dark_ring=0.35, dark_cap=120, min_area=30, min_white_luma=195,
          min_contact=0.35, unpremul=True, strip=False):
    a = arr[:, :, 3].astype(np.int16)
    rgb = arr[:, :, :3].astype(np.int16)
    luma = rgb.mean(axis=2)
    mn = rgb.min(axis=2)
    mx = rgb.max(axis=2)
    bright = (a >= 250) & (luma >= luma_t) & ((mx - mn) <= sat)

    if strip:
        rim, extra = _rim_mask(a, luma, bright, wide_r, protect_r, min_contrast, thin_r,
                               dark_ring, dark_cap, min_area, min_white_luma, min_contact)
    else:
        rim, extra = np.zeros(a.shape, bool), dict(opaque_white=int(bright.sum()),
                                                   wide_white=0, rim_bg=0, rim_enclosed=0)
    stats = dict(rim=int(rim.sum()), **extra)

    out_a = a.copy()
    out_rgb = rgb.copy()
    if stats["rim"]:
        out_a[rim] = 0

    if unpremul:
        core = ((a >= 250) & ~bright).astype(np.float32)
        k = np.ones((15, 15), np.float32)
        num = cv2.filter2D((luma * core).astype(np.float32), -1, k, borderType=cv2.BORDER_REPLICATE)
        den = cv2.filter2D(core, -1, k, borderType=cv2.BORDER_REPLICATE)
        core_luma = np.where(den >= 8, num / np.maximum(den, 1e-6), 255.0)
        semi = (out_a >= 1) & (out_a <= 254)
        target = semi & (luma >= core_luma + 20)
        af = np.clip(out_a / 255.0, 0.02, 1.0)[:, :, None]
        F = np.clip((rgb.astype(np.float32) - (1.0 - af) * 255.0) / af, 0, 255)
        out_rgb = out_rgb.astype(np.float32)
        out_rgb[target] = F[target]
        out_rgb = np.clip(out_rgb, 0, 255).astype(np.int16)
        stats["unpremul"] = int(target.sum())

    out_a = np.where(out_a < 12, 0, out_a)
    return np.dstack([out_rgb.astype(np.uint8), out_a.astype(np.uint8)]), stats


def run_one(src, dst, args):
    img = imread_u(src)
    if img is None:
        print("READ_FAIL", src)
        return False
    if img.ndim != 3 or img.shape[2] != 4:
        print("SKIP 非 RGBA（本器只修已抠好的图）:", os.path.basename(src))
        return False
    m0 = metrics(img[:, :, 3], img[:, :, :3])
    out, st = clean(img, luma_t=args.luma, sat=args.sat, wide_r=args.wide_r,
                    protect_r=args.protect_r, min_contrast=args.min_contrast,
                    thin_r=args.thin_r, dark_ring=args.dark_ring, dark_cap=args.dark_cap,
                    min_area=args.min_area, min_white_luma=args.min_white_luma,
                    min_contact=args.min_contact, unpremul=not args.no_unpremul,
                    strip=args.strip)
    m1 = metrics(out[:, :, 3], out[:, :, :3])
    if not imwrite_u(dst, out):
        print("WRITE_FAIL", dst)
        return False
    if args.report:
        print("%-40s rim=%-5d(bg %d/围合 %d) unpremul=%-5d semiW %.3f→%.3f outerW %.3f→%.3f hardW %d→%d luma %.1f→%.1f"
              % (os.path.basename(src), st["rim"], st["rim_bg"], st["rim_enclosed"],
                 st.get("unpremul", 0), m0["semi_white"], m1["semi_white"],
                 m0["outer_white"], m1["outer_white"], m0["hard_white"], m1["hard_white"],
                 m0["luma_edge"], m1["luma_edge"]))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--luma", type=int, default=170)
    ap.add_argument("--sat", type=int, default=45)
    ap.add_argument("--wide-r", type=int, default=7)
    ap.add_argument("--protect-r", type=int, default=3)
    ap.add_argument("--min-contrast", type=int, default=45)
    ap.add_argument("--thin-r", type=float, default=10.0)
    ap.add_argument("--dark-ring", type=float, default=0.35)
    ap.add_argument("--dark-cap", type=int, default=120, help="本地非白实心的亮度上限：只处理贴深色主体的白边")
    ap.add_argument("--min-area", type=int, default=30, help="白边连通块最小面积（防剥小高光）")
    ap.add_argument("--min-white-luma", type=int, default=195, help="白边连通块自身平均亮度下限")
    ap.add_argument("--min-contact", type=float, default=0.35, help="白边连通块边界贴深色的最小占比")
    ap.add_argument("--no-unpremul", action="store_true")
    ap.add_argument("--strip", action="store_true",
                    help="⚠️ 额外剥掉不透明白条（会留 1px 白描边，默认关；见 SKILL.md 0n）")
    args = ap.parse_args()

    targets = []
    for p in args.inputs:
        if os.path.isdir(p):
            targets += sorted(glob.glob(os.path.join(p, "*.png")))
        else:
            targets += sorted(glob.glob(p))
    if not targets:
        print("no input")
        return 2

    ok = 0
    for src in targets:
        if args.outdir:
            os.makedirs(args.outdir, exist_ok=True)
            dst = os.path.join(args.outdir, os.path.basename(src))
        else:
            if len(targets) != 1:
                print("多文件时必须给 --outdir（防误覆盖源目录）")
                return 2
            dst = src
        if run_one(src, dst, args):
            ok += 1
    print("done %d/%d" % (ok, len(targets)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
