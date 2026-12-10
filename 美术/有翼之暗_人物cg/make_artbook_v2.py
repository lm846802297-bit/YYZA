# -*- coding: utf-8 -*-
"""
《有翼之暗》人物设定集 PDF —— 第二版（全新排版）

版式：
  封面 → 凡例 → 目次(2) → 每角色 4 页 → 后记
  角色 4 页 = ① 满版主视觉 ② 档案(左文右图) ③ 场景集 I(6图+台词) ④ 场景集 II(12图)

要点：
  * JPEG 走 ReportLab 的 direct embedding，先缩放到显示所需尺寸再嵌入，
    画质无损的前提下把体积从 ~120MB 压到 ~45MB。
  * 中文路径一律走 np.fromfile + cv2.imdecode。
"""
import os, re, sys, glob, json
import numpy as np
import cv2

sys.stdout.reconfigure(encoding='utf-8')

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, Color
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

import artbook_v2_content as C

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(HERE, '17_立绘_去水印版')
THUMB = os.path.join(HERE, '_thumbs_v2')
OUT = os.path.abspath(os.path.join(HERE, '..', '有翼之暗_人物设定集.pdf'))

# ------------------------------------------------------------------ 配色
BG    = HexColor('#0f1216')
PANEL = HexColor('#161b21')
FG    = HexColor('#e7e2d8')
FG2   = HexColor('#b9b3a7')
MUTED = HexColor('#7d7a74')
GOLD  = HexColor('#b08d57')
LINE  = HexColor('#2b323b')

# ------------------------------------------------------------------ 字体
F = {
    'song':  r'C:\Windows\Fonts\simsun.ttc',
    'hei':   r'C:\Windows\Fonts\msyh.ttc',
    'heib':  r'C:\Windows\Fonts\msyhbd.ttc',
    'num':   r'C:\Windows\Fonts\georgia.ttf',
    'numb':  r'C:\Windows\Fonts\georgiab.ttf',
}
for k, p in F.items():
    pdfmetrics.registerFont(TTFont(k, p))
SONG, HEI, HEIB, NUM, NUMB = 'song', 'hei', 'heib', 'num', 'numb'

# ------------------------------------------------------------------ 版心
PW, PH = A4                      # 210 x 297 mm
ML, MR = 18 * mm, 18 * mm        # 左右边距
CW = PW - ML - MR                # 内容宽 174mm
MT = 18 * mm                     # 上边距
TOP = PH - MT                    # 279mm
FOOT = 14 * mm

NO_START = '，。、；：？！）」』】》…·%,.;:?!'


# ------------------------------------------------------------------ 工具
def wrap(text, font, size, maxw, cs=0.0):
    """中文友好换行：逐字累加，行首不出现收尾标点。"""
    out, cur = [], ''
    for ch in text:
        if ch == '\n':
            out.append(cur); cur = ''; continue
        if not cur and ch in NO_START and out:
            out[-1] += ch; continue
        t = cur + ch
        if pdfmetrics.stringWidth(t, font, size) + cs * len(t) > maxw:
            out.append(cur); cur = ch
        else:
            cur = t
    if cur:
        out.append(cur)
    return out


def txt(c, s, x, y, font=HEI, size=9, col=FG, cs=0.0, align='left'):
    """cs = 字距（pt）。手动逐字绘制，不依赖 canvas.setCharSpace。"""
    c.setFont(font, size)
    c.setFillColor(col)
    if not s:
        return
    if cs:
        ws = [pdfmetrics.stringWidth(ch, font, size) for ch in s]
        total = sum(ws) + cs * (len(s) - 1)
        if align == 'right':
            cx = x - total
        elif align == 'center':
            cx = x - total / 2.0
        else:
            cx = x
        for ch, w in zip(s, ws):
            c.drawString(cx, y, ch)
            cx += w + cs
    else:
        if align == 'right':
            c.drawRightString(x, y, s)
        elif align == 'center':
            c.drawCentredString(x, y, s)
        else:
            c.drawString(x, y, s)


def para(c, s, x, y, font, size, lead, maxw, col=FG, cs=0.0):
    """自上而下排一段，返回结束 y。"""
    yy = y
    for ln in wrap(s, font, size, maxw, cs):
        txt(c, ln, x, yy, font, size, col, cs)
        yy -= lead
    return yy


_FADE_CACHE = {}


