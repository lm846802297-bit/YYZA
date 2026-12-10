#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_bad_end_handling.py —— 失败结局 / 回主线足迹的**登记与收尾**一致性（判据 35ea）

为什么需要
--------------------------------------------------------------------------
🔴 2026-10-11 主人提问（m02562）：「`persistent.e_bad_ends` 现在**只写不读**——
   要不要接成『死亡/迷失结局的累积回顾』？」⇒ 取证后**发现更严重的问题**：

   5 处失败结局（d1_gate_wrong / d4_snow_killed / _lost / _death / d7_cost_skip）
   原先都调 `record_ending(N)`，而 **N 是「层号」**（week.rpy:43 `week_for_layer` 权威）
   ⇒ 连带污染 5 类：
     · `achieved_endings` 追加 1 或 2 ⇒ 玩家面 6 个消费者误报
       （结局档案显示「〔E1〕演出说」、陈列馆「死结局」区把它当一层解答、
        读档页「回到结局」指向被覆盖的 `ending-E1`/`ending-E2`、
        成就「初见解答·达成任意结局」被死法点亮）
     · `max_layer_ever` 被顶高 ⇒ 追记 / 卡片解锁 / 心理倾向提前
     · `renpy.save("ending-E{}")` 覆盖真结局的命名槽
     · `ending_weeks` / `ending_variant_seen` 被写入（层 1「曾这样收束」）
     · 玩家**一次也没看到过终局文案**（只 `call show_ending(layer=N)`＝纯记账 label）

   主人裁定 **A+B+C1**：
     A 切断层号污染（改走独立键 `register_bad_end` / `register_rejoin_trace`）
     B 补「当场收尾屏」`bad_end_screen`（`ENDING_BAD_LINE` 按 id 取文案）
     C1 `e_bad_ends` 拆两键（失败结局 vs 回主线足迹）＋ **有序 append**

本器核 12 组：
  ① 5 处失败结局⛔ 不调 `record_ending(`（代码视图）
  ② 5 处失败结局⛔ 不调 `show_ending(`（同上）
  ③ 每处有 `register_bad_end("<id>")`，且 id 与 label 配对正确
  ④ 每处有 `call_screen("bad_end_screen"` ＋ `full_restart` ＋ retry 回岔口
  ⑤ 剧本侧⛔ 不直接写两键（入口唯一）＋ ⛔ 无旧 `list(set(...))` 写法
  ⑥ 4 处回主线足迹走 `register_rejoin_trace`（⛔ 不混进 e_bad_ends）
  ⑦ `data/variables.rpy` 两键都有兜底初始化
  ⑧ `ENDING_BAD_LINE` 键集 ↔ **剧本实际 grep 出的** `register_bad_end` id 集
     **双向相等**（⚠️ ⛔ 不得拿硬编码事实表当被比对象 ⇒ 那会**恒真**；本器自证一条）
  ⑨ `ENDING_BAD_LINE` 文案守宪法（⛔ 无层号 / ⛔ 无机制词 / ⛔ 无计数）
  ⑩ `systems/memory_chamber.rpy` 有【走岔的路】区（读 `e_bad_ends`，⛔ 不写）
  ⑪ `systems/flags.rpy` 两函数存在，且**函数体内**⛔ 不出现被切断的 5 类键
  ⑫ 收尾屏本体（按 id 取文案／⛔ 不渲染 A.5 真相之问／⛔ 不写 persistent／
     色盲复用 `cb_label("warning", …)`／`show_bad_end` 入口在场）

🔴 判据 35ch：**宪法自检只查玩家面**——本器所有「文案」断言先剥注释行。

用法：  python tools/check_bad_end_handling.py
退出码：0=全绿 / 1=有 FAIL
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")


def rd(rel):
    p = os.path.join(G, rel.replace("/", os.sep))
    if not os.path.exists(p):
        return ""
    return io.open(p, encoding="utf-8", errors="replace").read()


