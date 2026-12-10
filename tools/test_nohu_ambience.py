# ============================================================================
# test_nohu_ambience.py —— 《鸦》DLC 探索环境音查表纯函数自证
# ----------------------------------------------------------------------------
# 出处：docs/02_系统设计/鸦DLC_野户村篇_探索氛围差分完善方案_20261109.md §5.2
#
# 判据（4 组，全部纯查表，⛔ 不跑真机）：
#   A 晴天各地点 × 时段 → 期望环境音名（对照 NOHU_AMBIENCE_MAP）
#   B 雨天盖过所有地点/时段 → 恒为 "rain"（天气优先级最高）
#   C 未知地点 → None（不崩、静默）
#   D 季节纪律：返回值永不等于 "cicada"（野户村篇=秋季，nohu_ending_main.rpy:187
#     "这个季节的水稻已经抽穗了" ⇒ ⛔ 全表不用 cicada）
#
# 阳性对照：直接构造反例（未知地点、空 map）证明查表函数有兜底不崩。
# 阴性对照：现役全部地点 × 4 时段 × 晴/雨 共 32 组合，断言全部命中期望值。
#
# ⛔ 不跑 renpy（沙箱无引擎）⇒ 把 nohu_ambience_for / NOHU_AMBIENCE_MAP 从
#   nohu_explore.rpy 里抠出来（正则抽取 init python 块内的定义），
#   用 exec 在隔离命名空间里运行；抽取失败即报 FAIL（不静默跳过）。
# ============================================================================

import sys
import os
import re

# 🔴 编码护栏（判据 35hk）
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPLORE_FILE = os.path.join(ROOT, "YYZA", "game", "systems", "nohu_explore.rpy")


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def extract_ambience_code(text):
    """从 nohu_explore.rpy 里抠出 NOHU_AMBIENCE_MAP + nohu_ambience_for。

    返回 (code_str, map_dict, func)。抽取失败返回 (None, None, None)。
    """
    # 抠 map（`NOHU_AMBIENCE_MAP = {` 到匹配的 `}`）
    m = re.search(r'NOHU_AMBIENCE_MAP\s*=\s*\{', text)
    if not m:
        return None, None, None
    start = m.start()
    # 数大括号平衡
    depth = 0
    end = start
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    map_code = text[start:end]

    # 抠 func（`def nohu_ambience_for(...):` 到下一个顶层 def）
    m2 = re.search(r'def nohu_ambience_for\s*\(', text)
    if not m2:
        return None, None, None
    fstart = m2.start()
    # 找下一个 `    def ` 或 `    # ----` 作为块尾
    next_def = re.search(r'\n    (?:def |# ----)', text[fstart + 10:])
    if next_def:
        fend = fstart + 10 + next_def.start()
    else:
        fend = len(text)
    func_code = text[fstart:fend]

    # 在隔离命名空间里 exec
    ns = {}
    exec(map_code, ns)          # noqa: S102 - 受控源码，仅本工程
    exec(func_code, ns)         # noqa: S102
    return map_code + "\n" + func_code, ns.get("NOHU_AMBIENCE_MAP"), ns.get("nohu_ambience_for")


