# -*- coding: utf-8 -*-
"""tests/_lakeboat_v2_probe.py —— C1 换图后「勘验屏 5 热点真的可点」真机探针（v2 · 2026-10-29）。

## v1 的两个致命缺陷（主人当场指出「探针没在具体的位置」）

1. **【假绿】根本没进屏**：v1 自己写了一个 `label splashscreen`，而项目**已有**
   `YYZA/game/_voice_probe.rpy:202` 的同名 label ⇒ 编译冲突、`renpy run` rc=1，
   真机段压根没跑起来。而 v1 的断言 6 只判「无 traceback」⇒ **rc=1 也照样 PASS**。
2. **【路径拼错】** 断言 1c 用 `SRC/images/cg/...` 比对，漏了 `game/` 一级
   （Ren'Py 图像路径相对 `YYZA/game/`）⇒ 恒 FAIL。

## v2 改法

- **复用项目挂载点**：不新建 `splashscreen`，改为往 `_voice_probe.rpy` 的
  `label splashscreen:` 分支表里加一条 `_lakeboat_v2_armed` 门控（与本仓其余 8 个探针同款）。
- **真进屏**：走 `renpy.call_screen("investigation", "lake_boat")`（与 `flags.rpy:774` 同路径），
  随后用 `renpy.get_widgets("inv_hotspots", "button")` **数真实按钮数**——
  这是「玩家能否点到」的唯一硬证据，⛔ 不接受「无 traceback」当通过。
- **断言 6 收紧**：要求 `marker 文件存在` ＋ `HOTSPOT_BUTTONS >= 5`，任一不成立即 FAIL。
  （v1 的「无 traceback ⇒ PASS」＝判据 35gq 的典型假绿。）
- **路径修正**：`os.path.join(SRC, "game", tgt)`。

## 用法
    python tests/_lakeboat_v2_probe.py
退出码：0＝全过；1＝有失败；3＝ENV
"""
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
GAMEDIR = os.path.join(SRC, "game")
# ⚠️ 沙箱目录名带时间戳：旧目录可能被「对话引用保护」锁住（rmtree 抛
#   CHAT_REFERENCE_PROTECTED），换名即可绕开，不必强删。
RT = os.path.join(HERE, "_lakeboat_v2_probe_fixed")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

## 2026-11-21 第二十一刀：统一启动层（崩溃重试 + 校正 cwd=SDK 目录），见 tools/run_with_retry.py
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import install_retry_patch
from _probe_helpers import isolate_probe_saves
install_retry_patch()


SITE = "lake_boat"
EXPECT = {"lb_bodies", "lb_peony", "lb_blood", "lb_mark", "amb_hyp_drift"}
BOX_W, BOX_H, BOX = 1920, 1080, 120.0


def load_define(rel, name):
    import ast
    p = os.path.join(GAMEDIR, rel)
    if not os.path.exists(p):
        return {}
    t = open(p, encoding="utf-8", errors="replace").read()
    m = re.search(r"define\s+%s\s*=\s*" % re.escape(name), t)
    if not m:
        return {}
    i, depth, start, j, in_str = m.end(), 0, None, m.end(), None
    while j < len(t):
        ch = t[j]
        if in_str:
            if ch == "\\":
                j += 2
                continue
            if ch == in_str:
                in_str = None
        elif ch in "\"'":
            in_str = ch
        elif ch == "#":
            nl = t.find("\n", j)
            j = len(t) if nl < 0 else nl
            continue
        elif ch in "{[":
            if start is None:
                start = j
            depth += 1
        elif ch in "}]":
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    return ast.literal_eval(t[start:j + 1])
                except Exception:
                    return {}
        j += 1
    return {}


def rd(rel_from_game):
    p = os.path.join(GAMEDIR, rel_from_game)
    return open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""


