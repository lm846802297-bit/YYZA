#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_coverage.py -- generate data/coverage_matrix.rpy from truth bible 21.x

Hard-coded data source: truth bible 21.2 / 21.3 / 21.4 / 21.6 / 21.7
Output: YYZA/game/data/coverage_matrix.rpy

⚠️ 2026-10-10 同步纪律（本脚本曾与输出**脱节**）：
  本脚本的 `CANDIDATES` / `DEPTHS` / `TYPES` 是**硬编码**的，
  必须与《真相圣经》**§21.2 / §21.3 / §21.5** 保持一致：
    · §21.2 候选覆盖表 9 条（L5 64% ／ L5＋P10 「待核」71% ／ **L5＋P4 93%** ／
      **L5＋P4＋P10「待核」不计入正式覆盖率** ／ L4 36% ／ L3 29% ／ P3 36% ／ P1 64% ／ Q5-a 不适用）
    · §21.3 核心发现：**没有全能解**（唯一正式确认组合 = L5＋P4 = 93%）
    · §21.5 推荐主线 = **L5＋P4**（⛔ 不是 L5＋P4＋P10）
  🔴 历史教训：本脚本曾停留在旧结论「L5＋P4＋P10 = 100% 全能解」，
     而 `coverage_matrix.rpy` 已按圣经更正 ⇒ 重跑本脚本会**静默回退**较新数据。
  ✅ 现在已同步（`python tools/gen_coverage.py` 二次跑 **exit=0 且 diff=0**），
     并有**保险栓**：输出与已存在文件不一致时**拒绝写入**（exit=2），需 `--force` 才覆盖。
  ⭐ 改圣经 §21 后，**必须同步本脚本**，否则保险栓会挡住（这是**有意的**保护）。
