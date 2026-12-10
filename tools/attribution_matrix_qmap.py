# -*- coding: utf-8 -*-
"""attribution_matrix_qmap.py —— Q 系列卡片 → 嫁祸对矩阵自动映射

用途：
  读取《文件 25 嫁祸对矩阵》（脚本/真相圣经/有翼之暗_嫁祸对矩阵_文件25_20260929.md），
  解析 §25.3 的 12×12 非对称矩阵与 §25.5 的 P/Q 映射表，自动建立
  「Q 系列卡 → 矩阵格 (行=真实实行犯, 列=被嫁祸对象)」的正反双向映射；
  Q 卡本体定位在《真相圣经_开发版.md》（### 6.x　Qn　…／#### Qn　… 章节）。
  同时校验 §25.5 映射行与 §25.3 矩阵格的类型码/状态一致性。

运行：
  python tools/attribution_matrix_qmap.py            # 打印映射汇总
  python tools/attribution_matrix_qmap.py --check    # 校验模式，不一致时退出码 1
  python tools/attribution_matrix_qmap.py --json tools/_qmap_result.json  # 导出 JSON

只读工具：不修改任何项目文件（--json 仅写 tools/ 下的导出文件）。

关键接口（供 audit_attribution_matrix.py 复用）：
  parse_matrix(text)      -> {(a, b): {"code": str|None, "status": "✅|⚠|❌|—"}}
  parse_mapping(text)     -> [MappingRow(cell, code, status, cards, anchors, rebuttal)]
  locate_q_sections(text) -> {"Q3": "章节全文", ...}
  q_to_cells(rows)        -> {"Q3": [MappingRow, ...]}
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRIX_DOC = ROOT / "脚本/真相圣经/有翼之暗_嫁祸对矩阵_文件25_20260929.md"
BIBLE_DOC = ROOT / "脚本/真相圣经/有翼之暗_真相圣经_开发版.md"

# 12 人名单（与文件 25 §25.3 列序一致）
NAMES = ["香月", "木更津", "麦卡托", "多侍摩", "御诸", "夕颜",
         "雾绘", "日纱", "椎月", "欣子", "菅彦", "宫古"]

# 9 种嫁祸类型码
TYPE_CODES = set("替借共互接误设指影")

CARD_REF = re.compile(r"\bP\d{1,2}(?:-b)?\b|\bQ\d{1,2}\b|\bU\d+-[A-Z]\d+(?:-\d+)?\b")
CELL_REF = re.compile(r"\((\d{1,2}),\s*(\d{1,2})\)")
# 证据 token：Flag（H/R/U 两位）· 原作行号· 层级/章节语义引用· 裁定号
# L2/L4/L5 在文件25中表示真相层，不是原作行号；11.2/11.6表示矩阵章节支点。
EVIDENCE_TOKEN = re.compile(
    r"(?<![A-Za-z0-9])("
    r"[HRU]\d{2}"
    r"|L\d{3,5}(?:[–-]\d{3,5})?"
    r"|L[1-5](?!\d)"
    r"|\d{1,2}\.\d{1,2}"
    r"|P\d{1,2}(?![A-Za-z0-9])"
    r"|D-\d{2}"
    r")"
)


@dataclass
class MappingRow:
    """§25.5 映射表的一行。"""
    cell: tuple           # (行=真实实行犯 1-12, 列=被嫁祸对象 1-12)
    code: str             # 类型码（替借共互接误设指影）
    status: str           # ✅ / ⚠
    cards: list = field(default_factory=list)    # 对应卡（P1 / Q4 / P5-b …）
    anchors: list = field(default_factory=list)  # 支点点位中提取的证据 token
    anchors_raw: str = ""
    rebuttal: str = ""


def _section(text: str, start_marker: str) -> str:
    """截取 md 中 start_marker 所在 ## 节到下一个 ## 节之间的文本。"""
    lines = text.splitlines()
    out, on = [], False
    for line in lines:
        if line.startswith(start_marker):
            on = True
            continue
        if on and line.startswith("## "):
            break
        if on:
            out.append(line)
    return "\n".join(out)


