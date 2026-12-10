# -*- coding: utf-8 -*-
"""暗角／颗粒参数**同源**门禁：`film_grain` 与 `film_grain_edge` 必须吃同一套参数；
外加 `cg_frame()` 里「面板／缝延展条／内容」三族的参数与素材同源。

守的是什么
----------
2026-10-29 的真机缺陷（缝比内容亮 8~14 阶）根因是「**两个面不过同一条管线**」——
缝延展条不走 `film_grain` 的暗角。当时的修法是给缝补一个 `yyza.film_edge`
shader（`d.x` 钉死在内容边缘列），让缝与内容吃**同一条**暗角。

⇒ 于是出现一个新的、纯静态就能守住的失效模式：**两边参数各自漂移**。
   只要有人只改一侧（比如给缝单独调 `u_vignette`、或者把 `_FILM_VIGNETTE`
   换个符号名、或者只给一侧加 uniform），缝与内容的基准面就又不一样了，
   而真机读数上它表现为「偶发一条 1px 发丝亮线」——很难再查一遍。

判据（F 组＝`film_grain.rpy` 文本；C 组＝`stage.rpy` 的 `cg_frame()` 文本，2026-10-29 加 · 主人 m01786 第 C 条）
----------------------------------------------------------------------------------------------------------
  F1  两个函数的 `grain` / `vignette` 默认值必须取自**同一个全局符号**
      （`if grain is None: grain = <X>` 的 X 两侧一致）。
  F2  下发给 shader 的参数表达式两侧一致（`u_grain=<expr>`、`u_vignette=<expr>`）。
  F3  早退条件两侧一致（同一个 `_FILM_ENABLED` 开关、同一个 `grain<=0 and vignette<=0`）。
  F4  两个 shader 的 **uniform 集合**必须相同，**唯一例外**是 `film_edge` 多一个
      `u_edge_dx`；`yyza.film` 里出现 `u_edge_dx` ⇒ 判红（说明有人把钉死坐标接错面）。
  F5  暗角公式同形（`float _fv = 1.0 - clamp(dot(_fd,_fd)*2.0,0.0,1.0)*u_vignette;`）。
  F6  `u_edge_dx` 不得出现在 `yyza.film` 的 uniform 或 fragment 里。
  C1  缝延展条的 `_flat`（`SaturationMatrix(sat) * BrightnessMatrix(bright)`）必须与
      内容那一路 `matrixcolor=` 表达式**逐字相同**（同一份 sat/bright，⛔ 别给缝单独再调）。
  C2  缝的 `Transform(src, crop=…, xysize=…, matrixcolor=<X>)` 里 X 必须是 `_flat`
      （就地重算＝第二个参数源，漂移从这里开始）。
  C3  `cg_frame()` 里在 `gap > 0` 时必须**同时**出现 `film_grain_edge(` 与 `film_grain(`
      （只有一侧 ⇒ 又回到「两个面不同管线」）。
  C4  `_FRAME_VARIANTS` 里每个 variant × 左右两侧都必须有素材
      `images/ui/frame_panel_<variant>_<l|r>.png` 存在（声明了却没素材 ⇒ 静默回退 crimson，
      色温断层不会报错，只会「变暗」）。
  C5  `cg_frame()` 必须把左右两侧面板**都**贴出来（`_FRAME_PANEL % (variant, "l")` 与 `"r"`），
      且 `_FRAME_PANEL` 模板同源。

⛔ 本器只读源码、不跑 Ren'Py：它管「参数是否同源」，管不了「shader 是否真的生效」
（后者只有真机帧能答，见 `check_cg_gap_fill.py`）。

退出码：0=通过 ｜ 1=违规 ｜ 2=盲区（文件缺失／函数或 shader 块解析不出 ⇒ ⛔ 不假装通过）

用法：
  python tools/check_film_vignette_source.py
  python tools/check_film_vignette_source.py --file <另一份 film_grain.rpy>   # 对照用
  python tools/check_film_vignette_source.py --stage <另一份 stage.rpy>       # 对照用
"""
import argparse
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_FILE = os.path.join(ROOT, "YYZA", "game", "systems", "film_grain.rpy")
DEFAULT_STAGE = os.path.join(ROOT, "YYZA", "game", "systems", "stage.rpy")
GAME_DIR = os.path.join(ROOT, "YYZA", "game")

FN_MAIN = "film_grain"
FN_EDGE = "film_grain_edge"
SH_MAIN = "yyza.film"
SH_EDGE = "yyza.film_edge"
EDGE_ONLY_UNIFORM = "u_edge_dx"