def _fade_img(col, h_px=1100):
    """预渲染一张「底部实色 → 顶部透明」的渐变 PNG（避免叠矩形产生的条纹）。"""
    key = (col.hexval(), h_px)
    if key in _FADE_CACHE:
        return _FADE_CACHE[key]
    os.makedirs(THUMB, exist_ok=True)
    path = os.path.join(THUMB, 'fade_%s_%d.png' % (col.hexval().lstrip('0x'), h_px))
    if not os.path.exists(path):
        rgb = np.array([int(col.red * 255), int(col.green * 255), int(col.blue * 255)],
                       dtype=np.float32)
        img = np.zeros((h_px, 8, 4), dtype=np.uint8)
        img[:, :, :3] = rgb.astype(np.uint8)
        # 行 0 = 图像顶部 → alpha 0；最后一行 = 图像底部 → alpha 255
        a = np.linspace(0, 255, h_px, dtype=np.float32) ** 1.15
        img[:, :, 3] = a.astype(np.uint8)[:, None]
        cv2.imencode('.png', img)[1].tofile(path)
    _FADE_CACHE[key] = path
    return path


def fade_up(c, x, y0, y1, col):
    """在 [y0, y1] 区间铺一张「下实上透」的渐变；x 为左边界，右边界为 PW。"""
    if y1 <= y0:
        return
    c.drawImage(_fade_img(col), x, y0, PW - x, y1 - y0,
                mask='auto', anchor='c')


def veil_bottom(c, ytop, y0=-3 * mm, alpha=0.62,
                x=-3 * mm, w=None, col=None):
    """自 ytop 往下铺一层半透明纯色遮罩（无渐变，硬边即设计）。"""
    c.setFillColor(col or BG)
    c.setFillAlpha(alpha)
    c.rect(x, y0, w if w else (PW + 6 * mm), ytop - y0, stroke=0, fill=1)
    c.setFillAlpha(1.0)


def rule(c, x, y, w, col=LINE, wd=0.5):
    c.setStrokeColor(col)
    c.setLineWidth(wd)
    c.line(x, y, x + w, y)


def imread_u(path):
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite_u(path, img, q=90):
    ext = os.path.splitext(path)[1] or '.jpg'
    ok, buf = cv2.imencode(ext, img, [cv2.IMWRITE_JPEG_QUALITY, q])
    if ok:
        buf.tofile(path)
    return ok


_SZ = {}
def isize(path):
    if path not in _SZ:
        try:
            _SZ[path] = ImageReader(path).getSize()
        except Exception:
            im = imread_u(path)
            _SZ[path] = (im.shape[1], im.shape[0])
    return _SZ[path]


def fit_cover(iw, ih, bw, bh):
    s = max(bw / iw, bh / ih)
    w, h = iw * s, ih * s
    return (bw - w) / 2, (bh - h) / 2, w, h


def fit_contain(iw, ih, bw, bh):
    s = min(bw / iw, bh / ih)
    w, h = iw * s, ih * s
    return (bw - w) / 2, (bh - h) / 2, w, h


# ------------------------------------------------------------------ 立绘索引
ROLE_DIR = {}
for d in sorted(glob.glob(os.path.join(STORE, '*'))):
    if os.path.isdir(d):
        ROLE_DIR[os.path.basename(d)] = d

IMAGES = {}          # role -> [(num, path, scene), ...]
for r in C.ROLES:
    d = ROLE_DIR.get(r['name'])
    if not d:
        raise SystemExit('缺少立绘目录: %s' % r['name'])
    items = []
    for f in sorted(glob.glob(os.path.join(d, '*.jpg'))):
        stem = os.path.splitext(os.path.basename(f))[0]
        m = re.match(r'^(.*?)_(\d+)_(.*)$', stem)
        num = m.group(2)
        scene = m.group(3)
        scene = C.SCENE_FIX.get((r['name'], num), scene)
        scene = scene.replace('_', ' · ')
        items.append((num, f, scene))
    items.sort(key=lambda t: int(t[0]))
    IMAGES[r['name']] = items


# ------------------------------------------------------------------ 缩略图
def ensure_thumb(src, width, tag):
    """按需生成缩略图并缓存；返回可直接嵌入的图片路径。"""
    iw, ih = isize(src)
    if iw <= width:
        return src
    dst_dir = os.path.join(THUMB, tag)
    os.makedirs(dst_dir, exist_ok=True)
    rel = os.path.relpath(src, STORE).replace('\\', '__')
    dst = os.path.join(dst_dir, rel)
    if os.path.exists(dst):
        return dst
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    im = imread_u(src)
    if im is None:
        return src
    h = int(round(im.shape[0] * width / im.shape[1]))
    im = cv2.resize(im, (width, h), interpolation=cv2.INTER_AREA)
    imwrite_u(dst, im, 90)
    return dst


