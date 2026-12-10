# -*- coding: utf-8 -*-
"""关系图核心逻辑回归（不依赖Ren'Py运行时）。"""
from pathlib import Path
import ast
import re

ROOT = Path(__file__).resolve().parents[1]
DLC = (ROOT / "YYZA/game/data/attribution_dlc.rpy").read_text(encoding="utf-8")
MATRIX = (ROOT / "YYZA/game/data/attribution_matrix.rpy").read_text(encoding="utf-8")
assert "def attribution_dlc_unlock_hint" in DLC
assert "def attribution_dlc_evidence_message" in DLC
assert "def attribution_dlc_visible_edges_by_week" in DLC
assert "def attribution_evidence_jump_target" in DLC
assert "类型图例" in (ROOT / "YYZA/game/screens/attribution_matrix_player.rpy").read_text(encoding="utf-8")
assert "_sel_key" in (ROOT / "YYZA/game/screens/attribution_matrix_player.rpy").read_text(encoding="utf-8")
match = re.search(r"ATTRIBUTION_EDGES\s*=\s*\{(.*?)\n\s*\}\n", MATRIX, re.S)
assert match
edges = ast.literal_eval("{" + match.group(1) + "\n}")
assert len(edges) == 19
assert (1, 2) not in edges
assert "D-20" in edges[(8, 9)]["evidence"]
assert "11.6" in edges[(1, 8)]["evidence"]
print("PASS: 19 edges; reverse/progress/hint/feedback interfaces present; evidence synchronized")
