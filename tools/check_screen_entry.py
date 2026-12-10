#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_screen_entry.py —— 「屏入口」形态表驱动门禁（2026-10-29 新建 · 判据 35uv）

⭐ 为什么需要本器（真实两次误判，方向一致地低估可达性）：
   2026-10-29 我两次把**在用的系统**判成"零可达/封版"：
     · `thought_cabinet` —— 按"它在封版名单里"推断，没读文件头 ⇒ 它其实「⭐ 复活成功」；
     · `turtle_soup`     —— 用「剧本引用=0」判死，而它的入口是 `Function(open_turtle_soup)`
                            （**不是** `ShowTransient("..._screen")`）⇒ 正则根本没扫到。
   ⇒ 本器把"屏是怎么被打开的"做成**形态表**，缺一路就会漏一个在用系统。

🔴 本器自身的教训（⛔ 别再零散加正则）：
   初版只认 `ShowTransient`，之后连补 5 轮才凑齐：Show() → ShowMenu() → Call()
   → show screen / call screen → use。**每漏一路，都会把在用屏误报成"无入口"**。
   故改为 `ENTRY_FORMS` 表驱动 —— 新增形态只改表，不改逻辑。

   取证（2026-10-29 全库扫「大写开头(...) + 屏名字面量」频次）：
     SetScreenVariable 149（改屏内变量，⛔ 非开屏）｜Hide 81（关屏，⛔ 非开屏）
     ShowMenu 44 ✅｜ShowTransient 40 ✅｜Show 23 ✅｜Call 6 ✅

本器查什么：
   SE-2  `Function(open_xxx)` 的函数必须存在（否则真 bug）
   SE-3  任何开屏形态引用的屏必须已定义（否则真 bug）
   SE-1  每个 `screen xxx` 定义应能在形态表里找到入口 —— **信息级**，
         ⛔ 不计 FAIL：多数屏由 `use`/`call screen`/动态 `Show(变量)` 打开，
         机器无法静态判定，误报率极高（初版实测假阳 163 个）。

🔴 退出码语义（gate 必须可红）：
     rc=0 ＝ SE-2/SE-3 全通过
     rc=1 ＝ 有 SE-2/SE-3 违规（逐条点名）
     rc=2 ＝ 扫描面为空（读不到 YYZA/game ⇒ 结论不可信）

⚠️ 口径：
   ① **必须剥 `#` 注释**：本仓大量文件头注释里写着历史入口，不剥必假阳。
   ② 跳过 `_` 开头的探针文件（探针开屏不代表玩家入口）。
   ③ `ENTRY_EXEMPT` 只登记"由剧本 call/动态参数打开"的屏，⛔ 不要为凑绿往里塞。

用法：
    python tools/check_screen_entry.py
"""
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "YYZA" / "game"

# 由剧本动态打开、形态表扫不到的屏（逐条登记，⛔ 勿滥塞）
ENTRY_EXEMPT = {
    "layer_vignette_overlay",     # renpy.show_screen(..., _img=...) 带参数动态拼
    "theater_catch",              # 已判死代码（theater.rpy:145 自标）
}

ENTRY_FORMS = [
    ("ShowTransient", re.compile(r'ShowTransient\(\s*"([A-Za-z_]\w*)"')),
    ("Show",          re.compile(r'(?<!Transient)\bShow\(\s*"([A-Za-z_]\w*)"')),
    ("ShowMenu",      re.compile(r'\bShowMenu\(\s*"([A-Za-z_]\w*)"')),
    # ⚠️ `Call("x")` 在 Ren'Py 里调的是 **label**（实测本仓 5 处全是 label：
    #    clue_graph_entry / replay_entry / retro_do_falsify / start_rewind_scene /
    #    permanent_mysteries_intro）⇒ ⛔ 不能当开屏形态，否则 SE-3 必假阳 5 处。
    #    开屏用 `Show`/`ShowTransient`/`ShowMenu`。
    ("show screen",   re.compile(r'^\s*show\s+screen\s+([A-Za-z_]\w*)', re.M)),
    ("call screen",   re.compile(r'\bcall\s+screen\s+([A-Za-z_]\w*)')),
    ("use",           re.compile(r'^\s*use\s+([A-Za-z_]\w*)', re.M)),
    ("show_screen",   re.compile(r'renpy\.show_screen\(\s*"([A-Za-z_]\w*)"')),
    # 🔴 2026-10-29 补第 8 路（阳性对照 B 枪抓出）：`renpy.call_screen("x")`
    #    —— 它既不是语句式 `call screen x`、也不是 `renpy.show_screen`，原表**整条漏掉**。
    #    真仓实测 **37 处**（如 `d1b_ch3.rpy:1127` `renpy.call_screen("bad_end_screen", …)`），
    #    漏这一路等于这 37 处引用的屏**永不参与 SE-3 校验**——正是本器 docstring
    #    自己写的历史教训（「每漏一路，都会把在用屏误报成无入口」）的第 6 次复现。
    ("call_screen",   re.compile(r'renpy\.call_screen\(\s*"([A-Za-z_]\w*)"')),
]

RE_SCREEN_DEF = re.compile(r"^screen\s+([A-Za-z_]\w*)", re.M)
RE_DEF_FUNC = re.compile(r"^\s*def\s+(open_[A-Za-z_]\w*)\s*\(", re.M)
RE_FUNC_OPEN = re.compile(r'Function\(\s*(open_[A-Za-z_]\w*)')


def strip_comments(text):
    """剥掉整行 # 注释（历史入口大量留在注释里，不剥必假阳）。"""
    return "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))


