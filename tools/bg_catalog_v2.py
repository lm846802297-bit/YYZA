# -*- coding: utf-8 -*-
"""
《有翼之暗》BG 354 张候选命名映射（只读分析，不改 YYZA/）

输入：
  - 立绘/有翼之暗_BG/有翼之暗_BG_分类检索索引.xlsx  (360 条状态，权威)
  - 立绘/有翼之暗_BG/images/*.png                    (354 张实盘，落盘版)
  - design/art-bible/bg_命名映射表.csv               (旧 42 张，命名基准)

输出：
  - design/art-bible/bg_命名映射表_354.csv  (候选，354 行)
  - 报告：命名冲突 / 旧空间已合并 / 待人工裁决

命名规则（第一版）：
  主图（无字母后缀）： bg_{地点}_{时段}{_{天候}}.jpg
  变体（带字母后缀）： bg_{地点}_{字母}_{事件关键词}.jpg
                       （事件关键词提取失败时降级为 bg_{地点}_{字母}.jpg）

时段：day / dusk / night / dawn / noon / afternoon
天候：clear(省略) / snow / fog / rain / storm / drought / freeze
事件：按 §event_keywords 字典从"内容描述"提取，取前 1–2 个关键名词
"""
import os, re, csv, sys
from collections import Counter
import openpyxl

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

XLSX = os.path.join(ROOT, '立绘', '有翼之暗_BG', '有翼之暗_BG_分类检索索引.xlsx')
IMG_DIR = os.path.join(ROOT, '立绘', '有翼之暗_BG', 'images')
OLD_MAP = os.path.join(ROOT, 'design', 'art-bible', 'bg_命名映射表.csv')
OUT_CSV = os.path.join(ROOT, 'design', 'art-bible', 'bg_命名映射表_354.csv')

# ---------------------------------------------------------------- 地点码
# 前 42 号沿用旧 MAPPING；43–87 号新增（人工映射，见 art-bible §2.2 扩展待回写）
NEW_SPACE_CODES = {
    43: ('wine_cellar',          '地下酒窖'),
    44: ('music_room',           '音乐室'),
    45: ('servant_room',         '用人房间'),
    46: ('attic_storage',        '阁楼仓库'),
    47: ('valley_view',          '山谷远望全景'),
    48: ('carriage_porsche',     '玄关马车门廊'),
    49: ('boiler_room',          '地下锅炉房'),
    50: ('spire_vault',          '尖塔顶层密室'),
    51: ('salon_meeting',        '会客沙龙'),
    52: ('billiards',            '撞球室'),
    53: ('bath_underground',     '地下大浴场'),
    54: ('rose_pergola',         '蔷薇园藤架'),
    55: ('courtyard_well',       '中庭古井'),
    56: ('portrait_gallery',     '肖像画廊'),
    57: ('butler_office',        '管家事务室'),
    58: ('grand_ballroom',       '大舞厅'),
    59: ('gun_room',             '猎枪室'),
    60: ('mirror_hall',          '镜厅回廊'),
    61: ('laundry',              '洗衣房'),
    62: ('altar_vault',          '地下祭坛密室'),
    63: ('raven_tower',          '鸦舍鸟笼塔'),
    64: ('carriage_house',       '车库与马车房'),
    65: ('lake_boathouse',       '湖畔舟屋码头'),
    66: ('darkroom',             '暗房'),
    67: ('burnt_wing',           '烧毁别栋废墟'),
    68: ('master_study',         '家主书房'),
    69: ('nursery',              '育儿室'),
    70: ('dressing_room',        '化妆更衣室'),
    71: ('infirmary',            '医务室'),
    72: ('ice_cellar',           '冰室储藏室'),
    73: ('carpentry',            '木工工作间'),
    74: ('servant_stairs',       '佣人后楼梯'),
    75: ('birch_trail',          '枯白桦林小径'),
    76: ('rope_bridge',          '铁索吊桥'),
    77: ('train_platform',       '无人火车站月台'),
    78: ('servant_canteen',      '用人食堂'),
    79: ('smoking_room',         '吸烟室'),
    80: ('kennel',               '猎犬舍'),
    81: ('greenhouse',           '温室花房'),
    82: ('telephone_switch',     '电话交换室'),
    83: ('vestry_confessional',  '圣器室与告解室'),
    84: ('valley_stream',        '谷底溪流'),
    85: ('cistern',              '地下贮水槽'),
    86: ('gatekeeper_booth',     '门房守卫室'),
    87: ('police_interrogation', '警察署审讯室'),
}

