# -*- coding: utf-8 -*-
"""
透明底立绘就地修复 v3（不依赖外部模板）：
 B. 仅对外缘 4px 半透做 unmultiply 去灰边；内部半透不是背景混合，不除 alpha。
 R. 超均匀浅色残留清除（AI 棋盘格 / 旧稿浅灰底 / 纯白毛边）。
 D. 外部连通的浅色峡湾/通道：双向最近浅色供色壁夹持才回填，颜色加权扩散。
 E. 内部封闭小洞：穿透细深色描边，洞缘以浅色为主才填。
 C. 内部半透恢复不透明，颜色由原始实体邻域按近白背景反混合后加权扩散。
 A. 清除漂浮小碎屑与被外部包围的浅色独立块。
 F. 外缘 AA 保留，低 alpha 清零，alpha=0 处 RGB 清零。
"""
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi

INNER_DIST = 4
LOW_ALPHA = 8
HOLE_MAX_RATIO = 0.02
HOLE_MIN = 4
RIM_LIGHT_V = 160
RIM_LIGHT_FRAC = 0.6
DETACH_MAX_RATIO = 0.06
DETACH_RING = 6


def _flood_exterior(low):
    h, w = low.shape
    seen = np.zeros_like(low, bool); st = []
    for x in range(w):
        for y in (0, h-1):
            if low[y, x] and not seen[y, x]: seen[y, x] = 1; st.append((y, x))
    for y in range(h):
        for x in (0, w-1):
            if low[y, x] and not seen[y, x]: seen[y, x] = 1; st.append((y, x))
    while st:
        y, x = st.pop()
        for dy, dx in ((-1,0),(1,0),(0,-1),(0,1)):
            ny, nx = y+dy, x+dx
            if 0 <= ny < h and 0 <= nx < w and low[ny,nx] and not seen[ny,nx]:
                seen[ny,nx]=1; st.append((ny,nx))
    return seen


def _dist_from(mask, iters):
    reached = mask.copy()
    dist = np.where(mask, 0, iters+1)
    frontier = mask
    for k in range(1, iters+1):
        d = np.array(Image.fromarray(frontier.astype(np.uint8)*255)
                     .filter(ImageFilter.MaxFilter(3))) > 0
        new = d & ~reached
        dist[new] = k; reached = d; frontier = new
    return dist


def _dir_dist(mask):
    """向量化返回四方向到最近 True 的距离（无则取大值 BIG）。
    返回 L,R,U,D，形状同 mask。比逐像素 np.roll 快数十倍。"""
    BIG = 100000
    H, W = mask.shape
    xs = np.arange(W)[None, :]; ys = np.arange(H)[:, None]
    # 左：沿行正向取最近 True 的 x（填充 -1，累积取最大）
    li = np.maximum.accumulate(np.where(mask, xs, -1), axis=1)
    L = np.where(li >= 0, xs - li, BIG)
    # 右：翻转后等价于求右侧最近，累积取最小（填充 W）
    ri = np.flip(np.minimum.accumulate(np.flip(np.where(mask, xs, W), axis=1), axis=1), axis=1)
    R = np.where(ri < W, ri - xs, BIG)
    # 上
    ui = np.maximum.accumulate(np.where(mask, ys, -1), axis=0)
    U = np.where(ui >= 0, ys - ui, BIG)
    # 下
    di = np.flip(np.minimum.accumulate(np.flip(np.where(mask, ys, H), axis=0), axis=0), axis=0)
    D = np.where(di < H, di - ys, BIG)
    return L, R, U, D


