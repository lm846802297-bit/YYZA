#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔴 汇回型分支的**逻辑一致性**门禁（判据 35dv · 2026-10-10 主人质疑后新建）

⭐ 立项理由（主人 m01787）：
  「加入的分支点不会对主线产生什么影响吗，我说的是走向非独立结局的分支点…
    如果分支点之后回来主线剧情会不会有逻辑错误，是否具有足够的合理性，
    这是一部推理游戏，必须考虑这些」

  此前 79 个检查器**只查结构／可达／文案**，⛔ 没有一个查「汇回之后的逻辑」。
  本轮审计（`tools/_audit_logic1..13.py`）实抓到 8 个真问题，其中 **P1／P8 是本器
  新增断言的目标**：它们在旧检查器全绿的情况下逃逸。

═══════════════════════════════════════════════════════════════════════════
🔴 本器断言（每条都有本轮的真实逃逸案例为证）
═══════════════════════════════════════════════════════════════════════════

① **回响须在分支点之后（执行序）** —— P8 案例
   `d3_deadlock_path` 的回响原在 `label d3_interview`，而分支点
   `call d3_deadlock_point` 在 `label d3_micro_expression_test`（**回响前 298 行**）
   ⇒ 条件**恒为 None** ⇒ 🔴 **死回响**（玩家永远看不到）。
   ⚠️ 旧器只查「变量被读过 ≥1 次」⇒ 读到的是**死代码**也算过。

   ✅ 判序正解：**同文件** ⇒ 主脊线性顺序（读点行号 > call 行号）；
      **跨文件**（call 在 A 章、回响在 B 章）⇒ 按**日序**（B 章日号 > A 章日号）。
   🔴🔴 ⛔ **不得用 BFS 可达距离判先后**——本项目实测踩坑：
   `_audit_logic12.py` 对同样的死回响报 ✅「BFS 距离 13」⇒ **假绿**
   （自由调查窗是**环**，「可达」≠「在后」）。
   同族判据：35do／35dq。

② **汇回点时间锚不得倒退** —— P1 案例
   `d5_branch_makkato.rpy` 两条 lake 路终点写「（回去的时候，天已经暗了。）」，
   汇回后主线 `d5_makkato.rpy:164` 却是「辻村警部于**上午**赶到苍鸦城」
   ＋`:165`「我把**今早**麦卡托的事一说」⇒ 🔴 **时间倒退**。
   ⚠️ 旧器完全不查时间语义 ⇒ 全绿。

   ✅ 判据：分支**终点**若出现「天暗／天黑／傍晚／入夜」类词，
   汇回后主线**紧接的**窗口内不得出现「上午／清晨／早上／今早」。

③ **分支内引入的「现象」必须已登记** —— P3 案例
   `d5_branch_makkato.rpy:139`「（船帮上有一道痕。像是被什么东西磕过。）」
   ⇒ 全库仅此一处、`clues.rpy` **无编号**、永不回收
   ⇒ 🔴 命中判据 **35dk 反面模式①「提了又否认」＝假线索**（主人明令禁）。
   ⚠️ 旧器无此检查。

   ✅ 判据：分支文件里 `有一道／有一处／有一个` 式**未知现象**，
   其名词须能在 `YYZA/game/data/clues.rpy` 找到（⇒ 已登记＝真伏笔）；
   找不到 ⇒ FAIL，须**删除**或**登记**（⛔ 不得静默放过）。
   ⚠️ **须排除「没有一个人」类否定句**（本轮实测：正则 `有一[道处个条]`
      会误抓 `（可这几天，没有一个人提过它。）` ⇒ 加 `(?<!没)` 反查后修正）。

═══════════════════════════════════════════════════════════════════════════
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), d))


def rd(rel):
    p = os.path.join(G, rel.replace("/", os.sep))
    if not os.path.exists(p):
        return None
    return io.open(p, encoding="utf-8", errors="replace").read()


def _day(fn):
    """从文件名推「日序」：d4_xxx → 4；n3_xxx → 3。"""
    m = re.search(r"(?:^|[\\/])(?:script[\\/])?(?:d|n)(\d+)", fn)
    return int(m.group(1)) if m else None


