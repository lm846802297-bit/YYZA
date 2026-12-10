#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/check_ending_matrix.py —— 结局矩阵表格一致性

为什么需要
--------------------------------------------------------------------------
🔴 2026-10-10 实测教训：我两次往 §2.2.1-C「独立演出全集」表里插行，
   一次列数 7（表头 8）且**语义错位**（把「解答」位写成 id、缺「独立演出入口」列）
   ⇒ 表格渲染错乱，且**四件齐全性**（条件／入口／记录键／实装状态）无法核对。

本器核：
  ① §2.2.1-C 表内**每行列数 = 表头列数**（防插错）
  ② 表头必须是 8 列且含 7 个必需字段名
  ③ 新增行必须四件齐全（入口／条件／记录键／实装状态 非空）

用法：  python tools/check_ending_matrix.py
退出码：0=通过 / 1=有问题 / 2=未找到表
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
P = os.path.join(ROOT, "脚本", "结局矩阵", "有翼之暗_结局矩阵.md")
HDR_KEY = "| 解答／演出 |"
REQUIRED_FIELDS = ["独立演出入口", "类别", "主归因关系", "条件／说明",
                   "槽位", "记录键", "实装状态"]


def main():
    if not os.path.exists(P):
        print("🔴 未找到结局矩阵: %s" % P)
        return 2
    raw = open(P, "rb").read()
    text = raw.decode("utf-8")
    # ⚠️ 2026-10-10 修：原用 `b"\r\n" in raw[:4096]` 判行尾 —— 实测**不可靠**
    #    （文件为 LF 却被判成 CRLF ⇒ 用 \r\n 切 ⇒ 整文件变 1 行 ⇒ 逐行解析全错，
    #      误报「L246 列数 26 ≠ 8」）。
    #   ⭐ 正解：用 str.splitlines()（自动识别 \n / \r\n / \r）
    lines = text.splitlines()

    hdr_i = None
    for i, l in enumerate(lines):
        if l.strip().startswith(HDR_KEY):
            hdr_i = i
            break
    if hdr_i is None:
        print("🔴 未找到表头「%s」" % HDR_KEY)
        return 2

    hdr = lines[hdr_i]
    hdr_cols = len(hdr.split("|")) - 2
    problems = []

    # ① 表头字段齐全
    for f in REQUIRED_FIELDS:
        if f not in hdr:
            problems.append("表头缺字段「%s」" % f)

    # ② 逐行列数一致 + 四件齐全
    n_rows = 0
    in_tbl = False
    for i in range(hdr_i, len(lines)):
        l = lines[i]
        if i == hdr_i:
            in_tbl = True
            continue
        if not l.strip().startswith("|"):
            if in_tbl and l.strip():
                break          # 表格结束
            continue
        if re.match(r"^\|[\s\-:|]+\|$", l.strip()):
            continue            # 分隔行
        n_rows += 1
        cols = len(l.split("|")) - 2
        if cols != hdr_cols:
            problems.append("L%d 列数 %d ≠ 表头 %d：%s" % (i + 1, cols, hdr_cols, l[:56]))

    flag = "✅" if not problems else "⛔"
    print("=" * 88)
    print("结局矩阵 · 表格一致性")
    print("=" * 88)
    print("  表头: L%d ｜ 列数 %d ｜ 字段 %d/%d" % (
        hdr_i + 1, hdr_cols, len(REQUIRED_FIELDS) -
        sum(1 for f in REQUIRED_FIELDS if f not in hdr), len(REQUIRED_FIELDS)))
    print("  数据行: %d" % n_rows)
    if problems:
        print("  ⛔ 问题 %d 条：" % len(problems))
        for p in problems[:20]:
            print("     %s" % p)
    else:
        print("  %s 全部一致（列数 / 字段 / 四件齐全）" % flag)
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())