#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证 p18/p19 演出 label ＋ p19 闪回拼贴 ＋ 宪法自检。"""
import io
import os
import re
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "YYZA", "game")

def rd(rel):
    return io.open(os.path.join(G, rel), encoding="utf-8", errors="replace").read()

ep = rd(r"script\epilogue.rpy")
bg_decl = rd("images_bg.rpy")

C = []
def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))

# ── ① p18/p19 演出 label 存在且被 call ──
ck("①p18_anti_ending label", "label p18_anti_ending:" in ep)
ck("①p19_anti_ending label", "label p19_anti_ending:" in ep)
ck("①p18 被 call", "call p18_anti_ending" in ep)
ck("①p19 被 call", "call p19_anti_ending" in ep)
ck("①结局登记 record_l5_variant×2",
   'record_l5_variant("l5_p18_spectator"' in ep and
   'record_l5_variant("l5_p19_diligent"' in ep)

# ── ② p19 闪回拼贴：5 个 BG 都用 act_visits 门控 ──
BGS = ["bg_gate_night_snow_11b", "bg_room_ito_night_12b",
       "bg_portrait_gallery_night_56b", "bg_attic_storage_dusk_46b",
       "bg_lake_boat_number2_3d"]
def player_lines(seg):
    """只取玩家面行（⛔ 排除 # 注释——35ch 教训：注释里的说明会误报）。"""
    return "\n".join(l for l in seg.split("\n")
                     if not l.lstrip().startswith("#"))

seg19 = ep.split("label p19_anti_ending:")[1].split("label ")[0]
seg18 = ep.split("label p18_anti_ending:")[1].split("#====")[0]
# 玩家面版本（用于宪法自检）
seg19p = player_lines(seg19)
seg18p = player_lines(seg18)
for bg in BGS:
    in_seg = bg in seg19
    declared = re.search(r"image\s+%s\s*=" % re.escape(bg), bg_decl) is not None
    ck("②闪回 %s（声明%s）" % (bg, "✅" if declared else "🔴"), in_seg and declared)
ck("②闪回均用 act_visits 门控",
   len(re.findall(r'if act_visits\("', seg19)) >= 5,
   "n=%d" % len(re.findall(r'if act_visits\("', seg19)))

# ── ③ 宪法自检 ──
# C3 零分母：p18/p19 段不得出现计数表达
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*个",
                      seg18p + seg19p)
ck("③C3 零分母（无计数）", not bad_c3, str(bad_c3[:2]))
# C4 无机制词
bad_c4 = re.findall(r"(flag|层名|机制词|解锁|L[1-6]层)", seg18p + seg19p)
ck("③C4 无机制词", not bad_c4, str(bad_c4[:3]))
# C6 不裁定真相
bad_c6 = re.findall(r"(凶手是|真凶是|他是凶手)", seg18 + seg19)
ck("③C6 不裁定真相", not bad_c6)
# C13 不解锁上层认知
#   ⚠️ 只查**认知层**解锁（set_layer / reveal_layer / layer_confirm）
#   ✅ unlock_cg / unlock_music 是**画廊与音乐**解锁，合规，⛔ 不算违规（首版误报）
bad_c13 = re.findall(r"(set_layer\(|reveal_layer|layer_confirm|current_layer\()",
                     seg18p + seg19p)
ck("③C13 不解锁上层认知", not bad_c13, str(bad_c13[:2]))

# ── ④ p18 专属 CG 演出（2026-10-10 到稿：cand4 定稿）──
#   ⚠️ 图未到之前用 bg_corridor 占位；到稿后已换真 CG ⇒ 本项断言随之更新
#   ⛔ 只查**实际 scene 语句**（注释里会提到别的图名，防 35ch 误报）
_scene18 = re.findall(r"^\s*scene\s+(\S+)", seg18, re.M)
ck("④p18 演出用专属 CG cg_p18_spectator",
   "cg_p18_spectator" in _scene18, str(_scene18[:3]))
ck("④p18 占位已撤（无 bg_corridor 占位）",
   "bg_corridor2f_deep_night_n02" not in _scene18, str(_scene18[:3]))
ck("④p18 CG 已声明",
   re.search(r"image\s+cg_p18_spectator\s*=", rd("images_cg.rpy")) is not None)
ck("④p18 CG 文件在盘",
   os.path.exists(os.path.join(G, "images", "cg", "cg_p18_spectator.jpg")))
# 4 张解锁（定稿＋3 候选）
_n_unlock = len(re.findall(r'unlock_cg\("cg_p18_spectator', seg18))
ck("④p18 解锁 4 张（定稿＋3 候选）", _n_unlock == 4, "n=%d" % _n_unlock)

# ── ⑤ D7 立绘决策留痕（做了调查但决定不做）──
d7 = rd(r"script\d7_church.rpy")
seg7 = d7[d7.find("label ch2_makkato_lecture:"):][:2500]
ck("⑤D7 保持 CG 演出（⛔ 未叠立绘）",
   "scene frame_cg_makkato_lecture" in seg7 and
   "show expression spr_fit_alpha" not in seg7)

ok = sum(1 for _, o, _ in C if o)
for t, o, d in C:
    print("%s %s%s" % ("PASS" if o else "FAIL", t, (" | " + d) if d else ""))
print("\n汇总: PASS=%d FAIL=%d" % (ok, len(C) - ok))
sys.exit(0 if ok == len(C) else 1)