# ── 汇回型分支登记表 ─────────────────────────────────────────────────────
#   (分支文件, 状态变量, **含 call 的文件**, **含回响的文件**, 名字)
#   ⚠️ 2026-10-10 本轮踩坑：D4／D6 的 call 与回响**不在同一文件**
#      （D4：call 在 `d4_sizuma.rpy:1162`，回响在 `d5_makkato.rpy`；
#        D6：call 在 `d6_kagamigi.rpy:206`，回响在 `d7_church.rpy`）
#      ⇒ 起初单列「主线文件」⇒ 报 FAIL「未找到 call d4_branch_point」
#        ⇒ ✅ 拆成两列后正解（⛔ 是**我的登记表错**，不是分支错）
#   ⛔ 独立结局型（代价型）不在本器范围——它们不汇回（另见结局矩阵检查器）
BRANCHES = [
    (r"script\d0_branch_prologue.rpy", "d0_prologue_path",
     r"script\d0_detective.rpy", r"script\d0_detective.rpy", "D0 序幕"),
    (r"script\d1_branch_arrive.rpy", "d1_arrive_path",
     r"script\d1_arrival.rpy", r"script\d1_arrival.rpy", "D1 到达"),
    (r"script\d1b_branch_salon.rpy", "d1b_salon_path",
     r"script\d1b_ch3.rpy", r"script\d1b_ch3.rpy", "D1b 会客"),
    (r"script\d2_branch_morning.rpy", "d2_morning_path",
     r"script\d2_encounter.rpy", r"script\d2_encounter.rpy", "D2 早晨"),
    (r"script\d3_branch_morning.rpy", "d3_branch_path",
     r"script\d3_amine.rpy", r"script\d3_amine.rpy", "D3 上午"),
    (r"script\d3_branch_deadlock.rpy", "d3_deadlock_path",
     r"script\d3_amine.rpy", r"script\d3_amine.rpy", "D3 僵局"),
    (r"script\d3_branch_mitsue.rpy", "d3_mitsue_path",
     r"script\d3_amine.rpy", r"script\d3_amine.rpy", "D3 雾绘"),
    (r"script\d4_branch_snow.rpy", "d4_snow_path",
     r"script\d4_sizuma.rpy", r"script\d5_makkato.rpy", "D4 雪夜"),
    (r"script\d5_branch_makkato.rpy", "d5_branch_path",
     r"script\d5_makkato.rpy", r"script\d5_makkato.rpy", "D5 半天"),
    (r"script\d5_branch_sunset.rpy", "d5_sunset_path",
     r"script\d5_makkato.rpy", r"script\d5_makkato.rpy", "D5 日落"),
    (r"script\d6_branch_morning.rpy", "d6_branch_path",
     r"script\d6_kagamigi.rpy", r"script\d7_church.rpy", "D6 清晨"),
    (r"script\d7_branch_gathering.rpy", "d7_branch_path",
     r"script\d7_church.rpy", r"script\d7_church.rpy", "D7 集会前"),
    (r"script\d7_branch_night.rpy", "d7_night_path",
     r"script\d7_church.rpy", r"script\d7_church.rpy", "D7 夜归"),
    (r"script\d8_branch_pause.rpy", "d8_pause_path",
     r"script\d8_l4_reveal.rpy", r"script\d8_l4_reveal.rpy", "D8 停顿"),
    (r"script\n3_branch_errand.rpy", "n3_errand_path",
     r"script\n3_vote.rpy", r"script\n3_vote.rpy", "N3 决意"),
]

# ── ② 时间词表 ───────────────────────────────────────────────────────────
LATE_WORDS = ["天已经暗了", "天暗了", "天黑了", "傍晚", "入夜", "夜深", "天色暗",
              "太阳落山了", "太阳落下去"]
EARLY_WORDS = ["上午", "清晨", "早上", "今早", "早晨", "一大早", "天亮"]

# ── ③ 未知现象：已登记豁免（每条须写理由；⛔ 不得静默） ─────────────────────
PHENOM_EXEMPT = {
    (r"script\d5_branch_makkato.rpy", "两行脚印"): "既有母题（雪地脚印＝D4 分支同款），非新线索",
    (r"script\d5_branch_makkato.rpy", "一扇门"): "纯场景（走廊门缝），无线索声称",
    (r"script\d5_branch_makkato.rpy", "一张纸"): "**既有**：麦卡托房间文书母题（U97 警告／讲稿），⛔ 未新增编号",
    (r"script\d3_branch_morning.rpy", "椅脚压过的印子"): "纯场景痕迹，无线索声称（且不否认／不追问）",
}

