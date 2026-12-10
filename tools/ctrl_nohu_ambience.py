# ============================================================================
# ctrl_nohu_ambience.py —— `test_nohu_ambience.py` 的阳性对照（判据 35u）
# ----------------------------------------------------------------------------
# 为什么必须有：元门禁判据 ②「每条 gate 都要有可跑的阳性对照」。
#   被测 `nohu_ambience_for(place, time, rain)` 是纯查表函数；本对照
#   复用 `extract_ambience_code()` 抽取逻辑，在临时沙箱文件里注入
#   含全 kind 分支的 map+func，跑完后按矩阵断言（⛔ 不碰真仓）。
#
# 对照矩阵（nohu_ambience_for 三参：place, time, rain）：
#   ① `clean_water_day`  river/昼/False  ⇒ "stream"（水边白天）
#   ② `clean_water_night` river/夜/False ⇒ "night_insects"
#   ③ `rain_priority`    river/昼/True   ⇒ "rain"（雨天盖过一切）
#   ④ `unknown_place`    nowhere/昼/False ⇒ None（未知地点不崩）
#   ⑤ `well`             old_well/昼/False ⇒ "water_well"
#   ⑥ `indoor`           house/夜/False   ⇒ "indoor_air"
#   ⑦ `outdoor_dusk`     field/黄昏/False ⇒ "night_insects"
#   ⑧ `outdoor_day`      field/昼/False   ⇒ "wind"
#
# 退出码：0＝对照成立；1＝有对照不符。
# ============================================================================

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

import importlib.util
import os
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "test_nohu_ambience.py")


def _load():
    spec = importlib.util.spec_from_file_location("_tgt_nohu_amb", TARGET)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# 注入用沙箱源码：含全部 kind 分支 + 未声明地点
_FAKE_SOURCE = '''init python:
    NOHU_AMBIENCE_MAP = {
        "river":     {"kind": "water"},
        "old_well":  {"kind": "well"},
        "house":     {"kind": "indoor"},
        "field":     {"kind": "outdoor"},
    }

    def nohu_ambience_for(place, time, rain):
        """mirror of real logic"""
        if rain:
            return "rain"
        info = NOHU_AMBIENCE_MAP.get(place)
        if info is None:
            return None
        kind = info.get("kind", "")
        if kind == "well":
            return "water_well"
        if kind == "indoor":
            return "indoor_air"
        if kind == "water":
            if time == "夜":
                return "night_insects"
            return "stream"
        if time in ("黄昏", "夜"):
            return "night_insects"
        return "wind"
'''


def main():
    tgt = _load()

    # 写沙箱文件，用被测的 extract 抽回函数
    fd, path = tempfile.mkstemp(suffix=".rpy", text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(_FAKE_SOURCE)
        text = open(path, encoding="utf-8").read()
    finally:
        try:
            os.unlink(path)
        except Exception:
            pass

    _, amap, func = tgt.extract_ambience_code(text)
    if func is None:
        print("🔴 对照不成立：extract_ambience_code 抽取失败（注入源码形态不符）")
        return 1

    results = []

    def expect(name, got, want):
        ok = (got == want)
        print("%s %s：got=%r（期望 %r）" % ("PASS" if ok else "FAIL", name, got, want))
        results.append((name, ok))

    expect("①water昼", func("river", "昼", False), "stream")
    expect("②water夜", func("river", "夜", False), "night_insects")
    expect("③rain优先", func("river", "昼", True), "rain")
    expect("④未知地点", func("nowhere", "昼", False), None)
    expect("⑤well", func("old_well", "昼", False), "water_well")
    expect("⑥indoor", func("house", "夜", False), "indoor_air")
    expect("⑦outdoor黄昏", func("field", "黄昏", False), "night_insects")
    expect("⑧outdoor昼", func("field", "昼", False), "wind")

    bad = [n for n, ok in results if not ok]
    print()
    if bad:
        print("🔴 对照不成立：%s" % bad)
        return 1
    print("✅ 对照成立：%d/%d（nohu_ambience_for 全 kind 分支＋rain 优先＋未知地点 None）"
          % (len(results), len(results)))
    return 0


# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

if __name__ == "__main__":
    sys.exit(main())