# ------------------------------------------------------------------ 页眉页脚
def head(c, num, name, right=''):
    rule(c, ML, TOP, CW, LINE, 0.6)
    txt(c, '%02d' % num, ML, TOP - 9 * mm, NUM, 10.5, GOLD)
    txt(c, name, ML + 11 * mm, TOP - 9.6 * mm, HEIB, 13.5, FG)
    if right:
        txt(c, right, PW - MR, TOP - 8.6 * mm, HEI, 8, MUTED, 0.4, 'right')


def foot(c, page, show=True):
    if not show:
        return
    rule(c, ML, FOOT + 6 * mm, CW, LINE, 0.4)
    txt(c, str(page), PW - MR, FOOT, NUM, 8.5, MUTED)


def bg(c):
    c.setFillColor(BG)
    c.rect(-5 * mm, -5 * mm, PW + 10 * mm, PH + 10 * mm, stroke=0, fill=1)


# ------------------------------------------------------------------ 封面
def page_cover(c, page):
    bg(c)
    role, num = C.COVER_IMAGE
    src = [p for n, p, s in IMAGES[role] if n == num][0]
    path = ensure_thumb(src, 1400, 'cover')

    # 满版铺底（底部对齐，上方渐变淡出）
    iw, ih = isize(path)
    bw, bh = PW + 6 * mm, PH + 6 * mm
    dx, dy, w, h = fit_cover(iw, ih, bw, bh)
    c.drawImage(path, -3 * mm + dx, -3 * mm + dy, w, h,
                mask='auto', anchor='c')

    veil_bottom(c, 63 * mm, alpha=0.60)

    # 细金框
    c.setStrokeColor(GOLD)
    c.setFillAlpha(0.45)
    c.setLineWidth(0.6)
    c.rect(12 * mm, 12 * mm, PW - 24 * mm, PH - 24 * mm, stroke=1, fill=0)
    c.setFillAlpha(1.0)

    # 标题
    cx = PW / 2
    txt(c, '有　翼　之　暗', cx, 250 * mm, SONG, 33, FG, 0, 'center')
    rule(c, cx - 30 * mm, 240 * mm, 60 * mm, GOLD, 0.7)
    txt(c, '人 物 设 定 集', cx, 228 * mm, HEI, 12.5, FG2, 2.0, 'center')
    txt(c, 'CHARACTER  ARCHIVE', cx, 218 * mm, NUM, 8.5, MUTED, 2.2, 'center')

    rule(c, cx - 8 * mm, 62 * mm, 16 * mm, GOLD, 0.7)
    txt(c, '苍鸦城 · 十九人', cx, 52 * mm, HEI, 10, FG2, 1.6, 'center')
    txt(c, 'CHARACTER  ARCHIVE   ·   19  FIGURES   ·   380  PLATES',
        cx, 44 * mm, NUM, 7, MUTED, 1.4, 'center')
    txt(c, '本册仅收录人物的外观、服装、性格与说话方式。',
        cx, 32 * mm, HEI, 7.5, MUTED, 0.3, 'center')


# ------------------------------------------------------------------ 凡例
def page_preface(c, page):
    bg(c)
    rule(c, ML, TOP, CW, GOLD, 0.8)
    txt(c, '凡例', ML, TOP - 12 * mm, SONG, 20, FG)
    txt(c, 'HOW  TO  READ', ML + 20 * mm, TOP - 11 * mm, NUM, 8, MUTED, 2.0)

    y = TOP - 34 * mm
    for title, body in C.PREFACE:
        rule(c, ML, y, 12 * mm, GOLD, 0.8)
        y -= 7 * mm
        txt(c, title, ML, y, HEIB, 10.5, GOLD)
        y -= 8 * mm
        y = para(c, body, ML, y, HEI, 9, 13.5, CW - 6 * mm, FG2)
        y -= 11 * mm

    # 版式说明
    y2 = 96 * mm
    rule(c, ML, y2, CW, LINE, 0.5)
    y2 -= 9 * mm
    txt(c, '本册的版式', ML, y2, HEIB, 10.5, GOLD)
    y2 -= 9 * mm
    for k, v in [('主视觉', '整版立绘一张'),
                 ('档案', '身份、年龄、外貌、服装、标志物、配色、性格、说话方式'),
                 ('场景集 I', '六张立绘，附该角色的一句台词'),
                 ('场景集 II', '十二张立绘')]:
        txt(c, k, ML, y2, HEI, 8.5, FG)
        txt(c, v, ML + 26 * mm, y2, HEI, 8.5, MUTED)
        y2 -= 7 * mm

    foot(c, page)


