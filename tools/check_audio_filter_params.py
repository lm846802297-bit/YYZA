# -*- coding: utf-8 -*-
"""音频滤镜参数合法性筛查（判据 35vz）。

为什么需要它
------------
Ren'Py 8.5.3 的音频滤镜实现在 CS 侧 `renpy/audio/filter.pyx`（已镜像到仓外
`C:\\yyza_vendor\\renpy-cython-src`）。读源码得到的硬事实：

    cdef class Biquad(AudioFilter):
        def __init__(self, kind, frequency=350, q=1.0, gain=0):
            if q < 0.01:  q = 0.01          # ← 静默夹紧，不报错、不警告
            if frequency < 1:  frequency = 1 # ← 同上

⇒ 参数写错时**没有反馈**：lint 全绿、真机不报错、听感只是「好像不对」。
这类「配了等于没配」正是本项目最贵的静默失败（判据 35hz 一族）。

另据同文件 `Reverb()`（`filter.pyx:1017`，注：它是**函数**不是类，内部＝
Comb＋WetDry＋Lowpass 的组合）的 docstring：`resonance` 应在 0~1，
「Too large values will cause the reverb to go out of control」。

检查什么
--------
1. **Biquad 族**（Lowpass/Highpass/Bandpass/Notch/Allpass/Peaking/Lowshelf/Highshelf
   以及直接 `Biquad(kind, ...)`）：`q < 0.01` 或 `frequency < 1` ⇒ 会被引擎静默夹紧
   ⇒ FAIL 级（rc=1）。
2. `frequency > 20000`（44.1k 采样率下超过 Nyquist）⇒ WARN（灯不红，但要人看一眼）。
3. `Reverb(resonance=…)` 不在 (0, 1] ⇒ WARN（>1 会失控，≤0 等于没有混响）。
4. `WetDry(wet=…/dry=…)` 或 `Reverb(wet=…/dry=…)` 为负 ⇒ WARN（等效反相，多半是笔误）。

退出码（遵循本项目检查器语义）
    0 = 无 FAIL 级问题（WARN 可有，会逐条列出）
    1 = 有 FAIL 级问题（参数会被静默夹紧）
    3 = 环境不满足（找不到 YYZA/game）

用法
    python tools/check_audio_filter_params.py [--root YYZA/game] [--quiet]

⛔ 射程：只扫 .rpy 里的字面量调用。参数若来自变量/表达式（如 `q=_q`）⇒ 记账为
「无法静态判定」并计入末行披露，⛔ 不假装它合格。
"""

import argparse
import io
import os
import re
import sys

# 模块级编码护栏：GBK 管道下不崩（判据 35iq 族；⛔ 不能只在 main() 里做）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DEFAULT_ROOT = os.path.join("YYZA", "game")

# ──────────────────────────────────────────────────────────────────────────
# 引擎侧参数表（单一事实源 · 判据 35vr：阈值只能从这里取，⛔ 别在 judge() 里另写一份）
# 取证：C:/yyza_vendor/renpy-cython-src/renpy/audio/filter.pyx @ 8.5.3.26051504
#   Biquad.__init__ :272-286   Reverb() :1017-1100   Delay.__init__ :848-874
#   Comb.__init__   :909-965   WetDry.__init__ :989-1000   Multiply :734
# ⚠️ 「夹紧」= 引擎**静默改值**（不抛异常、不警告、lint 无感）⇒ 写进去的值实际不生效。
# ──────────────────────────────────────────────────────────────────────────
BIQUAD_KIND_NAMES = (
    "lowpass", "highpass", "bandpass", "lowshelf",
    "highshelf", "peaking", "notch", "allpass",
)

