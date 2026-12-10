# -*- coding: utf-8 -*-
"""派生「H 线索 → 案件日」映射，并产出 `YYZA/game/data/clue_days.rpy`。

依据（权威且自动可核）：**剧本文件名本身编码了游戏第几天**——
`script/d0_detective.rpy` / `d1_arrival.rpy` / `d1b_ch3.rpy` / `d2_encounter.rpy` …
一个 H 线索落在哪个 d*.rpy 里被 `add_clue("Hxx")` 添加，它就属于那一天。
（2026-09-17 实测：51 个 H 编号全部**恰好落一天**，无歧义；序章 d0 得 H24–H28 信件簇，
与 data/clue_relations.rpy 的注释「信件簇（序章 d0）」逐条吻合。）

勘验热点数据驱动的线索也纳入归属：读取 `INVESTIGATION_SITES` 与 `INVESTIGATION_MAP`，
以对应现场卡片首次可进入的日期补足没有静态 `add_clue` 调用的 H 线索。

同时定义**按日配色**（唯一来源；资产生成器 `gen_graph_ui_assets.py` 会 import 本模块）：
色相沿「序章冷 → 中期金 → 后期赤」推进，既给出分组结构，又不脱离暗金哥特底调。

用法：
    python tools/gen_clue_days.py            # 重新派生并写盘
    python tools/gen_clue_days.py --check    # 只校验是否漂移（漂移则退出码 1）
"""

import ast
import glob
import io
import os
import re
import sys

from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径

# 🔴 2026-10-11 修：本块原置于 imports **之前**（批量补 reconfigure 提交 e38fd9d 引入）
#   ⇒ module 级 `sys.stdout` 触发 `NameError: name 'sys' is not defined`（import 期即崩）。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
OUT = os.path.join(GAME, "data", "clue_days.rpy")

# ---- 按日配色（RGB）＋ 图例标签（用汉字，与项目「不加计数」的 UI 口径一致）----
DAY_COLORS = {
    0: (111, 127, 147),   # 序章：冷灰蓝
    1: (138, 122, 82),    # 第 1 天：暗金
    2: (156, 138, 78),
    3: (176, 154, 76),
    4: (194, 168, 84),    # 第 4 天：金（中点最亮）
    5: (201, 154, 72),
    6: (194, 129, 62),    # 第 6 天：橙金
    7: (176, 106, 58),    # 第 7 天：赭
    8: (143, 90, 69),     # 第 8 天：赤褐
    9: (126, 110, 132),   # 终章（epilogue 挂载的线索）：冷紫灰，与序章冷蓝首尾呼应
}
DAY_LABEL = {0: "序", 1: "一", 2: "二", 3: "三", 4: "四",
             5: "五", 6: "六", 7: "七", 8: "八", 9: "终"}

# H 类 ID 两种写法：标准号 Hnn（clues.rpy 附 C）＋ epilogue 的合成号 `H_说明性中文`
PAT = re.compile(r'add_clue\(\s*["\']([^"\']+)["\']')
HID = re.compile(r'^(H\d+|H_.+)$')
# 非 d 前缀剧本 → 归属天（epilogue 在 d8 之后，单独记作第 9 天「终章」）
FILE_DAY = {"epilogue.rpy": 9}


def _day_of(base):
    """剧本文件名 → 案件日；不承载线索的脚本返回 None。"""
    m = re.match(r"d(\d+)", base)
    if m:
        return int(m.group(1))
    return FILE_DAY.get(base)


