# -*- coding: utf-8 -*-
"""gen_co_conspiracy.py -- 文件11.3解答潜力矩阵（上三角）Markdown -> RPY 生成与漂移检查。

数据源：脚本/真相圣经/有翼之暗_真相圣经_开发版.md §5.1 文件11 · 11.3「上三角：解答潜力矩阵」。
产物：YYZA/game/data/co_conspiracy.rpy 的 COCONSPIRACY_EDGES 稀疏常量。
按 §6.9.2.1 契约：只存 ✅/● 格（已入库解），键 (a, b)，a<b（上三角），对角线 a==b；
值 {type: 类型码, ref: 解编号, status, evidence, label}。❌/○ 不存。
默认只读打印；--write-rpy 写生成物；--check 检查运行时与生成器一致（防手改漂移）。
"""

from __future__ import annotations
import sys  # 2026-10-10 修：原缺此行，独立运行即 NameError（此前只被 --check 路径间接掩盖）
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import argparse
import re
import ast
from pathlib import Path

import wb_io  # 同目录（sys.path[0]＝tools/）：行尾自适应的安全写盘（判据 35we）

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "YYZA/game/data/co_conspiracy.rpy"

# 11.3 上三角「已入库解」：
#   ●（已入库）与 ○接（R-1 死者设计接力）均视为运行时可揭示格（status ok）。
#   ○（可开发·无已入库解编号）与 ✗（不成立）不入本表——玩家 UI 渲染为「?」。
# 只存 a<=b（上三角半边）；对称格 (b,a) 由查询接口归一化，不重复存。
# 类型码：M主谋执行｜=平等共谋｜证互为alibi｜使指使｜接接力｜替顶替｜扮冒充｜轮轮演
# status：ok＝✅ 可行（有原作明示支点）
# evidence：支点行号 / Flag / 解编号（与文件25 证据 token 格式一致）
COCONSPIRACY_SOURCE = {
    # ── 对角线（单人解，a == b）──
    (1, 1):  {"type": "独", "ref": "L5", "status": "ok", "label": "香月（独·主谋）",
              "evidence": ["L5", "R08", "R14"], "note": "主线最强"},
    (2, 2):  {"type": "独", "ref": "L2", "status": "ok", "label": "木更津（独·状况构筑）",
              "evidence": ["L2"], "note": "主线（已被 L3 推翻）"},
    (4, 4):  {"type": "独", "ref": "P4", "status": "ok", "label": "多侍摩（设计者）",
              "evidence": ["R22", "H32"], "note": "支线＋L5 前件"},
    (6, 6):  {"type": "独", "ref": "Q9", "status": "ok", "label": "夕颜（独·彩蛋）",
              "evidence": ["R18", "R20", "H31"], "note": "二周目隐藏"},
    (7, 7):  {"type": "独", "ref": "L3", "status": "ok", "label": "雾绘（独·比拟杀人）",
              "evidence": ["L3"], "note": "主线（已被推翻）"},
    # ── 上三角（双人共犯，a < b）──
    (1, 3):  {"type": "证", "ref": "P1/Q6", "status": "ok", "label": "香月×麦卡托（互为 alibi）",
              "evidence": ["R16", "R14"], "note": "P1 双胞胎共谋"},
    (1, 4):  {"type": "接", "ref": "Q3", "status": "ok", "label": "香月×多侍摩（接力）",
              "evidence": ["R22"], "note": "死后布置→执行"},
    (1, 6):  {"type": "=", "ref": "P2", "status": "ok", "label": "香月×夕颜（平等共谋）",
              "evidence": ["H31", "R19", "R20"], "note": "P2 夕颜共谋"},
    (1, 7):  {"type": "M", "ref": "Q4", "status": "ok", "label": "香月×雾绘（主谋+执行）",
              "evidence": ["11.2"], "note": "Q4 完美替罪羊"},
    (2, 11): {"type": "=", "ref": "Q1", "status": "ok", "label": "木更津×菅彦（共犯）",
              "evidence": ["L2"], "note": "Q1 L2 明指共犯"},
    # 多侍摩（4 行）「○接」格：R-1 接力规则允许（死者生前布置），标 ok 但证据弱
    (4, 5):  {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×御诸（接力）",
              "evidence": ["R22"], "note": "○接（死者设计）"},
    (4, 6):  {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×夕颜（接力）",
              "evidence": ["R22"], "note": "○接（死者设计）"},
    (4, 7):  {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×雾绘（接力）",
              "evidence": ["R22"], "note": "○接（死者设计）"},
    (4, 9):  {"type": "使", "ref": "Q11", "status": "ok", "label": "多侍摩×椎月（指使）",
              "evidence": ["Q11", "D-20"], "note": "砒霜；主线取 Q11；Q10 已作废"},
    (4, 10): {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×欣子（接力）",
              "evidence": ["R22"], "note": "○接（死者设计）"},
    (4, 11): {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×菅彦（接力）",
              "evidence": ["R22"], "note": "○接（死者设计）"},
    (4, 12): {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×宫古（接力）",
              "evidence": ["R22"], "note": "○接（死者设计）"},
    # (5, 6) 御诸×夕颜 —— 11.3 标 ●=Q7？（L9189：御诸行 夕颜=●=Q7）
    (5, 6):  {"type": "=", "ref": "Q7", "status": "ok", "label": "御诸×夕颜（共谋）",
              "evidence": ["Q7"], "note": "Q7（御诸三年前死→仅前史接力）"},
}


