# -*- coding: utf-8 -*-
"""鸦DLC 玩家面接线桥（hs_submit_bird）回归（不依赖 Ren'Py 运行时）。

2026-10-18 P4 玩家面接线：
· hs_submit_bird(sid) 是鸦侧专属提交包装，⛔ 不得耦合主线副作用。
· hs_get_resonance_quote 必须排除 case="C1"（鸦卡不进主线残响）。
· 鸦手账屏必须挂 Function("hs_submit_bird", _bird_sel) 提交按钮。

判据出处：文件存放规范 §九·补「鸦侧三袋与主线零共享」硬判据③。
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
HS = (ROOT / "YYZA/game/systems/hypothesis_system.rpy").read_text(encoding="utf-8")
SCREEN = (ROOT / "YYZA/game/screens/nohu_bird_notebook_screen.rpy").read_text(encoding="utf-8")


def _fn_body(src, name):
    """抓取 def <name>(...) 的函数体（到下一个同缩进 def 之前）。

    按行解析（.rpy 非纯 py，不能用 ast）：逐行扫描顶层缩进 4 的 def，
    命中目标名字后收集后续行，遇到下一个 `    def ` 或顶层注释即停。
    """
    lines = src.split("\n")
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith("    def ") and name in ln.split("def ")[1].split("(")[0]:
            start = i
            break
    assert start is not None, "未找到函数定义：%s" % name
    body = []
    for ln in lines[start + 1:]:
        if ln.startswith("    def ") or (ln and not ln.startswith((" ", "\t"))):
            break
        body.append(ln)
    return "\n".join(body)


def test_submit_bird_exists_and_returns_none():
    body = _fn_body(HS, "hs_submit_bird")
    assert "hs_submit(sid)" in body, "hs_submit_bird 必须调用 hs_submit"
    assert "hs_timeline_add(sid)" in body, "hs_submit_bird 必须调用 hs_timeline_add"
    assert "renpy.restart_interaction()" in body, "hs_submit_bird 必须 restart_interaction"
    assert re.search(r"return None", body), "Function action 必须返回 None（否则被放大为结束交互）"


def test_submit_bird_no_mainline_coupling():
    """鸦卡提交 ⛔ 不得触发主线耦合副作用。"""
    body = _fn_body(HS, "hs_submit_bird")
    forbidden = [
        "hs_reflect_on_rejection",  # 发主线线索
        "hs_check_resonance",       # 主线共振奖励
        "hs_analyze_style",         # 主线风格统计
        "hs_trigger_resonance",     # 主线残响引用（会把鸦卡 title 带进主线手账）
        "hs_get_resonance_quote",   # 同上
        "hs_check_achievements",
    ]
    for f in forbidden:
        # ⛔ docstring 里会提及这些函数名作说明，⛔ 不能算调用——
        #    只判「是否作为函数调用出现」（后跟 "("）。
        assert (f + "(") not in body, "hs_submit_bird 含主线耦合副作用调用：%s" % f


def test_resonance_quote_excludes_c1():
    """主线残响不得引用鸦卡（case="C1"）。"""
    body = _fn_body(HS, "hs_get_resonance_quote")
    assert '"C1"' in body, "hs_get_resonance_quote 未排除 C1"
    assert "continue" in body, "排除 C1 应使用 continue"


def test_bird_screen_has_submit_button():
    """鸦手账屏必须挂 hs_submit_bird 提交按钮。"""
    assert 'Function("hs_submit_bird", _bird_sel)' in SCREEN, "鸦手账屏缺提交按钮"


def test_bird_screen_not_using_mainline_submit_ui():
    """鸦手账屏 ⛔ 不得调主线 hs_submit_ui（会把鸦卡带进主线手账逻辑）。

    注释里可提及该名字作说明，⛔ 只能判「是否作为 action 调用」出现。
    """
    assert 'Function("hs_submit_ui"' not in SCREEN, "鸦手账屏误调主线 hs_submit_ui"


def test_bird_spoiler_gates():
    """分级门控（信息投放表 §三/§四/§七，2026-10-18 主人裁定「避免剧透」）。
    必须在 hs_submit_bird 与鸦手账屏都落地。"""
    body = _fn_body(HS, "hs_submit_bird")
    assert "bird_card_revealed(sid)" in body, "hs_submit_bird 未做卡可见性门控（§四）"
    assert "bird_rebuttals_visible(sid)" in body, "hs_submit_bird 未做反证分级门控（§三）"
    assert "finally:" in body, "hs_submit_bird 未用 try/finally 恢复 rebuttals"
    vis = _fn_body(HS, "bird_rebuttals_visible")
    assert r're.search(r"\*\*L(\d+)\*\*"' in vis, "bird_rebuttals_visible 未抓 **L####** 行号"
    assert "BIRD_REBUTTAL_REVEAL" in vis, "bird_rebuttals_visible 未查映射表"
    assert "bird_card_revealed(_sid)" in SCREEN, "鸦手账屏卡列表未做可见性门控（§四）"
    assert "bird_rebuttals_visible(_bird_sel)" in SCREEN, "鸦手账屏反证未做分级渲染（§三）"


if __name__ == "__main__":
    test_submit_bird_exists_and_returns_none()
    test_submit_bird_no_mainline_coupling()
    test_resonance_quote_excludes_c1()
    test_bird_screen_has_submit_button()
    test_bird_screen_not_using_mainline_submit_ui()
    test_bird_spoiler_gates()
    print("PASS: hs_submit_bird 隔离桥成立（鸦侧提交不耦合主线）＋分级门控（信息投放表）")