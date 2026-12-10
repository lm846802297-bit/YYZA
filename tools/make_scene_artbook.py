# -*- coding: utf-8 -*-
"""
《有翼之暗》场景美术集 PDF

内容：
  卷一 · 苍鸦城诸空间（CSV 映射 348 张，按空间分组）
  卷二 · 地形·宅外·室内·变体（新批 169 张）
  卷三 · 雾中人影（CG 42 张）

版式（复用人物设定集的排版体系）：
  封面 → 凡例 → 目次 → 各卷图集 → 后记
  图集页 = 3 列 × 4 行 = 12 张/页（16:9 横构图）
"""
import os, re, sys, glob, csv
import numpy as np
import cv2

sys.stdout.reconfigure(encoding='utf-8')

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

# ================================================================ 路径
HERE  = os.path.dirname(os.path.abspath(__file__))
ROOT  = os.path.dirname(HERE)
CLEAN_BG = os.path.join(ROOT, '美术', '有翼之暗_BG', 'images_clean')
CLEAN_CG = os.path.join(ROOT, '美术', 'CG')
CSV_MAP  = os.path.join(ROOT, 'design', 'art-bible', 'bg_命名映射表_354.csv')
THUMB    = os.path.join(HERE, '_scene_thumbs')
OUT      = os.path.join(ROOT, '美术', '有翼之暗_场景美术集.pdf')

# ================================================================ 配色
BG    = HexColor('#0f1216')
FG    = HexColor('#e7e2d8')
FG2   = HexColor('#b9b3a7')
MUTED = HexColor('#7d7a74')
GOLD  = HexColor('#b08d57')
LINE  = HexColor('#2b323b')

# ================================================================ 字体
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

# ================================================================ 版心
PW, PH = A4
ML, MR = 16 * mm, 16 * mm
CW = PW - ML - MR
MT = 14 * mm
TOP = PH - MT
FOOT = 12 * mm

NO_START = '，。、；：？！）」』】》…·%,.;:?!'

# ================================================================ 工具
def wrap(text, font, size, maxw, cs=0.0):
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
    yy = y
    for ln in wrap(s, font, size, maxw, cs):
        txt(c, ln, x, yy, font, size, col, cs)
        yy -= lead
    return yy


def rule(c, x, y, w, col=LINE, wd=0.5):
    c.setStrokeColor(col)
    c.setLineWidth(wd)
    c.line(x, y, x + w, y)


def bg_fill(c):
    c.setFillColor(BG)
    c.rect(-5 * mm, -5 * mm, PW + 10 * mm, PH + 10 * mm, stroke=0, fill=1)


def imread_u(path):
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite_u(path, img, q=88):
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
            _SZ[path] = (im.shape[1], im.shape[0]) if im is not None else (1920, 1080)
    return _SZ[path]


def ensure_thumb(src, width, tag):
    iw, ih = isize(src)
    if iw <= width:
        return src
    dst_dir = os.path.join(THUMB, tag)
    os.makedirs(dst_dir, exist_ok=True)
    base = os.path.basename(src)
    dst = os.path.join(dst_dir, base)
    if os.path.exists(dst):
        return dst
    im = imread_u(src)
    if im is None:
        return src
    h = int(round(im.shape[0] * width / im.shape[1]))
    im = cv2.resize(im, (width, h), interpolation=cv2.INTER_AREA)
    imwrite_u(dst, im, 88)
    return dst


def fit_cover(iw, ih, bw, bh):
    s = max(bw / iw, bh / ih)
    w, h = iw * s, ih * s
    return (bw - w) / 2, (bh - h) / 2, w, h


def fit_contain(iw, ih, bw, bh):
    s = min(bw / iw, bh / ih)
    w, h = iw * s, ih * s
    return (bw - w) / 2, (bh - h) / 2, w, h


def truncate(c, s, font, size, maxw, cs=0.0):
    """截断字符串使其宽度不超过 maxw。"""
    if not s:
        return s
    while pdfmetrics.stringWidth(s, font, size) + cs * len(s) > maxw:
        s = s[:-1]
    return s


# ================================================================ 数据收集

