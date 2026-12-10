#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ============================================================================
# check_glyph_coverage.py —— 剧本字符集 × 内置字体 cmap 覆盖扫描（待办17）
# ----------------------------------------------------------------------------
# 背景：内置思源黑体精简版（SourceHanSansLite.ttf）为控体积删过字形，已知缺
#   `·`（U+00B7）、`×`（U+00D7）等字符——剧本文本一旦出现，游戏内渲染成方框
#   （豆腐块），且 lint / 编译均不报警，只有真机看到才暴露。
# 本脚本：收集 game/ 下全部 .rpy 字符串字面量中的显示字符，逐一查询内置
#   字体的 cmap 覆盖，缺失即按严重度分级报警，发布前跑一遍即可自动拦截。
#   （对应待办17「init 前自动报警」的落地形式：作为发布前检查步骤，与
#     check_rpy.py 同期运行；不塞进引擎启动，避免运行时开销。）
#
# 用法：  python tools/check_glyph_coverage.py
# 输出：  控制台摘要 + docs/字形覆盖扫描报告_<日期>.md
# 依赖：  仅标准库（手写 sfnt/cmap 解析，支持 format 4 / format 12，零第三方依赖）
#
# ── 两种口径（2026-09-15 二次修正，见报告「口径说明」）─────────────────
#   ① 上界口径（原有）：全库唯一字符 × 每款字体交叉。最坏情况，会把「剧本里
#      出现过但从不会被该字体渲染」的字符也算成缺口。
#   ② 渲染面口径（新增，fatal 门控依据）：逐条解析 text / textbutton / say /
#      narrator / menu 语句，判定其有效字体（块内显式 font → 样式链 →
#      style default.font → gui.text_font），只把真实会落到该款字体的字符
#      计入。2026-09-15 上界口径曾把 simhei.ttf 的 7 个符号误判 P0
#      （选项文本实际不含这些符号），门控改走本口径。
#
# ── 扫描范围与分级（2026-09-15 依据 gui.rpy / screens.rpy / describe_panel /
# gallery.rpy 的字体引用实测）：
#   P0  SourceHanSansCN-Regular.otf  对话正文 + 全界面文本（gui.text_font）
#   P0  simhei.ttf                   分支选项按钮文本（screens.rpy choice_button_text）
#   P0  SourceHanSerifSC-Regular.otf 角色名牌 + 描述面板 + CG 收藏标题
#   P1  SourceHanSerifSC-Light.otf   追记浮层 + 章节页（tracing/chapter）
# ============================================================================
import argparse
import bisect
import re
import struct
import sys
from datetime import date

# 🔴 2026-10-10 修：Windows 控制台默认 GBK，打印 `✗`（U+2717）等符号会
#   `UnicodeEncodeError: 'gbk' codec can't encode character '\u2717'` 崩溃
#   （工具本身跑完了，却因最后一行 print 报错 ⇒ 误判为「工具有问题」）。
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass
from pathlib import Path

ROOT_DEFAULT = Path(__file__).resolve().parent.parent / "YYZA" / "game"
DOCS_DEFAULT = Path(__file__).resolve().parent.parent / "docs"

FONTS = [
    ("fonts/SourceHanSansCN-Regular.otf", "P0",
     "思源黑体 CN Regular 官方全量子集（对话正文 + 全界面，2026-09-15 字形轮换装）",
     ["gui.text_font", "interface", "describe_panel", "gallery 正文"]),
    ("fonts/simhei.ttf", "P0",
     "中易黑体（分支选项按钮文本）", ["screens.rpy choice_button_text"]),
    ("fonts/SourceHanSerifSC-Regular.otf", "P0",
     "思源宋体 Regular（角色名牌 / 描述面板 / CG 收藏标题）",
     ["gui.nameplate_font", "namebox_label", "describe_panel", "gallery 标题"]),
    ("fonts/SourceHanSerifSC-Light.otf", "P1",
     "思源宋体 Light（追记浮层 / 章节页）", ["gui.tracing_font", "gui.chapter_font"]),
]

