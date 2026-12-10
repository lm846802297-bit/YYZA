#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/_iwin_probe.py —— 自由调查窗 A′ 运行时探针（2026-10-10 · v3）

验证 docs/02_系统设计/日中自由调查窗_设计规格_20261010.md §五 落地：
  A) 静态断言（纯 Python，直接读 YYZA/game 源码，不跑 Ren'py）：
     1) INVESTIGATION_MAP 的 earliest_day 过滤逻辑（模拟 get_investigation_locations）
     2) 每张卡 jump_label 指向的 label 在 script/ 内存在
     3) desc 零事件定性词（铁律 1 / 验收闸 D1）
     4) current_day 置位点齐全（d2-d7 各 label 已 set）
     5) 段尾分叉 4 处：if in_investigation_window(): jump <原目标>（d2/d3/d4/d5）
     6) 语义不变式（防"分叉被改写成恒 True/恒 False"漂移）：
        a) in_investigation_window() 函数体必须含 getattr(store, "investigation_window_active", False)
        b) store.investigation_window_active = True 在 flags.rpy 内恰好 1 处（只能从开窗入口写）
  B) 运行时（Ren'py 副本跑 3 阶段）：
     阶段 1  开 d2 窗不崩（call_screen 同步等待 Return；headless 无人点击，15s 超时终止，
             只要无 traceback.txt 即视为"窗口可正常开屏"通过）
     阶段 2  主线流零回归双跳对拍（两态各跑 15s，**只验"两态都不崩"**——最弱但可靠的运行时保证；
             分叉走 d2_mitsue（态A）/ search_hub（态B）的差异由静态 grep 断言 5/6 兜底）：
             · 态 A：标志 False → jump d2_portraits → 段尾分叉走 jump d2_mitsue（不崩）
             · 态 B：标志 True → jump d2_portraits → 段尾分叉走 jump search_hub（开窗，不崩）
