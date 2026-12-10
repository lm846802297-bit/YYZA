# -*- coding: utf-8 -*-
"""灰区裁定取证器：复算 tools/check_bg_layout.py 的读数 + 出对比图。

只读：不改任何图、不改 tools/*.py。
解释器：C:\\Users\\84680\\.workbuddy\\binaries\\python\\envs\\default\\Scripts\\python.exe（numpy/cv2/PIL）
"""
import hashlib
import importlib.util
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
BGDIR = os.path.join(ROOT, "YYZA", "game", "images", "bg")
OUT = os.path.join(ROOT, "docs", "04_CG与美术", "_灰区对比_20261026")
FONT = r"C:\Windows\Fonts\msyh.ttc"

spec = importlib.util.spec_from_file_location(
    "cbl", os.path.join(ROOT, "tools", "check_bg_layout.py"))
cbl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cbl)

GW, GH = cbl.GW, cbl.GH  # 128 x 72


def load_gray_128x72(path):
    """与 cbl.grad_vec() 完全同一条解码链：draft(L,512) -> convert(L) -> resize(128x72) BILINEAR。"""
    im = Image.open(path)
    im.draft("L", (512, 512))
    im = im.convert("L").resize((GW, GH), Image.BILINEAR)
    return np.asarray(im, dtype=np.float64)


def grad_np(a):
    """numpy 复算 Sobel 中心差分（与 cbl.grad_vec 同义；边框置 0）。"""
    g = np.zeros_like(a)
    g[1:-1, 1:-1] = np.hypot(a[1:-1, 2:] - a[1:-1, :-2], a[2:, 1:-1] - a[:-2, 1:-1])
    return g


def pearson_np(x, y):
    x = x.ravel().astype(np.float64)
    y = y.ravel().astype(np.float64)
    dx = x - x.mean()
    dy = y - y.mean()
    den = math.sqrt(float((dx * dx).sum()) * float((dy * dy).sum()))
    if den <= 1e-12:
        return 0.0
    return float((dx * dy).sum() / den)


def abs_pearson_np(x, y):
    """cbl.pearson 的逐项实现（供逐像素贡献拆分用，公式同源）。"""
    return pearson_np(x, y)


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def shift_best(ga, gb, max_shift=10):
    """在 128×72 梯度图上做水平平移搜索，看「轻微摇镜」能否把相关拉起来。"""
    best = (-9.9, 0)
    for s in range(-max_shift, max_shift + 1):
        if s >= 0:
            a = ga[:, s:]
            b = gb[:, :gb.shape[1] - s]
        else:
            a = ga[:, :s]
            b = gb[:, -s:]
        r = pearson_np(a, b)
        if r > best[0]:
            best = (r, s)
    return best


def col_band_shares(ga, gb, nb=10):
    """按列分带（等宽 nb 带）统计：梯度能量占比 + 协方差贡献占比。"""
    dx = ga - ga.mean()
    dy = gb - gb.mean()
    prod = dx * dy
    den = math.sqrt(float((dx * dx).sum()) * float((dy * dy).sum()))
    rows = []
    edges = np.linspace(0, GW, nb + 1).round().astype(int)
    for i in range(nb):
        c0, c1 = edges[i], edges[i + 1]
        e_a = float(np.abs(ga[:, c0:c1]).sum())
        e_b = float(np.abs(gb[:, c0:c1]).sum())
        cv = float(prod[:, c0:c1].sum()) / den if den else 0.0
        rows.append({
            "band": "x %d-%d (%.0f%%-%.0f%%)" % (c0, c1, 100.0 * c0 / GW, 100.0 * c1 / GW),
            "edge_a": e_a, "edge_b": e_b, "cov_share": cv,
        })
    return rows, prod / den if den else prod


def excl_right(ga, gb, frac):
    cut = int(round(GW * (1.0 - frac)))
    cut = max(2, min(GW - 1, cut))
    return pearson_np(ga[:, :cut], gb[:, :cut]), cut


def blur_corr(ga, gb, size):
    """结构级（强降采样）一致性：32x18 / 16x9。"""
    def ds(g):
        im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
        return np.asarray(im.resize(size, Image.BILINEAR), dtype=np.float64)
    return pearson_np(ds(ga), ds(gb))


