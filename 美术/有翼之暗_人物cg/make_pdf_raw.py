# -*- coding: utf-8 -*-
"""人物设定集 PDF —— 原图无损内嵌版。

关键改动：
  初版把图 PIL 缩到列宽（约 160px）再嵌入 → 实际约 40dpi，极糊。
  本版：**不做任何预缩放，直接把原始 JPEG（1057×1400）嵌入 PDF**。
  reportlab 对 JPEG 走 direct embedding，直接写入原始字节流、不二次编码，
  因此内嵌的即原图本身（零重压缩损失）。

  实际有效分辨率：
    · 主视觉 84mm → 1057px / 3.31in ≈ 320 dpi
    · 大图    88mm → 1057px / 3.46in ≈ 305 dpi
    · 中号    43mm → 1057px / 1.69in ≈ 625 dpi
  均远超 300dpi 印刷标准，可任意放大查看。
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

sys.path.insert(0, '/data/workspace')
from pdf_content import ROLES

FONT_PATH = '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc'
pdfmetrics.registerFont(TTFont('WQY', FONT_PATH))
pdfmetrics.registerFont(TTFont('WQY-Bold', FONT_PATH))

DEST = '/data/workspace/pack/有翼之暗_立绘项目/05_现有立绘全量'
OUT = '/data/workspace/有翼之暗_人物设定集_无剧透版.pdf'

BG = colors.HexColor('#1a171c')
FG = colors.HexColor('#e8e0d0')
MUTED = colors.HexColor('#9c9384')
ACCENT = colors.HexColor('#c9a227')
LINE = colors.HexColor('#3a333c')

W, H = A4
LM = RM = 14 * mm
TM = 16 * mm
BM = 14 * mm
AV = W - LM - RM

# 显示尺寸（原图在每一个位置都 ≥300dpi，故无需预缩放）
IMG_W_MAIN = 84 * mm
IMG_W_BIG = 88 * mm
IMG_W_MID = 43 * mm

_ratio_cache = {}


def size_of(src):
    """原图宽高（带缓存）"""
    if src not in _ratio_cache:
        im = PILImage.open(src)
        _ratio_cache[src] = im.size
    return _ratio_cache[src]


def img(src, w_mm):
    """直接引用原图文件，不缩放、不重编码"""
    w, h = size_of(src)
    return RLImage(src, width=w_mm, height=w_mm * h / w)


def st(name, size, leading, color=FG, align=TA_LEFT, bold=False):
    return ParagraphStyle(name, fontName='WQY-Bold' if bold else 'WQY',
                          fontSize=size, leading=leading, textColor=color,
                          alignment=align, wordWrap='CJK')


S_TITLE = st('t', 22, 30, ACCENT, TA_CENTER, True)
S_SUB = st('s', 11, 17, MUTED, TA_CENTER)
S_NAME = st('n', 18, 25, ACCENT, TA_LEFT, True)
S_ROLE = st('r', 9.5, 14, MUTED)
S_LBL = st('l', 8.5, 13, ACCENT, TA_LEFT, True)
S_BODY = st('b', 8.8, 14.2, FG)
S_CAP = st('c', 7.5, 11, MUTED, TA_CENTER)
S_H2 = st('h2', 12, 18, ACCENT, TA_LEFT, True)
S_SEC = st('sec', 10, 15, ACCENT, TA_LEFT, True)


def on_page(canv, doc):
    canv.saveState()
    canv.setFillColor(BG)
    canv.rect(0, 0, W, H, stroke=0, fill=1)
    canv.setStrokeColor(LINE)
    canv.setLineWidth(0.4)
    canv.line(LM, H - TM + 5 * mm, W - RM, H - TM + 5 * mm)
    canv.setFont('WQY', 7.5)
    canv.setFillColor(MUTED)
    canv.drawString(LM, H - TM + 7 * mm, '《有翼之暗》人物设定集 · 无剧透版')
    canv.drawRightString(W - RM, H - TM + 7 * mm, '%d' % doc.page)
    canv.line(LM, BM - 4 * mm, W - RM, BM - 4 * mm)
    canv.drawString(LM, BM - 8 * mm,
                    '本册仅收录可公开的人物信息与立绘，不涉及任何剧情内容')
    canv.restoreState()


doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=LM, rightMargin=RM,
                      topMargin=TM, bottomMargin=BM,
                      title='有翼之暗 人物设定集（无剧透版）', author='立绘项目')
doc.addPageTemplates([PageTemplate(
    id='all', frames=[Frame(LM, BM, AV, H - TM - BM, id='n')], onPage=on_page)])

story = []

# ---------- 封面 ----------
story.append(Spacer(1, 40 * mm))
story.append(Paragraph('《有翼之暗》', S_TITLE))
story.append(Spacer(1, 4 * mm))
story.append(Paragraph('人 物 设 定 集', st('t2', 19, 26, FG, TA_CENTER, True)))
story.append(Spacer(1, 3 * mm))
story.append(Paragraph('无 剧 透 版', st('t3', 13, 20, ACCENT, TA_CENTER, True)))
story.append(Spacer(1, 12 * mm))
story.append(Paragraph('收录 19 位角色 · 380 张立绘 · 原图无损内嵌', S_SUB))
story.append(Spacer(1, 26 * mm))
story.append(Paragraph(
    '本册<font color="#c9a227">不含</font>任何剧情、事件相关内容。<br/>'
    '人物条目仅收录<font color="#c9a227">外观、服装、性格、言谈举止</font>等可公开信息；<br/>'
    '立绘一律<font color="#c9a227">只标编号、不标场景名</font>，以免涉及情节。<br/><br/>'
    '可放心在未读原作的情况下翻阅。', st('nb', 9.5, 17, MUTED, TA_CENTER)))
story.append(PageBreak())

# ---------- 目录 ----------
story.append(Paragraph('目 录', S_H2))
story.append(Spacer(1, 5 * mm))
t = Table([['%02d' % r['no'], r['name'], r['role']] for r in ROLES],
          colWidths=[14 * mm, 42 * mm, AV - 56 * mm])
t.setStyle(TableStyle([
    ('FONTNAME', (0, 0), (-1, -1), 'WQY'),
    ('FONTSIZE', (0, 0), (-1, -1), 9.5),
    ('TEXTCOLOR', (0, 0), (0, -1), ACCENT),
    ('TEXTCOLOR', (1, 0), (-1, -1), FG),
    ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ('TOPPADDING', (0, 0), (-1, -1), 5),
    ('LINEBELOW', (0, 0), (-1, -2), 0.3, LINE),
]))
story.append(t)
story.append(PageBreak())

# ---------- 角色 ----------
for r in ROLES:
    d = os.path.join(DEST, r['name'])
    files = sorted(glob.glob(os.path.join(d, '*.jpg')))

    # ===== 页 1：左文 右主视觉 =====
    head = [Paragraph('%02d　%s' % (r['no'], r['name']), S_NAME),
            Paragraph(r['role'], S_ROLE), Spacer(1, 2 * mm),
            Paragraph('一眼识别', S_LBL), Paragraph(r['tag'], S_BODY),
            Spacer(1, 3 * mm)]

    rows = []
    for lbl, val in [('年龄', r['age']), ('外貌', r['look']), ('服装', r['cloth']),
                     ('配色', r['color']), ('性格', r['mind']), ('言谈', r['talk']),
                     ('举止', r['act'])]:
        if val and val != '—':
            rows.append([Paragraph(lbl, S_LBL), Paragraph(val, S_BODY)])
    if r['note']:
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
    right = Table([[img(files[0], IMG_W_MAIN)], [Paragraph('立绘 01', S_CAP)]],
                  colWidths=[IMG_W_MAIN])
    right.setStyle(TableStyle([('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                               ('TOPPADDING', (0, 0), (-1, -1), 0)]))

    p1 = Table([[left, right]], colWidths=[88 * mm, IMG_W_MAIN + 6 * mm])
    p1.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'),
                            ('LEFTPADDING', (0, 0), (-1, -1), 0)]))
    story.append(KeepTogether(head))
    story.append(p1)
    story.append(PageBreak())

    # ===== 页 2：4 张大图（2×2）=====
    story.append(Paragraph('%s　立绘（一）' % r['name'], S_SEC))
    story.append(Spacer(1, 3 * mm))
    grid, cur = [], []
    for p in files[1:5]:
        num = os.path.basename(p).split('_')[1]
        cur.append([img(p, IMG_W_BIG), Paragraph('立绘 %s' % num, S_CAP)])
        if len(cur) == 2:
            grid.append(cur)
            cur = []
    if cur:
        while len(cur) < 2:
            cur.append([Spacer(1, 1), Paragraph('', S_CAP)])
        grid.append(cur)
    tt = Table(grid, colWidths=[IMG_W_BIG + 3 * mm] * 2)
    tt.setStyle(TableStyle([('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                            ('TOPPADDING', (0, 0), (-1, -1), 2)]))
    story.append(tt)
    story.append(PageBreak())

    # ===== 页 3：15 张中号（4 列）=====
    story.append(Paragraph('%s　立绘（二）' % r['name'], S_SEC))
    story.append(Spacer(1, 3 * mm))
    grid, cur = [], []
    for p in files[5:]:
        num = os.path.basename(p).split('_')[1]
        cur.append([img(p, IMG_W_MID), Paragraph(num, S_CAP)])
        if len(cur) == 4:
            grid.append(cur)
            cur = []
    if cur:
        while len(cur) < 4:
            cur.append([Spacer(1, 1), Paragraph('', S_CAP)])
        grid.append(cur)
    tt = Table(grid, colWidths=[IMG_W_MID + 1.5 * mm] * 4)
    tt.setStyle(TableStyle([('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                            ('TOPPADDING', (0, 0), (-1, -1), 2)]))
    story.append(tt)
    story.append(PageBreak())

# ---------- 封底 ----------
story.append(Spacer(1, 40 * mm))
story.append(Paragraph('— 完 —', st('e', 14, 22, ACCENT, TA_CENTER, True)))
story.append(Spacer(1, 10 * mm))
story.append(Paragraph(
    '本册内容以《有翼之暗》正文中的可公开信息为据。<br/>'
    '凡正文未明示者，均标注说明；凡涉及情节者，一概不录。<br/><br/>'
    '立绘均为原始文件内嵌（1057×1400，未作二次压缩），可放大查看。',
    st('ef', 9, 16, MUTED, TA_CENTER)))

doc.build(story)
print('saved:', OUT, '%.1f MB' % (os.path.getsize(OUT) / 1024 / 1024))