# ------------------------------------------------------------------ 目次
def _toc_rows():
    rows = []                       # ('g', gid, label, cn) | ('r', role)
    for gid, en, cn, nums in C.GROUPS:
        rows.append(('g', gid, en, cn))
        for n in nums:
            rows.append(('r', [r for r in C.ROLES if r['no'] == n][0]))
    return rows


def page_toc(c, rows, page):
    bg(c)
    rule(c, ML, TOP, CW, GOLD, 0.8)
    txt(c, '目次', ML, TOP - 12 * mm, SONG, 20, FG)
    txt(c, 'CONTENTS', ML + 20 * mm, TOP - 11 * mm, NUM, 8, MUTED, 2.0)

    y = TOP - 30 * mm
    TW, TH = 12 * mm, 16 * mm
    for row in rows:
        if row[0] == 'g':
            _, gid, en, cn = row
            rule(c, ML, y, CW, LINE, 0.5)
            y -= 5.5 * mm
            txt(c, gid, ML, y, NUMB, 10, GOLD)
            txt(c, cn, ML + 10 * mm, y, HEIB, 10.5, FG)
            txt(c, en, PW - MR, y, NUM, 7.5, MUTED, 2.0, 'right')
            y -= 6.5 * mm
            continue
        r = row[1]
        imgs = IMAGES[r['name']]
        p = ensure_thumb(imgs[0][1], 260, 'toc')
        iw, ih = isize(p)
        dx, dy, w, h = fit_contain(iw, ih, TW, TH)
        c.drawImage(p, ML + dx, y - TH + dy, w, h, mask='auto')
        c.setStrokeColor(LINE)
        c.setLineWidth(0.4)
        c.rect(ML, y - TH, TW, TH, stroke=1, fill=0)

        tx = ML + TW + 5 * mm
        txt(c, '%02d' % r['no'], tx, y - 4.4 * mm, NUM, 9.5, GOLD)
        txt(c, r['name'], tx + 9 * mm, y - 5.0 * mm, HEIB, 10.5, FG)
        txt(c, r['role'], PW - MR, y - 4.8 * mm, HEI, 7.5, MUTED, 0.3, 'right')
        txt(c, r['tag'], tx, y - 11.2 * mm, HEI, 7.5, FG2, 0.3)
        y -= TH + 4 * mm
    foot(c, page)


def layout_toc(rows, budget):
    """按可用高度把目录行切分到各页。"""
    pages, cur, h = [], [], 0.0
    for r in rows:
        rh = 12 * mm if r[0] == 'g' else (16 + 4) * mm
        if h + rh > budget and cur:
            pages.append(cur); cur, h = [], 0.0
        cur.append(r); h += rh
    if cur:
        pages.append(cur)
    return pages


# ------------------------------------------------------------------ 角色 ① 主视觉
def page_hero(c, r, page):
    imgs = IMAGES[r['name']]
    p = imgs[0][1]
    iw, ih = isize(p)
    bw, bh = PW + 6 * mm, PH + 6 * mm
    dx, dy, w, h = fit_cover(iw, ih, bw, bh)
    c.drawImage(p, -3 * mm + dx, -3 * mm + dy, w, h, mask='auto')

    veil_bottom(c, 96 * mm, alpha=0.56)

    # 右上大号编号
    c.setFillColor(FG)
    c.setFillAlpha(0.11)
    txt(c, '%02d' % r['no'], PW - MR, 258 * mm, NUMB, 66, FG, 0, 'right')
    c.setFillAlpha(1.0)

    rule(c, ML, 88 * mm, 34 * mm, GOLD, 0.9)
    txt(c, r['name'], ML, 70 * mm, SONG, 30, FG)
    txt(c, r['role'], ML + 2 * mm, 60 * mm, HEI, 9.5, GOLD, 0.5)
    txt(c, r['tag'], ML, 52 * mm, HEI, 8.5, FG2, 0.3)
    txt(c, '%02d / 19' % r['no'], PW - MR, 52 * mm, NUM, 8.5, MUTED, 1.0, 'right')

    rule(c, ML, FOOT + 6 * mm, CW, LINE, 0.4)
    txt(c, str(page), PW - MR, FOOT, NUM, 8.5, MUTED)


