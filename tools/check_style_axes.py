#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""两轴系统验证：①接口 ②打点覆盖 ③差分接线 ④宪法自检 ⑤⭐轴平衡性分析。"""
import io
import os
import re
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "YYZA", "game")

def rd(rel):
    return io.open(os.path.join(G, rel), encoding="utf-8", errors="replace").read()

ax = rd(r"systems\action_system.rpy")
d5 = rd(r"script\d5_makkato.rpy")
d7 = rd(r"script\d7_church.rpy")
ep = rd(r"script\epilogue.rpy")

C = []
def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))

# ── ① 接口 ──
for fn in ["def style_note(", "def style_active_level(", "def style_warm_level(",
           "def style_quadrant_lines("]:
    ck("①%s" % fn, fn in ax)
ck("①default style_active", "default style_active = 0" in ax)
ck("①default style_warm", "default style_warm = 0" in ax)
ck("①标注零分母禁显示", "不显示任何数值" in ax or "玩家面**不显示" in ax)

# ── ② 打点覆盖（主线）──
MAIN = [r"script\d1_arrival.rpy", r"script\d1b_ch3.rpy", r"script\d2_encounter.rpy",
        r"script\d3_amine.rpy", r"script\d4_sizuma.rpy", r"script\d8_l4_reveal.rpy"]
n_note = 0
both_pos = both_neg = 0
for rel in MAIN:
    src = rd(rel)
    for m in re.finditer(r"style_note\(([^)]*)\)", src):
        n_note += 1
        args = m.group(1)
        a = re.search(r"active=(-?\d+)", args)
        w = re.search(r"warm=(-?\d+)", args)
        if a and w and int(a.group(1)) > 0 and int(w.group(1)) > 0:
            both_pos += 1
        if a and int(a.group(1)) < 0:
            both_neg += 1
ck("②主线打点 ≥31 处", n_note >= 31, "n=%d" % n_note)

# ── ②b 四象限（两轴深化 · 2026-10-10）──
ck("②b style_quadrant() 接口", "def style_quadrant(" in ax)
ck("②b style_quadrant_lines() 接口", "def style_quadrant_lines(" in ax)
ck("②b STYLE_QUAD_LINES 四象限文案", "STYLE_QUAD_LINES" in ax)
_quads = re.findall(r'"(press|interrogate|company|record)":\s*\(', ax)
ck("②b 四象限全定义", len(set(_quads)) == 4, "n=%d %s" % (len(set(_quads)), sorted(set(_quads))))
ck("②b 标注不判优劣", "不判优劣" in ax)

# ── ③ 差分接线 ──
ck("③D5 麦卡托差分（主动轴）", "你问得太多了" in d5 and "你几乎不问" in d5)
ck("③D5 麦卡托差分（共情轴）", "你把他们都当人看" in d5 and "你把他们都当线索看" in d5)
ck("③D7 木更津差分", "你一直在问东问西" in d7 and "这几天你话不多" in d7)
ck("③终局风格总结", "我是这么走过来的" in ep)
ck("③差分均用 style_*_level() 三档", d5.count("style_") >= 4 and d7.count("style_") >= 2
   and "style_active_level()" in ep)

# ── ③b 深化差分（2026-10-10：日纱/山部/夕颜/静马 + 终局四象限）──
d6 = rd(r"script\d6_kagamigi.rpy")
d3 = rd(r"script\d3_amine.rpy")
d4 = rd(r"script\d4_sizuma.rpy")
ck("③b D6 日纱·四象限差分", "style_quadrant()" in d6 and "您想问什么就问吧" in d6)
ck("③b D3 山部·追问与否", "您、您还要问什么吗" in d3 and "他见我不追问" in d3)
ck("③b D3 夕颜·观察方式", "您好像一直在记" in d3 and "您听人说话的时候" in d3)
ck("③b D4 木更津·做事方式", "你问话很紧" in d4 and "你不问。你只看。" in d4)
ck("③b 终局升级为四象限自述", "style_quadrant_lines()" in ep)
_n_diff = sum(1 for s, k in [(d5, "你问得太多了"), (d5, "你把他们都当人看"),
                             (d7, "你一直在问东问西"), (d6, "style_quadrant()"),
                             (d3, "您、您还要问什么吗"), (d3, "您好像一直在记"),
                             (d4, "你问话很紧"), (ep, "style_quadrant_lines()")] if k in s)
ck("③b 差分落点 ≥8 处", _n_diff >= 8, "n=%d" % _n_diff)

# ── ④ 宪法自检：差分文案无数字/无机制词/不判对错 ──
diff_txts = []
for src, tag in [(d5, "d5"), (d7, "d7"), (ep, "ep")]:
    for m in re.finditer(r'^\s*(?:makkato|kisarazu)?\s*"([^"]{4,})"', src, re.M):
        t = m.group(1)
        if any(k in t for k in ["你问得", "你几乎", "你把他们都", "这几天你", "我是怎么",
                                "我总想再问", "我大多只是", "我一直记得", "我只关心"]):
            diff_txts.append(t)
