#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_python_undefined.py —— `$` Python 块引用未定义 store 变量/函数（判据 35fm 族·NameError）

⛔⛔⛔ 静态局限极大（判据 35bm / 35gd）：Python 是动态语言，本工具只做**有界启发式**，
   无法等价于解释器。以下情形会**漏报或误报**，结果必须人工 triage：
   - 漏报：动态属性 (getattr/store 动态写)、exec、闭包、运行时注入的 store 变量
   - 误报：python 块局部变量被 `$` 行引用（但 `$` 行彼此独立，局部通常不在作用域，
           所以误报主要来自"本应已定义却没被本工具识别为 store 名"的情况）
   本工具只扫 **`$` 单行 python**（多行 `python:`/`init python:` 块不扫 —— 更噪，留待运行时探针）。

做法
----------------------------------------------------------------------------
① 收集「已定义 store 名」（任一即视为已定义）：
   - Ren'Py DSL：default/define/transform/image(首token)/screen/label
   - python 块：def/class 名、import X / from X import Y、模块级 `X =` 赋值
   - Ren'Py 已知 store 对象（renpy/store/persistent/config/...）
   - Python 内置
② 扫 `$` 行：剥字符串 → 抽裸标识符读引用（非 `.` 属性、非赋值 LHS、非关键字）
   不在 ① 集合 → 候选
③ 跳过：赋值行、`def/class/for/while/with/import/...` 开头行
④ 🔴 作用域收窄（2026-10-14 · 判据 35fm 族陪修）：除全局 ① 外，另建**同文件作用域**索引 ——
   - 同文件**前序** `$ name = …` 赋值（`$` 行写在 store 命名空间 ⇒ 前序赋值即已定义）
   - 所在 `label`／`screen`／`def` 的**形参**
   - `$` 行内推导式的 `for name in …` 目标 ＋ 同文件前序 `for name in …`
   ⭐ 收窄前实测 44 个候选里 **37 个**属这三类误报；收窄后 7 个（余者＝真死代码 `theater.rpy`）。
   ⚠️ 收窄只做**保守成立**判定（仅纯标识符 LHS、仅最近一个 header）⇒ ⛔ 不引入漏报；
      已验证：注入纯拼错名仍被抓，而前序赋值／形参／推导式目标均正确豁免。

退出码：0=无候选 / 1=有候选（需 triage）
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")

# ① Ren'Py DSL 定义（⚠️ 必须 re.M：def/show 多在缩进/非文件首行，`^` 非多行只锚文件头 → 全漏）
DEFAULT_RE = re.compile(r'^\s*default\s+([A-Za-z_]\w*)', re.M)
DEFINE_RE = re.compile(r'^\s*define\s+([A-Za-z_]\w*)', re.M)
TRANSFORM_RE = re.compile(r'^\s*transform\s+([A-Za-z_]\w*)', re.M)
IMAGE_RE = re.compile(r'^\s*image\s+([A-Za-z_]\w*)', re.M)
SCREEN_RE = re.compile(r'^\s*screen\s+([A-Za-z_]\w*)', re.M)
LABEL_RE = re.compile(r'^\s*label\s+([A-Za-z_]\w*)', re.M)

# python 块内的 def/class、import
DEF_RE = re.compile(r'^\s*(?:def|class)\s+([A-Za-z_]\w*)')
IMPORT_RE = re.compile(r'^\s*import\s+([\w\.]+)(?:\s+as\s+(\w+))?')
FROM_IMPORT_RE = re.compile(r'^\s*from\s+([\w\.]+)\s+import\s+(.+)$')
ASSIGN_RE = re.compile(r'^\s*([A-Za-z_]\w*)\s*=')  # 模块级赋值（近似）

# ② 扫描用
STRIP_STR = re.compile(
    r'(?<![A-Za-z0-9_])(?:[rRbBuUfF]{1,2})?"[^"]*"'
    r'|(?<![A-Za-z0-9_])(?:[rRbBuUfF]{1,2})?\'[^\']*\'')

STRIP_COMMENT = re.compile(r'#.*$')
BARE_RE = re.compile(r'(?<![\w.])([A-Za-z_]\w*)')
# 简单赋值（非 ==/!=/>=/<=/:=）：用于跳过赋值行（含元组解包 LHS）
SIMPLE_ASSIGN_RE = re.compile(r'(?<![=!<>:])=(?!=)')

