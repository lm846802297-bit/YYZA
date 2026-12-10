# -*- coding: utf-8 -*-
"""关键 RPy 模块函数定义完整性检查（防「函数头被删/函数体裸露」类静默缺陷）。

用法：python tools/verify_rpy_defs.py
检查对象与期望定义：
  YYZA/game/systems/hypothesis_system.rpy  → hs_visible / hs_has_any / hs_drive_state
  YYZA/game/data/attribution_matrix.rpy    → attribution_p11_ready / attribution_p3_is_trap
  YYZA/game/data/attribution_dlc.rpy       → attribution_dlc_evidence_message /
                                              attribution_dlc_visible_edges_by_week
退出码：0=全部存在；1=有缺失。
"""
from pathlib import Path
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]

CHECKS = [
    ("YYZA/game/systems/hypothesis_system.rpy",
     ["hs_visible", "hs_has_any", "hs_drive_state", "hs_submit"]),
    ("YYZA/game/data/attribution_matrix.rpy",
     ["attribution_p11_ready", "attribution_p3_is_trap", "attribution_edge"]),
    ("YYZA/game/data/attribution_dlc.rpy",
     ["attribution_dlc_evidence_message", "attribution_dlc_visible_edges_by_week",
      "attribution_dlc_progress_summary", "attribution_dlc_unlock_hint"]),
    ("YYZA/game/data/presence_matrix.rpy",
     ["presence_cell", "presence_day_cells", "presence_actionable",
      "presence_absent", "presence_kg_context"]),
    ("YYZA/game/data/co_conspiracy.rpy",
     ["co_conspiracy_cell", "co_conspiracy_edges_for_card", "co_conspiracy_guess_feedback",
      "co_conspiracy_progress_summary", "co_conspiracy_kg_context"]),
    ("YYZA/game/data/dead_relay.rpy",
     ["dead_relay_cells", "dead_relay_covers", "dead_relay_kg_context"]),
    ("YYZA/game/data/w_series.rpy",
     ["w_series_chain", "w_series_p7b_gate", "w_series_falsify_ring", "w_series_kg_context"]),
]

def main():
    missing = []
    for rel, names in CHECKS:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for n in names:
            if ("def %s(" % n) not in text:
                missing.append("%s::%s" % (rel, n))
    if missing:
        for m in missing:
            print("MISSING: " + m)
        print("RPY DEF VERIFY: FAIL (%d missing)" % len(missing))
        return 1
    print("RPY DEF VERIFY: PASS (%d files, %d defs checked)"
          % (len(CHECKS), sum(len(n) for _, n in CHECKS)))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
