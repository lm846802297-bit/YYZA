#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_player_text_render.py —— check_player_text_render.py 的阳性对照（2026-12-14）

八段：
  ① 基线：真卡库＋真推理链＋真系统脚本＋真 Pattern 剧场＋真 screens/systems ⇒ 期望 rc=0（零候选），
     扫描面含推理链 21 条、可驳回卡与反证字段、pattern_line 10 条、演出标题/行 20 字段、
     演出固定文案 18 条、全仓 UI 固定文案 1454 条／118 文件与回访追记 44 条。
  ② 注入卡库：临时卡库塞一条 `。残句测试`＋坏 `pattern_line` ⇒ 期望 rc=1 且输出含「行首标点/英文占位」并点名 pattern_line。
  ③ 注入推理链：临时 reasoning_chains.rpy 塞一条坏推导 `(, , Modus Ponens)` ⇒ 期望 rc=1 且命中 RC_ZZ_BAD。
  ④ 注入追记：临时 hypothesis_system.rpy 把 AP-A1 换成 `——TODO 占位` ⇒ 期望 rc=1 且点名 AP-A1／revisited_note／英文占位。
  ⑤ 注入演出文案：临时 pattern_theatre.rpy 把 `被划掉的假设` 改成带 TODO ⇒ 期望 rc=1 且点名 PT_STATIC／英文占位。
  ⑥ 注入全仓 UI 文案：临时 screen 文件（PTR_SCREEN_EXTRA）塞一条 `text "TODO 残句"` ⇒ 期望 rc=1 且点名 SCREEN_STATIC／英文占位。
  ⑦ 注入可驳回卡反证：临时卡库塞可驳回卡 `ZZ-X2`（rebuttal 写 `它把的结论`，验断句残句）与 `ZZ-X3`（rebuttal 写 `这是设计意图而非缺陷`，验研发口径）、`ZZ-X4`（rebuttal 写 `这一结论仍可回指`，验 F03 工艺词）⇒ 期望 rc=1 且同时点名 ZZ-X2/断句残句、ZZ-X3/研发口径 与 ZZ-X4/F03 残留工艺词（只有可驳回卡 STRICT 面能命中）。
  ⑧ 还原：临时文件删除，真卡库、真推理链、真系统脚本与真 Pattern 剧场 md5 不变。