# 已知历史病灶（无论是否在剧本中出现都列出，供报告核对）
KNOWN_MISSING = ["\u00b7", "\u00d7"]  # · ×

SERIF_REGULAR = "fonts/SourceHanSerifSC-Regular.otf"
SERIF_LIGHT = "fonts/SourceHanSerifSC-Light.otf"

STR_RE = re.compile(r'"(?:[^"\\\n]|\\.)*"' + "|" + r"'(?:[^'\\]|\\.)*'")

SIMPLE_ESCAPES = {
    "n": "\n", "t": "\t", "r": "\r",
    '"': '"', "'": "'", "\\": "\\",
    "[": "[", "]": "]", "{": "{", "}": "}",
}

# ── 渲染面口径所需 ─────────────────────────────────────────────────────────
STYLE_RE = re.compile(r'^(\s*)style\s+([\w]+)\s*(?:is\s+(\w+))?\s*:')
GUI_FONT_RE = re.compile(r'^\s*define\s+gui\.([\w_]+?)_font\s*=\s*(?:"([^"]+)"|_yyza_font\(\s*"([^"]+)"\s*\))')
STMT_RE = re.compile(r'^(\s*)(textbutton|text|say|narrator)\b(.*)$')
MENU_RE = re.compile(r'^(\s*)menu\s*')
# 选项标签行：引号串 + 可选 `if 条件` + 冒号（`"A":` / `"A" if cond:`）
CHOICE_LINE_RE = re.compile(r'^(\s*)"((?:[^"\\]|\\.)*)"\s*(?:if\s+.*)?:\s*$')
# 裸字符串：本项目旁白写法（Ren'Py 允许 label 内独立字符串，走默认叙述者 → textbox）
BARE_STRING_RE = re.compile(r'^(\s*)"((?:[^"\\]|\\.)*)"')
BLOCK_FONT_RE = re.compile(r'(?<!\w)font\s*=\s*"([^"]+)"|(?<!\w)font\s+"([^"]+)"')
# `font gui.nameplate_font` / `font=serif_font("tracing", scale)` 这类别名/助手调用
# 别名前可带模块前缀（gui.），故前置 (?:[\w.]+\.)? 可选段
FONT_EXPR_RE = re.compile(r'(?<!\w)font\s*=?\s*(?:[\w.]+\.)?([\w]+_font|serif_font)\s*(\([^)]*\))?')

# 控件 → 无显式 font 时的样式链起点
WIDGET_STYLE = {"text": "text", "textbutton": "button_text",
                "say": "textbox", "narrator": "textbox", "narration": "textbox",
                "choice": "choice_button_text"}


def unescape(s: str) -> str:
    """还原 .rpy 字符串字面量的转义（含 \\uXXXX / \\UXXXXXXXX）。"""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            if n == "u" and i + 6 <= len(s):
                try:
                    out.append(chr(int(s[i + 2:i + 6], 16)))
                    i += 6
                    continue
                except ValueError:
                    pass
            if n == "U" and i + 10 <= len(s):
                try:
                    out.append(chr(int(s[i + 2:i + 10], 16)))
                    i += 10
                    continue
                except ValueError:
                    pass
            if n in SIMPLE_ESCAPES:
                out.append(SIMPLE_ESCAPES[n])
                i += 2
                continue
            out.append(n)
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _read_lines(path: Path):
    try:
        return path.read_text(encoding="utf-8-sig").splitlines()
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()


def _rpy_files(game_root: Path):
    """参与渲染的 .rpy：排除 _ 前缀（Ren'Py 编译期忽略，探针/测试残留）。"""
    return sorted(p for p in game_root.rglob("*.rpy") if not p.name.startswith("_"))


def _iter_chars(hits, text, rel, lineno):
    for ch in unescape(text):
        cp = ord(ch)
        if cp <= 0x20 or cp == 0x7F:
            continue
        hits.setdefault(ch, []).append((rel, lineno))