def main():
    print("=" * 72)
    print("test_nohu_ambience · 探索环境音查表自证")
    print("=" * 72)

    text = read_text(EXPLORE_FILE)
    if not text:
        print("FAIL: 无法读取 %s" % EXPLORE_FILE)
        return 1

    _, amap, func = extract_ambience_code(text)
    if not amap or not func:
        print("FAIL: 抽取 NOHU_AMBIENCE_MAP / nohu_ambience_for 失败")
        return 1
    print("已抽取 NOHU_AMBIENCE_MAP（%d 个地点）" % len(amap))

    fail = 0
    places = list(amap.keys())
    times = ["早", "昼", "黄昏", "夜"]

    # ---- A 组：晴天各地点 × 时段 ----
    print("\n[A] 晴天：地点 × 时段 → 期望环境音")
    expectations = {
        # 水边（非夜） → stream；夜 → night_insects
        ("river", "早"): "stream",
        ("river", "昼"): "stream",
        ("river", "黄昏"): "stream",
        ("river", "夜"): "night_insects",
        ("heron_pond", "早"): "stream",
        ("heron_pond", "夜"): "night_insects",
        # 井 → water_well（任意时段）
        ("old_well", "早"): "water_well",
        ("old_well", "夜"): "water_well",
        ("ruin_well", "昼"): "water_well",
        # 室内 → indoor_air
        ("senbon", "早"): "indoor_air",
        ("senbon", "夜"): "indoor_air",
        ("storehouse", "昼"): "indoor_air",
        ("attic", "黄昏"): "indoor_air",
        # 村中屋外 早/昼 → wind；黄昏/夜 → night_insects
        ("village_in", "早"): "wind",
        ("village_in", "昼"): "wind",
        ("village_in", "黄昏"): "night_insects",
        ("village_in", "夜"): "night_insects",
        ("road_end", "早"): "wind",
        ("road_end", "夜"): "night_insects",
        ("backyard", "昼"): "wind",
        ("backyard", "夜"): "night_insects",
        ("ruin", "早"): "wind",
        ("ruin", "夜"): "night_insects",
        ("palace", "昼"): "wind",
        ("palace", "夜"): "night_insects",
    }
    a_pass = a_fail = 0
    for (p, t), expect in expectations.items():
        got = func(p, t, False)
        if got == expect:
            a_pass += 1
        else:
            a_fail += 1
            print("  ✗ (%s, %s) 期望 %r，得 %r" % (p, t, expect, got))
    print("  A 组：%d 通过 / %d 失败" % (a_pass, a_fail))
    fail += a_fail

    # ---- B 组：雨天盖过一切 ----
    print("\n[B] 雨天：任何地点/时段 → 恒为 'rain'")
    b_pass = b_fail = 0
    for p in places + ["nowhere", ""]:      # 含未知地点
        for t in times:
            got = func(p, t, True)
            if got == "rain":
                b_pass += 1
            else:
                b_fail += 1
                print("  ✗ (rain, %s, %s) 得 %r，应恒为 'rain'" % (p, t, got))
    print("  B 组：%d 通过 / %d 失败" % (b_pass, b_fail))
    fail += b_fail

    # ---- C 组：未知地点晴天 → None（静默，不崩）----
    print("\n[C] 未知地点晴天 → None")
    c_pass = c_fail = 0
    for p in ["nowhere", "", "senbon_kitchen", "headhouse"]:
        got = func(p, "昼", False)
        if got is None:
            c_pass += 1
        else:
            c_fail += 1
            print("  ✗ (%s, 昼) 得 %r，应 None" % (p, got))
    print("  C 组：%d 通过 / %d 失败" % (c_pass, c_fail))
    fail += c_fail

    # ---- D 组：季节纪律 —— 全表永不返回 cicada ----
    print("\n[D] 季节纪律：任何组合 → 永不 'cicada'")
    d_pass = d_fail = 0
    for p in places:
        for t in times:
            for rain in (False, True):
                got = func(p, t, rain)
                if got == "cicada":
                    d_fail += 1
                    print("  ✗ (%s, %s, rain=%s) 返回 'cicada'" % (p, t, rain))
                else:
                    d_pass += 1
    print("  D 组：%d 通过 / %d 失败" % (d_pass, d_fail))
    fail += d_fail

    # ---- 阳性对照：注入空 map，证明函数兜底不崩 ----
    print("\n[阳性对照] 注入空 map，函数应返回 None 而非崩")
    ns2 = {"NOHU_AMBIENCE_MAP": {}}
    # 重新 exec 函数体（它读全局 NOHU_AMBIENCE_MAP）
    m2 = re.search(r'def nohu_ambience_for\s*\(', text)
    fstart = m2.start()
    next_def = re.search(r'\n    (?:def |# ----)', text[fstart + 10:])
    func_body = text[fstart:fstart + 10 + (next_def.start() if next_def else 0)]
    exec(func_body, ns2)        # noqa: S102
    try:
        got = ns2["nohu_ambience_for"]("river", "昼", False)
        if got is None:
            print("  ✓ 空 map 下返回 None，未崩")
        else:
            print("  ✗ 空 map 下返回 %r，应 None" % got)
            fail += 1
    except Exception as e:      # noqa: BLE001
        print("  ✗ 空 map 下抛异常：%r" % (e,))
        fail += 1

    # ---- 汇总 ----
    print("\n" + "=" * 72)
    if fail == 0:
        print("PASS：4 组断言全过（A/B/C/D）＋ 阳性对照成立")
        return 0
    print("FAIL：%d 条断言未过" % fail)
    return 1


if __name__ == "__main__":
    sys.exit(main())
