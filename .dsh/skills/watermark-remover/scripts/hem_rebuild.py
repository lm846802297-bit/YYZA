"""hem_rebuild.py — 衣缘/裙缘"水印咬边"通用重建工具

用途
----
批量去水印时，若水印字形恰好压在半透明衣缘（裙摆 / 袖口 / 裤腿 / 领口）上，
主流程会把"字形自身的 alpha"与"衣缘抗锯齿 alpha"混判，于是该段衣缘被咬出缺口
（alpha 被清零）并伴随 inpaint 的偏亮残留。逐像素修补救不了——字形 alpha 与衣缘
alpha 互相重叠、无法分离。

本工具的做法（与 fix_nisha05.py 同源，已实测验证）：
  1. 缺陷掩膜 dm = (src_alpha - dst_alpha > 8) | (dst_gray - src_gray > 25)：
     定 bbox、定朝向（PCA 长轴 + 质心）。
  2. 干净行判据（两分支并存，各补对方盲区）：
       a) dst 裙缘相对 src 的内移量 <= --edge_tol —— 与衣料颜色、水印亮度都无关，
          浅裙深裙通用。盲区：测绘窗口内若有比裙缘更靠右的不透明物体，src/dst
          最右像素都落在该物体上，内移量恒为 0（bottom 朝向实测：缺陷带内 dst
          每行少 23 个像素，但最右 x 恒为 1399）。
       b) 缺陷 bbox 纵向范围内的行，若存在 灰度>--gray-thr 且 alpha>--alpha-thr
          的像素则判污染。盲区：衣料内部的角色亮内容（皮肤、高光）会被误判，
          right 朝向实测 y=951..968 被误判，污染段上界被错误扩大、裙缘退到
          5px 偏差。**故严格限定在 bbox 内**：水印笔画必然落在 bbox 内，
          bbox 外的亮像素一律视为角色内容。
     也不用 src/dst 逐像素差异判干净行：主流程在裙缘抗锯齿带的正常清理实测每行
     2~7 个 alpha 像素，低阈值 dm 会把整条裙缘误判为污染、吃光缺陷下方的干净行
     （实测案例 dm 判 y=1258..1399 全脏，底部只剩 1 条干净行，无法分段拟合）。
     两分支都给不出足够干净行（污染段两侧任一不足 3 条）时退回 dm 判据兜底。
  3. 自动判定缺陷落在哪条衣缘（right / left / top / bottom），经仿射归一化
     把该边缘映射到"最大 x 侧（右缘）"——核心算法只写一份，四种朝向复用同一套。
  4. 只取"无缺陷像素"的扫描线测绘边缘曲线 x_edge(y)，按缺陷段上下分段线性拟合，
     从而得到污染段内每一条扫描线的真实边缘位置。
  5. alpha 与 BGR 用**同一套位移量**从最近的两条干净行按位移平移采样并加权混合，
     裙布真实纹理与色调直接来自原图 → 不会出现字影、色块、黑边。
  6. 修改范围严格限制在缺陷盒内，其余像素一个不动（可核验）。

CLI
----
  python hem_rebuild.py --src SRC.png --dst DST.png [--out OUT.png]
                        [--edge auto|right|left|top|bottom]
                        [--bbox X0,Y0,X1,Y1] [--pad-box N] [--alpha-anchor 250]
                        [--gray-thr 75] [--alpha-thr 150]
                        [--bg-zero 40] [--hot-delta 23]
                        [--defect-alpha 8] [--defect-gray 25] [--edge-tol 2]
                        [--check CK.png] [--cmp CMP.png] [--dry-run] [--quiet]

已验证默认参数（久保日纱_05 裙摆，2026-09-13）：
  alpha 锚点 >= 250（用 128 会让拟合线整体偏右 1px，裙摆短一截）；
  背景清零 < 40（PNG 非预乘，残留亮 BGR 会在半透明区透出形成黑边）；
  偏亮兜底 = 衣料中位灰度 + 2*hot_delta（相对判据，浅裙深裙通用）；
  裙缘内移容差 2px（合成咬边 14px、真实水印 3~13px，2px 容差足够分离）。

已知局限：衣缘若相对图像边框呈明显斜向（>~30°），归一化框架按轴对齐处理会引入
误差，且 --edge auto 可能误判朝向——此时请用 --edge 手动指定。

Windows 中文路径：读 np.fromfile + cv2.imdecode，写 cv2.imencode(...)[1].tofile。
"""
import os
import sys
import argparse
import numpy as np
import cv2