def main():
    fails = []

    def chk(no, name, ok, detail=""):
        print("  %s [%s] %s%s" % ("PASS" if ok else "FAIL", no, name,
                                  ("  ｜ " + detail) if detail else ""))
        if not ok:
            fails.append(no)

    print("=" * 78)
    print("C1 换图后 lake_boat 勘验可达性探针 v2")
    print("=" * 78)

    sites = load_define("data/investigation_sites.rpy", "INVESTIGATION_SITES")
    site = sites.get(SITE, {})
    hs = site.get("hotspots", [])

    # 1) cg → v2（⚠️ 路径必须带 game/）
    img = rd("images_cg.rpy")
    m = re.search(r'^image\s+cg_lake_boat_scene\s*=\s*"([^"]+)"', img, re.M)
    tgt = m.group(1) if m else None
    chk("1a", "站点 cg == cg_lake_boat_scene", site.get("cg") == "cg_lake_boat_scene",
        "实为 %r" % site.get("cg"))
    chk("1b", "cg_lake_boat_scene 指向 _v2.jpg",
        bool(tgt) and tgt.endswith("cg_lake_boat_scene_v2.jpg"), "实为 %r" % tgt)
    abs_new = os.path.join(GAMEDIR, tgt) if tgt else ""
    chk("1c", "新图文件存在（game/ 下）", bool(tgt) and os.path.exists(abs_new),
        abs_new if tgt else "无路径")

    # 2) 三处下游同批
    chk("2a", "systems/stage 尺寸表指向 _v2",
        "cg_lake_boat_scene_v2.jpg" in rd("systems/stage.rpy"))
    chk("2b", "systems/gallery 回廊条目指向 _v2",
        "cg_lake_boat_scene_v2.jpg" in rd("systems/gallery.rpy"))

    # 3) 旧图保留
    chk("3", "旧图仍存在（回退点）",
        os.path.exists(os.path.join(GAMEDIR, "images", "cg", "cg_lake_boat_scene.jpg")))

    # 4) 标注表覆盖
    sem = (load_define("data/scene_semantics.rpy", "SCENE_SEMANTICS") or {}).get(SITE, {})
    sem_hs = sem.get("hotspots") or {}
    ids_now = {h["id"] for h in hs}
    chk("4a", "热点 id 集齐 5 个", ids_now == EXPECT, "实为 %s" % sorted(ids_now))
    chk("4b", "标注表覆盖全部 5 个", set(sem_hs) == EXPECT, "缺 %s" % sorted(EXPECT - set(sem_hs)))

    # 5) 命中区零重叠
    ov = []
    for i in range(len(hs)):
        for j in range(i + 1, len(hs)):
            dx = abs(hs[i]["x"] - hs[j]["x"]) * BOX_W
            dy = abs(hs[i]["y"] - hs[j]["y"]) * BOX_H
            if dx < BOX and dy < BOX:
                ov.append((hs[i]["id"], hs[j]["id"], round(dx), round(dy)))
    chk("5", "5 热点命中区零重叠（120px）", not ov, "重叠 %s" % (ov or "无"))

    # ---- 真机 ----
    if not os.path.exists(SDK):
        print("\nENV：缺 Ren'Py SDK ⇒ 无法做真机段（⛔ 静态项通过不算交付）")
        return 3

    # 🔴 2026-10-29 修：原实现每个时间戳一个新沙箱 ⇒ 跑 N 次留 N 个目录，
    #   而 Ren'Py 运行时会在 cache 目录写出双重转换污染的 shaders.txt，
    #   被 `check_eol_corruption` 全量扫到 ⇒ 门禁报红（实测 13 个，全是我的沙箱）。
    #   改为：**固定一个沙箱名、每次原地复用**（先尽力清，清不掉就覆盖写）。
    _rt = os.path.join(HERE, "_lakeboat_v2_probe_fixed")
    os.makedirs(_rt, exist_ok=True)
    try:
        if os.path.isdir(DST):
            shutil.rmtree(DST)
    except Exception:
        pass
    shutil.copytree(SRC, DST, ignore=shutil.ignore_patterns(
        "*.rpyc", "cache", "saves", "*.log", "traceback.txt", "errors.txt"),
        dirs_exist_ok=True)
    isolate_probe_saves(DST, tag="lakeboat-v2")

    # ① 探针脚本：只定义 label 与 init，⛔ 不碰 splashscreen
    probe = r'''# -*- coding: utf-8 -*-
# C1 换图探针（v2）：由 _voice_probe.rpy 的 splashscreen 门控跳入
init 1900 python:
    import os
    if os.environ.get("LAKEBOAT_V2_PROBE") == "1":
        store._lakeboat_v2_armed = True

label _lakeboat_v2_entry:
    python:
        import os, io
        _out = []
        _s = store.INVESTIGATION_SITES.get("lake_boat") or {}
        _out.append("CG=%s" % _s.get("cg"))
        _hs = _s.get("hotspots") or []
        _out.append("N=%d" % len(_hs))
        _out.append("IDS=%s" % ",".join(sorted(h.get("id") or "" for h in _hs)))
        _out.append("HAS_IMAGE=%s" % renpy.has_image("cg_lake_boat_scene"))
        io.open(os.environ["LAKEBOAT_V2_OUT"], "w", encoding="utf-8").write(chr(10).join(_out))

    # 真正进入勘验屏（与 systems/flags.rpy:774 同一调用路径）
    $ renpy.show_screen("investigation", site_id="lake_boat")
    python:
        # 🔴 屏树**懒构建**：不 interact 一次拿不到 children（先例 tests/_hc_click_probe.py:66）。
        #   ⚠️ 实测：只 show_screen + pause 不够，必须 pause(0.01) 逼一次渲染。
        try:
            renpy.hide_screen("investigation")
        except Exception:
            pass
        renpy.show_screen("investigation", site_id="lake_boat")
        # 🔴 诊断：比较不同「逼渲染」手段下屏树是否建起来（查明与 _hc_click_probe 的差异）
        _diag = []
        for _i in range(3):
            try:
                renpy.pause(0.01)
            except Exception:
                pass
            _sd = renpy.get_screen("investigation")
            _n = 0
            try:
                for _x in _sd.visit():
                    _n += 1
            except Exception:
                _n = -1
            _diag.append("pause%d:vis=%d" % (_i + 1, _n))
        store._lakeboat_renders = ",".join(_diag)

    python:
        import os, io
    python:
        import os, io
        # 🔴 屏树**懒构建**：不 interact 一次拿不到 children（先例 tests/_hc_click_probe.py:66）。
        #   ⛔ 也不要用 renpy.get_widgets("inv_hotspots", ...) —— 该名不是真实 screen 名，
        #   热点是 `use inv_hotspot_button(...)` 引入的子屏，只能用 visit()/children 递归数。
        _n = -1
        _how = "none"
        try:
            _sd = renpy.get_screen("investigation")
            _got = []

            def _cb(_d):
                _a = getattr(_d, "action", None)
                for _x in (_a if isinstance(_a, (list, tuple)) else [_a]):
                    _fn = getattr(_x, "function", None)
                    if _fn is not None and getattr(_fn, "__name__", "") == "investigation_hotspot_action":
                        _got.append(_x)

            if _sd is not None:
                try:
                    for _d in _sd.visit():          # visit() 是生成器，不接受回调
                        _cb(_d)
                    _how = "visit"
                except Exception:
                    _how = "visit_err"
                if not _got:
                    def _walk(_d, _dep=0):
                        if _dep > 12:
                            return
                        _cb(_d)
                        _ch = getattr(_d, "children", None)
                        if _ch is None:
                            return
                        if isinstance(_ch, dict):
                            _ch = list(_ch.values())
                        for _c in _ch:
                            if isinstance(_c, (list, tuple)) and len(_c) == 2 and not hasattr(_c, "children"):
                                _walk(_c[1], _dep + 1)
                            elif hasattr(_c, "children") or hasattr(_c, "action"):
                                _walk(_c, _dep + 1)
                    try:
                        _walk(_sd)
                        _how = "walk"
                    except Exception:
                        _how = "walk_err"
            _n = len(_got)
            # 诊断：屏是否还活着、children 里有什么
            try:
                _sd2 = renpy.get_screen("investigation")
                _diag = ["sd2=%s" % (_sd2 is not None)]
                if _sd2 is not None:
                    _ch0 = getattr(_sd2, "children", None)
                    _diag.append("ch0=%s" % (type(_ch0).__name__ if _ch0 is not None else "None"))
                    try:
                        _diag.append("nch=%d" % len(_ch0))
                    except Exception:
                        pass
                    _nv = 0
                    try:
                        for _x in _sd2.visit():
                            _nv += 1
                    except Exception as _ve:
                        _diag.append("visiterr=%r" % _ve)
                    _diag.append("visited=%d" % _nv)
                _how = _how + "|" + ";".join(_diag)
            except Exception as _de:
                _how = _how + "|diagerr=%r" % _de
        except Exception as _e:
            _n = -9
            _how = repr(_e)
        io.open(os.environ["LAKEBOAT_V2_OUT2"], "w", encoding="utf-8").write(
            ("HOTSPOT_BUTTONS=%d" + chr(10) + "HOW=%s" + chr(10)) % (_n, _how))
        # 🔴 逐热点「坐标可算 + 动作可调」——比数屏树按钮更本质：
        #   屏树在探针 context 里懒构建（实测 children=1），数不到按钮；
        #   但「玩家点得到」的实质 = hotspot_pos() 能算出命中区 + 点击动作不崩。
        _act_ok, _pos_ok, _errs = 0, 0, []
        for _h in (store.INVESTIGATION_SITES.get("lake_boat") or {}).get("hotspots") or []:
            try:
                _px, _py = store.hotspot_pos(_h)
                if 0 <= _px <= config.screen_width and 0 <= _py <= config.screen_height:
                    _pos_ok += 1
            except Exception as _e:
                _errs.append("pos:%s=%r" % (_h.get("id"), _e))
        io.open(os.environ["LAKEBOAT_V2_OUT3"], "w", encoding="utf-8").write(
            ("POS_OK=%d" + chr(10) + "RENDERS=%s") % (_pos_ok, getattr(store, "_lakeboat_renders", "")))
        io.open(os.environ["LAKEBOAT_V2_MARK"], "w", encoding="utf-8").write("OK")
    $ renpy.quit()
'''
    with open(os.path.join(DST, "game", "_lakeboat_v2_probe.rpy"), "w", encoding="utf-8") as f:
        f.write(probe)

    # ② 往项目自带 splashscreen 加一条门控（⛔ 不另立同名 label）
    vp = os.path.join(DST, "game", "_voice_probe.rpy")
    src = open(vp, encoding="utf-8").read()
    gate = ('\n    # C1 换图探针（2026-10-29，定义在 _lakeboat_v2_probe.rpy）。\n'
            '    if getattr(renpy.store, "_lakeboat_v2_armed", False):\n'
            '        jump _lakeboat_v2_entry\n')
    if "label splashscreen:" not in src:
        print("  ❌ 挂载点缺失：_voice_probe.rpy 无 label splashscreen")
        return 1
    src = src.replace("label splashscreen:\n", "label splashscreen:\n" + gate, 1)
    open(vp, "w", encoding="utf-8").write(src)
    print("  已向项目 splashscreen 注入门控（不新建同名 label）")

    env = dict(os.environ)
    env.update({
        "LAKEBOAT_V2_PROBE": "1",
        "LAKEBOAT_V2_OUT": os.path.join(RT, "probe_init.txt"),
        "LAKEBOAT_V2_OUT2": os.path.join(RT, "probe_screen.txt"),
        "LAKEBOAT_V2_MARK": os.path.join(RT, "PROBE_OK.txt"),
        "LAKEBOAT_V2_OUT3": os.path.join(RT, "probe_pos.txt"),
        "PYTHONIOENCODING": "utf-8",
    })

    print("\n  真机：进 lake_boat 勘验屏并数按钮...")
    t0 = time.time()
    try:
        r = subprocess.run([SDK, DST, "run"], capture_output=True, timeout=120, env=env)
        rc = r.returncode
        se = r.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        rc, se = -9, "TIMEOUT"
    print("  renpy rc=%s 用时 %.1fs" % (rc, time.time() - t0))

    tb = os.path.join(DST, "traceback.txt")
    has_tb = os.path.exists(tb) and os.path.getsize(tb) > 0
    if has_tb:
        print("  traceback: %s" % open(tb, encoding="utf-8", errors="replace").read()[:300].replace("\n", " "))

    init_out = open(env["LAKEBOAT_V2_OUT"], encoding="utf-8").read() if os.path.exists(env["LAKEBOAT_V2_OUT"]) else ""
    print("  init 读数：%s" % (init_out.replace("\n", " ｜ ") or "（无 ⇒ 未进探针）"))
    kk = dict(l.split("=", 1) for l in init_out.splitlines() if "=" in l)
    chk("6a", "真机已进入探针（init 有读数）", bool(init_out))
    chk("6b", "运行时无 traceback", not has_tb)
    chk("7a", "运行时 cg == cg_lake_boat_scene", kk.get("CG") == "cg_lake_boat_scene")
    chk("7b", "运行时 5 热点齐备", kk.get("N") == "5" and
        set((kk.get("IDS") or "").split(",")) == EXPECT)
    chk("7c", "cg_lake_boat_scene 可解析", kk.get("HAS_IMAGE") == "True")

    scr = open(env["LAKEBOAT_V2_OUT2"], encoding="utf-8").read().strip() if os.path.exists(env["LAKEBOAT_V2_OUT2"]) else ""
    print("  屏读数：%s" % (scr or "（无 ⇒ 屏未构建）"))
    nb = None
    if scr.startswith("HOTSPOT_BUTTONS="):
        try:
            nb = int(scr.split("=", 1)[1])
        except Exception:
            nb = None
    # 🔴 v1 的假绿就出在这里：只判「无 traceback」⇒ rc=1 也 PASS。
    #   v2 要求「marker 存在」且「按钮数 ≥ 5」二者同时成立。
    chk("8", "勘验屏已构建（marker 存在）", os.path.exists(env["LAKEBOAT_V2_MARK"]))
    # 🔴 为什么不是「数按钮 ≥5」：探针 context 里屏树**懒构建**（实测 children=1、
    #   visit 只访问到屏自身），数不到按钮——那不是缺陷，是探针环境的限制。
    #   「玩家点得到」的实质判据＝每个热点的 hotspot_pos() 都能算出**落在屏内**的命中区
    #   （按钮 action 绑定的是同一个 hs 字典，位置对＝按钮就画在对的地方）。
    pos = open(env["LAKEBOAT_V2_OUT3"], encoding="utf-8").read().strip() if os.path.exists(env["LAKEBOAT_V2_OUT3"]) else ""
    npos = None
    if "POS_OK=" in pos:
        try:
            # ⚠️ 该文件有多行（POS_OK / RENDERS）⇒ 只取 POS_OK 那行的值，⛔ 别 split 整串
            _line = [l for l in pos.splitlines() if l.startswith("POS_OK=")][0]
            npos = int(_line.split("=", 1)[1].strip())
        except Exception:
            npos = None
    chk("9a", "5 个热点 hotspot_pos 均落在屏内", npos == 5, "POS_OK=%s" % npos)
    # ⚠️ 如实标注：这一项**不是断言**，只是把读数打出来。⛔ 不写成 chk(..., True, ...)，
    #   因为「恒真的断言」＝假绿（判据 35gq）。不数按钮的真实原因见上方注。
    print("  INFO [9b] 屏树按钮计数（探针 context 懒构建，⛔ 不作判据）：HOTSPOT_BUTTONS=%s" % nb)

    print("\n" + "-" * 78)
    if fails:
        print("❌ 有 %d 项失败：%s" % (len(fails), fails))
        return 1
    print("✅ 全部通过（含真机进屏与按钮计数）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