def _load_data_table(filename, table_name):
    """Parse a literal Ren'Py define table from a data file."""
    path = os.path.join(GAME, "data", filename)
    source = io.open(path, encoding="utf-8", errors="replace").read()
    # These files contain Python literal tables. Strip Ren'Py top-level markers,
    # then let Python parse nesting and literal values instead of guessing with regex.
    source = re.sub(r"(?m)^\s*init\s+offset\s*=\s*-?\d+\s*$", "", source)
    source = re.sub(r"(?m)^define\s+", "", source)
    tree = ast.parse(source, filename=path)
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if any(isinstance(target, ast.Name) and target.id == table_name
               for target in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError("{} has no literal table {}".format(filename, table_name))


def _investigation_clue_days():
    """Return first accessible days for H clues granted by investigation hotspots."""
    sites = _load_data_table("investigation_sites.rpy", "INVESTIGATION_SITES")
    day_map = _load_data_table("investigation_map.rpy", "INVESTIGATION_MAP")

    site_days = {}
    for map_day, cards in day_map.items():
        match = re.match(r"^d(\d+)$", str(map_day))
        if not match:
            continue
        listed_day = int(match.group(1))
        for card in cards:
            site_id = card.get("site_id") or card.get("id")
            if not site_id:
                continue
            first_day = max(listed_day, int(card.get("earliest_day", 1)))
            site_days[site_id] = min(site_days.get(site_id, first_day), first_day)

    clue_days = {}
    unmapped_sites = set()
    for site_id, site in sites.items():
        for hotspot in site.get("hotspots", []):
            cid = hotspot.get("clue_id")
            if not isinstance(cid, str) or not HID.match(cid):
                continue
            if site_id not in site_days:
                unmapped_sites.add(site_id)
                continue
            first_day = site_days[site_id]
            clue_days[cid] = min(clue_days.get(cid, first_day), first_day)

    if unmapped_sites:
        raise ValueError("H clue hotspots have no investigation-map card: {}".format(
            ", ".join(sorted(unmapped_sites))))
    return clue_days


def derive():
    """扫剧本目录，返回 ({cid: 所属天}, {cid: {出现过的天}})。

    一个 cid 可能出现在多天，两种成因（2026-09-17 实测）：
      · 同文本重复登记（防御性 add_clue，幂等空转为 no-op）——H29：d1b_ch3 + d2_encounter
      · 后续天以更丰富文本再登记——H30：d1b_ch3(三章) + d3_amine(五章) + d6_kagamigi(七章)
    无论哪种，**玩家「拿到」该线索的时刻＝最早那天**（首次进入 `collected`），故取 min。
    """
    seen = {}
    files = []
    for sub in ("script", "systems", "data"):
        files += glob.glob(os.path.join(GAME, sub, "**", "*.rpy"), recursive=True)
    for p in sorted(files):
        if ".bak" in p:
            continue
        try:
            s = io.open(p, encoding="utf-8", errors="replace").read()
        except IOError:
            continue
        day = _day_of(os.path.basename(p))
        if day is None:
            continue
        for line in s.splitlines():
            # 跳过被注释掉的登记（现场保留、勿复活的那种）
            if line.lstrip().startswith("#"):
                continue
            for cid in PAT.findall(line):
                if not HID.match(cid):
                    continue
                seen.setdefault(cid, set()).add(day)
    # Investigation hotspots grant clues through collect_investigation_clue(),
    # so they do not contain add_clue("Hxx") calls. Include their first map day.
    for cid, day in _investigation_clue_days().items():
        seen.setdefault(cid, set()).add(day)
    multi = {c: sorted(v) for c, v in seen.items() if len(v) > 1}
    return {c: min(v) for c, v in seen.items()}, multi


def render(days):
    lines = [
        "# ============================================================================",
        "# data/clue_days.rpy —— H 线索 → 案件日（**生成文件，勿手改**）",
        "# ----------------------------------------------------------------------------",
        "# 生成：`python tools/gen_clue_days.py`（漂移检测：`--check`）",
        "# 来源：剧本登记 `add_clue(\"Hxx\")` 的 d*.rpy 天数，以及勘验热点现场卡首次可进入日——",
        "#       均从游戏源码与数据表派生，不依赖人工登记。",
        "# 用途：复盘线索图（systems/replay.rpy）节点按案件日分组着色 + 图例。",
        "# init offset = -9：与 clues.rpy 同阶（define 在 init 期求值）。",
        "# ============================================================================",
        "init offset = -9",
        "",
        "## 案件日标签（图例用；序章＝0）",
        "define CLUE_DAY_LABEL = {" +
        ", ".join("%d: \"%s\"" % (d, DAY_LABEL[d]) for d in sorted(DAY_LABEL)) + "}",
        "",
        "## 按日配色（与 ui_graph_node_d{day}_*.png 资产同源；改色须同步重跑资产脚本）",
        "define CLUE_DAY_COLORS = {" +
        ", ".join("%d: \"#%02x%02x%02x\"" % (d, DAY_COLORS[d][0], DAY_COLORS[d][1],
                                           DAY_COLORS[d][2]) for d in sorted(DAY_COLORS)) + "}",
        "",
        "## H 线索所属案件日",
        "define CLUE_DAYS = {",
    ]
    cur_day = None
    for cid in sorted(days, key=lambda c: (days[c], c)):
        d = days[cid]
        if d != cur_day:
            lines.append("    # ---- {} ----".format(
                "序章" if d == 0 else
                ("终章（epilogue 挂载）" if d == 9 else "第 {} 天".format(d))))
            cur_day = d
        lines.append("    \"{}\": {},".format(cid, d))
    lines.append("}")
    lines.append("")
    return "\n".join(lines)


def main(argv):
    guard(("--check", "--help", "-h"))   # 判据 36as：⛔ 未知参数不得静默落进写盘路径
    if "--help" in argv or "-h" in argv:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check = "--check" in argv
    days, multi = derive()
    if not days:
        print("未派生出任何 H 线索——检查剧本目录与正则")
        return 1
    body = render(days)
    old = None
    if os.path.isfile(OUT):
        old = io.open(OUT, encoding="utf-8", newline="").read().replace("\r\n", "\n")
    by_day = {}
    for cid, d in days.items():
        by_day.setdefault(d, []).append(cid)
    print("派生 H 线索 {} 条，覆盖 {} 天：".format(len(days), len(by_day)))
    for d in sorted(by_day):
        print("  第 {:<2} 天（{}）：{}".format(
            d, DAY_LABEL.get(d, "?"), " ".join(sorted(by_day[d]))))
    if multi:
        print("  说明：{} 条跨天出现，取**最早那天**为归属：".format(len(multi)))
        for cid in sorted(multi):
            print("    {} 出现于 {} → 归属第 {} 天".format(
                cid, multi[cid], days[cid]))
    if check:
        if old == body:
            print("[PASS] 与磁盘上的 clue_days.rpy 一致（无漂移）")
            return 0
        print("[FAIL] 磁盘文件与重新派生的结果不一致 → 跑 `python tools/gen_clue_days.py` 刷新")
        return 1
    with io.open(OUT, "w", encoding="utf-8", newline="") as f:
        f.write(body)
    print("已写入 {}".format(OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
