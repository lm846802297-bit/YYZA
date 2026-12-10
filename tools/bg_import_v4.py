# -*- coding: utf-8 -*-
"""
★ 当前版本（bg_import 族）——改本族请改这里；历史版本仅存档，⛔ 勿改。
《有翼之暗》BG 全量导入引擎 v4（2026-09-12）

变更点（相对 v3）：
  1. 源目录迁移：立绘/有翼之暗_BG/images → 美术/有翼之暗_BG/images_clean（已去水印）
  2. 阶段 A：基础包 01-87 用去水印版**覆盖**已导入文件（不清空目录，保住 5 张 KEEP_LEGACY 旧补图）
  3. 阶段 B：新增 91 张特殊场景（S26 + R21 + V10 + T11 + N15 + X8，权威 = 有翼之暗_BG_总索引_91张）
  4. 编号消歧：images_clean 里 `08b_地狱之门_石门开启.jpg` 被错标为 08b（xlsx 权威为 08e），
     按 csv 描述的冒号前关键词匹配候选文件名，消除误配
  5. R01/R02 不在 images_clean，从 美术/CG/雾中人影版/ 补取
  6. xlsx 用 zipfile 直解（避开 openpyxl 的 defusedxml 严格模式报错）

命名铁律（不变）：bg_{地点}_{时段}{_天气}_{完整编号}，全 ASCII，天然唯一
落盘：YYZA/game/images/bg/*.jpg  1920x1080 JPEG q90

用法：C:\\Users\\84680\\.workbuddy\\binaries\\python\\envs\\default\\Scripts\\python.exe tools/bg_import_v4.py
"""
import os, re, csv, sys, zipfile
from xml.etree import ElementTree as ET
from collections import defaultdict
import numpy as np
import cv2

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

ART   = os.path.join(ROOT, '美术', '有翼之暗_BG')
XLSX_SPEC = os.path.join(ART, '有翼之暗_BG_总索引_91张_含新图URL版.xlsx')
SRC_CLEAN = os.path.join(ART, 'images_clean')
SRC_CG    = os.path.join(ROOT, '美术', 'CG', '雾中人影版')
DST   = os.path.join(ROOT, 'YYZA', 'game', 'images', 'bg')
MAP   = os.path.join(ROOT, 'design', 'art-bible', 'bg_命名映射表_v4.csv')
RPY   = os.path.join(ROOT, 'YYZA', 'game', 'images_bg.rpy')
MAP_OLD = os.path.join(ROOT, 'design', 'art-bible', 'bg_命名映射表_354.csv')

W, H, Q = 1920, 1080, 90
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
# 空跑模式（BG_IMPORT_DRY=1）：不落盘任何图像/rpy，映射表与 rpy 只写到 *.dry 供核对。
# 用途：改脚本后验证"声明生成不破坏其余资产"（正式导入勿设此变量）。
_DRY = os.environ.get('BG_IMPORT_DRY') == '1'

KEEP_LEGACY = ['bg_guestroom_night', 'bg_snowfield_day', 'bg_cafe_day',
               'bg_salon_night', 'bg_train_day']

ALIAS = {
    # ch01/ch02 别名
    'bg_office': ('bg_agency', '序章 木更津侦探社'),
    'bg_hall': ('bg_hall_night', '门厅大厅（探索枢纽）'),
    'bg_ito_room': ('bg_room_ito', '伊都房间'),
    'bg_arima_room': ('bg_room_arima', '有马房间'),
    'bg_room': ('bg_guestroom_night', '三楼客房（旧剧本名）'),
    'bg_garden': ('bg_courtyard_snow', '庭院（雪·双胞胎，ch02）'),
    'bg_lake': ('bg_lake_day', '湖·栈桥·小船（ch02）'),
    # ch03 别名（ch03.rpy:597-599 注释声明的 v2.1 别名，此前引擎缺失导致 lint 报
    # "'bg_xxx' is not an image" 共 7 处 —— v4 补齐，使 ch03 双线回忆段可正常演出）
    'bg_cafe': ('bg_cafe_day', '咖啡馆（ch03 双线回忆段 1）'),
    'bg_corridor': ('bg_corridor2f_night', '二楼走廊（ch03 双线回忆段 2）'),
    'bg_scene': ('bg_chapel_day', '现场（ch03 双线回忆段 3）'),
}

# ── 密室庄·日光例外组（EP03-S08）：全作唯一日光组，勿入孤儿归档 ──
# 手写保留清单：4 张不经 01-87 基础包 / 91 张特殊索引，独立成组声明。
# 重跑本脚本须原样产出，否则它们会被"未声明孤儿"检查误判 → 扫入存档。
# （EP03-S08 教训：4 张曾因未声明被 v4 导入扫入 assets_archive/orphan_bg_20260912/）
MANOR_GROUP = [
    ('bg_manor_living_day',  '客厅（轻度失真 · 春日上午 · 麦卡托沙发区，画外音第 1 句）'),
    ('bg_manor_cellar',      '地下室（重度失真 · 无时段后缀——地下无窗、单光源定态；尸体位置）'),
    ('bg_manor_kitchen_day', '厨房/楼梯口（中度失真 · 通往地下仓库的楼梯口，封尸演出地）'),
    ('bg_world_break',       '世界崩坏演出帧（非地点 bg · 无地点/时段后缀 · E6 收据→密室庄过渡黑白闪）'),
]

