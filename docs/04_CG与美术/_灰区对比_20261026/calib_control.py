# -*- coding: utf-8 -*-
"""校准对照：0.466 到底意味着「几何漂移」还是「纯调色/夜化处理」？

做法：拿 bg_manor_living_day.jpg 自己当真相（构图 100% 相同），
施加各种**已知性质**的变换，再用门禁同一条链（cbl.grad_vec + cbl.pearson）算读数：
  · 纯光度类（调暗 / 加雾 / 虚化 / 重压缩）——构图没动
  · 纯几何类（平移 / 缩放）——构图动了
读数落哪一档，就能反推 0.466 的来源。
只读原图；中间产物写在本目录 _tmp_calib/ 并在结束时删净。
"""
import importlib.util
import os
import shutil

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
BGDIR = os.path.join(ROOT, "YYZA", "game", "images", "bg")
OUT = os.path.join(ROOT, "docs", "04_CG与美术", "_灰区对比_20261026")
TMP = os.path.join(OUT, "_tmp_calib")

spec = importlib.util.spec_from_file_location(
    "cbl", os.path.join(ROOT, "tools", "check_bg_layout.py"))
cbl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cbl)


def r_of(path_a, path_b):
    ga = cbl.grad_vec(path_a)
    gb = cbl.grad_vec(path_b)
    return cbl.pearson(ga, gb)


def coarsen(path, size):
    im = Image.open(path)
    im.draft("L", (512, 512))
    im = im.convert("L").resize(size, Image.BILINEAR)
    return np.asarray(im, dtype=np.float64)


def r_coarse(path_a, path_b, size):
    a = coarsen(path_a, size).ravel()
    b = coarsen(path_b, size).ravel()
    a = a - a.mean()
    b = b - b.mean()
    den = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / den) if den > 0 else 0.0


def save(im, name):
    p = os.path.join(TMP, name + ".jpg")
    im.convert("RGB").save(p, quality=90)
    return p


def main():
    os.makedirs(TMP, exist_ok=True)
    src = os.path.join(BGDIR, "bg_manor_living_day.jpg")
    hit = os.path.join(BGDIR, "bg_manor_living_night_final.jpg")
    base = Image.open(src).convert("RGB")
    W, H = base.size

    rows = []

    def add(name, path, kind):
        r = r_of(src, path)
        rows.append((name, kind, r,
                     r_coarse(src, path, (32, 18)),
                     r_coarse(src, path, (16, 9))))

    # ── 基线
    rows.append(("① 原图自身（对照锚 1.000）", "基线", r_of(src, src),
                 r_coarse(src, src, (32, 18)), 1.0))

    # ── 纯光度：调暗
    for g in (0.55, 0.40):
        dark_g = base.point(lambda v, _g=g: int(255 * (v / 255.0) ** _g))
        add("② 纯调暗 gamma=%.2f（构图未动）" % g, save(dark_g, "gamma_%.2f" % g), "光度")

    # ── 纯光度：调暗 + 雾（向中灰混合）
    dark = base.point(lambda v: int(255 * (v / 255.0) ** 0.45))
    fog = Image.fromarray((np.asarray(dark, dtype=np.float64) * 0.82 + 30).clip(0, 255).astype(np.uint8))
    add("③ 调暗+雾（构图未动）", save(fog, "fog"), "光度")

    # ── 纯光度：调暗 + 雾 + 虚化
    soft = fog.filter(ImageFilter.GaussianBlur(1.6))
    add("④ 调暗+雾+高斯虚化 1.6px", save(soft, "soft"), "光度")

    # ── 纯光度：再叠重度 JPEG 压缩
    p = os.path.join(TMP, "soft_q55.jpg")
    soft.save(p, quality=55)
    add("⑤ 调暗+雾+虚化+JPEG q55", p, "光度")

    # ── 纯光度：饱和度/对比度压暗（模拟夜色渲染）
    night = ImageEnhance.Brightness(fog).enhance(0.75)
    night = ImageEnhance.Color(night).enhance(0.55)
    add("⑥ 亮度0.75×饱和0.55（构图未动）", save(night, "nightish"), "光度")

    # ── 纯几何：平移
    for frac in (0.01, 0.02, 0.03, 0.05):
        dx = int(round(W * frac))
        pn = Image.new("RGB", (W, H), (0, 0, 0))
        pn.paste(base, (dx, 0))
        add("⑦ 水平平移 %.0f%%（构图动了）" % (frac * 100), save(pn, "pan%02d" % int(frac * 100)), "几何")

    # ── 纯几何：缩放（中心裁切后放大回原尺寸）
    for z in (0.97, 0.95, 0.92, 0.90):
        cw, ch = int(W * z), int(H * z)
        box = ((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2)
        add("⑧ 中心放大 %.0f%%（构图动了）" % ((1 / z - 1) * 100),
            save(base.crop(box).resize((W, H), Image.LANCZOS), "zoom%02d" % int(z * 100)), "几何")

    # ── 组合：2% 平移 + 夜化（最接近「重画一遍」）
    for frac in (0.02, 0.03):
        dx = int(round(W * frac))
        pn = Image.new("RGB", (W, H), (0, 0, 0))
        pn.paste(night, (dx, 0))
        add("⑨ 平移 %.0f%% + 夜化（混合）" % (frac * 100),
            save(pn, "mix%02d" % int(frac * 100)), "混合")

    print("%-40s %-6s %8s %8s %8s" % ("变换", "类别", "门禁 r", "粗32x18", "粗16x9"))
    print("-" * 80)
    for name, kind, r, c32, c16 in rows:
        print("%-40s %-6s %8.3f %8.3f %8.3f" % (name, kind, r, c32, c16))
    print("-" * 80)
    print("%-40s %-6s %8.3f %8.3f %8.3f" % (
        "★ 实测：manor day vs night_final", "目标", r_of(src, hit),
        r_coarse(src, hit, (32, 18)), r_coarse(src, hit, (16, 9))))
    shutil.rmtree(TMP, ignore_errors=True)
    print("（中间产物 _tmp_calib/ 已删除）")


if __name__ == "__main__":
    main()
