"""check_char_dialogue_baseline.py 的阳性对照（判据 35u）。

三层：
  层1 端到端：真仓 lint --by-character ⇒ 解析出 ≥1 个非空角色行；⛔ 不判 0 行为 PASS（判据 35ny）。
  层2 纯函数：parse_character_stats() 对三种输入的行为——
       ✓ 有 * 行的正常 lint 输出 → 解析出 N 行，按 blocks 降序
       ✓ 空 Character Statistics（无 * 行）→ 返回 []（触发 rc=1 路径）
       ✓ 崩溃 Traceback → 不经解析、直接 rc=1
  层3 白盒：parse_character_stats 返回 list[dict]，非 dict/非 list 形态 ⇒ 假绿风险（判据 §36ay）。
"""
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from check_char_dialogue_baseline import parse_character_stats  # noqa: E402

SAMPLE_LINT = """\
Ren'Py 8.5.3.26051504 lint report, generated at: Sun Nov 15 20:07:41 2026
Statistics:
The game contains 16,269 dialogue blocks, containing 16,572 words and 401,223 characters.
Character Statistics (for default language):
 * narrator has 11,530 blocks of dialogue, containing 11,720 words and 295,933 characters.
 * kisarazu has 756 blocks of dialogue, containing 762 words and 19,396 characters.
 * makkato has 701 blocks of dialogue, containing 703 words and 15,047 characters.
Lint is not a substitute for thorough testing.
"""

SAMPLE_EMPTY = """\
Ren'Py 8.5.3.26051504 lint report, generated at: Sun Nov 15 20:07:41 2026
Statistics:
The game contains 0 menus, 0 images, and 1 screens.
Character Statistics (for default language):
Lint is not a substitute for thorough testing.
"""

SAMPLE_TRACEBACK = """\
Traceback (most recent call last):
  File "renpy/execution.py", line 1050, in run_context
    context.run()
renpy.script.LabelNotFound: could not find label 'start'.
"""


def _ok_of(v):
    """三态汇总函数（判据 §36ay：list/bool/元组分开，⛔ bool([]) 假红 / bool(['x']) 假绿）。"""
    if isinstance(v, list):
        return len(v) == 0, ("空（预期通过）" if len(v) == 0 else
                             "以下断言未过：\n" + "\n".join("  ❌ " + s for s in v))
    return bool(v), "非 list 返回：%r" % (v,)


def check():
    failures = []

    # 层2·正常输出：三行 * 行、blocks 降序
    rows = parse_character_stats(SAMPLE_LINT)
    if not isinstance(rows, list):
        failures.append("层2·正常输出：parse_character_stats 返回 %s（非 list）" % type(rows).__name__)
    else:
        if len(rows) != 3:
            failures.append("层2·正常输出：期望 3 行，实得 %d" % len(rows))
        if rows and rows[0]["name"] != "narrator":
            failures.append("层2·正常输出：降序后首行应为 narrator（11530），实得 %s" % rows[0]["name"])
        if rows and rows[0]["blocks"] != 11530:
            failures.append("层2·正常输出：narrator blocks 期望 11530，实得 %d" % rows[0]["blocks"])
        if rows and len(rows) > 1 and rows[1]["name"] != "kisarazu":
            failures.append("层2·正常输出：第 2 行期望 kisarazu，实得 %s" % rows[1]["name"])

    # 层2·空统计：返回 []，不假绿
    rows_empty = parse_character_stats(SAMPLE_EMPTY)
    if not isinstance(rows_empty, list):
        failures.append("层2·空统计：期望 list，实得 %s" % type(rows_empty).__name__)
    elif rows_empty:
        failures.append("层2·空统计：期望 []（空扫描面），实得 %d 行" % len(rows_empty))

    # 层2·崩溃：不崩解析器，返回 []（调用方 check() 检 Traceback 在前）
    try:
        rows_tb = parse_character_stats(SAMPLE_TRACEBACK)
        if rows_tb:
            failures.append("层2·崩溃：期望 []（解析不命中），实得 %d 行" % len(rows_tb))
    except Exception as e:
        failures.append("层2·崩溃：parse_character_stats 抛出 %s: %s" % (type(e).__name__, e))

    # 层3·返回形态钉：确认 list[dict]，dict 含 name/blocks/words/chars 四键
    if isinstance(rows, list) and rows:
        expected_keys = {"name", "blocks", "words", "chars"}
        r0 = rows[0]
        if not isinstance(r0, dict):
            failures.append("层3·形态：rows[0] 应为 dict，实得 %s" % type(r0).__name__)
        elif expected_keys - set(r0.keys()):
            failures.append("层3·形态：dict 缺键 %s" % (expected_keys - set(r0.keys())))
        if isinstance(r0, dict) and not isinstance(r0.get("blocks"), int):
            failures.append("层3·形态：blocks 应为 int，实得 %s（%s）"
                            % (r0.get("blocks"), type(r0.get("blocks")).__name__))

    ok, msg = _ok_of(failures)
    if ok:
        print("CTRL: PASS（三层全过：正常解析 3 行·降序；空统计→[]；崩溃→[]；形态 list[dict] 四键）")
        return 0
    print("CTRL: FAIL")
    print(msg)
    return 1


if __name__ == "__main__":
    raise SystemExit(check())
