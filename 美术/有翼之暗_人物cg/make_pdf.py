# -*- coding: utf-8 -*-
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
TMP = '/data/workspace/tmp_pdf'
os.makedirs(TMP, exist_ok=True)

BG = colors.HexColor('#1a171c')
FG = colors.HexColor('#e8e0d0')
MUTED = colors.HexColor('#9c9384')
ACCENT = colors.HexColor('#c9a227')
LINE = colors.HexColor('#3a333c')

W, H = A4
LM = RM = 16 * mm
TM = 18 * mm
BM = 16 * mm


def st(name, size, leading, color=FG, align=TA_LEFT, bold=False):
    return ParagraphStyle(name, fontName='WQY-Bold' if bold else 'WQY',
                          fontSize=size, leading=leading, textColor=color,
                          alignment=align, wordWrap='CJK')


S_TITLE = st('t', 22, 30, ACCENT, TA_CENTER, True)
S_SUB = st('s', 11, 17, MUTED, TA_CENTER)
S_NAME = st('n', 17, 24, ACCENT, TA_LEFT, True)
S_ROLE = st('r', 9.5, 14, MUTED)
S_LBL = st('l', 8.5, 13, ACCENT, TA_LEFT, True)
S_BODY = st('b', 8.8, 14.2, FG)
S_CAP = st('c', 7.5, 11, MUTED, TA_CENTER)
S_H2 = st('h2', 12, 18, ACCENT, TA_LEFT, True)
S_INFO = st('i', 9, 15, FG)


def on_page(canv, doc):
    canv.saveState()
    canv.setFillColor(BG)
    canv.rect(0, 0, W, H, stroke=0, fill=1)
    canv.setStrokeColor(LINE)
    canv.setLineWidth(0.4)
    canv.line(LM, H - TM + 6 * mm, W - RM, H - TM + 6 * mm)
    canv.setFont('WQY', 7.5)
    canv.setFillColor(MUTED)
    canv.drawString(LM, H - TM + 8 * mm, '《有翼之暗》人物设定集 · 无剧透版')
    canv.drawRightString(W - RM, H - TM + 8 * mm, '%d' % doc.page)
    canv.line(LM, BM - 4 * mm, W - RM, BM - 4 * mm)
    canv.drawString(LM, BM - 8 * mm, '本册仅收录可公开的人物信息与立绘，不涉及任何剧情内容')
    canv.restoreState()


doc = BaseDocTemplate(OUT, pagesize=A4,
                      leftMargin=LM, rightMargin=RM, topMargin=TM, bottomMargin=BM,
                      title='有翼之暗 人物设定集（无剧透版）',
                      author='立绘项目')
frame = Frame(LM, BM, W - LM - RM, H - TM - BM, id='n')
doc.addPageTemplates([PageTemplate(id='all', frames=[frame], onPage=on_page)])

story = []
AV = W - LM - RM

# ---------- 封面 ----------
story.append(Spacer(1, 46 * mm))
story.append(Paragraph('《有翼之暗》', S_TITLE))
story.append(Spacer(1, 4 * mm))
story.append(Paragraph('人 物 设 定 集', st('t2', 19, 26, FG, TA_CENTER, True)))
story.append(Spacer(1, 3 * mm))
story.append(Paragraph('无 剧 透 版', st('t3', 13, 20, ACCENT, TA_CENTER, True)))
story.append(Spacer(1, 14 * mm))
story.append(Paragraph('收录 19 位角色 · 380 张立绘', S_SUB))
story.append(Spacer(1, 30 * mm))

notice = ('本册<font color="#c9a227">不含</font>任何剧情、事件、真相相关内容。<br/>'
          '人物条目仅收录<font color="#c9a227">外观、服装、性格、言谈举止</font>等可公开信息；<br/>'
          '立绘一律<font color="#c9a227">只标编号、不标场景名</font>，以免涉及情节。<br/><br/>'
          '可放心在未读原作的情况下翻阅。')
story.append(Paragraph(notice, st('nb', 9.5, 17, MUTED, TA_CENTER)))
story.append(PageBreak())

# ---------- 目录 ----------
story.append(Paragraph('目 录', S_H2))
story.append(Spacer(1, 5 * mm))
data = []
for r in ROLES:
    data.append(['%02d' % r['no'], r['name'], r['role']])
t = Table(data, colWidths=[14 * mm, 42 * mm, AV - 56 * mm])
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