def flatten():
    out = {}
    for key, val in COCONSPIRACY_SOURCE.items():
        out[key] = dict(val)
        out[key]["evidence"] = list(val.get("evidence", []))
    return out


def rpy_block():
    lines = ["    COCONSPIRACY_EDGES = {"]
    for (a, b) in sorted(flatten()):
        c = flatten()[(a, b)]
        ev = ", ".join('"%s"' % e for e in c["evidence"])
        lines.append(
            '        (%d, %d): {"type": "%s", "ref": "%s", "status": "%s", '
            '"label": "%s", "evidence": [%s], "note": "%s"},'
            % (a, b, c["type"], c.get("ref", ""), c["status"], c["label"], ev, c.get("note", ""))
        )
    lines.append("    }")
    return "\n".join(lines)


def extract_runtime():
    text = RUNTIME.read_text(encoding="utf-8")
    m = re.search(r"COCONSPIRACY_EDGES\s*=\s*\{(.*?)\n    \}\n", text, re.S)
    if not m:
        raise ValueError("找不到 COCONSPIRACY_EDGES 字典")
    return ast.literal_eval("{" + m.group(1) + "\n}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-rpy", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    generated = flatten()
    print("共犯潜力矩阵生成格数：%d（11.3 上三角已入库格）" % len(generated))

    if args.write_rpy:
        text = RUNTIME.read_text(encoding="utf-8")
        m = re.search(r"    COCONSPIRACY_EDGES = \{.*?\n    \}\n", text, re.S)
        if not m:
            raise ValueError("co_conspiracy.rpy 里找不到 COCONSPIRACY_EDGES")
        text = text[:m.start()] + rpy_block() + "\n" + text[m.end():]
        # 🔴 判据 35we：⛔ 不用 Path.write_text 的默认行尾（Windows ⇒ CRLF），
        #    否则本产物一旦是 LF 基线就会被翻成 CRLF，check_eol_drift 与
        #    check_gen_drift 同时亮红、互指无从下手（实证：gen_truth_bible_json）。
        wb_io.write_auto(str(RUNTIME), text, backup_tag="genco")
        print("已写回 %s" % RUNTIME)

    if args.check:
        runtime = extract_runtime()
        if set(generated) != set(runtime):
            print("DRIFT: 键集合不一致 gen=%d runtime=%d" % (len(generated), len(runtime)))
            raise SystemExit(1)
        for k in generated:
            if generated[k] != dict(runtime[k]):
                print("DRIFT: 格 %s 不一致" % (k,))
                raise SystemExit(1)
        print("PASS: 运行时 COCONSPIRACY_EDGES 与生成器一致（%d 格）" % len(generated))
        return 0
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
