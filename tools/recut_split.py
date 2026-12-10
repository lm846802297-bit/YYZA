# -*- coding: utf-8 -*-
"""
recut_split.py — 按日重切 · 物理切分（保名搬家）
==================================================
把 ch01/ch02/ch03.rpy 按 label（含其 PASSAGE 注释头）切成块，依映射表分发到 10 个日文件。
label 名不动 → play_bg/audio_map/跳转零改写；文件结构按日（d0–d7+epilogue+manor）。

用法：python tools/recut_split.py
产出：script/d0_detective.rpy …（新文件）；源文件保持不变，人工验证后改 .bak。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import io, os, re, sys
from collections import OrderedDict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(BASE, 'YYZA', 'game')
SRC = os.path.join(GAME, 'script')

TARGETS = OrderedDict([
    ('d0_detective.rpy', '序章：侦探事务所（两封信）· 入口+周目判据'),
    ('d1_arrival.rpy',   '第1日：赴馆·门厅·伊都/有马/地狱之门'),
    ('d2_encounter.rpy', '第2日：邂逅弧（原 ch01 部分搜查点归此）'),
    ('d3_amine.rpy',     '第3日：畝傍案（新写主战场·空壳）'),
    ('d4_sizuma.rpy',    '第4日：静马·多侍摩·第一层·N1（原入殓所/讲义/选点归此）'),
    ('d5_makkato.rpy',   '第5日：麦卡托登场·湖心双胞胎（原 ch02 前段）'),
    ('d6_kagamigi.rpy',  '第6日：椎月身份·第二层（原 ch02 中段）'),
    ('d7_church.rpy',    '第7日：教堂·第三层·雾绘（原 ch03 前段 + ch02 尾段）'),
    ('epilogue.rpy',     '尾声：暗道→对质→收束（原 ch3_epilogue/dual_memory/confront/final）'),
    ('manor.rpy',        'E6：密室庄+绘本（原 ch3_secret_manor*/world_break/no_answer）'),
])

MAP = {
    # ---- ch01.rpy（23 label）----
    'prologue': 'd0_detective.rpy', 'prologue_look': 'd0_detective.rpy',
    'ch01_start': 'd0_detective.rpy',
    'ch1_arrive': 'd1_arrival.rpy', 'ch1_hall': 'd1_arrival.rpy',
    'ch1_hall_look': 'd1_arrival.rpy', 'ch1_ito': 'd1_arrival.rpy',
    'ch1_arima': 'd1_arrival.rpy', 'search_hub': 'd1_arrival.rpy',
    'search_gate': 'd1_arrival.rpy',
    'search_ito': 'd2_encounter.rpy', 'search_arima': 'd2_encounter.rpy',
    'search_ossuary': 'd4_sizuma.rpy', 'deduce_r01': 'd4_sizuma.rpy',
    'timeline': 'd4_sizuma.rpy', 'night_lv1': 'd4_sizuma.rpy',
    'node_n1': 'd4_sizuma.rpy', 'node_n1_success': 'd4_sizuma.rpy',
    'node_n1_retry': 'd4_sizuma.rpy', 'n1_correct': 'd4_sizuma.rpy',
    'n1_wrong': 'd4_sizuma.rpy', 'accept_ending': 'd4_sizuma.rpy',
    'show_genealogy': 'd4_sizuma.rpy',
    # ---- ch02.rpy（28 label）----
    'ch02_start': 'd5_makkato.rpy', 'ch2_d5_arrive': 'd5_makkato.rpy',
    'ch2_makkato_talk': 'd5_makkato.rpy', 'ch2_twins': 'd5_makkato.rpy',
    'ch2_lake_invite': 'd5_makkato.rpy', 'ch2_search_hub': 'd5_makkato.rpy',
    'ch2_lake_scene': 'd5_makkato.rpy', 'ch2_lake_boat': 'd5_makkato.rpy',
    'ch2_lake_shore': 'd5_makkato.rpy', 'ch2_hisae_grief': 'd5_makkato.rpy',
    'ch2_d5_evening': 'd5_makkato.rpy',
    'ch2_blank_lv2': 'd6_kagamigi.rpy', 'ch2_d6_dawn': 'd6_kagamigi.rpy',
    'ch2_hisae_room': 'd6_kagamigi.rpy', 'ch2_record_b': 'd6_kagamigi.rpy',
    'ch2_identity': 'd6_kagamigi.rpy', 'ch2_after_identity': 'd6_kagamigi.rpy',
    'ch2_forehead': 'd6_kagamigi.rpy',
    'ch2_d7_return': 'd7_church.rpy', 'ch2_makkato_lecture': 'd7_church.rpy',
    'ch2_l2_note': 'd7_church.rpy', 'ch2_makkato_dead': 'd7_church.rpy',
    'ch2_hat_testimony': 'd7_church.rpy', 'node_n2': 'd7_church.rpy',
    'n2_correct': 'd7_church.rpy', 'n2_wrong': 'd7_church.rpy',
    'ch2_accept_ending': 'd7_church.rpy', 'ch2_show_genealogy': 'd7_church.rpy',
    # ---- ch03.rpy（25 label）----
    'ch03_start': 'd7_church.rpy', 'ch3_church_arrive': 'd7_church.rpy',
    'ch3_makkato_explanation': 'd7_church.rpy', 'ch3_wall_materials': 'd7_church.rpy',
    'ch3_makkato_conclusion': 'd7_church.rpy', 'ch3_truth_reveal': 'd7_church.rpy',
    'ch3_epilogue': 'epilogue.rpy', 'ch3_dual_memory': 'epilogue.rpy',
    'ch3_dual_memory_play': 'epilogue.rpy', 'ch3_dual_memory_f7_entry': 'epilogue.rpy',
    'ch3_dual_memory_scene_3_dark': 'epilogue.rpy', 'ch3_dual_memory_seg4': 'epilogue.rpy',
    'ch3_ultimate_confront': 'epilogue.rpy', 'ch3_final_scene': 'epilogue.rpy',
    'ch3_world_break': 'manor.rpy', 'ch3_receipt_e6': 'manor.rpy',
    'ch3_secret_manor': 'manor.rpy', 'ch3_secret_manor_cellar': 'manor.rpy',
    'ch3_secret_manor_debate': 'manor.rpy', 'ch3_secret_manor_choice1': 'manor.rpy',
    'ch3_secret_manor_investigate': 'manor.rpy', 'ch3_secret_manor_queen': 'manor.rpy',
    'ch3_secret_manor_choice2': 'manor.rpy', 'ch3_secret_manor_end': 'manor.rpy',
    'ch3_no_answer': 'manor.rpy',
}

def load_units(path, srcname):
    """把源文件切成单位：文件头 + N 个 label 单位。
    每单位 = [PASSAGE] 注释头(若有) + label 定义 + 正文，直到下一个 label 或文件尾。
    返回 (header_text, [(label_name, 单位文本), ...], tail_text)"""
    text = io.open(path, encoding='utf-8').read()
    lines = text.split('\n')
    # 找 label 行（仅顶格 label x:）
    lab = [(i, m.group(1)) for i, m in
           ((i, re.match(r'^label\s+([^:\s]+)\s*:', l)) for i, l in enumerate(lines)) if m]
    if not lab:
        print(f'WARN {srcname}: 无 label')
        return text, [], ''
    units = []
    for k, (lno, name) in enumerate(lab):
        end = lab[k+1][0] if k+1 < len(lab) else len(lines)
        block_lines = lines[lno:end]
        # 回溯吸收 label 上方的注释头（最多 20 行，直到文件头或遇到 '# ===...' 分隔线或空行+非注释）
        back = lno - 1
        absorbed = []
        while back >= 0 and len(absorbed) < 30:
            l = lines[back]
            if l.strip() == '':
                back -= 1; continue
            if l.strip().startswith('#'):
                absorbed.append(back)
                if re.match(r'^#\s*={5,}', l.strip()):  # 分隔线上界
                    break
                back -= 1
            else:
                break
        absorbed = absorbed[::-1]
        full = '\n'.join(lines[absorbed[0] if absorbed else lno:end])
        units.append((name, full))
        # 该块已含注释头，后续块不再重复
        # 通过把块起点标记处理：下个块从 end 开始，注释头在该块内
        # 但 end 之后的注释行属于下一 label 的头部，由下一轮 back 吸收。
    header = '\n'.join(lines[:lab[0][0]]) if lab[0][0] > 0 else ''
    # 尾部：最后 block 已经从最后 label 行切到文件尾，所以 tail 为空（含素材清单啦，没必要单列）
    tail = ''
    return header, units, tail


def main():
    headers = {}
    buckets = {t: [] for t in TARGETS}
    errors = []
    all_units = []
    for srcname in ('ch01.rpy', 'ch02.rpy', 'ch03.rpy'):
        p = os.path.join(SRC, srcname)
        if not os.path.exists(p):
            errors.append(f'缺源 {p}')
            continue
        header, units, tail = load_units(p, srcname)
        headers[srcname] = header
        all_units += units
        print(f'{srcname}: {len(units)} 单位')
    # 分发
    done = set()
    for name, blk in all_units:
        tgt = MAP.get(name)
        if not tgt:
            errors.append(f'label {name} 无映射')
            continue
        if name in done:
            errors.append(f'label {name} 重复')
            done.add(name)
        else:
            done.add(name)
        buckets[tgt].append((name, blk))
    if errors:
        print('\n'.join('ERR: ' + e for e in errors))
        sys.exit(1)
    # 写文件
    for fname, desc in TARGETS.items():
        blocks = buckets[fname]
        head = [
            '#' * 78,
            f'# {fname} — {desc}',
            '# 按日重切（B 方案 · 2026-09-12）· 保名搬家：label 原名保留，仅按日归文件',
            '# 来源：原 ch01/ch02/ch03.rpy 整块剪切，内容未改；[SOURCE-REF] 标原 label。',
            '#' * 78,
        ]
        if not blocks:
            body = head + ['', '# （空壳 · 待新写）', '']
        else:
            body = head + ['']
            for name, blk in blocks:
                body += ['#' + '=' * 77, f'# [SOURCE-REF] {name}', '#' + '=' * 77, blk, '']
        io.open(os.path.join(SRC, fname), 'w', encoding='utf-8', newline='\n').write('\n'.join(body))
        print(f'{fname}: {len(blocks)} 单位')
    print('\n保名搬家完成。验证后：旧 ch01/ch02/ch03.rpy → .bak（同时 .rpyc.bak）')

if __name__ == '__main__':
    main()