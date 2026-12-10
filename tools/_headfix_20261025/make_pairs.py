# -*- coding: utf-8 -*-
"""出边界候选的并排对比图（让主人目视终裁）。

做法：
  ① 上半：基准 vs 候选，**不做任何缩放**，按发顶对齐并排 —— 看脸是否明显宽/瘦。
  ② 下半：把候选**横压**到与基准同峰宽再并排 —— 若压完两者脸型/五官间距基本一致，
     说明只是宽度差；若压完明显变形/不对位，说明两人表情/角度本就不同。
  ③ 第三行：脸部区域（发顶→肩线）放大 1.6 倍并排，便于看五官。
"""
import glob
import importlib.util
import os
import sys

from PIL import Image, ImageDraw

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location(
    "_ce", os.path.join(ROOT, "tools", "check_spr_expr_aspect.py"))
CE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CE)

OUT = os.path.join(HERE, "verdict")
os.makedirs(OUT, exist_ok=True)

TARGETS = [("今镜伊都", "04"), ("夕颜", "05"), ("夕颜", "07")]


def load(rel, num):
    d = os.path.join(CE.BASE, rel)
    fs = sorted(p for p in glob.glob(os.path.join(d, "0*.png")) if ".bak" not in p)
    by = {os.path.basename(p)[:2]: p for p in fs}
    return by[num], Image.open(by[num]).convert("RGBA")


def onwhite(im):
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bg.paste(im, mask=im.split()[3])
    return bg


def crop_face(im, sc, pad=40):
    """按 head_scale 的峰位裁出「发顶→肩线略下」的脸部区。"""
    top = sc.top
    bot = min(im.height, sc.top + sc.shoulder + pad)
    return im.crop((0, top, im.width, bot))


def make(title, num):
    rel = [r for t, r in CE.GROUPS if t == title][0]
    ref_p, ref_im = load(rel, {n: n for n in ["01"]}.get("01", "01"))
    # 基准取同源簇那张
    d = os.path.join(CE.BASE, rel)
    fs = sorted(p for p in glob.glob(os.path.join(d, "0*.png")) if ".bak" not in p)
    by = {os.path.basename(p)[:2]: p for p in fs}
    scales = {n: CE.head_scale(p) for n, p in by.items()}
    scales = {n: v for n, v in scales.items() if v}
    members, ref, refn = CE.source_cluster(scales)
    cand = members[num]

    ref_im = Image.open(by[refn]).convert("RGBA")
    cand_im = Image.open(by[num]).convert("RGBA")

    # 行1：原样并排（发顶对齐）
    def top_of(im):
        a = im.split()[3].load()
        for y in range(im.height):
            if any(a[x, y] > 8 for x in range(im.width)):
                return y
        return 0

    r1, c1 = onwhite(ref_im), onwhite(cand_im)
    t_r, t_c = top_of(ref_im), top_of(cand_im)
    tile_h = 760
    gap = 24
    w = r1.width + c1.width + gap
    row1 = Image.new("RGB", (w, tile_h + 46), (250, 250, 250))
    row1.paste(r1.crop((0, t_r, r1.width, min(r1.height, t_r + tile_h))), (0, 46))
    row1.paste(c1.crop((0, t_c, c1.width, min(c1.height, t_c + tile_h))), (r1.width + gap, 46))
    dr = ImageDraw.Draw(row1)
    dr.text((6, 8), "基准 %s（峰宽 %d）" % (refn, ref.peak_w), fill=(0, 0, 0))
    dr.text((r1.width + gap + 6, 8),
            "候选 %s（峰宽 %d，%+.1f%%）" % (num, cand.peak_w, (cand.peak_w / ref.peak_w - 1) * 100),
            fill=(200, 0, 0))

    # 行2：候选横压到与基准同峰宽
    k = ref.peak_w / float(cand.peak_w)
    cs = cand_im.resize((max(1, int(round(cand_im.width * k))), cand_im.height), Image.LANCZOS)
    c2 = onwhite(cs)
    row2 = Image.new("RGB", (w, tile_h + 46), (250, 250, 250))
    row2.paste(r1.crop((0, t_r, r1.width, min(r1.height, t_r + tile_h))), (0, 46))
    row2.paste(c2.crop((0, t_c, c2.width, min(c2.height, t_c + tile_h))), (r1.width + gap, 46))
    dr2 = ImageDraw.Draw(row2)
    dr2.text((6, 8), "基准 %s（原样）" % refn, fill=(0, 0, 0))
    dr2.text((r1.width + gap + 6, 8),
             "候选 %s 横压 ×%.3f（压到同峰宽）" % (num, k), fill=(0, 90, 200))

    # 行3：脸部放大
    Z = 1.6
    fr = crop_face(ref_im, ref)
    fc = crop_face(cand_im, cand)
    fr = onwhite(fr).resize((int(fr.width * Z), int(fr.height * Z)), Image.LANCZOS)
    fc = onwhite(fc).resize((int(fc.width * Z), int(fc.height * Z)), Image.LANCZOS)
    hh = max(fr.height, fc.height)
    row3 = Image.new("RGB", (fr.width + fc.width + gap, hh + 46), (250, 250, 250))
    row3.paste(fr, (0, 46))
    row3.paste(fc, (fr.width + gap, 46))
    dr3 = ImageDraw.Draw(row3)
    dr3.text((6, 8), "脸部区放大 ×%.1f — 基准 %s" % (Z, refn), fill=(0, 0, 0))
    dr3.text((fr.width + gap + 6, 8), "脸部区放大 ×%.1f — 候选 %s" % (Z, num), fill=(200, 0, 0))

    W = max(row1.width, row2.width, row3.width)
    H = row1.height + row2.height + row3.height + 40
    sheet = Image.new("RGB", (W, H), (255, 255, 255))
    y = 0
    for row in (row1, row2, row3):
        sheet.paste(row, (0, y))
        y += row.height + 20
    out = os.path.join(OUT, "%s_%s_vs_%s.png" % (title, num, refn))
    sheet.save(out)
    print("saved", out, sheet.size)
    return out


if __name__ == "__main__":
    for t, n in TARGETS:
        make(t, n)
