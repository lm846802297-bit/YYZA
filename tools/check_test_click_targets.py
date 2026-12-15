#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_test_click_targets.py —— 测试点击文案「一字之差」筛查器（2026-12-15 新增）

【为什么需要它】
Ren'Py 的测试 `click "文案"` 是按按钮文本精确匹配的：剧本里写「〔再翻翻手账〕」，
测试里写成「〔再翻翻手帐〕」，按钮就永远点不中，而报错只会显示 `TestCase timed out after 5.0 seconds`——
看起来像渲染慢或时序问题，实际是一个错字。2026-12-15 实测在 N4 往返回归上就这样空烧了两轮排查。

本器不改测试、不跑引擎，只做静态比对：
  ① 从 `YYZA/game/**/*.rpy` 收集全部字符串字面量，作为「游戏真实文案池」；
  ② 从 `tests/*.rpy` 收集全部 `click "…"` 目标；
  ③ 精确命中的正常；**未精确命中、却在池里存在"只差一个字"的同长近似** ⇒ 报疑似笔误。

为什么只报「只差一个字」，不报「完全找不到」：
  实测完全找不到的有 48/263 条（测试自定义 label 的选项、数据表拼接、动态格式化），
  直接当候选会把 18% 的扫描面变成噪声；而「差一个字」在 ≥5 字的文本上误报极低
  （实测全仓仅 1 条 2 字短词），正好对应「手账/手帐」这类真实事故。

【判据】
  CT-1 疑似笔误：`click` 文本未精确命中，但存在同长且仅一处字符不同的游戏文案（双方长度 ≥ MIN_LEN）。

退出码：0=零候选｜1=有候选（人工复核）｜2=扫描面异常（池太小 / click 太少 / 目录缺失）。

【阳性对照】tools/ctrl_test_click_targets.py —— 把一个 click 改错一个字必红，还原后必绿。

用法：
  python -X utf8 tools/check_test_click_targets.py            # 只报疑似笔误
  python -X utf8 tools/check_test_click_targets.py --all      # 额外列出「完全找不到」的全部条目
  python -X utf8 tools/check_test_click_targets.py --quiet    # 只打印一行摘要
