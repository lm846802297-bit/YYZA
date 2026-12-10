"""混族型白边修复器（skill §三·E⁗）—— 2026-10-25 夕颜新版全身 8 张定型的 v15

用法：
    python fix_mixed_family.py <目标目录或 glob> [--write --outdir OUT] [--mark] [--rounds 2]
默认 dry-run（只打印读数 + 打印深底合成图到 _m15_*），--write --outdir 才落盘。

⚠️ 源目录由 --src 指定（默认留空＝必须显式给，避免误把用户目录写死）。
   原始 __main__ 里的 SRCDIR 常量已被改为 argparse 参数。

原版头注释（保留原始语境）：
夕颜_表情差分_新版全身 白边修复 v15（最终）
两族并存，必须按序处理：
  族①「过渡带白底混色」：alpha 255 但 RGB = a·F+(1−a)·255 ⇒ 深底一圈中性灰白描边
  族②「封闭空洞白残块」：发丝间镂空处被误判为前景，保留 alpha=255 纯白块
顺序（v14 实测反例：先清空洞再压边 ⇒ 新暴露的边缘没被压 ⇒ hardW 反升）：
  1) propagate luma（core 外推内芯色）
  2) loop 2 轮:
       a) 空洞清除（纯白 + 被前景包围 + 块内平坦）
       b) 重算距离 ⇒ 贴边压亮 + alpha 反解
       c) 孤立小白簇清除
"""
import numpy as np, cv2, glob, os, argparse
from scipy import ndimage

SRCDIR = ''  # 由 --src 注入
LUM = lambda c: 0.114*c[..., 0] + 0.587*c[..., 1] + 0.299*c[..., 2]

def propagate_luma(luma, solid, core):
    known = core.copy(); val = np.zeros_like(luma); val[known] = luma[known]
    k = np.ones((3, 3), np.float32)
    for _ in range(60):
        kn = known.astype(np.float32)
        num = cv2.filter2D(val*kn, -1, k, borderType=cv2.BORDER_REPLICATE)
        den = cv2.filter2D(kn, -1, k, borderType=cv2.BORDER_REPLICATE)
        new = solid & (~known) & (den > 0.5)
        if not new.any(): break
        val[new] = num[new]/den[new]; known |= new
    return val, known

def clear_holes(out, AMIN=120, AMAX=2500, MN=230, CH=28, RING_T=0.15, LSTD=8.0):
    a = out[:, :, 3].astype(np.float32); b = out[:, :, :3].astype(np.float32)
    l = LUM(b); mn = b.min(axis=2); ch = b.max(axis=2)-mn
    wht = (a >= 250) & (mn >= MN) & (ch <= CH)
    n, lab, st, _ = cv2.connectedComponentsWithStats(wht.astype(np.uint8), 8)
    tot = 0; boxes = []
    for i in range(1, n):
        ar = int(st[i, 4])
        if ar < AMIN or ar > AMAX: continue
        mm = lab == i
        ring = ndimage.binary_dilation(mm, np.ones((5, 5), bool)) & ~mm
        if ring.sum() == 0 or (a[ring] <= 0).mean() > RING_T: continue
        if l[mm].std() > LSTD: continue
        out[mm, 3] = 0; out[mm, :3] = 0; tot += ar
        boxes.append((int(st[i, 0]), int(st[i, 1]), int(st[i, 2]), int(st[i, 3])))
    return tot, boxes

def edge_pass(out, tgt, DMAX=3.5, DLOW=22, TMAX=135, CHMAX=34, FLOOR=0.45, STD=0.40):
    a = out[:, :, 3].astype(np.float32); bgr = out[:, :, :3].astype(np.float32)
    luma = LUM(bgr); ch = bgr.max(axis=2)-bgr.min(axis=2)
    d = ndimage.distance_transform_edt(a > 0)
    solid = a >= 200
    known = ndimage.binary_dilation(tgt > 0, np.ones((3, 3), bool)) | solid
    edge = (a > 0) & (d <= DMAX)
    cand = edge & (tgt > 3) & (tgt < TMAX) & (luma > tgt + DLOW) & (ch <= CHMAX)
    yy, xx = np.nonzero(cand)
    if len(yy) == 0: return 0, 0
    C = bgr[yy, xx]; L = luma[yy, xx]; T = tgt[yy, xx]; av = a[yy, xx]
    F = np.clip(C*(T/np.maximum(L, 1.0))[:, None], 0, 255)
    den = F-255.0; safe = np.abs(den) > 6.0
    ratio = np.where(safe, (C-255.0)/np.where(safe, den, 1.0), 1.0)
    at = np.median(ratio, axis=1); std = ratio.std(axis=1)
    ok = safe.any(axis=1) & (std < STD) & (at > 0)
    at = np.clip(np.where(ok, at, 1.0), 0, 1.0)
    out[yy, xx, :3] = F.astype(np.uint8)
    anew = np.clip(at*255.0, FLOOR*av, av)
    out[yy[ok], xx[ok], 3] = anew[ok].astype(np.uint8)
    out[a <= 0, :3] = 0
    return int(cand.sum()), int(ok.sum())

