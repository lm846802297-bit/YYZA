#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""skill 元数据检查 —— 防「字段被吞进 description 折叠块」等 YAML 结构错误。

🔴 为什么需要它（2026-10-10 Round 8 取证）：
    DSH 靠 skill 的 `description` **决定何时加载** ⇒ 它的**正确性至关重要**。
    实测 17 个 skill 里 **2 个有 YAML 结构错误**：
      · `.dsh/skills/reachability-audit/SKILL.md` —— `agent_created: true` 被吞
      · `.dsh/skills/u-series-scout/SKILL.md` —— 同上
    根因：`description: >-`（YAML 折叠块）后续行**必须缩进**；
      而 `agent_created: true` 写成了**非缩进**却**位于块中间** ⇒
      YAML 把它当**块内文本** ⇒ 它不是独立字段，而是 **description 的一部分**。
    后果：description 尾部多出 `agent_created: true` 字样；
      且 `agent_created` 字段**丢失**（若 DSH 靠它判来源，会失效）。

⭐ 判据（四段，全部可机械化）：
    ① **frontmatter 存在**（`---` 包裹）且含 `name` + `description`
    ② **description 非空**（含折叠块时取块内容）
    ③ 🔴 **无字段被吞**（折叠块内不得出现形如 `key: value` 的**非缩进**行）
    ④ **name 与目录名一致**（DSH 按目录发现 skill）

用法：
    python tools/check_skill_meta.py            # 检查全部 skill
    python tools/check_skill_meta.py --list     # 列出各 skill 元数据

退出码：0 = 全部合规 ｜ 1 = 有问题 ｜ 2 = 环境问题
"""
import glob
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

SKILL_GLOB = ".dsh/skills/*/SKILL.md"


def parse_frontmatter(txt):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", txt, re.S)
    return m.group(1) if m else None


def get_description(fm):
    """取 description 的有效值（含折叠块）。"""
    lines = fm.split("\n")
    for i, l in enumerate(lines):
        m = re.match(r"^description:\s*(.*)$", l)
        if not m:
            continue
        inline = m.group(1).strip()
        if inline and inline not in (">-", ">", "|", "|-"):
            return inline
        # 折叠块 ⇒ 收集后续缩进行
        parts = []
        for j in range(i + 1, len(lines)):
            l2 = lines[j]
            if not l2.strip():
                continue
            if not l2.startswith((" ", "\t")):
                break
            parts.append(l2.strip())
        return " ".join(parts)
    return ""


def find_swallowed_fields(fm):
    """找被吞进折叠块的字段（折叠块内形如 `key: value` 的缩进行）。"""
    lines = fm.split("\n")
    blk = None
    for i, l in enumerate(lines):
        if re.match(r"^description:\s*[>|]", l):
            blk = i
            break
    if blk is None:
        return []
    out = []
    for j in range(blk + 1, len(lines)):
        l = lines[j]
        if not l.strip():
            continue
        if not l.startswith((" ", "\t")):
            break
        # 缩进行里形如 `key: value`（键只含字母数字下划线连字符）
        if re.match(r"^\s+[a-zA-Z_][\w-]*:\s*\S", l):
            out.append((j + 1, l.strip()))
    return out


def main():
    args = sys.argv[1:]
    files = sorted(glob.glob(SKILL_GLOB))
    if not files:
        print(f"!! 找不到 skill（{SKILL_GLOB}）")
        return 2

    rows, bad = [], []
    for p in files:
        name_dir = os.path.basename(os.path.dirname(p))
        txt = open(p, encoding="utf-8", errors="replace").read()
        fm = parse_frontmatter(txt)
        probs = []
        if fm is None:
            probs.append("无 frontmatter（缺 --- 包裹）")
            rows.append((name_dir, 0, probs))
            bad.append((name_dir, probs))
            continue
        # ① name + description
        nm = re.search(r"^name:\s*(\S+)", fm, re.M)
        if not nm:
            probs.append("缺 `name` 字段")
        elif nm.group(1).strip() != name_dir:
            probs.append(f"`name`({nm.group(1)}) ≠ 目录名({name_dir})")
        desc = get_description(fm)
        # ② description 非空
        if not desc:
            probs.append("`description` 为空")
        # ③ 无字段被吞
        sw = find_swallowed_fields(fm)
        for ln, content in sw:
            probs.append(f"L{ln} 字段被吞进 description 折叠块: {content[:40]}")
        rows.append((name_dir, len(desc), probs))
        if probs:
            bad.append((name_dir, probs))

    if "--list" in args:
        print(f"{'skill':36} {'desc长度':>8}  状态")
        print("─" * 92)
        for name, dl, probs in rows:
            print(f"{name:36} {dl:>8}  {'✅' if not probs else '❌ ' + probs[0][:40]}")
        return 1 if bad else 0

    print("=" * 96)
    print(f"skill 元数据检查（{len(files)} 个）")
    print("=" * 96)
    print(f"  ✅ 合规: {len(files) - len(bad)}")
    print(f"  ❌ 有问题: {len(bad)}")

    if bad:
        print()
        print("⛔ 问题清单：")
        for name, probs in bad:
            print(f"\n   .dsh/skills/{name}/SKILL.md")
            for p in probs:
                print(f"      · {p}")
        print()
        print("⇒ 修复：")
        print("   · **字段被吞** ⇒ 把该字段移到折叠块**之后**（或给它正确缩进）")
        print("     例：`agent_created: true` 应移到 `description` 块结束之后")
        return 1

    print()
    print("✅ 全部 skill 元数据合规")
    return 0


if __name__ == "__main__":
    sys.exit(main())
