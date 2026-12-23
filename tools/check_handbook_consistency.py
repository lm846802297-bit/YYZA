#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_handbook_consistency.py —— 手帐三张表的引用完整性（成就／drive／门控）

为什么这是真 bug 类（lint 不报、玩家看不出、零报错）：
  · 成就 id 拼错            ⇒ 该成就永远不解锁，通知永不出现；
  · 卡的 drive 引用从不发放的线索 ⇒ 该卡永远到不了 full，永远驳不倒／证实不了；
  · HS_CASE_ARRIVAL／HS_CARD_GATE 里卡号或线索号拼错 ⇒ 卡要么永久隐藏（内容白写），
    要么在本案开始前就进手帐（剧透）。

核：
  A 成就：ACHIEVEMENTS 定义 ↔ unlock_achievement("id") 调用点（跳过 `_` 探针与 tests*）
  B drive：每张可见卡的 drive 线索号，须在授予接口里至少出现一次
    （add_clue／add_clue_alias／add_flag／collected.append／nohu_gain／
      collect_investigation_clue 第二参／chapter_reflect 的 cid／nohu_sites 的 clue_id）
  C 门控表：HS_SUPPORT_ONLY／HS_CASE_ARRIVAL／HS_CARD_GATE／HS_ANSWER_CARDS／
    HS_LATE_MIN_LAYER 的卡号须存在于 SOLUTION_CARDS；门控表引用的线索号须存在于 clues.rpy