def code_only(t):
    """剥掉空行与注释行（⛔ 判据 35ch：注释会把自己「举证」成违规）。"""
    return "\n".join(l for l in t.split("\n")
                     if l.strip() and not l.lstrip().startswith("#"))


def seg_of(src, label):
    """取某个 label 的 body（到下一个顶格 label 或 EOF）。⛔ 不用窗口推断（判据 35dq）。"""
    m = re.search(r"^label %s:\s*$" % re.escape(label), src, re.M)
    if not m:
        return None
    rest = src[m.end():]
    n = re.search(r"^label \w+:", rest, re.M)
    return rest[:n.start()] if n else rest


def block_of(src, header_re, start_from=0):
    """按**缩进**取一个块：header 行 → 到下一个「缩进 ≤ header 缩进」的非空非注释行。

    ⚠️ 为什么不用窗口/行数：判据 35dq——**我设的窗口不是文件边界**。
    ⚠️ 注释行不终止块（否则「块尾注释」会被算成块外，判据会漏）。
    """
    m = re.search(header_re, src[start_from:], re.M)
    if not m:
        return None
    i = start_from + m.start()
    line_end = src.find("\n", i)
    header_line = src[i:line_end if line_end >= 0 else len(src)]
    ind = len(header_line) - len(header_line.lstrip())
    j = line_end + 1 if line_end >= 0 else len(src)
    while j < len(src):
        k = src.find("\n", j)
        cur = src[j:k if k >= 0 else len(src)]
        st = cur.strip()
        if st and not st.startswith("#"):
            ci = len(cur) - len(cur.lstrip())
            if ci <= ind:
                return src[i:j]
        j = k + 1 if k >= 0 else len(src)
    return src[i:]


def label_body(src, name):
    return seg_of(src, name)


def screen_body(src, name):
    return block_of(src, r"^screen %s\(" % re.escape(name))


def def_body(src, name):
    return block_of(src, r"^[ \t]*def %s\(" % re.escape(name))



# ── 事实表（⛔ 逐条与代码实测对齐；本器就是防它漂移）──
BAD = [
    (r"script\d1b_ch3.rpy", "d1_gate_wrong_outro", "d1_gate_wrong"),
    (r"script\d4_branch_snow.rpy", "d4_snow_ending_killed", "d4_snow_killed"),
    (r"script\d4_branch_snow.rpy", "d4_snow_ending_lost", "d4_snow_lost"),
    (r"script\d4_branch_snow.rpy", "d4_snow_ending_death", "d4_snow_death"),
    (r"script\d7_branch_cost.rpy", "d7_cost_skip", "d7_cost_skip"),
    # 🆕 2026-11-12 独立分支结局（走向独立结局的独立分支·截断式）
    (r"script\d5_branch_sunset.rpy", "d5_sunset_ending_stay", "d5_sunset_stay"),
    (r"script\d6_branch_morning.rpy", "d6_branch_ending_stare", "d6_blank_stare"),
    (r"script\d8_branch_pause.rpy", "d8_pause_ending_leave", "d8_pause_leave"),
    # 🆕 2026-11-12 D7 两条独立分支结局（同族：截断式·register_bad_end·不占 E 槽位）
    (r"script\d7_branch_night.rpy", "d7_night_ending_dawn", "d7_night_dawn"),
    (r"script\d7_branch_gathering.rpy", "d7_branch_ending_leave", "d7_gather_leave"),
    # 🆕 2026-11-12 D0 序章（独立前日·寄回信走独立结局·不占 E 槽位）
    (r"script\d0_branch_prologue.rpy", "d0_prologue_ending_back", "d0_letter_back"),
    # 🆕 2026-11-12 扩分第二批（8 个原先零独立结局的轻分支）——同族：截断式·register_bad_end·不占 E 槽位
    (r"script\d1_branch_arrive.rpy", "d1_arrive_ending_threshold", "d1_arrive_threshold"),
    (r"script\d1b_branch_salon.rpy", "d1b_salon_ending_outside", "d1b_salon_outside"),
    (r"script\d2_branch_morning.rpy", "d2_morning_ending_empty", "d2_morning_empty"),
    (r"script\d3_branch_morning.rpy", "d3_morning_ending_door", "d3_morning_door"),
    (r"script\d3_branch_deadlock.rpy", "d3_deadlock_ending_stuck", "d3_deadlock_stuck"),
    (r"script\d3_branch_mitsue.rpy", "d3_mitsue_ending_silence", "d3_mitsue_silence"),
    (r"script\d5_branch_makkato.rpy", "d5_makkato_ending_hall", "d5_makkato_hall"),
    (r"script\n3_branch_errand.rpy", "n3_errand_ending_stay", "n3_errand_stay"),
]
BAD.append((r"systems\maid_watch.rpy", "maid_kill", "maid_watched"))
NO_RETRY_BAD = {"maid_watched"}
REJOIN = [
    (r"script\d4_branch_snow.rpy", "d4_snow_found_tell", "d4_snow_found"),
    (r"script\d4_branch_snow.rpy", "d4_snow_found_keep", "d4_snow_found"),
    (r"script\d4_branch_snow.rpy", "d4_snow_ending_newplace", "d4_snow_newplace"),
    # 2026-11-12：D5 湖边路拆出「回城」子 label，汇回点由 lake_end 改到 lake_back
    (r"script\d5_branch_sunset.rpy", "d5_sunset_lake_back", "d5_sunset_alone"),
]
CUT_KEYS = ["achieved_endings", "max_layer_ever", "ending_weeks",
            "ending_variant_seen", 'renpy.save("ending-E', "record_ending_reached"]

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))


