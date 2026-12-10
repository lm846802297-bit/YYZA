#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""核对「玩家行动后果强化_执行方案」的完成度：逐项对照方案 vs 实际实现。"""
import io
import os
import re
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = os.path.join(os.getcwd(), "YYZA", "game")

def rd(rel):
    p = os.path.join(G, rel)
    return io.open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""

ax = rd(r"systems\action_system.rpy")
ep = rd(r"script\epilogue.rpy")
d1 = rd(r"script\d1_arrival.rpy")
d1b = rd(r"script\d1b_ch3.rpy")
d2 = rd(r"script\d2_encounter.rpy")
d3 = rd(r"script\d3_amine.rpy")
d4 = rd(r"script\d4_sizuma.rpy")
d5 = rd(r"script\d5_makkato.rpy")
d6 = rd(r"script\d6_kagamigi.rpy")
d7 = rd(r"script\d7_church.rpy")
ev = rd(r"data\ending_variants.rpy")

ALL = d1 + d1b + d2 + d3 + d4 + d5 + d6 + d7 + ep

C = []
def ck(sec, item, ok, note=""):
    C.append((sec, item, bool(ok), note))

print("=" * 96)
print("层 1：12 个行动点的当场可见反馈")
print("=" * 96)
L1 = [
    ("d1_visit_gate 第N次演出", "那扇门。我又站在它前面了" in d1),
    ("d2_visit_ito_room 第N次", "这间房，我进来第二次了" in d2),
    ("d2_visit_portrait_hall 第N次", "画框好像又歪了一点" in d2),
    ("d3_visit_storage 第N次", "这里比别处凉" in d3),
    ("d5_visit_lakeboat 第N次", "风把水面推得比上次碎" in d5),
    ("d6_visit_hisae_room 第1次旁白", "整齐得不像有人常住" in d6),
    ("d3_watch_yamabe NPC反应", "他察觉到我在看他" in d3),
    ("d4_trust_kisarazu NPC反应", "他只是把帽子往上抬了抬" in d4),
    ("d4_verify_ossuary NPC反应", "他看了我一会儿，然后站了起来" in d4),
    ("d7_attend_lecture 入场演出", "我在靠后的位置坐下" in d7),  # 2026-10-12 m06246 同步键串（原文「最后一排」已随 m05631③ 改写）
    ("d1s06_speak_up（原有）", 'act_record("d1s06_speak_up"' in d1b),
    ("d5_watch_makkato（原有）", 'act_record("d5_watch_makkato"' in d5),
]
for item, ok in L1:
    ck("层1", item, ok)
    print("  %s %s" % ("✅" if ok else "🔴", item))

print()
print("=" * 96)
print("层 2：3 条累积剧情")
print("=" * 96)
L2 = [
    ("A 探索≥3 → d5 追记", "层2 累积剧情 A" in d5 and "act_count() >= 3" in d5),
    ("B 反复来访 → 日纱认得你", "层2 累积剧情 B" in d6),
    ("C 全探索 → 终局追记", "层2 累积剧情 C" in ep),
]
for item, ok in L2:
    ck("层2", item, ok)
    print("  %s %s" % ("✅" if ok else "🔴", item))

print()
print("=" * 96)
print("层 3：新结局")
print("=" * 96)
L3 = [
    ("p18「看客」文案", '"p18"' in ev),
    ("p19「勤勉者」文案", '"p19"' in ev),
    ("p18 触发分支（探索=0）", '_l5_primary = "p18"' in ep),
    ("p19 触发分支（探索≥5）", '_l5_primary = "p19"' in ep),
    ("_act_explore_count helper", "def _act_explore_count(" in ax),
    ("补强现有13结局门控（P3）", ep.count('act_done("') >= 13),
]
for item, ok in L3:
    ck("层3", item, ok)
    print("  %s %s" % ("✅" if ok else "🔴", item))

print()
print("=" * 96)
print("附加：跨点咬合（方案外·主人追加要求）")
print("=" * 96)
n_xp = ALL.count("跨点咬合")
ck("附加", "跨点咬合 7 条", n_xp >= 7, "n=%d" % n_xp)
print("  %s 跨点咬合 %d 条" % ("✅" if n_xp >= 7 else "🔴", n_xp))

print()
print("=" * 96)
print("④ 新 CG（p18 专属）")
print("=" * 96)
cg_path = os.path.join(G, "images", "cg", "cg_p18_spectator.jpg")
cg_pkg = os.path.join(os.getcwd(), "design", "art-bible",
                      "p18看客CG_外发AI生成说明_20261010.md")
has_cg = os.path.exists(cg_path)
has_pkg = os.path.exists(cg_pkg)
declared = "cg_p18_spectator" in rd("images_cg.rpy")
wired = "cg_p18_spectator" in ep
for item, ok, note in [
    ("外发包已出（图生图+base64）", has_pkg, os.path.basename(cg_pkg)),
    ("CG 图已收到并落位", has_cg, "images/cg/cg_p18_spectator.jpg"),
    ("已登记 images_cg.rpy", declared, ""),
    ("已接入 p18 分支", wired, ""),
]:
    ck("新CG", item, ok, note)
    print("  %s %-34s %s" % ("✅" if ok else "⏳", item, note))

print()
print("=" * 96)
print("汇总")
print("=" * 96)
from collections import Counter
secs = Counter()
for s, i, o, n in C:
    secs[(s, "done" if o else "todo")] += 1
for s in ["层1", "层2", "层3", "附加", "新CG"]:
    d = secs.get((s, "done"), 0)
    t = secs.get((s, "todo"), 0)
    print("  %-6s ✅ %2d 项  %s" % (s, d, ("⏳ %d 项待办" % t) if t else "全部完成"))