def _components(mask, connectivity=4):
    h, w = mask.shape; seen = np.zeros_like(mask, bool); out = []
    ys0, xs0 = np.nonzero(mask)
    nbrs = ((-1,0),(1,0),(0,-1),(0,1)) if connectivity == 4 else \
           [(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]
    for sy, sx in zip(ys0.tolist(), xs0.tolist()):
        if seen[sy, sx]: continue
        seen[sy,sx]=1; st=[(sy,sx)]; py=[]; px=[]
        while st:
            y,x=st.pop(); py.append(y); px.append(x)
            for dy,dx in nbrs:
                ny,nx=y+dy,x+dx
                if 0<=ny<h and 0<=nx<w and mask[ny,nx] and not seen[ny,nx]:
                    seen[ny,nx]=1; st.append((ny,nx))
        out.append((np.array(py), np.array(px)))
    return out


def _diffuse_fill(known, target, src_color, maxit, weight=None, relax=6):
    """从 known 供色像素向 target 逐轮 8 邻域加权均值扩散；填后松弛平滑。
    返回 (填后颜色, 到达mask)。内部按 target 包围盒裁剪以提速。"""
    NB = [(-1,0,1.),(1,0,1.),(0,-1,1.),(0,1,1.),
          (-1,-1,.7071),(-1,1,.7071),(1,-1,.7071),(1,1,.7071)]
    Hf, Wf = known.shape
    ys_t, xs_t = np.nonzero(target)
    if ys_t.size == 0:
        return src_color.copy(), np.zeros_like(known, bool)
    reach = min(maxit, 80)
    y0 = max(int(ys_t.min())-reach, 0); y1 = min(int(ys_t.max())+reach+1, Hf)
    x0 = max(int(xs_t.min())-reach, 0); x1 = min(int(xs_t.max())+reach+1, Wf)
    known = known[y0:y1, x0:x1]; target = target[y0:y1, x0:x1]
    src_color = src_color[y0:y1, x0:x1]
    weight = np.ones(known.shape) if weight is None else weight[y0:y1, x0:x1]
    fillc = src_color.copy(); k = known.copy(); todo = target.copy()
    w = weight.copy()
    for _ in range(maxit):
        if not todo.any(): break
        acc = np.zeros_like(src_color); cnt = np.zeros(known.shape)
        for dy,dx,ww in NB:
            kv = np.roll(np.roll(k,dy,0),dx,1)
            wv = np.roll(np.roll(w,dy,0),dx,1)*ww
            cc = np.roll(np.roll(fillc,dy,0),dx,1)
            acc += cc*(kv*wv)[...,None]
            cnt += kv*wv
        grow = todo & (cnt > 1e-6)
        if not grow.any(): break
        fillc[grow] = acc[grow]/cnt[grow,None]
        k[grow] = True; w[grow] = 1.0; todo[grow] = False
    reached_c = target & k
    # 松弛：仅在已填区域内做 8 邻域均值，消波前条纹（供色像素不动）
    for _ in range(relax):
        acc = np.zeros_like(src_color); cnt = np.zeros(known.shape)
        for dy,dx,ww in NB:
            kv = np.roll(np.roll(k,dy,0),dx,1)*ww
            cc = np.roll(np.roll(fillc,dy,0),dx,1)
            acc += cc*kv[...,None]; cnt += kv
        upd = reached_c & (cnt > 1e-6)
        fillc[upd] = acc[upd]/cnt[upd,None]
    # 贴回全图
    out_color = np.zeros((Hf, Wf, src_color.shape[2]), src_color.dtype)
    out_reached = np.zeros((Hf, Wf), bool)
    out_color[y0:y1, x0:x1] = fillc
    out_reached[y0:y1, x0:x1] = reached_c
    return out_color, out_reached


def repair(img, logger=lambda *a: None, smoke_strong=False, smoke_off=False):
    if img.mode != "RGBA": img = img.convert("RGBA")
    arr = np.array(img).astype(np.float32)
    h, w = arr.shape[:2]; total = h*w
    rgb = arr[..., :3]; a = arr[..., 3]
    log = {}
    rgb0 = rgb.copy()                       # 原始颜色：内部重建供色基准
    V0 = rgb0.mean(2); SP0 = rgb0.max(2)-rgb0.min(2)

    # ---- 初始外部与距离 ----
    ext = _flood_exterior(a < LOW_ALPHA)
    # 旧稿浅灰圆盘背景（全不透明但已被镂空、与外部连通）。按连通块判定：
    # 仅吸收"与外部连通、面积够大、且不透明近灰像素全局 V 标准差极小(平坦灰盘)"
    # 的块；白衣/白衬衫有褶皱明暗、V 标准差大，不会被吞。
    gray_bg = (a >= 40) & (V0 >= 168) & (V0 <= 246) & (SP0 < 22)
    passable = (a < LOW_ALPHA) | gray_bg
    lab, nlab = ndi.label(passable, structure=np.ones((3,3)))
    ext_labels = np.unique(lab[ext])
    opg = gray_bg & (a >= 240)
    lab_flat = lab.ravel(); opg_flat = opg.ravel(); V_flat = V0.ravel()
    absorb_labels = []
    for lb in ext_labels:
        if lb == 0: continue
        idx = np.where((lab_flat == lb) & opg_flat)[0]
        if idx.size < total*0.015: continue          # 面积门槛（灰盘成片）
        vv = V_flat[idx]
        # 平坦"中性灰"盘：std 小且均值落在灰段（白衣 V>=230，被均值门挡住）
        if vv.std() < 10 and 188 <= vv.mean() <= 222:
            absorb_labels.append(lb)
    absorb = np.isin(lab, absorb_labels) & ~ext if absorb_labels else np.zeros_like(ext)
    cleared_bg = np.zeros_like(ext)  # 累计被判为背景清空的像素，后续步骤不得回填
    if absorb.any():
        a[absorb] = 0; rgb[absorb] = 0; rgb0[absorb] = 0
        V0[absorb] = 0; SP0[absorb] = 0
        ext = ext | absorb; cleared_bg |= absorb
    dist = _dist_from(ext, INNER_DIST)
    outer_band = dist <= INNER_DIST

    # ---- B. 仅对外缘半透 unmultiply（内部半透除 alpha 会洗白）----
    semi = (a > LOW_ALPHA) & (a < 245)
    an = np.clip(a/255.0, 1/255, None)
    rgb_un = np.clip(rgb0/an[...,None], 0, 255)
    rgb = np.where((semi & outer_band)[...,None], rgb_un, rgb0)

    # ---- R. 超均匀浅色残留清除（棋盘格/旧稿灰底/纯白毛边）----
    n_res = 0
    Vm, SPr = V0, SP0
    for _ in range(2):
        cleared = False
        # Tier1：高亮近白、近乎完全均匀，外环以透明或深色为主
        m1 = (a > 40) & (Vm > 205) & (SPr < 7)
        for ys, xs in _components(m1):
            area = len(ys)
            if area < 120 or area > total*0.06: continue
            mm = np.zeros((h,w), bool)
            for dy in range(-4,5):
                for dx in range(-4,5):
                    mm[np.clip(ys+dy,0,h-1), np.clip(xs+dx,0,w-1)] = True
            mm[ys,xs] = False
            if not mm.any(): continue
            ra, rV = a[mm], Vm[mm]
            ring_bg = ((ra < LOW_ALPHA) | ((ra >= LOW_ALPHA) & (rV < 95))).mean()
            if ring_bg > 0.65:
                a[ys,xs]=0; rgb[ys,xs]=0; cleared_bg[ys,xs]=True
                n_res += area; cleared=True
        # Tier2：中灰均匀块（旧稿浅灰背景/月牙残留）
        m2 = (a > 40) & (Vm >= 195) & (Vm <= 232) & (SPr < 4)
        for ys, xs in _components(m2):
            area = len(ys)
            if area < 300 or area > total*0.15: continue
            a[ys,xs]=0; rgb[ys,xs]=0; cleared_bg[ys,xs]=True
            n_res += area; cleared=True
        if not cleared: break
    log['residue'] = n_res

    # ---- 供色者：排除外缘半透与"被刷成纯白的受损像素"----
    # 受损白仅当局部实体邻域本身不是白色（皮肤/彩色衣物上的白损）；
    # 白衣/白裙边缘的白色半透 AA 属正常，不算受损，避免外扩。
    solid = a >= 245
    lb_v = np.array(Image.fromarray((V0*solid).astype(np.uint8), "L")
                    .filter(ImageFilter.BoxBlur(5))).astype(np.float32)
    lb_n = np.array(Image.fromarray((solid*255).astype(np.uint8), "L")
                    .filter(ImageFilter.BoxBlur(5))).astype(np.float32)
    local_v = np.divide(lb_v, lb_n, out=np.full_like(lb_v, 255.0),
                        where=lb_n > 1e-3)
    damaged_white = ((a >= LOW_ALPHA) & (a < 255) & (V0 > 238) & (SP0 < 10)
                     & (local_v < 222))
    donor = (a >= 128) & ~(semi & outer_band) & ~damaged_white
    fill_donor = donor & (V0 >= 115)   # 内部重建供色：含阴影肤色、排除纯黑描边/头发
    light_donor = donor & (V0 >= 150)
    _t = np.clip(a/255.0, 0.45, 1.0)[...,None]
    rgb_dc = np.clip((rgb0 - 235.0*(1-_t))/_t, 0, 255)
    w_donor = np.clip(a/255.0, 0.2, 1.0)

    # 紧邻低 alpha 区的细深色描边（2 轮），随洞一起被覆盖；受损白像素也列为可填
    lowmask = a < 128
    darkrim = np.zeros_like(lowmask); frontier = lowmask.copy()
    for _ in range(2):
        dil = np.array(Image.fromarray(frontier.astype(np.uint8)*255)
                       .filter(ImageFilter.MaxFilter(3))) > 0
        dr = dil & (a >= 128) & (V0 < 110)
        darkrim |= dr; frontier = lowmask | darkrim
    fillable = lowmask | darkrim | damaged_white
    # 局部不透明密度（15px 窗）：烟雾周围以透明为主、密度低；衣料削薄周围是密实衣料
    op200 = (a >= 200).astype(np.float32)
    dens = np.array(Image.fromarray((op200*255).astype(np.uint8), "L")
                    .filter(ImageFilter.BoxBlur(15))).astype(np.float32)/255.0
    dist_op = ndi.distance_transform_edt(~(a >= 200))
    # 烟雾/蒸汽：非近白、中 alpha、位于稀疏（低实体密度）区域、邻近无白衣；膨胀保护缝隙。
    # 白裙削薄密度高、8px 内有不透明白衣，被 near_white_op 排除；烟雾白色高光芯由 ext_semi 门处理。
    near_white_op = np.array(Image.fromarray(
        (((a >= 230) & (V0 > 230) & (SP0 < 18)).astype(np.uint8)*255), "L")
        .filter(ImageFilter.MaxFilter(17))) > 0
    if smoke_off:
        # 确认无烟雾的白衣立绘：完全关闭烟雾保护，等同首版（最大化补回白衣削薄）
        smoke = np.zeros_like(a, dtype=bool); _smoke_k = 13
    elif smoke_strong:
        # 吸烟立绘（无白衣）：把烟雾的白色高光芯也纳入保护、加大保护半径
        smoke = (a >= 40) & (a <= 205) & (dens < 0.30) & ~near_white_op
        _smoke_k = 29
    else:
        smoke = ((a >= 40) & (a <= 205) & ~((V0 > 232) & (SP0 < 16))
                 & (dens < 0.30) & ~near_white_op)
        _smoke_k = 13
    smoke_prot = np.array(Image.fromarray(smoke.astype(np.uint8)*255)
                          .filter(ImageFilter.MaxFilter(_smoke_k))) > 0
    solid_near = dist_op <= 10
    ext_hole = ((a < 48) | darkrim) & ~smoke_prot
    # 近白外部半透、紧贴实体：白衣/白裙被削薄的边缘，补实；强烟雾保护下烟雾白芯不补
    ext_semi = ((a >= 48) & (a < 128) & solid_near & (V0 > 232) & (SP0 < 16)
                & (~smoke_prot if smoke_strong else True))
    ext_target = ext_hole | ext_semi | damaged_white

    # ---- D. 外部连通浅色峡湾/通道：双向夹持壁（宽度受限）才回填 ----
    # 夹持壁必须"亮且低彩度"（白衣/灰裙等中性衣料），高彩度暖棕发丝不作壁，
    # 从源头避免深色发丝间隙被填成橙条；衣料旁即便有深色外套也不受影响。
    d_wall = fill_donor & (V0 >= 150) & (SP0 < 30)
    n_fjord = 0
    candidate = _flood_exterior(fillable)
    FAR = 120
    H, W = a.shape
    CHAN_W = 110   # 对向夹持壁最大间距（通道宽度），防止开阔外部缺口被外溢填充
    Ld, Rd, Ud, Dd = _dir_dist(d_wall)
    Lh, Rh = Ld <= FAR, Rd <= FAR
    Uh, Dh = Ud <= FAR, Dd <= FAR
    # 对向 FAR 内都有低彩度亮壁：只可能是两片衣料/皮肤之间的缺口
    # （纯外部背景某一侧无实体；暖棕发丝已被 sp 门排除），直接夹持即填。
    bounded = (Lh & Rh & ((Ld+Rd) <= CHAN_W)) | (Uh & Dh & ((Ud+Dd) <= CHAN_W))
    elig_channel = candidate & bounded & ext_target & ~cleared_bg
    # 形态学闭运算桥接个别行/列夹持距离波动造成的细条纹空缺
    if elig_channel.any():
        ec = Image.fromarray(elig_channel.astype(np.uint8)*255)
        ec = ec.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
        elig_channel = (np.array(ec) > 0) & candidate & ext_target & ~cleared_bg
    if elig_channel.any():
        fillc, reached = _diffuse_fill(d_wall, elig_channel, rgb_dc,
                                       FAR+30, w_donor)
        rgb[reached] = fillc[reached]; a[reached] = 255
        n_fjord = int(reached.sum())
    log['fjord'] = n_fjord

    # ---- D2. 咬入浅色衣料/皮肤、一端通到轮廓外的缺口：小半径 3/4 向局部包围 ----
    # 平滑轮廓外缘只在 1 个方向有实体，不满足 3/4；暖棕高彩度发丝不作壁。
    ww = fill_donor & (V0 >= 170) & (SP0 < 42)
    R2 = 24
    wL, wR, wU, wD = _dir_dist(ww)
    hitcnt = ((wL <= R2).astype(np.int32) + (wR <= R2).astype(np.int32)
              + (wU <= R2).astype(np.int32) + (wD <= R2).astype(np.int32))
    elig2 = candidate & ext_target & (hitcnt >= 3) & ~cleared_bg
    n2 = 0
    if elig2.any():
        fillc, reached = _diffuse_fill(ww, elig2, rgb_dc, R2*2+8, w_donor)
        rgb[reached] = fillc[reached]; a[reached] = 255
        n2 = int(reached.sum())
    log['fjord'] = n_fjord + n2

    # ---- E. 内部封闭小洞（穿透深色描边，洞缘以浅色为主）----
    enclosed = fillable & ~_flood_exterior(fillable) & ~cleared_bg
    n_hole = 0
    for (ys, xs) in _components(enclosed):
        area = len(ys)
        if area < HOLE_MIN or area > total*HOLE_MAX_RATIO: continue
        comp = np.zeros_like(enclosed); comp[ys,xs] = True
        rim = np.array(Image.fromarray(comp.astype(np.uint8)*255)
                       .filter(ImageFilter.MaxFilter(11))) > 0
        rim_solid = rim & (a >= 128)
        if not rim_solid.any(): continue
        if (V0[rim_solid] > RIM_LIGHT_V).mean() < RIM_LIGHT_FRAC: continue
        y0,y1 = max(ys.min()-14,0), min(ys.max()+15,h)
        x0,x1 = max(xs.min()-14,0), min(xs.max()+15,w)
        sub_known = fill_donor[y0:y1,x0:x1]  # 含阴影肤色、排除纯黑描边
        sub_src = rgb_dc[y0:y1,x0:x1]
        sub_w = w_donor[y0:y1,x0:x1]
        sub_t = np.zeros_like(sub_known)
        sub_t[np.clip(ys-y0,0,y1-y0-1), np.clip(xs-x0,0,x1-x0-1)] = True
        fillc, reached = _diffuse_fill(sub_known, sub_t, sub_src, 220, sub_w)
        rr = np.zeros_like(enclosed); rr[y0:y1,x0:x1] = reached
        rgb[rr] = fillc[reached]; a[rr] = 255
        n_hole += int(reached.sum())
    log['hole'] = n_hole

    # ---- C. 内部受损半透/白损恢复不透明，颜色由实体邻域扩散 ----
    inner_semi = ((semi | damaged_white) & ~outer_band & (a < 255) & ~cleared_bg)
    if inner_semi.any():
        fillc, reached = _diffuse_fill(fill_donor, inner_semi, rgb_dc, 48, w_donor)
        got = inner_semi & reached
        rgb[got] = fillc[got]; a[got] = 255
        miss = inner_semi & ~reached  # 扩散未达：用反混合色补实
        rgb[miss] = rgb_dc[miss]; a[miss] = 255
    log['inner_semi'] = int(inner_semi.sum())

    # ---- A. 清除漂浮小碎屑与被外部包围的浅色独立块 ----
    n_det = 0
    comps = _components(a > 40)
    comps.sort(key=lambda c: len(c[0]), reverse=True)
    for idx, (ys, xs) in enumerate(comps):
        if idx == 0: continue
        area = len(ys)
        if area > total*DETACH_MAX_RATIO or area < 2: continue
        col = rgb[ys, xs]
        V = col.mean(1); spread = col.max(1)-col.min(1)
        if area < 60:  # 脱离主体的小碎屑
            a[ys,xs] = 0; rgb[ys,xs] = 0; n_det += area; continue
        mm = np.zeros((h,w), bool)
        for dy in range(-DETACH_RING, DETACH_RING+1, 2):
            for dx in range(-DETACH_RING, DETACH_RING+1, 2):
                mm[np.clip(ys+dy,0,h-1), np.clip(xs+dx,0,w-1)] = True
        mm[ys,xs] = False
        around_ext = (a[mm] < LOW_ALPHA).mean() if mm.any() else 0
        if (V.mean() > 170 and spread.mean() < 42 and around_ext > 0.60):
            a[ys,xs] = 0; rgb[ys,xs] = 0; n_det += area
    log['detached'] = n_det

    # ---- F. 收尾：最终外部重算，内部残余半透补实，低 alpha 清零 ----
    ext_f = _flood_exterior(a < LOW_ALPHA)
    dist_f = _dist_from(ext_f, INNER_DIST)
    rem_semi = (a > LOW_ALPHA) & (a < 245) & (dist_f > INNER_DIST)
    a[rem_semi] = 255
    log['inner_semi'] += int(rem_semi.sum())
    zero = (a < LOW_ALPHA)
    a[zero] = 0; rgb[zero] = 0
    arr[...,:3] = rgb; arr[...,3] = a
    return Image.fromarray(arr.astype(np.uint8), "RGBA"), log