"""
from pathlib import Path
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径
import sys

import wb_io  # 同目录（sys.path[0]＝tools/）：行尾自适应的安全写盘（判据 35we）

# Windows 控制台默认 GBK ⇒ 打印 ⛔ 等符号会 UnicodeEncodeError 崩溃
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).parent.parent
OUTPUT = ROOT / "YYZA" / "game" / "data" / "coverage_matrix.rpy"

# ── 21.2 candidate coverage table ──
# key: candidate id
# fields: name, units (list of 7 statuses: ok/warn/no/na), coverage (float 0-1), gap (description)
CANDIDATES = [
    {
        "id": "L5",
        "name": "L5 Kigetsu solo",
        "units": ["no", "ok", "ok", "warn", "ok", "ok", "no"],
        "coverage": 0.64,
        "score": "4.5/7",
        "gap": "U-1 (absent in Kyoto) / U-7 (cafe alibi)",
    },
    {
        "id": "L5P10",
        "name": "L5 + P10 apparatus（待核）",
        "units": ["no", "ok", "ok", "warn", "ok", "ok", "ok"],
        "coverage": None,
        "score": "待核",
        "gap": "P10 尚未核实，不计入当前覆盖率",
        "pending": True,
    },
    {
        "id": "L5P4",
        "name": "L5 + P4 segment（当前最高已确认）",
        "units": ["ok", "ok", "ok", "ok", "ok", "ok", "warn"],
        "coverage": 0.93,
        "score": "6.5/7",
        "gap": "U-7 needs apparatus or accomplice; P10 remains pending",
        "recommended": True,
    },
    {
        "id": "L5P4P10",
        "name": "L5 + P4 + P10（待核）",
        "units": ["ok", "ok", "ok", "ok", "ok", "ok", "ok"],
        "coverage": None,
        "score": "待核",
        "gap": "P10 尚未核实，不计入当前覆盖率",
        "pending": True,
    },
    {
        "id": "L4",
        "name": "L4 Kuroda (90 y/o)",
        "units": ["warn", "warn", "warn", "ok", "no", "warn", "no"],
        "coverage": 0.36,
        "score": "2.5/7",
        "gap": "comprehensive failure on capability items",
    },
    {
        "id": "L3",
        "name": "L3 Kirie",
        "units": ["no", "no", "no", "no", "ok", "warn", "ok"],
        "coverage": 0.29,
        "score": "2/7",
        "gap": "nearly comprehensive failure",
        "note": "U-7 is self-decapitation",
    },
    {
        "id": "P3",
        "name": "P3 Shiizuki",
        "units": ["no", "no", "no", "ok", "no", "ok", "warn"],
        "coverage": 0.36,
        "score": "2.5/7",
        "gap": "D-23 recalculation (warn -> no)",
        "note": "persuasiveness derives from identity/motive evidence, not feasibility",
    },
    {
        "id": "P1",
        "name": "P1 twins collusion",
        "units": ["no", "ok", "ok", "warn", "ok", "ok", "no"],
        "coverage": 0.64,
        "score": "4.5/7",
        "gap": "same gap as L5",
    },
    {
        "id": "Q5a",
        "name": "Q5-a identity slot replacement",
        "units": ["na", "na", "na", "ok", "na", "ok", "na"],
        "coverage": None,  # mechanism layer, N/A
        "score": "N/A",
        "gap": "mechanism layer, does not count toward coverage rate",
        "mechanism": True,
    },
]

# ── 21.6 player depth table ──
DEPTHS = [
    {"layer": "L1", "solution": "Tasujimaro (performance theory)", "coverage": 0.14, "score": "1/7", "estimate": True},
    {"layer": "L2", "solution": "Kisotsu", "coverage": 0.21, "score": "1.5/7", "estimate": True},
    {"layer": "L3", "solution": "Kirie", "coverage": 0.29, "score": "2/7"},
    {"layer": "L4", "solution": "Kuroda (official answer)", "coverage": 0.36, "score": "2.5/7"},
    {"layer": "L5", "solution": "Kigetsu", "coverage": 0.64, "score": "4.5/7"},
    {"layer": "L5P4", "solution": "segment coverage（P10待核）", "coverage": 0.93, "score": "6.5/7"},
]

# ── 21.7 layer gate thresholds ──
GATES = [
    {"layer": "L4", "threshold": 0.36, "flag_ratio": "approx 1/3 of H/R"},
    {"layer": "L5", "threshold": 0.64, "flag_ratio": "approx 2/3 + U series"},
    {"layer": "L5_FULL", "threshold": 1.00, "flag_ratio": "all H/R/U"},
]

# ── 21.4 three global solution types ──
TYPES = [
    {
        "id": "A",
        "name": "single coverage",
        "desc": "a single attribution covers all units",
        "verdict": "does not hold in this work (max single = 64%)",
    },
    {
        "id": "B",
        "name": "segment coverage",
        "desc": "L5 + P4 current confirmed coverage; U-7 apparatus or accomplice remains pending",
        "verdict": "P10 pending; not a current implementation recommendation",
        "recommended": False,
    },
    {
        "id": "C",
        "name": "relay coverage",
        "desc": "Q5-a as mechanism layer (identity slot replaceable, executable by anyone)",
        "verdict": "compatible with B (stackable, non-exclusive)",
    },
]


def main():
    # 🔴 判据 36as：⛔ 未知参数不得静默落进「裸跑＝写盘」分支
    guard(("--force",))
    print("Generating coverage_matrix.rpy...")
    lines = []
    lines.append("# ============================================================================")
    lines.append("# data/coverage_matrix.rpy -- File 21 Comprehensive Phase: Coverage Data Layer")
    lines.append("# ============================================================================")
    lines.append("# Positioning: Truth Bible 6.7 File 21 'Comprehensive Phase' runtime interface")
    lines.append("#   - 21.2 Per-candidate coverage check (9 candidates)")
    lines.append("#   - 21.4 Three global solution types (A single / B segment / C relay)")
    lines.append("#   - 21.6 Player depth and coverage")
    lines.append("#   - 21.7 Layer gate thresholds")
    lines.append("# Data source: tools/gen_coverage.py, extracted from truth bible (do not hand-edit)")
    lines.append("# ============================================================================")
    lines.append("")
    lines.append("init -1 python:")
    lines.append("")
    lines.append("    # -- 21.2 per-candidate coverage table --")
    lines.append("    # units: [U-1..U-7] status codes: ok/warn/no/na")
    lines.append("    COVERAGE_CANDIDATES = {")
    for c in CANDIDATES:
        lines.append("        %r: {" % c["id"])
        lines.append("            'name': %r," % c["name"])
        lines.append("            'units': [%s]," % ", ".join(repr(s) for s in c["units"]))
        cov = "None" if c["coverage"] is None else repr(c["coverage"])
        lines.append("            'coverage': %s," % cov)
        lines.append("            'score': %r," % c["score"])
        lines.append("            'gap': %r," % c["gap"])
        if c.get("recommended"):
            lines.append("            'recommended': True,")
        if c.get("pending"):
            lines.append("            'pending': True,")
        if c.get("mechanism"):
            lines.append("            'mechanism': True,")
        if c.get("note"):
            lines.append("            'note': %r," % c["note"])
        lines.append("        },")
    lines.append("    }")
    lines.append("")

    lines.append("    # -- 21.6 player depth table --")
    lines.append("    DEPTH_TABLE = [")
    for d in DEPTHS:
        est = ", 'estimate': True" if d.get("estimate") else ""
        lines.append("        {'layer': %r, 'solution': %r, 'coverage': %s, 'score': %r%s},"
                     % (d["layer"], d["solution"], repr(d["coverage"]), d["score"], est))
    lines.append("    ]")
    lines.append("")

    lines.append("    # -- 21.7 layer gate thresholds --")
    lines.append("    LAYER_GATES = [")
    for g in GATES:
        lines.append("        {'layer': %r, 'threshold': %s, 'flag_ratio': %r},"
                     % (g["layer"], repr(g["threshold"]), g["flag_ratio"]))
    lines.append("    ]")
    lines.append("")

    lines.append("    # -- 21.4 three global solution types --")
    lines.append("    GLOBAL_TYPES = {")
    for t in TYPES:
        lines.append("        %r: {" % t["id"])
        lines.append("            'name': %r," % t["name"])
        lines.append("            'desc': %r," % t["desc"])
        lines.append("            'verdict': %r," % t["verdict"])
        if "recommended" in t:
            lines.append("            'recommended': %s," % ("True" if t["recommended"] else "False"))
        lines.append("        },")
    lines.append("    }")
    lines.append("")

    # interfaces
    lines.append("    # -- query interfaces --")
    lines.append("")
    lines.append("    def coverage_candidate(cid):")
    lines.append("        \"\"\"Return candidate's coverage data.\"\"\"")
    lines.append("        c = COVERAGE_CANDIDATES.get(cid)")
    lines.append("        return dict(c) if c else None")
    lines.append("")
    lines.append("    def coverage_all():")
    lines.append("        \"\"\"Return the full candidate coverage table.\"\"\"")
    lines.append("        return {k: dict(v) for k, v in COVERAGE_CANDIDATES.items()}")
    lines.append("")
    lines.append("    def coverage_recommended():")
    lines.append("        \"\"\"Return the highest currently confirmed coverage candidate.\"\"\"")
    lines.append("        return dict(COVERAGE_CANDIDATES['L5P4'])")
    lines.append("")
    lines.append("    def coverage_depth(layer):")
    lines.append("        \"\"\"Return a row of the depth table by layer id.\"\"\"")
    lines.append("        for d in DEPTH_TABLE:")
    lines.append("            if d['layer'] == layer:")
    lines.append("                return dict(d)")
    lines.append("        return None")
    lines.append("")
    lines.append("    def coverage_gate(layer):")
    lines.append("        \"\"\"Return the layer-gate threshold for the layer.\"\"\"")
    lines.append("        for g in LAYER_GATES:")
    lines.append("            if g['layer'] == layer:")
    lines.append("                return dict(g)")
    lines.append("        return None")
    lines.append("")
    lines.append("    def coverage_stats():")
    lines.append("        \"\"\"Summary statistics: 9 candidates, 3 types, 6 depths.\"\"\"")
    lines.append("        return {")
    lines.append("            'candidates': len(COVERAGE_CANDIDATES),")
    lines.append("            'types': len(GLOBAL_TYPES),")
    lines.append("            'depths': len(DEPTH_TABLE),")
    lines.append("            'recommended': 'L5P4',")
    lines.append("        }")
    lines.append("")
    lines.append("    def coverage_kg_context(player_text, player_layer=None):")
    lines.append("        \"\"\"AI knowledge injection: coverage structure.\"\"\"")
    lines.append("        asks_about_coverage = any(k in (player_text or \"\")")
    lines.append("                                  for k in ['覆盖率', '掌握多少', '真相比例', '还差', '层门', '阈值'])")
    lines.append("        # Match the notebook's truth-reveal gate. The coverage page is hidden")
    lines.append("        # until max_layer_ever >= 5, so AI context must not reveal it earlier.")
    lines.append("        if not asks_about_coverage or getattr(persistent, \"max_layer_ever\", 0) < 5:")
    lines.append("            return ''")
    lines.append("        hits = []")
    lines.append("        hits.append('【覆盖率结构知识】没有全能解：当前已确认的单一解最高 64%；L4 官方答案仅 36%；L5+P4 可覆盖 93%，U-7 的装置/协助者部分仍待核。')")
    lines.append("        if player_layer:")
    lines.append("            d = coverage_depth(player_layer)")
    lines.append("            if d:")
    lines.append("                _score = d['score']")
    lines.append("                _sol = d['solution']")
    lines.append("                _est = '（估算值）' if d.get('estimate') else ''")
    lines.append("                hits.append('你当前层 %s（覆盖 %s %s%s），解答：%s' % (d['layer'], _score, d['coverage'], _est, _sol))")
    lines.append("        return '；'.join(hits) if hits else ''")

    content = "\n".join(lines)

    # ── 🔴 2026-10-10 保险栓：防「重跑回退较新数据」──────────────────────────
    # 背景：本脚本的数据是**硬编码**的（见文件头），但已提交的
    #   `data/coverage_matrix.rpy` **比它新**（含「待核」／`pending: True`／
    #   `recommended: True|False`／「P10 pending; not a current implementation
    #   recommendation」等）⇒ ⚠️ 直接写入会**静默销毁**这些较新数据
    #   （实测 diff：20 insertions / 22 deletions）。
    # ⇒ 现在**默认拒绝覆盖**：先与已存在文件比对，差异则报错退出（exit=2）。
    #   ✅ 确认要覆盖时显式传 `--force`。
    if OUTPUT.exists() and "--force" not in sys.argv:
        _old = OUTPUT.read_text(encoding="utf-8")
        if _old != content:
            import difflib
            _d = list(difflib.unified_diff(_old.splitlines(), content.splitlines(),
                                           "已提交(旧)", "本次生成(新)", lineterm="", n=0))
            print("=" * 70)
            print("⛔ 拒绝覆盖：生成结果与已存在文件**不一致**")
            print("=" * 70)
            print(f"  已存在：{OUTPUT}")
            print(f"  差异行数：{sum(1 for x in _d if x.startswith(('+', '-')) and not x.startswith(('+++', '---')))}")
            for x in _d[:24]:
                print("   " + x[:100])
            print()
            print("⚠️ 已提交文件可能比本脚本的**硬编码数据更新**（照头注重跑会回退数据）。")
            print("   请先核对：ⓐ 更新本脚本的数据，还是 ⓑ 确认以脚本为准。")
            print("   确认要覆盖 ⇒ 加 `--force` 重跑。")
            return 2

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    # 🔴 判据 35we：⛔ 用 write_text 默认行尾（Windows ⇒ CRLF）；行尾自适应写盘
    wb_io.write_auto(str(OUTPUT), content, backup_tag="gencov")
    print("Lines: %d" % len(lines))
    print("Done: %s" % OUTPUT)


if __name__ == "__main__":
    sys.exit(main())