# ── 觉醒系统·元层 BG 组（P15/P16 · 2026-10-03 追加）──
# 手写保留清单：4 张**非地点 bg**（虚空/元空间/镜面另一侧），与苍鸦城任何地点无关。
# 重跑本脚本须原样产出，否则会被"未声明孤儿"检查误判 → 扫入存档。
META_GROUP = [
    # 2026-10-13 A09 归并：注释文本取「脚本原文 ∪ images_bg.rpy 手写富化」的并集，
    # 使重跑可原样复现现文件（此前脚本缺 纹理/无物/读法切换 三处，重跑会抹掉手写补充）。
    ('bg_meta_void_black', '黑色虚空（觉醒入口 · 纯黑 #0a0806 + 极淡暗金纤维纹理，无物象）'),
    ('bg_meta_void_white', '白色虚空（真相揭示 · 米白 #e8dcc0 + 极淡几何线残影）'),
    ('bg_meta_space',      '元空间（觉醒演出主场景 · 中央一束顶光 + 暗金细边框，无家具无物）'),
    ('bg_meta_mirror',     '镜面另一侧（完整古镜，镜中反射的不是房间而是另一种空间 —— 读法切换）'),
]

# ── 觉醒系统·剩余 BG（B6/B7 · 2026-10-04 追加）──
# B6 镜像房间 / B7 无限递归镜廊：同为**非地点元层 bg**，与 01-87 地点无关。
# 2026-10-13 回填：B6/B7 原为手写追加、未入本脚本 ⇒ 重跑会丢失；此处补入使可复现。
META_EXTRA_GROUP = [
    ('bg_mirror_room',     'B6 镜像房间（三面古镜 · 镜中反射的是房间的错位变体，暗示空间被复制）'),
    ('bg_infinite_mirror', 'B7 无限递归镜廊（层层向内收缩的重复拱廊，尽头融进暗金雾光）'),
]

# ── 3D 重制版 BG（A01–A09 · 2026-10-04 入库）──
# 13 张 3D 重制版（鸟瞰苍鸦城 / 湖景 / 密室庄 / 火灾 / 教堂烛火 等）。
# ⚠️ 同 35d/35cb：以下为剧情演出与 P15/P16 觉醒用的 3D 素材，非 01-87 地点命名体系。
META3D_GROUP = [
    'bg_approach_road_dusk', 'bg_castle_collapse_e6_3d', 'bg_cafe_day_desat_3d',
    'bg_chapel_candle_3d', 'bg_exterior_aerial_day', 'bg_exterior_aerial_night',
    'bg_exterior_aerial_night_snow', 'bg_lake_boat_number2_3d',
    'bg_lake_panorama_dawn_fog_3d', 'bg_library_fire_3d', 'bg_mirror_room_3d',
    'bg_mitsurou_basement_3d', 'bg_mitsurou_house_gothic_3d',
]