def parse_matrix(text: str) -> dict:
    """解析 §25.3 的 12×12 矩阵 → {(a,b): {"code", "status"}}（a,b 均 1 起）。"""
    sec = _section(text, "## 25.3 ")
    mat = {}
    for line in sec.splitlines():
        m = re.match(r"\|\s*\*\*(\d{1,2})\s", line)
        if not m:
            continue
        row = int(m.group(1))
        cells = line.split("|")[2:]  # 跳过行首空格与行头格
        for col, raw in enumerate(cells[:12], start=1):
            cell = raw.strip().strip("*").strip()
            status = next((s for s in ("✅", "⚠", "❌", "—") if s in cell), None)
            if status is None:
                continue
            code = next((c for c in cell if c in TYPE_CODES), None)
            mat[(row, col)] = {"code": code, "status": status}
    return mat


def parse_mapping(text: str) -> list:
    """解析 §25.5 映射表 → [MappingRow]。"""
    sec = _section(text, "## 25.5 ")
    rows = []
    for line in sec.splitlines():
        if not line.startswith("| **("):
            continue
        parts = [p.strip() for p in line.split("|")]
        # parts: ["", 嫁祸对, 类型码, 对应卡, 支点点位, 反证要点, ""]
        if len(parts) < 6:
            continue
        cm = CELL_REF.search(parts[1])
        if not cm:
            continue
        cell = (int(cm.group(1)), int(cm.group(2)))
        typ = parts[2].replace("*", "").strip()
        code = next((c for c in typ if c in TYPE_CODES), "")
        status = "✅" if "✅" in typ else ("⚠" if "⚠" in typ else "")
        anchors_raw = parts[4]
        rows.append(MappingRow(
            cell=cell, code=code, status=status,
            cards=CARD_REF.findall(parts[3]),
            anchors=EVIDENCE_TOKEN.findall(anchors_raw),
            anchors_raw=anchors_raw,
            rebuttal=parts[5],
        ))
    return rows


def locate_q_sections(bible_text: str) -> dict:
    """在《真相圣经_开发版.md》中定位 Q 系列卡章节 → {"Q3": 章节全文}。

    标题形如 `### 6.5b　Q3　多侍摩→香月接力解…` 或 `#### Q5　身份轮演解…`。
    章节结束于下一个同文档标题行（##/###/####）。
    """
    lines = bible_text.splitlines()
    heads = []  # (line_index, qid)
    pat = re.compile(r"^#{3,4}\s+(?:⛔\s*)?(?:[\d.]+[a-z]?　)?(Q\d{1,2})　")
    for i, line in enumerate(lines):
        m = pat.match(line)
        if m:
            heads.append((i, m.group(1)))
    out = {}
    for k, (i, qid) in enumerate(heads):
        if qid in out:  # 同号重复标题（如「#### Q7 的精确处理」类附注）→ 跳过
            continue
        end = len(lines)
        for j in range(i + 1, len(lines)):
            if re.match(r"^#{2,4}\s", lines[j]):
                end = j
                break
        out[qid] = "\n".join(lines[i:end])
    return out


def approved_cells(mat):
    return {cell for cell, value in mat.items() if value.get("status") == "✅"}


def mapped_cells(rows):
    return {r.cell for r in rows if r.status == "✅"}


def q_to_cells(rows: list) -> dict:
    """映射行反查：Q 卡 → 它覆盖的矩阵格。"""
    out = {}
    for r in rows:
        for c in r.cards:
            if c.startswith("Q"):
                out.setdefault(c, []).append(r)
    return out


def p_to_cells(rows: list) -> dict:
    out = {}
    for r in rows:
        for c in r.cards:
            if c.startswith("P"):
                out.setdefault(c, []).append(r)
    return out


