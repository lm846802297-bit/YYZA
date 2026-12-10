#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tools/gen_report_index.py —— 为《推理游戏借鉴机制总报告》生成「章节索引」

为什么需要
--------------------------------------------------------------------------
该报告 **3864+ 行 / 20 万+ 字符**，而单次 read 上限约 **2.6 万字符**
⇒ 整读需 **8 次**。本器生成带**行号**的章节索引 ⇒ 按需**只读需要的节**。

设计（复用看板 gen_kanban_index 的成熟做法）
--------------------------------------------------------------------------
· 只重写 `<!-- REPORT-INDEX-BEGIN -->` ~ `<!-- REPORT-INDEX-END -->` 块内内容
  ⇒ ⛔ 正文零改动（安全）
· 扫描 `## ` 与 `### ` 标题，按「大节 + 子节」两级渲染
· 标 ⭐ 的节（含「不做 / 缓做清单」等关键节）在索引里加星
· 行尾按原文件探测（LF/CRLF）——⚠️ Windows 上必须以 newline="" 写

用法
--------------------------------------------------------------------------
    python tools/gen_report_index.py            # 只预览（不改盘）
    python tools/gen_report_index.py --write    # 写盘
    python tools/check_report_index.py          # 校验行号是否过期

退出码：0=成功 / 1=未找到索引块或目标文件
"""
import argparse
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "docs", "02_系统设计", "推理游戏借鉴机制总报告.md")
BEGIN = "<!-- REPORT-INDEX-BEGIN -->"
END = "<!-- REPORT-INDEX-END -->"

# 索引里要标 ⭐ 的关键节（防重复提议 / 防误读）
STAR_KEYS = ["不做", "缓做", "唯一权威表", "判定三分法", "真正还缺", "当前不可达",
             "已实装", "设计稿未落地"]


def read_text(path):
    raw = open(path, "rb").read()
    text = raw.decode("utf-8")
    eol = "\r\n" if b"\r\n" in raw[:4096] else "\n"
    return text, eol


def collect_headings(lines):
    """返回 [(行号, 层级, 标题原文), ...]。"""
    out = []
    for i, l in enumerate(lines, 1):
        m = re.match(r"^(#{2,3})\s+(.*?)\s*$", l)
        if m:
            out.append((i, len(m.group(1)), m.group(2)))
    return out


def render(rows, total_lines):
    """渲染索引表（两级缩进）。"""
    out = []
    out.append("| 行号 | 节 |")
    out.append("|---|---|")
    n_h2 = sum(1 for r in rows if r[1] == 2)
    for ln, lvl, title in rows:
        star = " ⭐" if any(k in title for k in STAR_KEYS) else ""
        if lvl == 2:
            out.append("| **%d** | **%s**%s |" % (ln, title, star))
        else:
            out.append("| %d | 　%s%s |" % (ln, title, star))
    return out


def build_block(rows, total_lines, ts):
    lines = []
    lines.append(BEGIN)
    lines.append("## 📑 章节索引（由 `tools/gen_report_index.py` 生成 · ⛔ 手改会被覆盖）")
    lines.append("")
    lines.append("> 🔄 生成时间：%s ｜ 报告共 **%d 行** ｜ 节数 **%d**（大节 %d）" % (
        ts, total_lines, len(rows), sum(1 for r in rows if r[1] == 2)))
    lines.append(">")
    lines.append("> ⚠️ 本报告超单次 read 上限（约 2.6 万字符）⇒ **整读需多次**。")
    lines.append("> ✅ 正确姿势：**按下面行号只读需要的节**（`read offset=<行号>`）。")
    lines.append(">")
    lines.append("> ⭐ 标记的节为**关键节**（唯一权威表／不做缓做清单／真正还缺 等）。")
    lines.append("")
    lines.extend(render(rows, total_lines))
    lines.append("")
    lines.append(END)
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="写盘（默认只预览）")
    args = ap.parse_args()

    if not os.path.exists(TARGET):
        print("🔴 目标不存在: %s" % TARGET)
        return 1
    text, eol = read_text(TARGET)
    if BEGIN not in text or END not in text:
        print("🔴 未找到索引块标记（%s / %s）" % (BEGIN, END))
        return 1

    lines = text.split(eol)
    i0 = next(i for i, l in enumerate(lines) if BEGIN in l)
    i1 = next(i for i, l in enumerate(lines) if END in l)

    # 🔴 2026-10-10 修：必须**彻底排除索引块自身**再扫描标题
    #   原实现 `lines[:i0] + [""]*(i1-i0+1) + lines[i1+1:]` 用空行占位 ⇒
    #   索引块里的 `## 📑 章节索引` / `> …行号…` 文本**仍会被后续扫描抓到**
    #   再加上占位空行使行号漂移 ⇒ ⛔ **不幂等**（每跑一次长 11 行）。
    #   ⭐ 正解：用**行号映射**——扫描时跳过索引块区间，行号按原文件计。
    rows = []
    for i, l in enumerate(lines, 1):
        if i0 + 1 <= i <= i1 + 1:      # i0/i1 是 0-based ⇒ 转 1-based 区间
            continue
        m = re.match(r"^(#{2,3})\s+(.*?)\s*$", l)
        if m:
            title = m.group(2)
            if "章节索引" in title:
                continue
            rows.append((i, len(m.group(1)), title))

    import datetime
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    # 🔴 行号偏移修正（否则索引里的行号在写入后立刻过期）：
    #   索引块从 (i1-i0+1) 行变为 len(new_block) 行 ⇒ 之后的内容行号整体平移 delta。
    #   ⚠️ 块长度只取决于**标题条数**（不取决于行号内容）⇒ 两遍法即可收敛。
    old_len = i1 - i0 + 1
    probe = build_block(rows, len(lines), ts)
    delta = len(probe) - old_len
    adj = []
    for ln, lvl, title in rows:
        # i1+1 是块的 1-based 末行；其后的标题要平移
        adj.append((ln + delta if ln > i1 + 1 else ln, lvl, title))
    new_block = build_block(adj, len(lines) + delta, ts)
    # 复验（块长应稳定）
    if len(new_block) != len(probe):
        print("⚠️ 块长不稳定（%d vs %d）——请检查标题目录" % (len(new_block), len(probe)))

    out = lines[:i0] + new_block + lines[i1 + 1:]
    result = eol.join(out)

    print("扫描到大节 %d ／ 子节 %d ／ 总 %d 节" % (
        sum(1 for r in rows if r[1] == 2),
        sum(1 for r in rows if r[1] == 3), len(rows)))
    print("报告总行数: %d" % len(lines))
    print("索引块: 原 L%d~L%d → 新 %d 行" % (i0 + 1, i1 + 1, len(new_block)))

    if not args.write:
        print("\n（预览模式：⛔ 未写盘；加 --write 生效）")
        for l in new_block[:16]:
            print("  %s" % l[:96])
        return 0

    tmp = TARGET + ".tmp_idx"
    with io.open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(result)
    os.replace(tmp, TARGET)
    print("\n✅ 已写盘: %s" % os.path.relpath(TARGET, ROOT).replace("\\", "/"))
    return 0


if __name__ == "__main__":
    sys.exit(main())