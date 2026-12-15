#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试台词存在性筛查（screen）：tests/*.rpy 里的中文期望串，必须在 YYZA/game 里出现过。

背景（2026-12-15）：`tests/` 的中文台词是**硬编码期望值**，剧本一改就静默腐化——
表现为测试超时或 `assert` 失败，排查成本高。两例实证：d2 早晨「我又躺了一会儿……」、
d5 落日「（天暗了，回城里去。）」，剧本里均已改词。

口径：
  · 只抽 `click "…"` / `advance until "…"` / `pause until "…"` 三个动词的字面量；
  · 只查含中日韩汉字的串（纯英文多为 QA 标记，另由 define 提供）；
  · 跳过含 `[` `{` 的串（Ren'Py 插值/格式，天然动态）；
  · 跳过以 `QA ` 开头的串（测试自建 label 的旁白）。
命中即 rc=1（候选，人工复核）；扫描面为空 rc=2（⛔ 不假装通过）。
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, "tests")
GAME = os.path.join(ROOT, "YYZA", "game")

VERB = re.compile(r'\b(?:click|advance\s+until|pause\s+until)\s+"((?:[^"\\]|\\.)*)"')
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def game_haystack():
    chunks = []
    for dirpath, _dirnames, filenames in os.walk(GAME):
        for fn in filenames:
            if not fn.endswith(".rpy"):
                continue
            try:
                with open(os.path.join(dirpath, fn), "r", encoding="utf-8", errors="replace") as fh:
                    chunks.append(fh.read())
            except OSError:
                continue
    return "\n".join(chunks)


def test_haystack():
    chunks = []
    for fn in sorted(os.listdir(TESTS)):
        if not fn.endswith(".rpy"):
            continue
        try:
            with open(os.path.join(TESTS, fn), "r", encoding="utf-8", errors="replace") as fh:
                chunks.append(fh.read())
        except OSError:
            continue
    return "\n".join(chunks)


def self_defined(text, tests_text):
    """测试自己定义的旁白/标记/菜单项，不算剧本期望。"""
    quoted = re.escape(text)
    return bool(re.search(r'(?m)^\s*"%s"\s*$' % quoted, tests_text)          # label 里的 say
                or re.search(r'(?m)^\s*"%s"\s*:\s*$' % quoted, tests_text)    # menu 选项
                or re.search(r'(?m)^\s*define\s+\w+\s*=\s*"%s"\s*$' % quoted, tests_text))


def load_whitelist():
    path = os.path.join(TESTS, "_caption_whitelist.txt")
    allowed = {}
    if not os.path.isfile(path):
        return allowed
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            text, _, reason = line.partition("\t")
            allowed[text.strip()] = reason.strip()
    return allowed


def collect(tests_text, whitelist):
    found = []
    for fn in sorted(os.listdir(TESTS)):
        if not fn.endswith(".rpy"):
            continue
        # legacy 迁移档刻意引用「旧流程」文案，与现行剧本不同步属预期
        if "legacy" in fn:
            continue
        path = os.path.join(TESTS, fn)
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, 1):
                for literal in VERB.findall(line):
                    text = literal.replace('\\"', '"')
                    if not CJK.search(text):
                        continue
                    if "[" in text or "{" in text:
                        continue
                    if text.startswith("QA "):
                        continue
                    if text in whitelist:
                        continue
                    if self_defined(text, tests_text):
                        continue
                    found.append((fn, lineno, text))
    return found


def main():
    if not os.path.isdir(TESTS) or not os.path.isdir(GAME):
        print("ERROR: tests/ 或 YYZA/game/ 不存在，扫描面不成立")
        return 2

    tests_text = test_haystack()
    whitelist = load_whitelist()
    entries = collect(tests_text, whitelist)
    if not entries:
        print("ERROR: 未抽到任何中文期望串（正则失配？）")
        return 2

    hay = game_haystack()
    unique = {}
    for fn, lineno, text in entries:
        unique.setdefault(text, (fn, lineno))

    missing = [(t, fn, ln) for t, (fn, ln) in unique.items() if t not in hay]
    print("扫描 tests/*.rpy 期望串: %d 处 / 去重 %d 条" % (len(entries), len(unique)))

    if missing:
        print("=== 候选 %d 条（剧本里找不到，可能已改词） ===" % len(missing))
        for text, fn, ln in sorted(missing):
            print('  [%s:%d] "%s"' % (fn, ln, text))
        print("RESULT: REVIEW（候选 %d 条）" % len(missing))
        return 1

    print("RESULT: PASS（全部期望串仍在剧本中）")
    return 0


if __name__ == "__main__":
    sys.exit(main())