#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_sync_spec_doc_v13.py —— 形式化规范 md 同步本轮成果（v1.3）。

改三处（全部为「过期表述 → 实况」）：
  1. 头注「配套机读文件未落盘」→ JSON 已单向生成落盘（md→JSON，勿手改）
  2. 同步头注「当前工作区未见落盘」→ 同上更正
  3. 修订记录追加 v1.3 行（JSON 落盘＋verify 32 断言＋命名空间桥＋P0-1 卡库补齐）
⛔ 项目纪律：中文 md 禁 PowerShell；先 .bak → 临时文件 → os.replace。
"""
import difflib
import os
import shutil
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "脚本/真相圣经/真相圣经_形式化规范.md"

EDITS = [
    # ① 头注
    (
        "> **配套机读文件**：`truth_bible_ontology.json`（本体＋实例＋规则）、"
        "`truth_bible_engine.py`（可执行推理引擎）——⚠️ **二者未落盘**（实况见文末附录；"
        "JSON 落盘前**本 md 即事实源**）",
        "> **配套机读文件**：`truth_bible_ontology.json`（本体＋实例＋规则）、"
        "`truth_bible_engine.py`（可执行推理引擎）——✅ **JSON 已落盘**"
        "（2026-10-09 由 `tools/gen_truth_bible_json.py` **单向生成**，md→JSON，⛔ 勿手改 JSON）；"
        "`truth_bible_engine.py` 仍未见落盘。⚠️ 二者冲突时**以本 md 为准**（md 即事实源）",
    ),
    # ② 同步头注实况
    (
        "> - ⚠️ **配套机读文件实况**：`truth_bible_ontology.json` 与 `truth_bible_engine.py` "
        "**当前工作区未见落盘**（附录曾按已交付描述）。entities.solutions 须按 §3.5 总册重建；"
        "在 JSON 落盘前，**本 md 即解实例的唯一事实源**。",
        "> - ✅ **配套机读文件实况（2026-10-09 更新）**：`truth_bible_ontology.json` **已落盘**"
        "——由 `tools/gen_truth_bible_json.py` 从本 md **单向生成**（93 实例＝池A 30＋池B 63、"
        "rules 26、gates 5、proofs 67、池 C 键映射 8 行），生成器自校验计数，不一致即非零退出。"
        "`truth_bible_engine.py` 仍未见落盘。⭐ **本 md 仍是解实例的唯一事实源**"
        "（JSON 是派生视图，⛔ 永不手改）。",
    ),
    # ③ 修订记录追加 v1.3（锚定 v1.2 行尾再追加，⛔ 不截断原行）
    (
        "消费位（卡面「证」视图＋档案页内联）见接入设计 §3.4 B3 |",
        "消费位（卡面「证」视图＋档案页内联）见接入设计 §3.4 B3 |\n"
        "| **v1.3** | **2026-10-09** | **机读化 ＋ 机器可校验 ＋ 消费闭环**："
        "① **JSON 落盘**——`tools/gen_truth_bible_json.py` 单向生成 `truth_bible_ontology.json`"
        "（md→JSON，93 实例／rules 26／gates 5／proofs 67／池 C 8 行），⛔ 永不手改、md 为事实源；"
        "② **校验层实装**——`tools/verify_formal_spec.py` **32 断言全 PASS、零 WARN**"
        "（规范结构／proof 键与 kind 硬基线／proof↔§3.5 状态逐条互证／JSON↔md／游戏层门现值／"
        "A-6 丙型 drive=[]／A-9 槽位 1–7／A-23 P3 陷阱／A-25 P12 回退／A-26 命名空间）；"
        "③ 🔴 **命名空间桥（新发现缺陷已修）**——卡库键 `AP-A1` ↔ 本规范 `A-P-A1` 前缀不同，"
        "未修前卡面「证」视图对 **43 张 AP 卡全部静默失效**；加 `_ap_card_to_proof()` 并断言固化；"
        "④ **消费位①落成**——卡面「证」视图（`hypothesis_ui.rpy`）＋消费位②档案页数据侧就绪"
        "（`solution_proofs_without_card()`＝24 条无卡条目：L 系 4＋H 系 20）；"
        "⑤ 卡库 A 系列 22 张占位补齐＋drive 可达性硬校验（`_scan_reachable_flags.py` 发现 "
        "H54–H60／R29–R32 零写入点） |",
    ),
    # ④ 版本行
    (
        "> **版本**：**v1.2 · 2026-10-09**（v1.1 同日 ／ v1.0 · 2026-09-11）",
        "> **版本**：**v1.3 · 2026-10-09**（v1.2／v1.1 同日 ／ v1.0 · 2026-09-11）",
    ),
    # ⑤ 读者导航·程序行
    (
        "§9（公理汇总）→ §3.5（三池实例）→ JSON（**未落盘期以 md 为准**）",
        "§9（公理汇总）→ §3.5（三池实例）→ JSON（**已 md→JSON 单向生成**；冲突以 md 为准）",
    ),
    # ⑥ 附录实况行
    (
        "> ⚠️ **v1.1 实况**：JSON **未落盘**期间，第①步改为**读本文件 §3.5 解实例总册"
        "（md 即事实源）**；JSON 落盘后恢复原顺序。",
        "> ✅ **v1.3 实况（2026-10-09 更新）**：JSON **已落盘**"
        "（`gen_truth_bible_json.py` 从本 md 单向生成、生成器自校验计数）——"
        "第①步可直接读 JSON；但 **md 仍是唯一事实源**，重跑生成器即同步，⛔ 永不手改 JSON。",
    ),
]


def apply():
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    src = SPEC.read_text(encoding="utf-8")
    out = src
    n = 0
    for old, new in EDITS:
        if new is None:
            continue
        if old not in out:
            print(f"⚠ 未命中：{old[:42]}…")
            continue
        if out.count(old) != 1:
            print(f"⚠ 多处命中（{out.count(old)}）：{old[:42]}…")
            continue
        out = out.replace(old, new, 1)
        n += 1
    if out == src:
        print("⛔ 无改动")
        return 1
    # difflib 对账（项目纪律：大段改动必对账）
    diff = list(difflib.unified_diff(src.splitlines(), out.splitlines(),
                                     lineterm="", n=0))
    adds = sum(1 for d in diff if d.startswith("+") and not d.startswith("+++"))
    dels = sum(1 for d in diff if d.startswith("-") and not d.startswith("---"))
    print(f"命中 {n} 处 ｜ +{adds} 行 / -{dels} 行")
    if "--check" in sys.argv:
        for d in diff[:20]:
            print("  " + d[:150])
        return 0
    bak = SPEC.with_suffix(SPEC.suffix + ".bak_20261009_v13")
    shutil.copy2(SPEC, bak)
    tmp = SPEC.with_suffix(SPEC.suffix + ".tmp_v13")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(out)
    os.replace(tmp, SPEC)
    print(f"✅ 已写入（备份 {bak.name}）")
    return 0


if __name__ == "__main__":
    sys.exit(apply())