# ---------------------------------------------------------------- 时段 / 天气 归一化
TIME_MAP = {
    '正午':   'noon',
    '午后':   'afternoon',
    '黄昏':   'dusk',
    '夜':     'night',
    '清晨':   'dawn',
    '黎明':   'dawn',
    '白天':   'day',
    '日':     'day',
}
WEATHER_MAP = {
    '雾':        'fog',
    '雪':        'snow',
    '雪/雾':     'snow_fog',
    '雪/结冰':   'snow_freeze',
    '暴雨':      'rain',
    '暴雨/暴风雨': 'storm',
    '暴风雨':    'storm',
    '暴风雨/雾': 'storm_fog',
    '干涸':      'drought',
    '结冰':      'freeze',
    '雾/结冰':   'fog_freeze',
    '雨':        'rain',
}

# ---------------------------------------------------------------- 事件关键词
# 从"内容描述"字段提取的关键动作/状态词（中文 → 英文）
# 顺序敏感：先匹配的优先
EVENT_KEYWORDS = [
    ('血',       'blood'),
    ('血迹',     'blood'),
    ('拖痕',     'trail'),
    ('尸',       'corpse'),
    ('尸骨',     'bone'),
    ('骸骨',     'bone'),
    ('遗骸',     'remains'),
    ('斩首',     'beheaded'),
    ('断头',     'decapitated'),
    ('亵渎',     'desecrated'),
    ('洗劫',     'looted'),
    ('被洗',     'looted'),
    ('空',       'empty'),
    ('无人',     'unattended'),
    ('无主',     'unattended'),
    ('废弃',     'abandoned'),
    ('荒废',     'abandoned'),
    ('蒙尘',     'dust'),
    ('尘',       'dust'),
    ('火',       'fire'),
    ('大火',     'fire'),
    ('焦',       'scorched'),
    ('烧毁',     'burnt'),
    ('烬',       'ember'),
    ('余烬',     'ember'),
    ('烟',       'smoke'),
    ('浓烟',     'smoke'),
    ('闪电',     'lightning'),
    ('暴风雨',   'storm'),
    ('雷',       'thunder'),
    ('坠',       'fall'),
    ('坠落',     'fall'),
    ('倒',       'fallen'),
    ('倒塌',     'collapsed'),
    ('裂',       'cracked'),
    ('裂痕',     'cracked'),
    ('破',       'broken'),
    ('碎',       'shattered'),
    ('破窗',     'broken_window'),
    ('裂窗',     'broken_window'),
    ('守夜',     'vigil'),
    ('守灵',     'vigil'),
    ('灵堂',     'funeral_parlor'),
    ('葬礼',     'funeral'),
    ('婚礼',     'wedding'),
    ('仪式',     'ceremony'),
    ('祈祷',     'prayer'),
    ('告解',     'confession'),
    ('圣餐',     'communion'),
    ('管风琴',   'organ'),
    ('点烛',     'candles_lit'),
    ('蜡烛',     'candles'),
    ('点灯',     'lamp_lit'),
    ('熄灯',     'lights_out'),
    ('灯',       'lamp'),
    ('油灯',     'oillamp'),
    ('火把',     'torch'),
    ('准备',     'prepared'),
    ('就绪',     'ready'),
    ('进行',     'in_progress'),
    ('作业',     'working'),
    ('检修',     'maintenance'),
    ('涨水',     'flooded'),
    ('暴涨',     'surge'),
    ('水位',     'water_level'),
    ('排空',     'drained'),
    ('见底',     'empty_pool'),
    ('泥泞',     'muddy'),
    ('干涸',     'drought'),
    ('融雪',     'melt'),
    ('初春',     'early_spring'),
    ('盛夏',     'midsummer'),
    ('正午',     'noon_sun'),
    ('烈日',     'harsh_sun'),
    ('晨光',     'dawnlight'),
    ('斜照',     'slanted_light'),
    ('雾',       'fog'),
    ('雪',       'snow'),
    ('暴雨',     'rain'),
    ('涨潮',     'tide'),
    ('涨',       'rising'),
    ('结冰',     'freeze'),
    ('冰冻',     'frozen'),
    ('封冻',     'frozen'),
    ('冰',       'ice'),
    ('鸦',       'raven'),
    ('黑鸦',     'raven'),
    ('乌鸦',     'raven'),
    ('脚印',     'footprint'),
    ('血痕',     'bloodstain'),
    ('抓痕',     'scratch'),
    ('撕裂',     'torn'),
    ('翻倒',     'upside_down'),
    ('掀开',     'uncovered'),
    ('打开',     'opened'),
    ('敞开',     'open'),
    ('敞开',     'open'),
    ('敞口',     'open_mouth'),
    ('敞',       'open'),
    ('暗',       'dark'),
    ('幽',       'dim'),
    ('昏暗',     'dim'),
    ('明亮',     'bright'),
    ('微光',     'faint_glow'),
    ('暖光',     'warm_light'),
    ('冷光',     'cold_light'),
    ('月光',     'moonlight'),
    ('月光',     'moonlight'),
    ('满月',     'full_moon'),
    ('新月',     'crescent_moon'),
    ('黎明',     'daybreak'),
    ('日出',     'sunrise'),
    ('日落',     'sunset'),
    ('黄昏',     'dusk'),
    ('夕阳',     'sunset'),
    ('朝阳',     'sunrise'),
    ('晨雾',     'dawn_fog'),
    ('夜雾',     'night_fog'),
    ('浓雾',     'thick_fog'),
    ('薄雾',     'mist'),
    ('晨',       'dawn'),
    ('早',       'dawn'),
    ('深夜',     'deep_night'),
    ('午夜',     'midnight'),
    ('黎明前',   'pre_dawn'),
    ('破晓',     'daybreak'),
    ('破晓',     'daybreak'),
    ('暮',       'dusk'),
    ('暮色',     'dusk'),
    ('黎明',     'dawn'),
    ('夜',       'night'),
    ('晨',       'dawn'),
    ('午',       'noon'),
    ('日',       'day'),
]