# --------------------------------------------------------------------------
# 解析
# --------------------------------------------------------------------------
def fn_block(text, name):
    """返回 `(start, end, block)`：`    def <name>(` 到下一个同级 def / register_shader。

    ⛔ 不能用「到文件末尾」——本项目这个文件里两个函数紧邻，越界会把别人的
    参数当成自己的，判据会静默变成「自己跟自己比」。
    """
    m = re.search(r"^    def %s\(" % re.escape(name), text, re.M)
    if not m:
        return None
    rest = text[m.start():]
    m2 = re.search(r"\n    (?:def |renpy\.register_shader|@|# =====)", rest[1:])
    end = m.start() + (1 + m2.start() + 1 if m2 else len(rest))
    return m.start(), end, text[m.start():end]


def shader_block(text, name):
    """返回 `(start, end, block)`：`renpy.register_shader("yyza.x"` 到下一个 register_shader。"""
    m = re.search(r'renpy\.register_shader\(\s*\n?\s*"%s"' % re.escape(name), text)
    if not m:
        return None
    rest = text[m.start():]
    m2 = re.search(r"\n    renpy\.register_shader\(", rest[1:])
    end = m.start() + (1 + m2.start() + 1 if m2 else len(rest))
    return m.start(), end, text[m.start():end]


def decls(block, key):
    """从 shader 块里取 `uniform ...` 声明名集合（或 fragment 里的赋值表达式）。"""
    m = re.search(r'%s="""(.*?)"""' % re.escape(key), block, re.S)
    if not m:
        return None
    body = m.group(1)
    if key == "variables":
        return sorted(set(re.findall(r"uniform\s+\w+\s+(\w+)\s*;", body)))
    return body


def default_of(block, var):
    """`if <var> is None:` 之后那一行的赋值右值（归一化）。"""
    m = re.search(r"if\s+%s\s+is\s+None:\s*\n\s*%s\s*=\s*(.+)" % (var, var), block)
    return m.group(1).strip() if m else None


def emit_of(block, var):
    """`<var>=<expr>` 在函数体里的右值（归一化，去掉行尾逗号/括号）。"""
    m = re.search(r"\b%s\s*=\s*([^,\n)]+)" % re.escape(var), block)
    return re.sub(r"\s+", "", m.group(1)) if m else None


def early_exit(block):
    m = re.search(r"^\s*if\s+(not\s+_FILM_ENABLED.*?):\s*$", block, re.M)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else None


def fv_formula(block):
    m = re.search(r"float\s+_fv\s*=\s*([^;]+);", block)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else None