# ── 孤儿声明补录组（EP03-S08 教训续）──
# 以下 11 条声明在 images_bg.rpy 中手工存在但生成器不识别（来源各异）：
#   · 基础包缺口：36e bg_castle_ravens_36e（v4 映射表无此条目）
#   · 密室庄扩展：bg_manor_tatami / bg_world_break_spire / bg_arima_entrance
#   · 剧本别名：bg_salon→bg_salon_meeting / bg_guest_room→bg_guestroom_night / bg_hisae_room→bg_servant_room_dawn_45d
#   · 特殊场景复用/缺口：bg_hell_gate_exterior(S09 别名) / bg_rose_pergola(54b 常态别名) / _withered_v1/v2
# ⚠️ 来源分三类，⛔ 勿合并进 MANOR_GROUP/META_GROUP——它们语义/归属不同，强行合并会污染已有块的注释口径。
# ⚠️ 本组声明必须保留在 stage_c 末尾，重跑不可缺失，否则生成器孤儿扫描会报红。
# ⚠️ 文件名映射：除同名外，其余均非同名引用，须显式写出实际 .jpg 名（同 ALIAS 机制）。
EXTRA_DECL_GROUP = [
    # 基础包缺口（同名）
    ('bg_castle_ravens_36e', '36e 苍鸦城全貌（黄昏/—）苍鸦城整体外观：三尖塔与洋馆主体、鸦群环绕盘旋、雪云低压（AGNES 生成 2026-09-17 · 接入 d4_kisarazu_leave）'),
    # 剧本别名（非同名）
    ('bg_salon',               'bg_salon → bg_salon_meeting　二楼会客沙龙（映射表编号 51；d1s04_salon 维多利亚家具满室）'),
    ('bg_guest_room',          'bg_guest_room → bg_guestroom_night　三楼客房（d1s06_case 一体化浴室与床铺；与 bg_room 同图）'),
    ('bg_hisae_room',          'bg_hisae_room = bg_servant_room_dawn_45d（临时别名兜底 · d6 日纱房间 Solid 占位）——真底图落盘后新建 bg_hisae_room.jpg 并删本行即可自动接管'),
    # 特殊场景复用（非同名）
    ('bg_hell_gate_exterior',  'bg_hell_gate_exterior = bg_hell_gate_end_night_s09（地狱之门尽夜间景复用；d3_contradictions 二周目 L3 矛盾捕捉段专用）'),
    ('bg_rose_pergola',        '54 常态别名：盛夏繁花期（bg_rose_pergola_54b），供 P2-2 BG 异变映射表使用'),
    ('bg_rose_pergola_withered_v1', 'w1 蔷薇园藤架（-/半枯）二周目 v1：几朵蔷薇枯黄、喷泉水位微降'),
    ('bg_rose_pergola_withered_v2', 'w2 蔷薇园藤架（-/枯败）二周目 v2：更多蔷薇枯萎、喷泉几乎断流'),
    # 密室庄扩展（同名）
    ('bg_manor_tatami',        '密室庄·二楼和室（玩家房间 · 榻榻米 · 哥特雕花墙 · 油灯 · 留声机 · 雪窗白桦——唯一残留「原作世界」的窗；2026-09-15 主人提供图收编 · 伪推理段场景）'),
    ('bg_world_break_spire',   '世界崩坏演出帧·后段（非地点 bg · 撕开后露出的哥特尖塔剪影世界 · 2026-09-15 补接入）'),
    ('bg_arima_entrance',      '有马邸入口（白昼/阴 · X09 · d1b_ch3 使用）——映射表有 X09 条目，但被 R_MOVED_TO_CG 跳过逻辑误判为非 bg 资产；实为 BG，须显式声明'),
    ('bg_manor_living_compare_b', '密室庄·客厅找不同 B 帧（2026-11-01 程序化合成 · 从 bg_manor_living_day 抠掉一张漂浮稿纸 B1(987,163) · 找不同 A/B 双帧 · 玩家自辨差异 · 系统不判对错 · 仅叙事对比使用，⛔ 非地点 bg）'),
    # 死资产（无运行时引用，按 35d 策略留着不删）
    ('bg_rose_pergola_54b_v1_withered', '蔷薇园藤架·54b变体v1（-/半枯）——与 bg_rose_pergola_withered_v1 同图不同名，疑似重命名残留；无运行时引用，死资产保留'),
]

TIME_MAP = {'夜': 'night', '深夜': 'night', '黄昏': 'dusk', '正午': 'noon',
            '午后': 'afternoon', '清晨': 'dawn', '黎明': 'dawn', '白天': 'day',
            '白昼': 'day', '晨': 'dawn', '日': 'day', '不适用': '', '—': '', '-': ''}
WEATHER_MAP = {'雾': 'fog', '暴雪': 'blizzard', '雷雨': 'thunder', '雷暴': 'lightning',
               '浓雾': 'fog', '暴雨': 'storm', '暴风雨': 'storm', '暴风雨/雾': 'storm_fog',
               '雪': 'snow', '小雪': 'snow', '雪/雾': 'snow_fog', '雪/结冰': 'snow_freeze',
               '雾/结冰': 'fog_freeze', '结冰': 'freeze', '干涸': 'drought', '雨': 'rain',
               '雨后': 'wet', '地下渗水': 'seep', '晴·酷暑': 'heatwave', '晴·酷寒': 'frost',
               '晴（室内）': '', '晴': '', '晴·冷': '', '阴': '', '晴·晴': '', '—': '', '-': ''}

