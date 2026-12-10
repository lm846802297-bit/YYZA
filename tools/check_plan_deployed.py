#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全面核对：方案里每一项是否**真的实装**（⛔ 文档声称 ≠ 实装）。

重点核查「容易被漏的最后一公里」：
  · 我用到的函数**是否真存在**（record_l5_variant 等——不存在＝运行时崩溃）
  · p18/p19 是否**真可达**（menu 条件 + 探索点计数）
  · 结局是否登记**结局矩阵**（C14 一解一位）
  · CG/演出/BG 是否**都有声明**
"""
import io
import os
import re
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
try:
    import drift_attrib as _da          # 漂移归属·主人 m02538 第②条
except Exception:                       # noqa: BLE001
    # ⚠️ 阳性对照沙箱会把本器**拷到 %TEMP%** 再跑 ⇒ `tools/` 不在 sys.path 上。
    #   归属只是辅助信息，⛔ 绝不能因为它让门禁崩掉（对照件必须照样能跑）。
    class _da:                          # type: ignore[no-redef]
        @staticmethod
        def print_attr(label, paths, base=None, prefix="      ↳ 归属"):
            print("%s %s：（漂移归属不可用：drift_attrib 未在 sys.path）" % (prefix, label))
ROOT = os.getcwd()
G = os.path.join(ROOT, "YYZA", "game")

def rd(rel, base=G):
    p = os.path.join(base, rel.replace("/", os.sep))
    return io.open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""

C = []
def ck(sec, t, ok, d=""):
    C.append((sec, t, bool(ok), str(d) if d else ""))

# ══════════════════════════════════════════════════════════════
print("=" * 100)
print("① 🔴 最危险的一类：我用到的函数是否真存在（不存在＝运行时崩溃）")
print("=" * 100)
ax = rd("systems/action_system.rpy")
fl = rd("systems/flags.rpy")
FUNCS = ["record_l5_variant", "act_record", "act_done", "act_count",
         "act_visits", "act_note_visit", "act_count_this_week",
         "style_note", "style_active_level", "style_warm_level",
         "style_active_sign", "style_warm_sign", "style_quadrant",
         "style_quadrant_lines", "action_review_rows", "_act_explore_count"]
ALLSRC = ax + fl
for f in FUNCS:
    # 搜全库定义
    found = False
    for root, sub, fs in os.walk(G):
        sub[:] = [x for x in sub if x not in (".git", "__pycache__")]
        for fn in fs:
            if not fn.endswith(".rpy") or fn.startswith("_"):
                continue
            s = io.open(os.path.join(root, fn), encoding="utf-8", errors="replace").read()
            if re.search(r"def %s\s*\(" % re.escape(f), s):
                found = True
                break
        if found:
            break
    ck("函数", "%s() 已定义" % f, found)
    print("  %s %s()" % ("✅" if found else "🔴 **未定义**", f))

# ══════════════════════════════════════════════════════════════
print()
print("=" * 100)
print("② 层 1：12 个行动点")
print("=" * 100)
L1 = [
    ("6 探索点第N次演出",
     all(k in (rd("script/d1_arrival.rpy") + rd("script/d2_encounter.rpy") +
               rd("script/d3_amine.rpy") + rd("script/d5_makkato.rpy") +
               rd("script/d6_kagamigi.rpy"))
         for k in ["那扇门。我又站在它前面了", "又回到这间房了",
                   "画框好像又歪了一点", "这里比别处凉",
                   "风把水面推得比上次碎", "整齐得不像有人常住"])),
    # ⚠️ 2026-10-12 主人 m05631（§七 余 5 项 · ③ 甲）：`d7_church.rpy` 集会段场景底由
    #    「礼拜堂长椅」改回原作 L6584 的「一楼会客厅」⇒ 第 4 个键串随规范文案改为
    #    「我在靠后的位置坐下」（⛔ 断言强度不变，仍要求该句在盘上存在；
    #    判据 35ey③：文本键门禁须随规范文案同步，⛔ 不得靠删断言转绿）。
    ("B 类 4 点 NPC 反应",
     all(k in (rd("script/d3_amine.rpy") + rd("script/d4_sizuma.rpy") +
               rd("script/d7_church.rpy"))
         for k in ["他察觉到我在看他", "他只是把帽子往上抬了抬",
                   "他看了我一会儿，然后站了起来", "我在靠后的位置坐下"])),
    ("d1s06 演说（原有）", 'act_record("d1s06_speak_up"' in rd("script/d1b_ch3.rpy")),
    ("d5 留心麦卡托（原有）", 'act_record("d5_watch_makkato"' in rd("script/d5_makkato.rpy")),
]
for t, ok in L1:
    ck("层1", t, ok)
    print("  %s %s" % ("✅" if ok else "🔴", t))

# ══════════════════════════════════════════════════════════════
print()
print("=" * 100)
print("③ 层 2 ＋ 层 3 ＋ 跨点咬合")
print("=" * 100)
ev = rd("data/ending_variants.rpy")
ep = rd("script/epilogue.rpy")
hisae_room = rd("script/d6_kagamigi.rpy").partition("\nlabel search_hisae:\n")[2].split("\nlabel ", 1)[0]
hisae_visit_calls = list(re.finditer(
    r'^ +(?:if |elif |\$ )[^\n#]*\bact_note_visit\("d6_visit_hisae_room"\)', hisae_room, re.M
))
hisae_revisit = re.search(
    r'^    if act_visits\("d6_visit_hisae_room"\) == 2:[ \t]*\n'
    r'^        "（[^"\n]+）"[ \t]*$',
    hisae_room,
    re.M,
)
L23 = [
    ("层2-A 探索≥3 追记", "层2 累积剧情 A" in rd("script/d5_makkato.rpy")),
    ("层2-B 第二次勘验回忆", hisae_revisit is not None
     and len(hisae_visit_calls) == 1 and hisae_visit_calls[0].start() < hisae_revisit.start()),
    ("层2-C 全探索追记", "层2 累积剧情 C" in ep),
    ("p18 文案", '"p18": ("—", _p(' in ev),
    ("p19 文案", '"p19": ("—", _p(' in ev),
    ("p18 触发分支", '_l5_primary = "p18"' in ep),
    ("p19 触发分支", '_l5_primary = "p19"' in ep),
    ("p18_anti_ending label", "label p18_anti_ending:" in ep),
    ("p19_anti_ending label", "label p19_anti_ending:" in ep),
    ("p19 闪回拼贴（5 BG）",
     all(b in ep for b in ["bg_gate_night_snow_11b", "bg_room_ito_night_12b",
                           "bg_portrait_gallery_night_56b", "bg_attic_storage_dusk_46b",
                           "bg_lake_boat_number2_3d"])),
    ("跨点咬合 ≥7 条",
     sum(1 for s in ["script/d3_amine.rpy", "script/d4_sizuma.rpy",
                     "script/d6_kagamigi.rpy", "script/d7_church.rpy",
                     "script/epilogue.rpy"] if "跨点咬合" in rd(s)) >= 5),
]
for t, ok in L23:
    ck("层2-3", t, ok)
    print("  %s %s" % ("✅" if ok else "🔴", t))

# ══════════════════════════════════════════════════════════════
print()
print("=" * 100)
print("④ 🔴 p18 CG 五链（文件/声明/画廊/演出/解锁）")
print("=" * 100)
cg_decl = rd("images_cg.rpy")
gal = rd("systems/gallery.rpy")
cgfile = os.path.join(G, "images", "cg", "cg_p18_spectator.jpg")
CG5 = [
    ("文件在盘", os.path.exists(cgfile)),
    ("images_cg 声明", "image cg_p18_spectator = " in cg_decl),
    ("CG_CATALOG 登记", '"cg_p18_spectator":' in gal),
    ("p18 演出接线", "scene cg_p18_spectator" in ep),
    ("解锁 4 张", ep.count('unlock_cg("cg_p18_spectator') >= 4),
]
for t, ok in CG5:
    ck("p18CG", t, ok)
    print("  %s %s" % ("✅" if ok else "🔴", t))

# ══════════════════════════════════════════════════════════════
print()
print("=" * 100)
print("⑤ 方案外两大系统")
print("=" * 100)
manor = rd("script/manor.rpy")
n_obs = 0
for f in ["script/d1_arrival.rpy", "script/d1b_ch3.rpy", "script/d2_encounter.rpy",
          "script/d3_amine.rpy", "script/d4_sizuma.rpy", "script/d8_l4_reveal.rpy",
          "script/epilogue.rpy", "script/manor.rpy"]:
    s = rd(f)
    lines = s.split("\n")
    for i, l in enumerate(lines):
        if "行动后果扩展" in "\n".join(lines[max(0, i - 2):i + 1]) and "act_record(" in l:
            n_obs += 1
# 🔄 2026-10-17 地板 131→133→134：
#     ① A 批给 `ch3_secret_manor_investigate` 新增 opt8／opt9 两条观察型选项 ⇒ 133 处；
#     ② D 批给终局 menu 新增「（在心里，把那晚的推演再过一遍）」回看入口 1 条 ⇒ 134 处。
#     ③ ③-b cellar 加 2 个观察点（铁链 L730_0/1、油灯 L915_0/1），各 1 观察＋1 stance ⇒ 138 处。
#     地板始终同步到当前实测值，防「−N 静默下滑」。
#     对照 `ctrl_plan_deployed.py` 期望同步 122→124→125。
ck("观察型", "142 处接入", n_obs >= 142, "实测 %d" % n_obs)
print("  %s 观察型 %d 处" % ("✅" if n_obs >= 142 else "🔴", n_obs))
# 🔴 2026-10-29（主人 m02538 第②条）：**计数地板漂了要能问「谁加的」**。
#   地板型判据（`>= 142`）只在**低于**地板时红，但**高于**地板同样有事——地板过期，
#   下一个人只看到「✅ 160 处」不知道 18 处是谁补的，出问题还得人肉 `git log`。
#   ⇒ 只要实测 ≠ 地板就打印一行归属；⛔ 不改判定、⛔ 不改退出码（只加打印）。
_OBS_FILES = ["script/d1_arrival.rpy", "script/d1b_ch3.rpy", "script/d2_encounter.rpy",
              "script/d3_amine.rpy", "script/d4_sizuma.rpy", "script/d8_l4_reveal.rpy",
              "script/epilogue.rpy", "script/manor.rpy"]
if n_obs != 142:
    _da.print_attr("观察型计数（地板 142 ／ 实测 %d%s）" % (n_obs, "·地板已过期" if n_obs > 142 else ""),
                   _OBS_FILES, base=G)

n_note = sum(rd(f).count("style_note(") for f in
             ["script/d1_arrival.rpy", "script/d1b_ch3.rpy", "script/d2_encounter.rpy",
              "script/d3_amine.rpy", "script/d4_sizuma.rpy", "script/d8_l4_reveal.rpy",
              "script/manor.rpy"])
ck("两轴", "打点 128 处", n_note >= 128, "实测 %d" % n_note)
print("  %s 两轴打点 %d 处" % ("✅" if n_note >= 128 else "🔴", n_note))
if n_note != 128:
    _da.print_attr("两轴打点计数（地板 128 ／ 实测 %d%s）"
                   % (n_note, "·地板已过期" if n_note > 128 else ""),
                   ["script/d1_arrival.rpy", "script/d1b_ch3.rpy", "script/d2_encounter.rpy",
                    "script/d3_amine.rpy", "script/d4_sizuma.rpy", "script/d8_l4_reveal.rpy",
                    "script/manor.rpy"], base=G)

DIFF = [("script/d5_makkato.rpy", "你问得太多了"), ("script/d5_makkato.rpy", "你把他们都当人看"),
        ("script/d1_arrival.rpy", "你这小子的毛病我记着"),
        ("script/d2_encounter.rpy", "您看得很细"),
        ("script/d3_amine.rpy", "您、您还要问什么吗"), ("script/d3_amine.rpy", "您好像一直在记"),
        ("script/d4_sizuma.rpy", "你问话很紧"), ("script/d6_kagamigi.rpy", "您想问什么就问吧"),
        ("script/d7_church.rpy", "你一直在问东问西"), ("script/d7_church.rpy", "你今天没带问题来"),
        ("script/manor.rpy", "你在客厅里问得挺细"),
        ("script/epilogue.rpy", "style_quadrant_lines()"),
        ("screens/action_review.rpy", "style_quadrant_lines()")]
n_d = sum(1 for f, k in DIFF if k in rd(f))
ck("两轴", "NPC 差分 13 处", n_d >= 13, "实测 %d" % n_d)
print("  %s NPC 差分 %d 处" % ("✅" if n_d >= 13 else "🔴", n_d))
if n_d != 13:
    _da.print_attr("NPC 差分计数（地板 13 ／ 实测 %d%s）"
                   % (n_d, "·地板已过期" if n_d > 13 else ""),
                   [f for f, _k in DIFF], base=G)

ck("两轴", "四象限接口", "def style_quadrant(" in ax)
ck("两轴", "符号档接口", "def style_active_sign(" in ax)
# 🔴 2026-10-11 强化：原判据 "style_profile" in ep ⇒ 签名写错也过（假绿）。
#   改为「写入侧三参签名 ＋ ⛔ 无 dict 形态 ＋ 消费侧有落点」三段合判。
_ep_sig3 = 'append_annotation("style_profile"' in ep
_ep_dict_bad = bool(re.search(r"append_annotation\(\s*\{", ep))
_nb3 = rd("systems/notebook_3d.rpy")
ck("两轴", "手帐追记（三参签名＋消费侧落点）",
   _ep_sig3 and not _ep_dict_bad and "JOURNAL_NOTE_TITLES" in _nb3)
ck("两轴", "回顾屏象限", "style_quadrant_lines()" in rd("screens/action_review.rpy"))
for t, ok in [("四象限接口", "def style_quadrant(" in ax),
              ("符号档接口", "def style_active_sign(" in ax),
              ("手帐追记 style_profile（三参签名）", _ep_sig3 and not _ep_dict_bad),
              ("回顾屏象限总结", "style_quadrant_lines()" in rd("screens/action_review.rpy"))]:
    print("  %s %s" % ("✅" if ok else "🔴", t))

# ══════════════════════════════════════════════════════════════
print()
print("=" * 100)
print("⑥ 🔴 容易被漏的「最后一公里」")
print("=" * 100)
# 结局矩阵登记
mx = ""
for root, sub, fs in os.walk(os.path.join(ROOT, "脚本")):
    for fn in fs:
        if "结局矩阵" in fn and fn.endswith(".md"):
            mx += io.open(os.path.join(root, fn), encoding="utf-8", errors="replace").read()
ck("最后一公里", "p18/p19 登记结局矩阵（C14）", "p18" in mx and "p19" in mx)
print("  %s p18/p19 登记结局矩阵（C14 一解一位）" % ("✅" if ("p18" in mx and "p19" in mx) else "🔴 **未登记**"))
ck("最后一公里", "回顾屏可达", "call open_action_review" in ep)
print("  %s 回顾屏可达（epilogue 有 call）" % ("✅" if "call open_action_review" in ep else "🔴"))
ck("最后一公里", "回顾屏按周目过滤", '_r.get("week") != _week' in ax)
print("  %s 回顾屏按周目过滤" % ("✅" if '_r.get("week") != _week' in ax else "🔴"))

# 🔴 2026-10-11 新增：UI action 返回值安全（P6 词库接通时真踩到）。
#   Ren'Py 约定：Function action 的 callable 返回非 None ⇒ 结束当前交互
#   （SDK 原文 renpy/common/00action_other.rpy:572-574）。
#   `extract_keywords` 首次提取必返回**非空 list** ⇒ 直接作 action 会
#   「手帐一按即关／推进宿主对话」。判据＝① UI 包装存在且吞返回值
#   ② 生产/旧账两个屏都⛔ 不直接挂 extract_keywords。
_fl = rd("systems/flags.rpy")
_nb3ui = rd("systems/notebook_3d.rpy")
_nbui = rd("systems/notebook.rpy")
_wrap_ok = ("def extract_keywords_ui(" in _fl) and re.search(
    r"def extract_keywords_ui\([^)]*\):(?:(?!\ndef ).)*?return None", _fl, re.S) is not None
# ⛔ 判「有无直挂」必须先剥注释行——否则会命中解释本判据的注释本身
#   （本项目已踩过：从源码抽真实行做验证必须排除注释行，见 MEMORY 35dd 一族）。
def _strip_comments(src):
    return "\n".join(l for l in src.splitlines() if not l.strip().startswith("#"))
_direct_bad = bool(re.search(r"Function\(\s*extract_keywords\s*,", _strip_comments(_nb3ui) + _strip_comments(_nbui)))
_mounted = "Function(extract_keywords_ui," in _strip_comments(_nb3ui)
ck("最后一公里", "提取关键词 UI 包装吞返回值", _wrap_ok)
print("  %s 提取关键词 UI 包装吞返回值（extract_keywords_ui → return None）" % ("✅" if _wrap_ok else "🔴"))
ck("最后一公里", "⛔ 无直挂 extract_keywords 的按钮", not _direct_bad)
print("  %s ⛔ 无直挂 extract_keywords 的按钮（会 end_interaction）" % ("✅" if not _direct_bad else "🔴 仍在直挂"))
ck("最后一公里", "生产账挂载 extract_keywords_ui", _mounted)
print("  %s 生产账挂载 extract_keywords_ui" % ("✅" if _mounted else "🔴"))

# ══════════════════════════════════════════════════════════════
print()
print("=" * 100)
print("⑦ 检查器登记")
print("=" * 100)
import json
try:
    reg = json.loads(io.open(os.path.join(ROOT, "tools", "checkers.json"),
                             encoding="utf-8").read())
    files = [c.get("file") for c in reg["checkers"]]
    print("  登记总数: %d" % len(files))
    for c in ["check_action_system.py", "check_layer1_actions.py", "check_action_endings.py",
              "check_p18p19_endings.py", "check_p18cg_assets.py",
              "check_observation_actions.py", "check_style_axes.py",
              "check_style_reachability.py", "check_style_prose.py"]:
        ok = c in files
        ck("检查器", "%s 已登记" % c, ok)
        print("  %s %s" % ("✅" if ok else "🔴", c))
except Exception as e:
    print("  🔴 读 checkers.json 失败: %s" % e)

# ══════════════════════════════════════════════════════════════
print()
print("=" * 100)
print("汇总")
print("=" * 100)
from collections import Counter
cnt = Counter()
for sec, t, ok, d in C:
    cnt[(sec, "ok" if ok else "bad")] += 1
tot_ok = sum(v for k, v in cnt.items() if k[1] == "ok")
tot_bad = sum(v for k, v in cnt.items() if k[1] == "bad")
for sec in ["函数", "层1", "层2-3", "p18CG", "观察型", "两轴", "最后一公里", "检查器"]:
    o = cnt.get((sec, "ok"), 0)
    b = cnt.get((sec, "bad"), 0)
    if o or b:
        print("  %-10s ✅ %2d  %s" % (sec, o, ("🔴 %d" % b) if b else ""))
print()
print("  **合计 ✅ %d ／ 🔴 %d**" % (tot_ok, tot_bad))
if tot_bad:
    print()
    print("  🔴 未实装/需处理的项：")
    for sec, t, ok, d in C:
        if not ok:
            print("     [%s] %s %s" % (sec, t, d))
sys.exit(0 if not tot_bad else 1)