def clear_isolated(out, AMAX=24, DMAX=2.5, LMIN=150, RING_T=0.40):
    a = out[:, :, 3].astype(np.float32); l = LUM(out[:, :, :3].astype(np.float32))
    d = ndimage.distance_transform_edt(a > 0)
    wh = (a > 0) & (d <= DMAX) & (l >= LMIN)
    n, lab, st, _ = cv2.connectedComponentsWithStats(wh.astype(np.uint8), 8)
    tr = (a <= 0).astype(np.float32); tot = 0
    for i in range(1, n):
        if st[i, 4] > AMAX: continue
        mm = lab == i
        ring = ndimage.binary_dilation(mm, np.ones((3, 3), bool)) & ~mm
        if ring.sum() == 0 or tr[ring].mean() < RING_T: continue
        out[mm, 3] = 0; out[mm, :3] = 0; tot += int(st[i, 4])
    return tot

def process(path, ROUNDS=2):
    arr = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)
    out = arr.copy()
    log = dict(hole=0, edge=0, iso=0, boxes=[])
    for r in range(ROUNDS):
        a = out[:, :, 3].astype(np.float32); b = out[:, :, :3].astype(np.float32)
        luma = LUM(b)
        d0 = ndimage.distance_transform_edt(a > 0)
        solid = a >= 200; core = (a >= 250) & (d0 >= 4.0)
        tgt, _ = propagate_luma(luma, solid, core)
        nh, boxes = clear_holes(out)
        log['hole'] += nh
        if r == 0: log['boxes'] = boxes
        ne, nk = edge_pass(out, tgt)
        log['edge'] += ne
        log['iso'] += clear_isolated(out)
    return out, log

def metrics(arr):
    bgr = arr[:, :, :3].astype(np.float32); a = arr[:, :, 3].astype(np.float32)
    luma = LUM(bgr); mn = bgr.min(axis=2); ch = bgr.max(axis=2)-mn
    trans = a <= 0; near = ndimage.binary_dilation(trans, np.ones((3, 3), bool))
    hw = int(((a >= 250) & near & (mn >= 185) & (ch <= 30)).sum())
    d = ndimage.distance_transform_edt(~trans)
    e1 = (a >= 250) & (d <= 1.5)
    num = ndimage.uniform_filter(np.where(a >= 250, luma, 0), 15)
    den = ndimage.uniform_filter((a >= 250).astype(np.float32), 15)
    ref = np.where(den > .35, num/np.maximum(den, 1e-6), luma); diff = luma-ref
    return dict(hw=hw, d35=int((e1 & (diff > 35)).sum()))

def deep(arr):
    a = arr[:, :, 3:4].astype(np.float32)/255.0
    bg = np.array([26, 20, 18], np.float32)
    comp = arr[:, :, :3].astype(np.float32)*a + bg*(1-a)
    L = LUM(comp); aa = arr[:, :, 3].astype(np.float32)
    d = ndimage.distance_transform_edt(aa > 0)
    e = (aa > 0) & (d <= 2.0); inner = (aa >= 250) & (d >= 6) & (d <= 12)
    return float(np.median(L[e])), float(np.median(L[inner]))

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default=None); ap.add_argument('--write', action='store_true')
    ap.add_argument('--outdir', default=None); ap.add_argument('--mark', action='store_true')
    ap.add_argument('--rounds', type=int, default=2)
    ap.add_argument('--src', default=None, help='目标目录或 glob；默认取位置参数')
    ap.add_argument('target', nargs='?', default=None)
    args = ap.parse_args()
    src = args.src or args.target
    if not src:
        ap.error('必须给 --src 或位置参数（目标目录 / glob）')
    files = sorted(glob.glob(os.path.join(src, '*.png'))) if os.path.isdir(src) else sorted(glob.glob(src))
    for p in files:
        nm = os.path.basename(p)
        if args.only and args.only not in nm: continue
        out, lg = process(p, ROUNDS=args.rounds)
        o = np.asarray(cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED))
        m0, m1 = metrics(o), metrics(out)
        e0, i0 = deep(o); e1, i1 = deep(out)
        print("%-16s 空洞%4d 贴边压%5d 孤清%4d | hardW %3d->%3d Δ35 %4d->%3d | 深底贴边 %5.1f->%5.1f 差 %+5.1f->%+5.1f" % (
            nm[:16], lg['hole'], lg['edge'], lg['iso'], m0['hw'], m1['hw'],
            m0['d35'], m1['d35'], e0, e1, e0-i0, e1-i1))
        if args.mark:
            bg = np.array([26, 20, 18], np.float32); al = out[:, :, 3:4]/255.0
            vis = (out[:, :, :3]*al + bg*(1-al)).clip(0, 255).astype(np.uint8)
            cv2.imencode('.png', vis)[1].tofile(os.path.join(os.path.dirname(__file__), '_m15_' + nm))
        if args.write and args.outdir:
            os.makedirs(args.outdir, exist_ok=True)
            cv2.imencode('.png', out)[1].tofile(os.path.join(args.outdir, nm))
