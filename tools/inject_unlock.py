# -*- coding: utf-8 -*-
"""Phase 5: 向剧本注入 unlock_cg() / unlock_music() / chapter_title"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import re, os

GAME = os.path.join(os.path.dirname(__file__), '..', 'YYZA', 'game')
SCRIPT_DIR = os.path.join(GAME, 'script')

# ---- 1. 解析 audio_map.rpy ----
with open(os.path.join(GAME, 'data', 'audio_map.rpy'), 'r', encoding='utf-8') as f:
    content = f.read()
MUSIC_MAP = {}
for m in re.finditer(r'"(\w+)"\s*:\s*"([^"]+)"', content):
    passage, bgm_file = m.group(1), m.group(2)
    bgm_key = re.sub(r'\.(mp3|ogg|flac)$', '', bgm_file)
    MUSIC_MAP[passage] = bgm_key
print(f"✅ audio_map.rpy: {len(MUSIC_MAP)} 条映射")

# ---- 2. 章节标题 ----
CHAPTERS = {
    'd0_detective.rpy': ('序章', '序章 · 侦探事务所'),
    'd1_arrival.rpy':   ('第一日', '第一日 · 赴馆'),
    'd2_encounter.rpy': ('第二日', '第二日 · 邂逅'),
    'd3_amine.rpy':     ('第三日', '第三日 · 畝傍'),
    'd4_sizuma.rpy':    ('第四日', '第四日 · 静马'),
    'd5_makkato.rpy':   ('第五日', '第五日 · 麦卡托'),
    'd6_kagamigi.rpy':  ('第六日', '第六日 · 镝木'),
    'd7_church.rpy':    ('第七日', '第七日 · 教会'),
    'epilogue.rpy':     ('尾声', '尾声 · 落幕'),
}

total_cg = total_music = 0

for fname, (ch_name, ch_subtitle) in CHAPTERS.items():
    fpath = os.path.join(SCRIPT_DIR, fname)
    if not os.path.exists(fpath):
        continue

    with open(fpath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    new_lines = []
    cg_count = music_count = 0
    title_inserted = False

    for i, line in enumerate(lines):
        # 2a. 第一个 label → 在 label 行后插入 chapter_title
        if not title_inserted and re.match(r'^(label\s+\w+)', line):
            new_lines.append(line)
            new_lines.append(f'    with chapter_title("{ch_name}", "{ch_subtitle}")\n')
            title_inserted = True
            continue

        # 2b. scene cg_xxx → unlock_cg
        cg_m = re.match(r'^(\s*)scene\s+(cg_\w+)', line)
        if cg_m:
            new_lines.append(line)
            new_lines.append(f'{cg_m.group(1)}$ unlock_cg("{cg_m.group(2)}")\n')
            cg_count += 1
            continue

        # 2c. $ play_bg("passage") → unlock_music
        bg_m = re.match(r'^(\s*)\$\s*play_bg\("(\w+)"\)', line)
        if bg_m:
            new_lines.append(line)
            bgm = MUSIC_MAP.get(bg_m.group(2))
            if bgm:
                new_lines.append(f'{bg_m.group(1)}$ unlock_music("{bgm}")\n')
                music_count += 1
            continue

        new_lines.append(line)

    with open(fpath, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)

    tag = '✅' if title_inserted else '❌'
    print(f'  {fname:25s} CG={cg_count:2d} Music={music_count:2d} {tag}')
    total_cg += cg_count
    total_music += music_count

# manor.rpy（E6 无标题）
mp = os.path.join(SCRIPT_DIR, 'manor.rpy')
if os.path.exists(mp):
    with open(mp, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    nl, cc, mc = [], 0, 0
    for line in lines:
        cm = re.match(r'^(\s*)scene\s+(cg_\w+)', line)
        if cm:
            nl.append(line)
            nl.append(f'{cm.group(1)}$ unlock_cg("{cm.group(2)}")\n')
            cc += 1
            continue
        bm = re.match(r'^(\s*)\$\s*play_bg\("(\w+)"\)', line)
        if bm:
            nl.append(line)
            bgm = MUSIC_MAP.get(bm.group(2))
            if bgm:
                nl.append(f'{bm.group(1)}$ unlock_music("{bgm}")\n')
                mc += 1
            continue
        nl.append(line)
    with open(mp, 'w', encoding='utf-8') as f:
        f.writelines(nl)
    print(f'  {"manor.rpy":25s} CG={cc:2d} Music={mc:2d} (E6)')
    total_cg += cc
    total_music += mc

print(f'\n===== CG={total_cg}  Music={total_music}  标题={len(CHAPTERS)} =====')