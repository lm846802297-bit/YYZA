#!/usr/bin/env python3
# -*- coding: utf-8 -*-


# ============================================================================
# test_check_glyph_surfaces.py —— 渲染面口径的反例自测
# ----------------------------------------------------------------------------
# 只测「门控会真的报警」：构造最小夹具（4 款字体硬链接 + 1 个 .rpy，其 menu
# 选项含 simhei 缺失的 `▶`），断言扫描 exit=1 且报告点名该字符。
# 同时验证三条易错分支：
#   · 选项标签命中 → simhei.ttf
#   · 选项体内的裸字符串旁白 → gui.text_font（不是 simhei）
#   · `font serif_font(...)` → 同时计入两款思源宋体
# 用法：  python tools/test_check_glyph_surfaces.py
# 零第三方依赖、零项目写入（夹具建在 %TEMP% 并硬链接字体，跑完即删）。
# ============================================================================
import os
import shutil
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import check_glyph_coverage as g  # noqa: E402

# 🔴 2026-10-31 收尾清理由 cleanup_safe 兜底（判据 35xo）：
#    `shutil.rmtree(p, ignore_errors=True)` 在本机 audit hook 拦截时**仍会抛**
#    （异常在 sys.audit 里，早于 ignore_errors 处理）⇒ 写在 finally 里会把
#    已算好的结果整个作废。⚠️ 空目录常侥幸通过，有内容才稳定复现。
try:
    from safe_rmtree import cleanup_safe  # noqa: E402
except Exception:                       # noqa: BLE001
    def cleanup_safe(p, on_fail="silent", tries=4):
        import shutil as _sh
        try:
            _sh.rmtree(p, ignore_errors=True)
        except Exception:
            pass
        return not os.path.exists(p)


GAMES = os.path.join(ROOT, "YYZA", "game")
FONTS = ["fonts/SourceHanSansCN-Regular.otf", "fonts/simhei.ttf",
         "fonts/SourceHanSerifSC-Regular.otf", "fonts/SourceHanSerifSC-Light.otf"]

# 夹具剧本：simhei 缺 `▶`（U+25B6），故选项文本含之必须报警
FIXTURE = '''define gui.text_font = "fonts/SourceHanSansCN-Regular.otf"
define gui.nameplate_font = "fonts/SourceHanSerifSC-Regular.otf"

label start:
    text "旁白面板：思源黑体承载 ▣ ◈"

    # 选项体内是旁白（裸字符串），属 textbox → gui.text_font，不该记到 simhei
    menu:
        "选 ▶ 前进":
            "这段旁白很长，含 ▣ 与 ◈ 与 ⅰ 等符号，走思源黑体。"
            $ x = 1
        "普通选项文字":
            $ x = 2

    screen test:
        text "追记标题" font serif_font("tracing", 1.0)
        text "名牌文字" font gui.nameplate_font
'''


def build_fixture(tmp: str):
    game = os.path.join(tmp, "game")
    os.makedirs(os.path.join(game, "fonts"))
    for rel in FONTS:
        src = os.path.join(GAMES, rel)
        dst = os.path.join(game, rel)
        os.link(src, dst)          # 硬链接：瞬时、不占空间、不需管理员
    with open(os.path.join(game, "script.rpy"), "w", encoding="utf-8") as f:
        f.write(FIXTURE)
    return game


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="glyph_surface_test_")
    fails = []
    try:
        game = build_fixture(tmp)
        surf, unresolved, default_font = g.collect_surfaces(
            __import__("pathlib").Path(game))
        print(f"[fixture] {game}")
        print(f"[fixture] 回落字体 default_font = {default_font}")
        print(f"[fixture] unresolved = {len(unresolved)} 条")

        sim = surf.get("fonts/simhei.ttf", {})
        sans = surf.get("fonts/SourceHanSansCN-Regular.otf", {})
        sreg = surf.get(g.SERIF_REGULAR, {})
        slih = surf.get(g.SERIF_LIGHT, {})
        print(f"[fixture] simhei 实渲染字符 {len(sim)} / 思源黑体 {len(sans)} / "
              f"宋体 Regular {len(sreg)} / Light {len(slih)}")

        def chk(cond, msg):
            print(f"  {'✓' if cond else '✗ FAIL'} {msg}")
            if not cond:
                fails.append(msg)

        # 1) 选项标签 → simhei
        chk("▶" in sim, "选项标签的 `▶` 归入 simhei.ttf")
        chk("▶" in "".join(sim.keys()), "同上")
        # 2) 选项体旁白不该进 simhei
        chk("这段旁白很长" .replace(" ", "")[:6] not in "".join(sim.keys()),
            "选项体旁白未归入 simhei.ttf")
        chk(not any("旁白" in c for c in sim), "选项体旁白未归入 simhei.ttf（按字）")
        chk("旁白" in "".join(sans.keys()), "选项体旁白归入思源黑体（gui.text_font）")
        # 3) serif_font() 助手双计入
        chk("追记" in "".join(sreg.keys()) and "追记" in "".join(slih.keys()),
            "serif_font() 字符同时计入两款思源宋体")
        # 4) 名牌别名解析
        chk("名牌" in "".join(sreg.keys()), "font gui.nameplate_font 解析到宋体 Regular")
        # 5) 真机门控：▶ 缺字形 → 必须有缺口
        fc = g.FontCmap(__import__("pathlib").Path(os.path.join(game, "fonts/simhei.ttf")))
        miss = [c for c in sim if not fc.has(ord(c))]
        chk("▶" in miss, "simhei.ttf 对 `▶` 判为缺失（门控前提）")
        print(f"[fixture] simhei 真实缺口 = {miss}")

        # 6) 走完整 main()，断言非零退出
        old_argv = sys.argv
        sys.argv = ["check_glyph_coverage.py", "--root", game, "--out", tmp]
        try:
            code = g.main()
        finally:
            sys.argv = old_argv
        chk(code == 1, f"main() 在存在真实缺口时返回 1（实际 {code}）")

        rpt = os.path.join(tmp, "字形覆盖扫描报告_{}.md".format(
            __import__("datetime").date.today().strftime("%Y%m%d")))
        chk(os.path.exists(rpt), "报告已生成")
        if os.path.exists(rpt):
            txt = open(rpt, encoding="utf-8").read()
            chk("真实缺口" in txt, "报告含「真实缺口」分区")
            chk("`▶`" in txt, "报告点名缺失字符 `▶`")
            chk("simhei" in txt, "报告含 simhei.ttf 条目")
    finally:
        cleanup_safe(tmp)

    print()
    if fails:
        print(f"⛔ 自测未通过 {len(fails)} 项：")
        for f in fails:
            print(f"   - {f}")
        return 1
    print("✅ 渲染面口径自测全部通过（门控会在真实缺口时报警）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