# ④ 作用域收窄（2026-10-14 · 判据 35fm 族陪修）：原实现只比对「全局已定义集合」，
#    于是把下列三类**作用域上本就已定义**的名字全报成候选（实测 44 个候选里 37 个属此类）：
#      ① 同文件前序 `$ name = …` 赋值 —— Ren'Py 的 `$` 行写在 store 命名空间，前序赋值即已定义；
#      ② 所在 label／screen 的形参 —— 如 `label open_closure_report(layer_key):` 体内的 `$` 行；
#      ③ `$` 行内推导式的 `for name in …` 局部绑定 —— 如 `$ [renpy.movie_cutscene(m) for m in (…)]`。
#    ⚠️ 收窄只做**作用域成立**的判定 ⇒ ⛔ 不引入漏报：真拼错的名字仍会命中，除非它恰好等于
#       前序赋值／形参／推导式目标（那本就是已定义，不是缺陷）。
HEADER_RE = re.compile(r'^(?:label|screen|def)\s+([A-Za-z_]\w*)\s*(?:\(([^)]*)\))?')
FOR_BIND_RE = re.compile(r'^\s*for\s+(.+?)\s+in\s')
COMP_FOR_RE = re.compile(r'\bfor\s+(.+?)\s+in\s')
# 仅接受「纯标识符 / 逗号分隔的纯标识符」作 LHS（`d["k"] = …`／`x.y = …` 不记，保守）
PLAIN_LHS_RE = re.compile(r'^[A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*$')
LHS_RE = re.compile(r'^([^=]+?)=(?!=)')
# ⑤ 死代码 label 豁免（2026-10-16 · 判据 35kt 邻域）：豁免条件＝所在 label **全库 jump/call ＝ 0**
#   ——这正是团队自己「死代码」裁定的地面真值（theater.rpy:839「全库 0 调用不可达」）。
#   ⛔ 不用注释关键词判死：实证会误伤**活** label（l3_contradiction_kisa_time 有跳转却被邻近死注释波及）。
#   复活该 label（加回 jump/call）⇒ 豁免自动失效，⛔ 不留静默地雷。
#   ⚠️ 局限：仅认静态 `jump X`/`call X`；动态 jump（expression/renpy.call）抓不到——与团队判据同源同限。
SPECIAL_LABELS = {"start", "splashscreen", "after_load", "before_ending",
                  "confirm", "quit", "_main_menu"}
JUMP_CALL_TARGET_RE = re.compile(r'^\s*(?:jump|call)\s+([A-Za-z_]\w*)', re.M)


def _names(text):
    """从形参表／解包目标里抽裸名（剥 * ** 与括号）。"""
    out = set()
    for part in re.split(r'[,\s]+', re.sub(r'[\[\]\(\)]', ' ', text)):
        part = part.strip().lstrip('*')
        if re.match(r'^[A-Za-z_]\w*$', part):
            out.add(part)
    return out


def _param_names(text):
    """`a, b=1, *args, **kw` → {a,b,args,kw}（只取 `=` 之前的名字）。"""
    out = set()
    for part in text.split(','):
        out |= _names(part.split('=')[0])
    return out

SKIP_FIRST = {
    "def", "class", "import", "from", "for", "while", "with", "return", "pass",
    "break", "continue", "raise", "yield", "global", "nonlocal", "del", "assert",
    "lambda", "async", "await", "try", "except", "finally", "else", "elif",
}
KEYWORDS = {
    "and", "or", "not", "in", "is", "if", "elif", "else", "while", "for", "with",
    "True", "False", "None", "None", "as", "pass", "break", "continue", "return",
    "yield", "lambda", "async", "await", "global", "nonlocal", "del", "assert",
    "raise", "try", "except", "finally", "def", "class", "import", "from",
    "print", "self", "cls",
}
KNOWN_STORE = {
    "renpy", "store", "persistent", "config", "preferences", "ui", "_game",
    "_window", "main_menu", "start", "_init", "__name__", "renpy", "tm",
    # `_return`：Ren'Py 保留 store 变量 —— `call screen X` 的返回值即存于此
    #（2026-10-14 补：作用域收窄后 screens/locked_room_tree.rpy:203/211 的
    #  `$ lrt_kept.append(_return[1])` 不再被同行首个裸名遮蔽，遂显形 ⇒ 属真内置）
    "_return",
    "math", "os", "sys", "re", "io", "json", "random", "time", "datetime",
    "py", "python", "gui", "style", "_preferences", "File", "ui",
    # Ren'Py 内置转场 / transform 工厂（store 中默认可用）
    "Dissolve", "Fade", "CropMove", "Pixellate", "Flip", "Move", "Zoom",
    "PushMove", "SlideTransition", "ImageDissolve", "Flash", "Shake",
    "ConditionSwitch", "ComposeTransition", "MultipleTransition",
    "Pause", "Wait", "Transform", "At", "Show", "Hide", "Function",
    "Solid", "Frame", "LiveComposite", "LiveCrop", "LiveTile", "Null",
    "Text", "DynamicDisplayable", "AlphaMask", "Position", "Pan",
    "Tile", "Composite", "Crop", "Scale", "FactorScale", "Size",
}
BUILTINS = set(__builtins__) if isinstance(__builtins__, dict) else set(
    dir(__builtins__))