# 需要**优先跳过**的通用词（不作事件标签）
EVENT_STOPWORDS = {'暗', '暗色', '阴暗', '昏暗', '阴暗气氛', '氛围', '感', '风', '冷', '暖'}


def normalize_time(time_cn):
    if not time_cn:
        return ''
    return TIME_MAP.get(time_cn, '')


def normalize_weather(weather_cn):
    if not weather_cn:
        return ''
    return WEATHER_MAP.get(weather_cn, '')


def extract_event_keywords(desc, state_type):
    """从内容描述提取事件关键词；返回 1–2 个英文关键词。"""
    if not desc:
        return []

    if state_type == '常态':
        return []  # 常态不加事件标签，用时段/天气区分

    if state_type == '衰败':
        return ['decayed']
    if state_type == '进行中动态':
        return ['in_progress']

    # 天气变体：优先用天气后缀，不重复打事件标签
    if state_type == '天气变体':
        return []

    # 日夜变体：day/night 已由时段后缀体现
    if state_type == '日夜变体':
        return []

    # 叙事事件：从描述提取
    hits = []
    desc_lower = desc.lower()
    for kw, en in EVENT_KEYWORDS:
        if kw in desc:
            if en not in hits:
                hits.append(en)
        if len(hits) >= 2:
            break
    return hits[:2]