sys.stdout.reconfigure(encoding='utf-8')


# ---------------------------------------------------------------- 基础 IO
def imread_p(path):
    """读 PNG（支持中文路径，保留 alpha）。"""
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)


def imwrite_p(path, img):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    cv2.imencode('.png', img)[1].tofile(path)


# --------------------------------------------------- 边缘朝向归一化 / 逆变换
def transform(img, edge):
    """把任意衣缘归一化到'最大 x 侧（右缘）'，使核心算法只需实现一次。

    点映射（原坐标 → 归一化坐标）：
      right : (x, y) -> (x,        y)        尺寸不变
      left  : (x, y) -> (W-1-x,    y)        尺寸不变
      bottom: (x, y) -> (y,        x)        尺寸 (W,H,4)
      top   : (x, y) -> (H-1-y,    x)        尺寸 (W,H,4)
    """
    if edge == 'right':
        return img.copy()
    if edge == 'left':
        return img[:, ::-1].copy()
    if edge == 'bottom':
        return img.transpose(1, 0, 2).copy()
    if edge == 'top':
        return img.transpose(1, 0, 2)[:, ::-1].copy()
    raise ValueError('edge must be right|left|top|bottom, got %r' % edge)


def untransform(img, edge):
    """逆变换。与 transform 严格互逆——注意 top 的 flip/transpose 顺序不可交换，
    写错会退化成 180° 旋转。"""
    if edge == 'right':
        return img.copy()
    if edge == 'left':
        return img[:, ::-1].copy()
    if edge == 'bottom':
        return img.transpose(1, 0, 2).copy()
    return img[:, ::-1].transpose(1, 0, 2).copy()          # top


# ---------------------------------------------------------------- 缺陷探测
def detect_defect(s, d, alpha_thr=8, gray_thr=25):
    """缺陷 = src 有内容而 dst 丢失 alpha（咬边），或 dst 比 src 偏亮（inpaint 出血）。"""
    sa = s[:, :, 3].astype(np.int16)
    da = d[:, :, 3].astype(np.int16)
    sg = cv2.cvtColor(s[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.int16)
    dg = cv2.cvtColor(d[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.int16)
    lost = (sa - da) > alpha_thr
    bleed = (dg - sg) > gray_thr
    m = lost | bleed
    ys, xs = np.where(m)
    if len(ys) == 0:
        return None, m
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())), m


def decide_edge(mask, H, W):
    """按缺陷掩膜的长轴朝向 + 质心位置判定衣缘朝向。

    用掩膜 PCA 而非 bbox 长宽比：斜向衣缘上的缺陷 bbox 会近似正方形，
    纯长宽比判据会退化成"取最近边"而误判。"""
    ys, xs = np.where(mask)
    if xs.size < 8:
        return None
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())
    cx, cy = xs.mean(), ys.mean()
    M = np.cov(np.vstack([(xs - cx).astype(float), (ys - cy).astype(float)]))
    w, v = np.linalg.eigh(M)
    dx, dy = v[:, int(np.argmax(w))]                    # 长轴方向
    if abs(dy) > abs(dx):                                # 长轴偏竖直 → 左右缘
        return 'right' if (W - 1 - cx) < cx else 'left'
    if abs(dx) > abs(dy):                                # 长轴偏水平 → 上下缘
        return 'bottom' if (H - 1 - cy) < cy else 'top'
    d = {'right': W - 1 - cx, 'left': cx, 'bottom': H - 1 - cy, 'top': cy}
    return min(d, key=d.get)                             # 正 45° → 取质心最近边