def cross_check(rows: list, mat: dict) -> list:
    """§25.5 映射行 vs §25.3 矩阵格：类型码/状态一致性 → 不一致描述列表。"""
    problems = []
    for r in rows:
        cell = mat.get(r.cell)
        if cell is None:
            problems.append(f"映射行 ({r.cell[0]},{r.cell[1]}) 在 §25.3 矩阵中不存在")
            continue
        if r.code and cell["code"] and r.code != cell["code"]:
            problems.append(
                f"({r.cell[0]},{r.cell[1]}) 类型码不一致：§25.5={r.code} / §25.3={cell['code']}")
        if r.status and cell["status"] and r.status != cell["status"]:
            problems.append(
                f"({r.cell[0]},{r.cell[1]}) 状态不一致：§25.5={r.status} / §25.3={cell['status']}")
    return problems


def cell_name(cell: tuple) -> str:
    a, b = cell
    return f"({a},{b}) {NAMES[a-1]}→{NAMES[b-1]}"


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Windows GBK 控制台无法输出 ✅/⚠ 等符号——重配 stdout 为 UTF-8
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--help" in argv or "-h" in argv:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check_mode = "--check" in argv
    json_path = None
    if "--json" in argv:
        i = argv.index("--json")
        json_path = Path(argv[i + 1])

    mt = MATRIX_DOC.read_text(encoding="utf-8")
    bt = BIBLE_DOC.read_text(encoding="utf-8")
    mat = parse_matrix(mt)
    rows = parse_mapping(mt)
    qsecs = locate_q_sections(bt)
    qdeprecated = {qid for qid, section in qsecs.items() if "⛔" in section[:180] or "已作废" in section[:300] or "不建议" in section[:300]}
    qmap = q_to_cells(rows)

    print(f"矩阵格数: {len(mat)}（含对角线 —）｜§25.5 映射行: {len(rows)}")
    print(f"Q 卡章节定位: {sorted(qsecs, key=lambda s: int(s[1:]))}")
    print()
    print("== Q 系列 → 嫁祸对矩阵格 自动映射 ==")
    uncovered = []
    for qid in sorted(qsecs, key=lambda s: int(s[1:])):
        entries = qmap.get(qid, [])
        if qid in qdeprecated:
            print(f"  {qid}: ⛔ 已作废/不建议纳入矩阵映射")
            continue
        if not entries:
            print(f"  {qid}: — （无嫁祸格，未覆盖）")
            uncovered.append(qid)
            continue
        for r in entries:
            print(f"  {qid}: {cell_name(r.cell)} 类型[{r.code}] 状态[{r.status}]"
                  f" 支点: {', '.join(r.anchors) or r.anchors_raw or '（无 token）'}")
    extra = sorted(set(qmap) - set(qsecs), key=lambda s: int(s[1:]))
    for qid in extra:
        print(f"  {qid}: ⚠ 映射表引用但《开发版》中未找到 Q 章节")

    problems = cross_check(rows, mat)
    approved = approved_cells(mat)
    mapped = mapped_cells(rows)
    missing_cells = sorted(approved - mapped)
    extra_cells = sorted(mapped - approved)
    if missing_cells:
        problems.append("✅格未进入§25.5映射: " + ", ".join("(%d,%d)" % c for c in missing_cells))
    if extra_cells:
        problems.append("§25.5映射了非✅格: " + ", ".join("(%d,%d)" % c for c in extra_cells))
    print()
    print("✅格覆盖：%d/%d（缺失 %d）" % (len(mapped & approved), len(approved), len(missing_cells)))
    if problems:
        print(f"== §25.5 ↔ §25.3 一致性: {len(problems)} 处不一致 ==")
        for p in problems:
            print("  MISMATCH:", p)
    else:
        print("== §25.5 ↔ §25.3 一致性: 全部一致 ==")

    if json_path:
        payload = {
            "matrix_size": len(mat),
            "mapping_rows": len(rows),
            "q_sections": sorted(qsecs, key=lambda s: int(s[1:])),
            "q_to_cells": {
                q: [{"cell": list(r.cell), "code": r.code, "status": r.status,
                     "anchors": r.anchors, "cards": r.cards}
                    for r in rs]
                for q, rs in sorted(qmap.items())
            },
            "q_uncovered": uncovered,
            "cross_check_problems": problems,
        }
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                             encoding="utf-8")
        print(f"\nJSON 已导出: {json_path}")

    if check_mode and problems:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