# ── 阶段 B：91 张特殊场景的地点码（手工核定，语义准确 + 与 01-87 码表不撞） ──
SPECIAL_CODE = {
    # S 系列：回忆 / 梦境 / 抽象 / 结局 / 比拟静物 / 关键场景
    'S01': 'harbin_street',        # 哈尔滨 1918 冬夜街角
    'S02': 'piano_room',           # 三楼琴房（梅德韦杰夫旧居）
    'S03': 'dungeon_cell',         # 地下牢房
    'S04': 'cradle_room',          # 孩童卧室（苍鸦之夜）
    'S05': 'inverted_city',        # 倒置苍鸦城
    'S06': 'red_hall',             # 红色无限门厅
    'S07': 'koma_board',           # コ字命盘九静物
    'S08': 'chapel_cross',         # 礼拜堂空十字架
    'S09': 'hell_gate_end',        # 地狱之门终幕
    'S10': 'mansion_far',          # 黎明苍鸦城远景（与 V01-V03 同地码，靠时段+编号区分）
    'S11': 'funeral_street',       # 西大路街葬礼日
    'S12': 'hall_glory',           # 战前门厅全盛（V06 同源）
    'S13': 'pond',                 # 宅后池塘夜（V05 同源）
    'S14': 'dream_gallery',        # 无限肖像画廊
    'S15': 'lake_rowboat',         # 湖心无人划艇
    'S16': 'life_threads',         # 三条生命之线
    'S17': 'spiral_void',          # 螺旋石阶深渊
    'S18': 'bathroom_shroud',      # 浴室黑水与披肩
    'S19': 'arima_record',         # 有马房间空转唱盘
    'S20': 'crypt_empty_coffin',   # 置棺室空棺
    'S21': 'still_life_boots',     # 荷兰鞋·空铁靴
    'S22': 'still_life_portal',    # 中国橘·门扉孔洞
    'S23': 'still_life_powder',    # 法国粉末
    'S24': 'still_life_hat',       # 罗马帽子
    'S25': 'portrait_secret_door', # 肖像画暗门开启
    'S26': 'hall_coatrack',        # 门厅空衣帽架
    # R 系列：雾中人影版（统一 silhouette 前缀，与配对无人版区分）
    'R01': 'silhouette_harbin',    'R02': 'silhouette_piano',
    'R03': 'silhouette_cell',      'R04': 'silhouette_pond',
    'R05': 'silhouette_funeral',   'R06': 'silhouette_spiral',
    'R07': 'silhouette_chapel',    'R08': 'silhouette_spire',
    'R09': 'silhouette_pavilion',  'R10': 'silhouette_corridor',
    'R11': 'silhouette_avenue',    'R12': 'silhouette_twins',
    'R13': 'silhouette_redhall',   'R14': 'silhouette_gallery',
    'R15': 'silhouette_boat',      'R16': 'silhouette_pond_shore',
    'R17': 'silhouette_inverted',  'R18': 'silhouette_koma',
    'R19': 'silhouette_threads',   'R20': 'silhouette_cradle',
    'R21': 'silhouette_coffin',
    # N 系列：室内空间
    'N01': 'dining_stained_glass', 'N02': 'corridor2f_deep',
    'N03': 'room_ito_detail',      'N04': 'stairs_portraits',
    'N05': 'left_passage',         'N06': 'prison_corridor',
    'N07': 'stone_guard',          'N08': 'courtyard_pavilion',
    'N09': 'hall_relics',          'N10': 'room3f_guest',
    'N11': 'room_arima_detail',    'N12': 'room_munato',
    'N13': 'room_shizuma',         'N14': 'room_yugao_detail',
    'N15': 'room_sugahiko_detail',
    # T 系列：地形外景
    'T01': 'approach_road',        'T02': 'gate_spear_closeup',
    'T03': 'avenue_trees',         'T04': 'fountain_medici',
    'T05': 'courtyard_lookup',     'T06': 'garden_path',
    'T07': 'lake_panorama',        'T08': 'ossuary_approach',
    'T09': 'aerial_koma',          'T10': 'chapel_exterior',
    'T11': 'spire_outer_corridor',
    # V 系列：昼夜天气变体（地码不含时段/天气词，避免与拼接段重复）
    'V01': 'mansion_far',          'V02': 'mansion_far',
    'V03': 'mansion_far',          'V04': 'chapel_vigils',
    'V05': 'pond',                 'V06': 'hall_glory',
    'V07': 'porch',                'V08': 'underground_flood',
    'V09': 'graveyard',            'V10': 'spire_top',
    # X 系列：宅外场景
    'X01': 'ranch',                'X02': 'funeral_cars',
    'X03': 'harbin_stones',        'X04': 'detective_street',
    'X05': 'dampo_trail',          'X06': 'harbin_salon',
    'X07': 'funeral_parlor',       'X08': 'stable_interior',
}

# v3 决策 4A 曾删除旧空间 18/19/28/33/34 主图，images_clean 现补回不同时段变体。
# 显式指定完整 ascii 名（含时段/天气），跳过通用命名规则。
EXTRA_CODES = {
    '18': 'bg_hall_day_18',            # 门厅大厅_白昼版
    '19': 'bg_corridor2f_dark_19',     # 二楼走廊_熄灯版
    '28': 'bg_dining_night_28',        # 饭厅_夜宴版
    '33': 'bg_chapel_night_33',        # 礼拜堂_烛光夜版
    '34': 'bg_hall_night_storm_34',    # 门厅_暴风雨夜
}

SUBDIR_TAG = {'室内空间': 'N', '地形外景': 'T', '昼夜天气变体': 'V', '宅外场景': 'X'}


# ── xlsx 直解 ─────────────────────────────────────────────
def read_sheet(xlsx, sheet_idx=0):
    """返回二维列表（首行为表头）。支持 sharedStrings 与 inlineStr 两种编码。"""
    z = zipfile.ZipFile(xlsx)
    ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        r = ET.fromstring(z.read('xl/sharedStrings.xml'))
        for si in r.findall(f'{NS}si'):
            ss.append(''.join(t.text or '' for t in si.iter(f'{NS}t')))
    root = ET.fromstring(z.read(f'xl/worksheets/sheet{sheet_idx+1}.xml'))
    out = []
    for row in root.iter(f'{NS}row'):
        vals = []
        for c in row.findall(f'{NS}c'):
            t, v, isv = c.get('t'), c.find(f'{NS}v'), c.find(f'{NS}is')
            if t == 'inlineStr' and isv is not None:
                vals.append(''.join(x.text or '' for x in isv.iter(f'{NS}t')))
            elif t == 's' and v is not None and v.text is not None:
                vals.append(ss[int(v.text)] if int(v.text) < len(ss) else '')
            elif v is not None:
                vals.append(v.text or '')
            else:
                vals.append('')
        out.append(vals)
    return out