ENGINE_PARAMS = [
    # (类/函数, 参数, 默认值, 有效域, 越界行为, 取证行)
    ("Biquad", "kind", "-", "8 种之一：%s" % "/".join(BIQUAD_KIND_NAMES),
     "非法 ⇒ raise ValueError（唯一会报错的）", "filter.pyx:274"),
    ("Biquad", "frequency", "350", ">= 1 Hz",
     "<1 ⇒ **静默夹成 1**", "filter.pyx:280-281"),
    ("Biquad", "q", "1.0", ">= 0.01",
     "<0.01 ⇒ **静默夹成 0.01**", "filter.pyx:277-278"),
    ("Biquad", "gain", "0", "任意（仅 shelf/peaking 有意义）",
     "无夹紧、无校验", "filter.pyx:292"),
    ("Reverb", "resonance", "0.5", "(0, 1]",
     ">1 失控（自激）、<=0 等于没有混响；**不抛异常**", "filter.pyx:1017,1047"),
    ("Reverb", "dampening", "880", "Hz，>0",
     "作为内部 lowpass 拐点；<=0 未校验", "filter.pyx:1018"),
    ("Reverb", "wet / dry", "1.0 / 1.0", ">= 0",
     "负值＝反相（不报错、听感异常）", "filter.pyx:1019-1020"),
    ("Reverb", "delay_multiplier", "1.0", "> 0", "缩放全部延迟时间；<=0 未校验", "filter.pyx:1021"),
    ("Delay", "delay", "-", "秒，>= 0.01 才建缓冲",
     "<0.01 ⇒ **该延迟被整体跳过**（近似空操作）", "filter.pyx:867-874"),
    ("Comb", "delay", "-", "秒，>= 0.01 才建缓冲", "<0.01 ⇒ 同上，跳过", "filter.pyx:942-965"),
    ("Comb", "multiplier", "1.0", "任意", "反馈增益；|x|>1 会发散（未校验）", "filter.pyx:909"),
    ("WetDry", "wet / dry", "1.0 / 1.0", ">= 0", "负值＝反相", "filter.pyx:989-1000"),
    ("Multiply", "multiplier", "-", "任意", "纯乘法，0＝静音", "filter.pyx:734"),
]

# 由表派生的判定阈值（⛔ 别在这里之外写数字）
BIQUAD_Q_MIN = 0.01          # filter.pyx:277-278
BIQUAD_FREQ_MIN = 1.0        # filter.pyx:280-281
NYQUIST_44K = 20000.0        # 44.1 kHz 的 Nyquist/2；仅 WARN 提示
REVERB_RESONANCE_MAX = 1.0   # filter.pyx:1047「should be between 0 and 1」


def print_engine_params():
    """打印引擎侧参数表（--params；给写代码的人查，⛔ 不需要记）。"""
    print("引擎侧音频滤镜参数表（filter.pyx @ 8.5.3.26051504）")
    print("%-9s %-18s %-10s %-32s %-40s %s" %
          ("类/函数", "参数", "默认", "有效域", "越界行为", "取证"))
    for row in ENGINE_PARAMS:
        print("%-9s %-18s %-10s %-32s %-40s %s" % row)
    print("")
    print("⇒ 只有 kind 与 Sequence/Crossfade 的子过滤器类型会 raise；其余越界一律静默。")


BIQUAD_KINDS = ("lowpass", "highpass", "bandpass", "notch", "allpass",
                "peaking", "lowshelf", "highshelf")

# 形如  .Lowpass(  或  af.Lowpass(  或  Biquad(
_KIND_CALL = re.compile(
    r"(?:\.|\b)(Lowpass|Highpass|Bandpass|Notch|Allpass|Peaking|Lowshelf|Highshelf)\s*\(")
_BIQUAD_CALL = re.compile(r"\bBiquad\s*\(")
_REVERB_CALL = re.compile(r"\bReverb\s*\(")
_WETDRY_CALL = re.compile(r"\bWetDry\s*\(")

NUM = r"[-+]?\d+(?:\.\d+)?"
_KW = {
    "frequency": re.compile(r"\bfrequency\s*=\s*(%s)" % NUM),
    "q": re.compile(r"\bq\s*=\s*(%s)" % NUM),
    "gain": re.compile(r"\bgain\s*=\s*(%s)" % NUM),
    "resonance": re.compile(r"\bresonance\s*=\s*(%s)" % NUM),
    "dampening": re.compile(r"\bdampening\s*=\s*(%s)" % NUM),
    "wet": re.compile(r"\bwet\s*=\s*(%s)" % NUM),
    "dry": re.compile(r"\bdry\s*=\s*(%s)" % NUM),
}


def _args_text(text, open_paren_pos, max_len=400):
    """从 '(' 位置起做括号匹配，返回实参子串（失败则取一段截断文本）。"""
    depth = 0
    i = open_paren_pos
    end = min(len(text), open_paren_pos + max_len)
    while i < end:
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[open_paren_pos + 1:i]
        i += 1
    return text[open_paren_pos + 1:end]


def _lineno(text, pos):
    return text.count("\n", 0, pos) + 1