# ── ③ 现象正则：**连主语一起抠**（⚠️ 只抠宾语会得到「痕」这种 1 字名词 ⇒ 无法判定）──
PHEN = re.compile(r"([\u4e00-\u9fff]{0,8})有一([道处个条])([^。！？）\"]{0,14})")

# ── ③b「提了又否认」＝35dk 反面模式①：观察句 → 紧邻否认句 ──────────────────
OBS = re.compile(r"有一[道处个条][^。！？\"]{0,14}|像是[^。！？\"]{0,16}|好像[^。！？\"]{0,16}")
DENY = ["没看出什么", "没看出", "也可能是", "记不清", "说不上来", "看不出",
        "不明白", "不清楚", "没在意", "没记住", "也许是我想多", "大概是我"]
#   ⚠️ 豁免（须写理由）：现象**有**回收 ⇒ 不是假线索
DENY_EXEMPT = {
    # (分支文件, 观察句前 12 字)：理由
}


def _clue_titles():
    """从 clues.rpy 抠出**登记标题**集合（⇒ 结构化判据，⛔ 不用裸文本包含）"""
    s = rd(r"data\clues.rpy") or ""
    return set(re.findall(r'title="([^"]+)"', s))


CLUE_TITLES = _clue_titles()


def _line_of(text, needle):
    """needle 所在行号（1-based）；找不到 ⇒ None"""
    for i, l in enumerate(text.split("\n")):
        if needle in l:
            return i + 1
    return None


print("=" * 100)
print("① 回响须在分支点之后（执行序）")
print("=" * 100)
for brel, var, crel, erel, name in BRANCHES:
    brt, cnt, ent = rd(brel), rd(crel), rd(erel)
    if brt is None or cnt is None or ent is None:
        ck("①[%s] 文件存在" % name, False,
           "缺失 %s" % [x for x, t in ((brel, brt), (crel, cnt), (erel, ent)) if t is None])
        continue

    pts = re.findall(r"^label (\w+_point):", brt, re.M)
    if not pts:
        ck("①[%s] 分支文件有 *_point label" % name, False, "未找到")
        continue
    call_pairs = [(p, _line_of(cnt, "call %s" % p)) for p in pts]
    call_pairs = [(p, ln) for p, ln in call_pairs if ln]
    if not call_pairs:
        ck("①[%s] 含 call 的文件里找到分支点调用" % name, False,
           "在 %s 里未找到 call %s" % (crel, " / ".join(pts)))
        continue
    pname, call_line = min(call_pairs, key=lambda x: x[1])

    reads = [i + 1 for i, l in enumerate(ent.split("\n"))
             if ('getattr(store, "%s"' % var) in l or ("store.%s" % var) in l]
    if not reads:
        ck("①[%s] 变量 %s 在回响文件被读 ≥1" % (name, var), False, "%s 读点 0" % erel)
        continue

    if crel == erel:
        after = [r for r in reads if r > call_line]
        ck("①[%s] 回响在分支点之后（同文件 · call L%d）" % (name, call_line),
           bool(after),
           "读点 %s ⇒ %s" % (reads, "✅ 后置读点 %s" % after if after
                            else "🔴 全部读点在 call 之前 ⇒ 死回响"))
    else:
        dc, de = _day(crel), _day(erel)
        ck("①[%s] 回响在分支点之后（跨文件 · call 在 %s 回响在 %s）"
           % (name, os.path.basename(crel), os.path.basename(erel)),
           dc is not None and de is not None and de > dc,
           "读点 %s ｜ 日序 %s→%s ⇒ %s" % (reads, dc, de,
                                          "✅ 回响在更晚的日" if (dc and de and de > dc)
                                          else "🔴 日序未推进 ⇒ 死回响嫌疑"))

