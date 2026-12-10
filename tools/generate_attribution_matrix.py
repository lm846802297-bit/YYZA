# -*- coding: utf-8 -*-
"""generate_attribution_matrix.py -- 文件25 Markdown -> JSON/RPY 生成与漂移检查。

默认只读打印；--write-json/--write-rpy 才写生成物；--check 检查运行时
attribution_matrix.rpy 的 ATTRIBUTION_EDGES 是否与文件25的✅映射一致。
"""

from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import attribution_matrix_qmap as qmap

RUNTIME = ROOT / "YYZA/game/data/attribution_matrix.rpy"

def load_source():
    text = qmap.MATRIX_DOC.read_text(encoding="utf-8")
    mat = qmap.parse_matrix(text)
    rows = qmap.parse_mapping(text)
    approved = qmap.approved_cells(mat)
    mapped = qmap.mapped_cells(rows)
    entries = []
    for row in rows:
        if row.status != "✅":
            continue
        cell = row.cell
        if cell not in approved:
            continue
        entries.append({
            "subject": cell[0], "target": cell[1],
            "type": row.code, "label": qmap.cell_name(cell).split(" ", 1)[1],
            "evidence": row.anchors,
            "cards": row.cards,
            "anchors_raw": row.anchors_raw,
        })
    entries.sort(key=lambda e: (e["subject"], e["target"]))
    return mat, rows, approved, mapped, entries

def extract_runtime_edges():
    text = RUNTIME.read_text(encoding="utf-8")
    match = re.search(r"ATTRIBUTION_EDGES\s*=\s*\{(.*?)\n\s*\}\n", text, re.S)
    if not match:
        raise ValueError("找不到 ATTRIBUTION_EDGES 字典")
    body = "{" + match.group(1) + "\n}"
    # 将 Ren'Py/Python 字典中的 key/value 作为安全字面量读取；字段均为静态数据。
    return ast.literal_eval(body)

def normalized_runtime():
    result = {}
    for (s, t), value in extract_runtime_edges().items():
        result[(int(s), int(t))] = {
            "type": value.get("type"), "label": value.get("label"),
            "evidence": list(value.get("evidence") or []),
        }
    return result

def normalized_source(entries):
    return {(e["subject"], e["target"]): {
        "type": e["type"], "label": e["label"], "evidence": e["evidence"]
    } for e in entries}

def payload(mat, rows, approved, mapped, entries):
    return {
        "source": str(qmap.MATRIX_DOC.relative_to(ROOT)).replace("\\", "/"),
        "matrix_cells": len(mat), "approved_cells": len(approved),
        "mapped_approved_cells": len(mapped & approved),
        "entries": entries,
        "unmapped_approved": [list(c) for c in sorted(approved - mapped)],
        "mapping_rows": len(rows),
    }

def rpy_text(mat, entries):
    lines = ["# Generated from 文件25 §25.3/§25.5; do not hand-edit.", "init -2 python:", "    ATTRIBUTION_MATRIX_STATUS = {"]
    for cell, value in sorted(mat.items()):
        lines.append("        (%d, %d): {\"type\": %r, \"status\": %r}," % (
            cell[0], cell[1], value.get("code"), value.get("status")))
    lines.append("    }")
    lines.append("    ATTRIBUTION_EDGES_GENERATED = {")
    for e in entries:
        lines.append("        (%d, %d): {\"type\": %r, \"label\": %r, \"evidence\": %r}," % (
            e["subject"], e["target"], e["type"], e["label"], e["evidence"]))
    lines.append("    }")
    return "\n".join(lines) + "\n"

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write-json", type=Path)
    ap.add_argument("--write-rpy", type=Path)
    args = ap.parse_args(argv)
    mat, rows, approved, mapped, entries = load_source()
    print("文件25✅映射: %d/%d；映射行: %d" % (len(mapped & approved), len(approved), len(rows)))
    if approved - mapped:
        print("未映射✅格:", sorted(approved - mapped))
    if args.write_json:
        args.write_json.parent.mkdir(parents=True, exist_ok=True)
        args.write_json.write_text(json.dumps(payload(mat, rows, approved, mapped, entries), ensure_ascii=False, indent=2), encoding="utf-8")
    if args.write_rpy:
        args.write_rpy.parent.mkdir(parents=True, exist_ok=True)
        args.write_rpy.write_text(rpy_text(mat, entries), encoding="utf-8")
    if args.check:
        source = normalized_source(entries)
        runtime = normalized_runtime()
        missing = sorted(set(source) - set(runtime))
        extra = sorted(set(runtime) - set(source))
        changed = sorted(k for k in set(source) & set(runtime) if source[k]["type"] != runtime[k]["type"] or source[k]["evidence"] != runtime[k]["evidence"])
        if missing or extra or changed:
            if missing: print("运行时缺失:", missing)
            if extra: print("运行时多余:", extra)
            if changed: print("字段漂移:", changed)
            return 1
        print("运行时 ATTRIBUTION_EDGES：无漂移")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