def scan_text(text, relpath):
    """扫描一份 .rpy 文本，返回 (calls, unknown)。

    calls: list of dict(kind, line, args, values, relpath)
    unknown: 无法静态判定的调用数（实参里含非字面量）
    """
    calls = []
    unknown = 0

    def collect(pattern, name_from_call):
        nonlocal unknown
        for m in pattern.finditer(text):
            args = _args_text(text, text.index("(", m.start()))
            kind = name_from_call(m)
            values, has_var = {}, False
            for key, pat in _KW.items():
                mm = pat.search(args)
                if mm:
                    values[key] = float(mm.group(1))
                elif re.search(r"\b%s\s*=" % key, args):
                    has_var = True
            if has_var or (not values and args.strip()):
                # 有参数但抓不到字面量 ⇒ 交给运行时，静态不判
                unknown += 1
            calls.append({
                "relpath": relpath,
                "line": _lineno(text, m.start()),
                "kind": kind,
                "args": " ".join(args.split())[:120],
                "values": values,
            })

    collect(_KIND_CALL, lambda m: m.group(1).lower())
    collect(_BIQUAD_CALL, lambda m: "biquad")
    collect(_REVERB_CALL, lambda m: "reverb")
    collect(_WETDRY_CALL, lambda m: "wetdry")
    return calls, unknown


def judge(calls):
    """返回 (fails, warns, unjudged)。每条 = (位置字符串, 说明)。"""
    fails, warns, unjudged = [], [], []
    for c in calls:
        loc = "%s:%d  %s()" % (c["relpath"], c["line"], c["kind"])
        v = c["values"]
        if c["kind"] in BIQUAD_KINDS or c["kind"] == "biquad":
            q, f = v.get("q"), v.get("frequency")
            if q is not None and q < BIQUAD_Q_MIN:
                fails.append((loc, "q=%g < %g ⇒ 引擎静默夹到 %g（filter.pyx:277-278），写的值不生效" % (q, BIQUAD_Q_MIN, BIQUAD_Q_MIN)))
            if f is not None and f < BIQUAD_FREQ_MIN:
                fails.append((loc, "frequency=%g < %g ⇒ 引擎静默夹到 %g（filter.pyx:280-281）" % (f, BIQUAD_FREQ_MIN, BIQUAD_FREQ_MIN)))
            if f is not None and f > NYQUIST_44K:
                warns.append((loc, "frequency=%g > %g（超过 44.1k 的 Nyquist）" % (f, NYQUIST_44K)))
            if q is None and f is None and c["args"]:
                unjudged.append(loc)
        elif c["kind"] == "reverb":
            r = v.get("resonance")
            if r is not None and not (0 < r <= 1.0):
                warns.append((loc, "resonance=%g 不在 (0,1]：>1 会失控、≤0 等于没有混响" % r))
        if c["kind"] in ("wetdry", "reverb"):
            for key in ("wet", "dry"):
                val = v.get(key)
                if val is not None and val < 0:
                    warns.append((loc, "%s=%g 为负（等效反相，多半是笔误）" % (key, val)))
    return fails, warns, unjudged


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    ap = argparse.ArgumentParser(description="音频滤镜参数合法性筛查")
    ap.add_argument("--root", default=DEFAULT_ROOT, help="扫描根（默认 YYZA/game）")
    ap.add_argument("--quiet", action="store_true", help="只打末行摘要")
    ap.add_argument("--params", action="store_true", help="只打印引擎侧参数表后退出")
    args = ap.parse_args(argv)

    if getattr(args, "params", False):
        print_engine_params()
        return 0

    root = args.root
    if not os.path.isdir(root):
        print("[ENV] 找不到扫描根：%s" % root)
        return 3

    all_calls, total_unknown, n_files = [], 0, 0
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            if not name.endswith(".rpy"):
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path).replace(os.sep, "/")
            try:
                text = io.open(path, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if not any(p.search(text) for p in (_KIND_CALL, _BIQUAD_CALL,
                                                _REVERB_CALL, _WETDRY_CALL)):
                continue
            n_files += 1
            calls, unk = scan_text(text, rel)
            all_calls.extend(calls)
            total_unknown += unk

    fails, warns, unjudged = judge(all_calls)

    if not args.quiet:
        for loc, why in fails:
            print("  ❌ %s ｜ %s" % (loc, why))
        for loc, why in warns:
            print("  ⚠️ %s ｜ %s" % (loc, why))
        if unjudged:
            print("  ⏸ 参数非常量、静态不判 %d 处：%s" % (len(unjudged), ", ".join(unjudged[:6])))

    print("滤镜调用 %d 处 / 涉及 %d 个 .rpy ｜ FAIL 级 %d ｜ WARN %d ｜ 静态不判 %d"
          % (len(all_calls), n_files, len(fails), len(warns), total_unknown))
    if fails:
        print("结论：有参数会被引擎静默夹紧 ⇒ rc=1（改参数或改判断依据）")
        return 1
    print("结论：无静默夹紧风险 ⇒ rc=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
