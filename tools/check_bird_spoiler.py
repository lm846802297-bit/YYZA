#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_bird_spoiler.py —— 鸦DLC 信息投放表门禁 17 断言（2026-10-18 主人裁定 m00849「避免剧透」）。

检查「鸦卡驳回演出」是否按《鸦DLC_信息投放表_20261018.md》§三/§四/§五/§七 落地：
1. BIRD_REBUTTAL_REVEAL 存在，L3 行号集 == {8862, 8878, 8892}（终局真相，锁 ch26）
2. BIRD_CARD_VISIBLE 覆盖全部 8 张 C1 卡
3. bird_rebuttals_visible / bird_card_revealed 用 re.search 抓 **L####** 行号查映射
4. hs_submit_bird 含分级门控（bird_card_revealed / bird_rebuttals_visible）＋ try/finally 恢复
5. 鸦手账屏含 bird_card_revealed 过滤 ＋ bird_rebuttals_visible 渲染
6. C1 卡所有 L3 反证行号在映射里且值 == 26
7. 🔴 核心逻辑模拟：ch01/ch14/ch23 提交 A5/A1/A3 → 不含 L3；ch26 → 含

方法：静态分析（读源码字符串，⛔ 不跑 Ren'Py）＋ 独立复现 bird_rebuttals_visible 逻辑做逻辑模拟。
退出码语义：0 = 全 PASS；N = N 个断言失败。
"""
import ast
import os
import re
import sys
import textwrap
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HS = os.path.join(ROOT, "YYZA", "game", "systems", "hypothesis_system.rpy")
SCREEN = os.path.join(ROOT, "YYZA", "game", "screens", "nohu_bird_notebook_screen.rpy")
CARDS = os.path.join(ROOT, "YYZA", "game", "data", "solution_cards.rpy")
CLUES = os.path.join(ROOT, "YYZA", "game", "data", "nohu_clues.rpy")

# 权威 L3 行号集（终局真相，锁 ch26）—— 投放表 §3.2
# L8888 于 2026-10-18 落地时升 L3（乙骨作人偶替大镜是 ch26 H 段内容）
AUTHORITATIVE_L3 = {8862, 8866, 8874, 8878, 8888, 8892}
BIRD_CARDS = ["C1-A1", "C1-A2", "C1-A3", "C1-A4", "C1-A5", "C1-A6", "C1-A7", "C1-A8"]


def _read(p):
    try:
        with open(p, "r", encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        print(f"  [FAIL] 读不到 {p}: {e}")
        return ""


def _fn_body(src, name):
    """按行解析抓函数体（.rpy 非纯 py，不能 ast）。"""
    lines = src.splitlines()
    start = None
    for i, ln in enumerate(lines):
        m = re.match(r"^(\s*)def %s\(" % re.escape(name), ln)
        if m:
            start = i
            break
    if start is None:
        return ""
    indent = len(lines[start]) - len(lines[start].lstrip())
    body = []
    for ln in lines[start + 1:]:
        if ln.strip() and len(ln) - len(ln.lstrip()) <= indent:
            break
        body.append(ln)
    return "\n".join(body)


def _grab_dict(src, name):
    """抓 `NAME = {` ... `}` 块，返回 {key: value} 字典。
    支持字符串键（BIRD_CARD_VISIBLE 的 "C1-A1"）与纯数字键（BIRD_REBUTTAL_REVEAL）。"""
    m = re.search(r"%s\s*=\s*\{(.*?)\n\s*\}" % re.escape(name), src, re.S)
    if not m:
        return {}
    out = {}
    # 先抓字符串键 "X": N
    for pair in re.finditer(r'"([^"]+)"\s*:\s*(\d+)', m.group(1)):
        k = pair.group(1)
        try:
            k = int(k)
        except ValueError:
            pass
        out[k] = int(pair.group(2))
    # 再补纯数字键 K: N（不被字符串键覆盖）
    for pair in re.finditer(r'(\d+)\s*:\s*(\d+)', m.group(1)):
        if int(pair.group(1)) not in out:
            out[int(pair.group(1))] = int(pair.group(2))
    return out


def _c1_cards(cards_src):
    result = {}
    for line in cards_src.splitlines():
        m = re.match(r'\s*"(C1-A[1-8])":\s*dict\(', line)
        if not m:
            continue
        call = ast.parse("{" + line.strip().rstrip(",") + "}", mode="eval").body.values[0]
        result[m.group(1)] = {kv.arg: ast.literal_eval(kv.value) for kv in call.keywords}
    return result


def _c1_rebuttals(cards_src):
    return {sid: [int(n) for row in card["rebuttals"]
                  for start in re.findall(r"^\*\*(L\d+(?:[／/]L\d+)*)\*\*", row)
                  for n in re.findall(r"L(\d+)", start)]
            for sid, card in _c1_cards(cards_src).items()}


def main():
    fails = []
    hs = _read(HS)
    screen = _read(SCREEN)
    cards = _read(CARDS)
    clues = _read(CLUES)

    reveal = _grab_dict(hs, "BIRD_REBUTTAL_REVEAL")
    visible = _grab_dict(hs, "BIRD_CARD_VISIBLE")
    vis_fn = _fn_body(hs, "bird_rebuttals_visible")
    card_fn = _fn_body(hs, "bird_card_revealed")
    submit_fn = _fn_body(hs, "hs_submit_bird")

    # 1) L3 行号集
    l3 = {k for k, v in reveal.items() if v >= 26}
    if l3 == AUTHORITATIVE_L3:
        print("  [OK ] 1  L3 行号集 == 权威集", sorted(l3))
    else:
        fails.append(1)
        print(f"  [FAIL] 1  L3 行号集 != 权威集: {sorted(l3)} vs {sorted(AUTHORITATIVE_L3)}")

    # 2) 8 张卡覆盖
    if all(c in visible for c in BIRD_CARDS):
        print(f"  [OK ] 2  BIRD_CARD_VISIBLE 覆盖 8 张卡")
    else:
        fails.append(2)
        missing = [c for c in BIRD_CARDS if c not in visible]
        print(f"  [FAIL] 2  缺失卡: {missing}")

    # 3) 函数体用 re.search 抓 **L####** 并查映射
    if "re.search" in vis_fn and "BIRD_REBUTTAL_REVEAL" in vis_fn and "rebuttals" in vis_fn:
        print("  [OK ] 3  bird_rebuttals_visible 用 re.search 抓行号查映射")
    else:
        fails.append(3)
        print("  [FAIL] 3  bird_rebuttals_visible 缺 re.search(\\*\\*L\\d+\\*\\*) 或映射查询")

    if "BIRD_CARD_VISIBLE" in card_fn:
        print("  [OK ] 4  bird_card_revealed 用 BIRD_CARD_VISIBLE 门控")
    else:
        fails.append(4)
        print("  [FAIL] 4  bird_card_revealed 缺 BIRD_CARD_VISIBLE 门控")

    # 5) hs_submit_bird 含分级门控 + try/finally
    if "bird_card_revealed(sid)" in submit_fn and "bird_rebuttals_visible(sid)" in submit_fn:
        print("  [OK ] 5  hs_submit_bird 含分级门控")
    else:
        fails.append(5)
        print("  [FAIL] 5  hs_submit_bird 缺 bird_card_revealed/bird_rebuttals_visible 调用")
    if "try:" in submit_fn and "finally:" in submit_fn:
        print("  [OK ] 6  hs_submit_bird 用 try/finally 恢复 rebuttals")
    else:
        fails.append(6)
        print("  [FAIL] 6  hs_submit_bird 缺 try/finally 恢复")

    # 7) 鸦手账屏过滤 + 渲染
    if "bird_card_revealed(_sid)" in screen and "bird_rebuttals_visible(_bird_sel)" in screen:
        print("  [OK ] 7  鸦手账屏含卡可见过滤 + 反证分级渲染")
    else:
        fails.append(7)
        print("  [FAIL] 7  鸦手账屏缺 bird_card_revealed/bird_rebuttals_visible 引用")

    # 8) C1 卡所有 L3 反证行号在映射里且值 == 26
    bad = []
    for card, lines in _c1_rebuttals(cards).items():
        for ln in lines:
            if ln in AUTHORITATIVE_L3:
                if reveal.get(ln) != 26:
                    bad.append(f"{card}:L{ln}")
    if not bad:
        print("  [OK ] 8  C1 卡所有 L3 反证行号均映射到 26")
    else:
        fails.append(8)
        print(f"  [FAIL] 8  L3 反证未锁 26: {bad}")

    # 9-12) 🔴 核心逻辑模拟（独立复现 bird_rebuttals_visible）
    def visible_lines(lines, chapter):
        out = []
        for ln in lines:
            need = reveal.get(ln, 0)
            if chapter >= need:
                out.append(ln)
        return out

    c1 = _c1_rebuttals(cards)
    for chapter, tag in [(1, "ch01"), (14, "ch14"), (23, "ch23"), (26, "ch26")]:
        leaks = []
        for card in BIRD_CARDS:
            for ln in visible_lines(c1[card], chapter):
                if ln in AUTHORITATIVE_L3:
                    leaks.append(f"{card}:L{ln}")
        if chapter == 26:
            # ch26 应全揭示 L3
            if len(leaks) >= len(AUTHORITATIVE_L3):
                print(f"  [OK ] 9-12 {tag}  L3 反证全揭示 ({len(leaks)} 处)")
            else:
                fails.append(9)
                print(f"  [FAIL] 9-12 {tag}  L3 未全揭示: {leaks}")
        else:
            if not leaks:
                print(f"  [OK ] 9-12 {tag}  无 L3 泄露")
            else:
                fails.append(9)
                print(f"  [FAIL] 9-12 {tag}  L3 泄露: {leaks}")

    # 13) 反证分级降级：ch01 提交 A5 时可见反证应 < 全部反证
    for card, chapter in [("C1-A5", 1), ("C1-A3", 1), ("C1-A1", 1)]:
        all_lines = c1[card]
        vis = visible_lines(all_lines, chapter)
        if len(vis) < len(all_lines):
            print(f"  [OK ] 13 {card}@{chapter}  反证分级生效 ({len(vis)}/{len(all_lines)})")
        else:
            fails.append(13)
            print(f"  [FAIL] 13 {card}@{chapter}  反证未分级 ({len(vis)}/{len(all_lines)})")

    # 14) 🔴 门控锚订正（2026-10-18 重大 bug）：_bird_chapter() 必须返回**剧本章号**
    #     （从 NOHU_CHAPTERS[下标].key 解析），⛔ 不得直接 `int(store.nohu_chapter)`
    #     —— store.nohu_chapter 是 **NOHU_CHAPTERS 下标**（nohu_explore.rpy L192
    #     `NOHU_CHAPTERS[_i]`），与阈值坐标系不一致 → 门控阈值**整体错位 1 章**
    #     （ch14 的下标＝13，A1 阈值 14，旧实现 13>=14=False → ch14 时 A1 不可见）。
    #     真机探针设 1/26 时凑巧通过（1≥A5、26≥一切），掩盖了错位。
    #     tools/_verify_bird_gate_chapter.py 复刻验证 26 章逐章对齐。
    _bc = _fn_body(hs, "_bird_chapter")
    if ("NOHU_CHAPTERS" in _bc and "re.match" in _bc and "nohu_chapter" in _bc
            and not re.search(r"^\s*return int\(store\.nohu_chapter", _bc, re.M)):
        print("  [OK ] 14 _bird_chapter 返回剧本章号（NOHU_CHAPTERS key 解析，非下标）")
    else:
        fails.append(14)
        print("  [FAIL] 14 _bird_chapter 未返回剧本章号（疑似仍用 store.nohu_chapter 下标）")

    # 15) §五 线索发放时点门控（2026-10-18 落地）
    #     NOHU_CLUE_MIN_CHAPTER 存在且含 N04=8/N08=14/N10=9
    #     nohu_gain 调 nohu_clue_available（防御纵深）
    #     _nohu_clue_chapter 用 NOHU_CHAPTERS+re.match 解析章号（同断言14范式）
    clue_min = _grab_dict(clues, "NOHU_CLUE_MIN_CHAPTER")
    gain_fn = _fn_body(clues, "nohu_gain")
    chap_fn = _fn_body(clues, "_nohu_clue_chapter")
    _ok_min = (clue_min.get("N04") == 8 and clue_min.get("N08") == 14
               and clue_min.get("N10") == 9)
    _ok_gain = "nohu_clue_available" in gain_fn
    _ok_chap = ("NOHU_CHAPTERS" in chap_fn and "re.match" in chap_fn
                and "nohu_chapter" in chap_fn)
    if _ok_min and _ok_gain and _ok_chap:
        print("  [OK ] 15 §五 线索门控: NOHU_CLUE_MIN_CHAPTER + nohu_clue_available + _nohu_clue_chapter 均到位")
    else:
        fails.append(15)
        _detail = []
        if not _ok_min:
            _detail.append(f"NOHU_CLUE_MIN_CHAPTER={clue_min}")
        if not _ok_gain:
            _detail.append("nohu_gain 未调 nohu_clue_available")
        if not _ok_chap:
            _detail.append("_nohu_clue_chapter 缺 NOHU_CHAPTERS/re.match/nohu_chapter")
        print(f"  [FAIL] 15 §五 线索门控缺件: {'; '.join(_detail)}")

    # 16) 体验微调批（2026-10-18）：反馈文本清洗管线到位
    #     _bird_feedback_text 存在且调 hs_player_text（剥行号）＋剥计数句（零分母）
    #     hs_submit_bird 的 last_text 赋值走该清洗（⛔ 裸 str((_r or {})…)）
    fb_fn = _fn_body(hs, "_bird_feedback_text")
    if ("hs_player_text" in fb_fn and "没亮出来" in fb_fn
            and "_bird_feedback_text(" in submit_fn
            and 'hs_bird_last_text = str((_r or {}).get("text", ""))' not in submit_fn):
        print("  [OK ] 16 反馈清洗管线 _bird_feedback_text 到位（行号/计数句/提交桥接入）")
    else:
        fails.append(16)
        print("  [FAIL] 16 反馈清洗管线缺件（_bird_feedback_text 或提交桥未接）")

    # 17) 体验微调批：鸦手账屏卡面文本走 hs_player_text（同主线 hypothesis_ui 管线）
    #     🔴 收紧（35my）：⛔ 只查「文件里有这个词」——注释里也写了它 ⇒ 白拿绿；
    #     必须查**两个真实调用点**（summary 行＋反证循环行）都在。
    _scr_code = "\n".join(l for l in screen.splitlines()
                          if not l.strip().startswith("#"))
    if ("hs_player_text(_c.get(\"summary\"" in _scr_code
            and "hs_player_text(str(_r))" in _scr_code):
        print("  [OK ] 17 鸦手账屏接 hs_player_text 清洗（summary＋反证两调用点，剥注释后核）")
    else:
        fails.append(17)
        print("  [FAIL] 17 鸦手账屏未接 hs_player_text（行号会裸上屏）")

    # 18) 体验批·再提交引导（2026-10-18 主人授权 B；2026-10-19 批两次收紧）：
    #     ① _bird_more_hint 存在且**首查提交状态**（未提交不许误 True——真机探针实证）
    #     ② 屏面接线查**真实调用形态** `and _bird_more_hint(_bird_sel)`＋⛔ 禁
    #       `_bird_more_hint_fn`（名字错＝NameError）＋**局部变量遮蔽核对**：
    #       屏内 `$ _bird_more_hint =`（bool 赋值）会遮蔽全局函数 ⇒ 下一帧
    #       TypeError 'bool' is not callable（试玩探针实锤）⇒ 只许 `_bird_show_hint`。
    #       ⭐ 屏面接线必须真开屏验，静态字符串核对只是底线。
    #     ③ 文案⛔ 含数字/缺口词（零分母·文案级自查；动态计数句由断言 16 管运行时）
    hint_fn = _fn_body(hs, "_bird_more_hint")
    # 2026-12-11：屏面文案改为无「还有」缺口暗示的版本，门禁同步新文案（零分母不放宽）。
    _hint_copy = "（再想想——也许换个角度就通了。）"
    _bad_words = ["条没亮出来", "还有 ", "还剩", "未解锁", "共 "]
    _copy_clean = (_hint_copy in screen
                   and not any(w in _hint_copy for w in _bad_words))
    if ("hs_results or {}).get(sid) != \"rejected\"" in hint_fn
            and "bird_rebuttals_visible" in hint_fn
            and "hs_reveal_count" in hint_fn
            and "and _bird_more_hint(_bird_sel)" in _scr_code
            and "_bird_more_hint_fn" not in _scr_code
            and "_bird_show_hint = _bird_state" in _scr_code
            and "if _bird_show_hint:" in _scr_code
            and _copy_clean):
        print("  [OK ] 18 再提交引导：状态门＋判据＋屏接线（真名＋无遮蔽）＋文案零分母")
    else:
        fails.append(18)
        print("  [FAIL] 18 再提交引导缺件（状态门/判据/屏接线/遮蔽/文案）")

    # 19) 直接执行源码门控，使用真实卡面；不能用另写的过滤器代替。
    chapters = _read(os.path.join(ROOT, "YYZA", "game", "data", "nohu_chapters.rpy"))
    keys = re.findall(r'\{"key": "(ch[0-9-]+)",\s*"label": "nohu_', chapters)
    try:
        c1_cards = _c1_cards(cards)
        ctx = dict(
            store=SimpleNamespace(nohu_chapter=0),
            NOHU_CHAPTERS=[{"key": key} for key in keys],
            SOLUTION_CARDS=c1_cards,
            BIRD_CARD_VISIBLE=visible,
            BIRD_REBUTTAL_REVEAL=reveal,
        )
        for name, args in (("_bird_chapter", ""), ("_bird_chapter_closed", "chapter"),
                           ("bird_card_revealed", "sid"), ("bird_rebuttals_visible", "sid")):
            body = textwrap.dedent(_fn_body(hs, name))
            exec("def {}({}):\n{}".format(name, args, textwrap.indent(body, "    ")), ctx)
        rows = ctx["bird_rebuttals_visible"]
        available = ctx["bird_card_revealed"]
        def at(key, done=False):
            ctx["store"].nohu_chapter = keys.index(key) + int(done)

        at("ch14")
        assert not rows("C1-A2")
        at("ch14", True)
        early = rows("C1-A2")
        assert len(early) == 1 and early[0].startswith("**L5142／L5194**")
        assert available("C1-A1")
        assert not rows("C1-A1")
        at("ch23")
        assert not rows("C1-A3")
        at("ch23", True)
        assert len(rows("C1-A3")) == 2
        at("ch25")
        assert not any(available(sid) for sid in ("C1-A7", "C1-A8"))
        assert not rows("C1-A6")
        at("ch25", True)
        assert all(available(sid) for sid in ("C1-A7", "C1-A8"))
        assert len(rows("C1-A6")) == 1
        assert len(rows("C1-A7")) == len(rows("C1-A8")) == 2
        assert not rows("C1-A1")
        assert rows("C1-A2") == early
        at("ch26", True)
        assert len(rows("C1-A1")) == 3
        assert rows("C1-A2")[:1] == early and len(rows("C1-A2")) == 3
        at("ch26")
        assert rows("C1-A2") == early
        # Every previously shown prefix remains stable when the chapter moves forward.
        previous = {sid: [] for sid in BIRD_CARDS}
        for index in range(len(keys) + 1):
            ctx["store"].nohu_chapter = index
            for sid in BIRD_CARDS:
                current = rows(sid)
                assert current[:len(previous[sid])] == previous[sid], (index, sid)
                previous[sid] = current
        # Old saves may contain feedback made before the stricter chapter gates.
        # The card itself stays visible at ch14, so filtering cards is not enough.
        for name, args in (("bird_last_feedback", "sid"),
                           ("bird_card_result", "sid"),
                           ("_bird_remember_feedback", "sid, text, result")):
            body = textwrap.dedent(_fn_body(hs, name))
            exec("def {}({}):\n{}".format(name, args, textwrap.indent(body, "    ")), ctx)
        feedback = ctx["bird_last_feedback"]
        verdict = ctx["bird_card_result"]
        state = ctx["store"]
        at("ch14")
        state.hs_bird_last_sid = "C1-A1"
        state.hs_bird_last_text = "stored ending feedback"
        assert available("C1-A1") and not feedback("C1-A1"), "legacy feedback leaked"
        state.hs_results = {"C1-A1": "rejected"}
        assert not verdict("C1-A1"), "legacy verdict leaked"
        ctx["_bird_remember_feedback"]("C1-A5", "early judgment", "partial")
        assert verdict("C1-A5") == "partial"
        at("ch26", True)
        ctx["_bird_remember_feedback"]("C1-A1", "new ending feedback", "rejected")
        assert feedback("C1-A1") == "new ending feedback"
        assert not feedback("C1-A2")
        for key, closed in (("ch26", False), ("ch25", True), ("ch14", False)):
            at(key, closed)
            assert available("C1-A1") and not feedback("C1-A1"), (key, closed)
            assert not verdict("C1-A1"), (key, closed)
            assert verdict("C1-A5") == "partial", (key, closed)
        at("ch26", True)
        assert feedback("C1-A1") == "new ending feedback"
        assert verdict("C1-A1") == "rejected"
        at("ch14")
        ctx["_bird_remember_feedback"]("C1-A1", "current feedback", "thought")
        assert feedback("C1-A1") == "current feedback"
        state.nohu_bird_feedback_chapter = "13"
        assert not feedback("C1-A1")
        explore = _read(os.path.join(ROOT, "YYZA", "game", "systems", "nohu_explore.rpy"))
        body = textwrap.dedent(_fn_body(explore, "nohu_enter"))
        ctx["NOHU_START"] = "start"
        state.hs_results = {"main": "verified"}
        exec("def nohu_enter():\n" + textwrap.indent(body, "    "), ctx)
        ctx["nohu_enter"]()
        at("ch26", True)
        assert state.nohu_bird_feedback_chapter is None and not feedback("C1-A1")
        assert state.hs_results == {"main": "verified"}
        assert state.nohu_bird_card_results == {} and not verdict("C1-A5")
        assert "$ _bird_state = bird_card_result(_bird_sel)" in _scr_code
        assert "bird_last_feedback(_bird_sel)" in _scr_code and "store.hs_bird_last_text" not in _scr_code
        assert _scr_code.count("if _bird_sel_visible:") == 2
        print("  [OK ] 19 实际卡面：复合行号、章前后及回退、旧揭示序号")
    except (AssertionError, ValueError, SyntaxError, NameError, StopIteration) as exc:
        fails.append(19)
        print(f"  [FAIL] 19 反证时点门控：{exc}")

    # 20) 第二幕可进阁楼，但终局暗门只在第四幕可走；旧按钮也不能绕过。
    sites = _read(os.path.join(ROOT, "YYZA", "game", "data", "nohu_sites.rpy"))
    ending = _read(os.path.join(ROOT, "YYZA", "game", "script", "nohu_ending_main.rpy"))
    try:
        trapdoor = re.search(r'\{"id": "act_trapdoor"[^}]+\}', sites)[0]
        threshold = int(re.search(r'"min_act": (\d+)', trapdoor)[1])
        trap, ordinary = {"id": "act_trapdoor", "min_act": threshold}, {"id": "ordinary"}
        ctx = dict(store=SimpleNamespace(nohu_act=1),
                   NOHU_SITES={"attic": {"hotspots": [ordinary, trap]}})
        for name, arg in (("nohu_hotspot_available", "hotspot"), ("nohu_sorted_hotspots", "pid")):
            body = textwrap.dedent(_fn_body(sites, name))
            exec("def {}({}):\n{}".format(name, arg, textwrap.indent(body, "    ")), ctx)
        for act in (1, 2, 3, 4, 3):
            ctx["store"].nohu_act = act
            assert ctx["nohu_sorted_hotspots"]("attic") == ([ordinary, trap] if act == 4 else [ordinary])
        assert re.search(r'label nohu_attic_trapdoor:\s*(?:#[^\n]*\n\s*)?if not nohu_hotspot_available\(nohu_find_hotspot\("attic", "act_trapdoor"\)\):\s*return', ending)
        print("  [OK ] 20 阁楼保留探索，暗门仅第四幕可见可进")
    except (AssertionError, TypeError, ValueError, SyntaxError, NameError) as exc:
        fails.append(20)
        print(f"  [FAIL] 20 阁楼暗门门控：{exc}")

    # 21) Legacy/rollback counters must not jump ahead on the next submission.
    try:
        sid, main_sid = "C1-A1", "U1-test"
        rows = ["first clue", "second clue", "third clue"]
        cards = {sid: {"case": "C1", "rebuttals": rows}}
        for mode in ("legacy", "rollback", "restart", "valid"):
            retries = {sid: 4, main_sid: 5}
            store = SimpleNamespace(hs_retries=retries, nohu_chapter=2)
            if mode != "legacy":
                store.nohu_bird_card_results = ({sid: (4, "rejected")} if mode == "rollback"
                                                else {sid: (2, "rejected")} if mode == "valid" else {})
            ctx = dict(store=store, NOHU_CHAPTERS=[{}, {}, {}, {}], SOLUTION_CARDS=cards,
                       hs_results={sid: "rejected", main_sid: "verified"},
                       hs_reveal_count={sid: 1 if mode == "valid" else 3, main_sid: 2},
                       hs_retries=retries, hs_drive_state=lambda _: "full",
                       _hs_rebuttal_rows=lambda k: cards[k]["rebuttals"],
                       hs_can_reject=lambda _: True, rc_confirms_hypothesis=lambda _: False,
                       HS_SUPPORT_ONLY=set(), bird_card_revealed=lambda _: True,
                       bird_rebuttals_visible=lambda _: rows[:2], _bird_feedback_text=lambda t, _: t,
                       hs_timeline_add=lambda _: None, renpy=SimpleNamespace(restart_interaction=lambda: None))
            for name, args in (("hs_submit", "sid"), ("hs_submit_bird", "sid"),
                               ("bird_card_result", "sid"), ("_bird_remember_feedback", "sid, text, result")):
                body = textwrap.dedent(_fn_body(hs, name))
                exec("def {}({}):\n{}".format(name, args, textwrap.indent(body, "    ")), ctx)
            assert ctx["hs_submit_bird"](sid) is None
            assert ctx["hs_reveal_count"][sid] == (2 if mode == "valid" else 1), mode
            assert retries.get(sid, 0) == (5 if mode == "valid" else 0), mode
            if mode != "valid":
                assert "first clue" in store.hs_bird_last_text and "second clue" not in store.hs_bird_last_text
                ctx["hs_submit_bird"](sid)
                assert ctx["hs_reveal_count"][sid] == 2 and retries[sid] == 1, mode
            assert "third clue" not in store.hs_bird_last_text and cards[sid]["rebuttals"] == rows
            assert ctx["hs_results"][main_sid] == "verified" and ctx["hs_reveal_count"][main_sid] == 2
            assert retries[main_sid] == 5
        print("  [OK ] 21 DLC verdict restart and progressive reveal")
    except (AssertionError, TypeError, ValueError, SyntaxError, NameError, StopIteration) as exc:
        fails.append(21)
        print(f"  [FAIL] 21 DLC progression: {exc}")

    if fails:
        print(f"\nRESULT: FAIL ({len(fails)} 断言失败: {fails})")
        return 1
    print("\nRESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())