"""
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import run_renpy_for, KIND_WINDOW  # noqa: E402  统一定时观察层

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_iwin_probe")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

# ----------------------------------------------------------------------------
# A) 静态断言（纯 Python）
# ----------------------------------------------------------------------------

EXPECTED_CARDS = {
    "d2": {"agency", "hellgate", "ito_room", "arima_room", "portrait_hall"},
    "d3": {"agency", "hellgate", "ito_room", "arima_room", "portrait_hall", "storage_room"},
    "d4": {"agency", "hellgate", "ito_room", "arima_room", "portrait_hall", "storage_room", "ossuary"},
    "d5": {"agency", "hellgate", "ito_room", "arima_room", "portrait_hall", "storage_room", "ossuary", "lakeboat"},
    "d6": {"agency", "hellgate", "ito_room", "arima_room", "portrait_hall", "storage_room", "ossuary", "lakeboat", "hisae_room"},
    "d7": {"agency", "hellgate", "ito_room", "arima_room", "portrait_hall", "storage_room", "ossuary", "lakeboat", "hisae_room"},
}

BANNED_DESC = ("死亡现场", "案发地", "可去", "该查", "尸体所在")

CURRENT_DAY_SETS = [
    ("d2_encounter.rpy", "ai_config[\"current_day\"] = 2"),
    ("d3_amine.rpy", "ai_config[\"current_day\"] = 3"),
    ("d4_sizuma.rpy", "ai_config[\"current_day\"] = 4"),
    ("d5_makkato.rpy", "ai_config[\"current_day\"] = 5"),
    ("d6_kagamigi.rpy", "ai_config[\"current_day\"] = 6"),
    ("d7_church.rpy", "ai_config[\"current_day\"] = 7"),
]


def parse_investigation_map(path):
    """从 investigation_map.rpy 解析 INVESTIGATION_MAP dict。
    按 "dN": [ 分段（段间以 "dM": [ 为界），逐段内按 "id": "..." 拆卡，
    每卡取 earliest_day / jump_label / desc。"""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    days = {}
    day_m = list(re.finditer(r'^\s*"(d\d)"\s*:\s*\[', text, re.M))
    for i, m in enumerate(day_m):
        day = m.group(1)
        seg_start = m.start()
        if i + 1 < len(day_m):
            seg_end = day_m[i + 1].start()
        else:
            seg_end = text.find("\n}", m.end())
            if seg_end == -1:
                seg_end = len(text)
        seg = text[seg_start:seg_end]
        cards = {}
        id_pos = [mm.start() for mm in re.finditer(r'"id"\s*:\s*"', seg)]
        for j, ps in enumerate(id_pos):
            pe = id_pos[j + 1] if j + 1 < len(id_pos) else len(seg)
            cseg = seg[ps:pe]
            cm = re.search(r'"id"\s*:\s*"(\w+)"', cseg)
            cid = cm.group(1) if cm else "?"
            ed = re.search(r'"earliest_day"\s*:\s*(\d+)', cseg)
            eday = int(ed.group(1)) if ed else 1
            jl = re.search(r'"jump_label"\s*:\s*"(\w+)"', cseg)
            jlab = jl.group(1) if jl else ""
            dm = re.search(r'"desc"\s*:\s*"([^"]*)"', cseg)
            desc = dm.group(1) if dm else ""
            cards[cid] = {"earliest_day": eday, "jump_label": jlab, "desc": desc}
        days[day] = cards
    return days


def run_static_asserts():
    map_path = os.path.join(SRC, "game", "data", "investigation_map.rpy")
    days = parse_investigation_map(map_path)
    fails = []

    # 1) earliest_day 过滤：第 N 天应显示 earliest_day ≤ N 的卡
    for day in sorted(EXPECTED_CARDS):
        n = int(day[1])
        exp = set()
        for d, cards in days.items():
            for cid, c in cards.items():
                if c["earliest_day"] <= n:
                    exp.add(cid)
        got = EXPECTED_CARDS[day]
        # 🔴 两个集合口径不同：defined＝**本日新定义**的卡，exp＝**累积可见**（earliest_day≤n 展开）。
        #    ⛔ 旧写作 `defined != exp` 拿二者直比 ⇒ 本日只要发新卡就必然不等（恒真失败）。
        #    真不变量＝本日定义的卡必须全都看得见 ⇒ `defined <= exp`。
        #    另：EXPECTED_CARDS 同时是「要查哪几天」的循环键（for day in sorted(EXPECTED_CARDS)），
        #    ⛔ 别把这张表删了——删表＝整条 earliest_day 检查静默消失而退出码仍 0。
        defined = set(days.get(day, {}).keys())
        if not defined <= exp:
            fails.append("%s defined=%s expect(earliest_day≤%d)=%s" % (day, sorted(defined), n, sorted(exp)))
        if got != exp:
            fails.append("%s expected-card-set=%s != computed=%s" % (day, sorted(got), sorted(exp)))

    # 2) jump_label 存在
    label_pat = re.compile(r"^\s*label\s+([A-Za-z_][\w.]*)", re.M)
    all_labels = set()
    script_dir = os.path.join(SRC, "game", "script")
    for fn in os.listdir(script_dir):
        if not fn.endswith(".rpy"):
            continue
        with open(os.path.join(script_dir, fn), encoding="utf-8") as f:
            for m in label_pat.finditer(f.read()):
                all_labels.add(m.group(1))
    for day in sorted(days):
        for cid, c in days[day].items():
            jl = c.get("jump_label")
            if jl and jl not in all_labels:
                fails.append("missing label %s (card %s.%s)" % (jl, day, cid))

    # 3) desc 零事件定性词
    for day in sorted(days):
        for cid, c in days[day].items():
            for b in BANNED_DESC:
                if b in c.get("desc", ""):
                    fails.append("desc banned-word %r in %s.%s" % (b, day, cid))

    # 4) current_day 置位点
    for fn, needle in CURRENT_DAY_SETS:
        p = os.path.join(SRC, "game", "script", fn)
        with open(p, encoding="utf-8") as f:
            if needle not in f.read():
                fails.append("current_day set missing in %s (%s)" % (fn, needle))

    # 5) 段尾分叉 4 处：if in_investigation_window(): jump <原目标>（主线流零回归分叉点）
    BRANCH_POINTS = [
        ("d2_encounter.rpy", "if in_investigation_window():", "jump d2_mitsue",     "d2 肖像廊段尾"),
        ("d3_amine.rpy", "if in_investigation_window():", "jump d3_interview",  "d3 储藏室段尾"),
        ("d4_sizuma.rpy", "if in_investigation_window():", "jump ch02_start",    "d4 开棺段尾"),
        ("d5_makkato.rpy", "if in_investigation_window():", "jump ch2_lake_shore", "d5 湖心段尾"),
    ]
    for fn, cond, target, note in BRANCH_POINTS:
        p = os.path.join(SRC, "game", "script", fn)
        with open(p, encoding="utf-8") as f:
            txt = f.read()
        if cond not in txt:
            fails.append("%s: 缺分叉条件 %r（%s）" % (fn, cond, note))
        if target not in txt:
            fails.append("%s: 缺原 jump 目标 %r（%s）" % (fn, target, note))

    # 6) 语义不变式（防"分叉被改写成恒 True/恒 False"漂移）
    flags_path = os.path.join(SRC, "game", "systems", "flags.rpy")
    with open(flags_path, encoding="utf-8") as f:
        flags_txt = f.read()
    fn_m = re.search(
        r'def\s+in_investigation_window\s*\(\s*\)\s*:\n(.*?)(?=\n\s{4}def\s|\n\s*#|\Z)',
        flags_txt, re.S)
    if not fn_m:
        fails.append("flags.rpy: 找不到 in_investigation_window() 定义")
    else:
        fn_body = fn_m.group(1)
        if 'getattr(store, "investigation_window_active", False)' not in fn_body:
            fails.append("flags.rpy: in_investigation_window() 函数体缺 "
                         "getattr(store, \"investigation_window_active\", False) 不变式（语义漂移嫌疑）")
    true_count = flags_txt.count('store.investigation_window_active = True')
    if true_count != 1:
        fails.append("flags.rpy: store.investigation_window_active = True 应恰 1 处"
                     "（start_investigation_phase 入口），实测 %d 处" % true_count)

    # 7) B-1b 物件异化·现象重读（2026-10-10 §2.6 核准）：
    #    a) 8 处热点含 revisit_narration 或已实装的 U05 异化（断头台走 accepts_evidence，非字段）
    #    b) 每个 revisit_gate 引用的 H 在 CLUES 定义内存在
    #    c) flags.rpy 有 _should_show_revisit（实现）
    sites_path = os.path.join(SRC, "game", "data", "investigation_sites.rpy")
    with open(sites_path, encoding="utf-8") as f:
        sites_txt = f.read()
    # a) revisit_narration 字段数（断头台 U05 是已实装异化，非字段；故 8 条中 7 条走字段）
    rv_count = sites_txt.count("revisit_narration")
    if rv_count < 7:
        fails.append("investigation_sites.rpy: revisit_narration 应 ≥7 处（§2.6 核准 8 条，断头台 U05 已实装不计字段），实测 %d" % rv_count)
    # b) revisit_gate 引用的 H 都存在（grep CLUES 定义）
    clues_path = os.path.join(SRC, "game", "data", "clues.rpy")
    with open(clues_path, encoding="utf-8") as f:
        clues_txt = f.read()
    gate_pat = re.compile(r'"revisit_gate"\s*:\s*("(\w+)"|\[([^\]]*)\])')
    for gm in gate_pat.finditer(sites_txt):
        if gm.group(2):  # 单 H
            _ids = [gm.group(2)]
        else:  # 列表
            _ids = re.findall(r'"(\w+)"', gm.group(3))
        for _h in _ids:
            # 允许 not / has('Hxx') 表达式简化；校验 CLUES 键名存在
            if not re.search(r'"%s"' % _h, clues_txt):
                fails.append("investigation_sites.rpy: revisit_gate 引用 %s 但 CLUES 无此定义" % _h)
    # c) 实现存在
    if "def _should_show_revisit" not in flags_txt:
        fails.append("flags.rpy: 缺 def _should_show_revisit（B-1b 重读切换实现）")

    # 8) B-1b site_id → map_id 映射注册校验（🔴 2026-10-10 bug 修复后防线）：
    #    每个含 revisit_narration 的站点键（INVESTIGATION_SITES 的顶层键）必须在
    #    flags.rpy _SITE_TO_MAP_ID 里注册——若漏注册，get_window_visits 查 map_id
    #    比对不中，该站点全部重读版旁白静默失效（storage/lake_boat 曾踩过此坑）。
    site_key_pat = re.compile(r'^\s{4}"([A-Za-z_]+)"\s*:\s*\{', re.M)
    map_id_set = set(re.findall(r'"[A-Za-z_]+"\s*:\s*"[A-Za-z_]+"', flags_txt))
    _map_registered = {re.match(r'"([A-Za-z_]+)"', x).group(1) for x in map_id_set}
    for sm in site_key_pat.finditer(sites_txt):
        _site = sm.group(1)
        # 站点段内是否含 revisit_narration（仅对该站点段检查，避免跨站误配）
        _seg_start = sm.end()
        _seg_end = sites_txt.find("\n    },", _seg_start)
        if _seg_end == -1:
            _seg_end = len(sites_txt)
        _seg = sites_txt[_seg_start:_seg_end]
        if "revisit_narration" in _seg and _site not in _map_registered:
            fails.append("investigation_sites.rpy: 站点 %r 含 revisit_narration 但 flags.rpy "
                         "_SITE_TO_MAP_ID 未注册（重读版永远不触发）" % _site)

    # 9) B-1b 三处防回归（🔴 2026-10-10 三 bug 修复后防线）：
    #    a) record_window_visit 必须剥 d 前缀（store key 纯数字）——否则 screen 传 "d2"
    #       与 get_window_visits 传 int 2 永远对不上（Bug#3）
    if 'str(day).lstrip("d")' not in flags_txt:
        fails.append("flags.rpy: record_window_visit 缺 str(day).lstrip(\"d\")（key 前缀未剥，"
                     "get_window_visits 永远查不到 → 重读判定永假，Bug#3）")
    #    b) H 类型重读判定须用全局 has(clue_id)，不得用 site 级 investigation_collected
    #       （后者被 reset_investigation 每次清空 → 永假，Bug#2）
    if ('has(hs["clue_id"])' not in flags_txt
            or 'in store.investigation_collected.get(site_id' in flags_txt):
        fails.append("flags.rpy: H 分支重读判定应改全局 has(hs[\"clue_id\"]) 且不得再用 "
                     "site 级 investigation_collected（被 reset 清空，Bug#2）")
    #    c) _SITE_TO_MAP_ID 内含易错对 storage→storage_room 与 lake_boat→lakeboat
    if '"storage": "storage_room"' not in flags_txt or '"lake_boat": "lakeboat"' not in flags_txt:
        fails.append("flags.rpy: _SITE_TO_MAP_ID 缺易错对 storage→storage_room / lake_boat→lakeboat")

    # 10) revisit_narration 文本零归因词抽检（B-1b 铁律：不得出现归因动词/身份结论词）
    #     🔴 2026-10-10 深挖修订后防线：重读版只引真相圣经明文现象。
    _revisit_banned = ("特意", "凶手", "被捧", "布置", "三十年", "住人", "A 面", "B 面", "上次只当是裂痕")
    for _bw in _revisit_banned:
        if _bw in sites_txt:
            # 只查 revisit_narration 段附近，避免命中首发旁白/其它注释
            for _rm in re.finditer(r'"revisit_narration"\s*:\s*"([^"]*)"', sites_txt):
                if _bw in _rm.group(1):
                    fails.append("investigation_sites.rpy: revisit_narration 含归因/剧透词 %r（%s）"
                                 % (_bw, _rm.group(1)[:60]))

    # 11) 轻井泽借鉴 #1/#2/#3（2026-10-10）：出示物证问询 + 二次追问
    #    a) EVIDENCE_PRESENT_REACTIONS 每行 evidence 在 CLUES 有定义、clue 在 CLUES 有定义且非空
    #    b) reaction 文本零归因词（凶手/特意/布置/主谋/共犯）——现象层纪律
    #    c) PERSON_REVISIT_LINES 每行 gate 在 CLUES 有定义
    #    d) _should_show_person_revisit 实现存在（flags.rpy）
    #    e) EVIDENCE_PRESENT_NAMES 覆盖所有出现在 persons/反应表的人物 id
    ep_path = os.path.join(SRC, "game", "data", "evidence_present.rpy")
    with open(ep_path, encoding="utf-8") as f:
        ep_txt = f.read()
    if "def use_evidence_on_person" not in flags_txt:
        fails.append("flags.rpy: 缺 def use_evidence_on_person（轻井泽 #1 出示问询实现）")
    if "def _should_show_person_revisit" not in flags_txt:
        fails.append("flags.rpy: 缺 def _should_show_person_revisit（轻井泽 #2 二次追问实现）")
    # a) evidence/clue 定义（跳过注释行：仅匹配非 # 开头的行内键值）
    _ep_clean = "\n".join(l for l in ep_txt.splitlines() if l.strip() and not l.strip().startswith("#"))
    for _em in re.finditer(r'"evidence"\s*:\s*"(\w+)"', _ep_clean):
        if not re.search(r'"%s"' % _em.group(1), clues_txt):
            fails.append("evidence_present.rpy: evidence %s 但 CLUES 无定义" % _em.group(1))
    for _cm in re.finditer(r'"clue"\s*:\s*"(\w+)"', _ep_clean):
        if not re.search(r'"%s"' % _cm.group(1), clues_txt):
            fails.append("evidence_present.rpy: clue %s 但 CLUES 无定义" % _cm.group(1))
    # b) reaction 零归因词（🔴 2026-11-21 收窄：归因词只在**叙述层**禁；「」内属角色台词，
    #    角色可以推测「凶手替他把这些都理过了」——丙型永不裁定约束的是叙述者，不是角色。）
    _ep_banned = ("凶手", "主谋", "特意", "布置", "共犯")

    def _strip_quotes(s):
        return re.sub(r"「[^」]*」", "", s)

    # 阳性/阴性对照（⛔ 防规则收窄后恒绿）
    if "凶手" not in _strip_quotes("凶手是谁？「凶手」是他。"):
        fails.append("归因扫描自检①：叙述层「凶手」应命中（剥引号后未命中＝规则失效）")
    if "凶手" in _strip_quotes("「凶手」是他。"):
        fails.append("归因扫描自检②：引号内「凶手」应被剥离（仍命中＝收窄未生效）")

    for _bw2 in _ep_banned:
        for _rm2 in re.finditer(r'"reaction"\s*:\s*"([^"]*)"', ep_txt):
            if _bw2 in _strip_quotes(_rm2.group(1)):
                fails.append("evidence_present.rpy: reaction 含归因词 %r（%s）"
                             % (_bw2, _rm2.group(1)[:50]))
        for _rm2 in re.finditer(r'"lines"\s*:\s*\[([^\]]*)\]', ep_txt):
            if _bw2 in _strip_quotes(_rm2.group(1)):
                fails.append("evidence_present.rpy: 追问 lines 含归因词 %r（%s）"
                             % (_bw2, _rm2.group(1)[:50]))
    # c) gate 定义（跳过注释）
    for _gm in re.finditer(r'"gate"\s*:\s*"(\w+)"', _ep_clean):
        if not re.search(r'"%s"' % _gm.group(1), clues_txt):
            fails.append("evidence_present.rpy: gate %s 但 CLUES 无定义" % _gm.group(1))
    # e) 人物 id 覆盖（persons 引用 + 反应表键都在 EVIDENCE_PRESENT_NAMES）
    _persons_ids = set(re.findall(r'"yamabe"|"hisae"|"yugao"|"makkato"|"horii"|"tsujimura"|"kisarazu"|"sugihiko"', ep_txt))
    _named = set(re.findall(r'"\w+"\s*:\s*"', ep_txt))
    # 简化：每个出现在 persons 或反应表键的 id 应有显示名（含中文）
    for _pid in _persons_ids:
        _pidc = _pid.strip('"')
        if not re.search(r'"%s"\s*:\s*"[^"]*[\u4e00-\u9fff]' % _pidc, ep_txt):
            fails.append("evidence_present.rpy: 人物 %s 缺 EVIDENCE_PRESENT_NAMES 中文显示名" % _pidc)

    # 12) J.B. Harold #1+#3（2026-10-10 · 主人拍板"只产出 flag，不暴露真凶"）：
    #     a) PERSON_FLIP_LINES 每行 unlock_evidence/gate/clue 在 CLUES 有定义
    #     b) 翻版 lines 零归因词（凶手/真凶/主谋/塞进去/指向/就是他）——现象层纪律
    #     c) 🔴 Bug#7 防回归：flip 的 key（翻版主角）必须在当窗 persons（search_hub._ep_persons）
    #        里——绝不让不在场的人冒出来说话（d5/d6 木更津在鞍马山，真相圣经 L5461）
    #     d) flips 处理在 use_evidence_on_person 内（flags.rpy 有 PERSON_FLIP_LINES 引用）
    if "PERSON_FLIP_LINES" not in flags_txt or '"flip"' not in flags_txt:
        fails.append("flags.rpy: use_evidence_on_person 缺 flips 交叉处理（J.B. Harold #3）")
    _flip_clean = "\n".join(l for l in ep_txt.splitlines() if l.strip() and not l.strip().startswith("#"))
    # a) unlock_evidence / gate / clue 定义
    for _fm in re.finditer(r'"unlock_evidence"\s*:\s*"(\w+)"', _flip_clean):
        if not re.search(r'"%s"' % _fm.group(1), clues_txt):
            fails.append("evidence_present.rpy: flip unlock_evidence %s 但 CLUES 无定义" % _fm.group(1))
    for _gm2 in re.finditer(r'"gate"\s*:\s*\[([^\]]*)\]', _flip_clean):
        for _h in re.findall(r'"(\w+)"', _gm2.group(1)):
            if not re.search(r'"%s"' % _h, clues_txt):
                fails.append("evidence_present.rpy: flip gate %s 但 CLUES 无定义" % _h)
    for _cm2 in re.finditer(r'"clue"\s*:\s*"(\w+)"', _flip_clean):
        if not re.search(r'"%s"' % _cm2.group(1), clues_txt):
            fails.append("evidence_present.rpy: flip clue %s 但 CLUES 无定义" % _cm2.group(1))
    # b) 翻版 lines 零归因/剧透词
    _flip_banned = ("凶手", "真凶", "主谋", "塞进去", "就是他", "指向", "共犯", "杀人者",
                    "有人动过", "那天晚上有人", "不是他", "就是他干的", "八成有人", "是他干的")
    for _bw3 in _flip_banned:
        for _lm in re.finditer(r'"lines"\s*:\s*\[([^\]]*)\]', _flip_clean):
            if _bw3 in _lm.group(1):
                fails.append("evidence_present.rpy: flip lines 含归因/剧透词 %r（%s）"
                             % (_bw3, _lm.group(1)[:60]))
    # c) 🔴 Bug#7 在场一致性：flip key（翻版主角）必须在当窗 persons（search_hub 配置）
    #    每个 scene 的 flip key 集合 vs search_hub._ep_persons 配置
    _PERSON_IDS = {"yamabe", "hisae", "yugao", "makkato", "horii", "tsujimura", "kisarazu", "sugihiko"}
    # 只取 PERSON_FLIP_LINES 定义段（锚定 define 起，到文件尾或下一个 define）
    _flip_def = ""
    _fdm = re.search(r'define PERSON_FLIP_LINES\s*=\s*\{', ep_txt)
    if _fdm:
        _flip_def = ep_txt[_fdm.end():]
        _nxt = re.search(r'\ndefine ', _flip_def)
        if _nxt:
            _flip_def = _flip_def[:_nxt.start()]
    _flip_keys = {}  # scene -> set(flip key persons)
    _cur_scene = None
    for _line in _flip_def.splitlines():
        _km = re.search(r'^\s{4}"(\w+)":\s*\{', _line)
        if _km and _km.group(1) in ("d3", "d4", "d5", "d6", "d7"):
            _cur_scene = _km.group(1)
            _flip_keys.setdefault(_cur_scene, set())
            continue
        _pm = re.search(r'^\s{8}"(\w+)":\s*\{', _line)
        if _pm and _cur_scene and _pm.group(1) in _PERSON_IDS:
            _flip_keys[_cur_scene].add(_pm.group(1))
    # search_hub._ep_persons 配置（d1_arrival.rpy）——逐行解析每个 _cur_day == N 分支的 persons
    _hub_txt = open(os.path.join(SRC, "game", "script", "d1_arrival.rpy"), encoding="utf-8").read()
    _hub_lines = _hub_txt.splitlines()
    _hub_persons = {}  # day -> set(persons)
    _cur_hub_day = None
    for _i, _ln in enumerate(_hub_lines):
        _dm = re.search(r'if _cur_day == (\d+):', _ln)
        if _dm:
            _cur_hub_day = int(_dm.group(1))
            continue
        if _cur_hub_day is not None:
            _em = re.search(r'\$ _ep_persons = \[([^\]]*)\]', _ln)
            if _em:
                _hub_persons[_cur_hub_day] = set(re.findall(r'"(\w+)"', _em.group(1)))
                _cur_hub_day = None
    for _scene in ("d3", "d4", "d5", "d6", "d7"):
        _day = int(_scene[1])
        _want = _hub_persons.get(_day, set())
        _got = _flip_keys.get(_scene, set())
        for _fk in _got:
            if _fk not in _want:
                fails.append("evidence_present.rpy: flip 翻版主角 %s（scene %s）不在当窗 persons %s"
                             "（Bug#7 在场穿帮）" % (_fk, _scene, sorted(_want)))

    # d) 🔴 死链校验：每个 flip 的 unlock_evidence 必须在 EVIDENCE_PRESENT_REACTIONS
    #    **同 scene 同 person**（出示对象）有对应出示行——否则玩家出示该证物给该人
    #    未命中反应表 → flips 永不触发（静默死链，最危险）。Bug#8：H30 原挂在
    #    tsujimura 却 flip 挂 horii → 死链，已修。
    _flip_rows = []  # (scene, person, unlock_evidence)
    _cur_scene = None
    _cur_person = None
    for _line in _flip_def.splitlines():
        _km = re.search(r'^\s{4}"(\w+)":\s*\{', _line)
        if _km and _km.group(1) in ("d3", "d4", "d5", "d6", "d7"):
            _cur_scene = _km.group(1)
            _cur_person = None
            continue
        _pm = re.search(r'^\s{8}"(\w+)":\s*\{', _line)
        if _pm and _cur_scene and _pm.group(1) in _PERSON_IDS:
            _cur_person = _pm.group(1)
            continue
        _um = re.search(r'"unlock_evidence"\s*:\s*"(\w+)"', _line)
        if _um and _cur_scene and _cur_person:
            _flip_rows.append((_cur_scene, _cur_person, _um.group(1)))
    # 精确配对：EVIDENCE_PRESENT_REACTIONS[scene][person] 的 evidence 列表含 unlock_evidence
    # 出示反应表 person 段用方括号 ["yamabe": [...]]，flip 表用花括号——两套语法都要支持
    for (_sc, _per, _ev) in _flip_rows:
        _sc_m = re.search(r'\n\s{4}"%s"\s*:\s*\{' % _sc, _ep_clean)
        _has_row = False
        if _sc_m:
            _sc_seg = _ep_clean[_sc_m.end():]
            _nxt_sc = re.search(r'\n\s{4}"d\d"\s*:\s*\{', _sc_seg)
            if _nxt_sc:
                _sc_seg = _sc_seg[:_nxt_sc.start()]
            # person 段（方括号，如 "yamabe": [）——用行首缩进区分顶层 person 与嵌套 requires
            _per_m = re.search(r'"%s"\s*:\s*\[' % _per, _sc_seg)
            if _per_m:
                _per_seg = _sc_seg[_per_m.end():]
                # 下一个顶层 person（8 空格缩进 "xxx": [）或 scene（4 空格 "dN": {）
                _nxt_per = re.search(r'\n\s{8}"\w+"\s*:\s*\[', _per_seg)
                _nxt_sc2 = re.search(r'\n\s{4}"d\d"\s*:\s*\{', _per_seg)
                _cut = min([x.start() for x in [_nxt_per, _nxt_sc2] if x] or [len(_per_seg)])
                _per_seg = _per_seg[:_cut]
                if re.search(r'"evidence"\s*:\s*"%s"' % _ev, _per_seg):
                    _has_row = True
        if not _has_row:
            fails.append("evidence_present.rpy: flip (%s.%s) unlock_evidence %s 但该人出示反应表无此证物行"
                         "（flips 死链——Bug#8 同类）" % (_sc, _per, _ev))

    # e) 🔴 Bug#9 防回归：flip 对应出示行的 requires 不得引用"该 scene 之后才可得"的线索
    #    （否则出示行 requires 永远不满足 → flip 死链）。d6 曾踩坑：requires [H30,R05]
    #    但 R05 是 d7 麦卡托推理秀才有 → d6 flip U130 永不可达，已修 requires→[H30,H49]。
    #    判据：requires 中的线索应能在该 scene 日或之前获得。简化白名单校验——
    #    已知 d6 可得线索集合（H30/H31/H41/H42/H48/H49/H12…）里不含 R05/R26 等 d7 才有的 R 类。
    _flip_gate_ok = True
    for (_sc, _per, _ev) in _flip_rows:
        # 找该出示行 requires
        _sc_m2 = re.search(r'\n\s{4}"%s"\s*:\s*\{' % _sc, _ep_clean)
        if not _sc_m2:
            continue
        _seg2 = _ep_clean[_sc_m2.end():]
        _nxt2 = re.search(r'\n\s{4}"d\d"\s*:\s*\{', _seg2)
        if _nxt2:
            _seg2 = _seg2[:_nxt2.start()]
        _pm2 = re.search(r'"%s"\s*:\s*\[' % _per, _seg2)
        if not _pm2:
            continue
        _per_seg2 = _seg2[_pm2.end():]
        _cut2 = min([x.start() for x in
                     [re.search(r'\n\s{8}"\w+"\s*:\s*\[', _per_seg2),
                      re.search(r'\n\s{4}"d\d"\s*:\s*\{', _per_seg2)] if x]
                    or [len(_per_seg2)])
        _per_seg2 = _per_seg2[:_cut2]
        # 定位 unlock_evidence 那一行的 requires
        _ev_seg = _per_seg2[_per_seg2.find('"evidence": "%s"' % _ev):]
        _ev_seg = _ev_seg[:_ev_seg.find("],") + 2] if "]," in _ev_seg else _ev_seg
        _req2 = set(re.findall(r'"([HR]\d{2})"', _ev_seg))
        # 白名单：d3-d6 可得的线索（H 系多数 + 无 R 系）——R05/R26/R01-R04 是 d7/d4+ 读法钥匙
        _d7_only = {"R05", "R26", "R01", "R02", "R03", "R04", "R06", "R07", "R08", "R09", "R10",
                    "R11", "R12", "R13", "R14", "R15", "R16", "R17", "R18", "R19", "R20"}
        for _r in _req2:
            if _r in _d7_only and int(_sc[1]) < 7:
                fails.append("evidence_present.rpy: flip (%s.%s) 出示行 requires 含 %s（%s 才有），"
                             "但 scene 是 %s——flip 死链（Bug#9 同类）"
                             % (_sc, _per, _r, "d7" if _r in ("R05", "R26") else "d7+", _sc))
                _flip_gate_ok = False

    # 13) 🔴 Bug#21 防回归：d2-d7 各日必须有 start_investigation_phase("dX") 挂点
    #     ——否则该日窗从未打开（段尾分叉死代码）。§五 落地曾误记"d2 已有"，实际 d2/d3 缺。
    _window_files = {
        "d2": "d2_encounter.rpy", "d3": "d3_amine.rpy", "d4": "d4_sizuma.rpy",
        "d5": "d5_makkato.rpy", "d6": "d6_kagamigi.rpy", "d7": "d7_church.rpy",
    }
    for _day, _fn in _window_files.items():
        _p = os.path.join(SRC, "game", "script", _fn)
        with open(_p, encoding="utf-8") as f:
            _dtxt = f.read()
        if 'start_investigation_phase("%s")' % _day not in _dtxt:
            fails.append("%s: 缺 start_investigation_phase(\"%s\") 挂点（该日窗从未打开——Bug#21）"
                         % (_fn, _day))

    # 14) 🔴 Bug#25 防回归：四个重访 label 不得再 jump 完整主线段（整段演出重放，出戏），
    #     必须改为"简短过渡＋勘验屏"（或肖像廊旁白承接）。
    #     主线段＝d2_portraits/d3_storage/search_ossuary/ch2_lake_scene（含首发叙事/CG/长对话）。
    _revisit_checks = {
        # label 所在文件, label 名, 禁跳主线段, 须含（勘验屏或旁白）
        ("d2_encounter.rpy", "label search_portrait_hall"): ("jump d2_portraits", "画框似乎比昨日更歪"),
        ("d3_amine.rpy", "label search_storage_room"): ("jump d3_storage", "call play_investigation(\"storage\")"),
        ("d4_sizuma.rpy", "label search_ossuary_window"): ("jump search_ossuary", "call play_investigation(\"ossuary\")"),
        ("d5_makkato.rpy", "label search_lakeboat"): ("jump ch2_lake_scene", "call play_investigation(\"lake_boat\")"),
    }
    for (_fn, _label) in sorted(_revisit_checks):
        _p = os.path.join(SRC, "game", "script", _fn)
        with open(_p, encoding="utf-8") as f:
            _rtxt = f.read()
        _lm = re.search(r'%s:' % _label, _rtxt)
        if not _lm:
            fails.append("%s: 找不到 %s（重访 label 缺失？）" % (_fn, _label))
            continue
        _seg = _rtxt[_lm.end():]
        _nxt_lab = re.search(r'\nlabel ', _seg)
        if _nxt_lab:
            _seg = _seg[:_nxt_lab.start()]
        # 🔴 只查代码行（过滤注释）——重访 label 修复时注释里会提到"原 jump xxx"，
        #   若含注释会误报。逐行过滤行首 #。
        _seg_code = "\n".join(l for l in _seg.splitlines() if l.strip() and not l.strip().startswith("#"))
        _banned_jump, _must_have = _revisit_checks[(_fn, _label)]
        if _banned_jump in _seg_code:
            fails.append("%s: 重访 label %s 仍 jump %s（整段主线重放——Bug#25）"
                         % (_fn, _label, _banned_jump))
        if _must_have not in _seg_code:
            fails.append("%s: 重访 label %s 缺 %s（应改为勘验屏/旁白承接）"
                         % (_fn, _label, _must_have))

    # 15) 御神乐推理 Trigger（2026-10-10 · P2 落地）：
    #     a) TRIGGER_LINES 每行 id 唯一、clue 在 CLUES 注册、deepen 零归因词
    #     b) 接线存在：d3/d4/d5 对应剧本文件含 use_trigger_on_line 调用（对应 scene id）
    #     c) trigger_available / use_trigger_on_line 函数存在（flags.rpy）
    tr_path = os.path.join(SRC, "game", "data", "trigger_lines.rpy")
    with open(tr_path, encoding="utf-8") as f:
        tr_txt = f.read()
    tr_clean = "\n".join(l for l in tr_txt.splitlines() if l.strip() and not l.strip().startswith("#"))
    if "def use_trigger_on_line" not in flags_txt or "def trigger_available" not in flags_txt:
        fails.append("flags.rpy: 缺 use_trigger_on_line/trigger_available（御神乐推理 Trigger）")
    # a) id 唯一 + clue 注册 + deepen 零归因词
    _tr_ids = re.findall(r'"id"\s*:\s*"(\w+)"', tr_clean)
    if len(_tr_ids) != len(set(_tr_ids)):
        fails.append("trigger_lines.rpy: id 不唯一")
    _tr_banned = ("凶手", "真凶", "主谋", "就是他", "指向", "共犯", "杀人者", "塞进去", "有人动过")
    for _cm3 in re.finditer(r'"clue"\s*:\s*"(\w+)"', tr_clean):
        if not re.search(r'"%s"' % _cm3.group(1), clues_txt):
            fails.append("trigger_lines.rpy: clue %s 但 CLUES 无定义" % _cm3.group(1))
    for _dm3 in re.finditer(r'"deepen"\s*:\s*"([^"]*)"', tr_clean):
        for _bw4 in _tr_banned:
            if _bw4 in _dm3.group(1):
                fails.append("trigger_lines.rpy: deepen 含归因/剧透词 %r（%s）"
                             % (_bw4, _dm3.group(1)[:50]))
    # b) 接线存在（各 scene 文件含对应 use_trigger_on_line 调用）
    _tr_wiring = {
        "d3_interview": ("d3_amine.rpy", ["t_whiteface", "t_first_in", "t_who"]),
        "d4_testimony": ("d4_sizuma.rpy", ["t_water", "t_repeat"]),
        "d5_lake": ("d5_makkato.rpy", ["t_blood", "t_selfdep"]),
    }
    for _scene, (_fn, _ids) in _tr_wiring.items():
        _p = os.path.join(SRC, "game", "script", _fn)
        with open(_p, encoding="utf-8") as f:
            _wtx = f.read()
        for _tid in _ids:
            if 'use_trigger_on_line("%s", "%s")' % (_scene, _tid) not in _wtx:
                fails.append("%s: 缺接线 use_trigger_on_line(\"%s\", \"%s\")（Trigger 未接入对话）"
                             % (_fn, _scene, _tid))

    # 16) 🔴 Bug#46 防回归：KG keys 不得含单字（如 "你"）——单字几乎命中任何玩家输入，
    #     导致 gate_inject 频繁误触发（内容重复/挤占预算）。全角色 keys 扫描。
    kg_path = os.path.join(SRC, "game", "systems", "ai_brain", "brain_knowledge.rpy")
    with open(kg_path, encoding="utf-8") as f:
        kg_txt = f.read()
    _kg_lines = kg_txt.splitlines()
    for _i, _ln in enumerate(_kg_lines):
        if '"keys"' in _ln:
            _single = re.findall(r'"([\u4e00-\u9fff])"', _ln)
            if _single:
                fails.append("brain_knowledge.rpy L%d: KG keys 含单字 %s（误触发——Bug#46）"
                             % (_i + 1, ",".join(_single)))

    # 17) 🔴 Bug#47 防回归：KG 条目 priority 不得 < 50（低于默认档会被 gate_budget=8
    #     截断丢弃——关键内容（定时装置假说/离城等）曾误设 40，玩家问不到）。
    #     扫描所有 "priority": N，N<50 即报（disabled 永红条目 priority=100 属例外，正常）。
    for _pm4 in re.finditer(r'"priority"\s*:\s*(\d+)', kg_txt):
        if int(_pm4.group(1)) < 50:
            _pre = kg_txt[max(0, _pm4.start() - 200):_pm4.start()]
            _idm = re.search(r'"id":\s*"(\w+)"', _pre[::-1])  # 反向找最近 id（简化）
            fails.append("brain_knowledge.rpy: KG priority %s < 50（预算截断丢弃——Bug#47，%s）"
                         % (_pm4.group(1), "near id " + (_idm.group(1)[::-1] if _idm else "?")))

    # 18) 🔴 神宫寺借鉴 P3 · chapter_reflect 数据完整性 + 接线存在（2026-10-10）
    cr_path = os.path.join(SRC, "game", "data", "chapter_reflect.rpy")
    with open(cr_path, encoding="utf-8") as f:
        cr_txt = f.read()
    # a) CHAPTER_REFLECT 各 day 的 options cid 必须在 CLUES 注册（过滤注释行）
    _cr_clean = "\n".join(l for l in cr_txt.splitlines() if l.strip() and not l.strip().startswith("#"))
    for _cm5 in re.finditer(r'"cid"\s*:\s*"(\w+)"', _cr_clean):
        if not re.search(r'"%s"' % _cm5.group(1), clues_txt):
            fails.append("chapter_reflect.rpy: cid %s 但 CLUES 无定义" % _cm5.group(1))
    # b) note 零归因词
    _cr_banned = ("凶手", "真凶", "主谋", "就是他", "指向", "共犯", "杀人者", "特意", "布置")
    for _cm6 in re.finditer(r'"note"\s*:\s*"([^"]*)"', _cr_clean):
        for _bw5 in _cr_banned:
            if _bw5 in _cm6.group(1):
                fails.append("chapter_reflect.rpy: note 含归因词 %r（%s）"
                             % (_bw5, _cm6.group(1)[:50]))
    # c) 接线存在：各 day 对应剧本文件含 chapter_reflect("dX") 调用
    _cr_wiring = {
        "d1": "d1b_ch3.rpy", "d2": "d2_encounter.rpy", "d3": "d3_amine.rpy",
        "d5": "d5_makkato.rpy", "d6": "d6_kagamigi.rpy",
    }
    for _day, _fn in _cr_wiring.items():
        _p = os.path.join(SRC, "game", "script", _fn)
        with open(_p, encoding="utf-8") as f:
            _ctx = f.read()
        if 'chapter_reflect("%s")' % _day not in _ctx:
            fails.append("%s: 缺 chapter_reflect(\"%s\")（P3 接线缺失）" % (_fn, _day))

    # 19) 🔴 神宫寺 P3 · chapter_reflect 防回归（Bug#51/#52/#53 · 2026-10-10）
    #     a) Bug#53：追记必须走 append_annotation（(layer,line) 元组格式）——
    #        纯字符串追加会让 visible_annotations 的 sorted(key=lambda x: x[0]) 取到
    #        单字符 str 再与 int 层号比较 → TypeError → 手帐打开即崩。
    #     b) Bug#51：必须按 has(cid) 过滤选项（选项 cid 未收集＝追记挂在不存在的卡上）。
    #     c) Bug#52：display_menu 必须是 while 循环（prompt 首项可点，否则确认点
    #        静默永久丢失——调用点已过、不会重弹）。
    _cr_func = None
    _fp = os.path.join(SRC, "game", "systems", "flags.rpy")
    with open(_fp, encoding="utf-8") as f:
        _ftxt = f.read()
    _mfunc = re.search(r'def chapter_reflect\(day\):.*?\n(?=    def )', _ftxt, re.DOTALL)
    if _mfunc:
        _cr_func = _mfunc.group(0)
        if "append_annotation" not in _cr_func:
            fails.append("flags.rpy chapter_reflect: 未用 append_annotation 追记（Bug#53 手帐崩溃）")
        if 'has(o["cid"])' not in _cr_func:
            fails.append("flags.rpy chapter_reflect: 未按 has(cid) 过滤选项（Bug#51 死选项）")
        if "while True" not in _cr_func:
            fails.append("flags.rpy chapter_reflect: display_menu 缺 while 循环（Bug#52 确认点静默丢失）")
        if "config" not in _cr_func or "skipping" not in _cr_func:
            fails.append("flags.rpy chapter_reflect: 缺 skip 检查（Bug#54 skip 下 prompt 自动选中→"
                         "while 死循环卡死）")
    else:
        fails.append("flags.rpy: 找不到 chapter_reflect 函数定义")

    # 20) 🔴 Bug#55 防回归（2026-10-10 _fin_jump_probe 实测）：start_investigation_phase
    #     **不得**用 try/finally 清 active——玩家点卡 Jump 时 finally 照样执行 → active
    #     被提前清成 False → 段尾分叉恒走主线兜底（窗内点卡误走主线重放，如 d3 点
    #     储藏室卡重放问讯段）。正确模式＝try/except：JumpException 路径不清、
    #     真异常清、正常 Return 清。
    _sip_m = re.search(r'def start_investigation_phase\(day\):.*?\n(?=    def )',
                       _ftxt, re.DOTALL)
    if _sip_m:
        _sip = _sip_m.group(0)
        # 只查代码行（过滤注释）——本函数注释里本身含 "try/finally" 字样（Bug#55 说明）
        _sip_code = "\n".join(l for l in _sip.splitlines()
                              if l.strip() and not l.strip().startswith("#"))
        if "finally" in _sip_code:
            fails.append("flags.rpy start_investigation_phase: 用 finally 清 active"
                         "（Bug#55 段尾分叉恒 False，窗内点卡误走主线重放）")
        if "JumpException" not in _sip_code:
            fails.append("flags.rpy start_investigation_phase: 缺 JumpException 分支"
                         "（Bug#55 Jump 路径必须不清 active）")
    else:
        fails.append("flags.rpy: 找不到 start_investigation_phase 函数定义")

    if fails:
        print("=== 静态断言 FAIL（%d）===" % len(fails))
        for x in fails:
            print("  " + x)
        return False
    print("=== 静态断言 ALL PASSED ===")
    print("  earliest_day 过滤 / jump_label 存在 / desc 零定性词 / current_day 置位 / "
          "段尾分叉4处 / 语义不变式 / B-1b 重读表+三bug防回归 全过")
    return True


# ----------------------------------------------------------------------------
# B) 运行时（Ren'py）：三阶段——开屏 d2 不崩 ＋ 主线流零回归双跳对拍
# ----------------------------------------------------------------------------

PROBE_WINDOW = r'''# 自由调查窗 A′ 运行时开屏探针（副本专用 · 2026-10-10）
label splashscreen:
    # 开 d2 窗（start_investigation_phase 内 call_screen 同步等待 Return；headless 下无人点击，
    # 进程由 runner 超时终止（阶段1＝25s／阶段2＝15s）——只要无 traceback.txt 即视为"窗口可正常开屏"通过）
    $ ai_config["current_day"] = 2
    $ start_investigation_phase("d2")
    jump ch1_arrive
'''

PROBE_MAINFLOW = r'''# 自由调查窗 A′ 主线流零回归探针（副本专用 · 2026-10-10 · v3 双态合一）
# 🔴 2026-10-16（主人 m02297 方案 C）：不再只验"两态都不崩"——用 config.label_callbacks
#    记录**实际执行过的 label 轨迹**，直接证「段尾分叉真走了 d2_mitsue（态A）／search_hub（态B）」。
#    （引擎调用点：renpy/ast.py:1151 run_callbacks(config.label_callbacks, name, abnormal)）
init -100 python:
    import os as _mf_os

    _MF_DIR = getattr(config, "gamedir", None) or _mf_os.path.join(config.basedir, "game")

    def _mf_label_trace(name, abnormal):
        try:
            with open(_mf_os.path.join(_MF_DIR, "_MF_label_trace.txt"), "a", encoding="utf-8") as _f:
                _f.write((name or "?") + "\n")
        except Exception:
            pass

    config.label_callbacks.append(_mf_label_trace)

    # 🔴 2026-10-16（方案 C）：headless 无人点选 ⇒ 自动选「第一个条件成立的选项」，
    #    否则流程永远停在 menu 上（实测卡在 d2_portraits 的 menu，到不了段尾分叉）。
    #    依据：renpy/ast.py:1825 menu 语句运行时调用 renpy.exports.menu（模块属性查找）。
    #    仅探针副本内生效；自动答题逐条记入 _MF_auto_menu.txt 供报告披露。
    _mf_menu_orig = renpy.exports.menu

    def _mf_auto_menu(items, set_expr, args=None, kwargs=None, item_arguments=None):
        # ⚠️ 返回值语义（2026-10-16 实证）：ast.py:1825 拿到 choice 后做 `self.items[choice][2][0]`
        #    ⇒ 必须返回**菜单项在 self.items 里的下标**（＝ choices 元组第 3 个元素），
        #    ⛔ 不是 enumerate(items) 的位置。第一版返回位置下标 ⇒
        #    TypeError: 'NoneType' object is not subscriptable（d3_amine.rpy:629）。
        #    另：narration 项 block 为 None（不进 choices），必须跳过。
        try:
            for _it in items:
                if len(_it) < 3 or _it[2] is None:
                    continue
                _cond = _it[1]
                if (_cond is None) or renpy.python.py_eval(_cond):
                    with open(_mf_os.path.join(_MF_DIR, "_MF_auto_menu.txt"), "a", encoding="utf-8") as _f:
                        _f.write("[auto] idx=%s " % _it[2] + str(_it[0])[:70] + "\n")
                    return _it[2]
        except Exception:
            pass
        return _mf_menu_orig(items, set_expr, args, kwargs, item_arguments)

    renpy.exports.menu = _mf_auto_menu
label _iwin_splash_a:
    $ store.investigation_window_active = False
    $ ai_config["current_day"] = 2
    # 🔴 2026-10-16（方案 C）：headless 无人点击 ⇒ 必须打开「自动前进／快速跳过」，
    #    否则流程停在这句台词上，永远到不了段尾分叉（实测轨迹只到 _iwin_splash_a 为止）。
    $ preferences.skip_unseen = True
    $ preferences.skip_after_choices = True
    $ preferences.afm_enable = True
    $ preferences.afm_time = 0.01
    $ config.skipping = "fast"
    "（主线流零回归探针·态A：标志 False，进 d2 肖像廊段，段尾应走 jump d2_mitsue）"
    jump d2_portraits

label _iwin_splash_b:
    $ store.investigation_window_active = True
    $ ai_config["current_day"] = 2
    # 🔴 2026-10-16（方案 C）：headless 无人点击 ⇒ 必须打开「自动前进／快速跳过」，
    #    否则流程停在这句台词上，永远到不了段尾分叉（实测轨迹只到 _iwin_splash_a 为止）。
    $ preferences.skip_unseen = True
    $ preferences.skip_after_choices = True
    $ preferences.afm_enable = True
    $ preferences.afm_time = 0.01
    $ config.skipping = "fast"
    "（主线流零回归探针·态B：标志 True，进 d2 肖像廊段，段尾应走 jump search_hub）"
    jump d2_portraits

label splashscreen:
    jump _iwin_splash_a
'''




def main():
    # --keep：保留副本目录（tests/_iwin_probe/YYZA）供调试（run_probes.py --keep 透传）
    _keep = "--keep" in sys.argv[1:]
    ok_static = run_static_asserts()
    ok_runtime = run_runtime()
    print()
    print("结论：")
    print("  静态断言（earliest_day/label存在/desc零定性词/current_day置位/段尾分叉4处/语义不变式）：%s"
          % ("通过" if ok_static else "失败"))
    print("  运行时（开屏d2不崩 ＋ 主线流双跳对拍·label 轨迹证明分叉）：%s" % ("通过" if ok_runtime else "失败"))
    if _keep:
        print("  （--keep：副本目录保留于 tests/_iwin_probe/YYZA）")
    return 0 if (ok_static and ok_runtime) else 1




def _run_phase(watch, before, timeout=25):
    """跑一个 25s 探针阶段，返回（是否命中错误文件, 错误内容, 进程在 timeout 时是否仍 alive）。"""
    # 定时观察型（旧写法 Popen+sleep+poll+kill）→ 统一层：崩溃自动重试，跑满窗口＝稳
    _rr = run_renpy_for(DST, seconds=timeout, attempts=3, verbose=True)
    alive = _rr.kind == KIND_WINDOW
    hit = False
    detail = ""
    for f in watch:
        now = os.path.getmtime(f) if os.path.exists(f) else 0
        if now > before:
            hit = True
            detail += open(f, encoding="utf-8", errors="replace").read()[:2500]
    return hit, detail, alive


def run_runtime():
    # --keep：保留副本目录供调试（聚合入口 run_probes.py --keep 透传）
    if os.path.exists(RT) and "--keep" not in sys.argv[1:]:
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)

    from _probe_helpers import probe_ignore, isolate_probe_saves
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    if not isolate_probe_saves(DST, "iwin"):
        print("WARN 未隔离 save_directory（options.rpy 未命中定义行）")

    watch = [os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")]
    probe_file = os.path.join(DST, "game", "zz_iwin_probe.rpy")
    label_trace = os.path.join(DST, "game", "_MF_label_trace.txt")
    auto_menu = os.path.join(DST, "game", "_MF_auto_menu.txt")

    def _clean():
        for f in watch + [label_trace, auto_menu]:
            if os.path.exists(f):
                os.remove(f)

    def _read_lines(path):
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8", errors="replace") as f:
            return [ln.strip() for ln in f if ln.strip()]

    def _read_trace():
        return _read_lines(label_trace)

    def _read_auto():
        return _read_lines(auto_menu)

    def _trace_tail(trace):
        return ("：" + "→".join(trace[-12:])) if trace else "（空）"

    def _branch_first(trace):
        """轨迹里**最先出现**的分叉 label（d2_mitsue / search_hub）＋其序号。"""
        for _k, _nm in enumerate(trace):
            if _nm in ("d2_mitsue", "search_hub"):
                return _nm, _k + 1
        return None, 0

    # ---- 阶段 1：开 d2 窗不崩 ----
    with open(probe_file, "w", encoding="utf-8") as f:
        f.write(PROBE_WINDOW)
    _clean()
    hit1, detail1, _ = _run_phase(watch, 0)
    if hit1:
        print("!!! 阶段1 错误文件写入：")
        print(detail1)
    print("阶段1 运行时开屏 d2：%s" % ("崩溃" if hit1 else "正常（窗口开屏不崩）"))

    # ---- 阶段 2A：主线流·态 A（标志 False → 段尾分叉走 jump d2_mitsue，不崩）----
    with open(probe_file, "w", encoding="utf-8") as f:
        f.write(PROBE_MAINFLOW)  # splashscreen → _iwin_splash_a
    _clean()
    hit2a, detail2a, alive2a = _run_phase(watch, 0, timeout=15)
    if hit2a:
        print("!!! 阶段2A 错误文件写入：")
        print(detail2a)
    trace2a = _read_trace()
    first2a, at2a = _branch_first(trace2a)
    # 🔴 2026-10-16 方案 C：态 A 判定＝不崩 ＋ **轨迹里最先出现的分叉 label 是 d2_mitsue**。
    #    ⛔ 判据不写「search_hub 不出现」：窗内流走 search_hub 之后会静默滑回主线、再经 d2_mitsue，
    #    两态都可能在轨迹里同时出现两个分叉 label ⇒ 只有**顺序**能区分（2026-10-16 实测）。
    proof2a = (first2a == "d2_mitsue")
    ok2a = (not hit2a) and proof2a
    _p2a = ("✅ 最先走 d2_mitsue（轨迹第 %d 个 label 即首个分叉）" % at2a) if proof2a else \
           ("❌ 未证明（最先的分叉 label＝%s）" % (first2a or "无"))
    print("  阶段2A 分叉证明：%s ｜ 轨迹 %d 个 label｜ 自动答题 %d 次 ｜ 轨迹尾%s"
          % (_p2a, len(trace2a), len(_read_auto()), _trace_tail(trace2a)))
    if not alive2a:
        print("  ⚠️ 阶段2A 进程在 timeout 前自行退出（alive=False）——轨迹可能不完整")

    # ---- 阶段 2B：主线流·态 B（强制 True → 段尾分叉触发 jump search_hub，不崩）----
    probe_b_text = PROBE_MAINFLOW.replace(
        "label splashscreen:\n    jump _iwin_splash_a",
        "label splashscreen:\n    jump _iwin_splash_b")
    if probe_b_text == PROBE_MAINFLOW:
        print("  !! 探针文本替换失败（PROBE_MAINFLOW 变动），态 B 跳过")
        ok2b = False
        proof2b = False
        first2b = None
    else:
        with open(probe_file, "w", encoding="utf-8") as f:
            f.write(probe_b_text)
        _clean()
        hit2b, detail2b, alive2b = _run_phase(watch, 0, timeout=15)
        if hit2b:
            print("!!! 阶段2B 错误文件写入：")
            print(detail2b)
        trace2b = _read_trace()
        first2b, at2b = _branch_first(trace2b)
        # 🔴 2026-10-16 方案 C：态 B 判定＝不崩 ＋ **轨迹里最先出现的分叉 label 是 search_hub**
        proof2b = (first2b == "search_hub")
        ok2b = (not hit2b) and proof2b
        _p2b = ("✅ 最先走 search_hub（轨迹第 %d 个 label 即首个分叉）" % at2b) if proof2b else \
               ("❌ 未证明（最先的分叉 label＝%s）" % (first2b or "无"))
        print("  阶段2B 分叉证明：%s ｜ 轨迹 %d 个 label｜ 自动答题 %d 次 ｜ 轨迹尾%s"
              % (_p2b, len(trace2b), len(_read_auto()), _trace_tail(trace2b)))
        if not alive2b:
            print("  ⚠️ 阶段2B 进程在 timeout 前自行退出（alive=False）——轨迹可能不完整")

    ok2 = ok2a and ok2b
    if ok2:
        print("阶段2 主线流零回归双跳对拍：通过（由 label 轨迹的**最先分叉 label** 证明：态A ⇒ d2_mitsue；态B ⇒ search_hub）")
    else:
        print("阶段2 主线流零回归双跳对拍：失败")
        print("  态A（标志False）崩=%s（期望 崩=F）｜分叉证明=%s（最先 %s）" % (hit2a, proof2a, first2a))
        print("  态B（强制True）崩=%s（期望 崩=F）｜分叉证明=%s（最先 %s）" % (hit2b, proof2b, first2b))

    return (not hit1) and ok2


if __name__ == "__main__":
    # 🔴 2026-10-16（主人 m02297 方案 C）：守卫由文件中部移到**末尾**——此前第二代实现
    #    追在守卫之后 ⇒ 永不执行（死代码，AST 取证见 35gq 同族）。现在全文件只有一代。
    # 🔴 2026-10-15 全族修复：运行**结束**必须清副本（--keep＝tools/run_probes.py 透传时保留）。
    try:
        _rc = main()
    finally:
        from _probe_helpers import cleanup_probe_copy
        cleanup_probe_copy(RT)
    sys.exit(_rc)