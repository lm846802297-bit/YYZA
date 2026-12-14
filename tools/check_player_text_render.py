#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_player_text_render.py —— 卡面上屏后「残句/研发记号」筛查器（2026-12-14 新增）

【为什么需要它】
`hs_player_text` / `hs_player_title` 只在**显示层**清洗卡库文案（数据层保留研发分类）。
清洗规则一改就可能漏：2026-12-14 实测就漏过 `未裁定`、`标注待定（下一批查证）`、
`（的全部证据…）`、`——的「最大受益者」`、`k = 2 甲类` 等——它们**只有上屏后才看得见**。

本器不复刻清洗逻辑，而是把 `hypothesis_system.rpy` 里的两个函数**原样取出来执行**
（去缩进后 exec），再对 396 张卡的 title / summary / rebuttals 逐条「模拟上屏」，
最后按可疑模式扫残句。清洗规则改了，本器自动跟着变（单一事实源）。

【判据】
  PT-1 括号/破折号残句：`（` 紧跟 `的`、`——` 紧跟 `的`、空括号。
  PT-2 裸露编号：`[A-Z]{1,3}\\d{2,}`（卡号/Flag）、`L\\d{2,}`（原作行号）、`DayN`、`§N`、`MOT-`。
  PT-3 研发口径：上游 / 判据 / 实装 / 投放 / 待补 / 待核 / 待审计。
  PT-4 英文占位：apparatus / pending / TODO / TBD。
  PT-5 数学/变量记号：`k =`、`≥`、`≤`、`⇔`。
  PT-6 标点病：行首标点、连续标点。
  PT-7 结构残：括号不配对（`（` 数 ≠ `）` 数）、句末悬空（以「，」「：」「、」收尾）。

退出码：0=零候选｜1=有候选（人工复核）｜2=扫描面异常（函数取不到/卡数<350）。

【阳性对照】tools/ctrl_player_text_render.py —— 注入一条残句必红、还原后必绿。
"""
import io
import os
import re
import sys
import textwrap
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SYSTEM = Path(os.environ.get("PTR_SYSTEM") or (ROOT / "YYZA" / "game" / "systems" / "hypothesis_system.rpy"))
CARDS = Path(os.environ.get("PTR_CARDS") or (ROOT / "YYZA" / "game" / "data" / "solution_cards.rpy"))

MIN_CARDS = 350

PATTERNS = [
    (r"（\s*的", "括号残句"),
    (r"(——|—)\s*的", "破折号残句"),
    (r"（）", "空括号"),
    (r"[A-Z]{1,3}\d{2,}", "裸露编号"),
    (r"L\d{2,}", "原作行号"),
    (r"Day\s*\d", "DayN"),
    (r"§\s*\d", "节号"),
    (r"MOT-?\d|RF-?\d", "内部代号"),
    (r"上游|判据|实装|投放|待补|待核|待审计", "研发口径"),
    (r"apparatus|pending|TODO|TBD", "英文占位"),
    (r"\bk\s*=", "变量记号"),
    (r"[≥≤⇔]", "数学记号"),
    (r"^[。，、；]", "行首标点"),
    (r"[，。、；]{2,}", "重复标点"),
]
COMPILED = [(re.compile(p), name) for p, name in PATTERNS]


def _extract_func(src, name):
    start = src.find("    def %s(" % name)
    if start < 0:
        return None
    nxt = src.find("\n    def ", start + 5)
    chunk = src[start:nxt] if nxt > 0 else src[start:]
    return textwrap.dedent(chunk)


def _load_funcs():
    if not SYSTEM.exists():
        return None
    src = SYSTEM.read_text(encoding="utf-8")
    parts = {}
    for name in ("hs_player_text", "hs_player_title"):
        code = _extract_func(src, name)
        if not code:
            return None
        parts[name] = code
    ns = {"re": re}
    for name in ("hs_player_text", "hs_player_title"):
        try:
            exec(compile(parts[name], "<%s>" % name, "exec"), ns)
        except Exception as exc:  # noqa: BLE001 - 解析失败必须判红，⛔ 不给跳过留后门
            print("⛔ 函数抽取/编译失败 %s: %r" % (name, exc))
            return None
    return ns


def _iter_cards(text):
    starts = [(m.start(), m.group(1)) for m in re.finditer(r'"([A-Z0-9]+-[A-Z0-9]+)": dict\(case=', text)]
    for i, (pos, sid) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else len(text)
        yield sid, text[pos:end]


def _get(seg, key):
    m = re.search(key + r'="((?:[^"\\]|\\.)*)"', seg)
    return m.group(1).replace('\\"', '"') if m else ""


def _get_list(seg, key):
    m = re.search(key + r'=\[(.*?)\]', seg, re.S)
    if not m:
        return []
    return [x.replace('\\"', '"') for x in re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))]


def main():
    ns = _load_funcs()
    if ns is None:
        print("⛔ 扫描面异常：取不到 hs_player_text / hs_player_title（%s）" % SYSTEM)
        return 2
    player_text = ns["hs_player_text"]
    player_title = ns["hs_player_title"]

    if not CARDS.exists():
        print("⛔ 扫描面异常：卡库不存在 %s" % CARDS)
        return 2
    text = CARDS.read_text(encoding="utf-8")
    cards = list(_iter_cards(text))
    if len(cards) < MIN_CARDS:
        print("⛔ 扫描面异常：只解析到 %d 张卡（下限 %d）" % (len(cards), MIN_CARDS))
        return 2

    candidates = []
    hidden = 0
    for sid, seg in cards:
        # 与 hs_visible 同口径：⛔／pending／not_implemented 的卡玩家永远看不到，
        # 它们身上的研发占位不算候选（判据同源，⛔ 另立一套可见性）。
        _status = _get(seg, "status")
        if "⛔" in _status or "pending" in _status or "not_implemented" in _status:
            hidden += 1
            continue
        fields = [("title", player_title(_get(seg, "title"))),
                  ("summary", player_text(_get(seg, "summary")))]
        for i, rb in enumerate(_get_list(seg, "rebuttals"), 1):
            fields.append(("rebuttal%d" % i, player_text(rb)))
        for field, out in fields:
            if not out:
                continue
            if out.count("（") != out.count("）"):
                candidates.append((sid, field, "括号不配对", out[:110]))
                continue
            if out.rstrip()[-1:] in ("，", "：", "、", "；"):
                candidates.append((sid, field, "句末悬空", out[:110]))
                continue
            for rx, label in COMPILED:
                if rx.search(out):
                    candidates.append((sid, field, label, out[:110]))
                    break

    print("=" * 78)
    print("check_player_text_render —— 卡面上屏后残句/研发记号")
    print("扫描面: %s ｜ 卡数 %d（可见 %d／隐藏 %d）｜ 函数抽取 OK"
          % (CARDS, len(cards), len(cards) - hidden, hidden))
    print("=" * 78)
    if not candidates:
        print("✅ 零候选：title/summary/rebuttals 上屏后无残句、无研发记号")
        return 0

    print("🔍 候选 %d 条（人工复核；⛔ 不等于已确认缺陷）:" % len(candidates))
    for sid, field, label, snippet in candidates[:25]:
        print("   [%s] %s · %s ｜ %s" % (label, sid, field, snippet))
    if len(candidates) > 25:
        print("   … 其余 %d 条略（--all 可打印全部）" % (len(candidates) - 25))
    if "--all" in sys.argv:
        for sid, field, label, snippet in candidates[25:]:
            print("   [%s] %s · %s ｜ %s" % (label, sid, field, snippet))
    return 1


if __name__ == "__main__":
    sys.exit(main())