# ------------------------------------------------------------------ 角色 ② 档案
FIELD = [
    ('身　份', 'role'), ('年　龄', 'age'), ('外　貌', 'look'),
    ('服　装', 'cloth'), ('标志物', 'item'), ('配　色', 'color'),
    ('环　境', 'env'), ('性　格', 'mind'), ('说话方式', 'talk'),
]


def page_profile(c, r, page):
    bg(c)
    head(c, r['no'], r['name'], r['group'])
    y = TOP - 15 * mm
    txt(c, r['tag'], ML, y, HEI, 8.5, FG2, 0.4)
    y -= 5 * mm
    rule(c, ML, y, CW, LINE, 0.5)
    y -= 9 * mm

    LX, LW = ML, 108 * mm
    RX, RW = ML + 116 * mm, CW - 116 * mm

    # —— 左栏字段
    ly = y
    for label, key in FIELD:
        v = r.get(key, '')
        if not v:
            continue
        txt(c, label, LX, ly, HEIB, 7.5, GOLD, 1.2)
        ly -= 5.4 * mm
        ly = para(c, v, LX, ly, HEI, 8.5, 12.6, LW, FG)
        ly -= 6.2 * mm
        if ly < 34 * mm:
            break

    # —— 右栏：02 大图 + 图注 + 批注
    imgs = IMAGES[r['name']]
    num, src, scene = imgs[1]
    p = ensure_thumb(src, 1100, 'p2')
    iw, ih = isize(p)
    GH = min(RW / (iw / ih), 118 * mm)
    dx, dy, w, h = fit_contain(iw, ih, RW, GH)
    c.drawImage(p, RX + dx, y - GH + dy, w, h, mask='auto')
    c.setStrokeColor(LINE)
    c.setLineWidth(0.4)
    c.rect(RX, y - GH, RW, GH, stroke=1, fill=0)

    ty = y - GH - 5 * mm
    txt(c, '%s　%s' % (num, scene), RX, ty, HEI, 7.5, MUTED, 0.3)
    ty -= 9 * mm

    if r.get('note'):
        rule(c, RX, ty, 10 * mm, GOLD, 0.7)
        ty -= 6 * mm
        txt(c, '批　注', RX, ty, HEIB, 7.5, GOLD, 1.2)
        ty -= 5.4 * mm
        ty = para(c, r['note'], RX, ty, HEI, 8, 12, RW, FG2)

    foot(c, page)