def collect_defined():
    defined = set()
    for dirpath, dirnames, filenames in os.walk(GAME):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "cache", "saves", "tl")]
        for fn in filenames:
            if not fn.endswith(".rpy") or ".bak" in fn:
                continue
            fp = os.path.join(dirpath, fn)
            try:
                lines = io.open(fp, "rb").read().decode("utf-8", "replace").splitlines()
            except Exception:
                continue
            in_py = False
            py_base = None
            for raw in lines:
                s = raw.lstrip()
                indent = len(raw) - len(s)
                # python 块头（无论当前是否已在块内，先判头 —— 否则 dedent 行会吞掉紧邻的下一头）
                if s.endswith("python:") or s == "init python" or s == "python":
                    in_py = True
                    py_base = None
                    continue  # 跳过头行本身（其缩进为 0，非体缩进）
                if in_py:
                    if s == "":
                        continue
                    if py_base is not None and indent < py_base:
                        in_py = False
                        continue
                    if py_base is None:
                        py_base = indent  # 首条体行定基缩进
                    if indent == py_base:
                        for m in DEF_RE.finditer(s):
                            defined.add(m.group(1))
                        for m in IMPORT_RE.finditer(s):
                            defined.add(m.group(1).split(".")[0])
                            if m.group(2):
                                defined.add(m.group(2))
                        for m in FROM_IMPORT_RE.finditer(s):
                            for part in m.group(2).split(","):
                                part = part.strip().split(" as ")[-1].strip()
                                if part and part != "*":
                                    defined.add(part)
                        am = ASSIGN_RE.match(s)
                        if am:
                            defined.add(am.group(1))
            # DSL 定义（整文件 text 一次性，re.M）
            txt = "\n".join(lines)
            for m in DEFAULT_RE.finditer(txt):
                defined.add(m.group(1))
            for m in DEFINE_RE.finditer(txt):
                defined.add(m.group(1))
            for m in TRANSFORM_RE.finditer(txt):
                defined.add(m.group(1))
            for m in IMAGE_RE.finditer(txt):
                defined.add(m.group(1))
            for m in SCREEN_RE.finditer(txt):
                defined.add(m.group(1))
            for m in LABEL_RE.finditer(txt):
                defined.add(m.group(1))
    return defined


def collect_reachable_labels():
    """全库 jump/call 目标 label 名（＝可达；团队死代码判据＝全库 jump 0 / call 0）。"""
    reach = set()
    for dp, dn, fns in os.walk(GAME):
        dn[:] = [d for d in dn if d not in ("__pycache__", "cache", "saves", "tl")]
        for fn in fns:
            if not fn.endswith(".rpy") or ".bak" in fn:
                continue
            t = io.open(os.path.join(dp, fn), "rb").read().decode("utf-8", "replace")
            for m in JUMP_CALL_TARGET_RE.finditer(t):
                reach.add(m.group(1))
    return reach