# ── ①–④ 失败结局 ──
_bad_ids = []
for rel, lab, bid in BAD:
    src = rd(rel)
    body = seg_of(src, lab)
    if body is None:
        ck("①label %s 在场（%s）" % (lab, rel), False)
        continue
    c = code_only(body)
    ck("①%s ⛔ 不调 record_ending（裁定 A）" % lab, "record_ending(" not in c)
    ck("②%s ⛔ 不调 show_ending（裁定 A）" % lab, "show_ending(" not in c)
    ck("③%s 登记 register_bad_end(%s)" % (lab, bid),
       'register_bad_end("%s")' % bid in c)
    ck("④%s 有当场收尾屏（裁定 B）" % lab,
       'call_screen("bad_end_screen"' in c)
    ck("④%s 收笔走 full_restart" % lab, "renpy.full_restart()" in c)
    if bid in NO_RETRY_BAD:
        ck("④%s 无选择点时关闭 retry" % lab, "allow_retry=False" in c)
    else:
        ck("④%s 提供 retry 回岔口" % lab, '"retry"' in c and "jump " in c)
    _bad_ids.append(bid)

# ── ⑤ ⛔ 剧本侧不得直接写两键（一律走登记函数）──
# ⚠️ 2026-10-11 修：首版写的是「⛔ 无 list(set(...)」⇒ **过宽**——
#   `d1b_ch3.rpy` 有两处**无关**的 `list(set(...))`（L1200 speech_history／
#   L1251 meta_blocked）⇒ 假红。✅ 正解＝只断言**本判据射程内的两个键**
#   不在剧本侧被直接赋值（写入口唯一＝flags.rpy 的两个登记函数）。
_direct = []
for rel in [r"script\d1b_ch3.rpy", r"script\d4_branch_snow.rpy",
            r"script\d5_branch_sunset.rpy", r"script\d7_branch_cost.rpy",
            r"systems\maid_watch.rpy"]:
    c = code_only(rd(rel))
    for k in ["e_bad_ends", "e_rejoin_traces"]:
        if re.search(r"persistent\.%s\s*=" % k, c):
            _direct.append("%s:%s" % (rel, k))
