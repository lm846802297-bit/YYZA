#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_branch_d4_snow.py —— 「追出去」真分支（D4 雪夜）一致性

设计文档：docs/02_系统设计/真分支剧情_设计方案_20261010.md
实现：YYZA/game/script/d4_branch_snow.rpy ｜ 接线：d4_sizuma.rpy

核 33 项：
  ①11 个 label 结构完整
  ②接线（主线 call 分支点；既有 ff_d4 / jump ch02_start ⛔ 未动）
  ③🔴 **可达性**：从分支点到 6 个走向的路径逐条验证
  ④宪法自检（**只查玩家面文案**·判据 35ch）：C3 无计数／C4 无机制词／
    C1 死亡非玩家动手／Q-I 独白零禁词
  ⑤周目 meta（二周目 check_week2_unlocked ＋ ⛔ 不点破主谋）
  ⑥登记键分流（判据 35ea·2026-10-11 主人裁定 A/B/C1）：
    失败结局 ⇒ register_bad_end ＋ bad_end_screen（⛔ 不占 E 槽位）
    回主线足迹 ⇒ register_rejoin_trace
  ⑦「被凶手杀死」结局专项（⛔ 不点破真凶／⛔ 不弹窗）
  ⑧链完整性（label 唯一 ＋ 零断链）

⭐ 本周目设计（主人裁定）：
  · 一周目：**自由分支**（找到他／迷失／死亡／回头），允许矛盾
  · 二周目：**meta**（不知不觉又回到城里——是香月自己要回来实施后面的案件）