"""
import io
import os
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
GAME = Path(os.environ.get("CTT_GAME") or (ROOT / "YYZA" / "game"))
TESTS = Path(os.environ.get("CTT_TESTS") or (ROOT / "tests"))

MIN_LEN = 5          # 短于此长度的文本不做近似比对（2~4 字很容易「只差一个字」却语义无关）
MIN_POOL = 20000     # 文案池下限：低于此值说明扫描面塌了（目录错/全被排除）
MIN_CLICKS = 150     # click 目标下限：低于此值说明没扫到测试

CLICK_RX = re.compile(r'\bclick\s+"((?:[^"\\]|\\.)*)"')
STR_RX = re.compile(r'"((?:[^"\\]|\\.)*)"')

SKIP_DIRS = {"cache", "_archive", "_archived_bak"}
SKIP_FILE_MARKERS = (".bak",)


def iter_rpy(base, max_depth=None):
    """遍历 .rpy，跳过备份/归档/缓存。max_depth=None 表示不限深度。"""
    base = os.path.abspath(str(base))
    for dirpath, dirnames, filenames in os.walk(base):
        rel = os.path.relpath(dirpath, base)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        if max_depth is not None and depth >= max_depth:
            dirnames[:] = []
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith("_archive")]
        for fn in filenames:
            if not fn.endswith(".rpy"):
                continue
            if any(m in fn for m in SKIP_FILE_MARKERS):
                continue
            yield os.path.join(dirpath, fn)


def read_text(path):
    try:
        with io.open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def strip_comment(line):
    """去掉行尾注释，避免把注释里的示例文案算进池子。"""
    out, in_str, esc = [], False, False
    for ch in line:
        if esc:
            out.append(ch)
            esc = False
            continue
        if ch == "\\":
            out.append(ch)
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            out.append(ch)
            continue
        if ch == "#" and not in_str:
            break
        out.append(ch)
    return "".join(out)


def build_pool():
    """游戏侧全部字符串字面量（含数据表、screen、script）。"""
    pool = set()
    files = 0
    for path in iter_rpy(GAME):
        files += 1
        for line in read_text(path).splitlines():
            for m in STR_RX.finditer(strip_comment(line)):
                pool.add(m.group(1))
    return pool, files


def collect_clicks():
    """tests 顶层的 click 目标；{文本: {文件名...}}。"""
    clicks = {}
    files = 0
    for path in iter_rpy(TESTS, max_depth=2):
        files += 1
        for line in read_text(path).splitlines():
            for m in CLICK_RX.finditer(strip_comment(line)):
                clicks.setdefault(m.group(1), set()).add(os.path.basename(path))
    return clicks, files


def one_char_apart(a, b):
    """等长且只差一个字符。不等长一律 False（本器只判「错字」，不判增删）。"""
    if a == b or len(a) != len(b):
        return False
    diff = 0
    for x, y in zip(a, b):
        if x != y:
            diff += 1
            if diff > 1:
                return False
    return diff == 1


def main():
    quiet = "--quiet" in sys.argv
    show_all = "--all" in sys.argv

    if not GAME.is_dir():
        print("ERROR: 游戏目录不存在：%s" % GAME, file=sys.stderr)
        return 2

    pool, pool_files = build_pool()
    clicks, test_files = collect_clicks()

    print("=" * 78)
    print("check_test_click_targets —— 测试点击文案「一字之差」筛查")
    print("扫描面: 游戏 .rpy %d 个／文案 %d 条｜测试 .rpy %d 个／click 目标 %d 条（去重）"
          % (pool_files, len(pool), test_files, len(clicks)))
    print("=" * 78)

    if len(pool) < MIN_POOL:
        print("⚠ 扫描面异常：游戏文案仅 %d 条（下限 %d）⇒ 目录或排除规则有误" % (len(pool), MIN_POOL))
        return 2
    if len(clicks) < MIN_CLICKS:
        print("⚠ 扫描面异常：click 目标仅 %d 条（下限 %d）⇒ 测试目录或匹配规则有误" % (len(clicks), MIN_CLICKS))
        return 2

    by_len = {}
    for s in pool:
        if len(s) >= MIN_LEN:
            by_len.setdefault(len(s), []).append(s)

    missing = []
    suspects = []
    for text, files in sorted(clicks.items()):
        if text in pool:
            continue
        missing.append((text, files))
        if len(text) < MIN_LEN:
            continue
        for cand in by_len.get(len(text), ()):
            if one_char_apart(text, cand):
                suspects.append((text, cand, sorted(files)))
                break

    if suspects:
        print("🔍 疑似笔误 %d 条（click 文案与游戏文案只差一个字 ⇒ 按钮永远点不中，只会表现为超时）:"
              % len(suspects))
        for text, cand, files in suspects:
            print("   click %-32s ⇒ 游戏写作 %-32s ｜ %s" % (text, cand, ",".join(files)[:60]))
        print("   ⛔ 请对照剧本原文改测试（不是改剧本）——脚本列的就是两边的差异。")
    else:
        print("✅ 零疑似：所有 click 文案与游戏文案都不是「一字之差」")

    if show_all and missing:
        print("-" * 78)
        print("ℹ 完全找不到的 %d 条（多为测试自定义 label 的选项/数据表拼接，仅供人工参考，不计入退出码）:"
              % len(missing))
        for text, files in missing:
            print("   · %-40s ｜ %s" % (text, ",".join(sorted(files))[:50]))

    if quiet:
        print("SUMMARY suspects=%d missing=%d" % (len(suspects), len(missing)))

    return 1 if suspects else 0


if __name__ == "__main__":
    sys.exit(main())