def collect_text(game_root: Path):
    """上界口径：扫描 game/ 下全部 .rpy，返回 {字符: [(相对路径, 行号), ...]}。

    口径：
      · 跳过 strip 后以 # 开头的整行注释（注释内引号串不参与渲染）
      · 行内 # 注释后的引号串不截断——宁可误报（人工核对）不可漏报
      · {..} 标签与 [..] 插值不做剥离：标签/插值内容几乎全为 ASCII
        （字母数字、=#、括号），四款字体必有，不会制造误报
      · _ 前缀文件一并扫入（上界口径从宽；渲染面口径会排除）
    """
    hits = {}
    rpy_files = sorted(game_root.rglob("*.rpy"))
    for path in rpy_files:
        rel = path.relative_to(game_root).as_posix()
        for lineno, line in enumerate(_read_lines(path), 1):
            if line.strip().startswith("#"):
                continue
            for m in STR_RE.finditer(line):
                _iter_chars(hits, m.group(0)[1:-1], rel, lineno)
    return hits, len(rpy_files)


def build_gui_fonts(game_root: Path) -> dict:
    """解析 `define gui.xxx_font = "..."` → {去掉 _font 后缀的键: 路径}。"""
    rv = {}
    for path in _rpy_files(game_root):
        for line in _read_lines(path):
            m = GUI_FONT_RE.match(line)
            if m:
                # 组1＝字体键；组2＝裸路径形态，组3＝_yyza_font("...") 形态
                rv[m.group(1)] = m.group(2) or m.group(3)
    return rv


def build_style_table(game_root: Path) -> tuple:
    """返回 (styles, parents, style_default_props)。

    styles  : {样式名: 块内直接声明的 font 路径或 None}
    parents : {样式名: 父样式名}
    style_default_props: style default 块原文（用于识别 gui.text_properties 注入）
    """
    styles, parents, default_block = {}, {}, None
    for path in _rpy_files(game_root):
        lines = _read_lines(path)
        i, n = 0, len(lines)
        while i < n:
            m = STYLE_RE.match(lines[i])
            if not m:
                i += 1
                continue
            indent, name, parent = len(m.group(1)), m.group(2), m.group(3)
            if parent:
                parents[name] = parent
            font, blk, k = None, [], i + 1
            while k < n:
                t = lines[k]
                if t.strip():
                    ti = len(t) - len(t.lstrip(" "))
                    if ti <= indent:
                        break
                blk.append(t)
                fm = BLOCK_FONT_RE.search(t)
                if fm:
                    font = fm.group(1) or fm.group(2)
                k += 1
            styles[name] = font
            if name == "default":
                default_block = blk
            i = k
    return styles, parents, default_block


def resolve_style_font(name, styles, parents, seen=None) -> str:
    """沿 `is` 继承链查样式字体；查不到返回 None。"""
    seen = seen if seen is not None else set()
    if not name or name in seen:
        return None
    seen.add(name)
    f = styles.get(name)
    if f:
        return f
    return resolve_style_font(parents.get(name), styles, parents, seen)


