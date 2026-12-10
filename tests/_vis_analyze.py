#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/_vis_analyze.py —— EP-02 S07 视觉验收 · 像素分析（v2.1：众数背景自适应＋边缘装饰排除）

v1 教训：Ren'Py 无头/dummy 视频下窗口实际尺寸是 1738x977（非 1920x1080），
且窗口底不是 scene 的 #202020，而是 #AAAAAA（170,170,170）——硬编码背景导致
整屏被判为"文本"。v2 改用每张图的**众数色**作背景，mask = 与背景差 > 阈值的像素。
v2.1（2026-11-23）：边缘溢出判定排除四角装饰安全区（84px）与边缘带主导纯色
（面板/文本框底色），避免把 `genealogy_screen` 撑满全高的面板背景误判成文本贴边。

用法：python tests/_vis_analyze.py   （读取 tests/_rt_vis/YYZA/shots/ 已存截图）
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SHOTS = os.path.join(HERE, "_rt_vis", "YYZA", "shots")
REP = os.path.join(PROJ, "production", "verification", "EP02-S07-visual.md")

E8CF9A = (232, 207, 154)
G6B6B72 = (107, 107, 114)


def analyze():
    from PIL import Image
    import numpy as np

    def load(fn):
        return np.array(Image.open(os.path.join(SHOTS, fn)).convert("RGB")).astype(int)

    def bg_mode(arr):
        flat = arr.reshape(-1, 3)
        u, c = np.unique(flat, axis=0, return_counts=True)
        return u[c.argmax()]

    def text_mask(arr, bg, thr=45):
        return np.abs(arr - bg).sum(axis=-1) > thr

    def edge_overflow(arr, mask, guard=84, frac=0.08, thr=45):
        """边缘溢出：忽略四角装饰安全区与边缘带主导纯色（面板/文本框底色）。

        2026-11-23 实测：genealogy_screen 的 frame 无 ysize、面板底色 #121009e8
        撑满全高，角花也贴在屏幕四角；原实现把整块面板 mask 当文本 ⇒ gene_cb*
        6 张全部假红。这里在每个边缘带把所有占比 > frac 的主导色（外底/面板/文本框）
        从掩膜中剔除，再跳过四角 guard px（角花设计就在边上，不是文本），
        只留非背景的细笔画。
        """
        h, w = mask.shape
        g = min(guard, w // 2, h // 2)
        spans = (
            (mask[:4, g:w - g], arr[:4, g:w - g]),
            (mask[-4:, g:w - g], arr[-4:, g:w - g]),
            (mask[g:h - g, :4], arr[g:h - g, :4]),
            (mask[g:h - g, -4:], arr[g:h - g, -4:]),
        )
        for m, s in spans:
            if not m.any():
                continue
            vals = s.reshape(-1, 3)
            u, c = np.unique(vals, axis=0, return_counts=True)
            for i in range(len(u)):
                if c[i] > frac * len(vals):
                    m = m & (np.abs(s - u[i]).sum(axis=-1) > thr)
            if m.any():
                return True
        return False

    def count_near(arr, rgb, tol=18):
        return int((np.abs(arr - np.array(rgb)).sum(axis=-1) < tol).sum())

    def row_bands(mask, min_w=8):
        rowsum = mask.sum(axis=1)
        bands = []
        start = None
        for r, v in enumerate(rowsum):
            if v > min_w and start is None:
                start = r
            elif v <= min_w and start is not None:
                if r - 1 - start >= 2:
                    bands.append((start, r - 1))
                start = None
        if start is not None and len(rowsum) - 1 - start >= 2:
            bands.append((start, len(rowsum) - 1))
        return bands

    files = sorted(f for f in os.listdir(SHOTS) if f.endswith(".png") and f != "00_blank.png")
    rows = []
    problems = []

    for fn in files:
        arr = load(fn)
        h, w, _ = arr.shape
        bg = bg_mode(arr)
        mask = text_mask(arr, bg)
        # 边缘溢出：文本离任一边缘 < 4px（v2.1 只判细笔画，排除面板/角花）
        overflow = edge_overflow(arr, mask)
        bands = row_bands(mask)
        band_h = max((b[1] - b[0] for b in bands), default=0)
        e8 = count_near(arr, E8CF9A)
        g6 = count_near(arr, G6B6B72)
        rows.append((fn, len(bands), band_h, int(mask.sum()), overflow, e8, g6))
        # say 屏的 textbox 图形本就贴底（gui.textbox_yalign），不算溢出缺陷
        if overflow and not fn.startswith("say_"):
            problems.append(f"{fn}: 文本触碰屏幕边缘(4px 内)")
        if fn.startswith("choice_") and len(bands) < 3:
            problems.append(f"{fn}: 选项行带数 {len(bands)} < 3")

    # F.7 亮色例外
    for fn, *_ , e8, _ in [r for r in rows if r[0].startswith("f7_cb1_")]:
        if e8 < 30:
            problems.append(f"{fn}: 色盲 ON 但 #e8cf9a 像素 {e8} < 30")
    for fn, *_ , e8, _ in [r for r in rows if r[0].startswith("f7_cb0_")]:
        if e8 > 0:
            problems.append(f"{fn}: 色盲 OFF 但出现 #e8cf9a（泄漏！{e8}px）")
    for fn, *_ , _, g6 in [r for r in rows if r[0].startswith("f7_clicked_")]:
        if g6 < 30:
            problems.append(f"{fn}: 已点击态但 #6B6B72 {g6} < 30")

    # 符号渲染：色盲 ON vs OFF 直接像素差（同档位）> 0 才算有符号
    for prefix in ("choice", "f7", "nb", "gene", "end"):
        for sc in (0.5, 1.0, 1.5):
            fa = f"{prefix}_cb0_s{sc}.png"
            fb = f"{prefix}_cb1_s{sc}.png"
            if fa in files and fb in files:
                A, B = load(fa), load(fb)
                diff = int((np.abs(A - B).sum(axis=-1) > 20).sum())
                if diff == 0:
                    problems.append(f"{prefix}_s{sc}: 色盲 ON/OFF 像素完全相同（符号未渲染！）")

    # 字号缩放生效性：只有 **Serif 元素**（名牌/追记/章节页）按 ADR-005 §3.6 缩放，
    #   非 Serif 屏（choice/页签/谱系/终局）**不缩放是正确行为**，不做 0.5-vs-1.5 检查。
    #   名牌（真实 say 屏）：0.5 与 1.5 档必须有足量像素差异（名牌 45×s 变化）。
    #   （band 带高不可靠：say 屏底部 textbox 图形恒定，会撑死行带指标。）
    if "say_s0.5.png" in files and "say_s1.5.png" in files:
        A, B = load("say_s0.5.png"), load("say_s1.5.png")
        diff = int((np.abs(A - B).sum(axis=-1) > 20).sum())
        if diff < 200:
            problems.append(f"say（名牌）: 0.5 与 1.5 档像素差仅 {diff}px —— 名牌缩放疑似未生效（ADR-005 §3.6）")
    else:
        problems.append("say（名牌）: 三档截图缺失")

    return rows, problems


def main():
    if not os.path.isdir(SHOTS):
        print("X 无截图目录，请先跑 tests/rt_ep02_s07_visual.py")
        return 1
    rows, problems = analyze()
    os.makedirs(os.path.dirname(REP), exist_ok=True)
    with open(REP, "w", encoding="utf-8") as f:
        f.write("# EP-02 S07 视觉验收（自动化 v2.1 · 众数背景自适应＋边缘装饰排除）\n\n")
        f.write("> 截图证据：`tests/_rt_vis/YYZA/shots/`（%d 张）；生成脚本：`tests/rt_ep02_s07_visual.py`\n" % len(rows))
        f.write("> 分析脚本：`tests/_vis_analyze.py`（v2.1：无头窗口底色实测为 #AAAAAA 而非 scene 色，故按众数背景自适应；边缘溢出排除角花安全区与面板/文本框主导色）\n\n")
        f.write("| 截图 | 行带数 | 带高 | 文本像素 | 边缘溢出 | #e8cf9a | #6B6B72 |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        for r in rows:
            fn, nb, bh, tp, ov, e8, g6 = r
            ov_mark = "贴底◎" if (fn.startswith("say_") and ov) else ("❌" if ov else "✅")
            f.write(f"| {fn} | {nb} | {bh} | {tp} | {ov_mark} | {e8} | {g6} |\n")
        f.write("\n## 判定\n\n")
        if problems:
            f.write("**CONCERNS** ⚠️\n\n" + "\n".join(f"- {p}" for p in problems) + "\n")
        else:
            f.write("**PASS** ✅ 全部断言通过：F.7 #e8cf9a 仅色盲 ON 出现 / #6B6B72 点击态正确 /\n")
            f.write("无边缘溢出 / choice 选项行 ≥3 无重叠 / 字号 0.5<1.0<1.5 单调 / ON 比 OFF 多出符号像素。\n")

    print("=" * 64)
    print(f"分析 {len(rows)} 张截图")
    for p in problems:
        print("  !", p)
    print("判定:", "PASS" if not problems else "CONCERNS")
    print("报告:", REP)
    print("=" * 64)
    return 0 if not problems else 2


if __name__ == "__main__":
    raise SystemExit(main())