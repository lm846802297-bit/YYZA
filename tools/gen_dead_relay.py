# -*- coding: utf-8 -*-
"""gen_dead_relay.py -- 文件22.4死者接力矩阵 Markdown -> RPY 生成与漂移检查。

数据源：脚本/真相圣经/有翼之暗_真相圣经_开发版.md §6.3 文件22 · 22.4「死者接力矩阵」。
产物：YYZA/game/data/dead_relay.rpy 的 DEAD_RELAY_EDGES 稀疏常量。
按 §6.9.2.3 契约：键 (later_dead, earlier_case_day)，值 {status, evidence}。
status: "ok"＝✅ 可行（后案死者生前可覆盖前案）｜"designer"＝多侍摩专属（仅设计者）
❌ 格不存（稀疏）；"后死者在前案时还活着、当然可以动手"。
默认只读打印；--write-rpy 写生成物；--check 检查运行时与生成器一致（防手改漂移）。
"""

from __future__ import annotations

import argparse
import re
import ast
from pathlib import Path
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import wb_io  # 同目录（sys.path[0]＝tools/）：行尾自适应的安全写盘（判据 35we）

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "YYZA/game/data/dead_relay.rpy"

# 22.4 死者接力矩阵（后案死者 × 前案）：
#   行＝后来才死的人；列＝更早发生的案件（按 T-Table 归日法的日历日 1/3/4/5/6/7）。
#   格＝这个死者能不能是那一起的凶手（他那时还活着，当然可以动手）。
# 只存 ✅/designer 格（稀疏）；❌ 格不入本表。
# 键 (later_dead_person, earlier_case_day)：
#   later_dead_person：后案死者 ID（畝傍=11？不——按 12 人编号：
#     畝傍/静马 是 U-2/U-3 死者，但 12 人名单里没有他们的独立 ID——
#     12 人编号是「可作角色」的 12 人，畝傍/静马/双胞胎/伊都有马 是「死者接力位」，
#     不在 12 人里。故本表行用「案号」而非 12 人 ID：
#     行 = 后案（U-2 畝傍案 / U-3 静马案 / U-5 双子案 / U-6 日纱案 / U-7 三死者案）
#     用一个整数案号 1..7 代表"死于 U-n 的死者"。
DEAD_RELAY_SOURCE = {
    # (后案号, 前案日历日) -> status
    # 22.4 原表（按"后案死者 × 前案"）：
    #   畝傍（死于 U-2/日历日3）：U-1 ✅
    (2, 1): "ok",
    #   静马（死于 U-3/日历日4）：U-1 ✅、U-2 ✅
    (3, 1): "ok",
    (3, 3): "ok",
    #   双胞胎（死于 U-5/日历日5）：U-1~U-4 全 ⚠（能力弱，不存）
    #   椎月（死于 U-6/日历日6）：U-1~U-5 全 ❌（D-23 被囚 20 年，不存）
    #   麦卡托（死于 U-7/日历日7）：U-5 ✅、U-6 ✅
    (7, 5): "ok",
    (7, 6): "ok",
    #   菅彦（死于 U-7）：U-1~U-6 全 ✅
    # ⚠️ 其中 5/6 两天已由上面麦卡托那段给出（键 (7,5)/(7,6) 相同、值同为 "ok"）⇒ ⛔ 别再重复写：
    #    dict 字面量的重复键会让后一行**静默覆盖**前一行（ruff F601；2026-10-28 实测本文件 2 处）。
    (7, 1): "ok",
    (7, 3): "ok",
    (7, 4): "ok",
    #   雾绘（死于 U-7）：U-1~U-6 全 ✅
    # 注：本表键是 (后案, 前案日)，麦卡托/菅彦/雾绘 同死于 U-7、可覆盖的前案相同 ⇒ 键合并即可（值都是 ok）。
    #   多侍摩（死于一月前）：仅设计者（设），所有前案
    (4, 1): "designer",
    (4, 3): "designer",
    (4, 4): "designer",
    (4, 5): "designer",
    (4, 6): "designer",
}

# 后案号 → 显示名（死者名）
LATER_DEAD_NAMES = {
    2: "畝傍", 3: "静马", 4: "多侍摩", 7: "U-7 死者（麦卡托/菅彦/雾绘）",
}
# 前案日历日 → 显示名
EARLIER_CASE_NAMES = {
    1: "U-1（伊都·有马）", 3: "U-2（畝傍）", 4: "U-3（静马）",
    5: "U-5（双子）", 6: "U-6（日纱＝椎月）",
}


def flatten():
    out = {}
    for (later, earlier), status in DEAD_RELAY_SOURCE.items():
        out[(later, earlier)] = {"status": status,
                                 "evidence": ["R22"] if status == "designer" else []}
    return out


def rpy_block():
    lines = ["    DEAD_RELAY_EDGES = {"]
    for (later, earlier) in sorted(flatten()):
        c = flatten()[(later, earlier)]
        ev = ", ".join('"%s"' % e for e in c["evidence"])
        lines.append(
            '        (%d, %d): {"status": "%s", "evidence": [%s]},'
            % (later, earlier, c["status"], ev)
        )
    lines.append("    }")
    return "\n".join(lines)


def extract_runtime():
    text = RUNTIME.read_text(encoding="utf-8")
    m = re.search(r"DEAD_RELAY_EDGES\s*=\s*\{(.*?)\n    \}\n", text, re.S)
    if not m:
        raise ValueError("找不到 DEAD_RELAY_EDGES 字典")
    return ast.literal_eval("{" + m.group(1) + "\n}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-rpy", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    generated = flatten()
    print("死者接力矩阵生成格数：%d（22.4 接力可行格）" % len(generated))

    if args.write_rpy:
        text = RUNTIME.read_text(encoding="utf-8")
        m = re.search(r"    DEAD_RELAY_EDGES = \{.*?\n    \}\n", text, re.S)
        if not m:
            raise ValueError("dead_relay.rpy 里找不到 DEAD_RELAY_EDGES")
        text = text[:m.start()] + rpy_block() + "\n" + text[m.end():]
        # 🔴 判据 35we：⛔ 用 write_text 默认行尾（Windows ⇒ CRLF），改走行尾自适应写盘
        wb_io.write_auto(str(RUNTIME), text, backup_tag="gendr")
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
        print("PASS: 运行时 DEAD_RELAY_EDGES 与生成器一致（%d 格）" % len(generated))
        return 0
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