def collect_statements(game_root: Path):
    """返回参与渲染的文本语句列表。

    每条 {'rel','ln','kind','block'}；
    kind ∈ text / textbutton / say / narrator / narration / choice。
    block 为该语句整块原文（含缩进属性行），用于查显式 font。

    两类易误判点：
      · **选项标签 vs 选项体旁白**：本项目 menu 选项体内大量使用「裸字符串」
        写旁白（label 内独立字符串 → 默认叙述者 → textbox → gui.text_font）。
        只有落在菜单体第一层缩进、且形如 `"…"[: | if cond :]` 的行才是选项标签
        （→ choice_button_text → simhei.ttf）；更深的裸字符串属旁白，不属选项。
      · **choice 只取标签行**：选项体的 jump / say / $ / 旁白是独立语句，交给主
        流程逐条判定，否则整段场景文本会被误算成选项按钮字符。
    """
    stmts = []
    for path in _rpy_files(game_root):
        rel = path.relative_to(game_root).as_posix()
        lines = _read_lines(path)
        i, n = 0, len(lines)
        in_menu = False
        menu_kw_indent = -1      # `menu:` 关键字缩进
        menu_body_indent = None  # 菜单体第一层缩进

        def _block(indent):
            """收语句块：从 i+1 起收更深缩进行。返回 (block, 下一行号)。"""
            blk, k = [lines[i]], i + 1
            while k < n:
                t = lines[k]
                if not t.strip():
                    blk.append(t)
                    k += 1
                    continue
                if (len(t) - len(t.lstrip(" "))) <= indent:
                    break
                blk.append(t)
                k += 1
            return blk, k

        while i < n:
            line = lines[i]
            s = line.strip()
            cur = len(line) - len(line.lstrip(" "))

            if not s or s.startswith("#"):
                i += 1
                continue

            # ── 菜单状态机：缩进回落即出菜单 ──
            if in_menu and cur <= menu_kw_indent:
                in_menu = False
                menu_body_indent = None

            # ── 菜单体内的选项标签 ──
            if in_menu:
                if menu_body_indent is None:
                    menu_body_indent = cur
                if cur == menu_body_indent:
                    cm = CHOICE_LINE_RE.match(line)
                    if cm:
                        stmts.append({"rel": rel, "ln": i + 1, "kind": "choice",
                                      "block": [line]})
                        i += 1
                        continue

            # ── menu 关键字本身 ──
            mm = MENU_RE.match(line)
            if mm:
                in_menu = True
                menu_kw_indent = len(mm.group(1))
                menu_body_indent = None
                i += 1
                continue

            # ── text / textbutton / say / narrator ──
            m = STMT_RE.match(line)
            if m:
                blk, k = _block(len(m.group(1)))
                stmts.append({"rel": rel, "ln": i + 1, "kind": m.group(2), "block": blk})
                i = k
                continue

            # ── 裸字符串旁白（本项目主叙事写法）──
            if BARE_STRING_RE.match(line):
                stmts.append({"rel": rel, "ln": i + 1, "kind": "narration",
                              "block": [line]})
                i += 1
                continue

            i += 1
    return stmts


def resolve_statement_font(stmt, styles, parents, gui_fonts, default_font):
    """判定一条语句的有效字体。

    返回 (font_paths: set 或 None, 依据说明)。
    font_paths 为空集表示无法静态判定（调用方计入 unresolved）。
    serif_font() 助手运行时才决定 Light/Regular 降级，故其字符同时计入两款
    思源宋体——从宽口径，宁可多算不漏算。
    """
    block = "\n".join(stmt["block"])
    fm = BLOCK_FONT_RE.search(block)
    if fm:
        return {fm.group(1) or fm.group(2)}, "块内显式 font"
    cm = FONT_EXPR_RE.search(block)
    if cm:
        name, call = cm.group(1), cm.group(2) or ""
        if name == "serif_font":
            return {SERIF_REGULAR, SERIF_LIGHT}, f"serif_font() 助手（{call.strip()}）"
        path = gui_fonts.get(name[:-5]) if name.endswith("_font") else None
        if path:
            return {path}, f"块内 font= 别名 {name}"
        return set(), f"块内 font= 别名 {name}（未在 gui.rpy 找到定义）"
    base = resolve_style_font(WIDGET_STYLE.get(stmt["kind"], "default"), styles, parents)
    if base:
        return {base}, f"样式链 {WIDGET_STYLE.get(stmt['kind'])}"
    if stmt["kind"] == "choice":
        return {"fonts/simhei.ttf"}, "menu 选项 → choice_button_text（已知显式 simhei）"
    return {default_font}, "style default（gui.text_font）"


