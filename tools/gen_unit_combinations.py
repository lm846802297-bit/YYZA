#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_unit_combinations.py -- 从真相圣经 22.8/22.9 生成穷举组合数据

输出: YYZA/game/data/unit_combinations.rpy

数据源 (硬编码自真相圣经):
  - 22.8.2: 12 满覆盖二人组
  - 22.8.3: 3 robust=7/7 三人组 (T7-a/b/c)
  - 22.9.1: 12 (robust1=7, robust2=6) 四人组

🔴 2026-10-10 B7 裁定:
  - COVER 改按「22.2 在场者总表·严格 ✅」(曾漂移 5 处, 详见 COVER 注释)
  - 池改 = 10 人 (12 人名册 − 多侍摩「仅设计者」− 御诸「已死」) ⇒ 分母与圣经一致
  - total 改由池计算 (⛔ 禁硬编码字面量)
  - 22.9.1 四人组换掉 2 组含麦卡托的硬错组 (robust2 仅 5, 够不到 6)
"""
import os
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径
from pathlib import Path

import wb_io  # 同目录（sys.path[0]＝tools/）：行尾自适应的安全写盘（判据 35we）

ROOT = Path(__file__).parent.parent
OUTPUT = ROOT / "YYZA" / "game" / "data" / "unit_combinations.rpy"

# 角色 ID 映射 (unit_2d_matrices 的 0-11)
CHAR_NAMES = {
    0: "香月", 1: "木更津", 2: "麦卡托", 3: "多侍摩",
    4: "御诸", 5: "夕颜", 6: "雾绘", 7: "日纱位",
    8: "椎月", 9: "欣子", 10: "菅彦", 11: "宫古",
}

# 每个角色的 cover 集合 (能覆盖哪些单元 U-1 到 U-7, 仅计 ok)
# 来源: 22.2 全时刻在场者总表 (L10889-10900), 严格只计 ✅ (⚠/❌ 不计)
# 🔴 2026-10-10 B7 裁定: 本表曾与 22.2 漂移 5 处, 已按 22.2 严格 ✅ 回改。
#    ⛔ 权威源 = 圣经 22.2 表; 圣经 L11202 自述「宫古 = {2,4,5,6,7}」亦与此一致。
#    ⛔ 判据: 用本表可完整复现圣经 22.8/22.9 全部数字
#            (k=1:10/0 最大6/7; k=2:45/12; k=3:120/66/3; k=4:210/160/12)。
COVER = {
    0: {2, 3, 4, 5, 6},          # 香月: U-1 ❌在京都, U-7 ❌咖啡馆
    1: {2, 4, 7},                # 木更津: U-1 ❌在京都, U-3 ⚠当日离城, U-5 ❌已离城, U-6 ❌未归
    2: {5, 6},                    # 麦卡托: 窗口仅 U-5/U-6
    3: set(),                     # 多侍摩: 「设」= 仅设计者 (死于一月前), ⛔ 无 ✅ 机会项 → 不占格
    5: {1, 2, 3, 4, 5, 6},        # 夕颜: 缺 U-7 (U-7 ⚠互证)
    6: {1, 2, 3, 4, 5, 6},        # 雾绘: 缺 U-7 (U-7 ❌自刎)
    7: {1, 2, 3, 4, 5, 7},        # 日纱位: U-6 ⚠死者位
    8: set(),                     # 椎月: D-23 全 ❌ (被囚 20 年)
    9: set(),                     # 欣子: 终章登场 = 交付者, 非作案格
    10: {1, 2, 3, 4, 5, 6},       # 菅彦: 缺 U-7 (U-7 ❌本单元死)
    11: {2, 4, 5, 6, 7},          # 宫古: U-1 ⚠, U-3 ⚠; ✅ = U-2/U-4/U-5/U-6/U-7
}

# 可参与共犯的角色 (排除御诸 4)
# 🔴 2026-10-10: 池 = 10 人 = 12 人名册 − 多侍摩(仅设计者) − 御诸(三年前死)
#    ⇒ C(10,2)=45 / C(10,3)=120 / C(10,4)=210, 与圣经 22.8/22.9 分母一致。
#    椎月 8 / 欣子 9 cover = ∅, 保留在池中仅占组合数、不贡献覆盖 (与圣经口径同)。
ACTIVE_CHARS = [0, 1, 2, 5, 6, 7, 8, 9, 10, 11]  # 10 人


def compute_cover(combo):
    """计算组合的 cover 集合 (并集)"""
    result = set()
    for c in combo:
        result |= COVER.get(c, set())
    return result


def compute_robust(combo):
    r"""计算 robust1 = min_{p in T} cover(T \ {p})"""
    if len(combo) < 2:
        return 0
    min_cover = len(compute_cover(combo))
    for p in combo:
        remaining = [x for x in combo if x != p]
        cover = len(compute_cover(remaining))
        min_cover = min(min_cover, cover)
    return min_cover


def compute_robust2(combo):
    r"""计算 robust2 = min_{|S|=2} cover(T \ S)"""
    if len(combo) < 3:
        return 0
    min_cover = len(compute_cover(combo))
    import itertools
    for s in itertools.combinations(combo, 2):
        remaining = [x for x in combo if x not in s]
        cover = len(compute_cover(remaining))
        min_cover = min(min_cover, cover)
    return min_cover


def main():
    print("Generating unit_combinations data...")

    # 从真相圣经直接提取的组合
    # 22.8.2: 12 满覆盖二人组
    pairs_7 = [
        (0, 7),   # 香月x日纱
        (1, 5),   # 木更津x夕颜
        (1, 6),   # 木更津x雾绘
        (1, 10),  # 木更津x菅彦
        (2, 7),   # 麦卡托x日纱
        (5, 7),   # 夕颜x日纱
        (5, 11),  # 夕颜x宫古
        (6, 7),   # 雾绘x日纱
        (6, 11),  # 雾绘x宫古
        (7, 10),  # 日纱x菅彦
        (7, 11),  # 日纱x宫古
        (10, 11), # 菅彦x宫古
    ]

    # 22.8.3: 3 robust=7/7 三人组 (T7-a/b/c)
    triples_robust = [
        (5, 7, 11),  # T7-a: 夕颜x日纱x宫古
        (6, 7, 11),  # T7-b: 雾绘x日纱x宫古
        (10, 7, 11), # T7-c: 菅彦x日纱x宫古
    ]

    # 22.9.1: 12 (robust1=7, robust2=6) 四人组
    # 🔴 2026-10-10 B7 裁定: 旧表含 2 组硬错 —— 麦卡托x夕颜x日纱x宫古 / 麦卡托x雾绘x日纱x宫古
    #    根因: 麦卡托 cover={5,6} ∪ 宫古 cover={2,4,5,6,7} = {2,4,5,6,7} 只有 5/7 ⇒ robust2 ≤ 5, 够不到 6。
    #    ⛔ 已按「22.2 严格 ✅」程序化穷举重算, 换成下列 12 组 (恒定成员仍是日纱位 7)。
    #    (旧表中含麦卡托的 2 组被换为: 香月x木更津x夕颜x日纱 / 香月x木更津x雾绘x日纱 /
    #     香月x木更津x日纱x菅彦 / 木更津x夕颜x雾绘x日纱 / 木更津x夕颜x日纱x菅彦 /
    #     木更津x雾绘x日纱x菅彦 中的对应组)
    quads_robust = [
        (0, 1, 5, 7),   # 香月x木更津x夕颜x日纱位
        (0, 1, 6, 7),   # 香月x木更津x雾绘x日纱位
        (0, 1, 7, 10),  # 香月x木更津x日纱位x菅彦
        (0, 5, 7, 11),  # 香月x夕颜x日纱位x宫古
        (0, 6, 7, 11),  # 香月x雾绘x日纱位x宫古
        (0, 7, 10, 11), # 香月x日纱位x菅彦x宫古
        (1, 5, 6, 7),   # 木更津x夕颜x雾绘x日纱位
        (1, 5, 7, 10),  # 木更津x夕颜x日纱位x菅彦
        (1, 6, 7, 10),  # 木更津x雾绘x日纱位x菅彦
        (5, 6, 7, 11),  # 夕颜x雾绘x日纱位x宫古
        (5, 7, 10, 11), # 夕颜x日纱位x菅彦x宫古
        (6, 7, 10, 11), # 雾绘x日纱位x菅彦x宫古
    ]

    # 计算统计
    # 🔴 2026-10-10: total 由池计算 (⛔ 禁硬编码字面量 —— B7 根因: 池 10→9 时分母未跟着变)
    import itertools as _it
    stats = {
        "pairs_total": len(list(_it.combinations(ACTIVE_CHARS, 2))),
        "pairs_cover7": len(pairs_7),
        "triples_total": len(list(_it.combinations(ACTIVE_CHARS, 3))),
        "triples_cover7": sum(1 for c in _it.combinations(ACTIVE_CHARS, 3)
                              if len(compute_cover(c)) == 7),
        "triples_robust7": len(triples_robust),
        "quads_total": len(list(_it.combinations(ACTIVE_CHARS, 4))),
        "quads_cover7": sum(1 for c in _it.combinations(ACTIVE_CHARS, 4)
                            if len(compute_cover(c)) == 7),
        "quads_robust76": len(quads_robust),
    }

    # 生成 RPY 文件
    generate_rpy(pairs_7, triples_robust, quads_robust, stats)

    print(f"Generated: {OUTPUT}")
    print(f"  Pairs (cover=7): {stats['pairs_cover7']}")
    print(f"  Triples (robust=7): {stats['triples_robust7']}")
    print(f"  Quads (robust1=7, robust2=6): {stats['quads_robust76']}")
    print("Done!")


def generate_rpy(pairs_7, triples_robust, quads_robust, stats):
    """生成 RPY 数据文件"""
    lines = []
    lines.append("# ============================================================================")
    lines.append("# data/unit_combinations.rpy -- 文件 22.8/22.9 共犯穷举组合数据层")
    lines.append("# ============================================================================")
    lines.append("# 定位: 真相圣经 6.3 文件 22 · 22.8/22.9 的运行时接口")
    lines.append("#   - 22.8: 三人共犯穷举 (C(10,3)=120 组)")
    lines.append("#   - 22.9: 四人共犯穷举 (C(10,4)=210 组)")
    lines.append("# 数据源: tools/gen_unit_combinations.py 从真相圣经生成 (勿手改)")
    lines.append("# 2026-09-29 更新: 宫古 U-2 已升 ok (cover 5/7), 穷举结果已重算")
    lines.append("# ============================================================================")
    lines.append("")
    lines.append("init -1 python:")
    lines.append("")
    lines.append("    # 角色 ID -> 显示名 (与 unit_2d_matrices 同源)")
    lines.append("    COMBO_NAMES = {")
    for cid, name in CHAR_NAMES.items():
        lines.append(f"        {cid}: \"{name}\",")
    lines.append("    }")
    lines.append("")
    lines.append("    # 可参与共犯的角色 (排除御诸, 椎月, 欣子)")
    lines.append(f"    COMBO_ACTIVE_CHARS = {ACTIVE_CHARS}")
    lines.append("")
    lines.append("    # 每个角色的 cover 集合 (能覆盖哪些单元 U-1 到 U-7, 仅计 ok)")
    lines.append("    COMBO_COVER = {")
    for cid in ACTIVE_CHARS:
        units = sorted(COVER[cid])
        lines.append(f"        {cid}: {units},")
    lines.append("    }")
    lines.append("")

    # 12 满覆盖二人组
    lines.append("    # -- 22.8.2 满覆盖二人组 (cover=7/7) --")
    lines.append("    COMBO_PAIRS_7 = [")
    for combo in pairs_7:
        names = "x".join(CHAR_NAMES[c] for c in combo)
        lines.append(f"        ({', '.join(str(c) for c in combo)}),  # {names}")
    lines.append("    ]")
    lines.append("")

    # 3 robust=7/7 三人组
    lines.append("    # -- 22.8.3 抗单点失效三人组 (robust=7/7) --")
    lines.append("    COMBO_TRIPLES_ROBUST = [")
    for combo in triples_robust:
        names = "x".join(CHAR_NAMES[c] for c in combo)
        lines.append(f"        ({', '.join(str(c) for c in combo)}),  # {names}")
    lines.append("    ]")
    lines.append("")

    # 66 满覆盖三人组 (仅存储数量)
    lines.append(f"    # -- 22.8.2 满覆盖三人组数量 (cover=7/7) --")
    lines.append(f"    COMBO_TRIPLES_7_COUNT = {stats['triples_cover7']}")
    lines.append("")

    # 12 (robust1=7, robust2=6) 四人组
    lines.append("    # -- 22.9.1 四人组 (robust1=7, robust2=6) --")
    lines.append("    COMBO_QUADS_ROBUST = [")
    for combo in quads_robust:
        names = "x".join(CHAR_NAMES[c] for c in combo)
        lines.append(f"        ({', '.join(str(c) for c in combo)}),  # {names}")
    lines.append("    ]")
    lines.append("")

    # 160 满覆盖四人组 (仅存储数量)
    lines.append(f"    # -- 22.9.1 满覆盖四人组数量 (cover=7/7) --")
    lines.append(f"    COMBO_QUADS_7_COUNT = {stats['quads_cover7']}")
    lines.append("")

    # 查询接口
    lines.append("    # -- 查询接口 --")
    lines.append("")
    lines.append("    def combo_names():")
    lines.append("        \"\"\"返回角色名映射。\"\"\"")
    lines.append("        return dict(COMBO_NAMES)")
    lines.append("")
    lines.append("    def combo_pairs_7():")
    lines.append("        \"\"\"返回 12 满覆盖二人组。\"\"\"")
    lines.append("        return list(COMBO_PAIRS_7)")
    lines.append("")
    lines.append("    def combo_triples_robust():")
    lines.append("        \"\"\"返回 3 robust=7/7 三人组。\"\"\"")
    lines.append("        return list(COMBO_TRIPLES_ROBUST)")
    lines.append("")
    lines.append("    def combo_quads_robust():")
    lines.append("        \"\"\"返回 12 (robust1=7, robust2=6) 四人组。\"\"\"")
    lines.append("        return list(COMBO_QUADS_ROBUST)")
    lines.append("")
    lines.append("    def combo_stats():")
    lines.append("        \"\"\"返回穷举统计。\"\"\"")
    lines.append("        return {")
    lines.append(f"            \"pairs_total\": {stats['pairs_total']},")
    lines.append(f"            \"pairs_cover7\": {stats['pairs_cover7']},")
    lines.append(f"            \"triples_total\": {stats['triples_total']},")
    lines.append(f"            \"triples_cover7\": {stats['triples_cover7']},")
    lines.append(f"            \"triples_robust7\": {stats['triples_robust7']},")
    lines.append(f"            \"quads_total\": {stats['quads_total']},")
    lines.append(f"            \"quads_cover7\": {stats['quads_cover7']},")
    lines.append(f"            \"quads_robust76\": {stats['quads_robust76']},")
    lines.append("        }")
    lines.append("")
    lines.append("    def combo_kg_context(player_text, revealed_units=None):")
    lines.append("        \"\"\"AI knowledge injection for conspiracy queries.\"\"\"")
    lines.append("        if revealed_units is None:")
    lines.append("            revealed_units = []")
    lines.append("        hits = []")
    lines.append("        if \"共犯\" in player_text or \"团伙\" in player_text or \"几人\" in player_text:")
    lines.append("            # Match the notebook's week-two gate: exposing the full co-conspirator")
    lines.append("            # enumeration during a first playthrough gives away its structure.")
    lines.append("            if not check_week2_unlocked():")
    lines.append("                return \"\"")
    lines.append("            stats = combo_stats()")
    lines.append("            hits.append(")
    lines.append("                \"【共犯穷举·结构知识】二人组共 {pairs_total} 组，其中满覆盖 {pairs_cover7} 组；\"")
    lines.append("                \"三人组共 {triples_total} 组，其中满覆盖 {triples_cover7} 组\"")
    lines.append("                \"（抗单点失效者仅 {triples_robust7} 组）；\"")
    lines.append("                \"四人组共 {quads_total} 组，其中满覆盖 {quads_cover7} 组\".format(**stats)")
    lines.append("            )")
    lines.append("        return \"；\".join(hits) if hits else \"\"")

    content = "\n".join(lines)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    # 🔴 判据 35we：⛔ 用 open(...,'w') 的平台默认行尾（Windows ⇒ CRLF）；行尾自适应写盘
    wb_io.write_auto(str(OUTPUT), content, backup_tag="genuc")

    print(f"Lines: {len(lines)}")


if __name__ == "__main__":
    guard()   # 🔴 判据 36as
    main()
