#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/rt_ep02_s07_visual.py —— EP-02 S07 视觉验收（全自动，无需人工跑游戏）

验证目标（ADR-006 方案 C + EP-02 验收）：
  1. F.7 亮色例外：#e8cf9a 仅在「色盲 ON」时出现（OFF 时 0 像素）
  2. F.7 已点击态：#6B6B72（Q-G）在非色盲+已点击时出现
  3. 符号遮挡/溢出：色盲 ON × 字号 0.5/1.0/1.5 下，所有屏文本不触碰屏幕边缘
  4. 行重叠检查：choice 屏选项行带数 = 选项数（无上下重叠）
  5. 字号缩放生效：同屏 0.5 < 1.0 < 1.5 的文本带高度单调递增
  6. 色盲 ON 比 OFF 多出符号像素（●◆▲○□△ 确实渲染）

已知坑（已踩）：
  · renpy.pause(delay) 的 modal 参数默认 True → 当 modal 屏（notebook_screen 等）
    显示时，定时暂停永不结束。必须传 modal=False。
  · choice 屏的 choice_intro 是 0.16s alpha 淡入；截图前固定等 0.6s。
    实测 0.3s 在「切到色盲 ON」首帧（样式重建）会截到半透明帧，
    选项行带只剩 1，误判为重叠。0.6s 后 6 张 choice 全部为 3 行带。
  · 截图落位 = config.basedir/shots = 副本内 DST/shots，不是 RT/shots。

方法：复制 YYZA → tests/_rt_vis/YYZA，注入探针 .rpy，
      逐个屏 ×（色盲 OFF/ON × 字号 0.5/1.0/1.5）截图（renpy.screenshot），
      再用 PIL 做像素级断言。