ck("④差分文案已采集", len(diff_txts) >= 8, "n=%d" % len(diff_txts))
bad_num = [t for t in diff_txts if re.search(r"\d", t)]
ck("④C3 差分无数字", not bad_num, str(bad_num[:2]))
bad_mech = [t for t in diff_txts if re.search(r"(flag|层名|机制|解锁|数值|轴)", t)]
ck("④C4 差分无机制词", not bad_mech, str(bad_mech[:2]))
# 不判对错：⛔ 无褒贬词
bad_judge = [t for t in diff_txts
             if re.search(r"(正确|错误|应该|不该|失败|成功|最好|更差)", t)]
ck("④不判对错（丙型不裁定）", not bad_judge, str(bad_judge[:2]))

# ── ⑤ ⭐ 轴平衡性分析（防「一边倒」）──
AXIS_MAP_STATS = {}
for rel in MAIN:
    src = rd(rel)
    for m in re.finditer(r'act_record\("([^"]+)"[^\n]*\n(?:[^\n]*\n){0,3}?[^\n]*?style_note\(([^)]*)\)',
                         src):
        pass
# 简单统计：数 active=1 / active=-1 / warm=1 / warm=-1
cnt = {"active+": 0, "active-": 0, "warm+": 0, "warm-": 0}
for rel in MAIN:
    src = rd(rel)
    for m in re.finditer(r"style_note\(([^)]*)\)", src):
        a = re.search(r"active=(-?\d+)", m.group(1))
        w = re.search(r"warm=(-?\d+)", m.group(1))
        if a:
            if int(a.group(1)) > 0: cnt["active+"] += 1
            elif int(a.group(1)) < 0: cnt["active-"] += 1
        if w:
            if int(w.group(1)) > 0: cnt["warm+"] += 1
            elif int(w.group(1)) < 0: cnt["warm-"] += 1
print("=" * 88)
print("⑤ 轴打点分布（平衡性）")
print("=" * 88)
print("  主动轴 +（追问）：%d 处" % cnt["active+"])
print("  主动轴 −（克制）：%d 处" % cnt["active-"])
print("  共情轴 +（温度）：%d 处" % cnt["warm+"])
print("  共情轴 −（冷静）：%d 处" % cnt["warm-"])
ck("⑤主动轴两侧都可达 ≥3 处", cnt["active+"] >= 3 and cnt["active-"] >= 3,
   "+%d/-%d" % (cnt["active+"], cnt["active-"]))
ck("⑤共情轴两侧都可达 ≥2 处", cnt["warm+"] >= 2 and cnt["warm-"] >= 2,
   "+%d/-%d" % (cnt["warm+"], cnt["warm-"]))


# ── ⑥ 深化第 2 轮（2026-10-10：回顾屏／手帐／辻村・雾绘）──
rv = rd(r"screens\action_review.rpy")
d1 = rd(r"script\d1_arrival.rpy")
_quad_txt = re.findall(r'"(（[^"]{6,}）)"', ax.split("STYLE_QUAD_LINES")[1]
                       if "STYLE_QUAD_LINES" in ax else "")
ck("⑥回顾屏接入象限总结", "style_quadrant_lines()" in rv and "_sq[0]" in rv)
# ⚠️ 只查象限文案本身（⛔ 不查 screen 的 [_sq[0]] —— 那是数组下标，首版误报）
ck("⑥象限文案无数字（C3）",
   bool(_quad_txt) and not any(re.search(r"\d", t) for t in _quad_txt),
   "n=%d" % len(_quad_txt))
ck("⑥回顾屏无象限名泄漏（C4）",
   not re.search(r"text \"[^\"]*(追问者|审讯者|陪伴者|记录者)", rv))
# 🔴 2026-10-11 强化（原判据只查「字符串在场」⇒ 签名写错也照样过＝假绿）：
#   ① 写入侧必须是正确三参签名 append_annotation("style_profile", …)
#   ② ⛔ 不得是 dict 形态（append_annotation({…}) ⇒ TypeError，曾被 except 吞掉）
#   ③ 消费侧必须有可渲染落点，否则改了签名也读不到（bug② 的另一半）
_nb3 = rd(r"systems\notebook_3d.rpy")
_ep_bad_dict = bool(re.search(r"append_annotation\(\s*\{", ep))
ck("⑥手帐追记 style_profile 三参签名", 'append_annotation("style_profile"' in ep)
ck("⑥⛔ 手帐追记无 dict 形态调用", not _ep_bad_dict,
   "发现 append_annotation({…})" if _ep_bad_dict else "")
ck("⑥手帐追记消费侧落点（非线索条目可渲染）",
   "JOURNAL_NOTE_TITLES" in _nb3 and "visible_annotations(_ncid)" in _nb3)
ck("⑥辻村差分", "你这小子的毛病我记着" in d1)
ck("⑥雾绘差分", "您看得很细" in rd(r"script\d2_encounter.rpy"))
# ⛔ 红线：不门控结局／不加信任度／不显示轴数值
ck("⑥⛔ 未用象限门控结局",
   not re.search(r"if style_\w+\(\)[^:]*:\s*\n\s*\$ _l5_primary", ep))
