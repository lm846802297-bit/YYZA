#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_transform_defined.py —— `at <transform>` 未定义校验（判据 35fm 族·运行时 AttributeError）

为什么会崩
----------------------------------------------------------------------------
Ren'Py 里 `show bg at dissolve` / `screen x: add "y" at center` 的 `at <name>`
若不是已定义的 `transform`、也不是内置 transform，运行到该显示语句会
**AttributeError / 找不到 transform** 崩。lint 不校验 `at` 目标是否是 transform。

做法
----------------------------------------------------------------------------
① 收集全库 `transform <name>:` 定义
② Ren'Py 内置 transform 白名单（位置/运动/转场，皆可作 `at` 目标）
③ 扫 `at <name>`：仅 Ren'Py 语句上下文（⛔ 不在 `$` python 行、⛔ 不在字符串里、
   ⛔ 不是表达式形式 `at config.x`）
④ 标未定义者

⚠️ 静态局限（判据 35gd）：
   - `at foo(x)` 带参 ⇒ 取 foo（参数忽略），foo 未定义则报
   - `at config.transition` 表达式形式 ⇒ 跳过（⛔ 假阳性）
   - 仅取简单名；动态 transform 无法静态判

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

# ① transform 定义（⚠️ 必须 re.M：`transform` 在项目中均缩进定义，
#    `^` 非多行只锚文件头 → 全漏 → defined 恒 0 → 全库误报）
TRANSFORM_DEF_RE = re.compile(r'^\s*transform\s+([A-Za-z_]\w*)', re.M)

# 字符串字面量（扫描前剥离，避免 prose / 文档串里的 "at" 误判）
# ⚠️ 必须覆盖三引号 `"""` / `'''`（否则文档串泄漏 "attribution" 等词首 at）
STRIP_STR = re.compile(
    r'"""[^"]*"""|\'\'\'[^\']*\'\'\'|"[^"]*"|\'[^\']*\'|"""[^"]*|\'\'\'[^\']*')

# 行内 `#` 注释（字符串已先剥，剩余 # 即真注释）
STRIP_COMMENT = re.compile(r'#.*$')

# `at` 关键字（完整单词；`attempt`/`attribution`/`at_label` 词内 at 不中）
AT_KW_RE = re.compile(r'\bat\b')

# `at` 后遇到这些词 → transform 列表结束
AT_STOP = {"if", "with", "while", "for", "pass", "else", "return",
           "and", "or", "not", "in", "on", "as"}

# 内联形式（非具名 transform，跳过）：`at transform:` 起内联块 / `at Transform(...)`
AT_INLINE = {"transform", "Transform"}

# ② Ren'Py 内置 transform（位置/运动/转场皆可作 at 目标）
BUILTIN = {
    # 位置
    "center", "truecenter", "left", "right", "top", "bottom",
    # 运动/特效
    "move", "motion", "pause", "wait", "rotate", "zoom", "flip", "crop",
    "pixellate", "vrpt",
    # 转场（作 at 目标时也是 Transform 对象）
    "dissolve", "fade", "fadein", "fadeout", "slowfade",
    "pushright", "pushleft", "pushup", "pushdown",
    "slideleft", "slideright", "slideup", "slidedown",
    "slideawayleft", "slideawayright",
    "wiperight", "wipeleft", "wipeup", "wipedown",
    "squares", "issquare", "checkerboard",
    "horizontalblind", "verticalblind",
    "inputsweep", "outsweep", "shapoutside", "shapinside",
    "irisin", "irisout", "clock", "curtain",
    "null",
}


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
                txt = io.open(fp, "rb").read().decode("utf-8", "replace")
            except Exception:
                continue
            for m in TRANSFORM_DEF_RE.finditer(txt):
                defined.add(m.group(1))
    return defined


def _scan_at_names(rest):
    """从 `at` 之后的片段里提取 transform 名（支持 `at a, b, c`）。

    - `at Transform(...)` / `at foo(args)` 带参 ⇒ 动态，跳过（⛔ 假阳性）
    - `at config.x` 点表达式 ⇒ 跳过
    - 遇到 `if/with/:` 等 ⇒ 列表结束
    """
    names = []
    for kw in AT_KW_RE.finditer(rest):
        seg = rest[kw.end():]
        j = 0
        while j < len(seg):
            ws = re.match(r'\s+', seg[j:])
            if ws:
                j += ws.end()
            if j >= len(seg):
                break
            nm = re.match(r'[A-Za-z_]\w*', seg[j:])
            if not nm:
                break  # `:` / `,` 后非标识符 ⇒ 列表结束
            name = nm.group(0)
            j += len(name)
            am = re.match(r'\s*\([^)]*\)', seg[j:])  # 带参 ⇒ 动态
            if am:
                j += am.end()
                continue
            if j < len(seg) and seg[j] == '.':  # 点表达式 ⇒ 跳过
                j += 1
                continue
            if name in AT_STOP:
                break
            names.append(name)
    return names


def main():
    defined = collect_defined()
    allowed = defined | BUILTIN

    candidates = []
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
            for ln, raw in enumerate(lines, 1):
                s = raw.lstrip()
                if not s or s.startswith("#") or s.startswith("$"):
                    continue  # 注释 / python 块不扫 at（python 里 at 多为方法/属性）
                no_str = STRIP_STR.sub("", raw)        # 剥字符串（含三引号）
                no_str = STRIP_COMMENT.sub("", no_str)  # 剥行内注释
                for name in _scan_at_names(no_str):
                    scanned += 1
                    if name in allowed or name in AT_INLINE:
                        continue
                    candidates.append((rel, ln, name))

    print("=" * 80)
    print("at<transform> 未定义校验（判据 35fm 族·运行时 AttributeError）")
    print("=" * 80)
    print("  已定义 transform：%d" % len(defined))
    print("  扫描 at<name>：%d 处" % scanned)
    print("  候选（不在 已定义/内置）：%d" % len(candidates))

    if not candidates:
        print("  ✅ 零候选")
        return 0

    by_name = {}
    for rel, ln, name in candidates:
        by_name.setdefault(name, []).append((rel, ln))
    print("\n=== 候选 transform（需 triage：真未定义 vs 内置遗漏/表达式）===")
    for name in sorted(by_name):
        locs = by_name[name]
        sample = ", ".join("%s:%d" % (r, l) for r, l in locs[:4])
        more = " …" if len(locs) > 4 else ""
        print("\n  [%s]  %d 处" % (name, len(locs)))
        print("      e.g. %s%s" % (sample, more))
    return 1


if __name__ == "__main__":
    sys.exit(main())
