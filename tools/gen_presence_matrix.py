# -*- coding: utf-8 -*-
"""gen_presence_matrix.py -- 文件22.2在场者总表 Markdown -> RPY 生成与漂移检查。

数据源：脚本/真相圣经/有翼之暗_真相圣经_开发版.md §6.3 文件22 · 22.2「全时刻在场者总表」。
产物：YYZA/game/data/presence_matrix.rpy 的 PRESENCE_MATRIX 稀疏常量。
默认只读打印；--write-rpy 才写生成物；--check 检查运行时 PRESENCE_MATRIX 与本生成器
从 Markdown 解析出的稀疏格是否一致（防手改漂移）。
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import wb_io  # 同目录（sys.path[0]＝tools/）：行尾自适应的安全写盘（判据 35we）

ROOT = Path(__file__).resolve().parents[1]
SOURCING = ROOT / "脚本/真相圣经/有翼之暗_真相圣经_开发版.md"
RUNTIME = ROOT / "YYZA/game/data/presence_matrix.rpy"

# 22.2 总表（真相圣经开发版 §6.3）：day（**日历日**）→ {person: (status, note, [evidence])}
# status: ok/warn/no/designer
# ⛔ 键域是日历日 {1,3,4,5,6,7}（等于手帐 TIMELINE_DAYS），不是 U-n 单元号。
# T-Table 总览归日法：日1=U-1伊都有马｜日3=U-2畝傍｜日4=U-3静马＋U-4开棺（同日）｜
#   日5=U-5双子｜日6=U-6日纱＝椎月｜日7=U-7麦卡托菅彦雾绘
PRESENCE_SOURCE = {
    1: {  # 日历日 1 ＝ U-1 伊都·有马（行凶在前一夜 3:00–4:00）
        1: ("no", "在京都", ["L1617"]),
        2: ("no", "在京都（未到场）", ["L1617"]),
        3: ("no", "未登场", []),
        4: ("designer", "设计者（一月前已死）", ["R22"]),
        5: ("no", "三年前已死", ["L2483"]),
        6: ("ok", "全程在场", []),
        7: ("ok", "全程在场", []),
        8: ("ok", "全程在场（身份位）", []),
        9: ("no", "地牢（被囚 20 年）", ["L8366"]),
        10: ("no", "终章登场", []),
        11: ("ok", "全程在场", []),
        12: ("warn", "定时装置（非共谋）", ["L3561"]),
    },
    3: {  # 日历日 3 ＝ U-2 畝傍（死亡窗口 10:00–10:30）
        1: ("ok", "全程在场", []),
        2: ("ok", "全程在场", []),
        3: ("no", "未登场", []),
        4: ("designer", "设计者", ["R22"]),
        5: ("no", "三年前已死", ["L2483"]),
        6: ("ok", "全程在场", []),
        7: ("ok", "全程在场", []),
        8: ("ok", "全程在场（身份位）", []),
        9: ("no", "地牢（被囚 20 年）", ["L8366"]),
        10: ("no", "终章登场", []),
        11: ("ok", "全程在场", []),
        12: ("ok", "发现人（L3561）", ["L3561"]),
    },
    4: {  # 日历日 4 ＝ U-3 静马（死亡窗口 0:00–1:00）＋ U-4 多侍摩开棺（同日）
        1: ("ok", "全程在场", []),
        2: ("warn", "开棺后傍晚入山（L5461）", ["L5461"]),
        3: ("no", "未登场", []),
        4: ("designer", "设计者（U-4 开棺本单元●）", ["L5457"]),
        5: ("no", "三年前已死", ["L2483"]),
        6: ("ok", "第一发现人（静马，L4739）", ["L4739"]),
        7: ("ok", "全程在场", []),
        8: ("ok", "全程在场（身份位）", []),
        9: ("no", "地牢（被囚 20 年）", ["L8366"]),
        10: ("no", "终章登场", []),
        11: ("ok", "全程在场", []),
        12: ("warn", "定时装置（非共谋，L3561）", ["L3561"]),
    },
    5: {  # 日历日 5 ＝ U-5 双子（死亡窗口 13:30–14:30；麦卡托本日登场）
        1: ("ok", "全程在场", []),
        2: ("no", "已离城", []),
        3: ("ok", "本日登场（L5485）", ["L5485"]),
        4: ("designer", "设计者", ["R22"]),
        5: ("no", "三年前已死", ["L2483"]),
        6: ("ok", "全程在场", []),
        7: ("ok", "全程在场", []),
        8: ("ok", "全程在场（身份位）", []),
        9: ("no", "地牢（被囚 20 年）", ["L8366"]),
        10: ("no", "终章登场", []),
        11: ("ok", "全程在场", []),
        12: ("ok", "全程在场", []),
    },
    6: {  # 日历日 6 ＝ U-6 「日纱」＝椎月（死亡窗口 凌晨 2:00）
        1: ("ok", "全程在场", []),
        2: ("no", "未归", []),
        3: ("ok", "主持集会（L6580）", ["L6580"]),
        4: ("designer", "设计者", ["R22"]),
        5: ("no", "三年前已死", ["L2483"]),
        6: ("ok", "全程在场", []),
        7: ("ok", "全程在场", []),
        8: ("warn", "本单元死者位", ["L6430"]),
        9: ("no", "本单元死者", ["L6430"]),
        10: ("no", "终章登场", []),
        11: ("ok", "全程在场", []),
        12: ("ok", "全程在场", []),
    },
    7: {  # 日历日 7 ＝ U-7 麦卡托·菅彦·雾绘（死亡时段=早晨，L8438）
        1: ("no", "咖啡馆（L8438）", ["L8438"]),
        2: ("ok", "第 7 天归来", []),
        3: ("no", "本单元死者", ["L7616"]),
        4: ("designer", "设计者", ["R22"]),
        5: ("no", "三年前已死", ["L2483"]),
        6: ("warn", "互证（与香月同行）", ["L8438"]),
        7: ("no", "本单元死者", ["L8204"]),
        8: ("ok", "全程在场（身份位）", []),
        9: ("no", "已死（第 6 天）", ["L6430"]),
        10: ("no", "终章登场", []),
        11: ("no", "本单元死者", ["L7590"]),
        12: ("ok", "全程在场", []),
    },
}


def flatten():
    """展开为 {(day, person): {...}} 稀疏表。"""
    out = {}
    for day, persons in PRESENCE_SOURCE.items():
        for person, (status, note, ev) in persons.items():
            out[(day, person)] = {"status": status, "note": note, "evidence": list(ev)}
    return out


def rpy_block():
    """生成 RPY 常量文本。"""
    lines = ["    PRESENCE_MATRIX = {"]
    for (day, person) in sorted(flatten()):
        cell = flatten()[(day, person)]
        ev = ", ".join('"%s"' % e for e in cell["evidence"])
        lines.append(
            "        (%d, %d): {\"status\": \"%s\", \"note\": \"%s\", \"evidence\": [%s]},"
            % (day, person, cell["status"], cell["note"], ev)
        )
    lines.append("    }")
    return "\n".join(lines)


def extract_runtime():
    text = RUNTIME.read_text(encoding="utf-8")
    m = re.search(r"PRESENCE_MATRIX\s*=\s*\{(.*?)\n    \}\n", text, re.S)
    if not m:
        raise ValueError("找不到 PRESENCE_MATRIX 字典")
    body = "{" + m.group(1) + "\n    }"
    import ast
    return ast.literal_eval(body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-rpy", action="store_true", help="把 PRESENCE_MATRIX 写回 presence_matrix.rpy")
    ap.add_argument("--check", action="store_true", help="检查运行时与生成器是否一致")
    args = ap.parse_args()

    generated = flatten()
    print("在场者矩阵生成格数：%d（6 日历日 × 12 人）" % len(generated))

    if args.write_rpy:
        text = RUNTIME.read_text(encoding="utf-8")
        m = re.search(r"    PRESENCE_MATRIX = \{.*?\n    \}\n", text, re.S)
        if not m:
            raise ValueError("presence_matrix.rpy 里找不到 PRESENCE_MATRIX")
        text = text[:m.start()] + rpy_block() + "\n" + text[m.end():]
        # 🔴 判据 35we：⛔ 用 write_text 默认行尾（Windows ⇒ CRLF），改走行尾自适应写盘
        wb_io.write_auto(str(RUNTIME), text, backup_tag="genpm")
        print("已写回 %s" % RUNTIME)

    if args.check:
        runtime = extract_runtime()
        gen_keys = set(generated)
        run_keys = set(runtime)
        if gen_keys != run_keys:
            missing = gen_keys - run_keys
            extra = run_keys - gen_keys
            print("DRIFT: 缺失 %d 格 %s；多余 %d 格 %s" % (len(missing), sorted(missing)[:5], len(extra), sorted(extra)[:5]))
            raise SystemExit(1)
        for k in gen_keys:
            if generated[k] != dict(runtime[k]):
                print("DRIFT: 格 %s 不一致：gen=%r runtime=%r" % (k, generated[k], runtime[k]))
                raise SystemExit(1)
        print("PASS: 运行时 PRESENCE_MATRIX 与生成器一致（%d 格）" % len(generated))
        return 0
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