⛔ 只读真卡库；注入只写 %TEMP%。退出码 0=全过｜1=对照失败。
"""
import hashlib
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CHECKER = Path(__file__).with_name("check_player_text_render.py")
CARDS = ROOT / "YYZA" / "game" / "data" / "solution_cards.rpy"
CHAINS = ROOT / "YYZA" / "game" / "data" / "reasoning_chains.rpy"
SYSTEM = ROOT / "YYZA" / "game" / "systems" / "hypothesis_system.rpy"
PATTERN_THEATRE = ROOT / "YYZA" / "game" / "systems" / "pattern_theatre.rpy"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cards_path=None, chains_path=None, system_path=None, pattern_theatre_path=None, screen_extra=None):
    env = dict(os.environ)
    if cards_path:
        env["PTR_CARDS"] = str(cards_path)
    if chains_path:
        env["PTR_CHAINS"] = str(chains_path)
    if system_path:
        env["PTR_SYSTEM"] = str(system_path)
    if pattern_theatre_path:
        env["PTR_PATTERN_THEATRE"] = str(pattern_theatre_path)
    if screen_extra:
        env["PTR_SCREEN_EXTRA"] = str(screen_extra)
    p = subprocess.run([sys.executable, "-X", "utf8", str(CHECKER)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    before = md5(CARDS)
    chains_before = md5(CHAINS)
    system_before = md5(SYSTEM)
    pt_before = md5(PATTERN_THEATRE)
    rc0, out0 = run()
    ok0 = (rc0 == 0 and "零候选" in out0 and "推理链 21 条" in out0 and "pattern_line 10 条" in out0
           and "回访追记 44 条" in out0 and "演出标题/行 20 字段" in out0 and "演出固定文案 18 条" in out0
           and "可驳回卡 " in out0 and "反证字段 " in out0
           and "全仓 UI 固定文案 1454 条／118 文件" in out0)
    ok0_all = "全仓 UI 固定文案 1454 条／118 文件" in out0
    print("① 基线    rc=%d  零候选=%s  推理链面=%s  pattern_line面=%s  追记面=%s  演出面=%s  可驳回卡面=%s  全仓文案面=%s  %s"
          % (rc0, "零候选" in out0, "推理链 21 条" in out0, "pattern_line 10 条" in out0,
             "回访追记 44 条" in out0, ("演出标题/行 20 字段" in out0 and "演出固定文案 18 条" in out0),
             ("可驳回卡 " in out0 and "反证字段 " in out0),
             ok0_all, "PASS" if ok0 else "FAIL"))

    src = io.open(CARDS, encoding="utf-8").read()
    marker = "SOLUTION_CARDS = {"
    if marker not in src:
        print("⛔ 注入点缺失（找不到 %r）" % marker)
        return 1
    bad = '    "ZZ-X1": dict(case="U1", title="。残句测试", summary="TODO 占位测试", pattern_line="D-09，TODO 占位", rebuttals=["。残句"], drive=[], layer=0, status="已实装"),\n'
    injected = src.replace(marker, marker + "\n" + bad, 1)

    tmp = Path(tempfile.mkdtemp(prefix="yyza_ptr_")) / "solution_cards.rpy"
    tmp.write_text(injected, encoding="utf-8")
    rc1, out1 = run(tmp)
    ok1 = (rc1 == 1 and ("行首标点" in out1 or "英文占位" in out1) and "ZZ-X1" in out1 and "pattern_line" in out1)
    print("② 注入    rc=%d  命中残句/占位=%s  命中卡号=%s  命中 pattern_line=%s  %s"
          % (rc1, ("行首标点" in out1 or "英文占位" in out1), "ZZ-X1" in out1, "pattern_line" in out1, "PASS" if ok1 else "FAIL"))
    try:
        tmp.unlink()
        tmp.parent.rmdir()
    except OSError:
        pass

    bad_chain = ('    "RC_ZZ_BAD": {\n'
                 '        "name": "残句测试",\n'
                 '        "hint": "完整。",\n'
                 '        "conclusion": "完整。",\n'
                 '        "steps": [],\n'
                 '        "proof": {"symbols": {"A": "测试"}, "axioms": ["A1: A"],\n'
                 '                  "derivation": ["S1: A (, , Modus Ponens)"], "conclusion": "测试。"},\n'
                 '    },\n')
    csrc = io.open(CHAINS, encoding="utf-8").read()
    cmarker = "default REASONING_CHAINS = {"
    injected_c = csrc.replace(cmarker, cmarker + "\n" + bad_chain, 1)
    ctmp = Path(tempfile.mkdtemp(prefix="yyza_ptr_chain_")) / "reasoning_chains.rpy"
    ctmp.write_text(injected_c, encoding="utf-8")
    rc2, out2 = run(chains_path=ctmp)
    ok2 = (rc2 == 1 and "RC_ZZ_BAD" in out2 and ("括号残句" in out2 or "重复标点" in out2))
    print("③ 推理链注入    rc=%d  命中 RC_ZZ_BAD=%s  命中括号残句=%s  %s"
          % (rc2, "RC_ZZ_BAD" in out2, ("括号残句" in out2 or "重复标点" in out2), "PASS" if ok2 else "FAIL"))
    try:
        ctmp.unlink()
        ctmp.parent.rmdir()
    except OSError:
        pass

    ssrc = io.open(SYSTEM, encoding="utf-8").read()
    old_note = '"AP-A1": "——她们死在第六天。后面还有三桩。",'
    assert old_note in ssrc, "注入点缺失：AP-A1 追记"
    injected_s = ssrc.replace(old_note, '"AP-A1": "——TODO 占位",', 1)
    stmp = Path(tempfile.mkdtemp(prefix="yyza_ptr_note_")) / "hypothesis_system.rpy"
    stmp.write_text(injected_s, encoding="utf-8")
    rc3, out3 = run(system_path=stmp)
    ok3 = (rc3 == 1 and "AP-A1" in out3 and "revisited_note" in out3 and "英文占位" in out3)
    print("④ 追记注入    rc=%d  命中 AP-A1=%s  命中 revisited_note=%s  命中英文占位=%s  %s"
          % (rc3, "AP-A1" in out3, "revisited_note" in out3, "英文占位" in out3, "PASS" if ok3 else "FAIL"))
    try:
        stmp.unlink()
        stmp.parent.rmdir()
    except OSError:
        pass

    psrc = io.open(PATTERN_THEATRE, encoding="utf-8").read()
    old_pt = 'text "被划掉的假设":'
    assert old_pt in psrc, "注入点缺失：pattern_theatre 固定文案"
    injected_p = psrc.replace(old_pt, 'text "被划掉的假设 TODO":', 1)
    ptmp = Path(tempfile.mkdtemp(prefix="yyza_ptr_pt_")) / "pattern_theatre.rpy"
    ptmp.write_text(injected_p, encoding="utf-8")
    rc4, out4 = run(pattern_theatre_path=ptmp)
    ok4 = (rc4 == 1 and "PT_STATIC" in out4 and "英文占位" in out4)
    print("⑤ 演出文案注入    rc=%d  命中 PT_STATIC=%s  命中英文占位=%s  %s"
          % (rc4, "PT_STATIC" in out4, "英文占位" in out4, "PASS" if ok4 else "FAIL"))
    try:
        ptmp.unlink()
        ptmp.parent.rmdir()
    except OSError:
        pass

    xtmp = Path(tempfile.mkdtemp(prefix="yyza_ptr_screen_")) / "yyza_ptr_screen.rpy"
    xtmp.write_text('screen yyza_ptr_screen():\n    text "TODO 残句"\n', encoding="utf-8")
    rc5, out5 = run(screen_extra=xtmp)
    ok5 = (rc5 == 1 and "SCREEN_STATIC" in out5 and "英文占位" in out5)
    print("⑥ 全仓 UI 文案注入    rc=%d  命中 SCREEN_STATIC=%s  命中英文占位=%s  %s"
          % (rc5, "SCREEN_STATIC" in out5, "英文占位" in out5, "PASS" if ok5 else "FAIL"))
    try:
        xtmp.unlink()
        xtmp.parent.rmdir()
    except OSError:
        pass

    # ⑦ 可驳回卡反证 STRICT 面：普通 COMPILED 不命中「它把的」「设计意图」，
    #   必须由新增 STRICT 面命中（断句残句＋研发口径两条都要验）。
    bad_rej = ('    "ZZ-X2": dict(case="U1", title="残句测试", summary="完整。", nature="推测", '
               'rebuttals=["它把的结论。"], drive=["H01"], layer=0, status="已实装"),\n'
               '    "ZZ-X3": dict(case="U1", title="口径测试", summary="完整。", nature="推测", '
               'rebuttals=["这是设计意图而非缺陷。"], drive=["H01"], layer=0, status="已实装"),\n'
               '    "ZZ-X4": dict(case="U1", title="工艺词测试", summary="完整。", nature="推测", '
               'rebuttals=["这一结论仍可回指。"], drive=["H01"], layer=0, status="已实装"),\n')
    injected_r = src.replace(marker, marker + "\n" + bad_rej, 1)
    rtmp = Path(tempfile.mkdtemp(prefix="yyza_ptr_rej_")) / "solution_cards.rpy"
    rtmp.write_text(injected_r, encoding="utf-8")
    rc6, out6 = run(rtmp)
    ok6 = (rc6 == 1 and "ZZ-X2" in out6 and "rebuttal1" in out6 and "断句残句" in out6
           and "ZZ-X3" in out6 and "研发口径" in out6
           and "ZZ-X4" in out6 and "F03 残留工艺词" in out6)
    print("⑦ 可驳回反证注入    rc=%d  命中 ZZ-X2/断句残句=%s  命中 ZZ-X3/研发口径=%s  命中 ZZ-X4/F03工艺词=%s  %s"
          % (rc6, ("ZZ-X2" in out6 and "断句残句" in out6),
             ("ZZ-X3" in out6 and "研发口径" in out6),
             ("ZZ-X4" in out6 and "F03 残留工艺词" in out6),
             "PASS" if ok6 else "FAIL"))
    try:
        rtmp.unlink()
        rtmp.parent.rmdir()
    except OSError:
        pass

    after = md5(CARDS)
    chains_after = md5(CHAINS)
    system_after = md5(SYSTEM)
    pt_after = md5(PATTERN_THEATRE)
    ok7 = (before == after and chains_before == chains_after and system_before == system_after
           and pt_before == pt_after)
    print("⑧ 还原    真卡库/真推理链/真系统脚本/真 Pattern 剧场 md5 %s  %s" % ("不变" if ok7 else "变了！", "PASS" if ok7 else "FAIL"))
    return 0 if (ok0 and ok1 and ok2 and ok3 and ok4 and ok5 and ok6 and ok7) else 1


if __name__ == "__main__":
    sys.exit(main())