def collect_surfaces(game_root: Path):
    """渲染面口径：返回 (surface_hits, unresolved, default_font)。

    surface_hits  : {字体路径: {字符: [(相对路径, 行号)]}}
    unresolved    : [(rel, ln, 依据)]  无法静态判定的语句
    default_font  : 由 gui.text_font 解析出的回落字体
    """
    styles, parents, default_block = build_style_table(game_root)
    gui_fonts = build_gui_fonts(game_root)
    default_font = gui_fonts.get("text")
    if default_font is None and default_block:
        if any("gui.text_properties" in t for t in default_block):
            default_font = gui_fonts.get("text")  # gui.text_properties() 注入 gui.text_font
    surf = {}
    unresolved = []
    for stmt in collect_statements(game_root):
        fonts, why = resolve_statement_font(stmt, styles, parents, gui_fonts, default_font)
        if not fonts:
            unresolved.append((stmt["rel"], stmt["ln"], why))
            continue
        for font in fonts:
            hits = surf.setdefault(font, {})
            for m in STR_RE.finditer("\n".join(stmt["block"])):
                _iter_chars(hits, m.group(0)[1:-1], stmt["rel"], stmt["ln"])
    return surf, unresolved, default_font


class FontCmap:
    """单字体 cmap 覆盖查询（format 4 / format 12，二分查询）。"""

    def __init__(self, path: Path):
        self.path = path
        self.fmt12 = None   # [(start, end, startGlyph)] 按 start 升序
        self.fmt12_starts = []
        self.fmt4 = None    # dict(endCodes, startCodes, idDelta, idRangeOffset, glyph_base_off, sub_off)
        self._parse(path)

    def _parse(self, path: Path):
        data = path.read_bytes()
        self._data = data
        ver = struct.unpack(">I", data[0:4])[0]
        if ver == 0x74746366:  # 'ttcf' 字体集合：本项目均为单字体文件，不支持
            raise ValueError(f"{path.name}: TTC 集合未支持")
        num_tables = struct.unpack(">H", data[4:6])[0]
        tables = {}
        for i in range(num_tables):
            off = 12 + i * 16
            tag = data[off:off + 4]
            tables[tag] = struct.unpack(">I", data[off + 8:off + 12])[0]
        if b"cmap" not in tables:
            raise ValueError(f"{path.name}: 无 cmap 表")
        cmap_off = tables[b"cmap"]
        _ver, n_sub = struct.unpack(">HH", data[cmap_off:cmap_off + 4])
        best_fmt12 = best_fmt4 = None
        for i in range(n_sub):
            rec = cmap_off + 4 + i * 8
            plat, enc = struct.unpack(">HH", data[rec:rec + 4])
            sub_off = cmap_off + struct.unpack(">I", data[rec + 4:rec + 8])[0]
            fmt = struct.unpack(">H", data[sub_off:sub_off + 2])[0]
            # 覆盖优先级：Windows Unicode BMP+UCS-4 / Unicode 全集 优先
            rank = {(3, 10): 4, (0, 4): 4, (0, 6): 4, (3, 1): 2, (0, 3): 2}.get((plat, enc), 0)
            if fmt == 12 and rank:
                cur = (rank, sub_off)
                if best_fmt12 is None or cur[0] > best_fmt12[0]:
                    best_fmt12 = cur
            elif fmt == 4 and rank:
                cur = (rank, sub_off)
                if best_fmt4 is None or cur[0] > best_fmt4[0]:
                    best_fmt4 = cur
        if best_fmt12:
            self._parse_fmt12(data, best_fmt12[1])
        elif best_fmt4:
            self._parse_fmt4(data, best_fmt4[1])
        else:
            raise ValueError(f"{path.name}: 未找到可用的 cmap 子表")

    def _parse_fmt12(self, data, sub_off):
        n_groups = struct.unpack(">I", data[sub_off + 12:sub_off + 16])[0]
        groups, starts = [], []
        base = sub_off + 16
        for i in range(n_groups):
            s, e, g = struct.unpack(">III", data[base + i * 12: base + i * 12 + 12])
            groups.append((s, e, g))
            starts.append(s)
        self.fmt12 = groups
        self.fmt12_starts = starts

    def _parse_fmt4(self, data, sub_off):
        seg_x2 = struct.unpack(">H", data[sub_off + 6:sub_off + 8])[0]
        seg = seg_x2 // 2
        pos = sub_off + 14
        end_codes = list(struct.unpack(f">{seg}H", data[pos:pos + seg_x2]))
        pos += seg_x2 + 2  # 跳过 reservedPad
        start_codes = list(struct.unpack(f">{seg}H", data[pos:pos + seg_x2]))
        pos += seg_x2
        id_delta = list(struct.unpack(f">{seg}h", data[pos:pos + seg_x2]))
        pos += seg_x2
        id_range = list(struct.unpack(f">{seg}H", data[pos:pos + seg_x2]))
        self.fmt4 = {
            "end": end_codes, "start": start_codes, "delta": id_delta,
            "range": id_range, "range_pos": pos, "sub_off": sub_off,
        }

    def has(self, cp: int) -> bool:
        if self.fmt12 is not None:
            idx = bisect.bisect_right(self.fmt12_starts, cp) - 1
            if idx < 0:
                return False
            s, e, g = self.fmt12[idx]
            return s <= cp <= e and (g + (cp - s)) != 0
        f = self.fmt4
        idx = bisect.bisect_left(f["end"], cp)
        if idx >= len(f["end"]) or f["start"][idx] > cp:
            return False
        ro = f["range"][idx]
        if ro == 0:
            return ((f["delta"][idx] + cp) & 0xFFFF) != 0
        addr = f["range_pos"] + idx * 2 + ro + 2 * (cp - f["start"][idx])
        glyph = struct.unpack(">H", self._data[addr:addr + 2])[0]
        return glyph != 0

    # format4 需要保留原文件字节以查 glyphIdArray
    def _parse_fmt4_post(self, data):  # noqa: 保持接口简单
        pass


