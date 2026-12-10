# -*- coding: utf-8 -*-
"""音频 mixer ↔ 设置页滑块门禁：**每个被通道使用的 mixer 都必须在设置页有玩家可调的滑块**。

为什么要有这条门禁（2026-10-25 · 音量分组）：
  Ren'Py 的 `renpy.music.register_channel(name, mixer="x")` 会建出一个新 mixer，
  但**建 mixer 不会自动给它一个滑块**。官方 `renpy/audio/music.py:set_mixer` 的 docstring 原话：
  「You can create your own mixer, but will need to add a preference if you wish to allow the user
   to set it.」⇒ 少了滑块，该 mixer 的音量永远停在默认 1.0，玩家无法调，而**没有任何检查器会红**：
  不是语法错、不是缺文件、不是布局问题。本轮 `ambience` 从 sfx 拆出独立 mixer 时正是靠人肉记得加滑块，
  故固化成门禁。

判据：
  · rc=0 PASS  所有被注册通道使用的 mixer 在 screens.rpy 里都有对应滑块
  · rc=1 FAIL  点名「哪个 mixer / 哪个通道 / 缺哪种写法」，并给可照抄的修法
  · rc=3 ENV   找不到 YYZA/game 或 screens.rpy

识别的滑块写法（两种都算覆盖）：
  1. `bar value Preference("mixer <mixer> volume")`     —— 自定义 mixer 的**规范写法**
  2. `bar value Preference("<alias> volume")`           —— 引擎内建别名：music→music / sound→sfx / voice→voice / main→main
  3. `bar value MixerValue("<mixer>")`                  —— 直接绑 MixerValue 的等价写法

用法：
  python tools/check_audio_mixers.py
  python tools/check_audio_mixers.py --root <项目根>     # 供阳性对照用
"""
import argparse
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))

# 引擎内建别名：Preference("<alias> volume") 实际作用于哪个 mixer
#   出处：renpy/common/00preferences.rpy L622-627 mixer_names = {main, music, sound→sfx, voice, all}
ALIAS = {"main": "main", "music": "music", "sound": "sfx", "voice": "voice"}

# 非字面量 mixer 实参 → 实参值（引擎默认值，出处 renpy/config.py:736 movie_mixer = "music"）
NONLITERAL_MIXER = {
    "config.movie_mixer": "music",
    "renpy.config.movie_mixer": "music",
}

REG_OPEN = "register_channel("
SETMIX_OPEN = "set_mixer("

PREF_RE = re.compile(r"""Preference\(\s*["']([^"']+)["']""")
MIXERVAL_RE = re.compile(r"""MixerValue\(\s*["']([^"']+)["']""")


def split_args(argtext):
    """按顶层逗号切参数（忽略括号/引号内的逗号）。"""
    out, buf, depth, quote = [], [], 0, None
    for ch in argtext:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch in "([{":
            depth += 1
            buf.append(ch)
        elif ch in ")]}":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if "".join(buf).strip():
        out.append("".join(buf).strip())
    return out


def call_args(text, start):
    """从 `start`（指向 '(' 之后）取出平衡括号内的参数文本；返回 (argtext, end_index)。"""
    depth, i, quote = 1, start, None
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == quote and text[i - 1] != "\\":
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[start:i], i
        i += 1
    return text[start:], len(text)


def literal_value(arg):
    """把实参文本解析成 mixer 名：字面量 / 已知非字面量常量 / 其他 → None。"""
    arg = arg.strip()
    m = re.fullmatch(r"""["']([^"']+)["']""", arg)
    if m:
        return m.group(1)
    if arg in NONLITERAL_MIXER:
        return NONLITERAL_MIXER[arg]
    return None


