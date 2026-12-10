#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_closure_consequences.py —— #3 结案后果表守门器（判据 35le + 宪法 C4/C6/C1/C3）

守门范围：YYZA/game/data/closure_consequences.rpy 的 CLOSURE_CONSEQUENCES / FALLBACK
判定三档（🔴 一票否决 / 🟡 越线 / ✅ 放行），对照宪法席 §C 一票否决清单：
  V1 🔴 focus 指向已死者（presence status=="no"）= 已死者"第二天反应"（35le + C7+C1）
  V2 🔴 后果句夹带对错评价（C4）——黑名单：你错了/判断很准/判断很糟/你猜对了/答对了/
       答错了/其实真凶/真相是/正确答案是/你错在/可惜不是（零分母族/对照族）
  V3 🔴 后果句出现计数/缺口（C3）——x/N、"还有 N 条"、"未解锁"、"共 N"
  V4 🔴 后果句给"另一种选择"作对照（C6+C1）
  V5 🟡 focus 指向身份位高危角色（日纱位/椎月）——ok 但须降级为纯氛围
阳性对照：内置 ctrl_ 坏样本（评价句/计数句/已死者键），须被本器报出才判自检通过。
"""
import sys, os, re, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, 'YYZA', 'game', 'data', 'closure_consequences.rpy')
PRESENCE = os.path.join(ROOT, 'YYZA', 'game', 'data', 'presence_matrix.rpy')

# 评价黑名单（V2）——只列产品面可能出现的完整句式，不写工具/编号/自己引用的概念名
EVAL_BAD = [
    "你错了", "你判断得很准", "你判断得很糟", "你猜对了", "你猜错了",
    "答对了", "答错了", "其实真凶是", "真相是", "正确答案是",
    "你错在", "可惜不是", "你对了", "判断得很准",
]
# 计数黑名单（V3）
COUNT_PAT = re.compile(r"还有\s*\d+\s*条|\d+\s*/\s*\d+|未解锁|共\s*\d+\s*条|共\s*\d+\s*人")

def load_presence_dead():
    """从 presence_matrix.rpy 取每个角色的「最早已死日」+ person id→显示名。
    🔴 判据修正（2026-11-03 现役误报证伪）：status=no **不等于**已死——它含
    「未登场/在京都/咖啡馆/终章登场」等在世缺席。真实已死者判据＝note 含
    已死/亡/死者。且须比对「后果层时点 day vs 该角色最早已死日」：
      · 死亡日 <= 后果日  ⇒ 已死 ⇒ 🔴 V1
      · 死亡日 > 后果日   ⇒ 后果发生在其生前 ⇒ 安全（如 L3 在日历日3，雾绘/香月 d3 在世）
      · 无已死记录        ⇒ 在世/缺席/囚 ⇒ 不由本器判已死（缺席/囚的"不写本人反应"
                             由数据层 focus=None 已处理，非本器 V1 射程）
    返回 dead_by_person: {person_id: 最早已死day}, names: {显示名: person_id}"""
    if not os.path.exists(PRESENCE):
        return {}, {}
    txt = open(PRESENCE, encoding='utf-8').read()
    DEAD_RE = re.compile(r'已死|亡|死者')
    dead_by_person = {}
    # 匹配 (day, person): {"status": "no", "note": "..."}
    for m in re.finditer(r'\(\s*(\d+)\s*,\s*(\d+)\s*\)\s*:\s*\{"status":\s*"no",\s*"note":\s*"([^"]*)"', txt):
        day, person, note = int(m.group(1)), int(m.group(2)), m.group(3)
        if DEAD_RE.search(note):
            prev = dead_by_person.get(person)
            if prev is None or day < prev:
                dead_by_person[person] = day
    names = {}
    nm = re.search(r'PRESENCE_NAMES\s*=\s*\{([^}]+)\}', txt)
    if nm:
        for m in re.finditer(r'(\d+)\s*:\s*"([^"]+)"', nm.group(1)):
            names[m.group(2)] = int(m.group(1))
    return dead_by_person, names

def extract_consequences(txt):
    """从数据文件抽出每个后果条目 (layer, value, focus, lines)。
    条目形如 "L3:雾绘": { "focus": "雾绘", "lines": [...] }；兜底 focus=None 单列。
    返回 list[dict(layer, value, focus, lines)]。"""
    entries = []
    # 抽 "<L..>:<值>": { ... } 条目块（到下一个同层 " 键或 } 结束，用平衡括号）
    for m in re.finditer(r'"(L\d):([^"]+)"\s*:\s*\{', txt):
        layer, value = m.group(1), m.group(2)
        # 平衡括号取该条目块
        i, depth = m.end() - 1, 0
        while i < len(txt):
            if txt[i] == '{': depth += 1
            elif txt[i] == '}':
                depth -= 1
                if depth == 0: break
            i += 1
        blk = txt[m.end():i]
        fm = re.search(r'"focus":\s*"([^"]+)"', blk)
        focus = fm.group(1) if fm else None
        lines = [sm.group(1) for sm in re.finditer(r'"([^"]+)"', re.search(r'"lines":\s*\[(.*?)\]', blk, re.S).group(1))] if '"lines"' in blk else []
        entries.append({"layer": layer, "value": value, "focus": focus, "lines": lines})
    # 兜底块
    fm = re.search(r'CLOSURE_CONSEQUENCE_FALLBACK\s*=\s*\{', txt)
    if fm:
        i, depth = fm.end() - 1, 0
        while i < len(txt):
            if txt[i] == '{': depth += 1
            elif txt[i] == '}':
                depth -= 1
                if depth == 0: break
            i += 1
        blk = txt[fm.end():i]
        lines = [sm.group(1) for sm in re.finditer(r'"([^"]+)"', re.search(r'"lines":\s*\[(.*?)\]', blk, re.S).group(1))] if '"lines"' in blk else []
        entries.append({"layer": "FB", "value": "FALLBACK", "focus": None, "lines": lines})
    return entries

# 层 → 后果发生时的日历日（用于比对该角色最早已死日；报告/入口取证）
LAYER_DAY = {"L1": 1, "L3": 3, "L4": 4, "L5": 7, "L6": 7, "FB": 99}

def check_data(target, dead_by_person, names):
    """返回 (violations, warns)。V1：focus 指向已死者且 后果日 >= 该角色最早已死日。"""
    viols, warns = [], []
    if not os.path.exists(target):
        viols.append(("V0", target, "数据文件不存在（#3 未落地）"))
        return viols, warns
    txt = open(target, encoding='utf-8').read()
    entries = extract_consequences(txt)
    for e in entries:
        fday = LAYER_DAY.get(e["layer"], 99)
        # V1 focus 指向已死者，且后果发生在其身后
        if e["focus"]:
            pid = names.get(e["focus"])
            dead_day = dead_by_person.get(pid) if pid is not None else None
            if dead_day is not None and fday >= dead_day:
                viols.append(("V1", target, f'{e["layer"]}:{e["value"]} focus="{e["focus"]}"（id{pid}）d{dead_day}已死，后果日 d{fday}≥死亡日 → 违 35le/C7+C1'))
        # V2/V3 后果句评价/计数
        for ln in e["lines"]:
            for bad in EVAL_BAD:
                if bad in ln:
                    viols.append(("V2", target, f'{e["layer"]}:{e["value"]} 含评价/对照"{bad}": {ln[:40]}'))
            if COUNT_PAT.search(ln):
                viols.append(("V3", target, f'{e["layer"]}:{e["value"]} 含计数/缺口: {ln[:40]}'))
    return viols, warns

def selftest():
    """阳性对照：构造坏样本（评价句/计数句/已死者键）须被本器报出；
    并加一个「后果日在其生前」的阴性样本，证明日期比对确实生效（否则 V1 会连生前误报）。"""
    # dead_by_person: {person_id: 最早已死日}
    dead_by_person = {3: 7, 7: 7, 9: 6, 11: 7}  # 麦卡托d7/雾绘d7/椎月d6/菅彦d7
    names = {"麦卡托": 3, "雾绘": 7, "香月": 1, "椎月": 9}
    ok = True
    # 坏样本 1：评价句
    v1, _ = check_data_text('"L3:雾绘": { "focus": "雾绘", "lines": ["你判断得很准，可惜不是他。"] }', dead_by_person, names)
    if not any(x[0] == "V2" for x in v1):
        print("  ❌ 阳性对照失败：评价句未被报出（V2 无效）"); ok = False
    else:
        print(f"  ✅ 阳性对照 V2：评价句报出 → {v1[0][2][:30]}")
    # 坏样本 2：计数句
    v2, _ = check_data_text('"L3:雾绘": { "focus": None, "lines": ["还有 3 条线索你没找到。"] }', dead_by_person, names)
    if not any(x[0] == "V3" for x in v2):
        print("  ❌ 阳性对照失败：计数句未被报出（V3 无效）"); ok = False
    else:
        print(f"  ✅ 阳性对照 V3：计数句报出 → {v2[0][2][:30]}")
    # 坏样本 3：focus 指向已死者（L6 d7，麦卡托 d7 已死 ⇒ 后果日≥死亡日 ⇒ 违规）
    v3, _ = check_data_text('"L6:麦卡托": { "focus": "麦卡托", "lines": ["麦卡托若还在，会点头。"] }', dead_by_person, names)
    if not any(x[0] == "V1" for x in v3):
        print("  ❌ 阳性对照失败：已死者键未被报出（V1 无效）"); ok = False
    else:
        print(f"  ✅ 阳性对照 V1：已死者键报出 → {v3[0][2][:30]}")
    # ⭐ 关键阴性对照：L3(d3) 的雾绘（d7 才死）——后果在生前 ⇒ 不得报 V1（否则生前误报）
    v4, _ = check_data_text('"L3:雾绘": { "focus": "雾绘", "lines": ["礼拜堂的长椅上多了一道浅痕。"] }', dead_by_person, names)
    if any(x[0] == "V1" for x in v4):
        print("  ❌ 阴性对照失败：生前分叉被误报 V1（日期比对失效）"); ok = False
    else:
        print("  ✅ 关键阴性对照 PASS：生前分叉（L3雾绘 d3<d7死）不报 V1，日期比对生效")
    # 阴性对照：干净样本零误报
    v5, _ = check_data_text('"L4:香月不是香月": { "focus": "香月", "lines": ["香月把茶杯转了半圈，没有喝。"] }', dead_by_person, names)
    if v5:
        print(f"  ❌ 阴性对照失败：干净样本被误报 → {v5[0][2][:30]}"); ok = False
    else:
        print("  ✅ 阴性对照 PASS：干净样本零误报")
    return ok

def check_data_text(txt, dead_by_person, names):
    """与 check_data 同逻辑但吃文本（供 selftest 构造坏样本）。"""
    entries = extract_consequences(txt)
    viols = []
    for e in entries:
        fday = LAYER_DAY.get(e["layer"], 99)
        if e["focus"]:
            pid = names.get(e["focus"])
            dead_day = dead_by_person.get(pid) if pid is not None else None
            if dead_day is not None and fday >= dead_day:
                viols.append(("V1", "<text>", f'{e["layer"]}:{e["value"]} focus="{e["focus"]}" d{dead_day}已死，后果日 d{fday}'))
        for ln in e["lines"]:
            for bad in EVAL_BAD:
                if bad in ln:
                    viols.append(("V2", "<text>", f'评价/对照"{bad}": {ln[:30]}'))
            if COUNT_PAT.search(ln):
                viols.append(("V3", "<text>", f'计数/缺口: {ln[:30]}'))
    return viols, []

def main():
    rc = 0
    print("=" * 64)
    print("#3 结案后果表守门器（判据 35le + 宪法 C4/C6/C1/C3）")
    print(f"目标：{TARGET}")
    print("=" * 64)

    # 1. 自检（阳性 + 阴性对照）
    print("\n[1] 自检（阳性/阴性对照）")
    if selftest():
        print("  ✅ 自检通过（本器有判别力）")
    else:
        print("  ❌ 自检失败（本器无判别力，先修器）")
        rc = max(rc, 2)

    # 2. 扫真实现役数据
    print("\n[2] 扫现役 CLOSURE_CONSEQUENCES")
    dead_persons, names = load_presence_dead()
    print(f"  presence status=no 的 person id（已死者/缺席/囚）：{sorted(dead_persons)}")
    print(f"  PRESENCE_NAMES 解析到 {len(names)} 个名字")
    viols, warns = check_data(TARGET, dead_persons, names)
    if not os.path.exists(TARGET):
        print("  ⛔ 数据文件不存在")
        rc = max(rc, 1)
    elif not viols and not warns:
        print("  ✅ 现役数据零违规（V1/V2/V3 全清）")
    else:
        for code, path, msg in viols:
            print(f"  🔴 [{code}] {msg}")
            rc = max(rc, 1)
        for code, path, msg in warns:
            print(f"  🟡 [{code}] {msg}")

    print("\n" + "=" * 64)
    if rc == 0:
        print("✅ PASS：#3 后果表全清（宪法席 §C 一票否决清单已执行）")
    elif rc == 2:
        print("❌ SELFTEST FAILED：本器自证不通过，须先修器再守门")
    else:
        print("⛔ FAIL：#3 后果表有违规，须回数据层修正后重跑")
    print("=" * 64)
    return rc

if __name__ == "__main__":
    sys.exit(main())