ck("⑤剧本侧⛔ 不直接写两键（入口唯一）", not _direct, str(_direct))
ck("⑤⛔ 无「list(set(...)) 追加登记键」旧写法",
   not [r for r in [r"script\d1b_ch3.rpy", r"script\d4_branch_snow.rpy",
                    r"script\d5_branch_sunset.rpy", r"script\d7_branch_cost.rpy"]
        if re.search(r"list\(set\([^)]*e_bad_ends", code_only(rd(r)))])

# ── ⑥ 回主线足迹走 register_rejoin_trace ──
_rej_ids = []
for rel, lab, tid in REJOIN:
    body = seg_of(rd(rel), lab)
    c = code_only(body) if body else ""
    ck("⑥%s 走 register_rejoin_trace(%s)" % (lab, tid),
       'register_rejoin_trace("%s")' % tid in c)
    ck("⑥%s ⛔ 不混进 e_bad_ends" % lab, "e_bad_ends" not in c)
    _rej_ids.append(tid)

# ── ⑦ 两键兜底初始化 ──
_var = rd(r"data\variables.rpy")
ck("⑦e_bad_ends 有兜底初始化",
   re.search(r"if persistent\.e_bad_ends is None:\s*persistent\.e_bad_ends = \[\]", _var))
ck("⑦e_rejoin_traces 有兜底初始化",
   re.search(r"if persistent\.e_rejoin_traces is None:\s*persistent\.e_rejoin_traces = \[\]", _var))

# ── ⑧ ENDING_BAD_LINE 键集 ↔ 剧本侧实际 register_bad_end id 集（双向）──
# 🔴 2026-10-11 自证：首版拿「事实表 _bad_ids」跟文案键集比 ⇒ **恒真**
#   （事实表是硬编码的，改源码它不会变）⇒ 阳性对照⑧**未命中** ⇒ 当场改成
#   **从源码 grep 实际调用**，与文案键集双向比对（这才是「漂移」的真判据）。
_actual = set(re.findall(
    r'register_bad_end\("([^"]+)"\)',
    code_only(rd(r"systems\maid_watch.rpy"))))
for rel in [r"script\d1b_ch3.rpy", r"script\d4_branch_snow.rpy",
            r"script\d5_branch_sunset.rpy", r"script\d6_branch_morning.rpy",
            r"script\d7_branch_cost.rpy", r"script\d7_branch_night.rpy",
            r"script\d7_branch_gathering.rpy", r"script\d8_branch_pause.rpy",
            r"script\d0_branch_prologue.rpy",
            r"script\d1_branch_arrive.rpy", r"script\d1b_branch_salon.rpy",
            r"script\d2_branch_morning.rpy", r"script\d3_branch_morning.rpy",
            r"script\d3_branch_deadlock.rpy", r"script\d3_branch_mitsue.rpy",
            r"script\d5_branch_makkato.rpy", r"script\n3_branch_errand.rpy"]:
    _actual |= set(re.findall(r'register_bad_end\("([^"]+)"\)', code_only(rd(rel))))
_end = rd(r"script\endings.rpy")
m = re.search(r"^define ENDING_BAD_LINE = \{(.*?)^\}", _end, re.S | re.M)
_keys = re.findall(r'"([a-z0-9_]+)":', m.group(1)) if m else []
ck("⑧ENDING_BAD_LINE 在场且有键", bool(_keys), str(sorted(_keys)))
ck("⑧键集 ↔ 剧本实际登记 id 集 双向相等",
   sorted(set(_keys)) == sorted(_actual),
   "文案 %s / 剧本 %s" % (sorted(set(_keys)), sorted(_actual)))
ck("⑧事实表 BAD 与剧本实际登记一致（防本器自身漂移）",
   sorted(set(_bad_ids)) == sorted(_actual),
   "表 %s / 剧本 %s" % (sorted(set(_bad_ids)), sorted(_actual)))