ck("⑥⛔ 未用象限加信任度",
   not re.search(r"trust_\w*\([^)]*style_", ep + ax + d1))
_n_diff2 = sum(1 for s, k in [
    (d5, "你问得太多了"), (d7, "你一直在问东问西"),
    (rd(r"script\d6_kagamigi.rpy"), "style_quadrant()"),
    (rd(r"script\d3_amine.rpy"), "您、您还要问什么吗"),
    (rd(r"script\d4_sizuma.rpy"), "你问话很紧"),
    (ep, "style_quadrant_lines()"), (d1, "你这小子的毛病我记着"),
    (rd(r"script\d2_encounter.rpy"), "您看得很细")] if k in s)
ck("⑥差分落点 ≥8 处", _n_diff2 >= 8, "n=%d" % _n_diff2)


# ── ⑦ 深化第 3 轮（密室庄打点/差分 + D7 讲台 · 2026-10-10）──
manor = rd(r"script\manor.rpy")
ck("⑦密室庄 style 打点 ≥96 处", manor.count("style_note(") >= 96,
   "n=%d" % manor.count("style_note("))
ck("⑦密室庄差分（press/record）",
   "你在客厅里问得挺细" in manor and "你一路都在看，很少开口" in manor)
# 🔴 2026-10-10 主人裁定：密室庄＝崩坏恐怖 ⇒ company（陪伴者）支**已删**
ck("⑦密室庄差分（interrogate，company 已删）",
   "你盯得很紧" in manor and "你刚才陪我坐了会儿" not in manor)
ck("⑦D7 讲台差分", "你今天没带问题来" in d7 and "香月君，坐近点" in d7)
# ⭐ C16 独立性：密室庄风格 ⛔ 不回流主线
ck("⑦C16 密室庄出口＝record_ending(6)", "record_ending(6" in manor)
ck("⑦C16 epilogue 不调用密室庄", "ch3_secret_manor" not in ep)
ck("⑦C16 打点标注不回流", "⛔ 不回流主线" in manor)
# 密室庄差分宪法自检
# 🔴 2026-10-10 主人裁定后：company 支删除 ⇒ 现 3 支 6 句
# ⚠️ 2026-10-10 修：关键词⛔ 不要带**句末语气词**——
#    我按原作风骨给两句加了「啊」⇒ 「可惜。这儿」/「没用。在这儿」漏匹配（n 从 6 掉到 4）
#    ✅ 正解：只留**句首特征词**，⛔ 不含标点后的语气词
_md = [t for t in re.findall(r'makkato "([^"]{4,})"', manor)
       if any(k in t for k in ["你在客厅里问得", "可惜", "你一路都在看",
                               "看吧。看清楚了", "你盯得很紧", "没用"])]
ck("⑦密室庄差分文案 ≥6 句且无数字/机制词",
   len(_md) >= 6 and not any(re.search(r"\d", t) for t in _md)
   and not any(re.search(r"(flag|层名|机制|象限|数值)", t) for t in _md),
   "n=%d" % len(_md))


# ── ⑧ 密室庄基调（2026-10-10 主人裁定：崩坏恐怖 ⇒ 与麦卡托无交情）──
ck("⑧密室庄 ⛔ 无温暖轴（warm=1/0 全清）",
   not re.search(r"style_note\([^)]*warm=", manor),
   "n=%d" % len(re.findall(r"style_note\([^)]*warm=", manor)))
#   ⚠️ 只查**代码行**（⛔ 排除注释——注释里会写「已删 company」作留痕）
_mcode = "\n".join(l for l in manor.split("\n") if not l.strip().startswith("#"))
ck("⑧密室庄差分 ⛔ 无 company（陪伴者）支",
   '== "company"' not in _mcode and 'company()) ==' not in _mcode)
ck("⑧⛔ 无「陪我坐了会儿／谢了」类友好台词",
   "陪我坐了会儿" not in manor.replace("删 `company`（陪伴者）支：「陪我坐了会儿」", "")
   and "谢了。虽然" not in manor)
ck("⑧密室庄差分三支俱在（press/record/interrogate）",
   'style_quadrant() == "press"' in manor
   and 'style_quadrant() == "record"' in manor
   and 'style_quadrant() == "interrogate"' in manor)
ck("⑧标注主人基调修正留痕", "崩坏恐怖" in manor)
# D5 麦卡托共情档 ⛔ 不带褒义
_d5 = rd(r"script\d5_makkato.rpy")
ck("⑧D5 麦卡托 ⛔ 不夸玩家（无「挺少见」）", "挺少见的" not in _d5)

ok = sum(1 for _, o, _ in C if o)
for t, o, d in C:
    print("%s %s%s" % ("PASS" if o else "FAIL", t, (" | " + d) if d else ""))
print("\n汇总: PASS=%d FAIL=%d" % (ok, len(C) - ok))
sys.exit(0 if ok == len(C) else 1)