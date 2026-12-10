#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 87 条门禁 · 草案层「历史底稿 / 已裁定撤下内容」标注在场（判据 35ew；主人 m04247 批准）

背景（A-7 取证）：`design/script/重写草案/*.md` 是**已消费的设计快照**，其自述落盘目标
（`YYZA/game/script/ch01.rpy`／`ch02.rpy`／`ch03.rpy`）**均已不存在**（游戏经「按日重切」），
而 `ch01_v2.md` 正文仍写着后来被裁定撤下的自造对白/旁白与错房投放 —— 属**可再感染源**
（本句进游戏的路径就是「草案 → 实装」）。故本器只断言两件事，⛔ 不改任何正文：

  ① 声明失效落盘目标的草案 ⇒ 必须带「⚠️ **历史底稿」状态行（顶部，⛔ 不得作为落盘依据）
  ② 草案内出现的**已裁定撤下短语** ⇒ 就近（±10 行）必须有「⛔ 订正」注（含裁定号）

退出码：0=全绿 ｜ 1=有违规 ｜ 2=扫描面异常（草案目录/原作不在场）
⛔ 阳性对照：tools/ctrl_draft_history_marks.py（5 注入；锚点=短语/状态行本身）
"""
import glob
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRAFT_DIR = os.path.join(ROOT, 'design', 'script', '重写草案')
GAME_DIR = os.path.join(ROOT, 'YYZA', 'game', 'script')
ORIG = os.path.join(ROOT, '脚本', '原作', '有翼之暗.md')

BANNER = '⚠️ **历史底稿'
NOTE = '⛔ 订正'
WIN = 10          # 短语与「⛔ 订正」注的最大行距（上下同）
HEAD_SCAN = 40    # 只在文件头 40 行内找「声明的落盘目标」
TARGET_RE = re.compile(r'YYZA/game/script/([A-Za-z0-9_]+\.rpy)')

# 已被裁定撤下的短语（各带裁定号证据；⛔ 只增不改，新增须同步阳性对照）
PHRASES = [
    ('留给 search_arima', 'm03196：H04 橘核投放归位第 1 日·地狱之门'),
    ('有马。伊都的儿子', 'm02541/m03979：自造旁白（原作 L1-530「有马」零命中）'),
    ('他的身体在地狱之门里面', 'm02541/m03979：自造台词'),
    ('现在裝着两颗头', 'm02541：自造台词（原作 L513→L517 之间无问答）'),
    ('有马的房间里有画架、颜料', 'm03196：原作 L1461＝马照片扩印框画（画架/摹本零命中）'),
    ('（尸体周围，撒着十几个橘核。）', 'm03196：错房现象（橘核属地狱之门密室）'),
    ('add_clue("H04"', 'm03196：错位投放（H04 现归 d1b_ch3.rpy）'),
]

C = []


def ck(title, ok, detail=''):
    C.append((title, bool(ok), detail))


def read(p):
    with open(p, encoding='utf-8', errors='replace') as f:
        return f.read()


def main():
    drafts = sorted(glob.glob(os.path.join(DRAFT_DIR, '*.md')))
    faults = []
    if not os.path.isdir(DRAFT_DIR):
        faults.append('草案目录不在场：' + DRAFT_DIR)
    if not os.path.isfile(ORIG):
        faults.append('原作不在场：' + ORIG)
    if faults:
        print('rc=2 扫描面异常：' + ' ｜ '.join(faults))
        return 2

    need_banner = []
    for p in drafts:
        name = os.path.basename(p)
        text = read(p)
        head = '\n'.join(text.split('\n')[:HEAD_SCAN])
        targets = sorted(set(TARGET_RE.findall(head)))
        dead = [t for t in targets if not os.path.exists(os.path.join(GAME_DIR, t))]
        if targets:
            # ⭐ 29ex（2026-10-25 · 存在性判据普查）：原为 `ck(… , True)`＝恒真断言
            #   （只把「声明了哪些目标/哪些失效」当**读数**打出来，实质判据在下面 L82+ 的
            #   「失效目标必须有历史底稿状态行」）。⇒ 改为打印，不进断言计数。
            print('  ⏭️ %s 声明的落盘目标=%s ｜ 失效=%s' % (name, targets, dead or '—'))
        if dead:
            need_banner.append((name, dead, BANNER in text))
    for name, dead, has in need_banner:
        ck('① %s 目标失效 %s ⇒ 必须有「历史底稿」状态行' % (name, dead), has,
           '' if has else '⛔ 缺顶部状态行')

    hits = 0
    for p in drafts:
        name = os.path.basename(p)
        text = read(p)
        lines = text.split('\n')
        for phrase, why in PHRASES:
            for i, ln in enumerate(lines):
                if phrase not in ln:
                    continue
                hits += 1
                lo, hi = max(0, i - WIN), min(len(lines), i + WIN + 1)
                near = [j for j in range(lo, hi) if NOTE in lines[j]]
                ck('② %s:%d 已裁定撤下短语「%s」⇒ 就近有「⛔ 订正」注' % (name, i + 1, phrase),
                   bool(near), '（%s）%s' % (why, '' if near else '⛔ 缺就近订正注'))

    # ③ 记裁定号（防「有注但没写清裁定」）
    ch01 = read(os.path.join(DRAFT_DIR, 'ch01_v2.md')) if os.path.isfile(os.path.join(DRAFT_DIR, 'ch01_v2.md')) else ''
    for num in ('m03196', 'm02541', 'm03979'):
        ck('③ ch01_v2.md 的订正注含裁定号 %s' % num, num in ch01)

    # ④ 自证（⛔ 防扫描面塌陷造成恒绿）
    ck('④ 自证 · 草案份数 ≥5', len(drafts) >= 5, '实得 %d' % len(drafts))
    ck('④ 自证 · 存在「声明失效目标」的草案 ≥1', len(need_banner) >= 1, '实得 %d' % len(need_banner))
    ck('④ 自证 · 已裁定撤下短语清单非空', len(PHRASES) >= 5, '实得 %d' % len(PHRASES))
    ck('④ 自证 · 命中短语 ≥5（否则说明正文被改写，须复核本器短语表）', hits >= 5, '实得 %d' % hits)

    ok = sum(1 for _, o, _ in C if o)          # ⛔ 判据 35ek：漏 if o 即恒绿
    for t, o, d in C:
        print('%s %s%s' % ('✅' if o else '❌', t, (' ｜ ' + d) if d else ''))
    print('\n汇总：PASS=%d FAIL=%d ｜ 草案 %d 份 ｜ 短语命中 %d ｜ rc=%d'
          % (ok, len(C) - ok, len(drafts), hits, 0 if ok == len(C) else 1))
    return 0 if ok == len(C) else 1


if __name__ == '__main__':
    sys.exit(main())
