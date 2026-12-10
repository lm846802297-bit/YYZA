# -*- coding: utf-8 -*-
"""gen_investigation_tests.py —— 从 INVESTIGATION_SITES 生成勘验热点逻辑层测试套件。

背景（2026-11-02）：
  真机 P 系列探针自动化（m05410 授权）。目标＝替代真人点 21+5 现场清单。
  UI 点击路径在测试框架里不通（10 次探针：click pos 不触发按钮 action；
  assert screen 是弱检查——has_screen() 只看屏幕定义是否存在）。
  但逻辑层已证可用（probe v2：直接调 investigation_hotspot_action → 收集 H16 ✓）。
  UI 点击机制此前已几何验证（0 重叠、120×120 居中、hotspot_pos 公式核对）。

  ⇒ 本生成器走**直接调用**路线：对每个现场的每个热点调
    investigation_hotspot_action(site_id, hs)，再 assert 预期状态变化。
    覆盖 14 现场 73 热点的逻辑层，确定性、可复现。

用法：
    python tools/gen_investigation_tests.py            # 生成到 YYZA/game/testcases_inv.rpy
    python tools/gen_investigation_tests.py --check    # 只校验数据可解析，不写盘

运行测试：
    renpy.exe "YYZA" test inv_all                      # 跑全部现场（testsuite）
    renpy.exe "YYZA" test hellgate_collect             # 跑单现场
"""

# -*- coding: utf-8 -*-
"""从 investigation_sites.rpy 提取 INVESTIGATION_SITES，生成勘验热点逻辑层测试套件。

用法：
    python tools/gen_investigation_tests.py --check   # 只校验数据可解析，不写盘
    python tools/gen_investigation_tests.py           # 生成 YYZA/game/testcases_inv.rpy
"""

import ast
import os
import sys

# 🔴 Windows 控制台 GBK：print 里的 ✅/❌ 会 UnicodeEncodeError（实测踩过）
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# 🔴 判据 35nq：写盘脚本必须有 --help 只读出口，且排在 stdout.reconfigure 之后
if "--help" in sys.argv or "-h" in sys.argv:
    print(__doc__ if __doc__ else "用法：python tools/gen_investigation_tests.py [--check]")
    sys.exit(0)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wb_io import write_checked  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "YYZA", "game", "data", "investigation_sites.rpy")
DST = os.path.join(ROOT, "YYZA", "game", "testcases_inv.rpy")


def extract_investigation_sites(src_text):
    """从 .rpy 文本提取 INVESTIGATION_SITES 字面量并 literal_eval。"""
    marker = "define INVESTIGATION_SITES = "
    idx = src_text.find(marker)
    if idx < 0:
        raise SystemExit("❌ 未找到 define INVESTIGATION_SITES")
    start = idx + len(marker)
    while start < len(src_text) and src_text[start] in " \t\r\n":
        start += 1
    if src_text[start] != "{":
        raise SystemExit("❌ INVESTIGATION_SITES 不是 dict 字面量")
    depth = 0
    i = start
    in_str = None
    while i < len(src_text):
        ch = src_text[i]
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == in_str:
                in_str = None
        elif ch in ('"', "'"):
            in_str = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    literal = src_text[start:i + 1]
    return ast.literal_eval(literal)


def is_real_site(value):
    """真现场：值是 dict 且含 hotspots 列表。伪键（ambient_anomaly）不是。"""
    return isinstance(value, dict) and isinstance(value.get("hotspots"), list)