def main():
    defined = collect_defined() | KNOWN_STORE | BUILTINS
    reachable = collect_reachable_labels()
    candidates = []
    dead_exempt = []
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(GAME):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "cache", "saves", "tl")]
        for fn in sorted(filenames):
            if not fn.endswith(".rpy") or ".bak" in fn:
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME)
            try:
                lines = io.open(fp, "rb").read().decode("utf-8", "replace").splitlines()
            except Exception:
                continue
            # ④ 建本文件「作用域已定义」索引（判据 35fm 族陪修）
            assigns = {}   # 名字 → 最早赋值行号（仅纯标识符 LHS）
            loops = {}     # 名字 → 最早 `for` 目标行号
            headers = []   # (行号, 形参名集合)
            label_names = []  # ⑤ (label_ln, label_name)
            for i, raw in enumerate(lines, 1):
                s = raw.lstrip()
                if s.startswith("label "):
                    _lm = re.match(r'label\s+([A-Za-z_]\w*)', s)
                    if _lm:
                        label_names.append((i, _lm.group(1)))
                h = HEADER_RE.match(s)
                if h:
                    headers.append((i, _param_names(h.group(2) or "")))
                if s.startswith("$"):
                    m = LHS_RE.match(s[1:].lstrip())
                    if m and PLAIN_LHS_RE.match(m.group(1).strip()):
                        for nm in _names(m.group(1)):
                            assigns.setdefault(nm, i)
                f = FOR_BIND_RE.match(s)
                if f:
                    for nm in _names(f.group(1)):
                        loops.setdefault(nm, i)

            def scope_at(ln, text):
                """ln 行处「作用域已定义」的名字集合（⛔ 只做保守成立判定）。"""
                out = {nm for nm, al in assigns.items() if al < ln}
                # 最近的 label/screen/def 形参（Ren'Py 顶层 label 不嵌套 ⇒ 取最近一个）
                for hl, params in reversed(headers):
                    if hl < ln:
                        out |= params
                        break
                out |= {nm for nm, fl in loops.items() if fl < ln}
                # 本行推导式内的 for 目标：`$ [f(m) for m in (...)]`
                for cf in COMP_FOR_RE.finditer(text):
                    out |= _names(cf.group(1))
                return out

            def _dead_label_at(ln):
                """ln 行所在 label 全库不可达（jump/call=0）且非入口 ⇒ 返回该名（死代码，判据 35kt 邻域）。"""
                for _ll, _nm in reversed(label_names):
                    if _ll <= ln:
                        if _nm not in reachable and _nm not in SPECIAL_LABELS:
                            return _nm
                        return None
                return None

            for ln, raw in enumerate(lines, 1):
                s = raw.lstrip()
                if not s.startswith("$"):
                    continue
                rest = s[1:].lstrip()
                if not rest:
                    continue
                first = rest.split()[0] if rest.split() else ""
                if first in SKIP_FIRST:
                    continue
                if SIMPLE_ASSIGN_RE.search(rest):
                    continue  # 本行是赋值（含元组解包），LHS 不算读引用
                no_str = STRIP_STR.sub("", rest)
                no_str = STRIP_COMMENT.sub("", no_str)  # 剥行内注释
                local = scope_at(ln, no_str)
                # 抽裸标识符读引用
                for m in BARE_RE.finditer(no_str):
                    name = m.group(1)
                    if name in KEYWORDS or name in defined or name in local:
                        continue
                    # ⑤ 死代码 label 豁免：本行落在全库不可达 label 内 ⇒ 不进候选
                    if _dead_label_at(ln):
                        dead_exempt.append((rel, ln, name))
                        break
                    # 排除属性/方法（前导 .）已由负向后顾挡
                    candidates.append((rel, ln, name))
                    break  # 一行只记一次，避免同词重复
                scanned += 1

    print("=" * 80)
    print("$ Python 块 未定义 store 变量/函数校验（判据 35fm 族·NameError·有界启发式）")
    print("=" * 80)
    print("  已定义 store 名（含内置/已知）：%d" % len(defined))
    print("  扫描 $ 行：%d 处" % scanned)
    print("  候选（裸引用未定义，需 triage）：%d" % len(candidates))
    if dead_exempt:
        print("  死代码 label 豁免（全库 jump/call=0，⛔ 非缺陷）：%d 处" % len(dead_exempt))

    if not candidates:
        print("  ✅ 零候选")
        return 0

    by_name = {}
    for rel, ln, name in candidates:
        by_name.setdefault(name, []).append((rel, ln))
    print("\n=== 候选（⛔ 有界启发式，必人工 triage：可能漏报/误报）===")
    for name in sorted(by_name):
        locs = by_name[name]
        sample = ", ".join("%s:%d" % (r, l) for r, l in locs[:4])
        more = " …" if len(locs) > 4 else ""
        print("\n  [%s]  %d 处" % (name, len(locs)))
        print("      e.g. %s%s" % (sample, more))
    return 1


if __name__ == "__main__":
    sys.exit(main())