"""
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import run_renpy_until, KIND_DONE  # noqa: E402  统一条件等待层

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_rt_vis")
DST = os.path.join(RT, "YYZA")
SHOTS = os.path.join(DST, "shots")          # 探针实际落位（config.basedir/shots）
PROGRESS = os.path.join(DST, "vis_progress.txt")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
DONE_NAME = "vis_done.txt"

PROBE = r'''# EP-02 S07 视觉验收探针（副本专用，非交付剧本）
# v3 增补：采集真实 say 屏名牌（size = 基准×scale 接线后）三档截图
init python:
    import os as _os

    def _pg(tag):
        try:
            with open(_os.path.join(config.basedir, "vis_progress.txt"), "a", encoding="utf-8") as _f:
                _f.write(tag + "\n")
        except Exception:
            pass

    def _shot(name):
        _pg(name)
        renpy.screenshot(_os.path.join(config.basedir, "shots", name + ".png"))

    class _VItem:
        def __init__(self, cap, act):
            self.caption = cap
            self.action = act

    def _v_items(n, marker=False):
        caps = ["（……）", "选项甲", "选项乙", "选项丙"] if marker else ["选项甲", "选项乙", "选项丙"]
        return [_VItem(caps[i], Return(i + 1)) for i in range(min(n, len(caps)))]

label splashscreen:
    scene Solid("#202020")
    jump _vis_test

label _vis_test:
    python:
        _base = _os.path.join(config.basedir, "shots")
        _os.makedirs(_base, exist_ok=True)
        store.f7_marker_clicked = False
        _combos = [(False, 0.5), (False, 1.0), (False, 1.5),
                   (True, 0.5), (True, 1.0), (True, 1.5)]
        _shot("00_blank")

    python:
        for _cb, _sc in _combos:
            preferences.colorblind = _cb
            preferences.text_size_scale = _sc
            renpy.show_screen("choice", items=_v_items(3))
            renpy.pause(0.6, modal=False)
            _shot("choice_cb%d_s%s" % (int(_cb), _sc))
            renpy.hide_screen("choice")
            renpy.pause(0.05, modal=False)

    python:
        for _cb, _sc in _combos:
            preferences.colorblind = _cb
            preferences.text_size_scale = _sc
            renpy.show_screen("yyza_f7_choice", items=_v_items(2, marker=True))
            renpy.pause(0.6, modal=False)
            _shot("f7_cb%d_s%s" % (int(_cb), _sc))
            renpy.hide_screen("yyza_f7_choice")
            renpy.pause(0.05, modal=False)

    python:
        for _cb, _sc in _combos:
            preferences.colorblind = _cb
            preferences.text_size_scale = _sc
            renpy.show_screen("notebook_screen")
            renpy.pause(0.6, modal=False)
            _shot("nb_cb%d_s%s" % (int(_cb), _sc))
            renpy.hide_screen("notebook_screen")
            renpy.pause(0.05, modal=False)

    python:
        for _cb, _sc in _combos:
            preferences.colorblind = _cb
            preferences.text_size_scale = _sc
            renpy.show_screen("genealogy_screen")
            renpy.pause(0.6, modal=False)
            _shot("gene_cb%d_s%s" % (int(_cb), _sc))
            renpy.hide_screen("genealogy_screen")
            renpy.pause(0.05, modal=False)

    python:
        for _cb, _sc in _combos:
            preferences.colorblind = _cb
            preferences.text_size_scale = _sc
            renpy.show_screen("ending_screen", layer=0)
            renpy.pause(0.6, modal=False)
            _shot("end_cb%d_s%s" % (int(_cb), _sc))
            renpy.hide_screen("ending_screen")
            renpy.pause(0.05, modal=False)

    python:
        preferences.colorblind = False
        preferences.text_size_scale = 1.0
        store.f7_marker_clicked = True
        renpy.show_screen("yyza_f7_choice", items=_v_items(2, marker=True))
        renpy.pause(0.6, modal=False)
        _shot("f7_clicked_cb0_s1.0")
        renpy.hide_screen("yyza_f7_choice")
        store.f7_marker_clicked = False
        renpy.pause(0.05, modal=False)

    ## v3 增补：真实 say 屏（名牌 size=基准×scale）三档截图
    python:
        for _sc in (0.5, 1.0, 1.5):
            preferences.colorblind = False
            preferences.text_size_scale = _sc
            renpy.say("香月", "测试对白缩放。", interact=False)
            renpy.pause(0.6, modal=False)
            _shot("say_s%s" % _sc)
            renpy.pause(0.05, modal=False)

    python:
        with open(_os.path.join(config.basedir, "vis_done.txt"), "w", encoding="utf-8") as _f:
            _f.write("done")

    return
'''


from _probe_helpers import (probe_ignore, isolate_probe_saves, link_or_copy as _hl_copy,
                            break_copy as _break_copy, probe_fixture_rpy)


def run_game():
    ## 2026-11-22 硬链接试跑：sandbox 里的只读资产与源共享 inode，省磁盘。
    ## 用 RT_VIS_HARDLINK_FORCE=1 强制重建一次以量体积；默认沿用已有沙箱。
    if os.environ.get("RT_VIS_HARDLINK_FORCE") == "1" and os.path.exists(RT):
        import sys as _sys
        _sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
        from safe_rmtree import rmtree_safe
        rmtree_safe(RT)
    os.makedirs(RT, exist_ok=True)
    if not os.path.exists(DST):
        shutil.copytree(SRC, DST, ignore=probe_ignore, copy_function=_hl_copy)
        isolate_probe_saves(DST, tag="ep02-s07-visual")
    # 始终用最新代码刷新副本（保证测的是当前源码）：
    #   script/ + systems/ + data/ + game 根目录 .rpy（screens/gui/options/images_* 等）
    shutil.copytree(os.path.join(SRC, "game", "script"),
                    os.path.join(DST, "game", "script"),
                    dirs_exist_ok=True, ignore=probe_ignore, copy_function=_break_copy)
    for sub in ("systems", "data"):
        shutil.copytree(os.path.join(SRC, "game", sub),
                        os.path.join(DST, "game", sub),
                        dirs_exist_ok=True, ignore=probe_ignore, copy_function=_break_copy)
    for f in ("gui.rpy", "screens.rpy", "options.rpy",
              "images.rpy", "images_bg.rpy", "images_spr.rpy",
              "colorblind_symbols.rpy", "endings.rpy"):
        src = os.path.join(SRC, "game", f)
        if os.path.exists(src):
            _break_copy(src, os.path.join(DST, "game", f))
    with open(os.path.join(DST, "game", "zz_rt_vis.rpy"), "w", encoding="utf-8") as f:
        f.write(probe_fixture_rpy() + "\n" + PROBE)
    if os.path.exists(SHOTS):
        for fn in os.listdir(SHOTS):
            os.remove(os.path.join(SHOTS, fn))
    os.makedirs(SHOTS, exist_ok=True)
    open(PROGRESS, "w", encoding="utf-8").close()
    dfile = os.path.join(DST, DONE_NAME)
    open(dfile, "w", encoding="utf-8").close()

    env = dict(os.environ)
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    err = [os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")]
    before = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in err}

    # 条件等待型（旧写法 Popen+轮询结果文件+kill）→ 统一层：命中＝done，崩溃自动重试
    _rr = run_renpy_until(DST, dfile, marker="done", timeout=180, attempts=3, extra_env=env, verbose=True)
    bad = [f for f in err if (os.path.getmtime(f) if os.path.exists(f) else 0) > before[f]]
    nshots = len([x for x in os.listdir(SHOTS) if x.endswith(".png")])
    progress = []
    if os.path.exists(PROGRESS):
        progress = [l for l in open(PROGRESS, encoding="utf-8").read().splitlines() if l.strip()]
    print(f"截图数: {nshots} / 期望 31；进度: {len(progress)} 步")
    print(f"运行时错误: {bad or '无'}")
    return nshots, bad, progress


def analyze():
    from PIL import Image
    import numpy as np
    BG = np.array([32, 32, 32], dtype=int)
    E8CF9A = np.array([232, 207, 154], dtype=int)
    G6 = np.array([107, 107, 114], dtype=int)

    def load(fn):
        return np.array(Image.open(os.path.join(SHOTS, fn)).convert("RGB")).astype(int)

    def text_mask(arr):
        return np.abs(arr - BG).sum(axis=-1) > 30

    def count_near(arr, rgb, tol=18):
        return int((np.abs(arr - rgb).sum(axis=-1) < tol).sum())

    def row_bands(mask, thr=5):
        rowsum = mask.sum(axis=1)
        bands = []
        start = None
        for r, v in enumerate(rowsum):
            if v > thr and start is None:
                start = r
            elif v <= thr and start is not None:
                bands.append((start, r - 1))
                start = None
        if start is not None:
            bands.append((start, len(rowsum) - 1))
        return bands

    shots = sorted(f for f in os.listdir(SHOTS) if f.endswith(".png") and f != "00_blank.png")
    rows = []
    problems = []

    for fn in shots:
        arr = load(fn)
        mask = text_mask(arr)
        overflow = bool(mask[:4].any() or mask[-4:].any() or mask[:, :4].any() or mask[:, -4:].any())
        bands = row_bands(mask)
        band_h = max((b[1] - b[0] for b in bands), default=0)
        n_bands = len(bands)
        e8 = count_near(arr, E8CF9A)
        g6 = count_near(arr, G6)
        text_px = int(mask.sum())
        rows.append((fn, n_bands, band_h, text_px, overflow, e8, g6))
        if overflow:
            problems.append(f"{fn}: 文本触碰屏幕边缘(4px 内)")
        if fn.startswith("choice_") and n_bands < 3:
            problems.append(f"{fn}: 选项行带数 {n_bands} < 3（疑似重叠/未渲染）")

    for fn, _, _, _, _, e8, _ in [r for r in rows if r[0].startswith("f7_cb1_")]:
        if e8 < 30:
            problems.append(f"{fn}: 色盲 ON 但 #e8cf9a 像素 {e8} < 30（亮色例外未生效）")
    for fn, _, _, _, _, e8, _ in [r for r in rows if r[0].startswith("f7_cb0_")]:
        if e8 > 0:
            problems.append(f"{fn}: 色盲 OFF 但出现 #e8cf9a 像素 {e8}（泄漏！）")
    for fn, _, _, _, _, _, g6 in [r for r in rows if r[0].startswith("f7_clicked_")]:
        if g6 < 30:
            problems.append(f"{fn}: 已点击态但 #6B6B72 像素 {g6} < 30")

    for prefix in ("choice", "f7", "nb", "gene", "end"):
        for cb in (0, 1):
            h = {}
            for fn, _, bh, _, _, _, _ in rows:
                if fn.startswith(f"{prefix}_cb{cb}_s"):
                    sc = fn.rsplit("_s", 1)[1].replace(".png", "")
                    h[float(sc)] = bh
            if len(h) == 3:
                s = sorted(h)
                if not (h[s[0]] < h[s[1]] < h[s[2]]):
                    problems.append(f"{prefix}_cb{cb}: 字号缩放未单调 {h}")

    for prefix in ("choice", "nb", "gene", "end"):
        for sc in (0.5, 1.0, 1.5):
            def tp(cb):
                for r in rows:
                    if r[0] == f"{prefix}_cb{cb}_s{sc}.png":
                        return r[3]
                return 0
            if tp(1) > 0 and tp(0) > 0 and tp(1) == tp(0):
                problems.append(f"{prefix}_s{sc}: 色盲 ON/OFF 文本像素完全相同（符号疑似未渲染）")

    return rows, problems


def main():
    nshots, bad, progress = run_game()
    if nshots < 30:
        print("X 截图数量不足，游戏可能未跑完")
        print("  进度文件：", progress)
        return 1
    if bad:
        print("X 运行时错误：", bad)
        return 1
    # 权威分析委托给 _vis_analyze.py（众数背景自适应 + 名牌缩放断言 + F.7 取色）
    import _vis_analyze as _va
    _va.SHOTS = SHOTS
    return _va.main()


if __name__ == "__main__":
    raise SystemExit(main())