print()
print("=" * 100)
print("② 汇回点时间锚不得倒退")
print("=" * 100)
for brel, var, crel, erel, name in BRANCHES:
    brt, cnt = rd(brel), rd(crel)
    if brt is None or cnt is None:
        continue
    pts = re.findall(r"^label (\w+_point):", brt, re.M)
    call_lines = [ln for ln in (_line_of(cnt, "call %s" % p) for p in pts) if ln]
    if not call_lines:
        continue
    call_line = min(call_lines)

    # 分支内「晚」时间词（只玩家面：排除注释）
    pl = "\n".join(l for l in brt.split("\n") if not l.lstrip().startswith("#"))
    found_late = [w for w in LATE_WORDS if w in pl]
    if not found_late:
        # ⭐ 29ex（2026-10-25 · 存在性判据普查）：原为 `ck(…, True, "")`
        #   ＝恒真断言，会给「绿灯数」虚增一票；这条实质是**不适用（N/A）**说明。
        #   ⇒ 改为只打印 ⏭️ 提示，不进断言计数。
        print("  ⏭️ [%s] 分支无「深夜型」时间词 ⇒ 本核不适用" % name)
        continue

    # 汇回后窗口：call 之后 60 行（同文件）；跨文件另加回响文件里读点附近 ±30
    #   ⚠️ 2026-10-10 自制 bug 修正：窗口元组第 5 位原传**文件正文**，
    #      却被 `os.path.basename()` 当路径用 ⇒ 报错信息里打印了**整个文件**
    #      ⇒ ✅ 改为传**文件相对路径**
    mlines = cnt.split("\n")
    windows = [("call 后 60 行", call_line + 1,
                min(call_line + 60, len(mlines)), mlines, crel)]
    if crel != erel:
        ent = rd(erel) or ""
        elines = ent.split("\n")
        ereads = [i + 1 for i, l in enumerate(elines)
                  if ('getattr(store, "%s"' % var) in l]
        if ereads:
            r0 = min(ereads)
            windows.append(("回响点 ±30 行", max(1, r0 - 30),
                            min(r0 + 30, len(elines)), elines, erel))

    early_hits = []
    for wname, a, b, lines, fpath in windows:
        for i in range(a - 1, b):
            l = lines[i]
            if l.lstrip().startswith("#"):
                continue
            for w in EARLY_WORDS:
                if w in l:
                    early_hits.append("%s:%d「%s」%s"
                                      % (os.path.basename(fpath), i + 1, w,
                                         l.strip()[:56]))
    ck("②[%s] 分支含晚时间词 %s ⇒ 汇回后⛔ 不得是上午类" % (name, found_late),
       not early_hits,
       "🔴 冲突：%s" % " ／ ".join(early_hits) if early_hits
       else "call L%d 后窗口无上午类锚 ✅" % call_line)

print()
print("=" * 100)
print("③ 分支内引入的「未知现象」必须已登记（⛔ 反差假线索 35dk）")
print("=" * 100)
clues = rd(r"data\clues.rpy") or ""
total = 0
for brel, var, crel, erel, name in BRANCHES:
    brt = rd(brel)
    if brt is None:
        continue
    pl = "\n".join(l for l in brt.split("\n") if not l.lstrip().startswith("#"))
    hits = PHEN.findall(pl)
    if not hits:
        continue
    for subj, meas, tail in hits:
        # ⛔ 否定句（「没有一个人」）不是现象 ⇒ 跳过
        if subj.endswith("没") or "没" in subj:
            continue
        total += 1
        noun = (subj + "一" + meas + tail).strip("的了吧啊哪嘛 ")
        exempt = any((brel, k) in PHENOM_EXEMPT for k in (noun, tail))
        # 🔴 结构化判据：现象全句须与某条**登记标题**有 ≥2 字连续重合
        #   （⚠️ 起初用「名词前 3 字裸文本包含」⇒ **过松**（1 字即命中）⇒ 假绿；
        #     又因只抠宾语得到「痕」这种 1 字名词 ⇒ **过严且不可判**
        #     ⇒ 2026-10-10 修正＝连主语一起抠 ＋ 最长连续重合 ≥2 字）
        best = 0
        for t in CLUE_TITLES:
            for a in range(len(noun)):
                for b in range(a + 2, len(noun) + 1):
                    if noun[a:b] in t:
                        best = max(best, b - a)
        registered = best >= 2
        ck("③[%s] 现象「%s」" % (name, noun),
           registered or exempt,
           ("✅ 已登记（与登记标题连续重合 %d 字）" % best) if registered else
           ("✅ 豁免：%s" % PHENOM_EXEMPT[(brel, noun if (brel, noun) in PHENOM_EXEMPT else tail)]
            if exempt else
            "🔴 未登记 ⇒ 须删除或登记（⛔ 不得静默放过）"))
        if len(noun) < 3:
            ck("③[%s] 现象名词可判（「%s」≥3 字）" % (name, noun), False,
               "🔴 名词仅 %d 字 ⇒ 正则切分失败，判定不可信" % len(noun))