# ---------- 角色页 ----------
for r in ROLES:
    blocks = []
    blocks.append(Paragraph('%02d　%s' % (r['no'], r['name']), S_NAME))
    blocks.append(Paragraph(r['role'], S_ROLE))
    blocks.append(Spacer(1, 3 * mm))

    # 一眼识别
    blocks.append(Paragraph('一眼识别', S_LBL))
    blocks.append(Paragraph(r['tag'], S_BODY))
    blocks.append(Spacer(1, 3 * mm))

    # 立绘：6 张，不标场景名
    d = os.path.join(DEST, r['name'])
    files = sorted(glob.glob(os.path.join(d, '*.jpg')))
    picks = files[:6]
    if picks:
        cols = 3
        cw = (AV - 8 * mm) / cols
        rows = []
        cur = []
        for i, p in enumerate(picks):
            tmp = os.path.join(TMP, '%s_%d.jpg' % (r['name'], i))
            im = PILImage.open(p).convert('RGB')
            tw = int(cw)
            th = int(cw * im.height / im.width)
            im.resize((tw, th), PILImage.LANCZOS).save(tmp, 'JPEG', quality=82)
            num = os.path.basename(p).split('_')[1]
            cell = [RLImage(tmp, width=cw, height=th),
                    Paragraph('立绘 %s' % num, S_CAP)]
            cur.append(cell)
            if len(cur) == cols:
                rows.append(cur)
                cur = []
        if cur:
            while len(cur) < cols:
                cur.append([Spacer(1, 1), ''])
            rows.append(cur)
        tt = Table(rows, colWidths=[cw + 2 * mm] * cols)
        tt.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('LEFTPADDING', (0, 0), (-1, -1), 2),
            ('RIGHTPADDING', (0, 0), (-1, -1), 2),
        ]))
        blocks.append(tt)
        blocks.append(Spacer(1, 4 * mm))

    # 设定表
    def row(label, val):
        if not val or val == '—':
            return None
        return [Paragraph(label, S_LBL), Paragraph(val, S_BODY)]

    rows = []
    for lbl, val in [('年龄', r['age']), ('外貌', r['look']), ('服装', r['cloth']),
                     ('配色', r['color']), ('性格', r['mind']), ('言谈', r['talk']),
                     ('举止', r['act'])]:
        rr = row(lbl, val)
        if rr:
            rows.append(rr)
    if r['note']:
        rows.append([Paragraph('备注', S_LBL), Paragraph(r['note'], st('nb2', 8.8, 14.2, ACCENT))])

    tb = Table(rows, colWidths=[20 * mm, AV - 20 * mm])
    tb.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4.5),
        ('TOPPADDING', (0, 0), (-1, -1), 4.5),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('LINEBELOW', (0, 0), (-1, -2), 0.3, LINE),
    ]))
    blocks.append(tb)

    # 剩余立绘缩略（不标场景名）
    if len(files) > 6:
        rest = files[6:]
        story.append(KeepTogether(blocks))
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph('其余立绘', S_LBL))
        cols = 7
        cw = (AV - 4 * mm) / cols
        rows = []
        cur = []
        for i, p in enumerate(rest):
            tmp = os.path.join(TMP, 'r_%s_%d.jpg' % (r['name'], i))
            im = PILImage.open(p).convert('RGB')
            th = int(cw * im.height / im.width)
            im.resize((int(cw), th), PILImage.LANCZOS).save(tmp, 'JPEG', quality=76)
            num = os.path.basename(p).split('_')[1]
            cur.append([RLImage(tmp, width=cw, height=th), Paragraph(num, S_CAP)])
            if len(cur) == cols:
                rows.append(cur)
                cur = []
        if cur:
            while len(cur) < cols:
                cur.append([Spacer(1, 1), ''])
            rows.append(cur)
        tt = Table(rows, colWidths=[cw + 0.5 * mm] * cols)
        tt.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('TOPPADDING', (0, 0), (-1, -1), 1),
        ]))
        story.append(tt)
    else:
        story.append(KeepTogether(blocks))

    story.append(PageBreak())

# ---------- 封底 ----------
story.append(Spacer(1, 40 * mm))
story.append(Paragraph('— 完 —', st('e', 14, 22, ACCENT, TA_CENTER, True)))
story.append(Spacer(1, 10 * mm))
story.append(Paragraph('本册内容以《有翼之暗》正文中的可公开信息为据。<br/>'
                       '凡正文未明示者，均标注说明；凡涉及情节者，一概不录。',
                       st('ef', 9, 16, MUTED, TA_CENTER)))

doc.build(story)
print('saved:', OUT, os.path.getsize(OUT))