def iter_rpy():
    for p in sorted(GAME.rglob("*.rpy")):
        if p.name.startswith("_"):
            continue
        yield p


def main():
    if not GAME.exists():
        print("扫描面为空：读不到 %s => 结论不可信" % GAME)
        return 2

    screens, open_funcs = set(), set()
    entries = {name: {} for name, _ in ENTRY_FORMS}
    entry_func = {}
    n_files = n_skipped = 0

    for p in iter_rpy():
        n_files += 1
        try:
            raw = io.open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            n_skipped += 1
            continue
        txt = strip_comments(raw)
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        for m in RE_SCREEN_DEF.finditer(txt):
            screens.add(m.group(1))
        for m in RE_DEF_FUNC.finditer(txt):
            open_funcs.add(m.group(1))
        for name, rx in ENTRY_FORMS:
            for m in rx.finditer(txt):
                entries[name].setdefault(m.group(1), []).append(rel)
        for m in RE_FUNC_OPEN.finditer(txt):
            entry_func.setdefault(m.group(1), []).append(rel)

    if n_files == 0:
        print("扫描面为空：0 个 .rpy => 结论不可信")
        return 2

    print("=" * 78)
    print("check_screen_entry —— 屏入口形态表驱动扫描（判据 35uv）")
    print("=" * 78)
    print("扫描面：%d 个 .rpy（跳过 `_` 探针）｜读失败 %d" % (n_files, n_skipped))
    print("屏定义 %d ｜ open_* 函数 %d" % (len(screens), len(open_funcs)))
    print("")
    print("入口形态覆盖：")
    for name, _ in ENTRY_FORMS:
        print("   %-14s 唯一屏 %d" % (name, len(entries[name])))
    print("   %-14s 唯一函数 %d" % ("Function(open_*)", len(entry_func)))

    fails = []

    for fn, files in sorted(entry_func.items()):
        if fn not in open_funcs:
            fails.append("SE-2 Function(%s) 调用了不存在的函数（%s）" % (fn, files[0]))

    for name, _ in ENTRY_FORMS:
        for sc, files in sorted(entries[name].items()):
            if sc not in screens and sc not in ENTRY_EXEMPT:
                fails.append("SE-3 %s(%s) 引用了未定义的屏（%s）" % (name, sc, files[0]))

    has_entry = set()
    for name, _ in ENTRY_FORMS:
        has_entry |= set(entries[name])
    has_entry |= set(entry_func)

    no_entry = sorted(s for s in screens if s not in has_entry and s not in ENTRY_EXEMPT)
    print("")
    print("SE-1（信息级）无已知入口的屏：%d / %d" % (len(no_entry), len(screens)))
    if no_entry:
        print("   前 15 个：%s" % ", ".join(no_entry[:15]))
        print("   注：不计 FAIL —— 多数由 use / call screen / 动态 Show(变量) 打开，")
        print("      机器无法静态判定。要判死请配 grep -rn '<屏名>' 人工确认。")

    if fails:
        print("")
        print("违规 %d 处：" % len(fails))
        for f in fails:
            print("   " + f)
        print("")
        print("RESULT: FAIL")
        return 1

    print("")
    print("SE-2/SE-3 全通过（入口引用的函数与屏都存在）")
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    # 🔴 2026-10-29 加 `--root`（判据 35dh④ 配套）：让**对照件**能把扫描面指到
    #    OS 临时沙箱里造的最小工程，⛔ 不必在真仓里造假 rpy。
    #    ⚠️ 必须同时改 GAME（它由 ROOT 派生），否则只换 ROOT 不见效（静默失效）。
    #    ⛔ 默认不传＝行为完全不变。
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        sys.exit(0)
    if "--root" in sys.argv:
        _r = Path(sys.argv[sys.argv.index("--root") + 1]).resolve()
        globals()["ROOT"] = _r
        globals()["GAME"] = _r / "YYZA" / "game"
    sys.exit(main())
