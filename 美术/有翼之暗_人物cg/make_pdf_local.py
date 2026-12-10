# -*- coding: utf-8 -*-
"""《有翼之暗》人物设定集 · 无剧透版 PDF 生成脚本（本地版）

设计说明：
  改编自项目原始 make_pdf_raw.py（沙箱版），适配 Windows 本机：
    · 路径改为本地相对/绝对路径
    · 中文字体改用 Windows 自带 Microsoft YaHei / SimHei
    · 立绘取 05_现有立绘全量/，主视觉 01 为原图直接内嵌（reportlab JPEG 直引，
      不重编码，无损）

  版面（每角色 3 页）：
    页 1  左：文字条目（年龄/外貌/服装/配色/性格/言谈/举止/备注）  右：立绘 01 主视觉
    页 2  4 张大图（立绘 02–05，2×2）
    页 3  15 张中图（立绘 06–20，4 列）

  风格：暗调哥特（深紫黑底 + 米色字 + 暗金强调），呼应作品氛围。
"""
import os, sys, glob

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                                Spacer, Image as RLImage, Table, TableStyle,
                                PageBreak, KeepTogether)
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from PIL import Image as PILImage

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from pdf_content import ROLES

# ---------- 字体 ----------
FONT_CANDIDATES = [
    (r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\msyhbd.ttc'),
    (r'C:\Windows\Fonts\simhei.ttf', r'C:\Windows\Fonts\simhei.ttf'),
    (r'C:\Windows\Fonts\simsun.ttc', r'C:\Windows\Fonts\simsun.ttc'),
]
FONT_REG = FONT_BOLD = None
for reg, bold in FONT_CANDIDATES:
    if os.path.exists(reg):
        FONT_REG = reg
        FONT_BOLD = bold if os.path.exists(bold) else reg
        break
if not FONT_REG:
    raise SystemExit('未找到可用的中文字体')

pdfmetrics.registerFont(TTFont('CN', FONT_REG))
pdfmetrics.registerFont(TTFont('CN-Bold', FONT_BOLD))

STORE = os.path.join(BASE, '05_现有立绘全量')
# 优先使用去水印版（clean_watermark.py 产出）；不存在则回退原图
STORE_CLEAN = os.path.join(BASE, '17_立绘_去水印版')
if os.path.isdir(STORE_CLEAN) and glob.glob(os.path.join(STORE_CLEAN, '*', '*.jpg')):
    STORE = STORE_CLEAN
    print('立绘来源：去水印版 17_立绘_去水印版/')
else:
    print('立绘来源：原图 05_现有立绘全量/（未找到去水印版）')

OUT = os.path.join(os.path.dirname(BASE), '有翼之暗_人物设定集_无剧透版.pdf')

# ---------- 配色 ----------
BG     = colors.HexColor('#1a171c')   # 深紫黑
FG     = colors.HexColor('#e8e0d0')   # 米白
MUTED  = colors.HexColor('#9c9384')   # 灰褐
ACCENT = colors.HexColor('#c9a227')   # 暗金
LINE   = colors.HexColor('#3a333c')   # 分线

W, H = A4
LM = RM = 14 * mm
TM = 16 * mm
BM = 14 * mm
AV = W - LM - RM

IMG_W_MAIN = 84 * mm
IMG_W_BIG  = 88 * mm
IMG_W_MID  = 42 * mm

_size_cache = {}


def size_of(src):
    if src not in _size_cache:
        _size_cache[src] = PILImage.open(src).size
    return _size_cache[src]


def img(src, w_mm):
    w, h = size_of(src)
    return RLImage(src, width=w_mm, height=w_mm * h / w)


def st(name, size, leading, color=FG, align=TA_LEFT, bold=False):
    return ParagraphStyle(name, fontName='CN-Bold' if bold else 'CN',
                          fontSize=size, leading=leading, textColor=color,
                          alignment=align, wordWrap='CJK')


S_TITLE = st('t', 22, 30, ACCENT, TA_CENTER, True)
S_SUB   = st('s', 11, 17, MUTED, TA_CENTER)
S_NAME  = st('n', 18, 25, ACCENT, TA_LEFT, True)
S_ROLE  = st('r', 9.5, 14, MUTED)
S_LBL   = st('l', 8.5, 13, ACCENT, TA_LEFT, True)
S_BODY  = st('b', 8.8, 14.2, FG)
S_CAP   = st('c', 7.5, 11, MUTED, TA_CENTER)
S_H2    = st('h2', 12, 18, ACCENT, TA_LEFT, True)
S_SEC   = st('sec', 10, 15, ACCENT, TA_LEFT, True)
S_TOC   = st('toc', 9.5, 14, FG)

HEAD_LEFT = '《有翼之暗》人物设定集 · 无剧透版'
FOOT_LEFT = '本册仅收录可公开的人物信息与立绘，不涉及任何剧情内容'


def on_page(canv, doc):
    canv.saveState()
    canv.setFillColor(BG)
    canv.rect(0, 0, W, H, stroke=0, fill=1)
    canv.setStrokeColor(LINE)
    canv.setLineWidth(0.4)
    canv.line(LM, H - TM + 5 * mm, W - RM, H - TM + 5 * mm)
    canv.setFont('CN', 7.5)
    canv.setFillColor(MUTED)
    canv.drawString(LM, H - TM + 7 * mm, HEAD_LEFT)
    canv.drawRightString(W - RM, H - TM + 7 * mm, '%d' % doc.page)
    canv.line(LM, BM - 4 * mm, W - RM, BM - 4 * mm)
    canv.drawString(LM, BM - 8 * mm, FOOT_LEFT)
    canv.restoreState()


doc = BaseDocTemplate(
    OUT, pagesize=A4, leftMargin=LM, rightMargin=RM,
    topMargin=TM, bottomMargin=BM,
    title='有翼之暗 人物设定集（无剧透版）', author='立绘项目')
doc.addPageTemplates([PageTemplate(
    id='all', frames=[Frame(LM, BM, AV, H - TM - BM, id='n')], onPage=on_page)])

story = []

# ==================== 封面 ====================
story.append(Spacer(1, 38 * mm))
story.append(Paragraph('《有翼之暗》', S_TITLE))
story.append(Spacer(1, 4 * mm))
story.append(Paragraph('人 物 设 定 集',
                       st('t2', 19, 26, FG, TA_CENTER, True)))
story.append(Spacer(1, 3 * mm))
story.append(Paragraph('无 剧 透 版',
                       st('t3', 13, 20, ACCENT, TA_CENTER, True)))
story.append(Spacer(1, 10 * mm))
story.append(Paragraph('收录 19 位角色 · 每人 20 张立绘 · 原图无损内嵌', S_SUB))
story.append(Spacer(1, 24 * mm))
story.append(Paragraph(
    '本册<font color="#c9a227">不含</font>任何剧情、事件相关内容。<br/>'
    '人物条目仅收录<font color="#c9a227">外观、服装、性格、言谈举止</font>等可公开信息；<br/>'
    '立绘一律<font color="#c9a227">只标编号、不标场景名</font>，以免涉及情节。<br/><br/>'
    '可放心在未读原作的情况下翻阅。',
    st('nb', 9.5, 17, MUTED, TA_CENTER)))
story.append(PageBreak())

# ==================== 目录 ====================
story.append(Paragraph('目 录', S_H2))
story.append(Spacer(1, 5 * mm))
_toc = Table([['%02d' % r['no'], r['name'], r['role']] for r in ROLES],
             colWidths=[14 * mm, 42 * mm, AV - 56 * mm])
_toc.setStyle(TableStyle([
    ('FONTNAME', (0, 0), (-1, -1), 'CN'),
    ('FONTSIZE', (0, 0), (-1, -1), 9.5),
    ('TEXTCOLOR', (0, 0), (0, -1), ACCENT),
    ('TEXTCOLOR', (1, 0), (-1, -1), FG),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ('TOPPADDING', (0, 0), (-1, -1), 5),
    ('LINEBELOW', (0, 0), (-1, -2), 0.3, LINE),
]))
story.append(_toc)
story.append(PageBreak())

# ==================== 角色页 ====================
missing_report = []

for r in ROLES:
    d = os.path.join(STORE, r['name'])
    files = sorted(glob.glob(os.path.join(d, '*.jpg')))
    if len(files) != 20:
        missing_report.append('%s: %d 张' % (r['name'], len(files)))

    # ---------- 页 1：左文 右主视觉 ----------
    head = [Paragraph('%02d　%s' % (r['no'], r['name']), S_NAME),
            Paragraph(r['role'], S_ROLE),
            Spacer(1, 2 * mm),
            Paragraph('一眼识别', S_LBL),
            Paragraph(r['tag'], S_BODY),
            Spacer(1, 3 * mm)]

    rows = []
    for lbl, key in [('年龄', 'age'), ('外貌', 'look'), ('服装', 'cloth'),
                     ('配色', 'color'), ('性格', 'mind'), ('言谈', 'talk'),
                     ('举止', 'act')]:
        val = r.get(key, '')
        if val and val != '—':
            rows.append([Paragraph(lbl, S_LBL), Paragraph(val, S_BODY)])
    if r.get('note'):
        rows.append([Paragraph('备注', S_LBL),
                     Paragraph(r['note'], st('nb2', 8.8, 14.2, ACCENT))])

    tb = Table(rows, colWidths=[15 * mm, 73 * mm])
    tb.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('LINEBELOW', (0, 0), (-1, -2), 0.3, LINE),
    ]))

    left = Table([[tb]], colWidths=[88 * mm])
    if files:
        right = Table([[img(files[0], IMG_W_MAIN)],
                       [Paragraph('立绘 01', S_CAP)]],
                      colWidths=[IMG_W_MAIN])
        right.setStyle(TableStyle([('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                   ('TOPPADDING', (0, 0), (-1, -1), 0)]))
    else:
        right = Spacer(IMG_W_MAIN, 10 * mm)

    p1 = Table([[left, right]], colWidths=[88 * mm, IMG_W_MAIN + 6 * mm])
    p1.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'),
                            ('LEFTPADDING', (0, 0), (-1, -1), 0)]))
    story.append(KeepTogether(head))
    story.append(p1)
    story.append(PageBreak())

    # ---------- 页 2：4 张大图（2×2）----------
    story.append(Paragraph('%s　立绘（一）' % r['name'], S_SEC))
    story.append(Spacer(1, 3 * mm))
    grid, cur = [], []
    for p in files[1:5]:
        num = os.path.basename(p).split('_')[1]
        cur.append([img(p, IMG_W_BIG), Paragraph('立绘 %s' % num, S_CAP)])
        if len(cur) == 2:
            grid.append(cur); cur = []
    if cur:
        while len(cur) < 2:
            cur.append([Spacer(1, 1), Paragraph('', S_CAP)])
        grid.append(cur)
    if grid:
        tt = Table(grid, colWidths=[IMG_W_BIG + 3 * mm] * 2)
        tt.setStyle(TableStyle([('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                                ('TOPPADDING', (0, 0), (-1, -1), 2)]))
        story.append(tt)
    story.append(PageBreak())

    # ---------- 页 3：15 张中图（4 列）----------
    story.append(Paragraph('%s　立绘（二）' % r['name'], S_SEC))
    story.append(Spacer(1, 3 * mm))
    grid, cur = [], []
    for p in files[5:]:
        num = os.path.basename(p).split('_')[1]
        cur.append([img(p, IMG_W_MID), Paragraph(num, S_CAP)])
        if len(cur) == 4:
            grid.append(cur); cur = []
    if cur:
        while len(cur) < 4:
            cur.append([Spacer(1, 1), Paragraph('', S_CAP)])
        grid.append(cur)
    if grid:
        tt = Table(grid, colWidths=[IMG_W_MID + 1.5 * mm] * 4)
        tt.setStyle(TableStyle([('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                                ('TOPPADDING', (0, 0), (-1, -1), 2)]))
        story.append(tt)
    story.append(PageBreak())

# ==================== 封底 ====================
story.append(Spacer(1, 40 * mm))
story.append(Paragraph('— 完 —', st('e', 14, 22, ACCENT, TA_CENTER, True)))
story.append(Spacer(1, 10 * mm))
story.append(Paragraph(
    '本册内容以《有翼之暗》正文中的可公开信息为据。<br/>'
    '凡正文未明示者，均标注说明；凡涉及情节者，一概不录。<br/><br/>'
    '立绘均为原始文件内嵌，未作二次压缩，可放大查看。',
    st('ef', 9, 16, MUTED, TA_CENTER)))

doc.build(story)

print('saved:', OUT)
print('size: %.1f MB' % (os.path.getsize(OUT) / 1024 / 1024))
print('pages:', doc.page)
if missing_report:
    print('⚠️ 张数异常:', missing_report)
else:
    print('✅ 19 角色立绘均为 20 张')