def gen_testcase(site_id, site):
    """生成一个 testcase 的文本块。"""
    lines = []
    lines.append("")
    lines.append("# ---- 现场：{}（{} 个热点） ----".format(site_id, len(site["hotspots"])))
    lines.append("testcase {}_collect:".format(site_id))
    lines.append('    $ _inv_probe_collect("{}")'.format(site_id))

    clue_ids = []
    for hs in site["hotspots"]:
        hs_type = hs.get("type", "H")
        if hs_type in ("H", "R") and hs.get("clue_id") and not hs.get("revisit_only"):
            clue_ids.append(hs["clue_id"])
    for cid in clue_ids:
        lines.append('    assert eval "{}" in investigation_collected["{}"]'.format(cid, site_id))

    amb_ids = []
    for hs in site["hotspots"]:
        if hs.get("type") == "ambient" and not hs.get("locked") and not hs.get("revisit_only"):
            amb_ids.append(hs["id"])
    for aid in amb_ids:
        lines.append('    assert eval "{}" in ambient_seen["{}"]'.format(aid, site_id))

    for cid in site.get("required", []):
        lines.append('    assert eval "{}" in investigation_collected["{}"]'.format(cid, site_id))

    return "\n".join(lines)


HELPER = '''
init -1 python:
    def _inv_probe_collect(site_id):
        """直接调用 investigation_hotspot_action 收集该现场全部可收集热点。"""
        reset_investigation(site_id)
        for hs in INVESTIGATION_SITES[site_id].get("hotspots", []):
            hs_type = hs.get("type", "H")
            if hs_type in ("H", "R"):
                if hs.get("revisit_only"):
                    continue
                investigation_hotspot_action(site_id, hs)
            elif hs_type == "ambient":
                if hs.get("locked") or hs.get("revisit_only"):
                    continue
                investigation_hotspot_action(site_id, hs)
        return True
'''


def main():
    with open(SRC, "r", encoding="utf-8") as f:
        src_text = f.read()
    data = extract_investigation_sites(src_text)

    real_sites = {k: v for k, v in data.items() if is_real_site(v)}
    pseudo_keys = [k for k, v in data.items() if not is_real_site(v)]

    print("✅ 解析成功：顶层键 {} 个，真现场 {} 个，伪键 {}".format(
        len(data), len(real_sites), pseudo_keys))
    total_hs = sum(len(v["hotspots"]) for v in real_sites.values())
    print("   热点总数：{}".format(total_hs))

    if "--check" in sys.argv:
        return

    out = []
    out.append("# -*- coding: utf-8 -*-")
    out.append("# testcases_inv.rpy —— 勘验热点逻辑层测试套件（自动生成，勿手改）")
    out.append("#   生成器：tools/gen_investigation_tests.py")
    out.append("#   重生成：python tools/gen_investigation_tests.py")
    out.append("#")
    out.append("#   路线：直接调 investigation_hotspot_action（逻辑层），不走 UI 点击。")
    out.append("#   UI 点击机制已几何验证（0 重叠 / 120×120 居中 / hotspot_pos 公式）。")
    out.append(HELPER.rstrip("\n"))
    out.append("")
    out.append("testsuite global:")
    out.append("    before testcase:")
    out.append("        $ _test.transition_timeout = 0.05")
    out.append("        $ _test.timeout = 5.0")
    out.append('        if not screen "main_menu":')
    out.append("            run MainMenu(confirm=False)")
    out.append("    teardown:")
    out.append("        exit")

    for site_id in sorted(real_sites):
        out.append(gen_testcase(site_id, real_sites[site_id]))

    content = "\n".join(out) + "\n"

    # 🛑 判据 35hz/35ia：改用 wb_io.write_checked（快照→备份→原子写→校验→回滚）
    old_lines = 0
    if os.path.exists(DST):
        with open(DST, "r", encoding="utf-8") as f:
            old_lines = len(f.read().splitlines())
    new_lines = len(content.splitlines())
    write_checked(DST, content, "\n", expect_delta=new_lines - old_lines,
                  backup_tag="gen_inv_tests")
    print("✅ 已生成：{}".format(os.path.relpath(DST, ROOT)))
    print("   testcase 数：{}，断言行数：{}".format(
        len(real_sites), content.count("    assert eval")))


if __name__ == "__main__":
    main()
