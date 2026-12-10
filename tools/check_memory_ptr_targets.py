# -*- coding: utf-8 -*-
"""check_memory_ptr_targets.py —— 记忆「指针目标」完整性（screen · 2026-10-10 新增）

⭐ 为什么需要它（真实失败模式）：
   `tools/check_memory_pointers.py` **只查行首主语编号**
   （即 `35xx ... → 细则 MEMORY_DETAIL.md 35yy` 里的 **`35xx`**），
   ⛔ 查不出**尾部指针目标 `35yy`** 是否存在。

   实测踩坑：`MEMORY.md` L129 行首是 `35bs`（正确），
   但**尾部**写 `→ 细则 MEMORY_DETAIL.md 35bf` —— 而 `35bf` **已被删除**
   ⇒ 真幽灵指针，而 `check_memory_pointers` 报 **0**。

⭐ DETAIL 的「编号节」有 **4 种书写形态**（实测穷举，见 35bk 判据）：
   A. `### 35xx（说明）`                        —— 编号紧跟标题
   B. `### MEMORY 瘦身裁下 · 35xx（原 L204）`   —— 瘦身裁下块
   C. `### <文字> 35xx …`                       —— 标题中间夹文字
   D. `裁下条文（35xx）`                         —— 行内形态
   ⛔ 只认 A 会**误报 9 处**（我第一版就是这样，被 35br 复算抓住）。

退出码：0 = 全部有效 ｜ 1 = 有失效目标（候选，须人工确认）｜ 2 = 环境缺失
"""
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEM = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY.md")
DET = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY_DETAIL.md")

# ⚠️ Windows 保留名防护（判据 35cb）
RESERVED = {"nul", "con", "aux", "prn"} | {f"com{i}" for i in range(1, 10)} | \
           {f"lpt{i}" for i in range(1, 10)}

# MEMORY 里「指针目标」的形态：`MEMORY_DETAIL.md 35xx`（可含反引号/粗体）
TARGET_PATS = [
    re.compile(r"MEMORY_DETAIL\.md[`\s*]*(3[0-9][a-z]{1,2})\b"),
]
# 排除：「正文索引在 MEMORY.md」这类反向提法
EXCLUDE = ("本文索引", "正文索引在", "见 MEMORY.md")


def detail_sections(det):
    """返回 DETAIL 里所有「有编号节」的编号集合（认全 4 种形态）。"""
    have = set()
    for line in det.split("\n"):
        s = line.strip()
        if not s.startswith("#"):
            continue
        # A / B / C：编号出现在**标题行内**（允许前面有 ≤40 字符的文字）
        m = re.match(r"^#{2,4}\s*.{0,40}?\b(3[0-9][a-z]{1,2})\b", s)
        if m:
            have.add(m.group(1))
    # D：行内「裁下条文（35xx）」
    have |= set(re.findall(r"裁下条文[（(](3[0-9][a-z]{1,2})[）)]", det))
    # E：**区间形态**（`35r–35ac 原文存档`）⇒ 展开区间内全部编号
    #    ⚠️ 实测漏报来源：只认起点会漏掉终点（我第一版误报 35ac 即此因）
    for m in re.finditer(r"(3[0-9][a-z]{1,2})\s*[–—\-~]\s*(3[0-9][a-z]{1,2})", det):
        a, b = m.group(1), m.group(2)
        if a[:2] != b[:2]:
            continue
        pre = a[:2]
        seq = [pre + c for c in _letters()] + \
              [pre + c1 + c2 for c1 in _letters() for c2 in _letters()]
        try:
            i, j = seq.index(a), seq.index(b)
        except ValueError:
            continue
        if i <= j:
            have |= set(seq[i:j + 1])
    return have


def _letters():
    return "abcdefghijklmnopqrstuvwxyz"


def main():
    for p in (MEM, DET):
        if not os.path.exists(p):
            print(f"⚠️ 环境缺失：{p}")
            return 2

    mem = open(MEM, encoding="utf-8", errors="replace").read()
    det = open(DET, encoding="utf-8", errors="replace").read()
    have = detail_sections(det)

    bad = []
    total = 0
    for i, line in enumerate(mem.split("\n"), 1):
        if any(x in line for x in EXCLUDE):
            continue
        for pat in TARGET_PATS:
            for m in pat.finditer(line):
                tgt = m.group(1)
                total += 1
                if tgt not in have:
                    bad.append((i, tgt, line.strip()[:96]))

    print(f"MEMORY 指针目标 {total} 个；DETAIL 有编号节 {len(have)} 个")
    if bad:
        print(f"\n⚠️ 失效目标 {len(bad)} 处（⛔ 须人工确认）：")
        for i, tgt, txt in bad:
            print(f"  L{i}: 目标 {tgt} 不存在")
            print(f"      {txt}")
        print("\n⇒ 推荐修法：把细则**补进** DETAIL（指针本来就该有内容）；")
        print("  ⛔ 别直接改编号 —— 那会造成两条判据撞号（见 35bs）。")
        return 1

    print("✅ 所有指针目标均存在")
    return 0


if __name__ == "__main__":
    sys.exit(main())