ck("⑧bad_end_line() 取文案函数在场",
   "def bad_end_line(" in code_only(_end))
ck("⑧未知 id 有回退（⛔ 不抛异常、⛔ 不显示 id）",
   "ENDING_BAD_LINE.get(bad_id, ENDING_LINE[0])" in code_only(_end))

# ── ⑨ 文案守宪法（⛔ 只查玩家面 = 文案值本身）──
_line = "\n".join(re.findall(r'_p\("""(.*?)"""\)', m.group(1), re.S)) if m else ""
_mech = re.findall(r"(层|结局|存档|回档|未解锁|分支|路线|flag|解锁|真相|凶手)", _line)
ck("⑨文案⛔ 无层号", not re.search(r"[Ee]\d|第\s*\d+\s*层", _line))
ck("⑨文案⛔ 无机制词", not _mech, str(_mech[:3]))
ck("⑨文案⛔ 无计数（零分母）",
   not re.search(r"\d+\s*[／/]\s*\d+|共\s*\d+|第\s*\d+\s*种", _line))

# ── ⑩ 陈列馆【走岔的路】区 ──
_mem = rd(r"systems\memory_chamber.rpy")
ck("⑩陈列馆读 e_bad_ends",
   re.search(r'getattr\(persistent,\s*"e_bad_ends"', _mem))
ck("⑩陈列馆有 badends 区", '"badends"' in _mem and "走岔的路" in _mem)
ck("⑩陈列馆⛔ 只读（不写 e_bad_ends）",
   not re.search(r"persistent\.e_bad_ends\s*=", _mem))
ck("⑩陈列馆登记隐藏灭口失败结局",
   '"maid_watched":' in _mem)

# ── ⑪ flags.rpy 两函数 ＋ ⛔ 不写被切断的键 ──
_fl = rd(r"systems\flags.rpy")
ck("⑪register_bad_end 定义在场", "def register_bad_end(" in _fl)
ck("⑪register_rejoin_trace 定义在场", "def register_rejoin_trace(" in _fl)
for fn in ["register_bad_end", "register_rejoin_trace"]:
    b = def_body(_fl, fn) or ""
    hit = [k for k in CUT_KEYS if k in code_only(b)]
    ck("⑪%s 函数体⛔ 不写被切断的 5 类键" % fn, not hit, str(hit))
    ck("⑪%s 有序 append（⛔ 无 list(set）" % fn, "list(set(" not in code_only(b))

# ── ⑫ 收尾屏本体（notebook.rpy）──
_nb = rd(r"systems\notebook.rpy")
_bs = screen_body(_nb, "bad_end_screen") or ""
ck("⑫bad_end_screen 定义在场", bool(_bs))
ck("⑫收尾屏按 id 取文案（⛔ 不按层号）",
   "bad_end_line(bad_id)" in _bs and "ENDING_LINE.get(layer" not in _bs)
ck("⑫收尾屏⛔ 不渲染 A.5 真相之问", "ENDING_TRUTH_QUESTION" not in _bs)
ck("⑫收尾屏⛔ 不写 persistent", "persistent." not in code_only(_bs))
ck("⑫色盲标记复用 cb_label(warning, …)", 'cb_label("warning"' in _bs)
ck("⑫bad_end_screen 可关闭 retry（无选择点失败线）", "if allow_retry:" in _bs)
ck("⑫show_bad_end 入口在场", re.search(r"^label show_bad_end\(", _nb, re.M))

_ok = sum(1 for _, o, _ in C if o)
print("=" * 88)
print("失败结局 / 回主线足迹 · 登记与收尾一致性（判据 35ea）")
print("=" * 88)
for _t, _o, _d in C:
    print("%s %s%s" % ("PASS" if _o else "FAIL", _t, (" | " + _d) if _d else ""))
print()
print("汇总: PASS=%d FAIL=%d（核 %d 项）" % (_ok, len(C) - _ok, len(C)))
sys.exit(0 if _ok == len(C) else 1)