# ── 图像 I/O ──────────────────────────────────────────────
def imread_u(p):
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite_u(path, img, q=Q):
    if _DRY:                       # 空跑：跳过落盘，仅验证声明生成逻辑
        return True
    ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, q])
    if ok:
        buf.tofile(path)
    return ok


def fit16_9(img):
    """等比裁切到 16:9 再缩放到 1920x1080。"""
    sh, sw = img.shape[:2]
    if abs(sw / sh - W / H) > 0.01:
        th = int(sw * H / W)
        if th <= sh:
            img = img[(sh - th) // 2:(sh - th) // 2 + th, :]
        else:
            tw = int(sh * W / H)
            img = img[:, (sw - tw) // 2:(sw - tw) // 2 + tw]
    interp = cv2.INTER_AREA if img.shape[1] > W else cv2.INTER_LANCZOS4
    return cv2.resize(img, (W, H), interpolation=interp)


def norm_time(t):
    return TIME_MAP.get(str(t).strip(), '')


def norm_weather(w):
    return WEATHER_MAP.get(str(w).strip(), '')


# ── 阶段 A：基础包 01-87 覆盖 ─────────────────────────────
def stage_a(rows_log, skipped):
    """用 images_clean 去水印版覆盖 csv 中 348 条已导入文件。返回 (映射表行, 覆盖数)。"""
    old = list(csv.reader(open(MAP_OLD, encoding='utf-8-sig')))
    old_rows = [r for r in old[1:] if len(r) >= 9]
    n_gaps = sum(1 for r in old_rows if not r[7])
    print(f'阶段 A：基准映射表 {len(old_rows)} 条（其中 v3 缺口留空位 {n_gaps} 条，本轮尝试补齐）')

    # 收集 images_clean 顶层 01-87 的 jpg 候选（排除 _check_、排除 S/R/N/T/V/X 系列）
    cand = defaultdict(list)
    for f in sorted(os.listdir(SRC_CLEAN)):
        if not os.path.isfile(os.path.join(SRC_CLEAN, f)):
            continue
        if not f.lower().endswith('.jpg') or f.startswith('_check_'):
            continue
        m = re.match(r'^(\d{2}[a-z]{0,2})_', f)
        if m:
            cand[m.group(1)].append(f)
    all_jpg = [f for fs in cand.values() for f in fs]

    def keyword_of(desc):
        """取描述冒号前的特征词作为匹配键（如 '石门开启：...' → '石门开启'）。"""
        return (desc.split('：')[0].split(':')[0].replace(' ', '').strip())

    # 同编号多候选 → 按 csv 描述冒号前关键词消歧
    rows_out, done = [], 0
    for r in old_rows:
        code, ascii_name = r[0].strip(), r[1].strip()
        desc = r[6] or ''
        pool = cand.get(code)
        if not pool:
            # v3 缺口条目：images_clean 可能已补图（可能编号被错标）→ 全局关键词搜索
            if not r[7]:
                kw = keyword_of(desc)
                if len(kw) >= 2:
                    # 限定同数字前缀，避免跨空间误配（如 47c「血月」命中 36b 血月版）
                    prefix_num = re.match(r'^(\d{2})', code).group(1)
                    hits = [f for f in all_jpg
                            if kw in f and f.startswith(prefix_num)]
                    if hits:
                        pool = hits
                        print(f'  ⚠ {code} 编号无候选，按关键词「{kw}」在同前缀内匹配到 '
                              f'{hits[0]}（原 v3 缺口，本轮补齐）')
            if not pool:
                rows_out.append([code, ascii_name, r[2], r[3], r[4], r[5], desc[:60],
                                 '', '源缺失（保留引擎现有文件）'])
                continue
        chosen = None
        if len(pool) == 1:
            chosen = pool[0]
        else:
            key = desc.split('：')[0].split(':')[0].strip()
            if key:
                hits = [f for f in pool if key in f]
                if len(hits) == 1:
                    chosen = hits[0]
                elif hits:
                    chosen = hits[0]
            if not chosen:
                # 兜底：按 csv 源文件名的后段关键词
                sk = r[7].split('_')[-1].replace('.png', '')
                hits = [f for f in pool if sk in f]
                chosen = hits[0] if hits else pool[0]
        src = os.path.join(SRC_CLEAN, chosen)
        img = imread_u(src)
        if img is None:
            skipped.append((code, '读取失败'))
            rows_out.append([code, ascii_name, r[2], r[3], r[4], r[5], desc[:60],
                             chosen, ''])
            continue
        imwrite_u(os.path.join(DST, ascii_name + '.jpg'), fit16_9(img))
        rows_out.append([code, ascii_name, r[2], r[3], r[4], r[5], desc[:60],
                         chosen, '%d KB' % (os.path.getsize(
                             os.path.join(DST, ascii_name + '.jpg')) // 1024)])
        done += 1

    # EXTRA_CODES：v3 决策 4A 删除的旧空间，images_clean 补回的时段变体
    n_extra = 0
    for code, ascii_name in EXTRA_CODES.items():
        pool = cand.get(code)
        if not pool:
            print(f'  跳过 {code}（{ascii_name}）：images_clean 无候选')
            continue
        src = os.path.join(SRC_CLEAN, pool[0])
        img = imread_u(src)
        if img is None:
            skipped.append((code, '读取失败'))
            continue
        imwrite_u(os.path.join(DST, ascii_name + '.jpg'), fit16_9(img))
        rows_out.append([code, ascii_name, '补回旧空间变体', '', '', '', pool[0],
                         pool[0], '%d KB' % (os.path.getsize(
                             os.path.join(DST, ascii_name + '.jpg')) // 1024)])
        n_extra += 1

    print(f'  覆盖 {done}/{len(old_rows)} 张（含补齐 v3 缺口 {done - 348 if done > 348 else 0} 张）'
          f'；补回旧空间变体 {n_extra} 张；候选编号 {len(cand)} 个')
    for k, v in sorted(cand.items()):
        if len(v) > 1:
            print(f'  ⚠ 同编号多候选 {k}: {v}（按描述关键词消歧）')
    return rows_out


# ── 阶段 B：91 张特殊场景新导入 ───────────────────────────
def find_special_src():
    """返回 {编号: 绝对路径}。"""
    src = {}
    # 顶层：S 系列（无前缀版，排除 S01_S01_ 双前缀）+ R 系列（双前缀版）
    for f in sorted(os.listdir(SRC_CLEAN)):
        if not os.path.isfile(os.path.join(SRC_CLEAN, f)) or not f.lower().endswith('.jpg'):
            continue
        m = re.match(r'^(S\d{2})_(?!S\d{2}_)', f)
        if m:
            src.setdefault(m.group(1), os.path.join(SRC_CLEAN, f))
            continue
        m = re.match(r'^(R\d{2})_R\d{2}_', f)
        if m:
            src.setdefault(m.group(1), os.path.join(SRC_CLEAN, f))
    # 4 子目录：N/T/V/X 长名版
    for sub, tag in SUBDIR_TAG.items():
        d = os.path.join(SRC_CLEAN, sub)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            m = re.match(rf'^({tag}\d{{2}})_', f)
            if m and f.lower().endswith('.jpg'):
                src.setdefault(m.group(1), os.path.join(d, f))
    # R01/R02 从 CG 目录补
    for code in ('R01', 'R02'):
        if code in src:
            continue
        for f in sorted(os.listdir(SRC_CG)):
            m = re.match(rf'^{code}_', f)
            if m and f.lower().endswith('.jpg'):
                src[code] = os.path.join(SRC_CG, f)
                break
    return src


# R 系列（雾中人影版 21 张）已于 2026-09-12 迁出为 CG，不再入 bg/。
# 迁移脚本：tools/move_silhouette_to_cg.py；声明在 YYZA/game/images_cg.rpy；
# 映射表 design/art-bible/cg_命名映射表.csv。重跑本脚本必须跳过，
# 否则会重新落盘到 bg/ 并写回 images_bg.rpy（与 cg 双份）。
R_MOVED_TO_CG = {f'R{i:02d}' for i in range(1, 22)}


def stage_b(skipped):
    """导入特殊场景。返回 (映射表行, 导入数)。"""
    rows_x = read_sheet(XLSX_SPEC)
    idx = {str(c).strip(): i for i, c in enumerate(rows_x[0])}
    col = lambda name, row: (row[idx[name]] or '').strip() if name in idx and idx[name] < len(row) else ''
    src = find_special_src()
    print(f'阶段 B：91 张总索引 {len(rows_x)-1} 条 | 找到源文件 {len(src)} 个')

    rows_out, done, name_seen = [], 0, set()
    for r in rows_x[1:]:
        code = col('编号', r).upper()
        if code in R_MOVED_TO_CG:
            continue        # R 系列已迁出至 images/cg/，不入 bg/
        if code not in SPECIAL_CODE:
            skipped.append((code, '无地点码映射'))
            continue
        space = col('空间', r) or col('子类型', r)
        t_en = norm_time(col('时段', r))
        w_en = norm_weather(col('天气', r))
        parts = ['bg', SPECIAL_CODE[code]]
        if t_en:
            parts.append(t_en)
        if w_en:
            parts.append(w_en)
        parts.append(code.lower())
        name = '_'.join(parts)
        if name in name_seen:
            skipped.append((code, f'命名重复 {name}'))
            continue
        name_seen.add(name)

        src_p = src.get(code)
        if not src_p:
            skipped.append((code, '找不到源文件'))
            rows_out.append([code, name, space, col('时段', r), col('天气', r),
                             col('分组', r), col('内容描述', r)[:60], '', ''])
            continue
        img = imread_u(src_p)
        if img is None:
            skipped.append((code, '读取失败'))
            continue
        dst = os.path.join(DST, name + '.jpg')
        imwrite_u(dst, fit16_9(img))
        rows_out.append([code, name, space, col('时段', r), col('天气', r),
                         col('分组', r), col('内容描述', r)[:60],
                         os.path.basename(src_p), '%d KB' % (os.path.getsize(dst) // 1024)])
        done += 1
    return rows_out, done


# ── 阶段 C：重生成 images_bg.rpy ──────────────────────────
def stage_c(base_rows, spec_rows):
    all_rows = base_rows + spec_rows
    real = [r for r in all_rows if r[7]]
    map_path = MAP + ('.dry' if _DRY else '')
    rpy_path = RPY + ('.dry' if _DRY else '')
    with open(map_path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['编号', 'ASCII 文件名', '空间', '时段', '天气', '分组/状态', '内容描述', '源文件', '落盘'])
        for r in all_rows:
            w.writerow(r)

    # newline='\n'：仓库 .rpy 为 LF 行尾；默认 newline=None 会在 Windows 写 CRLF，
    # 导致重跑与现文件行尾不一致（混合行尾，判据 35h）。显式锁 LF。
    with open(rpy_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# -*- coding: utf-8 -*-\n')
        f.write('## BG 背景图声明 —— 由 tools/bg_import_v4.py 生成，勿手改\n')
        f.write('## v4 全量版：基础包 %d 张（去水印版覆盖）+ 特殊场景 %d 张，1920x1080 JPEG\n'
                % (len([r for r in base_rows if r[7]]), len([r for r in spec_rows if r[7]])))
        f.write('## init offset 0 > images.rpy 的 -4，同名 image 覆盖 Solid 占位\n')
        f.write('init offset = 0\n\n')
        f.write('## ---- 基础场景 01-87（规范命名主声明）----\n')
        for r in base_rows:
            if not r[7]:
                continue
            f.write('# %s %s（%s/%s）%s\n' % (r[0], r[2], r[3] or '-', r[4] or '-', r[6][:36]))
            f.write('image %s = "images/bg/%s.jpg"\n' % (r[1], r[1]))
        f.write('\n## ---- 旧补图（旧包 38-42，新包无对应，保留）----\n')
        for n in KEEP_LEGACY:
            f.write('image %s = "images/bg/%s.jpg"\n' % (n, n))
        f.write('\n## ---- 特殊场景 70 张（S/N/T/V/X；R 系列雾中人影已迁出 CG）----\n')
        for r in spec_rows:
            if not r[7]:
                continue
            f.write('# %s %s（%s/%s）%s\n' % (r[0], r[2], r[3] or '-', r[4] or '-', r[6][:36]))
            f.write('image %s = "images/bg/%s.jpg"\n' % (r[1], r[1]))
        f.write('\n## ---- ch01/ch02 剧本别名 ----\n')
        for old, (new, note) in ALIAS.items():
            f.write('# %s → %s　%s\n' % (old, new, note))
            f.write('image %s = "images/bg/%s.jpg"\n' % (old, new))
        f.write('\n## ---- 缺口（ch02 bg_hisae_room 保持 Solid 占位）----\n')
        f.write('\n## ---- 密室庄·日光例外组（EP03-S08 · 全作唯一日光组）----\n')
        f.write('# === 密室庄·日光例外组 ===\n')
        f.write('# 全作唯一日光组：只出现在三周目 E6「不接受」分支（ch3_world_break 起），其余路径永不加载。\n')
        f.write('# 绝不复用苍鸦城任何场景 bg（春日信州 ≠ 雪夜洋馆）——与上方暗调 bg 分开声明，勿混排。\n')
        f.write('# 依据 design/art-bible/v3.5_phase4_密室庄美术规格.md；'
                '失真分级 轻度(客厅) / 中度(厨房) / 重度(地下室)；seed 3（备选 17）。\n')
        for _n, _d in MANOR_GROUP:
            f.write('# %s %s\n' % (_n, _d))
            f.write('image %s = "images/bg/%s.jpg"\n' % (_n, _n))
        f.write('\n## ---- 觉醒系统·元层 BG 组（P15/P16 · 2026-10-03 追加）----\n')
        f.write('# === 觉醒系统·元层 BG 组 ===\n')
        f.write('# 用途：第五层觉醒系统（script/epilogue.rpy 的 p15_anti_ending / p16_anti_ending）元层场景。\n')
        f.write('# 性质：**非地点 bg**——虚空 / 元空间 / 镜面另一侧，与苍鸦城任何地点无关，⛔ 勿混排进 01-87 基础包。\n')
        f.write('# 风格：暗调哥特同源 · 抽象几何 · 无具体物象；色板 #0a0806 深黑 / #e8dcc0 米白 / #b8924a 暗金。\n')
        f.write('# 尺寸 1920x1080 JPEG（与全库 440 张一致）。\n')
        f.write('# 来源：docs/06_美术需求/觉醒系统_美术音频需求说明书_v2核验修订_20261003.md §3.1\n')
        for _n, _d in META_GROUP:
            f.write('# %s %s\n' % (_n, _d))
            f.write('image %s = "images/bg/%s.jpg"\n' % (_n, _n))
        f.write('\n## ---- 觉醒系统·剩余 BG（B6/B7 · 2026-10-04 入库）----\n')
        for _n, _d in META_EXTRA_GROUP:
            f.write('# %s %s\n' % (_n, _d))
            f.write('image %s = "images/bg/%s.jpg"\n' % (_n, _n))
        f.write('\n## ---- 3D 重制版 BG（A01–A09 · 2026-10-04 入库）----\n')
        f.write('# 3D 重制版 BG ×13（鸟瞰苍鸦城 / 湖景 / 密室庄 / 火灾 / 教堂烛火 等）。\n')
        for _n in META3D_GROUP:
            f.write('image %s = "images/bg/%s.jpg"\n' % (_n, _n))
        # ⚠️ EXTRA_DECL_GROUP 必须在 3D 组之后（与现文件一致），⛔ 不可前移。
        #   来源：EP03-S08 教训续——11 条生成器不识别的孤儿声明，分四类（基础包缺口/剧本别名/特殊场景复用/密室庄扩展）。
        # ⚠️ 文件名校验：本组中同名项（_36e/_withered_v1/v2/_tatami/_spire/_entrance）直接用 %s.jpg，
        #   非同名项（salon/guest_room/hisae_room/hell_gate_exterior/rose_pergola）须显式写出实际 .jpg 名。
        _EXTRA_DECL_FILE_MAP = {
            'bg_salon':               'bg_salon_meeting.jpg',
            'bg_guest_room':          'bg_guestroom_night.jpg',
            'bg_hisae_room':          'bg_servant_room_dawn_45d.jpg',
            'bg_hell_gate_exterior':  'bg_hell_gate_end_night_s09.jpg',
            'bg_rose_pergola':        'bg_rose_pergola_54b.jpg',
        }
        f.write('\n## ---- 孤儿声明补录组（EP03-S08 教训续）----\n')
        for _n, _d in EXTRA_DECL_GROUP:
            _fname = _EXTRA_DECL_FILE_MAP.get(_n, _n + '.jpg')
            f.write('# %s %s\n' % (_n, _d))
            f.write('image %s = "images/bg/%s"\n' % (_n, _fname))
    return len(real), len(base_rows), len(spec_rows)


def main():
    os.makedirs(DST, exist_ok=True)
    skipped = []
    base_rows = stage_a(None, skipped)
    spec_rows, spec_done = stage_b(skipped)
    total, n_base, n_spec = stage_c(base_rows, spec_rows)

    print('\n=== 汇总 ===')
    print(f'  基础包覆盖：{n_base} 条映射 / {len([r for r in base_rows if r[7]])} 张落盘')
    print(f'  特殊场景：  {n_spec} 条映射 / {spec_done} 张新导入')
    print(f'  images_bg.rpy：{total} 主声明 + {len(KEEP_LEGACY)} 补图 + '
          f'{len(ALIAS)} 别名 + {len(MANOR_GROUP)} 密室庄组 + '
          f'{len(META_GROUP)} 觉醒元层组 + {len(META_EXTRA_GROUP)} 觉醒剩余组 + '
          f'{len(META3D_GROUP)} 3D 重制组 + {len(EXTRA_DECL_GROUP)} 孤儿补录组')
    print(f'  映射表：{MAP}')
    if skipped:
        print(f'  跳过/异常 {len(skipped)} 条：')
        for c, r in skipped:
            print(f'    {c}: {r}')
    # 孤儿检查：引擎里的 jpg 未在 rpy 声明的
    declared = set()
    for r in base_rows + spec_rows:
        if r[7]:
            declared.add(r[1])
    declared.update(KEEP_LEGACY)
    for old, (new, _) in ALIAS.items():
        declared.add(new)
    declared.update(n for n, _ in MANOR_GROUP)
    declared.update(n for n, _ in META_GROUP)
    declared.update(n for n, _ in META_EXTRA_GROUP)
    declared.update(META3D_GROUP)
    declared.update(n for n, _ in EXTRA_DECL_GROUP)
    orphans = sorted(f[:-4] for f in os.listdir(DST)
                     if f.lower().endswith('.jpg') and f[:-4] not in declared)
    print(f'  引擎 bg/ 共 {len(os.listdir(DST))} 个 jpg，未声明孤儿 {len(orphans)} 个')
    if orphans:
        print('    孤儿：' + ', '.join(orphans[:30]) + ('...' if len(orphans) > 30 else ''))


if __name__ == '__main__':
    main()
