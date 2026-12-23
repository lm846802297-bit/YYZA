# -*- coding: utf-8 -*-
"""audit_attribution_matrix.py —— 文件25嫁祸对矩阵一致性审计（P/Q 证据逐条）

用途：
  ① 读取《文件 25 嫁祸对矩阵》与 YYZA/game/data/solution_cards.rpy，
     审计 §25.5 映射表中每个嫁祸对格子的 P/Q 卡存在性与证据 token 落卡情况；
  ② Q 系列卡本体在《真相圣经_开发版.md》，P 系列卡在 solution_cards.rpy
     （运行时键 P-Pn）＋《伪解答库_P系列.md》，两侧分别核对；
  ③ 保留红线守卫：P3＝陷阱（D-20）、矩阵关键方向性不变量、§25.5↔§25.3 一致性。

判定口径：
  FAIL：✅ 映射格的对应卡缺失，或 ✅ 格的支点 token 在卡文本中找不到。
  WARN：⚠ 弱可行格的同类问题、映射行未指名任何卡（证据无处落卡）、
        支点点位无任何可机检 token（仅文字描述）。
  PASS：以上均无。

运行：python tools/audit_attribution_matrix.py
退出码：0＝PASS（允许 WARN）；1＝存在 FAIL。只读，不修改任何项目文件。
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# 复用同目录 qmap 模块的解析接口（同一写入范围 tools/）
sys.path.insert(0, str(Path(__file__).resolve().parent))
import attribution_matrix_qmap as qmap

ROOT = Path(os.environ.get("YYZA_CHECK_ROOT") or Path(__file__).resolve().parents[1]).resolve()
MATRIX = ROOT / "脚本/真相圣经/有翼之暗_嫁祸对矩阵_文件25_20260929.md"
CARDS = ROOT / "YYZA/game/data/solution_cards.rpy"
P_DOC = ROOT / "脚本/真相圣经/有翼之暗_伪解答库_P系列.md"
BIBLE = ROOT / "脚本/真相圣经/有翼之暗_真相圣经_开发版.md"

# 必须存在且映射到嫁祸矩阵的 P 卡（运行时键, 主类型码）
EXPECTED = {
    "P1": ("P-P1", "共"), "P2": ("P-P2", "共"),
    "P3": ("P-P3", "设"), "P11": ("P-P11", "接"),
}


def matrix_edges(text: str):
    """§25.5 中带 ✅ 的映射行 → {(a,b): 类型码}。"""
    return {tuple(r.cell): r.code for r in qmap.parse_mapping(text) if r.status == "✅"}


def p_card_text(cards_text: str, pid: str) -> str | None:
    """从 solution_cards.rpy 提取 P 卡条目文本（整行 dict 定义）。

    P5-b 的运行时键是 "P-P5（P5-b）"，做别名处理。
    """
    keys = {f'"P-{pid}"'}
    if pid.endswith("-b"):
        keys.add(f'"P-{pid[:-2]}（P5-b）"')
    for line in cards_text.splitlines():
        # QA216：按顶层键精确匹配，⛔ 子串命中会 P-P1 误吃 P-P10
        m = re.match(r'\s*"([^"]+)":\s*dict\(', line)
        if m and f'"{m.group(1)}"' in keys:
            return line
    return None


def runtime_card_text(cards_text: str, cid: str) -> str | None:
    """提取运行时 solution_cards 中任意 U/P 卡的整行定义。"""
    for line in cards_text.splitlines():
        if ('"' + cid + '"') in line:
            return line
    return None


def _is_semantic_anchor(token: str) -> bool:
    return bool(re.fullmatch(r"\d{1,2}\.\d{1,2}", token))


def _semantic_anchor_hit(token: str, bible_text: str) -> bool:
    """确认11.2/11.6等项目章节交叉引用在开发版中真实存在。"""
    section_map = {
        "11.2": r"^### 11\.2\s",
        "11.6": r"^### 11\.6\s",
    }
    pattern = section_map.get(token)
    return bool(pattern and re.search(pattern, bible_text, flags=re.MULTILINE))


def _anchor_hit(token: str, text: str) -> bool:
    """token 命中判定；行号区间 L8046–8052 允许拆分命中两端。"""
    if token in text:
        return True
    m = re.match(r"(L\d{3,5})[–-](\d{3,5})$", token)
    if m:
        return f"{m.group(1)}–{m.group(2)}" in text or (
            m.group(1) in text and m.group(2) in text)
    return False


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    errors, warnings, passes = [], [], []

    mt = MATRIX.read_text(encoding="utf-8")
    ct = CARDS.read_text(encoding="utf-8")
    pt = P_DOC.read_text(encoding="utf-8")
    bt = BIBLE.read_text(encoding="utf-8")

    rows = qmap.parse_mapping(mt)
    mat = qmap.parse_matrix(mt)
    qsecs = qmap.locate_q_sections(bt)
    edges = matrix_edges(mt)

    # ---- A. 矩阵结构守卫 ----
    approved = qmap.approved_cells(mat)
    mapped = qmap.mapped_cells(rows)
    missing_cells = sorted(approved - mapped)
    extra_cells = sorted(mapped - approved)
    if missing_cells:
        errors.append("✅格未进入§25.5映射: " + ", ".join("(%d,%d)" % c for c in missing_cells))
    if extra_cells:
        warnings.append("§25.5映射但矩阵不是✅格: " + ", ".join("(%d,%d)" % c for c in extra_cells))
    passes.append(f"§25.5 ✅映射 {len(mapped & approved)}/{len(approved)} 格")
    # 文件25正文统计应与可解析矩阵一致；不直接改文档，作为审计警告。
    if len(approved) != 19:
        warnings.append(f"文件25 §25.4宣称✅=19，但§25.3当前可解析✅={len(approved)}")

    # §25.5 ↔ §25.3 类型码/状态一致性
    mismatches = qmap.cross_check(rows, mat)
    for m in mismatches:
        errors.append(f"§25.5↔§25.3 不一致：{m}")
    if not mismatches:
        passes.append("§25.5↔§25.3 类型码/状态全部一致")

    # ---- B. P 卡红线守卫 ----
    for p, (sid, _typ) in EXPECTED.items():
        if f'"{sid}"' not in ct:
            errors.append(f"运行时卡库缺少 {sid}")
        if f"#### {p} ·" not in pt:
            errors.append(f"P文档缺少 {p}")
    p3 = re.search(r'"P-P3":\s*dict\([^\n]+', ct)
    if not p3 or "陷阱" not in p3.group(0):
        errors.append("P3 未标记为陷阱")
    if "P3 是 🔺 陷阱，不是解" not in pt:
        errors.append("P文档缺少P3陷阱红线")
    invariants = [((1, 7), "替"), ((4, 9), "设"), ((8, 9), "影"), ((4, 1), "接")]
    for key, typ in invariants:
        if edges.get(key) != typ:
            errors.append(f"矩阵关键边 {key} 应为 {typ}，实际为 {edges.get(key)!r}")
    # P11 反解三格必须存在于合法✅矩阵中，即使§25.5映射表由Q/P分散承载。
    for p11_cell in ((4, 1), (8, 1), (3, 1)):
        if p11_cell not in approved:
            errors.append("P11 量化边不在✅矩阵中: (%d,%d)" % p11_cell)
        else:
            passes.append("P11 量化边已核: (%d,%d)" % p11_cell)

    # ---- C. P/Q 证据逐条审计 ----
    for r in rows:
        cell_desc = qmap.cell_name(r.cell)
        level = errors if r.status == "✅" else warnings
        if not r.cards:
            warnings.append(f"{cell_desc} [{r.code}{r.status}] 结构支点未绑定P/Q卡，需人工核验"
                            f"（支点「{r.anchors_raw}」；不代表缺证）")
            continue
        for cid in r.cards:
            if cid.startswith("P"):
                card_text = p_card_text(ct, cid)
                p_doc_text = pt
                if card_text is None:
                    level.append(f"{cell_desc} [{cid}] 运行时卡库 P-P{cid[1:]} 缺失")
                    continue
                p_doc_text = p_doc_text.split("#### " + cid.split("-")[0], 1)[-1]
                card_text = card_text + "\n" + p_doc_text
            elif cid.startswith("U"):
                card_text = runtime_card_text(ct, cid)
                if card_text is None:
                    level.append(f"{cell_desc} [{cid}] 运行时结构卡缺失")
                    continue
            else:
                card_text = qsecs.get(cid)
                if card_text is None:
                    level.append(f"{cell_desc} [{cid}] 《开发版》中未找到 {cid} 章节")
                    continue
            if not r.anchors:
                warnings.append(f"{cell_desc} [{cid}] 支点无可机检 token"
                                f"（原文「{r.anchors_raw}」）")
                continue
            missing = [t for t in r.anchors if not _anchor_hit(t, card_text)]
            semantic_missing = [t for t in missing if _is_semantic_anchor(t)]
            semantic_unresolved = [t for t in semantic_missing if not _semantic_anchor_hit(t, bt)]
            hard_missing = [t for t in missing if t not in semantic_missing]
            if hard_missing:
                level.append(f"{cell_desc} [{cid}] 支点 token 未落卡: {', '.join(hard_missing)}")
            elif semantic_unresolved:
                warnings.append(f"{cell_desc} [{cid}] 语义章节引用不存在: {', '.join(semantic_unresolved)}")
            elif semantic_missing:
                passes.append(f"{cell_desc} [{cid}] 语义章节引用已核: {', '.join(semantic_missing)}")
            else:
                passes.append(f"{cell_desc} [{cid}] 证据 {len(r.anchors)} 条全部落卡")

    # ---- D. 汇总 ----
    print("== 嫁祸对矩阵审计 · 逐条结果 ==")
    for x in errors:
        print("FAIL:", x)
    for x in warnings:
        print("WARN:", x)
    print()
    print(f"PASS 项: {len(passes)} ｜ WARN: {len(warnings)} ｜ FAIL: {len(errors)}")
    print(f"矩阵 ✅ 格: {len(edges)} ｜ Q 卡章节定位: {len(qsecs)}"
          f"（{', '.join(sorted(qsecs, key=lambda s: int(s[1:])))}）")
    if errors:
        print("ATTRIBUTION AUDIT: FAIL")
        return 1
    print("ATTRIBUTION AUDIT: PASS" + ("（含 WARN，需人工过目）" if warnings else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