def load_csv_map():
    """从 CSV 读取 源文件 → (空间, 编号, 内容描述)。"""
    mapping = {}
    if not os.path.exists(CSV_MAP):
        return mapping
    with open(CSV_MAP, encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            src = row.get('源文件', '').strip()
            if not src:
                continue
            # clean 版是 .jpg，CSV 里是 .png
            key = src.replace('.png', '.jpg')
            mapping[key] = {
                'space': row.get('空间', '').strip(),
                'no': row.get('编号', '').strip(),
                'desc': row.get('内容描述', '').strip(),
            }
    return mapping


def collect_bg():
    """收集 BG 根目录 + 子目录所有 clean 图。"""
    # 根目录
    root_files = sorted(glob.glob(os.path.join(CLEAN_BG, '*.jpg')))
    # 子目录
    sub_files = {}
    for d in sorted(os.listdir(CLEAN_BG)):
        p = os.path.join(CLEAN_BG, d)
        if os.path.isdir(p):
            sub_files[d] = sorted(glob.glob(os.path.join(p, '*.jpg')))
    return root_files, sub_files


def collect_cg():
    """收集 CG 根 + 子目录。"""
    root_files = sorted(glob.glob(os.path.join(CLEAN_CG, '*.jpg')))
    sub_files = {}
    for d in sorted(os.listdir(CLEAN_CG)):
        p = os.path.join(CLEAN_CG, d)
        if os.path.isdir(p):
            sub_files[d] = sorted(glob.glob(os.path.join(p, '*.jpg')))
    return root_files, sub_files


def parse_filename(stem):
    """从文件名提取 (前缀标签, 编号, 描述)。

    例：'01_苍鸦城外观' → ('', '01', '苍鸦城外观')
        'T01_地形_来路_九曲八弯' → ('T', 'T01', '地形·来路·九曲八弯')
        'R01_人影_哈尔滨雪夜' → ('R', 'R01', '人影·哈尔滨雪夜')
    """
    m = re.match(r'^([A-Z]?)(\d+[a-z]?)_(.+)$', stem)
    if m:
        prefix = m.group(1)
        no = m.group(2)
        desc = m.group(3).replace('_', '·')
        return prefix, no, desc
    return '', stem[:4], stem


def build_groups():
    """构建分组数据，返回 (groups, cover_candidates)。

    groups: [
        {
            'vol': 'I',
            'vol_title': '苍鸦城诸空间',
            'sections': [
                {'name': '空间名', 'images': [(no, desc, path), ...]},
                ...
            ]
        },
        ...
    ]
    """
    csv_map = load_csv_map()
    bg_root, bg_sub = collect_bg()
    cg_root, cg_sub = collect_cg()

    # ---- 卷一：CSV 映射的空间 ----
    space_images = {}  # space → [(no, desc, path)]
    csv_keys = set()
    for f in bg_root:
        base = os.path.basename(f)
        if base in csv_map:
            info = csv_map[base]
            csv_keys.add(base)
            sp = info['space'] or '未分类'
            desc = info['desc']
            # 截断描述到合理长度
            if len(desc) > 50:
                desc = desc[:48] + '…'
            space_images.setdefault(sp, []).append((info['no'], desc, f))

    # 排序：按编号数字
    def space_sort_key(sp_name):
        items = space_images.get(sp_name, [])
        if items:
            m = re.match(r'^(\d+)', items[0][0])
            return int(m.group(1)) if m else 999
        return 999

    sorted_spaces = sorted(space_images.keys(), key=space_sort_key)
    vol1_sections = []
    for sp in sorted_spaces:
        imgs = sorted(space_images[sp], key=lambda t: t[0])
        vol1_sections.append({'name': sp, 'images': imgs})

    # ---- 卷二：新批补充（根目录未映射 + 子目录） ----
    vol2_sections = []

    # 2a: 补充变体（根目录未映射、数字编号开头、非 N/T/V/X 前缀）
    extras = []
    for f in bg_root:
        base = os.path.basename(f)
        if base not in csv_map and base not in csv_keys:
            stem = os.path.splitext(base)[0]
            prefix, no, desc = parse_filename(stem)
            if prefix == '':
                extras.append((no, desc, f))
    if extras:
        extras.sort(key=lambda t: t[0])
        vol2_sections.append({'name': '补充变体', 'images': extras})

    # 2b-2e: N/T/V/X/S 前缀图（根目录 + 子目录合并去重）
    prefix_sections = [
        ('T', '地形外景'),
        ('X', '宅外场景'),
        ('N', '室内新补'),
        ('V', '昼夜变体'),
        ('S', '回忆场景'),
    ]
    for prefix, section_name in prefix_sections:
        seen = set()
        imgs = []
        # 根目录
        for f in bg_root:
            base = os.path.basename(f)
            stem = os.path.splitext(base)[0]
            m = re.match(r'^([A-Z])(\d+)', stem)
            if m and m.group(1) == prefix and base not in seen:
                seen.add(base)
                _, no, desc = parse_filename(stem)
                imgs.append((no, desc, f))
        # 子目录
        for d, files in bg_sub.items():
            for f in files:
                base = os.path.basename(f)
                if base in seen:
                    continue
                stem = os.path.splitext(base)[0]
                m = re.match(r'^([A-Z])(\d+)', stem)
                if m and m.group(1) == prefix:
                    seen.add(base)
                    _, no, desc = parse_filename(stem)
                    imgs.append((no, desc, f))
        if imgs:
            imgs.sort(key=lambda t: t[0])
            vol2_sections.append({'name': section_name, 'images': imgs})

    # ---- 卷三：雾中人影（CG 雾中人影版 + BG 根目录 R 前缀图） ----
    fog_images = []
    fog_seen = set()
    # 先收 BG 根目录 R 前缀
    for f in bg_root:
        base = os.path.basename(f)
        stem = os.path.splitext(base)[0]
        m = re.match(r'^R(\d+)', stem)
        if m and base not in fog_seen:
            fog_seen.add(base)
            stem_clean = re.sub(r'^R(\d+)_R\1_', r'R\1_', stem)
            _, no, desc = parse_filename(stem_clean)
            fog_images.append((no, desc, f))
    # 再收 CG 雾中人影版
    fog_sub = cg_sub.get('雾中人影版', [])
    for f in fog_sub:
        base = os.path.basename(f)
        if base in fog_seen:
            continue
        fog_seen.add(base)
        stem = os.path.splitext(base)[0]
        stem_clean = re.sub(r'^R(\d+)_R\1_', r'R\1_', stem)
        _, no, desc = parse_filename(stem_clean)
        fog_images.append((no, desc, f))
    fog_images.sort(key=lambda t: t[0])

    # ---- 卷四：关键 CG ----
    cg_key = []
    for f in cg_root:
        base = os.path.basename(f)
        stem = os.path.splitext(base)[0]
        cg_key.append((stem, '关键 CG', f))

    groups = [
        {
            'vol': 'I',
            'vol_title': '苍鸦城诸空间',
            'vol_en': 'THE HAUNTED ESTATE',
            'sections': vol1_sections,
        },
        {
            'vol': 'II',
            'vol_title': '地形·宅外·室内·变体·回忆',
            'vol_en': 'LANDSCAPES & VARIATIONS',
            'sections': vol2_sections,
        },
        {
            'vol': 'III',
            'vol_title': '雾中人影',
            'vol_en': 'SILHOUETTES IN FOG',
            'sections': [{'name': '雾中人影', 'images': fog_images}],
        },
    ]

    # 封面候选：选一张大气的外景图
    cover_candidates = [f for f in bg_root
                        if '苍鸦城' in os.path.basename(f) and 'dusk' not in os.path.basename(f).lower()]
    if not cover_candidates:
        cover_candidates = bg_root[:3]

    return groups, cover_candidates


# ================================================================ 封面
def page_cover(c, page, cover_path):
    bg_fill(c)
    path = ensure_thumb(cover_path, 1600, 'cover')
    iw, ih = isize(path)
    bw, bh = PW + 6 * mm, PH + 6 * mm
    dx, dy, w, h = fit_cover(iw, ih, bw, bh)
    c.drawImage(path, -3 * mm + dx, -3 * mm + dy, w, h, mask='auto')

    # 底部遮罩
    c.setFillColor(BG)
    c.setFillAlpha(0.65)
    c.rect(-3 * mm, -3 * mm, PW + 6 * mm, 75 * mm, stroke=0, fill=1)
    c.setFillAlpha(1.0)

    # 细金框
    c.setStrokeColor(GOLD)
    c.setFillAlpha(0.45)
    c.setLineWidth(0.6)
    c.rect(10 * mm, 10 * mm, PW - 20 * mm, PH - 20 * mm, stroke=1, fill=0)
    c.setFillAlpha(1.0)

    cx = PW / 2
    txt(c, '有　翼　之　暗', cx, 252 * mm, SONG, 33, FG, 0, 'center')
    rule(c, cx - 30 * mm, 242 * mm, 60 * mm, GOLD, 0.7)
    txt(c, '场 景 美 术 集', cx, 230 * mm, HEI, 12.5, FG2, 2.0, 'center')
    txt(c, 'SCENE  ARTBOOK', cx, 220 * mm, NUM, 8.5, MUTED, 2.2, 'center')

    rule(c, cx - 8 * mm, 62 * mm, 16 * mm, GOLD, 0.7)
    txt(c, '苍鸦城 · 雾中人影', cx, 52 * mm, HEI, 10, FG2, 1.6, 'center')
    txt(c, '513  BACKGROUNDS   ·   42  SILHOUETTES   ·   536  PLATES',
        cx, 44 * mm, NUM, 7, MUTED, 1.4, 'center')
    txt(c, '本册收录场景环境、天气变体与雾中人影。',
        cx, 32 * mm, HEI, 7.5, MUTED, 0.3, 'center')


# ================================================================ 凡例
def page_preface(c, page):
    bg_fill(c)
    rule(c, ML, TOP, CW, GOLD, 0.8)
    txt(c, '凡例', ML, TOP - 11 * mm, SONG, 20, FG)
    txt(c, 'HOW  TO  READ', ML + 20 * mm, TOP - 10 * mm, NUM, 8, MUTED, 2.0)

    y = TOP - 32 * mm
    items = [
        ('收录范围',
         '本册收录《有翼之暗》全部场景美术资产：\n'
         '513 张背景环境图（含天气变体与叙事事件）、42 张雾中人影 CG。\n'
         '共 536 张。所有图片均已去除生成水印。'),
        ('卷一 · 苍鸦城诸空间',
         '按空间分组——同一场景的所有常态、天气变体、叙事事件、衰败状态集中呈现。\n'
         '共 98 个空间，348 张图。空间按编号顺序排列。'),
        ('卷二 · 地形·宅外·室内·变体·回忆',
         '新批补充图，按地形外景、宅外场景、室内新补、昼夜变体、回忆场景五组编排。\n'
         '共 146 张图。'),
        ('卷三 · 雾中人影',
         'CG 系列中的人影剪影图，共 42 张。\n'
         '涵盖哈尔滨雪夜、琴房、牢房、池塘、送葬、石阶、礼拜堂、尖塔、中庭、走廊等场景。'),
        ('版式',
         '图集页为 3 列 × 4 行 = 12 张/页。每图附编号与场景简述。\n'
         '图片按 16:9 比例显示，原图为 1920×1080 或 3:2 分辨率。'),
    ]
    for title, body in items:
        rule(c, ML, y, 12 * mm, GOLD, 0.8)
        y -= 6.5 * mm
        txt(c, title, ML, y, HEIB, 10, GOLD)
        y -= 7.5 * mm
        y = para(c, body, ML, y, HEI, 8.5, 12.5, CW - 4 * mm, FG2)
        y -= 9 * mm

    foot(c, page)


def foot(c, page, show=True):
    if not show:
        return
    rule(c, ML, FOOT + 5 * mm, CW, LINE, 0.4)
    txt(c, str(page), PW - MR, FOOT, NUM, 8.5, MUTED)


# ================================================================ 目次
def page_toc(c, groups, page):
    bg_fill(c)
    rule(c, ML, TOP, CW, GOLD, 0.8)
    txt(c, '目次', ML, TOP - 11 * mm, SONG, 20, FG)
    txt(c, 'CONTENTS', ML + 20 * mm, TOP - 10 * mm, NUM, 8, MUTED, 2.0)

    y = TOP - 28 * mm
    for g in groups:
        total = sum(len(s['images']) for s in g['sections'])
        rule(c, ML, y, CW, LINE, 0.5)
        y -= 5 * mm
        txt(c, '%s　%s' % (g['vol'], g['vol_title']), ML, y, HEIB, 10.5, FG)
        txt(c, '%d 张' % total, PW - MR, y, NUM, 8.5, GOLD, 0.5, 'right')
        txt(c, g['vol_en'], PW - MR, y - 4.5 * mm, NUM, 6.5, MUTED, 1.5, 'right')
        y -= 8 * mm
        for s in g['sections']:
            txt(c, '　%s' % s['name'], ML + 4 * mm, y, HEI, 8, FG2)
            txt(c, '%d' % len(s['images']), PW - MR, y, NUM, 7.5, MUTED, 0.3, 'right')
            y -= 5.5 * mm
        y -= 3 * mm
    foot(c, page)


# ================================================================ 卷首分隔页
def page_vol_divider(c, g, page):
    bg_fill(c)
    cx = PW / 2
    rule(c, cx - 16 * mm, 195 * mm, 32 * mm, GOLD, 0.8)
    txt(c, g['vol'], cx, 178 * mm, NUMB, 42, GOLD, 0, 'center')
    rule(c, cx - 20 * mm, 168 * mm, 40 * mm, GOLD, 0.5)
    txt(c, g['vol_title'], cx, 152 * mm, SONG, 22, FG, 0, 'center')
    txt(c, g['vol_en'], cx, 140 * mm, NUM, 8.5, MUTED, 2.0, 'center')

    total = sum(len(s['images']) for s in g['sections'])
    txt(c, '%d 个场景　%d 张图' % (len(g['sections']), total),
        cx, 118 * mm, HEI, 9, FG2, 1.0, 'center')

    rule(c, cx - 8 * mm, 90 * mm, 16 * mm, GOLD, 0.6)
    foot(c, page)


# ================================================================ 图集页
COLS = 3
ROWS = 4
CELL_W = (CW - 4 * mm * (COLS - 1)) / COLS
CELL_H = CELL_W * 9 / 16  # 16:9
CAP_H = 4.5 * mm
RGAP = 4.5 * mm


def page_gallery(c, title, items, page, subtitle=''):
    """items: [(no, desc, path)]，最多 12 张。"""
    bg_fill(c)
    # 页眉
    rule(c, ML, TOP, CW, GOLD, 0.6)
    txt(c, title, ML, TOP - 8.5 * mm, HEIB, 12, FG)
    if subtitle:
        txt(c, subtitle, PW - MR, TOP - 8 * mm, HEI, 8, MUTED, 0.3, 'right')
    rule(c, ML, TOP - 12 * mm, CW, LINE, 0.4)

    y = TOP - 17 * mm

    for i, (no, desc, path) in enumerate(items):
        col_idx = i % COLS
        row_idx = i // COLS
        cx = ML + col_idx * (CELL_W + 4 * mm)
        cy = y - row_idx * (CELL_H + CAP_H + RGAP)

        p = ensure_thumb(path, 700, 'gallery')
        iw, ih = isize(p)
        dx, dy, w, h = fit_contain(iw, ih, CELL_W, CELL_H)
        c.drawImage(p, cx + dx, cy - CELL_H + dy, w, h, mask='auto')
        c.setStrokeColor(LINE)
        c.setLineWidth(0.35)
        c.rect(cx, cy - CELL_H, CELL_W, CELL_H, stroke=1, fill=0)

        # 图注
        cap_y = cy - CELL_H - 3.2 * mm
        txt(c, no, cx, cap_y, NUM, 6.5, GOLD)
        cap = truncate(c, desc, HEI, 6.5, CELL_W - 14 * mm, 0.15)
        txt(c, cap, cx + 13 * mm, cap_y, HEI, 6.5, MUTED, 0.15)

    foot(c, page)


# ================================================================ 后记
def page_colophon(c, page, total_bg, total_cg):
    bg_fill(c)
    cx = PW / 2
    rule(c, cx - 14 * mm, 200 * mm, 28 * mm, GOLD, 0.8)
    txt(c, '有　翼　之　暗', cx, 182 * mm, SONG, 24, FG, 0, 'center')
    txt(c, '场 景 美 术 集', cx, 170 * mm, HEI, 11, FG2, 2.0, 'center')
    txt(c, 'SCENE  ARTBOOK', cx, 160 * mm, NUM, 8, MUTED, 2.2, 'center')

    txt(c, '背景 %d 张　CG %d 张　合计 %d 张' % (total_bg, total_cg, total_bg + total_cg),
        cx, 136 * mm, HEI, 9, FG2, 1.0, 'center')
    txt(c, '插画为二次创作，风格参照 1990 年代日式轻小说插画',
        cx, 126 * mm, HEI, 8, MUTED, 0.4, 'center')
    txt(c, '场景分类依据 bg_命名映射表与美术目录结构',
        cx, 118 * mm, HEI, 8, MUTED, 0.4, 'center')
    txt(c, '所有图片已去除生成水印',
        cx, 110 * mm, HEI, 8, MUTED, 0.4, 'center')

    rule(c, cx - 10 * mm, 85 * mm, 20 * mm, GOLD, 0.5)
    txt(c, '《有翼之暗》开发项目 · 美术部',
        cx, 75 * mm, HEI, 8, FG2, 0.5, 'center')

    rule(c, ML, FOOT + 5 * mm, CW, LINE, 0.4)
    txt(c, str(page), PW - MR, FOOT, NUM, 8.5, MUTED)


# ================================================================ 主流程
def main():
    os.makedirs(THUMB, exist_ok=True)
    groups, cover_candidates = build_groups()

    total_bg = sum(len(s['images']) for g in groups for s in g['sections']
                   if g['vol'] in ('I', 'II'))
    total_cg = sum(len(s['images']) for g in groups for s in g['sections']
                   if g['vol'] in ('III',))

    print('卷一空间数:', len(groups[0]['sections']),
          '总图数:', sum(len(s['images']) for s in groups[0]['sections']))
    print('卷二分组数:', len(groups[1]['sections']),
          '总图数:', sum(len(s['images']) for s in groups[1]['sections']))
    print('卷三图数:', len(groups[2]['sections'][0]['images']))
    print('BG 合计:', total_bg, 'CG 合计:', total_cg)

    cover = cover_candidates[0]
    print('封面图:', os.path.basename(cover))

    c = canvas.Canvas(OUT, pagesize=A4)
    c.setTitle('有翼之暗 场景美术集')
    c.setAuthor('有翼之暗 开发项目')
    c.setSubject('Scene Artbook')

    page = 1
    page_cover(c, page, cover);        c.showPage(); page += 1
    page_preface(c, page);             c.showPage(); page += 1
    page_toc(c, groups, page);         c.showPage(); page += 1

    for g in groups:
        page_vol_divider(c, g, page);  c.showPage(); page += 1
        for s in g['sections']:
            imgs = s['images']
            title = '%s　%s' % (g['vol'], s['name'])
            subtitle = '%d 张' % len(imgs)
            # 按 12 张/页切分
            for i in range(0, len(imgs), COLS * ROWS):
                batch = imgs[i:i + COLS * ROWS]
                sub = subtitle
                if len(imgs) > COLS * ROWS:
                    sub += '　%d/%d' % (i // (COLS * ROWS) + 1,
                                         (len(imgs) + COLS * ROWS - 1) // (COLS * ROWS))
                page_gallery(c, title, batch, page, sub)
                c.showPage()
                page += 1

    page_colophon(c, page, total_bg, total_cg)
    c.save()

    print('saved:', OUT)
    print('pages: %d' % page)
    print('size : %.1f MB' % (os.path.getsize(OUT) / 1048576.0))


if __name__ == '__main__':
    main()