def expr_after(text, pos):
    """从 `pos` 起取一个**配平括号**的表达式，到深度 0 处的换行/逗号/右括号为止。

    ⛔ 不能用 `[^)]*`：`matrixcolor=SaturationMatrix(sat) * BrightnessMatrix(bright)))`
    里第一处 `)` 是 `SaturationMatrix(` 的，直接切会得到半个表达式，
    两侧「看起来相同」是假的。
    """
    depth, i, out = 0, pos, []
    while i < len(text):
        c = text[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                break
            depth -= 1
        elif c in "\n," and depth == 0:
            break
        out.append(c)
        i += 1
    return re.sub(r"\s+", "", "".join(out))


def matrix_exprs(block):
    """块内所有 `matrixcolor=` 的右值（按出现顺序）。"""
    return [expr_after(block, m.end()) for m in re.finditer(r"matrixcolor=", block)]


def flat_expr(block):
    """`_flat = <expr>` 的右值。"""
    m = re.search(r"_flat\s*=", block)
    return expr_after(block, m.end()) if m else None


def variants_of(text):
    """解析 `_FRAME_VARIANTS = ("a", "b", …)` ⇒ ['a', 'b', …]。"""
    m = re.search(r"_FRAME_VARIANTS\s*=\s*\(([^)]*)\)", text)
    if not m:
        return None
    return re.findall(r'"([^"]+)"', m.group(1))


def panel_template(text):
    m = re.search(r'_FRAME_PANEL\s*=\s*"([^"]+)"', text)
    return m.group(1) if m else None


# --------------------------------------------------------------------------
# 判据
# --------------------------------------------------------------------------
def analyse(path):
    """返回 (violations, notes)；violations 为 [(crit_id, msg)]。"""
    v, notes = [], []
    if not os.path.isfile(path):
        return None, ["盲区：找不到 %s" % path]
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()

    bm = fn_block(text, FN_MAIN)
    be = fn_block(text, FN_EDGE)
    if not bm or not be:
        return None, ["盲区：解析不出 `%s` / `%s` 函数块（文件结构变了？）"
                      % (FN_MAIN, FN_EDGE)]
    sm = shader_block(text, SH_MAIN)
    se = shader_block(text, SH_EDGE)
    if not sm or not se:
        return None, ["盲区：解析不出 `%s` / `%s` shader 块" % (SH_MAIN, SH_EDGE)]

    # F1 默认值同源
    for var in ("grain", "vignette"):
        dm, de = default_of(bm[2], var), default_of(be[2], var)
        if dm is None or de is None:
            notes.append("F1 跳过：%s 的默认值没写成 `if %s is None:` 形式（解析不到）"
                         % (var, var))
        elif dm != de:
            v.append(("F1", "%s 默认值不同源：`%s` 取 %s，`%s` 取 %s ⇒ 两侧基准面会漂"
                      % (var, FN_MAIN, dm, FN_EDGE, de)))

    # F2 下发表达式一致
    for var in ("u_grain", "u_vignette"):
        em, ee = emit_of(bm[2], var), emit_of(be[2], var)
        if em is None or ee is None:
            notes.append("F2 跳过：%s 在某一侧没被下发（解析不到）" % var)
        elif em != ee:
            v.append(("F2", "%s 下发表达式不同：`%s` 用 %s，`%s` 用 %s ⇒ 两侧吃到的参数不一致"
                      % (var, FN_MAIN, em, FN_EDGE, ee)))

    # F3 早退条件一致
    xm, xe = early_exit(bm[2]), early_exit(be[2])
    if xm is None or xe is None:
        v.append(("F3", "早退条件解析不到（`if not _FILM_ENABLED ...` 缺失）⇒ "
                        "两侧开关必然不同源（%s=%r / %s=%r）" % (FN_MAIN, xm, FN_EDGE, xe)))
    elif xm != xe:
        v.append(("F3", "早退条件不同：`%s` 是 `if %s`，`%s` 是 `if %s` ⇒ "
                        "会出现「只有一侧被关掉」的半生效状态"
                  % (FN_MAIN, xm, FN_EDGE, xe)))

    # F4 uniform 集合
    vm, ve = decls(sm[2], "variables"), decls(se[2], "variables")
    if vm is None or ve is None:
        return None, ["盲区：shader 的 variables 块解析不出"]
    only_e = sorted(set(ve) - set(vm))
    only_m = sorted(set(vm) - set(ve))
    if only_e != [EDGE_ONLY_UNIFORM]:
        v.append(("F4", "%s 相对 %s 多出的 uniform 应恰为 [%s]，实际 %s ⇒ "
                        "两侧 uniform 已分叉" % (SH_EDGE, SH_MAIN, EDGE_ONLY_UNIFORM, only_e)))
    if only_m:
        v.append(("F4", "%s 独有 uniform %s ⇒ 缝侧拿不到，暗角会缺项" % (SH_MAIN, only_m)))

    # F5 暗角公式同形
    gm, ge = fv_formula(sm[2]), fv_formula(se[2])
    if gm is None or ge is None:
        v.append(("F5", "暗角公式解析不到（`float _fv = ...;` 缺失）⇒ 无法确认同形"))
    elif gm != ge:
        v.append(("F5", "暗角公式已分叉：`%s` 用 `%s`，`%s` 用 `%s` ⇒ 缝与内容的暗角不再同一条"
                  % (SH_MAIN, gm, SH_EDGE, ge)))

    # F6 u_edge_dx 不得出现在主 shader
    if EDGE_ONLY_UNIFORM in (vm or []):
        v.append(("F6", "%s 的 uniform 里出现了 %s ⇒ 钉死坐标接错了面（会把内容也按缝的坐标压暗）"
                  % (SH_MAIN, EDGE_ONLY_UNIFORM)))
    frag_m = decls(sm[2], "fragment_450") or ""
    if EDGE_ONLY_UNIFORM in frag_m:
        v.append(("F6", "%s 的 fragment 里用到了 %s" % (SH_MAIN, EDGE_ONLY_UNIFORM)))

    return v, notes


def analyse_stage(path, game_dir=GAME_DIR):
    """C 组：`stage.rpy` 的 `cg_frame()` 内部同源（面板／缝延展条／内容三族）。

    返回 (violations, notes)，或 (None, [盲区…])。
    """
    v, notes = [], []
    if not os.path.isfile(path):
        return None, ["盲区：找不到 %s" % path]
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    bc = fn_block(text, "cg_frame")
    if not bc:
        return None, ["盲区：解析不出 `cg_frame()` 函数块（stage.rpy 结构变了？）"]
    block = bc[2]

    fe = flat_expr(block)
    mexprs = matrix_exprs(block)
    content = mexprs[-1] if mexprs else None

    # C1 缝的 `_flat` 与内容的 matrixcolor 逐字相同
    if fe is None or content is None:
        notes.append("C1 跳过：解析不到 `_flat = …` 或内容的 `matrixcolor=`")
    elif fe != content:
        v.append(("C1", "缝与内容不同源：`_flat` 用 `%s`，内容用 `%s` ⇒ "
                        "同一屏会读出两种明暗（缝比内容亮/暗一档）" % (fe, content)))

    # C2 缝的 Transform 必须沿用 `_flat`
    if len(mexprs) >= 2:
        if mexprs[0] != "_flat":
            v.append(("C2", "缝延展条就地重算调色（`matrixcolor=%s`）⇒ 出现第二个参数源，"
                            "以后必然与内容漂移；应复用 `_flat`" % mexprs[0]))
    else:
        notes.append("C2 跳过：cg_frame 里只有一处 matrixcolor（gap 恒 0？）")

    # C3 缝与内容都得过 film_grain 管线
    n_edge = len(re.findall(r"film_grain_edge\(", block))
    n_main = len(re.findall(r"film_grain\(", block))
    if n_edge == 0 or n_main == 0:
        v.append(("C3", "管线不同源：`film_grain_edge(` 出现 %d 次、`film_grain(` 出现 %d 次 ⇒ "
                        "有一侧没过暗角（2026-10-29 那条 1px 发丝亮线就是这么来的）"
                  % (n_edge, n_main)))

    # C4 每个 variant × 左右两侧都必须有素材
    vs = variants_of(text)
    tpl = panel_template(text)
    if vs is None or tpl is None:
        notes.append("C4 跳过：解析不到 `_FRAME_VARIANTS` 或 `_FRAME_PANEL`")
    else:
        missing = []
        for _v in vs:
            for _side in ("l", "r"):
                rel = tpl % (_v, _side)
                if not os.path.isfile(os.path.join(game_dir, rel.replace("/", os.sep))):
                    missing.append(rel)
        if missing:
            v.append(("C4", "声明了 %d 个 variant，但缺 %d 张面板素材（例：%s）⇒ "
                            "运行时会静默回退 crimson，色温断层不报错只「变暗」"
                      % (len(vs), len(missing), missing[0])))

    # C5 左右面板都得贴出来
    if tpl is not None:
        placed_l = ('_FRAME_PANEL % (variant, "l")' in block)
        placed_r = ('_FRAME_PANEL % (variant, "r")' in block)
        if not (placed_l and placed_r):
            v.append(("C5", "面板没贴全（左 %s／右 %s）⇒ 缺的那侧会露出纯黑底板"
                      % ("在" if placed_l else "缺", "在" if placed_r else "缺")))

    return v, notes


def main(argv=None):
    ap = argparse.ArgumentParser(description="film_grain / film_grain_edge 参数同源门禁")
    ap.add_argument("--file", default=DEFAULT_FILE, help="被测 film_grain.rpy")
    ap.add_argument("--stage", default=DEFAULT_STAGE, help="被测 stage.rpy（C 组靶子）")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    if not a.quiet:
        print("[film-src] 文件 %s" % a.file)
    v, notes = analyse(a.file)
    if v is None:
        for n in notes:
            print("  ⛔ %s" % n)
        print("[film-src] rc=2（盲区，⛔ 不假装通过）")
        return 2

    # C 组：cg_frame() 里面板／缝／内容三族同源
    if not a.quiet:
        print("[film-src] 舞台 %s（cg_frame）" % a.stage)
    sv, snotes = analyse_stage(a.stage)
    if sv is None:
        for n in snotes:
            print("  ⛔ %s" % n)
        print("[film-src] rc=2（盲区，⛔ 不假装通过）")
        return 2
    v = v + sv
    notes = notes + snotes

    for n in notes:
        print("  NOTE %s" % n)
    if v:
        for cid, msg in v:
            print("  ❌ %s %s" % (cid, msg))
        print("[film-src] 违规 %d ⇒ 两侧参数已分叉" % len(v))
        return 1
    if not a.quiet:
        print("✅ 暗角／颗粒参数同源（%s 与 %s 吃同一套 u_grain / u_vignette）"
              % (FN_MAIN, FN_EDGE))
        print("✅ 面板／缝延展条／内容同源（cg_frame 的 _flat 与内容 matrixcolor 逐字相同，"
              "缝走 film_grain_edge）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
