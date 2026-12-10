# ============================================================================
# ctrl_nohu_bg_variants.py —— `check_nohu_bg_variants.py` 的阳性对照（判据 35u）
# ----------------------------------------------------------------------------
# 为什么必须有：元门禁判据 ②「每条 gate 都要有可跑的阳性对照」——
#   本器 `check()` 是纯函数（text, declared → 违规列表），可直接夹具注入，
#   不需要真仓 NOHU_SITES/images.rpy（沙箱无引擎也可跑）。
#
# 对照矩阵（全部走 `check()`，⛔ 不碰真仓）：
#   ① `clean`       合法键值（夜→已声明 image）       ⇒ 0 违规
#   ② `bad_key`     键 `夜里`（不在白名单）           ⇒ 命中并点名 `夜里`
#   ③ `bad_img`     值 `bg_nohu_nonexistent_image`    ⇒ 命中并点名该 image
#   ④ `empty`       空 sites 文本                     ⇒ 0 违规（不崩、空扫描面）
#   ⑤ `missing_img` 合法键但值是未声明 image           ⇒ 命中（与 ③ 同类不同名）
#
# 退出码：0＝对照成立；1＝有对照不符。
# ============================================================================

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "check_nohu_bg_variants.py")


def _load():
    spec = importlib.util.spec_from_file_location("_tgt_nohu_bg", TARGET)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    tgt = _load()
    declared = {"bg_nohu_heron_pond_dusk", "bg_nohu_village_day"}
    results = []

    def run(name, text, want_hits, expect_names=()):
        hits = tgt.check(text, declared)
        names = " ".join("%s|%s|%s" % (p, k, v) for p, k, v, _ in hits)
        ok = (len(hits) == want_hits
              and all(n in names for n in expect_names))
        print("%s %s：hits=%d（期望 %d）%s"
              % ("PASS" if ok else "FAIL", name, len(hits), want_hits,
                 ("｜点名命中=%s" % (expect_names,)) if expect_names else ""))
        results.append((name, ok))

    # ① clean
    run("①合法键值",
        '"heron_pond": {\n  "bg_variants": {\n    "夜": "bg_nohu_heron_pond_dusk",\n  },\n},',
        0)

    # ② bad_key
    run("②非法键（夜里）",
        '"heron_pond": {\n  "bg_variants": {\n    "夜里": "bg_nohu_heron_pond_dusk",\n  },\n},',
        1, ("夜里",))

    # ③ bad_img
    run("③未声明 image",
        '"heron_pond": {\n  "bg_variants": {\n    "夜": "bg_nohu_nonexistent_image",\n  },\n},',
        1, ("bg_nohu_nonexistent_image",))

    # ④ empty（扫描面空，不得假红）
    run("④空扫描面", "", 0)

    # ⑤ missing_img（合法键 + 未声明 image，同类不同名）
    run("⑤合法键未声明值",
        '"village": {\n  "bg_variants": {\n    "早": "bg_nohu_village_dawn",\n  },\n},',
        1, ("bg_nohu_village_dawn",))

    bad = [n for n, ok in results if not ok]
    print()
    if bad:
        print("🔴 对照不成立：%s" % bad)
        return 1
    print("✅ 对照成立：%d/%d（check() 判据有牙·阴性不误伤·空扫描面不假红）"
          % (len(results), len(results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
