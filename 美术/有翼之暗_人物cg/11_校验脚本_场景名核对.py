#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
场景名核对脚本 —— 防止编号错位 / 场景名填错 / 漏场景

背景：第八轮发现今镜多侍摩 06-15 整体错位一位（漏了「06 窗前抽雪茄」和
「15 检阅今镜重工」，直接从 07 的内容填到 06 号上）。原因是生成时没有逐条
对照说明书里的场景清单。本脚本把这道人工核对自动化。

原理：解析 00_开始读这里_交接说明书.md 中每个角色的「场景清单」代码块，
与 05_现有立绘全量/<角色>/ 下的文件名逐条比对，报出三类问题：
  - 缺号：清单里有但文件没有
  - 错名：编号对上了但场景名不一致（错位 / 张冠李戴）
  - 多余：文件有但清单里没有

用法：
    python3 11_校验脚本_场景名核对.py            # 全量核对
    python3 11_校验脚本_场景名核对.py 今镜多侍摩   # 只核对指定角色（可传多个）

退出码：0 = 全部通过；1 = 发现问题
"""

import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
SPEC = os.path.join(BASE, "00_开始读这里_交接说明书.md")
STORE = os.path.join(BASE, "05_现有立绘全量")

# 角色小节形如：
#   ### 1. 香月实朝 🟡（基准已就绪）
#   ### 2. 麦卡托鲇 ✅ **已完成 20/20**      ← 注意这种没有括号，早期版本漏匹配
ROLE_HEAD = re.compile(r"^###\s+(\d+)\.\s*(.+)$")


def clean_role_name(raw):
    """从标题里抽出纯角色名：去掉状态 emoji、括号后缀、加粗标记"""
    s = re.sub(r"\*\*.*?\*\*", "", raw)          # 去掉 **已完成 20/20**
    s = re.sub(r"[（(].*?[)）]", "", s)           # 去掉（基准已就绪）
    # 去掉状态 emoji（🟡🟢🔴🔵⚪✅…）。用码位范围而非枚举，
    # 早期版本只枚举了 🟡✅🔴⚪，导致「今镜加奈绘🟢」带 🟢 残留、匹配不上目录。
    s = re.sub(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF"
               r"\U0001F000-\U0001F2FF️]", "", s)
    return s.strip()


def parse_spec():
    """解析说明书，返回 {角色名: {序号: 场景名}}

    只解析紧跟在「场景清单：」之后的代码块，避免把正文段落误当清单。
    """
    roles = {}
    cur = None
    in_block = False
    pending = False       # 刚见到「场景清单：」，等下一个围栏
    with open(SPEC, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            m = ROLE_HEAD.match(line)
            if m:
                cur = clean_role_name(m.group(2))
                roles.setdefault(cur, {})
                in_block = False
                pending = False
                continue

            if line.strip().startswith("场景清单"):
                pending = True
                in_block = False
                continue

            if line.strip() == "```":
                if pending and not in_block:
                    in_block = True
                    pending = False
                elif in_block:
                    in_block = False
                continue

            if not in_block or cur is None:
                continue

            m2 = re.match(r"^\s*(\d{2})\s+(.+?)\s*$", line)
            if m2:
                num = int(m2.group(1))
                name = re.sub(r"\s*✅.*$", "", m2.group(2)).strip()
                roles[cur][num] = name
    return roles


def norm(s):
    """归一化场景名用于比对：去空格、去标点、全角转半角"""
    s = re.sub(r"\s+", "", s)
    s = s.replace("（", "(").replace("）", ")")
    s = re.sub(r"[·・、，,。\.!！?？:：;；'\"“”‘’\-—_/]", "", s)
    return s


def core(s):
    """核心名：在 norm 基础上再去掉括号及其内容。

    清单里常有补充说明，如「玄关扶帽檐（基准，帽檐下露出锐利双目）」、
    「哈尔滨青年时期（1918）」，而文件名只留主干。这类差异属可接受，
    降级为提示而非错误。
    """
    return re.sub(r"\(.*?\)", "", norm(s))


def match_level(want, got):
    """返回 2=完全一致 / 1=核心一致（仅括号差异）/ 0=不匹配"""
    nw, ng = norm(want), norm(got)
    if nw == ng:
        return 2
    cw, cg = core(want), core(got)
    if cw and cw == cg:
        return 1
    return 0


def main():
    only = sys.argv[1:] or None
    roles = parse_spec()
    problems = 0
    checked = 0

    for role in sorted(roles):
        if only and role not in only:
            continue
        spec = roles[role]
        if not spec:
            continue
        folder = os.path.join(STORE, role)
        if not os.path.isdir(folder):
            continue

        files = [f for f in os.listdir(folder) if f.lower().endswith(".jpg")]
        actual = {}
        for f in files:
            m = re.search(r"_(\d{2})_", f)
            if m:
                actual[int(m.group(1))] = f

        issues = []
        notes = []
        for num in sorted(spec):
            want = spec[num]
            if num not in actual:
                issues.append(("缺号", num, want, "—"))
                continue
            fname = actual[num]
            # 文件名里的场景名部分
            got = re.sub(r"^.*?_\d{2}_", "", fname)
            got = re.sub(r"\.jpg$", "", got, flags=re.I)
            lv = match_level(want, got)
            if lv == 0:
                issues.append(("错名", num, want, got))
            elif lv == 1:
                notes.append((num, want, got))
        for num in sorted(actual):
            if num not in spec:
                issues.append(("多余", num, "—", actual[num]))

        checked += 1
        if issues:
            problems += len(issues)
            print(f"\n❌ {role}")
            for kind, num, want, got in issues:
                if kind == "缺号":
                    print(f"   缺号 {num:02d}  应为「{want}」，无文件")
                elif kind == "错名":
                    print(f"   错名 {num:02d}  应为「{want}」，实为「{got}」")
                else:
                    print(f"   多余 {num:02d}  清单无此项，文件「{got}」")
        else:
            extra = f"，{len(notes)} 处括号差异" if notes else ""
            print(f"✅ {role}（{len(spec)}/{len(actual)} 对齐{extra}）")

        # 括号/补充说明差异放在角色名下，不计为问题
        if notes:
            head = f"   ⓘ {role}" if not issues else "   ⓘ"
            print(f"{head}：{len(notes)} 处仅括号/补充说明差异（可接受）")
            for num, want, got in notes:
                print(f"       {num:02d} 清单「{want}」→ 文件「{got}」")

    print(f"\n核对 {checked} 个角色，共 {problems} 处问题。")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