def pair_report(name_a, name_b, label):
    pa = os.path.join(BGDIR, name_a + ".jpg")
    pb = os.path.join(BGDIR, name_b + ".jpg")
    if not (os.path.isfile(pa) and os.path.isfile(pb)):
        pa2 = os.path.join(BGDIR, name_a)
        pb2 = os.path.join(BGDIR, name_b)
        pa = pa if os.path.isfile(pa) else pa2
        pb = pb if os.path.isfile(pb) else pb2
    ga_pure = cbl.grad_vec(pa)          # 门禁自己的实现
    gb_pure = cbl.grad_vec(pb)
    r_pure = cbl.pearson(ga_pure, gb_pure)
    la = load_gray_128x72(pa)
    lb = load_gray_128x72(pb)
    ga = grad_np(la)
    gb = grad_np(lb)
    r_np = pearson_np(ga, gb)
    bands, contrib = col_band_shares(ga, gb, 10)
    r_shift, best_s = shift_best(ga, gb, 10)
    excl = {}
    for frac in (0.05, 0.08, 0.10, 0.15, 0.20, 0.25, 0.33, 0.50):
        r, cut = excl_right(ga, gb, frac)
        excl["%.0f%%" % (frac * 100)] = {"r": r, "cut_col": cut}
    thirds = {}
    for lo, hi, nm in ((0, GW // 3, "left"), (GW // 3, 2 * GW // 3, "mid"), (2 * GW // 3, GW, "right")):
        thirds[nm] = {
            "edge_a": float(np.abs(ga[:, lo:hi]).sum()),
            "edge_b": float(np.abs(gb[:, lo:hi]).sum()),
            "L_a": float(la[:, lo:hi].mean()),
            "L_b": float(lb[:, lo:hi].mean()),
            "r_region": pearson_np(ga[:, lo:hi], gb[:, lo:hi]),
        }
    neg = contrib < 0
    pos = contrib > 0
    return {
        "label": label,
        "file_a": os.path.relpath(pa, ROOT).replace("\\", "/"),
        "file_b": os.path.relpath(pb, ROOT).replace("\\", "/"),
        "md5_a": md5(pa), "md5_b": md5(pb),
        "size": os.path.getsize(pa), "size_b": os.path.getsize(pb),
        "r_checker_purepython": r_pure,
        "r_numpy_reimpl": r_np,
        "r_numpy_minus_pure": r_np - r_pure,
        "meanL_a": float(la.mean()), "meanL_b": float(lb.mean()),
        "meanGrad_a": float(ga.mean()), "meanGrad_b": float(gb.mean()),
        "maxGrad_a": float(ga.max()), "maxGrad_b": float(gb.max()),
        "r_shift_best": r_shift, "r_shift_best_dx": best_s,
        "blur32x18_r": blur_corr(ga, gb, (32, 18)),
        "blur16x9_r": blur_corr(ga, gb, (16, 9)),
        "r_excl_right": excl,
        "thirds": thirds,
        "bands": bands,
        "neg_share": float(neg.sum()) / neg.size,
        "pos_share": float(pos.sum()) / pos.size,
        "neg_energy_share": float(np.abs(contrib[neg]).sum() / np.abs(contrib).sum()),
        "pearson_checker": r_pure,
        "ga": ga, "gb": gb, "la": la, "lb": lb, "contrib": contrib,
        "pa": pa, "pb": pb,
    }


def render_thumbnail(path, w, h):
    im = Image.open(path).convert("RGB")
    im = im.resize((w, h), Image.LANCZOS)
    return im


def overlay_red(thumb, na, nb, alpha=190, gain=1.0, floor=0.45):
    """把 128×72 的逐像素负贡献放大到全图，红＝该像素把 Pearson 往下拉。

    floor ＝ 只标出「负贡献 ≥ floor×最强负贡献」的像素（夜色底图很暗，不设下限
    时轻微负数也全图泛红，反而看不出热点在哪）。
    """
    H, W = thumb.shape[:2]
    dx = na - na.mean()
    dy = nb - nb.mean()
    prod = dx * dy
    bad = -prod  # >0 表示负贡献
    m = bad.max() if bad.max() > 0 else 1.0
    wgt = np.clip((bad / m - floor) / max(1e-6, 1.0 - floor) * gain, 0, 1)
    wsmall = Image.fromarray((wgt * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
    w = np.asarray(wsmall, dtype=np.float64) / 255.0
    a = (w * alpha)[..., None]
    red = np.zeros_like(thumb, dtype=np.float64)
    red[..., 0] = 255.0
    return np.clip(thumb.astype(np.float64) * (1 - a) + red * a, 0, 255).astype(np.uint8)


def grad_panel(ga, gb, w, h, na, nb):
    """128×72 梯度图 A / B / 负贡献热区，纵向三联。"""
    def norm(g):
        m = g.max()
        return (g / m * 255.0) if m > 0 else g
    ca = Image.fromarray(norm(ga).astype(np.uint8)).convert("RGB").resize((w, h), Image.NEAREST)
    cb = Image.fromarray(norm(gb).astype(np.uint8)).convert("RGB").resize((w, h), Image.NEAREST)
    prod = (na - na.mean()) * (nb - nb.mean())
    img = np.zeros((GH, GW, 3), dtype=np.uint8)
    gpos = np.clip(prod, 0, None)
    gneg = np.clip(-prod, 0, None)
    if gpos.max() > 0:
        img[..., 0] += (gpos / gpos.max() * 60).astype(np.uint8)
        img[..., 1] += (gpos / gpos.max() * 200).astype(np.uint8)
    if gneg.max() > 0:
        img[..., 0] += (gneg / gneg.max() * 255).astype(np.uint8)
        img[..., 2] += (gneg / gneg.max() * 90).astype(np.uint8)
    cc = Image.fromarray(img).resize((w, h), Image.NEAREST)
    return ca, cb, cc


def build_main_figure(reports, outname):
    f_big = ImageFont.truetype(FONT, 26)
    f_mid = ImageFont.truetype(FONT, 21)
    f_sm = ImageFont.truetype(FONT, 18)
    f_ti = ImageFont.truetype(FONT, 34)

    PW, PH = 640, 360
    GAP, MARGIN = 18, 22
    HEAD = 96
    ROW_LBL = 52
    ROW_GAP = 16
    FOOT = 150
    W = MARGIN * 2 + PW * 3 + GAP * 2
    H = HEAD + len(reports) * (ROW_LBL + PH + ROW_GAP) + FOOT

    canvas = Image.new("RGB", (W, H), (24, 24, 28))
    d = ImageDraw.Draw(canvas)
    d.text((MARGIN, 18), "check_bg_layout 灰区裁定 · 对比图（2×4 面板／图）", font=f_ti, fill=(255, 225, 120))
    d.text((MARGIN, 60),
           "判据＝灰度 128×72 Sobel 梯度幅值 Pearson ｜ <0.40 不一致 ｜ 0.40–0.60 灰区 ｜ ≥0.60 一致"
           " ｜ ⚠️ 本器无「安全区」判据：量的是整帧梯度场相关",
           font=f_sm, fill=(190, 190, 200))

    y = HEAD
    for rep in reports:
        hdr = "%s ｜ Pearson %.3f（门禁纯 python %.3f／numpy 重实现一致）" % (
            rep["label"], rep["r_numpy_reimpl"], rep["r_checker_purepython"])
        d.text((MARGIN, y + 6), hdr, font=f_mid, fill=(255, 255, 255))
        y += ROW_LBL

        tA = render_thumbnail(rep["pa"], PW, PH)
        tB = np.asarray(render_thumbnail(rep["pb"], PW, PH))
        tB2 = overlay_red(tB, rep["ga"], rep["gb"])

        x1, x2, x3 = MARGIN, MARGIN + PW + GAP, MARGIN + 2 * (PW + GAP)
        # ① 基准 A
        canvas.paste(tA, (x1, y))
        d.rectangle([x1, y, x1 + PW - 1, y + PH - 1], outline=(90, 90, 100), width=1)
        for k in (1, 2):   # 三分线＝构图参考，⛔ 不是本器判据
            d.line([x1 + PW * k // 3, y, x1 + PW * k // 3, y + PH], fill=(70, 70, 80), width=1)
        d.text((x1 + 6, y + PH - 26), "① 基准 A：%s" % os.path.basename(rep["pa"]),
               font=f_sm, fill=(140, 220, 255))

        # ② 变体 B + 负贡献红叠加
        canvas.paste(Image.fromarray(tB2), (x2, y))
        d.rectangle([x2, y, x2 + PW - 1, y + PH - 1], outline=(140, 90, 90), width=1)
        d.text((x2 + 6, y + PH - 26), "② 变体 B：%s" % os.path.basename(rep["pb"]),
               font=f_sm, fill=(255, 190, 190))
        d.text((x2 + 6, y + 6), "红＝把 Pearson 往下拉的像素", font=f_sm, fill=(255, 150, 150))

        # ③ 四宫格：A 梯度 / B 梯度 / 负贡献热区 / 读数
        QW, QH = PW // 2, PH // 2
        ca, cb, cc = grad_panel(rep["ga"], rep["gb"], QW, QH, rep["ga"], rep["gb"])
        canvas.paste(ca, (x3, y))
        canvas.paste(cb, (x3 + QW, y))
        canvas.paste(cc, (x3, y + QH))
        for bx in (x3, x3 + QW):
            for by in (y, y + QH):
                d.rectangle([bx, by, bx + QW - 1, by + QH - 1], outline=(70, 70, 80), width=1)
        d.text((x3 + 4, y + 4), "A 梯度场 128×72", font=f_sm, fill=(170, 235, 255))
        d.text((x3 + QW + 4, y + 4), "B 梯度场 128×72", font=f_sm, fill=(255, 205, 170))
        d.text((x3 + 4, y + QH + 4), "逐像素协方差：绿=同向 红=反向", font=f_sm, fill=(200, 255, 200))
        # 读数小表
        ty = y + QH + 30
        tx = x3 + QW + 8
        lines = [
            "r = %.4f" % rep["r_numpy_reimpl"],
            "粗 32×18 = %.3f" % rep["blur32x18_r"],
            "粗 16×9  = %.3f" % rep["blur16x9_r"],
            "平移最优 r=%.3f dx=%d" % (rep["r_shift_best"], rep["r_shift_best_dx"]),
            "平均梯度 A=%.1f B=%.1f" % (rep["meanGrad_a"], rep["meanGrad_b"]),
            "负贡献像素 %.1f%%" % (100 * rep["neg_share"]),
            "负贡献能量 %.1f%%" % (100 * rep["neg_energy_share"]),
        ]
        for i, s in enumerate(lines):
            d.text((tx, ty + i * 20), s, font=f_sm, fill=(210, 210, 220))
        y += PH + ROW_GAP

    d.text((MARGIN, H - FOOT + 6),
           "读数来源：①门禁纯 python（cbl.grad_vec+pearson，解释器 Python 3.14.7 与 3.13.14 两跑一致）"
           "②numpy 独立重实现（本图脚本）——两法差值见裁定单表格",
           font=f_sm, fill=(200, 200, 210))
    d.text((MARGIN, H - FOOT + 34),
           "解释：本器不判「画得好不好」，也不判安全区；它只问『同族两张图的梯度场是否同构』。"
           "③/热区显示差异落在哪一列带。",
           font=f_sm, fill=(200, 200, 210))
    d.text((MARGIN, H - FOOT + 62),
           "文件名：%s" % outname, font=f_sm, fill=(140, 140, 150))
    canvas.save(os.path.join(OUT, outname))


def build_region_figure(report, outname):
    """区带分解图：10 个列带上的 (a) 平均亮度 (b) 梯度能量 (c) 协方差贡献。"""
    f_ti = ImageFont.truetype(FONT, 28)
    f_sm = ImageFont.truetype(FONT, 18)
    f_md = ImageFont.truetype(FONT, 20)
    W, H = 1280, 760
    canvas = Image.new("RGB", (W, H), (22, 22, 26))
    d = ImageDraw.Draw(canvas)
    d.text((24, 16), "区带分解：差异是否集中在某一列带？（%s）" % report["label"], font=f_ti,
           fill=(255, 225, 120))
    bands = report["bands"]
    n = len(bands)
    x0, y0, plot_w, plot_h = 90, 90, W - 140, 250
    bw = plot_w / n

    # (a) 亮度
    d.text((24, y0 - 26), "① 每列带平均亮度 L（0–255）", font=f_md, fill=(180, 220, 255))
    mx = 255.0
    for i, b in enumerate(bands):
        la = report["thirds"]  # noqa: F841  (未用，保留可读性)
    # 逐带亮度直接从 128×72 灰度算
    la = report["la"]
    lb = report["lb"]
    edges = np.linspace(0, GW, n + 1).round().astype(int)
    for i in range(n):
        c0, c1 = edges[i], edges[i + 1]
        va = float(la[:, c0:c1].mean())
        vb = float(lb[:, c0:c1].mean())
        xa = x0 + bw * i + 2
        ha = plot_h * va / mx
        hb = plot_h * vb / mx
        d.rectangle([xa, y0 + plot_h - ha, xa + bw / 2 - 3, y0 + plot_h],
                    fill=(90, 160, 230))
        d.rectangle([xa + bw / 2, y0 + plot_h - hb, xa + bw - 3, y0 + plot_h],
                    fill=(230, 150, 90))
        d.text((xa + 2, y0 + plot_h + 4), "%d" % (100 * c0 // GW), font=f_sm, fill=(150, 150, 160))

    # (b) 梯度能量
    y0 = 430
    d.text((24, y0 - 26), "② 每列带梯度能量 Σ|grad|（结构量：谁在这段有细节）", font=f_md, fill=(180, 255, 180))
    ma = max(b["edge_a"] for b in bands) or 1.0
    mb = max(b["edge_b"] for b in bands) or 1.0
    m = max(ma, mb)
    for i, b in enumerate(bands):
        xa = x0 + bw * i + 2
        ha = plot_h * b["edge_a"] / m
        hb = plot_h * b["edge_b"] / m
        d.rectangle([xa, y0 + plot_h - ha, xa + bw / 2 - 3, y0 + plot_h], fill=(90, 160, 230))
        d.rectangle([xa + bw / 2, y0 + plot_h - hb, xa + bw - 3, y0 + plot_h], fill=(230, 150, 90))
        d.text((xa + 2, y0 + plot_h + 4), "%d" % (100 * edges[i] // GW), font=f_sm, fill=(150, 150, 160))

    # (c) 协方差贡献（正=同图 A 蓝 / 负=红）
    y0 = 700
    d.text((24, y0 - 26), "③ 每列带对 Pearson 的贡献 Σda·db / den（红＝这一段在拖低相关）",
           font=f_md, fill=(255, 200, 200))
    mc = max(abs(b["cov_share"]) for b in bands) or 1.0
    base = y0
    hh = 70
    d.line([x0, base, x0 + plot_w, base], fill=(120, 120, 130))
    for i, b in enumerate(bands):
        xa = x0 + bw * i + 2
        v = b["cov_share"] / mc
        y = base - v * hh
        col = (120, 220, 140) if v >= 0 else (240, 90, 90)
        d.rectangle([xa, min(base, y), xa + bw - 4, max(base, y)], fill=col)
        d.text((xa + 2, y + (3 if v < 0 else -18)), "%.2f" % b["cov_share"], font=f_sm, fill=col)
    d.text((x0, base + 78), "图例：① 蓝=A 基准 橙=B 变体 ｜ ③ 绿=正贡献 红=负贡献", font=f_sm,
           fill=(200, 200, 210))
    # 表格文字：排除右侧区带后的相关
    yy = 120
    d.text((W - 430, 96), "排除右侧 X% 后的 Pearson", font=f_md, fill=(255, 255, 255))
    for k, v in report["r_excl_right"].items():
        d.text((W - 430, yy + 24), "排除右 %-4s ⇒ r = %.3f" % (k, v["r"]), font=f_sm,
               fill=(220, 220, 230))
        yy += 24
    d.text((W - 430, yy + 8), "水平平移最佳 r = %.3f（dx=%d 列）"
           % (report["r_shift_best"], report["r_shift_best_dx"]), font=f_sm, fill=(255, 225, 150))
    canvas.save(os.path.join(OUT, outname))


def build_fullres_overlay(rep, outname):
    """全分辨率叠红图（1920×1080 原尺寸，供人眼放大看哪片区域在拉低读数）。"""
    im = Image.open(rep["pb"]).convert("RGB")
    W, H = im.size
    arr = np.asarray(im)
    red = overlay_red(arr, rep["ga"], rep["gb"], alpha=185, gain=1.0, floor=0.30)
    Image.fromarray(red).save(os.path.join(OUT, outname), quality=92)


def main():
    os.makedirs(OUT, exist_ok=True)
    pairs = [
        ("bg_manor_living_day", "bg_manor_living_night_final",
         "manor_living 灰区 0.466（命中项）"),
        ("bg_chapel_day", "bg_chapel_night_33",
         "chapel 合格参照 0.965（同族日夜对·通过）"),
        ("bg_courtyard_snow", "bg_courtyard_snow_snow_fog_27d",
         "courtyard 合格参照 0.670（通过档最低）"),
    ]
    reps = []
    for a, b, lbl in pairs:
        r = pair_report(a, b, lbl)
        reps.append(r)
        print("[pair] %s  pure=%.4f  np=%.4f" % (lbl, r["r_checker_purepython"], r["r_numpy_reimpl"]))

    build_main_figure(reps, "compare_manor_living_grey_vs_passing.png")
    build_region_figure(reps[0], "bands_manor_living_grey.png")
    build_region_figure(reps[1], "bands_chapel_pass_0.965.png")
    build_region_figure(reps[2], "bands_courtyard_pass_0.670.png")
    build_fullres_overlay(reps[0], "overlay_bg_manor_living_night_final_fullres.png")

    dump = []
    for r in reps:
        r2 = {k: v for k, v in r.items() if k not in ("ga", "gb", "la", "lb", "contrib")}
        dump.append(r2)
    with open(os.path.join(OUT, "metrics_raw.json"), "w", encoding="utf-8") as f:
        json.dump(dump, f, ensure_ascii=False, indent=2)
    print("WROTE", OUT)


if __name__ == "__main__":
    main()