退出码：0=通过 / 1=有 FAIL
"""
import io
import os
import re
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "YYZA", "game")

def rd(rel):
    p = os.path.join(G, rel.replace("/", os.sep))
    return io.open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""

br = rd(r"script\d4_branch_snow.rpy")
d4 = rd(r"script\d4_sizuma.rpy")

# ⚠️ 2026-10-11 修：**代码视图**（⛔ 排除注释行）——判据 35ch。
#   本文件注释里会**引用**被废弃的写法（例：「原写 record_ending(1) ⇒ 污染…」）
#   ⇒ 若直接查全文，注释会把自己「举证」成违规 ＝ 假红。
def code_only(t):
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))

brc = code_only(br)

C = []
def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))

# ── ① 结构完整 ──
for lab in ["d4_branch_point", "d4_branch_stay", "d4_snow_follow_start",
            "d4_snow_layer1", "d4_snow_layer2_footprint", "d4_snow_layer2_ridge",
            "d4_snow_turn_back", "d4_snow_ending_found", "d4_snow_ending_lost",
            "d4_snow_ending_death", "d4_snow_meta_first",
            "d4_snow_ending_killed", "d4_snow_ending_newplace",
            "d4_snow_found_tell", "d4_snow_found_keep"]:
    ck("①label %s" % lab, ("label %s:" % lab) in br)

# ── ② 接线（主线里插入 call）──
ck("②主线已 call 分支点", "call d4_branch_point" in d4)
ck("②既有 ff_d4 未动", "call ff_d4" in d4)
ck("②既有 jump ch02_start 未动", "jump ch02_start" in d4)

# ── ③ 可达性（每个结局都可达）──
print("=" * 92)
print("③ 可达性：从分支点到各结局的路径")
print("=" * 92)
PATHS = {
    "留下（回主线）": ["d4_branch_point", "d4_branch_stay"],
    "回头（回主线）": ["d4_branch_point", "d4_snow_follow_start", "d4_snow_layer1",
                   "d4_snow_turn_back"],
    "找到他": ["d4_branch_point", "d4_snow_follow_start", "d4_snow_layer1",
             "d4_snow_layer2_footprint", "d4_snow_ending_found"],
    "迷失": ["d4_branch_point", "d4_snow_follow_start", "d4_snow_layer1",
           "d4_snow_layer2_ridge", "d4_snow_ending_lost"],
    "死亡": ["d4_branch_point", "d4_snow_follow_start", "d4_snow_layer1",
           "d4_snow_layer2_ridge", "d4_snow_ending_death"],
    "被凶手杀死": ["d4_branch_point", "d4_snow_follow_start", "d4_snow_layer1",
              "d4_snow_layer2_footprint", "d4_snow_ending_killed"],
    "新地点": ["d4_branch_point", "d4_snow_follow_start", "d4_snow_layer1",
             "d4_snow_layer2_footprint", "d4_snow_ending_newplace"],
    "说真话": ["d4_branch_point", "d4_snow_follow_start", "d4_snow_layer1",
             "d4_snow_layer2_footprint", "d4_snow_ending_found",
             "d4_snow_found_tell"],
    "隐瞒": ["d4_branch_point", "d4_snow_follow_start", "d4_snow_layer1",
           "d4_snow_layer2_footprint", "d4_snow_ending_found",
           "d4_snow_found_keep"],
    "二周目 meta": ["d4_branch_point", "d4_snow_follow_start", "d4_snow_meta_first"],
}
for name, chain in PATHS.items():
    ok = True
    for i in range(len(chain) - 1):
        a, b = chain[i], chain[i + 1]
        # a 的 label 段里应能到 b
        m = re.search(r"label %s:(.*?)(?=\nlabel |\Z)" % re.escape(a), br, re.S)
        if not m:
            ok = False
            break
        seg = m.group(1)
        if ("jump %s" % b) not in seg and ("call %s" % b) not in seg:
            ok = False
            break
    ck("③%s 可达" % name, ok, " → ".join(chain))
    print("  %s %-14s %s" % ("✅" if ok else "🔴", name, " → ".join(chain)))

# ── ④ 宪法自检（⚠️ 只查**玩家面文案** —— ⛔ 排除注释，判据 35ch）──
#   原因：文件头注释里有设计说明（「分支点」「解锁」「⛔ 非玩家动手」等），
#         首版把这些也算成违规 ⇒ 3 处误报。
_pl = "\n".join(l for l in br.split("\n")
                 if not l.lstrip().startswith("#"))
# C3 零分母
bad_c3 = re.findall(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _pl)
ck("④C3 无计数（玩家面）", not bad_c3, str(bad_c3[:2]))
# C4 无机制词
bad_c4 = re.findall(r"(层名|机制|解锁|分支点|路线|route)", _pl)
ck("④C4 无机制词（玩家面）", not bad_c4, str(bad_c4[:3]))
# C1 死亡为环境致死（⛔ 无「杀了/动手/刺/砍/掐」）
bad_c1 = re.findall(r"(杀了|动手|刺|砍|掐)", _pl)
ck("④C1 死亡非玩家动手", not bad_c1, str(bad_c1[:2]))
# Q-I 白名单（香月独白禁词）
QI = re.compile(r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现|"
                r"我知道|我清楚|我明白|我心里有数|我承认|我后悔)")
monos = re.findall(r'^\s*"（[^"]*）"', br, re.M)
bad_qi = [t for t in monos if QI.search(t)]
ck("④Q-I 独白零禁词", not bad_qi, str(bad_qi[:2]))

# ── ⑤ 周目 meta ──
ck("⑤二周目 meta 用 check_week2_unlocked", "check_week2_unlocked()" in br)
# ⚠️ 2026-10-10 修：原直接查整个文件 ⇒ 把我的**注释**（「⭐ 贴『叙述者＝主谋』」）
#    也算成「点破」⇒ 误报（同 35ch：宪法自检须**只查玩家面**）
_br_pl = "\n".join(_l for _l in br.split("\n") if not _l.lstrip().startswith("#"))
ck("⑤meta 段不点破（⛔ 无「主谋/香月是」·仅玩家面）",
   not re.search(r'(主谋|香月是凶|是我做的)', _br_pl))
ck("⑤一周目有自由分支（4 结局）",
   sum(1 for x in ["d4_snow_ending_found", "d4_snow_ending_lost",
                   "d4_snow_ending_death"] if ("label %s:" % x) in br) >= 3)

# ── ⑥ 结局登记 ──
# 🔴 2026-10-11 主人裁定 C1：本文件有两类登记键，⛔ 不得混用——
#   ① 失败结局（killed/lost/death）⇒ `register_bad_end("<id>")`（进 e_bad_ends）
#   ② 回主线足迹（found/newplace）⇒ `register_rejoin_trace("<id>")`（进 e_rejoin_traces）
ck("⑥⛔ 无旧写法 e_bad_ends = list(set(...))", "list(set(" not in brc)
ck("⑥失败结局走 register_bad_end", brc.count("register_bad_end(") >= 3)
# ⚠️ 2026-10-12 m06246：原为 `brc.count("register_rejoin_trace(") >= 3`——
#   聚合计数**说不出「少了哪一个键」**（同一键重复 3 次也能通过，判据 35ek 同族）
#   ⇒ 改为**键集断言**：必须恰好是登记表里的三键（found／newplace／meta）
_rejoin_keys = set(re.findall(r'register_rejoin_trace\(\s*"([a-z0-9_]+)"', brc))
ck("⑥回主线足迹走 register_rejoin_trace（键集断言）",
   _rejoin_keys == {"d4_snow_found", "d4_snow_newplace", "d4_snow_meta"},
   str(sorted(_rejoin_keys)))
ck("⑥⛔ 失败结局不调 record_ending（裁定 A）", "record_ending(" not in brc)
ck("⑥迷失/死亡走 full_restart", brc.count("renpy.full_restart()") >= 2)
ck("⑥失败结局有当场收尾屏（裁定 B）",
   brc.count('call_screen("bad_end_screen"') >= 3)


# ── ⑦ 「被凶手杀死」结局专项（主人要求 · 2026-10-10）──
#   纪律：⛔ **不点破真凶**／⛔ 不弹窗／⛔ 不占 E 槽位（裁定 A）＋ 补收尾屏（裁定 B）
_killed_seg = ""
_mk = re.search(r"label d4_snow_ending_killed:(.*?)(?=\nlabel |\Z)", br, re.S)
if _mk:
    _killed_seg = _mk.group(1)
ck("⑦被杀结局 label 存在", bool(_killed_seg))
ck("⑦菜单可达被杀线", "d4_snow_ending_killed" in br and "后面有人" in br)
# ⛔ 不点破真凶：段内不得出现任何角色名/身份词
_bad_name = re.findall(r"(木更津|麦卡托|绢代|雾绘|夕颜|日纱|椎月|香月是|是凶手)", _killed_seg)
ck("⑦⛔ 不点破真凶（无角色名/身份词）", not _bad_name, str(_bad_name[:3]))
# ⛔ 不弹窗解释（无 narrator 式总结句）
_bad_expl = re.findall(r"(所以是|真相是|原来凶手)", _killed_seg)
ck("⑦⛔ 不弹窗解释", not _bad_expl, str(_bad_expl[:2]))
# 登记（裁定 C1：失败结局走独立键）
ck("⑦登记 register_bad_end[d4_snow_killed]",
   'register_bad_end("d4_snow_killed")' in _killed_seg)
# 尾句格式（与既有坏结局一致）
ck("⑦尾句「……到这里，就断了。」", "到这里，就断了" in _killed_seg)
# 走 full_restart
ck("⑦走 full_restart", "renpy.full_restart()" in _killed_seg)


# ── ⑧ 🔴 链完整性（本轮抓到的真缺陷：去重时删多了 ⇒ 菜单 jump 目标全没了）──
#   病因：我用「定位起止行切片删除」去重，把第二份连同**唯一那份**一起删掉
#         ⇒ `jump d4_snow_found_tell` 指向不存在的 label ⇒ 运行时崩。
#   ✅ 断言：①label 唯一（无重复）②所有 jump 目标都存在（零断链）
_labs = re.findall(r"^label (\w+):", br, re.M)
_dup = [x for x in set(_labs) if _labs.count(x) > 1]
ck("⑧label 无重复", not _dup, str(_dup))
_labset = set(_labs)
_ext = {"ch02_start", "search_hub"}
# 2026-10-13 修：断链判定改用**全库 label 集**——本器只读 2 个固定文件（L39-40）收 label，
#   并行会话新增 nohu_ending_main.rpy（label nohu_main）后，合法外部 jump 被误判断链
#   ⇒ 本器 FAIL 并级联 gate_controls 红。改法：os.walk 全 game/ 收 label
#   （⛔ ①label 无重复 仍只看本文件口径，属分支内去重断言，不改）。
_glob_labs = set()
for _root, _dirs, _fs in os.walk(G):
    for _fn in _fs:
        if _fn.endswith(".rpy"):
            _glob_labs.update(re.findall(r"^label (\w+):", io.open(
                os.path.join(_root, _fn), encoding="utf-8", errors="replace").read(), re.M))
_dangling = [j for j in set(re.findall(r"jump (\w+)", br))
             if j not in _labset and j not in _ext and j not in _glob_labs]
ck("⑧零断链（jump 目标都存在）", not _dangling, str(_dangling))
ck("⑧label 数 ≥ 16（16 个走向）", len(_labs) >= 16, "n=%d" % len(_labs))

# 雪中人必须只出现在不辨身份的画面中，不能叠上木更津立绘。
for _name in ("d4_snow_ending_found", "d4_snow_found_tell", "d4_snow_found_keep"):
    _snow_fig = re.search(r"^label %s:(.*?)(?=\nlabel |\Z)" % _name, brc, re.M | re.S)
    ck("⑨雪中人不叠木更津立绘：" + _name,
       bool(_snow_fig) and not re.search(r"\bspr_kisarazu\w*", _snow_fig.group(1)))

_ok = sum(1 for _, o, _ in C if o)
print()
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)