def make_name(space_code, is_variant, letter, time_en, weather_en, event_kws):
    """生成 ASCII 名（不含 .jpg）。"""
    parts = ['bg', space_code]
    if is_variant:
        parts.append(letter)  # 变体字母在前，如 bg_hall_c_blood
    if time_en:
        parts.append(time_en)
    if weather_en:
        parts.append(weather_en)
    if event_kws:
        parts.extend(event_kws)
    return '_'.join(parts)


def main():
    # ---------- 读 xlsx ----------
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    ws = wb['总索引']
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    data = rows[1:]
    print('xlsx 总索引:', len(data), '条')

    # 空间链条（拿"空间名 → 空间编号"和"内容描述"）
    ws2 = wb['空间状态链']
    space_rows = list(ws2.iter_rows(values_only=True))[1:]
    space_info = {}
    for r in space_rows:
        if r[0] and str(r[0]).isdigit():
            space_info[int(r[0])] = {
                'name': r[1],
                'codes': str(r[3]).split(' / ') if r[3] else [],
            }

    # ---------- 读旧映射表 ----------
    old_map = {}  # 编号 → (旧 ASCII 名, 中文名, 分组, 备注)
    if os.path.exists(OLD_MAP):
        with open(OLD_MAP, 'r', encoding='utf-8-sig') as f:
            reader = csv.reader(f)
            header_old = next(reader)
            for row in reader:
                if len(row) >= 4:
                    old_map[row[0].strip()] = (row[1], row[2], row[3], row[4] if len(row) > 4 else '')
    print('旧映射表:', len(old_map), '条')

    # ---------- 读目录 PNG ----------
    fs_pngs = sorted([f for f in os.listdir(IMG_DIR) if f.lower().endswith('.png')])
    fs_by_code = {}
    code_pat = re.compile(r'^([0-9]+[a-z]{0,2})_')
    for f in fs_pngs:
        m = code_pat.match(f)
        if m:
            fs_by_code[m.group(1)] = f
    print('目录 PNG:', len(fs_pngs), '张（编号', len(fs_by_code), '个）')

    # ---------- 已合并的旧编号 ----------
    MERGED_OLD = {
        18: ('hall',      '已合并到 03 门厅大厅'),
        19: ('corridor2f','已合并到 04 二楼走廊'),
        28: ('dining',    '已合并到 05 饭厅'),
        33: ('chapel',    '已合并到 07 礼拜堂'),
        34: ('hall',      '已合并到 03 门厅大厅（暴风雨变体）'),
    }

    # ---------- 生成候选映射 ----------
    candidates = []  # 每行：[编号, ASCII 名, 中文场景, 分组, 时段, 天气, 状态类型, 内容描述, 来源]
    conflicts = Counter()
    seen_names = set()
    skipped = []

    for row in data:
        code_str = (row[0] or '').strip()
        if not code_str:
            continue
        # 提取纯数字
        m = re.match(r'^(\d+)([a-z]{0,2})$', code_str)
        if not m:
            continue
        num = int(m.group(1))
        letter = m.group(2)  # '' 或 'b' 'c' ...
        is_variant = bool(letter)

        space_name = row[2] or ''
        desc = row[3] or ''
        season = row[4] or ''
        time_cn = row[6] or ''
        weather_cn = row[7] or ''
        state_type = row[10] or ''

        # 定位空间编号：主图 = 自身编号；变体 = 去字母后的主编号
        main_num = num
        if main_num in space_info:
            space_num = main_num
        else:
            # 变体：字母去掉后查空间
            if num in space_info:
                space_num = num
            else:
                # 尝试从描述里找所属空间
                space_num = None

        if space_num is None:
            # 兜底：按主图编号向上/下探
            for probe in range(num, 0, -1):
                if probe in space_info:
                    space_num = probe
                    break
            if space_num is None:
                skipped.append(code_str)
                continue

        # 查旧映射（前 42 号主图有旧 ASCII 名）
        old_row = old_map.get(code_str, None)

        # 地点码
        if space_num <= 42:
            # 从旧映射推导地点码
            if old_row and old_row[0]:
                # 旧名 bg_xxx_day → 地点码 xxx（去掉时段/天气）
                base = old_row[0].replace('bg_', '')
                # 去掉尾部时段/天气后缀
                for tail in ('_day', '_night', '_dusk', '_dawn', '_noon', '_afternoon',
                             '_dusk_fog', '_dawn_fog', '_oillamp', '_aerial', '_stable'):
                    if base.endswith(tail):
                        base = base[:-len(tail)]
                        break
                space_code = base
            elif space_num in space_info and space_num <= 42:
                # 从旧的 MAPPING 硬编码兜底（bg_import.py 里的）
                legacy_codes = {
                    1: 'exterior', 2: 'fountain', 3: 'hall', 4: 'corridor2f',
                    5: 'dining', 6: 'courtyard', 7: 'chapel', 8: 'hell_gate',
                    9: 'lake', 10: 'ossuary', 11: 'gate', 12: 'room_ito',
                    13: 'room_arima', 14: 'stairs_landing', 15: 'dungeon',
                    16: 'crypt', 17: 'exterior', 18: 'hall', 19: 'corridor2f',
                    20: 'exterior', 21: 'room_twins', 22: 'room_yugao',
                    23: 'library', 24: 'spiral_stairs', 25: 'lake',
                    26: 'agency', 27: 'courtyard', 28: 'dining',
                    29: 'room_sugahiko', 30: 'room_kirie', 31: 'room_kinuyo',
                    32: 'kitchen', 33: 'chapel', 34: 'hall', 35: 'stable',
                    36: 'concept_ravens', 37: 'nishioji', 38: 'guestroom',
                    39: 'snowfield', 40: 'cafe', 41: 'salon', 42: 'train',
                }
                space_code = legacy_codes.get(space_num, 'space_%d' % space_num)
            else:
                space_code = 'space_%d' % space_num
        elif space_num in NEW_SPACE_CODES:
            space_code, _ = NEW_SPACE_CODES[space_num]
        else:
            space_code = 'space_%d' % space_num

        # 时段 / 天气
        time_en = normalize_time(time_cn)
        weather_en = normalize_weather(weather_cn)

        # 事件关键词
        event_kws = extract_event_keywords(desc, state_type)

        # 主图无字母 → 走完整规范；变体加字母
        name = make_name(space_code, is_variant, letter, time_en, weather_en, event_kws)

        # 冲突检测
        if name in seen_names:
            # 追加编号后缀保证唯一
            name = name + '_' + code_str.replace('.', '')
        seen_names.add(name)
        conflicts[code_str] += 1

        # 前 42 号主图沿用旧 ASCII 名（避免破坏剧本兼容）
        if not is_variant and num <= 42 and old_row and old_row[0]:
            final_name = old_row[0].replace('bg_', '').replace('.jpg', '')
            if final_name:
                name = final_name
                if name in seen_names:
                    pass  # 旧名已占，跳过冲突
                seen_names.add(name)
            source = '沿用旧 MAPPING'
        elif space_num in MERGED_OLD:
            source = '★旧空间已合并（%s）' % MERGED_OLD[space_num][1]
        elif num <= 42 and is_variant and not old_row:
            source = '前 42 号新增变体'
        elif num >= 43:
            source = '43+ 全新场景'
        else:
            source = '其他'

        candidates.append({
            '编号': code_str,
            'ASCII名': name,
            '中文场景': space_name,
            '内容描述': desc,
            '时段': time_cn,
            '时段_en': time_en,
            '天气': weather_cn,
            '天气_en': weather_en,
            '状态类型': state_type,
            '事件关键词': ' '.join(event_kws),
            '空间编号': space_num,
            '空间名': space_info.get(space_num, {}).get('name', ''),
            '是否在盘': code_str in fs_by_code,
            '文件名': fs_by_code.get(code_str, ''),
            '来源': source,
        })

    # ---------- 报告 ----------
    print()
    print('=== 候选映射生成完成 ===')
    print('总条目:', len(candidates))
    print('落盘覆盖:', sum(1 for c in candidates if c['是否在盘']), '/', len(candidates))
    print('命名冲突（重名去重后仍同）:', sum(1 for k, v in conflicts.items() if v > 1))
    print()

    # 统计来源
    src_counter = Counter(c['来源'] for c in candidates)
    print('来源分布:')
    for k, v in src_counter.most_common():
        print('  %-30s %d' % (k, v))
    print()

    # 状态类型
    state_counter = Counter(c['状态类型'] for c in candidates)
    print('状态类型分布:')
    for k, v in state_counter.most_common():
        print('  %-20s %d' % (k, v))
    print()

    # ---------- 写 CSV ----------
    fields = ['编号', 'ASCII名', '中文场景', '内容描述', '时段', '天气',
              '状态类型', '事件关键词', '空间编号', '空间名',
              '是否在盘', '文件名', '来源']
    os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
    with open(OUT_CSV, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for c in candidates:
            w.writerow({k: c.get(k, '') for k in fields})
    print('候选映射表已写:', OUT_CSV)
    print()

    # ---------- 冲突报告 ----------
    dupes = [n for n in seen_names if False]  # seen_names 已去重
    print('=== 需人工裁决项 ===')

    # 1) xlsx 有但目录无 PNG
    xl_only = [c for c in candidates if not c['是否在盘']]
    if xl_only:
        print('\n(a) xlsx 有记录但目录无 PNG 文件（%d 条）:' % len(xl_only))
        for c in xl_only[:15]:
            print('    %s  %s  %s' % (c['编号'], c['ASCII名'], c['内容描述'][:30]))
        if len(xl_only) > 15:
            print('    ... 另 %d 条' % (len(xl_only) - 15))

    # 2) 事件关键词为空但状态为叙事事件
    no_kw = [c for c in candidates if c['状态类型'] == '叙事事件' and not c['事件关键词']]
    if no_kw:
        print('\n(b) 叙事事件但关键词提取失败（%d 条，降级为纯字母命名）:' % len(no_kw))
        for c in no_kw[:10]:
            print('    %s  %s' % (c['编号'], c['内容描述'][:40]))
        if len(no_kw) > 10:
            print('    ... 另 %d 条' % (len(no_kw) - 10))

    # 3) 命名长度 > 60 的（Ren'Py 无硬限制，但太长影响可读）
    long_names = [c for c in candidates if len(c['ASCII名']) > 55]
    if long_names:
        print('\n(c) 命名超长（>55 字符，%d 条）:' % len(long_names))
        for c in long_names[:10]:
            print('    %-60s  (%s)' % (c['ASCII名'], c['编号']))

    # 4) 前 42 号但不在旧映射表里的（说明是新变体）
    new_variants_in_42 = [c for c in candidates if c['编号'].lstrip('bcedfg') <= '42'
                          and c['来源'] == '前 42 号新增变体']
    if new_variants_in_42:
        print('\n(d) 前 42 号新增变体（旧包没有、新包新增，需按新版风格重命名，%d 条）:'
              % len(new_variants_in_42))
        for c in new_variants_in_42[:15]:
            print('    %s → %s  (%s)' % (c['编号'], c['ASCII名'], c['内容描述'][:30]))

    # 5) 43+ 新场景
    new_spaces = set()
    for c in candidates:
        if c['空间编号'] >= 43:
            new_spaces.add(c['空间编号'])
    print('\n(e) 新增空间（43+）:', len(new_spaces), '个')
    print('    ', sorted(new_spaces))


if __name__ == '__main__':
    main()
