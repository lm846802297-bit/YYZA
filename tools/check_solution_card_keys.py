#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解答卡字段键一致性门禁（判据 35ek/35fh/35ko：隐性红下沉为廉价门禁）。

背景（2026-10-16 实证）：
    `YYZA/game/systems/hypothesis_system.rpy` 里 `hs_case_graph()` / `hs_mirror_get()`
    写的是 `_card.get("family", "")`，而生成器 `tools/gen_solution_cards_rpy.py`
    产出的是 `fam=`（`solution_cards.rpy`：`family` 0 次 / `fam=` 399 次）
    ⇒ `_fam` 恒空 ⇒ ① family 型连边永不产生 ② 镜像同族排序退化为字典序。
    同文件 `hs_conflict_pairs()` / `hs_combo_analyze()` 用的是正确的 `fam`
    ⇒ 双写法并存（典型双事实源）。

本器做什么：
    扫 `hypothesis_system.rpy` 里对**解答卡对象**的 `.get("KEY"` 调用，
    逐个核对 `YYZA/game/data/solution_cards.rpy` 里是否真的产出了 `KEY=`。
    ⇒ 任何「读一个生成器不写的键」都会当场红灯（⛔ 不再靠人工审计发现）。

阈值**运行时**从生成器/产物解析（⛔ 不双写）：
    卡片对象变量名集合、合法键集合 全部来自当前磁盘内容。

退出码：0＝全绿；N＝不一致的键数（门禁口径）。
"""
import io
import os
import re
import sys

# 🔴 35hk：非 GBK 字符（⇒ ⛔）在 GBK 管道下会 UnicodeEncodeError ⇒ 假红
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYS_REL = os.path.join("YYZA", "game", "systems", "hypothesis_system.rpy")
CARDS_REL = os.path.join("YYZA", "game", "data", "solution_cards.rpy")

# 卡片对象变量名（读 SOLUTION_CARDS 里单卡 dict 时常用的名字）
CARD_VARS = ("_card", "_card2", "_c", "_c2", "_cd", "card", "c")

GET_RE = re.compile(r"\b(" + "|".join(CARD_VARS) + r")\s*\.\s*get\(\s*[\"']([A-Za-z_]\w*)[\"']")
KEYDEF_RE = re.compile(r"\b([A-Za-z_]\w*)\s*=")


def _read(rel):
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return None
    return io.open(p, encoding="utf-8").read()


def collect_card_keys(sys_text):
    """从 hypothesis_system.rpy 收集「对卡片对象的 .get 键」，返回 {key: [行号]}。"""
    out = {}
    for i, line in enumerate(sys_text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        for m in GET_RE.finditer(line):
            out.setdefault(m.group(2), []).append(i)
    return out


def collect_produced_keys(cards_text):
    """从生成的 solution_cards.rpy 解析实际产出的字段名。

    只看卡片 dict 内部：形如 `"U1-A1": dict(case=…, fam=…, …)`。
    ⛔ 不扫 HEADER 注释块（注释里可能提到字段名）。
    """
    keys = set()
    for line in cards_text.splitlines():
        s = line.strip()
        if s.startswith("#"):
            continue
        # 只取含 dict( 的行（卡片定义行）
        if "dict(" not in s:
            continue
        # ⛔ 先剥字符串字面量再扫键名：否则卡面文案里的 "k = 2 甲类" 会被当字段名（误报面）
        body = re.sub(r'"(?:[^"\\]|\\.)*"', '""', s)
        for m in KEYDEF_RE.finditer(body):
            keys.add(m.group(1))
    return keys


def main():
    sys_text = _read(SYS_REL)
    cards_text = _read(CARDS_REL)
    if sys_text is None or cards_text is None:
        print("❌ 目标文件缺失：%s / %s" % (SYS_REL, CARDS_REL))
        return 2

    used = collect_card_keys(sys_text)
    produced = collect_produced_keys(cards_text)
    if not used:
        print("❌ 未收集到任何卡片键 —— ⛔ 这不是合规，是没查到")
        return 2
    if not produced:
        print("❌ 未解析出任何产出字段 —— ⛔ 这不是合规，是没查到")
        return 2

    bad = []
    for k in sorted(used):
        if k not in produced:
            bad.append((k, used[k]))

    print("=" * 70)
    print("解答卡字段键一致性（check_solution_card_keys）")
    print("=" * 70)
    print("消费侧: %s" % SYS_REL)
    print("产出侧: %s" % CARDS_REL)
    print("消费侧读到的卡片键: %d 个 ⇒ %s" % (len(used), ", ".join(sorted(used))))
    print("产出侧实际字段:     %d 个 ⇒ %s" % (len(produced), ", ".join(sorted(produced))))
    print("-" * 70)
    if bad:
        for k, lines in bad:
            print("❌ 读的键 `%s` 生成器不产出（消费侧行 %s）" % (k, ", ".join(str(x) for x in lines[:6])))
        print("-" * 70)
        print("❌ 不一致 %d 处 —— 典型＝`family`/`fam` 双写法（键读错 ⇒ 该逻辑恒空）" % len(bad))
        return len(bad)

    print("✅ 全部 %d 个键均有产出，无 `family`/`fam` 类双写法" % len(used))
    return 0


if __name__ == "__main__":
    sys.exit(main())
