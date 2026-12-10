#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_dialogue_speaker_defined.py —— 对话说话人（Character）未定义校验（判据 35fm 族·运行时崩溃）

为什么会崩
----------------------------------------------------------------------------
Ren'Py 的 say 语句是 `角色变量 "台词"`（如 `kisarazu "……"`）。若 `kisarazu`
不是已定义的 `Character`（拼写错／被改名／删除），运行到该行会**直接 NameError 崩**，
且 lint 不报（lint 不解析 say 语句左边标识符是否是 Character）。
这是 VN 最常见的静默崩溃源之一，现有 80+ 检查器未专门覆盖。

做法
----------------------------------------------------------------------------
① 收集全库**已定义**的 Character 变量：
   - `define X = Character(...)` ／ `X = Character(...)`（init python）
   - `DynamicCharacter` ／ `ADVCharacter` 等同族
② 内置说话人（narrator/centered/nvl…）＋ check_ai_slop_style 的 SPEAKERS 白名单
③ 扫脚本里 `NAME "台词"` 型 say 语句，取说话人 token
④ 排除 Ren'Py / screen 关键字（scene/show/text/label…）后，
   凡说话人不在「已定义 ∪ 内置 ∪ 白名单」⇒ 候选（运行时 NameError）

⚠️ 静态局限（⛔ 假阴性，非假阳性）：
   - `char (exclusive=True) "…"` 这类带括号/表达式说话人无法静态判定 ⇒ 跳过（不报错）
   - 动态 `renpy.say(x, "…")` / `$ x.say(…)` 跳过
   - 局部作用域里 `x = Character(...)` 会被当「已定义」（只会导致假阴性，安全）

退出码：0=无候选 / 1=有候选（需人工 triage）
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

# ① 已定义 Character 变量
CHAR_DEF_RE = re.compile(r'([A-Za-z_]\w*)\s*=\s*(?:Dynamic|ADV)?Character\s*\(')

# ③ say 语句：行首 `TOKEN "..."`（ASCII 双引号串紧跟）
SAY_RE = re.compile(r'^\s*([A-Za-z_]\w*)\s+"([^"]*)"')

# 🔴 上下文判别（判据 35gd）：同形 `background "#222a"` 是屏体样式属性，
#   不是对话；真对话串必含 CJK 汉字／中文标点（`……`／`！？`／`「」`）。
#   ⇒ 要求 say 串含 CJK 才当对话，否则视为属性值跳过（只会产生假阴性，安全）。
CJK_RE = re.compile(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef\u2026]')

# ② 内置说话人
BUILTIN = {
    "narrator", "centered", "vcentered", "nvl", "nvl2", "name_only", "extend",
}

# check_ai_slop_style.SPEAKERS（已知角色白名单，防误伤）
SPEAKERS = {
    "kisarazu", "makkato", "kazuki", "tsujimura", "kozuki", "sugihiko",
    "yugao", "mitsue", "horii", "yamabe", "marie", "kinuyo", "nakamori",
    "unebi", "hisae", "kanae", "shizuma", "narrator", "narrate",
    "_voice_probe_ch",
}

# ④ 排除的 Ren'Py / screen / Python 关键字（这些词后跟字符串不是对话说话人）
KEYWORDS = {
    # Ren'Py 顶层
    "scene", "show", "hide", "label", "menu", "if", "elif", "else", "while",
    "for", "return", "jump", "call", "screen", "transform", "init", "default",
    "define", "python", "style", "tag", "on", "off", "pause", "play", "queue",
    "stop", "with", "camera", "image", "pass", "break", "continue", "import",
    "from", "assert", "del", "global", "nonlocal", "try", "except", "finally",
    "raise", "yield", "await", "async", "lambda", "class", "def", "renpy",
    "store", "float", "int", "str", "true", "false", "none", "and", "or",
    "not", "in", "is",
    # screen 语言
    "text", "textbutton", "button", "imagebutton", "key", "timer", "add",
    "use", "frame", "vbox", "hbox", "viewport", "bar", "input", "mousearea",
    "drag", "fixed", "grid", "side", "window", "null", "has", "dissolve",
    "at",     "viewport", "tooltip", "aria", "action", "hovered", "unhovered",
    "activate", "alternate", "focus", "sensitive", "selected", "value",
    # Ren'Py testsuite DSL（tests_yyza.rpy：`testcase` 内的 `description "…"` 不是说话人）
    "description", "testcase", "testsuite", "advance", "until", "screenshot",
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
            for m in CHAR_DEF_RE.finditer(txt):
                defined.add(m.group(1))
    return defined


def main():
    defined = collect_defined()
    allowed = defined | BUILTIN | SPEAKERS

    candidates = []  # (rel, ln, speaker)
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(GAME):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "cache", "saves", "tl")]
        for fn in sorted(filenames):
            if not fn.endswith(".rpy") or ".bak" in fn:
                continue
            if fn.startswith("_"):
                continue  # 跳过探针/临时文件
            # 🔴 2026-12-10：tests_*.rpy 是 Ren'Py testcase DSL（`click "离开"` /
            #   `pause until …`），不是 say 语句；旧版把 `click` 当说话人 ⇒ 21 处假候选。
            if fn.startswith("tests_"):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME)
            try:
                lines = io.open(fp, "rb").read().decode("utf-8", "replace").splitlines()
            except Exception:
                continue
            for ln, raw in enumerate(lines, 1):
                s = raw.lstrip()
                if not s or s.startswith("#"):
                    continue
                m = SAY_RE.match(raw)
                if not m:
                    continue
                saytext = m.group(2)
                if not CJK_RE.search(saytext):
                    continue  # 屏体样式属性值（#fff/left/True/0.5）≠ 对话
                spk = m.group(1)
                scanned += 1
                if spk in allowed or spk in KEYWORDS:
                    continue
                candidates.append((rel, ln, spk))

    print("=" * 80)
    print("对话说话人未定义校验（判据 35fm 族·运行时 NameError）")
    print("=" * 80)
    print("  已定义 Character 变量：%d" % len(defined))
    print("  扫描 say 语句：%d 行" % scanned)
    print("  候选（说话人不在 已定义/内置/白名单 且非关键字）：%d" % len(candidates))

    if not candidates:
        print("  ✅ 零候选")
        return 0

    # 去重统计（同一说话人可能在多处）
    by_spk = {}
    for rel, ln, spk in candidates:
        by_spk.setdefault(spk, []).append((rel, ln))
    print("\n=== 候选说话人（需人工 triage：真未定义 vs 动态/expression 说话人）===")
    for spk in sorted(by_spk):
        locs = by_spk[spk]
        sample = ", ".join("%s:%d" % (r, l) for r, l in locs[:4])
        more = " …" if len(locs) > 4 else ""
        print("\n  [%s]  %d 处" % (spk, len(locs)))
        print("      e.g. %s%s" % (sample, more))
    return 1


if __name__ == "__main__":
    sys.exit(main())