# ---------------------------------------------------------------- 核心重建
def rebuild(s, d, bbox, gray_thr=75.0, alpha_thr=150.0, alpha_anchor=250,
            bg_zero=40, hot_delta=23, d_alpha=8.0, d_gray=25.0, edge_tol=2.0):
    """在'右缘归一化'坐标系内执行重建。s/d 均已 transform。返回 (d_new, stats)。"""
    H, W = s.shape[:2]
    sb, sa = s[:, :, :3].copy(), s[:, :, 3]
    db, da = d[:, :, :3].copy(), d[:, :, 3].copy()
    sg = cv2.cvtColor(sb, cv2.COLOR_BGR2GRAY).astype(np.int16)
    dg = cv2.cvtColor(d[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.int16)
    x0, y0, x1, y1 = bbox

    # 扫描窗口：向物体内侧留足取锚点空间，向背景侧越界一点以看见"无边缘"区
    XA = max(0, x0 - 45)
    XB = min(W - 1, x1 + 30)
    XJ = min(XB + 1, W)
    # 亮笔画判据的检测域：缺陷 bbox 横向范围外扩 6px。水印笔画落在裙缘外侧背景上，
    # 不深入衣料内部，故不必扫全测绘窗口。
    KX0, KX1 = max(0, x0 - 6), min(W, x1 + 6)
    sy0, sy1 = max(0, y0 - 60), min(H, y1 + 30)
    # 重建盒（唯一允许被改写的区域）
    BX0, BX1 = max(0, x0 - 24), min(W - 1, x1 + 12)
    BY0, BY1 = max(0, y0 - 10), min(H, y1 + 2)
    base_lo, base_hi = max(0, BX0 - 40), min(W - 1, BX1 + 18)

    def rightmost_opaque(y):
        """裙缘锚点：src 中 alpha>=anchor 的最右 x。锚点过松会让拟合线整体偏移 1px。"""
        for x in range(min(XB, W - 1), XA, -1):
            if sa[y, x] >= alpha_anchor:
                return float(x) + 0.5
        return None

    def edge_shift(y):
        """dst 相对 src 的裙缘内移量（px）。0 = 裙缘完好；99 = dst 裙缘消失。
        src 该行本就无裙缘时返回 0（非缺陷）。与水印亮度、衣料颜色无关，
        浅裙深裙通用。

        已知盲区：测绘窗口内若存在比裙缘更靠右的不透明内容（如图像边缘的另一
        个物体），src/dst 最右像素都落在该物体上，内移量恒为 0、缺陷检测不到
        （bottom 朝向实测：缺陷带内 dst 每行少 23 个像素，但最右 x 恒为 1399）。
        此时依赖 is_clean 的亮笔画分支兜住。"""
        xa = np.where(sa[y, XA:XJ] >= alpha_anchor)[0]
        if xa.size == 0:
            return 0.0
        xd = np.where(da[y, XA:XJ] >= alpha_anchor)[0]
        if xd.size == 0:
            return 99.0
        return float(xa.max() - xd.max())

    def is_clean(y):
        """主判据：dst 裙缘内移 <= edge_tol，且（在缺陷 bbox 纵向范围内）该行
        无水印亮笔画。

        两分支各有一个盲区，必须并存：
          - 内移判据在"窗口内有更靠右的不透明物体"时恒为 0（bottom 实测），
            亮笔画分支兜住该盲区。
          - 亮笔画判据在真实案例中完全冗余（命中的 49 行是内移判据 98 行的
            子集），且会把衣料内部的角色亮内容（皮肤、高光）误判为水印笔画——
            right 朝向实测 y=951..968 被误判，使污染段上界被错误扩大、裙缘
            退到 5px 偏差。**故亮笔画分支严格限定在缺陷 bbox 的 y 范围内**：
            水印笔画必然落在 bbox 内，bbox 外的亮像素一律视为角色内容。
        也不用 src/dst 逐像素差异判干净行：主流程在裙缘抗锯齿带的正常清理
        （实测每行 2~7 个 alpha 像素）能触发低阈值差异判据，却不足以移动最右
        不透明像素——defect-mask 会把 y=1258..1399 整条判为污染，底部干净行被
        吃光（下侧只剩 1 条），无法分段拟合。"""
        if edge_shift(y) > edge_tol:
            return False
        if (y0 - 2) <= y <= (y1 + 2):
            if ((sg[y, KX0:KX1] > gray_thr) & (sa[y, KX0:KX1] > alpha_thr)).any():
                return False
        return True

    def is_clean_defect(y):
        """兜底判据：该行测绘范围内无 src/dst 差异像素（咬边或偏亮出血）。
        阈值宽松，会连主流程的正常清理一起判为污染，仅在上方两分支都无法
        给出足够干净行（如裙缘整体 alpha 低于 anchor）时使用。"""
        return not (((sa[y, XA:XJ].astype(np.int16) -
                      da[y, XA:XJ].astype(np.int16)) > d_alpha).any() or
                    ((dg[y, XA:XJ] - sg[y, XA:XJ]) > d_gray).any())

    def collect(pred):
        pts, ys = {}, []
        for y in range(sy0, sy1):
            if pred(y):
                e = rightmost_opaque(y)
                if e is not None:
                    pts[y] = e
                    ys.append(y)
        ys.sort()
        return pts, ys

    def sides(ys):
        """污染段上下两侧各自的干净行数（以缺陷 bbox 中点为界）。"""
        if not ys:
            return 0, 0
        cy = (y0 + y1) / 2.0
        return sum(1 for t in ys if t <= cy), sum(1 for t in ys if t >= cy)

    edge_pts, clean_ys = collect(is_clean)
    clean_mode = 'edge-collapse+stroke'

    # 单侧干净行不足 3 条 → 无法支撑上下两段拟合 → 退回 src/dst 差异判据
    n_up0, n_dn0 = sides(clean_ys)
    if min(n_up0, n_dn0) < 3:
        pts2, ys2 = collect(is_clean_defect)
        n_up2, n_dn2 = sides(ys2)
        if min(n_up2, n_dn2) > min(n_up0, n_dn0):
            edge_pts, clean_ys = pts2, ys2
            clean_mode = 'defect-mask'
    n_up1, n_dn1 = sides(clean_ys)
    if min(n_up1, n_dn1) < 3:
        raise RuntimeError(
            '污染段两侧干净行不足（上 %d / 下 %d），无法分段拟合。两种判据'
            '（裙缘内移+亮笔画 / src-dst 差异）均无法在缺陷上下各留出 >=3 条干净行。'
            '可尝试：调 --gray-thr/--alpha-thr、加大 --pad-box，或手动 --bbox '
            '收窄缺陷范围。' % (n_up1, n_dn1))

    # 定位污染段：取**全部判脏行的最小包络**，两端延伸到最近的干净行。
    # 不用"跨越缺陷中心的最长断裂"——判脏行常分多段（缺陷上端只有 3~5px 轻微
    # 内移、被判干净行夹在中间），只取一段会让包络之外的判脏行在重建时以
    # t<0 / t>1 外推 anchor-chord。实测案例：判脏 1258..1368，但"跨越中心的最长
    # 断裂"只定位到 1317..1368，y=1258..1300 的行被外推出 x=886..898，比真实
    # 裙缘（883..897）外扩 3~4px。
    # 同理不用"完整跨越 bbox"（g[1] <= y0-5 且 g[2] >= y1+5）：缺陷贴图像边框时
    # y1+5 越界，该判据永不命中，会退化成"中点最近"而选到缺陷外的短断裂
    # （实测案例：缺陷 bbox y1=1399=H-1，选中 1315/1316 的 1 行断裂，污染段算成
    # 空区间 1316..1315，整条裙缘都被当污染重建）。
    dirty_ys = [y for y in range(sy0, sy1) if not is_clean(y)]
    if not dirty_ys:
        raise RuntimeError('扫描窗口内无判脏行，无需重建（判据 %s）。' % clean_mode)
    d_lo, d_hi = min(dirty_ys), max(dirty_ys)
    below = [y for y in clean_ys if y < d_lo]
    above = [y for y in clean_ys if y > d_hi]
    if not below:
        raise RuntimeError('污染段上方无干净行，无法取上端锚点。'
                           '可尝试加大 --pad-box 或手动 --bbox 上移。')
    if not above:
        raise RuntimeError('污染段下方无干净行，无法取下端锚点。'
                           '可尝试加大 --pad-box 或手动 --bbox 下移。')
    glen = d_hi - d_lo + 1
    SPLIT_U, SPLIT_D = below[-1], above[0]

    up_ys = np.array([y for y in clean_ys if y <= SPLIT_U], float)
    dn_ys = np.array([y for y in clean_ys if y >= SPLIT_D], float)
    if len(up_ys) < 3 or len(dn_ys) < 3:
        raise RuntimeError(
            '污染段两侧干净行不足（上 %d / 下 %d），无法分段拟合。'
            '请缩小 --bbox 使缺陷上下各留出 >=3 条干净行。'
            % (len(up_ys), len(dn_ys)))
    pu = np.polyfit(up_ys, [edge_pts[y] for y in up_ys], 1)
    pd = np.polyfit(dn_ys, [edge_pts[y] for y in dn_ys], 1)

    # 断裂两端的实测锚点。弦插值用它、而不是分段多项式的拟合值——裙缘常有
    # 局部凹陷/凸起，长段线性拟合在断裂处会偏离实测值数像素（实测案例：拟合
    # 806.1 vs 实测 812.5，偏 6.4px，导致重建裙缘整体短一截）。弦插值在两端
    # 误差为 0，且与剖面加权混合的距离权重一致。样条/PCHIP 反而更差（裙缘非
    # 单调时会在缺口内振荡，实测均值误差 19px vs 弦插值 1.76px）。
    A_U, A_D = edge_pts.get(SPLIT_U), edge_pts.get(SPLIT_D)
    edge_mode = 'anchor-chord' if (A_U is not None and A_D is not None) else 'polyfit'

    def xedge(y):
        """污染段内每条扫描线的真实边缘 x。"""
        t = (y - SPLIT_U) / float(SPLIT_D - SPLIT_U)
        if A_U is None or A_D is None:                       # 端点缺锚点 → 退回拟合
            return float(np.polyval(pu, SPLIT_U) * (1 - t) + np.polyval(pd, SPLIT_D) * t)
        return A_U * (1 - t) + A_D * t

    def nearest_clean(y, direction):
        if direction == 'up':
            c = [c for c in clean_ys if c < y]
            return c[-1] if c else None
        c = [c for c in clean_ys if c > y]
        return c[0] if c else None

    # ---------- alpha 重建 ----------
    a_new = da.copy()
    base = np.arange(base_lo, base_hi + 1)
    xs = np.arange(BX0, BX1, dtype=float)
    n_clean = n_reb = 0
    for y in range(BY0, BY1):
        if is_clean(y):
            a_new[y, BX0:BX1] = sa[y, BX0:BX1]
            n_clean += 1
            continue
        xe = xedge(y)
        ya, yb = nearest_clean(y, 'up'), nearest_clean(y, 'dn')
        if ya is None and yb is None:
            a_new[y, BX0:BX1] = sa[y, BX0:BX1]
            continue
        if ya is None:
            ya, wa, wb = yb, 0.0, 1.0
        elif yb is None:
            yb, wa, wb = ya, 1.0, 0.0
        else:
            wa = (yb - y) / float(yb - ya)      # 离上方越近权重越大
            wb = 1.0 - wa
        pa = np.interp(xs - (xe - edge_pts[ya]), base,
                       sa[ya, base_lo:base_hi + 1].astype(float),
                       left=255.0, right=0.0)    # 物体内侧满、背景侧空
        pb = np.interp(xs - (xe - edge_pts[yb]), base,
                       sa[yb, base_lo:base_hi + 1].astype(float),
                       left=255.0, right=0.0)
        a_new[y, BX0:BX1] = (pa * wa + pb * wb).round().clip(0, 255).astype(np.uint8)
        n_reb += 1

    # ---------- BGR 重建：与 alpha 同一套位移量，纹理/色调直接来自原图 ----------
    box = np.zeros((H, W), bool)
    box[BY0:BY1, BX0:BX1] = True
    for y in range(BY0, BY1):
        if is_clean(y):
            db[y, BX0:BX1] = sb[y, BX0:BX1]
            continue
        xe = xedge(y)
        ya, yb = nearest_clean(y, 'up'), nearest_clean(y, 'dn')
        if ya is None and yb is None:
            continue
        if ya is None:
            ya, wa, wb = yb, 0.0, 1.0
        elif yb is None:
            yb, wa, wb = ya, 1.0, 0.0
        else:
            wa = (yb - y) / float(yb - ya)
            wb = 1.0 - wa
        row = np.zeros((BX1 - BX0, 3), np.float32)
        for c in range(3):
            prof_a = sb[ya, base_lo:base_hi + 1, c].astype(float)
            prof_b = sb[yb, base_lo:base_hi + 1, c].astype(float)
            pa = np.interp(xs - (xe - edge_pts[ya]), base, prof_a,
                           left=float(sb[ya, base_lo, c]), right=float(sb[ya, base_hi, c]))
            pb = np.interp(xs - (xe - edge_pts[yb]), base, prof_b,
                           left=float(sb[yb, base_lo, c]), right=float(sb[yb, base_hi, c]))
            row[:, c] = pa * wa + pb * wb
        db[y, BX0:BX1] = row.round().clip(0, 255).astype(np.uint8)

    # 安全兜底 1：完全不透的衣料内部不应出现显著偏离衣料中位色的像素（残留水印笔画）。
    # 判据相对"衣料中位灰度"，因此浅裙深裙通用；替换值同样取衣料中位 BGR。
    db_g = cv2.cvtColor(db, cv2.COLOR_BGR2GRAY).astype(np.int16)
    gar = sa >= 220                                     # src 中完全不透的衣料
    if gar.any():
        gmed_gray = float(np.median(sg[gar]))
        gmed_bgr = np.median(sb[gar], axis=0).astype(np.uint8)
        hot = box & (a_new >= 220) & (db_g > gmed_gray + hot_delta * 2)
    else:
        gmed_gray, gmed_bgr, hot = None, None, np.zeros_like(box)
    if gmed_bgr is not None and hot.any():
        db[hot] = gmed_bgr

    # 安全兜底 2：背景侧清零（PNG 非预乘，残留亮 BGR 会在半透明区透出成黑边）
    bg = box & (a_new < bg_zero)
    db[bg] = 0

    stats = dict(H=H, W=W,
                 # 实际被改写的区域，**闭区间**（与 _box_forward/_box_back 的约定一致）。
                 # 注意改写语句用的是 numpy 上开区间 [BX0:BX1]，故这里要减 1，
                 # 否则 _box_back 映射回原坐标后会整体偏移 1 列，盒外核验会误报。
                 box=(BX0, BY0, BX1 - 1, BY1 - 1), XA=XA, XB=XB,
                 scan=(sy0, sy1), clean_rows=len(clean_ys), clean_mode=clean_mode,
                 edge_mode=edge_mode, polluted=(SPLIT_U + 1, SPLIT_D - 1),
                 n_clean=n_clean, n_rebuilt=n_reb,
                 fit_up=(float(pu[0]), float(pu[1]), len(up_ys)),
                 fit_dn=(float(pd[0]), float(pd[1]), len(dn_ys)),
                 hot=int(hot.sum()), bg=int(bg.sum()),
                 gmed_gray=gmed_gray, gmed_bgr=gmed_bgr,
                 alpha_changed=int((a_new != da).sum()),
                 bgr_changed=int((db.reshape(H, W, 3) != d[:, :, :3].reshape(H, W, 3)).sum()))
    return np.dstack([db, a_new]), stats


def _report(stats, edge, quiet):
    if quiet:
        return
    f1, f2, n1 = stats['fit_up']
    g1, g2, n2 = stats['fit_dn']
    BX0, BY0, BX1, BY1 = stats['box']
    print('[hem] 归一化朝向=%s  扫描行 %d..%d  窗口 x=%d..%d'
          % (edge, stats['scan'][0], stats['scan'][1] - 1, stats['XA'], stats['XB']))
    print('[hem] 干净行 %d 条（判据 %s）；污染段 y=%d..%d'
          % (stats['clean_rows'], stats['clean_mode'], *stats['polluted']))
    print('[hem] 上段 %d 点: x_edge(y) = %.4f*y + %.2f' % (n1, f1, f2))
    print('[hem] 下段 %d 点: x_edge(y) = %.4f*y + %.2f' % (n2, g1, g2))
    print('[hem] 缺口内边缘估计 = %s%s'
          % (stats['edge_mode'],
             '' if stats['edge_mode'] == 'anchor-chord' else '（端点缺锚点，退回拟合）'))
    print('[hem] 重建盒 x=%d..%d y=%d..%d  重建行 %d / 原样恢复行 %d'
          % (BX0, BX1, BY0, BY1, stats['n_rebuilt'], stats['n_clean']))
    print('[hem] alpha 改动 %d 像素；BGR 改动 %d 像素；兜底(偏亮 %d + 背景 %d)'
          % (stats['alpha_changed'], stats['bgr_changed'], stats['hot'], stats['bg']))


# ---------------------------------------------------------------- 核验图
def comp_vis(img, path, y0, y1, x0, x1, fx):
    """绿底合成 + 近邻放大，交付用核验图。"""
    c = img[y0:y1, x0:x1]
    ch, cw = c.shape[:2]
    v = np.zeros((ch, cw, 3), np.uint8)
    v[:] = (0, 160, 0)
    ca = c[:, :, 3].astype(np.float32) / 255.0
    for cc in range(3):
        v[:, :, cc] = (c[:, :, cc] * ca + v[:, :, cc] * (1 - ca)).astype(np.uint8)
    imwrite_p(path, cv2.resize(v, None, fx=fx, fy=fx, interpolation=cv2.INTER_NEAREST))


def compare_vis(before, after, path, y0, y1, x0, x1, fx):
    """左 BEFORE / 右 FIXED 横向对照。"""
    def vis(im):
        c = im[y0:y1, x0:x1]
        ch, cw = c.shape[:2]
        v = np.zeros((ch, cw, 3), np.uint8)
        v[:] = (0, 160, 0)
        ca = c[:, :, 3].astype(np.float32) / 255.0
        for cc in range(3):
            v[:, :, cc] = (c[:, :, cc] * ca + v[:, :, cc] * (1 - ca)).astype(np.uint8)
        return cv2.resize(v, None, fx=fx, fy=fx, interpolation=cv2.INTER_NEAREST)
    vb, va = vis(before), vis(after)
    h = max(vb.shape[0], va.shape[0])

    def pad(i):
        if i.shape[0] == h:
            return i
        return np.vstack([i, np.zeros((h - i.shape[0], i.shape[1], 3), np.uint8)])

    vb, va = pad(vb), pad(va)
    out = np.hstack([vb, np.zeros((h, 4, 3), np.uint8), va])
    cv2.putText(out, 'BEFORE', (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                (80, 80, 255), 1, cv2.LINE_AA)
    cv2.putText(out, 'FIXED', (vb.shape[1] + 10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                (80, 255, 80), 1, cv2.LINE_AA)
    imwrite_p(path, out)


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser(description='衣缘/裙缘水印咬边通用重建工具')
    ap.add_argument('--src', required=True, help='原始图（含水印）')
    ap.add_argument('--dst', required=True, help='去水印后的图（带缺陷）')
    ap.add_argument('--out', default=None, help='输出路径（默认原地覆盖 --dst）')
    ap.add_argument('--edge', default='auto', choices=['auto', 'right', 'left', 'top', 'bottom'])
    ap.add_argument('--bbox', default=None, help='手动指定缺陷 X0,Y0,X1,Y1（跳过自动探测）')
    ap.add_argument('--pad-box', type=int, default=0, help='在 --bbox 外再扩张的像素')
    ap.add_argument('--gray-thr', type=float, default=75.0,
                    help='亮笔画判据的灰度阈值（仅缺陷 bbox 内生效）')
    ap.add_argument('--alpha-thr', type=float, default=150.0,
                    help='亮笔画判据的 alpha 阈值（仅缺陷 bbox 内生效）')
    ap.add_argument('--alpha-anchor', type=int, default=250, help='裙缘锚点的 alpha 下限')
    ap.add_argument('--bg-zero', type=int, default=40, help='背景侧 BGR 清零的 alpha 上限')
    ap.add_argument('--hot-delta', type=int, default=23,
                    help='偏亮兜底：高于衣料中位灰度 2*本值 即判为残留水印笔画')
    ap.add_argument('--defect-alpha', type=float, default=8.0,
                    help='缺陷探测：alpha 丢失阈值（仅用于定 bbox 与兜底判据）')
    ap.add_argument('--defect-gray', type=float, default=25.0, help='缺陷探测：偏亮阈值')
    ap.add_argument('--edge-tol', type=float, default=2.0,
                    help='裙缘内移容差(px)：dst 最右不透明像素内移超过本值即判该行污染')
    ap.add_argument('--check', default=None, help='输出 3x 绿底核验图')
    ap.add_argument('--cmp', default=None, help='输出 BEFORE/FIXED 对照图')
    ap.add_argument('--fx', type=float, default=3.0, help='核验图放大倍数')
    ap.add_argument('--dry-run', action='store_true', help='只诊断不写盘')
    ap.add_argument('--quiet', action='store_true', help='不打印中间统计')
    a = ap.parse_args()

    s = imread_p(a.src)
    d = imread_p(a.dst)
    assert s.ndim == 3 and s.shape[2] == 4, '--src 必须是 RGBA PNG，实际 %s' % (s.shape,)
    assert d.shape == s.shape, 'src/dst 尺寸不一致: %s vs %s' % (s.shape, d.shape)
    H, W = s.shape[:2]

    # 缺陷掩膜（始终计算：既是 bbox 来源，也是朝向判据与干净行判据）
    defect_mask = detect_defect(s, d, a.defect_alpha, a.defect_gray)[1]
    if a.bbox:
        bbox = [int(v) for v in a.bbox.split(',')]
        assert len(bbox) == 4, '--bbox 需要 4 个逗号分隔的整数'
        print('[hem] 使用手动 bbox = %s' % (bbox,))
    else:
        bbox = detect_defect(s, d, a.defect_alpha, a.defect_gray)[0]
        if bbox is None:
            print('[hem] 未发现缺陷（src 与 dst 的 alpha/亮度差均在阈值内），无需重建。')
            sys.exit(0)
        print('[hem] 自动探测缺陷 bbox = %s（%d 个缺陷像素）'
              % (bbox, int(defect_mask.sum())))
    if a.pad_box > 0:
        x0, y0, x1, y1 = bbox
        bbox = [max(0, x0 - a.pad_box), max(0, y0 - a.pad_box),
                min(W - 1, x1 + a.pad_box), min(H - 1, y1 + a.pad_box)]

    if a.edge != 'auto':
        edge = a.edge
    else:
        edge = decide_edge(defect_mask, H, W)
        assert edge is not None, '缺陷像素过少，无法判定朝向，请用 --edge 指定'
    print('[hem] 边缘朝向 = %s%s' % (edge, '' if a.edge != 'auto' else '（自动判定）'))

    # 归一化到右缘；缺陷 bbox 同步变换
    st = transform(s, edge)
    dt = transform(d, edge)
    bt = _box_forward(bbox, edge, H, W)
    result_t, stats = rebuild(st, dt, bt, a.gray_thr, a.alpha_thr, a.alpha_anchor,
                              a.bg_zero, a.hot_delta, a.defect_alpha, a.defect_gray,
                              a.edge_tol)
    result = untransform(result_t, edge)
    _report(stats, edge, a.quiet)

    if a.dry_run:
        print('[hem] --dry-run：不写盘。')
        return

    out_path = a.out or a.dst
    imwrite_p(out_path, result)

    if a.check:
        pad = max(120, int(0.12 * max(H, W)))
        # stats['box'] 是闭区间的归一化坐标，需换回原坐标
        cx0, cy0, cx1, cy1 = _box_back(stats['box'], edge, H, W)
        comp_vis(result, a.check, max(0, cy0 - pad), min(H, cy1 + pad + 1),
                 max(0, cx0 - pad), min(W, cx1 + pad + 1), a.fx)
        print('[hem] 核验图 →', a.check)
    if a.cmp:
        cx0, cy0, cx1, cy1 = _box_back(stats['box'], edge, H, W)
        pad = max(90, int(0.10 * max(H, W)))
        compare_vis(d, result, a.cmp, max(0, cy0 - pad), min(H, cy1 + pad + 1),
                    max(0, cx0 - pad), min(W, cx1 + pad + 1), a.fx)
        print('[hem] 对照图 →', a.cmp)

    # 盒外零改动核验。stats['box'] 是闭区间，故排除范围要 +1 才恰好不覆盖盒内。
    BX0, BY0, BX1, BY1 = _box_back(stats['box'], edge, H, W)
    out_box = np.zeros((H, W), bool)
    out_box[:BY0, :] |= True
    out_box[BY1 + 1:, :] |= True
    out_box[:, :BX0] |= True
    out_box[:, BX1 + 1:] |= True
    outside_diff = int((result[out_box] != d[out_box]).sum() // 4)
    print('[hem] 重建盒 x=%d..%d y=%d..%d ；盒外改动像素 = %d（必须为 0）'
          % (BX0, BX1, BY0, BY1, outside_diff))
    print('[hem] 完成 →', out_path)


def _box_forward(bbox, edge, H, W):
    """原坐标系 → 归一化坐标系（与 transform 的点映射严格一致）。"""
    x0, y0, x1, y1 = bbox
    if edge == 'right':
        return [x0, y0, x1, y1]
    if edge == 'left':
        return [W - 1 - x1, y0, W - 1 - x0, y1]
    if edge == 'bottom':
        return [y0, x0, y1, x1]
    return [H - 1 - y1, x0, H - 1 - y0, x1]               # top


def _box_back(box, edge, H, W):
    """归一化坐标系 → 原坐标系（与 _box_forward 严格互逆；H/W 为原图尺寸）。"""
    BX0, BY0, BX1, BY1 = box
    if edge == 'right':
        return (BX0, BY0, BX1, BY1)
    if edge == 'left':
        return (W - 1 - BX1, BY0, W - 1 - BX0, BY1)
    if edge == 'bottom':
        return (BY0, BX0, BY1, BX1)
    return (BY0, H - 1 - BX1, BY1, H - 1 - BX0)            # top


if __name__ == '__main__':
    main()
