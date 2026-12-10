# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（bg_import 族）——已被 `bg_import_v4.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》BG 354 张全量导入引擎 v3（2026-09-11 拍板版）

权威：立绘/有翼之暗_BG/有翼之暗_BG_分类检索索引.xlsx（360 条，空间链 82 个）
落盘：立绘/有翼之暗_BG/images/*.png（354 张）

命名规则（最终版）：
  主图（无字母）：前 42 号沿用旧 MAPPING 名；否则 bg_{地点}_{时段}{_天气}
  变体（带字母）：bg_{地点}_{时段}{_天气}_{完整编号}（完整编号如 01b/18c/34d，天然唯一）

拍板决策：1B 字母末尾（这里用完整编号，更唯一）+ 2C 前42主图沿用旧名 + 3A 事件不进命名
  + 4A 旧空间18/19/28/33/34主图删除 + 5A 缺图留空位 + 6 跳过01c + 7A 以xlsx为准

用法：<venv default python> tools/bg_import_v3.py
"""
import os, re, csv, sys
import numpy as np
import cv2
import openpyxl

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

XLSX = os.path.join(ROOT, '立绘', '有翼之暗_BG', '有翼之暗_BG_分类检索索引.xlsx')
SRC = os.path.join(ROOT, '立绘', '有翼之暗_BG', 'images')
DST = os.path.join(ROOT, 'YYZA', 'game', 'images', 'bg')
MAP = os.path.join(ROOT, 'design', 'art-bible', 'bg_命名映射表_354.csv')
RPY = os.path.join(ROOT, 'YYZA', 'game', 'images_bg.rpy')

W, H = 1920, 1080
Q = 90

# 旧 MAPPING（前 42 号主图沿用旧名，保证剧本兼容）
LEGACY = {
    '01': 'bg_exterior_dusk_fog', '02': 'bg_fountain_day',
    '03': 'bg_hall_night',        '04': 'bg_corridor2f_night',
    '05': 'bg_dining_day',        '06': 'bg_courtyard_day',
    '07': 'bg_chapel_day',        '08': 'bg_hell_gate_oillamp',
    '09': 'bg_lake_day',          '10': 'bg_ossuary',
    '11': 'bg_gate_dusk',         '12': 'bg_room_ito',
    '13': 'bg_room_arima',        '14': 'bg_stairs_landing',
    '15': 'bg_dungeon',           '16': 'bg_crypt',
    '17': 'bg_exterior_night',    '20': 'bg_exterior_aerial',
    '21': 'bg_room_twins',        '22': 'bg_room_yugao',
    '23': 'bg_library',           '24': 'bg_spiral_stairs',
    '25': 'bg_lake_dawn_fog',     '26': 'bg_agency',
    '27': 'bg_courtyard_snow',    '29': 'bg_room_sugahiko',
    '30': 'bg_room_kirie',        '31': 'bg_room_kinuyo',
    '32': 'bg_kitchen',           '35': 'bg_stable_dawn',
    '36': 'bg_concept_ravens',    '37': 'bg_nishioji',
}

# 每个空间编号 → 唯一地点码（显式，消除跨空间撞名）
SPACE_CODE = {
    1: 'exterior', 2: 'fountain', 3: 'hall', 4: 'corridor2f', 5: 'dining',
    6: 'courtyard', 7: 'chapel', 8: 'hell_gate', 9: 'lake', 10: 'ossuary',
    11: 'gate', 12: 'room_ito', 13: 'room_arima', 14: 'stairs_landing',
    15: 'dungeon', 16: 'crypt', 17: 'exterior_night', 20: 'exterior_aerial',
    21: 'room_twins', 22: 'room_yugao', 23: 'library', 24: 'spiral_stairs',
    25: 'lakeshore', 26: 'agency', 27: 'courtyard_snow', 29: 'room_sugahiko',
    30: 'room_kirie', 31: 'room_kinuyo', 32: 'kitchen', 35: 'stable',
    36: 'concept_ravens', 37: 'nishioji',
    38: 'clocktower_machinery', 39: 'spire_platform',
    40: 'greenhouse_ruins', 41: 'underground_channel', 42: 'family_mausoleum',
    43: 'wine_cellar', 44: 'music_room', 45: 'servant_room', 46: 'attic_storage',
    47: 'valley_view', 48: 'carriage_porch', 49: 'boiler_room', 50: 'spire_vault',
    51: 'salon_meeting', 52: 'billiards', 53: 'bath_underground', 54: 'rose_pergola',
    55: 'courtyard_well', 56: 'portrait_gallery', 57: 'butler_office',
    58: 'grand_ballroom', 59: 'gun_room', 60: 'mirror_hall', 61: 'laundry',
    62: 'altar_vault', 63: 'raven_tower', 64: 'carriage_house',
    65: 'lake_boathouse', 66: 'darkroom', 67: 'burnt_wing', 68: 'master_study',
    69: 'nursery', 70: 'dressing_room', 71: 'infirmary', 72: 'ice_cellar',
    73: 'carpentry', 74: 'servant_stairs', 75: 'birch_trail', 76: 'rope_bridge',
    77: 'train_platform', 78: 'servant_canteen', 79: 'smoking_room', 80: 'kennel',
    81: 'greenhouse', 82: 'telephone_switch', 83: 'vestry_confessional',
    84: 'valley_stream', 85: 'cistern', 86: 'gatekeeper_booth',
    87: 'police_interrogation',
}

# 旧补图（旧包 38-42，新包无对应，必须保留）
KEEP_LEGACY = ['bg_guestroom_night', 'bg_snowfield_day', 'bg_cafe_day',
               'bg_salon_night', 'bg_train_day']

TIME_MAP = {
    '夜': 'night', '黄昏': 'dusk', '正午': 'noon', '午后': 'afternoon',
    '清晨': 'dawn', '黎明': 'dawn', '白天': 'day', '白昼': 'day',
    '日': 'day', '晨': 'dawn', '深夜': 'night',
}
WEATHER_MAP = {
    '雾': 'fog', '雪': 'snow', '暴雨': 'rain', '暴雨/暴风雨': 'storm',
    '暴风雨': 'storm', '暴风雨/雾': 'storm_fog', '雪/雾': 'snow_fog',
    '雪/结冰': 'snow_freeze', '干涸': 'drought', '结冰': 'freeze',
    '雾/结冰': 'fog_freeze', '雨': 'rain',
}


def norm_time(t):
    return TIME_MAP.get(str(t).strip(), '') if t else ''


def norm_weather(w):
    return WEATHER_MAP.get(str(w).strip(), '') if w else ''


def imread_u(p):
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite_u(path, img, q=Q):
    ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, q])
    if ok:
        buf.tofile(path)
    return ok


def main():
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    ws_space = wb['空间状态链']
    space_info = {}
    for r in list(ws_space.iter_rows(values_only=True))[1:]:
        if r[0] and str(r[0]).isdigit():
            codes = [c.strip() for c in str(r[3]).split('/')] if r[3] else []
            space_info[int(r[0])] = {'name': r[1], 'codes': codes}
    code2space = {}
    for snum, info in space_info.items():
        for c in info['codes']:
            code2space[c] = snum

    ws_idx = wb['总索引']
    rows = list(ws_idx.iter_rows(values_only=True))[1:]
    print('xlsx 总索引:', len(rows), '条 | 空间:', len(space_info), '个')

    fs_by_code = {}
    for f in sorted(os.listdir(SRC)):
        m = re.match(r'^([0-9]+[a-z]{0,2})_', f)
        if m and f.lower().endswith('.png'):
            fs_by_code[m.group(1)] = f
    print('落盘 PNG:', len(fs_by_code), '个编号')

    imported, skipped = [], []
    name_seen = set()

    for row in rows:
        code_str = str(row[0] or '').strip()
        m = re.match(r'^(\d+)([a-z]{0,2})$', code_str)
        if not m:
            continue
        num = int(m.group(1))
        letter = m.group(2)
        desc = row[3] or ''
        time_cn = row[6] or ''
        weather_cn = row[7] or ''
        state_type = row[10] or ''
        space_name = row[2] or ''

        if code_str == '01c':
            skipped.append((code_str, '数据错误（描述为URL）'))
            continue

        if code_str in code2space:
            space_num = code2space[code_str]
        elif num in space_info:
            space_num = num
        else:
            for snum, info in space_info.items():
                if any(c.startswith(str(num)) for c in info['codes']):
                    space_num = snum
                    break
            else:
                skipped.append((code_str, '无法归属空间'))
                continue

        space_code = SPACE_CODE.get(space_num, 'space_%d' % space_num)
        time_en = norm_time(time_cn)
        weather_en = norm_weather(weather_cn)

        # 命名
        if not letter and str(num).zfill(2) in LEGACY:
            ascii_name = LEGACY[str(num).zfill(2)]
        else:
            parts = ['bg', space_code]
            if time_en:
                parts.append(time_en)
            if weather_en:
                parts.append(weather_en)
            if letter:
                parts.append(code_str)  # 完整编号后缀，天然唯一
            ascii_name = '_'.join(parts)

        if ascii_name in name_seen:
            ascii_name = '%s_%s' % (ascii_name, code_str)
        name_seen.add(ascii_name)

        src_file = fs_by_code.get(code_str)
        if not src_file:
            skipped.append((code_str, 'xlsx有但目录无PNG'))
            imported.append([code_str, ascii_name, space_name, time_cn, weather_cn,
                             state_type, desc[:60], '', ''])
            continue

        img = imread_u(os.path.join(SRC, src_file))
        if img is None:
            skipped.append((code_str, '读取失败'))
            continue

        sh, sw = img.shape[:2]
        if abs(sw / sh - W / H) > 0.01:
            th = int(sw * H / W)
            if th <= sh:
                img = img[(sh - th) // 2:(sh - th) // 2 + th, :]
            else:
                tw = int(sh * W / H)
                img = img[:, (sw - tw) // 2:(sw - tw) // 2 + tw]
        interp = cv2.INTER_LANCZOS4 if img.shape[1] < W else cv2.INTER_AREA
        img = cv2.resize(img, (W, H), interpolation=interp)

        dst_path = os.path.join(DST, ascii_name + '.jpg')
        imwrite_u(dst_path, img, Q)
        sz_kb = os.path.getsize(dst_path) // 1024
        imported.append([code_str, ascii_name, space_name, time_cn, weather_cn,
                         state_type, desc[:60], src_file, '%d KB' % sz_kb])

    done = [r for r in imported if r[7]]
    print('导入 %d 张 / 共 %d 条（空位 %d，跳过 %d）' %
          (len(done), len(imported), len(imported) - len(done), len(skipped)))
    for s, reason in skipped:
        print('  跳过 %-5s %s' % (s, reason))

    os.makedirs(os.path.dirname(MAP), exist_ok=True)
    with open(MAP, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['编号', 'ASCII 文件名', '空间', '时段', '天气', '状态类型', '内容描述', '源文件', '落盘'])
        for r in imported:
            w.writerow(r)
    print('映射表:', MAP)

    with open(RPY, 'w', encoding='utf-8') as f:
        f.write('# -*- coding: utf-8 -*-\n')
        f.write('## BG 背景图声明 —— 由 tools/bg_import_v3.py 生成，勿手改\n')
        f.write('## 354 包全量版：%d 张主声明，1920x1080 JPEG，命名遵循 art-bible §2.2\n' % len(done))
        f.write('## init offset 0 > images.rpy 的 -4，同名 image 覆盖 Solid 占位\n')
        f.write('init offset = 0\n\n')

        f.write('## ---- 规范命名（主声明）----\n')
        for r in imported:
            if not r[7]:
                continue
            f.write('# %s %s（%s/%s）%s\n' % (r[0], r[2], r[3] or '-', r[4] or '-', r[6][:40]))
            f.write('image %s = "images/bg/%s.jpg"\n' % (r[1], r[1]))

        f.write('\n## ---- 旧补图（旧包 38-42，新包无对应，保留）----\n')
        for name in KEEP_LEGACY:
            f.write('image %s = "images/bg/%s.jpg"\n' % (name, name))

        f.write('\n## ---- ch01/ch02 剧本别名 ----\n')
        ALIAS = {
            'bg_office': ('bg_agency', '序章 木更津侦探社'),
            'bg_hall': ('bg_hall_night', '门厅大厅（探索枢纽）'),
            'bg_ito_room': ('bg_room_ito', '伊都房间'),
            'bg_arima_room': ('bg_room_arima', '有马房间'),
            'bg_room': ('bg_guestroom_night', '三楼客房雨夜（BLANK 段落）'),
            'bg_garden': ('bg_courtyard_snow', '庭院（雪·双胞胎，ch02）'),
            'bg_lake': ('bg_lake_day', '湖·栈桥·小船（ch02）'),
        }
        for old, (new, note) in ALIAS.items():
            f.write('# %s → %s　%s\n' % (old, new, note))
            f.write('image %s = "images/bg/%s.jpg"\n' % (old, new))

        f.write('\n## ---- 缺口（ch02 bg_hisae_room 保持 Solid 占位）----\n')
    print('Ren\'Py 声明:', RPY, '（%d 主 + %d 补图 + %d 别名）' %
          (len(done), len(KEEP_LEGACY), len(ALIAS)))


if __name__ == '__main__':
    main()