# ------------------------------------------------------------------ 角色 ③ 场景集 I
def page_gallery_a(c, r, page):
    bg(c)
    head(c, r['no'], r['name'], '场景集  I')
    y = TOP - 15 * mm
    rule(c, ML, y, CW, LINE, 0.5)
    y -= 9 * mm

    imgs = IMAGES[r['name']][2:8]
    cols, gap = 3, 6 * mm
    TW = (CW - gap * (cols - 1)) / cols
    iw0, ih0 = isize(ensure_thumb(imgs[0][1], 900, 'p3'))
    TH = TW / (iw0 / ih0)
    CAP = 5.5 * mm
    RGAP = 7 * mm

    for i, (num, src, scene) in enumerate(imgs):
        cx = ML + (i % cols) * (TW + gap)
        cy = y - (i // cols) * (TH + CAP + RGAP)
        p = ensure_thumb(src, 900, 'p3')
        iw, ih = isize(p)
        dx, dy, w, h = fit_contain(iw, ih, TW, TH)
        c.drawImage(p, cx + dx, cy - TH + dy, w, h, mask='auto')
        c.setStrokeColor(LINE)
        c.setLineWidth(0.4)
        c.rect(cx, cy - TH, TW, TH, stroke=1, fill=0)
        txt(c, num, cx, cy - TH - 3.6 * mm, NUM, 7, GOLD)
        cap = scene
        while pdfmetrics.stringWidth(cap, HEI, 7) > TW - 8 * mm:
            cap = cap[:-1]
        txt(c, cap, cx + 6.5 * mm, cy - TH - 3.8 * mm, HEI, 7, MUTED, 0.2)

    # 台词
    qy = y - 2 * (TH + CAP + RGAP) + 2 * mm
    if r.get('quote'):
        rule(c, ML, qy, 22 * mm, GOLD, 0.8)
        qy -= 9 * mm
        txt(c, r['quote'], ML, qy, SONG, 13, FG, 0.5)
        qy -= 7 * mm
        txt(c, '——　%s' % r['name'], ML, qy, HEI, 7.5, MUTED, 0.6)

    foot(c, page)


# ------------------------------------------------------------------ 角色 ④ 场景集 II
def page_gallery_b(c, r, page):
    bg(c)
    head(c, r['no'], r['name'], '场景集  II')
    y = TOP - 15 * mm
    rule(c, ML, y, CW, LINE, 0.5)
    y -= 9 * mm

    imgs = IMAGES[r['name']][8:20]
    cols, gap = 4, 5 * mm
    TW = (CW - gap * (cols - 1)) / cols
    iw0, ih0 = isize(ensure_thumb(imgs[0][1], 700, 'p4'))
    TH = TW / (iw0 / ih0)
    CAP = 5 * mm
    RGAP = 11.5 * mm

    for i, (num, src, scene) in enumerate(imgs):
        cx = ML + (i % cols) * (TW + gap)
        cy = y - (i // cols) * (TH + CAP + RGAP)
        p = ensure_thumb(src, 700, 'p4')
        iw, ih = isize(p)
        dx, dy, w, h = fit_contain(iw, ih, TW, TH)
        c.drawImage(p, cx + dx, cy - TH + dy, w, h, mask='auto')
        c.setStrokeColor(LINE)
        c.setLineWidth(0.4)
        c.rect(cx, cy - TH, TW, TH, stroke=1, fill=0)
        txt(c, num, cx, cy - TH - 3.3 * mm, NUM, 6.5, GOLD)
        cap = scene
        while pdfmetrics.stringWidth(cap, HEI, 6.5) > TW - 7 * mm:
            cap = cap[:-1]
        txt(c, cap, cx + 6 * mm, cy - TH - 3.5 * mm, HEI, 6.5, MUTED, 0.2)

    foot(c, page)


# ------------------------------------------------------------------ 后记
def page_colophon(c, page):
    bg(c)
    cx = PW / 2
    rule(c, cx - 14 * mm, 190 * mm, 28 * mm, GOLD, 0.8)
    txt(c, '有　翼　之　暗', cx, 172 * mm, SONG, 24, FG, 0, 'center')
    txt(c, '人 物 设 定 集', cx, 160 * mm, HEI, 11, FG2, 2.0, 'center')
    txt(c, 'CHARACTER  ARCHIVE', cx, 150 * mm, NUM, 8, MUTED, 2.2, 'center')

    txt(c, '收录 19 名角色　立绘 380 张', cx, 128 * mm, HEI, 9, FG2, 1.0, 'center')
    txt(c, '插画为二次创作，风格参照 1990 年代日式轻小说插画',
        cx, 119 * mm, HEI, 8, MUTED, 0.4, 'center')
    txt(c, '人物档案整理自角色设定与人物画像章',
        cx, 110 * mm, HEI, 8, MUTED, 0.4, 'center')

    rule(c, ML, FOOT + 6 * mm, CW, LINE, 0.4)
    txt(c, str(page), PW - MR, FOOT, NUM, 8.5, MUTED)


# ------------------------------------------------------------------ 主流程
def main():
    os.makedirs(THUMB, exist_ok=True)
    print('立绘来源:', STORE)

    rows = _toc_rows()
    toc_pages = layout_toc(rows, (PH - MT - 30 * mm - 22 * mm))

    c = canvas.Canvas(OUT, pagesize=A4)
    c.setTitle('有翼之暗 人物设定集')
    c.setAuthor('有翼之暗 开发项目')
    c.setSubject('Character Archive / 无剧透版')

    page = 1
    page_cover(c, page);            c.showPage(); page += 1
    page_preface(c, page);          c.showPage(); page += 1
    for grp in toc_pages:
        page_toc(c, grp, page);     c.showPage(); page += 1

    for r in C.ROLES:
        page_hero(c, r, page);       c.showPage(); page += 1
        page_profile(c, r, page);    c.showPage(); page += 1
        page_gallery_a(c, r, page);  c.showPage(); page += 1
        page_gallery_b(c, r, page);  c.showPage(); page += 1

    page_colophon(c, page)
    c.save()
    print('saved:', OUT)
    print('pages: %d  (目录 %d 页)' % (page, len(toc_pages)))
    print('size : %.1f MB' % (os.path.getsize(OUT) / 1048576.0))


if __name__ == '__main__':
    main()
