#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""层2 + p18/p19 验证：累积剧情接线／新结局完整性／宪法自检。"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "YYZA", "game")

def rd(rel):
    return io.open(os.path.join(G, rel), encoding="utf-8", errors="replace").read()

ax = rd(r"systems\action_system.rpy")
ev = rd(r"data\ending_variants.rpy")
ep = rd(r"script\epilogue.rpy")
d5 = rd(r"script\d5_makkato.rpy")
d6 = rd(r"script\d6_kagamigi.rpy")

C = []
def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))

# ── ① 层 2 三条累积剧情 ──
ck("层2-A 探索≥3 → d5 追记", "层2 累积剧情 A" in d5 and "act_count() >= 3" in d5)
hisae_room = d6.partition("\nlabel search_hisae:\n")[2].split("\nlabel ", 1)[0]
hisae_revisit = re.search(
    r'^    if act_visits\("d6_visit_hisae_room"\) == 2:[ \t]*\n'
    r'^        "（[^"\n]+）"[ \t]*$',
    hisae_room,
    re.M,
)
ck("层2-B 第二次勘验 → 香月回忆日纱", hisae_revisit is not None)
ck("层2-C 全探索 → 终局追记", "层2 累积剧情 C" in ep and "act_count() >= 5" in ep)

# ── ② 新结局 p18/p19 ──
ck("p18 文案已登记", '"p18": ("—", _p(' in ev)
ck("p19 文案已登记", '"p19": ("—", _p(' in ev)
ck("p18 触发分支（探索=0）", '_l5_primary = "p18"' in ep and "_act_explore_count() == 0" in ep)
ck("p19 触发分支（探索≥5）", '_l5_primary = "p19"' in ep and "_act_explore_count() >= 5" in ep)
ck("_act_explore_count 已定义", "def _act_explore_count(" in ax)
# ⚠️ 2026-10-10 修：原用 ax.split("ACT_EXPLORE_IDS")[1] —— 注释里也会提到该名，
#   导致取到错段（误报「0 个点」）。改为**精确匹配常量定义块**。
_m_exp = re.search(r"ACT_EXPLORE_IDS\s*=\s*\((.*?)\)", ax, re.S)
_n_exp = len(re.findall(r'"(d\d_visit_\w+)"', _m_exp.group(1))) if _m_exp else 0
ck("ACT_EXPLORE_IDS 5 个点", _n_exp == 5, "%d 个" % _n_exp)

# ── ③ 宪法自检 ──
# p18/p19 文案
p18 = re.search(r'"p18": \("—", _p\("([^"]+)"\)', ev)
p19 = re.search(r'"p19": \("—", _p\("([^"]+)"\)', ev)
for tag, m in [("p18", p18), ("p19", p19)]:
    if not m:
        ck("%s 文案可提取" % tag, False)
        continue
    txt = m.group(1)
    mech = re.findall(r"(flag|L\d|机制|解锁|第\s*\d+\s*次|x/5|\d+/\d+)", txt)
    ck("%s 无机制词/无计数（C3/C4）" % tag, not mech, str(mech[:3]))
    ck("%s 不裁定真相（C6）" % tag,
       not re.search(r"(凶手是|真凶是|绢代|雾绘|麦卡托是凶)", txt))

# ── ④ 探索点数与 p19 阈值一致 ──
ck("④p19 阈值(=5) 与探索点数一致", _n_exp == 5, "点数=%d" % _n_exp)

# ── ⑤ 新结局码不撞现有 ──
codes = set(re.findall(r'"(p\d+)":\s*\(', ev))
ck("⑤p18/p19 与现有结局码不撞", "p18" in codes and "p19" in codes and len(codes) >= 13,
   "共 %d 个" % len(codes))

# ── ⑥ 跨点咬合（7 条：去过 A 影响 B 处所见）──
_xp_src = (rd(r"script\d3_amine.rpy") + rd(r"script\d4_sizuma.rpy") +
           rd(r"script\d6_kagamigi.rpy") + rd(r"script\d7_church.rpy") +
           rd(r"script\epilogue.rpy"))
_n_xp = _xp_src.count("跨点咬合")
ck("⑥跨点咬合 ≥7 条", _n_xp >= 7, "n=%d" % _n_xp)
_n_cond = len(re.findall(r'if act_(?:done|visits)\("', _xp_src))
ck("⑥咬合均用 act_done/act_visits 判定", _n_cond >= 7, "n=%d" % _n_cond)
# 咬合文案 ⛔ 不得点破归因（C5/C6）
#   ⚠️ 只查「跨点咬合」标记行之后的 2 行（⛔ 不查全文——剧本既有文本会误报）
_bad_xp = []
for _m in re.finditer(r"\[跨点咬合[^\]]*\]", _xp_src):
    _seg = _xp_src[_m.end():_m.end() + 400]
    for _h in re.findall(r"（[^）]*(?:凶手是|他在撒谎|是伪造的|真凶)[^）]*）", _seg):
        _bad_xp.append(_h)
ck("⑥咬合文案不点破归因（C5/C6）", not _bad_xp, str(_bad_xp[:2]))

ok = sum(1 for _, o, _ in C if o)
for t, o, d in C:
    print("%s %s%s" % ("PASS" if o else "FAIL", t, (" | " + d) if d else ""))
print("\n汇总: PASS=%d FAIL=%d" % (ok, len(C) - ok))
sys.exit(0 if ok == len(C) else 1)