退出码：0=全部一致 ｜ 1=有候选（列明细） ｜ 2=解析失败（⛔ 不可信，别当零候选）
"""
import io
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

GRANT_PATTERNS = [
    r'\badd_clue\s*\(\s*"([A-Z]\d+)"',
    r'\badd_clue\s*\(\s*cid\s*=\s*"([A-Z]\d+)"',
    r'\badd_clue_alias\s*\(\s*"([A-Z]\d+)"',
    r'\badd_flag\s*\(\s*"([A-Z]\d+)"',
    r'\bcollected\s*\.\s*append\s*\(\s*"([A-Z]\d+)"',
    r'\bnohu_gain\s*\(\s*"([A-Z]\d+)"',
    r'\bcollect_investigation_clue\s*\(\s*"[^"]*"\s*,\s*"([A-Z]\d+)"',
    r'"cid"\s*:\s*"([A-Z]\d+)"',
    r'"clue_id"\s*:\s*"([A-Z]\d+)"',
]
RE_GRANT = [re.compile(p) for p in GRANT_PATTERNS]


def read(path):
    return io.open(path, encoding="utf-8", errors="replace").read()


def game_files():
    for dp, _, fs in os.walk(ROOT):
        for f in fs:
            if not f.endswith(".rpy"):
                continue
            if f.startswith("_") or f.startswith("tests") or f.startswith("testcases"):
                continue
            yield os.path.join(dp, f)


def parse_cards():
    src = read(os.path.join(ROOT, "data", "solution_cards.rpy"))
    cards = {}
    for line in src.splitlines():
        # QA215：卡号允许全角括号变体（如 P-P5（P5-b）），⛔ 只用 [A-Za-z0-9\-] 会静默漏掉它
        m = re.match(r'\s*"([^"]+)": dict\(', line)
        if not m:
            continue
        d = re.search(r'drive=\[([^\]]*)\]', line)
        st = re.search(r'status="([^"]*)"', line)
        cs = re.search(r'case="([^"]*)"', line)
        cards[m.group(1)] = (
            re.findall(r'"([A-Z]\d+)"', d.group(1)) if d else [],
            st.group(1) if st else "",
            cs.group(1) if cs else "",
        )
    return cards


def parse_achievements():
    src = read(os.path.join(ROOT, "systems", "achievement_system.rpy"))
    ids = re.findall(r'\{"id": "([a-z0-9_]+)"', src)
    calls = set()
    for p in game_files():
        for m in re.finditer(r'unlock_achievement\s*\(\s*"([a-z0-9_]+)"', read(p)):
            calls.add(m.group(1))
    return ids, calls


def parse_grants():
    grants = {}
    for p in game_files():
        txt = read(p)
        for rx in RE_GRANT:
            for m in rx.finditer(txt):
                grants.setdefault(m.group(1), set()).add(os.path.relpath(p, ROOT))
    # 组合产物（R14/R15/R16）由 attempt_combination() 揭示，无字面 add_clue；
    # 以 CLUE_COMBINATIONS 的键为授予点，避免把合法组合件误报为「无授予点」。
    comb = read(os.path.join(ROOT, "data", "clue_combinations.rpy"))
    for m in re.finditer(r'^\s*"([A-Z]\d+)"\s*:\s*\{', comb, re.M):
        grants.setdefault(m.group(1), set()).add("data/clue_combinations.rpy")
    return grants


def parse_clues():
    src = read(os.path.join(ROOT, "data", "clues.rpy"))
    return set(re.findall(r'^\s*"([A-Z]\d+)"\s*:', src, re.M))


def _block(src, name):
    m = re.search(name + r"\s*=\s*[\({](.*?)\n\s*[\)}]", src, re.S)
    return m.group(1) if m else ""


def parse_gates():
    src = read(os.path.join(ROOT, "systems", "hypothesis_system.rpy"))
    exempt = set(re.findall(r'"([^"]+)"', _block(src, "HS_SUPPORT_ONLY")))
    answers = set(re.findall(r'"([^"]+)"', _block(src, "HS_ANSWER_CARDS")))
    late = set(re.findall(r'"([^"]+)"\s*:', _block(src, "HS_LATE_MIN_LAYER")))
    arrival, gate = {}, {}
    for line in _block(src, "HS_CASE_ARRIVAL").splitlines():
        m = re.match(r'\s*"([^"]+)"\s*:\s*\(([^)]*)\)', line)
        if m:
            arrival[m.group(1)] = re.findall(r'"([A-Z]\d+)"', m.group(2))
    for line in _block(src, "HS_CARD_GATE").splitlines():
        m = re.match(r'\s*"([^"]+)"\s*:\s*\(([^)]*)\)', line)
        if m:
            gate[m.group(1)] = re.findall(r'"([A-Z]\d+)"', m.group(2))
    return exempt, answers, late, arrival, gate


def _status_hidden(status):
    """与 hs_visible 同口径（QA213/214）：只认 status 分类标记，备注里的 ⛔ 不算。"""
    st = str(status or "").lstrip()
    return (st.startswith("⛔") or "⛔不投放" in st or "⛔已回退" in st
            or "pending" in st or "not_implemented" in st)


def main():
    cards = parse_cards()
    ach_ids, ach_calls = parse_achievements()
    grants = parse_grants()
    clues = parse_clues()
    exempt, answers, late, arrival, gate = parse_gates()
    if len(cards) < 300 or len(clues) < 150 or len(ach_ids) < 10:
        print("rc=2 解析失败：cards=%d clues=%d achievements=%d" % (len(cards), len(clues), len(ach_ids)))
        return 2

    bad = []

    # A 成就
    for a in ach_ids:
        if a not in ach_calls:
            bad.append("[A] 成就 %s 无解锁点（永远解不开）" % a)
    for a in ach_calls:
        if a not in ach_ids:
            bad.append("[A] unlock_achievement(\"%s\") 未在 ACHIEVEMENTS 定义（静默空转）" % a)

    # B drive
    miss = {}
    for sid, (drive, st, _case) in cards.items():
        if _status_hidden(st):
            continue
        for cid in drive:
            if cid not in grants:
                miss.setdefault(cid, []).append(sid)
    for cid, sids in sorted(miss.items()):
        bad.append("[B] 线索 %s 全库无授予点，%d 张卡的 drive 永远到不了 full：%s"
                   % (cid, len(sids), "、".join(sids[:6])))

    # C 门控表
    for label, ids in (("HS_SUPPORT_ONLY", exempt), ("HS_ANSWER_CARDS", answers),
                       ("HS_LATE_MIN_LAYER", late)):
        for sid in ids:
            if sid not in cards:
                bad.append("[C] %s 里的 %s 在卡库不存在（拼错即静默失效）" % (label, sid))
    for label, table in (("HS_CARD_GATE", gate),):
        for sid, cids in table.items():
            if sid not in cards:
                bad.append("[C] %s 里的卡号 %s 在卡库不存在" % (label, sid))
            for cid in cids:
                if cid not in clues:
                    bad.append("[C] %s[%s] 引用的线索 %s 不在 clues.rpy" % (label, sid, cid))
    cases = {c for _, _, c in cards.values() if c}
    for case_id, cids in arrival.items():
        if case_id not in cases:
            bad.append("[C] HS_CASE_ARRIVAL 里的案件 %s 在卡库不存在" % case_id)
        for cid in cids:
            if cid not in clues:
                bad.append("[C] HS_CASE_ARRIVAL[%s] 引用的线索 %s 不在 clues.rpy" % (case_id, cid))

    print("扫描：卡 %d ｜ 线索 %d ｜ 成就 %d ｜ drive 线索授予点 %d"
          % (len(cards), len(clues), len(ach_ids), len(grants)))
    if bad:
        print("候选 %d 条：" % len(bad))
        for b in bad:
            print("  ·", b)
        return 1
    print("✅ 三表一致：成就解锁点齐、drive 线索全有授予点、门控表卡号与线索号全部存在")
    return 0


if __name__ == "__main__":
    sys.exit(main())