def scan_rpy(path):
    """扫一个 .rpy，产出 (channel, mixer, 行号) 三元组。"""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    flat = text.replace("\r\n", "\n")
    found = []

    for opener in (REG_OPEN, SETMIX_OPEN):
        idx = 0
        while True:
            pos = flat.find(opener, idx)
            if pos < 0:
                break
            idx = pos + len(opener)
            # 跳过 `xxx.register_channel(` 里的点名无妨——两种写法都是引擎 API
            argtext, _ = call_args(flat, pos + len(opener))
            args = split_args(argtext)
            if not args:
                continue
            line_no = flat.count("\n", 0, pos) + 1
            channel = literal_value(args[0])
            if channel is None:
                continue          # 通道名非字面量（如循环变量）⇒ 不判
            mixer, mixer_raw = None, None
            for a in args[1:]:
                if a.startswith("mixer="):
                    mixer_raw = a[len("mixer="):].strip()
                    mixer = literal_value(mixer_raw)
                    break
            if mixer_raw is None and len(args) >= 2:
                mixer_raw = args[1].strip()
                mixer = literal_value(mixer_raw)
            if mixer_raw is None:
                continue          # 没给 mixer ⇒ 引擎按位置默认，不在本门禁判据内
            found.append((channel, mixer, mixer_raw, line_no, os.path.basename(path)))
    return found


def scan_sliders(screens_path):
    """扫设置页，返回被滑块覆盖的 mixer 集合。"""
    with open(screens_path, encoding="utf-8", errors="replace") as f:
        text = f.read().replace("\r\n", "\n")
    ident = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
    covered = set()
    for m in PREF_RE.finditer(text):
        arg = m.group(1).strip()
        if not arg.endswith(" volume"):
            continue
        head = arg[: -len(" volume")].strip()
        if head.startswith("mixer "):
            name = head[len("mixer "):].strip()
            # 注释里的占位写法（如 docstring 抄的 Preference("mixer <mixer> volume")）不算覆盖
            if ident.match(name):
                covered.add(name)
        elif head in ALIAS:
            covered.add(ALIAS[head])
    for m in MIXERVAL_RE.finditer(text):
        name = m.group(1).strip()
        if ident.match(name):
            covered.add(name)
    return covered


def main():
    ap = argparse.ArgumentParser(description="音频 mixer ↔ 设置页滑块门禁")
    ap.add_argument("--root", default=os.path.dirname(HERE), help="项目根目录")
    args = ap.parse_args()

    game = os.path.join(args.root, "YYZA", "game")
    screens = os.path.join(game, "screens.rpy")
    if not os.path.isdir(game):
        print("ENV 找不到游戏目录：%s" % game)
        return 3
    if not os.path.exists(screens):
        print("ENV 找不到设置页文件：%s" % screens)
        return 3

    regs = []
    for dirpath, dirnames, filenames in os.walk(game):
        dirnames[:] = [d for d in dirnames if d not in ("saves", "cache", "__pycache__", "_archive")]
        for fn in sorted(filenames):
            if fn.endswith(".rpy"):
                regs.extend(scan_rpy(os.path.join(dirpath, fn)))

    covered = scan_sliders(screens)

    print("设置页滑块覆盖的 mixer：%s" % ("、".join(sorted(covered)) or "（无）"))
    print("项目自行注册的通道：%d 个" % len(regs))
    for channel, mixer, raw, line, fn in sorted(regs):
        tag = "✅" if (mixer and mixer in covered) else "❌"
        shown = mixer if mixer else ("未解析实参 %s" % raw)
        print("  %s %-16s mixer=%-12s (%s:%d)" % (tag, channel, shown, fn, line))

    bad = [(c, mix, raw, ln, fn) for (c, mix, raw, ln, fn) in regs if not mix or mix not in covered]
    if bad:
        print("\nFAIL %d 个通道的 mixer 在设置页没有滑块 ⇒ 玩家永远调不了这组音量：" % len(bad))
        for c, mix, raw, ln, fn in sorted(bad):
            if mix:
                print("    mixer=%s（通道 %s，%s:%d）" % (mix, c, fn, ln))
                print("      修法：在 screens.rpy 的 screen preferences() 里加一行"
                      "  bar value Preference(\"mixer %s volume\")" % mix)
            else:
                print("    通道 %s 的 mixer 实参无法静态解析：%s（%s:%d）" % (c, raw, fn, ln))
                print("      修法：改成字面量 mixer=\"...\"；确属引擎常量请在 check_audio_mixers.py"
                      " 的 NONLITERAL_MIXER 里登记")
        return 1

    print("\nPASS 全部 %d 个通道的 mixer 都有玩家可调滑块（%s）"
          % (len(regs), "、".join(sorted({m for _, m, _, _, _ in regs})) or "无"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
