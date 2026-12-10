# -*- coding: utf-8 -*-
"""列出「只在 DETAIL 有正文、没有任何索引行」的判据（判据 35ij 的检索补位）。

═══ 为什么需要 ═══
`MEMORY.md` 定位是「薄索引 ≠ 细则仓」（写入规范 ②），上限 9,400 字符。
随着判据增多，**大量判据只有 DETAIL 正文、没有 MEMORY 索引行**——
它们只能靠 `grep` 命中，新人不知道往哪找。

主人 2026-10-29 裁定选 **A：承认「DETAIL 正文＋grep」就是检索路径**，
⇒ 本器把「这条路怎么走」变成**一条命令**，⛔ 不为它们往 MEMORY.md 加索引
（那会撑爆 9,400 上限，且与写入规范 ② 冲突）。

═══ 覆盖口径（四路并集，缺一路就会误报「无索引」）═══
1. `MEMORY.md` 的**正文索引行**：`^- 35xx｜...`
2. `MEMORY.md` 的**任何提及**（已下沉清单里点名也算）
3. `MEMORY_DETAIL.md` 的 `§已下沉判据号册`
（第 4 路＝本器自身，用于输出「零记录」清单）

⚠️ 早期版本只查 1+3 就报「162 条无索引」，**高估**了 36 条
   （这些判据其实在 MEMORY.md 别处以提及形式出现过）。

用法：
    python tools/list_section_only_judgements.py          # 按状态分组统计
    python tools/list_section_only_judgements.py --list   # 打出零记录清单
    python tools/list_section_only_judgements.py --grep 35ek   # 直接看某条正文首行
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MEM = os.path.join(ROOT, '.workbuddy', 'memory', 'MEMORY.md')
DET = os.path.join(ROOT, '.workbuddy', 'memory', 'MEMORY_DETAIL.md')


def load():
    det = io.open(DET, encoding='utf-8', errors='replace').read()
    mem = io.open(MEM, encoding='utf-8', errors='replace').read()

    # ⛔ 标题级别必须覆盖 ## / ### / ####，且要容忍 `§` 前缀。
    # 实测 DETAIL 标题分布：## 452 ｜ ### 189 ｜ #### 1（2026-10-30 实测）。
    # 第一版只写 `^## (35[a-z]{2})` ⇒ 漏掉 189 条三级标题与全部 `## §35xx` 别名节，
    # 把「DETAIL 判据节」误报成 220（真实标题 642、唯一号 584），
    # 进而把「MEMORY 正文索引行」误报成 0（真实 45+/58）。
    secs = {}                       # id -> 标题行
    for m in re.finditer(r'^#{2,4}\s+§?(35[a-z]{2})(.*)$', det, re.M):
        secs.setdefault(m.group(1), m.group(0))

    idx = set()
    for l in mem.split('\n'):
        mm = re.match(r'^- (35[a-z]{2})｜', l)
        if mm:
            idx.add(mm.group(1))

    anywhere = set(re.findall(r'35[a-z]{2}', mem))

    i = det.find('## §已下沉判据号册')
    book = set()
    if i >= 0:
        tail = det[i:]
        end = tail.find('\n## ', 1)
        book = set(re.findall(r'35[a-z]{2}', tail if end < 0 else tail[:end]))

    return det, mem, secs, idx, anywhere, book


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return 0

    det, mem, secs, idx, anywhere, book = load()
    if not secs:
        print('ENV: 解析不到任何 `## 35xx` 判据节（DETAIL 结构变了？）')
        return 3

    # --grep 模式
    if "--grep" in sys.argv:
        i = sys.argv.index("--grep")
        key = sys.argv[i + 1] if i + 1 < len(sys.argv) else ''
        if key not in secs:
            print('没找到判据 %r' % key)
            return 1
        print(secs[key])
        body_start = det.index(secs[key])
        body = det[body_start:body_start + 900]
        print('-' * 70)
        print(body)
        return 0

    covered = idx | anywhere | book
    zero = sorted(k for k in secs if k not in covered)

    print('=' * 74)
    print('判据索引覆盖（MEMORY.md 上限 9,400 字符 ⇒ 只放薄索引）')
    print('=' * 74)
    print('DETAIL 判据节          : %d' % len(secs))
    print('  ├ MEMORY 正文索引行   : %d' % len(set(secs) & idx))
    print('  ├ MEMORY 任何提及     : %d' % len(set(secs) & anywhere))
    print('  └ 号册登记           : %d' % len(set(secs) & book))
    print('四路并集覆盖           : %d / %d' % (len(set(secs) & covered), len(secs)))
    print('零记录（只能 grep 正文）: %d' % len(zero))
    print()
    print('MEMORY.md 当前 %d 字符 ｜ 上限 9400 ｜ 余量 %d'
          % (len(mem), 9400 - len(mem)))
    print()
    print('查零记录判据正文：python tools/list_section_only_judgements.py --grep <35xx>')
    print('或直接：grep -n "^## 35xx" .workbuddy/memory/MEMORY_DETAIL.md')

    if "--list" in sys.argv:
        print('\n零记录清单（%d 条）：' % len(zero))
        for i in range(0, len(zero), 10):
            print('  ' + '／'.join(zero[i:i + 10]))

    return 0


if __name__ == '__main__':
    sys.exit(main())