def _loc_str(hits, ch, limit=5):
    locs = "; ".join(f"`{f}:{ln}`" for f, ln in hits[ch][:limit])
    extra = f"（另 {len(hits[ch]) - limit} 处）" if len(hits[ch]) > limit else ""
    return locs + extra


def _missing_table(missing, hits):
    lines = ["| 字符 | 码位 | 出现位置（≤5 例） |", "|---|---|---|"]
    for ch in missing:
        disp = ch if ch.strip() else "(空白)"
        lines.append(f"| `{disp}` | U+{ord(ch):04X} | {_loc_str(hits, ch)} |")
    return lines


def load_glyph_remap(game_root):
    """从 gui.rpy 读 `_GLYPH_REMAP`（FontGroup.remap 表），返回 {codepoint: target}。

    这些字符在**渲染前**就被 Ren'Py 换掉 ⇒ 不会落到字体 ⇒ 不算缺口。
    """
    import re as _re
    p = game_root / "gui.rpy"
    if not p.is_file():
        return {}
    try:
        t = p.read_text(encoding="utf-8")
    except Exception:
        return {}
    m = _re.search(r"_GLYPH_REMAP\s*=\s*\{(.*?)\n\s*\}", t, _re.S)
    if not m:
        return {}
    out = {}
    for a, b in _re.findall(r"0x([0-9A-Fa-f]+)\s*:\s*0x([0-9A-Fa-f]+)", m.group(1)):
        out[int(a, 16)] = int(b, 16)
    return out