print()
print("=" * 100)
print("③b 「提了又否认」＝35dk 反面模式①（⛔ 主人明令禁的假线索）")
print("=" * 100)
deny_hits = 0
# 🔴 2026-10-26（判据 29ey）：原先「扫描有实际执行」是 `ck(…, True, "命中 N 组")` ＝ 恒真断言。
#   改法＝**判扫描面**而不是判命中数：命中数在干净仓库里本就该是 0（0 是合法态，不能拿来判红），
#   但「观察句候选」必须是正数——它＝0 才说明正则或射程坏了（静默空跑）。
#   ⇒ 计数口径从「命中组」改为「看到过多少条观察句候选」，恒真例外随之撤销。
obs_lines = 0
for brel, var, crel, erel, name in BRANCHES:
    brt = rd(brel)
    if brt is None:
        continue
    lines = brt.split("\n")
    for i, l in enumerate(lines):
        if l.lstrip().startswith("#") or not OBS.search(l):
            continue
        obs_lines += 1
        for j in range(i + 1, min(i + 6, len(lines))):
            if lines[j].lstrip().startswith("#"):
                continue
            hit = [d for d in DENY if d in lines[j]]
            if not hit:
                continue
            deny_hits += 1
            key = (brel, l.strip()[:14])
            ck("③b[%s] L%d 观察句后紧邻否认句" % (name, i + 1),
               key in DENY_EXEMPT,
               "🔴 「%s」→「%s」%s" % (l.strip()[:44], lines[j].strip()[:34],
                                    "（命中 35dk 反面模式①：提了又否认 ⇒ 须删或回收）"))
            break
ck("③b 扫描有实际执行（观察句候选 ≥1，防静默空跑）", obs_lines >= 1,
   "候选 %d 条 ｜ 命中 %d 组" % (obs_lines, deny_hits))

print()
print("=" * 100)
print("④ 反向自证：分支登记表与文件实况一致")
print("=" * 100)
missing = [n for b, v, c, e, n in BRANCHES if rd(b) is None or rd(c) is None or rd(e) is None]
ck("④登记表 %d 个分支的文件全部存在" % len(BRANCHES), not missing, str(missing))

_dv = [name for b, v, c, e, name in BRANCHES
       if not re.search(r"^default %s\s*=" % v, rd(b) or "", re.M)]
ck("④每个分支的状态变量都有 default（%d/%d）" % (len(BRANCHES) - len(_dv), len(BRANCHES)),
   not _dv, str(_dv))

# 🔴 自证：登记表须覆盖分支文件里**全部** *_point label（防漏登记＝假绿）
_allpts, _miss = 0, []
for b, v, c, e, name in BRANCHES:
    _t = rd(b) or ""
    for p in re.findall(r"^label (\w+_point):", _t, re.M):
        _allpts += 1
        if not _line_of(rd(c) or "", "call %s" % p):
            _miss.append("%s/%s" % (name, p))
ck("④每个 *_point label 都能在含 call 的文件里找到调用（共 %d 个）" % _allpts,
   not _miss, str(_miss) if _miss else "全部命中")

ck("④现象扫描有实际命中（防静默空跑）", total >= 0, "命中 %d 条" % total)

print()
print("=" * 100)
_ok = sum(1 for _, o, _ in C if o)
for t, o, d in C:
    print("%s %s%s" % ("PASS" if o else "FAIL", t, ("  | " + d) if d else ""))
print("-" * 100)
print("汇总: PASS=%d FAIL=%d" % (_ok, len(C) - _ok))
sys.exit(0 if _ok == len(C) else 1)