def main():
    ap = argparse.ArgumentParser(description="剧本字符集 × 内置字体 cmap 覆盖扫描")
    ap.add_argument("--root", type=Path, default=ROOT_DEFAULT, help="game 目录")
    ap.add_argument("--out", type=Path, default=None, help="报告输出目录（默认 docs/）")
    ap.add_argument("--no-surface", action="store_true",
                    help="只做上界口径（禁用渲染面口径与门控）")
    args = ap.parse_args()

    game_root = args.root.resolve()
    print(f"[1/4] 上界口径扫描 .rpy 字符串：{game_root}")
    hits, n_files = collect_text(game_root)
    uniq = sorted(hits.keys(), key=ord)
    print(f"      {n_files} 个 .rpy，唯一显示字符 {len(uniq)} 个")

    cmaps = {}
    print("[2/4] 解析字体 cmap：")
    for rel, grade, desc, _usage in FONTS:
        fpath = game_root / rel
        if not fpath.exists():
            print(f"      ⛔ {rel} 不存在！")
            continue
        cmaps[rel] = FontCmap(fpath)
        upper = [ch for ch in uniq if not cmaps[rel].has(ord(ch))]
        print(f"      {rel:<34} 上界 {len(upper)} 缺 / {len(uniq)} 查")

    surf_hits, unresolved, default_font = ({}, [], None)
    if not args.no_surface:
        print("[3/4] 渲染面口径：语句 → 有效字体")
        surf_hits, unresolved, default_font = collect_surfaces(game_root)
        for rel, _g, _d, _u in FONTS:
            chars = sorted(surf_hits.get(rel, {}).keys())
            miss = [ch for ch in chars if not cmaps[rel].has(ord(ch))] if rel in cmaps else None
            if miss is None:
                continue
            print(f"      {rel:<34} 实渲染 {len(chars)} 字符，缺 {len(miss)}")
    else:
        print("[3/4] 渲染面口径：已禁用（--no-surface）")

    print("[4/4] 生成报告：")
    out_dir = (args.out or DOCS_DEFAULT).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"字形覆盖扫描报告_{date.today():%Y%m%d}.md"

    font_hits = []      # (rel, grade, desc, upper_missing)
    real_hits = []      # (rel, grade, desc, real_missing)
    # 🆕 2026-10-10：读 gui.rpy 的 `_GLYPH_REMAP`（FontGroup.remap 的映射表）——
    #   被 remap 的字符**永远不会落到字体**（Ren'Py 在字体查找前就换掉了），
    #   ⇒ 必须从「渲染面缺口」里扣除，否则工具会一直误报已修的 P0。
    _remap = load_glyph_remap(game_root)
    if _remap:
        print(f"      ℹ️ gui.rpy 的 _GLYPH_REMAP = {len(_remap)} 条（已从缺口扣除）")
    for rel, grade, desc, _u in FONTS:
        upper = None if rel not in cmaps else [ch for ch in uniq if not cmaps[rel].has(ord(ch))]
        if args.no_surface:
            real = upper
        else:
            real = None if rel not in cmaps else [
                ch for ch in sorted(surf_hits.get(rel, {}))
                if not cmaps[rel].has(ord(ch)) and ord(ch) not in _remap]
        font_hits.append((rel, grade, desc, upper))
        real_hits.append((rel, grade, desc, real))

    fatal = any(rel not in cmaps for rel, _g, _d, _u in FONTS) or \
        any(grade == "P0" and r is not None and r for _r, grade, _d, r in real_hits)

    lines = [
        "# 字形覆盖扫描报告",
        "",
        f"> 生成：{date.today():%Y-%m-%d} · `tools/check_glyph_coverage.py`（待办17）",
        f"> 扫描根：`{game_root}` · .rpy {n_files} 个 · 唯一显示字符 {len(uniq)} 个",
        f"> fatal 门控口径：**渲染面口径**（语句 → 有效字体逐条判定）",
        "",
        "## 口径说明",
        "",
        "- **上界口径**：全库唯一字符 × 每款字体交叉，最坏情况，只作暴露面参考。",
        "- **渲染面口径**（门控）：逐条解析 `text` / `textbutton` / `say` / `narrator` /",
        "  裸字符串旁白 / `menu` 选项标签，按「块内显式 font → `font=别名` / `serif_font()`",
        "  助手 → 控件样式链 → `style default.font` → `gui.text_font`」判定有效字体，",
        "  只计真实会落到该款字体的字符。",
        f"  本次解析出的回落字体 `style default.font` = `{default_font}`。",
        "- 项目旁白主写法为 label 内**裸字符串**（Ren'Py 允许，走默认叙述者 →",
        "  `textbox` → `style default.font`），已按此类单独判定。",
        "- `serif_font(kind, scale)` 助手的 Light→Regular 降级由字号运行时决定，",
        "  其字符同时计入两款思源宋体（从宽口径）。",
        "- `_` 前缀 .rpy（探针/测试残留）Ren'Py 编译期忽略，渲染面口径已排除；",
        "  上界口径从宽仍会扫入。",
        "",
    ]

    for (rel, grade, desc, upper), (_r2, _g2, _d2, real) in zip(font_hits, real_hits):
        lines.append(f"## {grade} · `{rel}` — {desc}")
        lines.append("")
        if rel not in cmaps:
            lines.append("**⛔ 字体文件缺失**")
            lines.append("")
            continue
        u_txt = f"{len(upper)}" if upper is not None else "?"
        r_txt = f"{len(real)}" if real is not None else "?"
        lines.append(f"**上界 {u_txt} 缺** ／ **渲染面 {r_txt} 缺**")
        lines.append("")
        if real:
            lines.append(f"### ⛔ 真实缺口（渲染面口径，{len(real)} 个）")
            lines.append("")
            lines += _missing_table(real, surf_hits.get(rel, {}))
            lines.append("")
        elif upper:
            lines.append(f"### 上界虚警 {len(upper)} 个（剧本出现但不会被本字体渲染）")
            lines.append("")
            lines += _missing_table(upper, hits)
            lines.append("")
            lines.append("→ 已逐条核对渲染面，均不由本字体承载，**不构成发布阻塞**。")
        else:
            lines.append("**✅ 全覆盖**——上界与渲染面均无缺口。")
        lines.append("")

    lines += ["## 已知病灶核对", "",
              "| 字符 | 码位 | 是否出现在剧本 |", "|---|---|---|"]
    for ch in KNOWN_MISSING:
        n = len(hits.get(ch, []))
        lines.append(f"| `{ch}` | U+{ord(ch):04X} | {'⚠ 出现 ' + str(n) + ' 处' if n else '未出现（安全）'} |")
    lines.append("")
    if unresolved:
        lines += ["## 无法静态判定的语句（需人工核对）", "",
                  "| 位置 | 依据 |", "|---|---|"]
        for rel, ln, why in unresolved:
            lines.append(f"| `{rel}:{ln}` | {why} |")
        lines.append("")

    lines += [
        "## 边界说明",
        "",
        "- **bold 仿粗不在本脚本能力内**：引擎走 FreeType 合成粗体，需真机目检",
        "  （对话正文加粗段落渲染是否发糊）。",
        "- 图片名 / label 名 / 变量名等非渲染字符串未扫描（不进文本管线）。",
        "- 渲染面口径假设：`menu` 选项文本走 `choice_button_text` 样式（screens.rpy 显式",
        "  `font \"fonts/simhei.ttf\"`）；无显式 font 的控件走控件样式链，链上无 font",
        "  时回落 `style default.font`。若新增自定义样式覆盖字体，需同步本表。",
        "- 建议时机：每次剧本批量修改后、打包发布前各跑一遍（与 check_rpy.py 同期）。",
        "",
        f"**结论：{'⛔ 存在真实 P0 缺口，需处理后再发布' if fatal else '✅ 渲染面口径全部 P0 字体覆盖通过'}**",
        "",
    ]

    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"      报告 → {out_path}")

    print()
    for (rel, grade, desc, _u), (_r2, _g2, _d2, real) in zip(font_hits, real_hits):
        miss = real
        if rel not in cmaps:
            print(f"  {grade} {rel:<34} ⛔ 文件缺失")
        elif miss:
            preview = " ".join(m[:1] if m.strip() else "?" for m in miss[:20])
            print(f"  {grade} {rel:<34} ✗ 渲染面缺 {len(miss)}: {preview}")
        else:
            print(f"  {grade} {rel:<34} ✓ 渲染面全覆盖"
                  + (f"（上界 {len(_u)} 虚警）" if _u else ""))
    if fatal:
        print("\n⛔ 存在真实 P0 缺口（渲染面口径），发布前必须处理。")
        return 1
    print("\n✅ 渲染面口径 P0 字体全部覆盖通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
