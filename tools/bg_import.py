# -*- coding: utf-8 -*-
"""
⚠️ 历史版本（bg_import 族）——已被 `bg_import_v4.py` 取代，⛔ 勿改（仅存档/溯源用）。
《有翼之暗》BG 背景图导入引擎

来源：有翼之暗_BG.zip（37 张 2048×1152 PNG，16:9）
规格：按 design/art-bible/资产规格与命名规范.md §2
  - 分辨率 1920×1080（与源同为 16:9，等比缩放即可，无裁切）
  - 格式 JPEG q90（bg 不叠加，无需 alpha，故不用 PNG）
  - 命名 bg_{地点}_{时段}_{天候}.jpg，全 ASCII
输出：YYZA/game/images/bg/*.jpg + 映射表 + images.rpy 声明

用法：
  <venv python> tools/bg_import.py
"""
import os, re, sys, glob, csv
import numpy as np
import cv2

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

SRC = os.path.join(ROOT, '立绘', '有翼之暗_BG_原始PNG')
DST = os.path.join(ROOT, 'YYZA', 'game', 'images', 'bg')
MAP = os.path.join(ROOT, 'design', 'art-bible', 'bg_命名映射表.csv')

W, H = 1920, 1080
Q = 90

# ---------------------------------------------------------------- 映射表
# 编号 -> (ASCII 名, 中文场景名, 分组, 备注)
# ASCII 名遵循 §2.2：bg_{地点}_{时段}_{天候}
# 地点码优先取规范 §2.2 b 表现有码；现有码不够时新增（见 NEW_CODES）
MAPPING = {
    '01': ('bg_exterior_dusk_fog',  '苍鸦城外观',       'A 宅邸外观与周边', '山字形三尖塔，青色斜切屋脊，铁叶门封闭正面窗，暮色浓雾'),
    '02': ('bg_fountain_day',       '门前喷水池',       'A 宅邸外观与周边', '仿美第奇庄园，赤褐砌砖，多处裂口'),
    '03': ('bg_hall_night',         '门厅大厅',         'B 室内主要空间',   '挑高圆顶金吊灯，红地毯与一对甲胄（吊灯亮）'),
    '04': ('bg_corridor2f_night',   '二楼走廊',         'B 室内主要空间',   '五十米纵深无窗，橙色玻璃灯罩微光'),
    '05': ('bg_dining_day',         '饭厅',             'B 室内主要空间',   '楼梯井，拉斐尔圣母图，成排彩色玻璃'),
    '06': ('bg_courtyard_day',      '中庭植物园',       'B 室内主要空间',   'コ字围合，木亭与黄绿常青藤'),
    '07': ('bg_chapel_day',         '礼拜堂',           'B 室内主要空间',   '两米金色磔台十字架，玛利亚像与管风琴'),
    '08': ('bg_hell_gate_oillamp',  '地狱之门',         'B 室内主要空间',   '圆筒石室，箭眼冷光，大理石浮雕门'),
    '09': ('bg_lake_day',           '外庭与湖',         'A 宅邸外观与周边', '草坪小路延伸至一公里外湖泊'),
    '10': ('bg_ossuary',            '入殓所',           'C 人物房间',       '水泥箱形碑，东正教石十字架，地下置棺敞口'),
    '11': ('bg_gate_dusk',          '枪尖铁门与林荫道', 'A 宅邸外观与周边', '半倒塌铁门，五百米林荫道'),
    '12': ('bg_room_ito',           '伊都房间',         'C 人物房间',       '二十帖，矫饰主义家具与新艺术派花瓶'),
    '13': ('bg_room_arima',         '有马房间',         'C 人物房间',       '满墙马照与分离式音响 LP'),
    '14': ('bg_stairs_landing',     '楼梯平台肖像画',   'B 室内主要空间',   '两幅百合花纹金框肖像'),
    '15': ('bg_dungeon',            '地下监狱通道',     'D 地下市井概念',   '铁格子牢房与机关石门'),
    '16': ('bg_crypt',              '地下置棺室',       'D 地下市井概念',   '中央石棺与东正教石十字架'),
    '17': ('bg_exterior_night',     '苍鸦城夜景',       'A 宅邸外观与周边', '铁叶门缝隙漏暖光，深蓝夜雾'),
    '18': ('bg_hall_day',           '门厅大厅_白昼版',  'B 室内主要空间',   '昼夜变体：吊灯未亮，正午光柱'),
    '19': ('bg_corridor2f_dark',    '二楼走廊_熄灯版',  'B 室内主要空间',   '昼夜变体：仅尽头应急灯'),
    '20': ('bg_exterior_aerial',    '苍鸦城鸟瞰',       'A 宅邸外观与周边', '特殊机位，コ字平面清晰，作 establish shot'),
    '21': ('bg_room_twins',         '双胞胎房间',       'C 人物房间',       '两张相同白床，蕾丝与玩偶'),
    '22': ('bg_room_yugao',         '夕颜房间',         'C 人物房间',       '整墙书架，弗拉芒克野兽派画'),
    '23': ('bg_library',            '藏书室',           'B 室内主要空间',   '顶天立地胡桃木书架，壁炉余烬'),
    '24': ('bg_spiral_stairs',      '尖塔螺旋石阶',     'B 室内主要空间',   '铁笼油灯，上下皆没入黑暗'),
    '25': ('bg_lake_dawn_fog',      '湖畔近景',         'A 宅邸外观与周边', '倒映森林，芦苇与晨雾'),
    '26': ('bg_agency',             '木更津侦探社',     'D 地下市井概念',   '昭和后期市井办公室内景'),
    '27': ('bg_courtyard_snow',     '庭院冬景',         'A 宅邸外观与周边', '枯枝积雪，尖塔隐于雪雾'),
    '28': ('bg_dining_night',       '饭厅_夜宴版',      'B 室内主要空间',   '氛围变体：长餐桌银烛台，蜡烛点燃'),
    '29': ('bg_room_sugahiko',      '菅彦房间',         'C 人物房间',       '版画风格单色画，银框眼镜与药瓶'),
    '30': ('bg_room_kirie',         '雾绘房间',         'C 人物房间',       '外文精装书，美式旧旅行箱'),
    '31': ('bg_room_kinuyo',        '绢代起居室',       'C 人物房间',       '俄式风格，东正教圣像与铜茶炊'),
    '32': ('bg_kitchen',            '厨房伙房',         'B 室内主要空间',   '铸铁灶台与铜锅，昭和后期样式'),
    '33': ('bg_chapel_night',       '礼拜堂_烛光夜版',  'B 室内主要空间',   '昼夜变体：圣坛成排蜡烛'),
    '34': ('bg_hall_storm',         '门厅_暴风雨夜',    'B 室内主要空间',   '天气变体：闪电青白光透入'),
    '35': ('bg_stable_dawn',        '马厩与牧场',       'A 宅邸外观与周边', '木质马栏，干草马具，北山高原晨雾'),
    '36': ('bg_concept_ravens',     '苍鸦之夜_意象图',  'D 地下市井概念',   '概念图：满月、鸦群、洋馆剪影，标题/OP 画面'),
    '37': ('bg_nishioji',           '京都西大路街',     'D 地下市井概念',   '昭和后期冬日街景，黑色葬礼用车'),
    # ---- 2026-09-11 补图（ImageGen 串行生成，见当日工作日志）----
    '38': ('bg_guestroom_night',    '客房_夜',          'B 室内主要空间',   '三楼客房雨夜：铁架床、暖黄台灯单光源，ch01 BLANK 01 段落用'),
    '39': ('bg_snowfield_day',      '雪原_日',          'A 宅邸外观与周边', '北山高原雪原远景，洋馆三尖塔隐入雪雾，一串脚印延伸'),
    '40': ('bg_cafe_day',           '咖啡馆_日',        'D 地下市井概念',   '昭和后期京都咖啡馆：木吧台、皮革卡座、磨砂窗午后光'),
    '41': ('bg_salon_night',        '沙龙_夜',          'B 室内主要空间',   '沙龙客厅：壁炉余烬、天鹅绒沙发，对谈/训诫/会客通用'),
    '42': ('bg_train_day',          '车厢_日',          'D 地下市井概念',   '昭和后期蒸汽火车车厢：窗外雪原，窗格光影'),
}

# 带水印的编号（ImageGen 直出图右下角有「AI生成 WORKBUDDY」水印，
# 紧凑 ROI 整块 TELEA 修复 + 邻域双边滤波；01–37 为原网关成品，无水印）
WATERMARK_FIX = {'38', '39', '40', '41', '42'}

# 规范 §2.2 b 表之外的地点码（本包新增，需回写规范）
NEW_CODES = {
    'gate':           '枪尖铁门 / 林荫道',
    'room_twins':     '双胞胎房间',
    'room_yugao':     '夕颜房间',
    'room_sugahiko':  '菅彦房间',
    'room_kirie':     '雾绘房间',
    'room_kinuyo':    '绢代起居室',
    'kitchen':        '厨房伙房',
    'stable':         '马厩与牧场',
    'spiral_stairs':  '尖塔螺旋石阶',
    'exterior_aerial':'苍鸦城鸟瞰（establish shot）',
    'concept_ravens': '苍鸦之夜·意象图（标题/OP）',
}

# ---------------------------------------------------------------- 别名
# ch01 已写死的 bg 名 → 规范名。
# 由来：ch01 用的是早期临时命名（bg_hall / bg_ito_room …），与 art-bible §2.2
# 的规范命名（bg_hall_night / bg_room_ito …）不一致。加别名可让 ch01 **零改动**
# 直接用上真图，且 images_bg.rpy 的 init offset(0) 晚于 images.rpy(-4)，
# Ren'Py 中 image 重复声明为「后声明覆盖」，故能顶掉 Solid 占位。
ALIAS = {
    'bg_office':      ('bg_agency',       '序章 木更津侦探社，桌上两封信'),
    'bg_hall':        ('bg_hall_night',   '门厅大厅（探索枢纽 / 次日清晨对谈）'),
    'bg_ito_room':    ('bg_room_ito',     '伊都房间，书桌最下抽屉'),
    'bg_arima_room':  ('bg_room_arima',   '有马房间，画架与满墙摹本'),
    'bg_room':        ('bg_guestroom_night', '三楼客房雨夜（BLANK 01 段落）'),
}

# ch01 用到但本包**无对应图**的 bg（保持 Solid 占位，列为缺口）
MISSING = {}


def imread_u(path):
    """中文路径安全读取。"""
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite_u(path, img, q=Q):
    """中文路径安全写入。"""
    ext = os.path.splitext(path)[1] or '.jpg'
    ok, buf = cv2.imencode(ext, img, [cv2.IMWRITE_JPEG_QUALITY, q])
    if ok:
        buf.tofile(path)
    return ok


def remove_watermark(img):
    """ImageGen 水印清除：右下角紧凑 ROI 整块 TELEA 修复 + 邻域双边滤波。

    水印实测位于 x∈[0.85,1.00]、y∈[0.93,1.00]（相对坐标）。
    用 --mode full 思路：不判别像素，整块 ROI 全覆盖 inpaint，0 残留。
    """
    h, w = img.shape[:2]
    x0, x1 = int(w * 0.85), w
    y0, y1 = int(h * 0.93), h
    mask = np.zeros((h, w), np.uint8)
    mask[y0:y1, x0:x1] = 255
    out = cv2.inpaint(img, mask, 5, cv2.INPAINT_TELEA)
    # 只在 ROI 邻域做双边滤波，去掉修复接缝、保留纹理边缘
    pad = 12
    ya, yb = max(0, y0 - pad), min(h, y1 + pad)
    xa, xb = max(0, x0 - pad), min(w, x1 + pad)
    out[ya:yb, xa:xb] = cv2.bilateralFilter(out[ya:yb, xa:xb], 5, 40, 40)
    return out


def main():
    if not os.path.isdir(SRC):
        raise SystemExit('缺少源目录: %s' % SRC)
    os.makedirs(DST, exist_ok=True)
    os.makedirs(os.path.dirname(MAP), exist_ok=True)

    # 按编号索引源文件（不依赖中文名编码是否正确）
    src_by_num = {}
    for f in glob.glob(os.path.join(SRC, '*')):
        base = os.path.basename(f)
        m = re.match(r'^(\d{2})_', base)
        if m and base.lower().endswith(('.png', '.jpg', '.jpeg')):
            src_by_num[m.group(1)] = f

    print('源目录: %s' % SRC)
    print('识别到源图: %d 张' % len(src_by_num))
    print('目标: %s (%dx%d, JPEG q%d)' % (DST, W, H, Q))
    print()

    rows = []
    miss, done = [], 0
    for num in sorted(MAPPING):
        ascii_name, cn, grp, note = MAPPING[num]
        src = src_by_num.get(num)
        if not src:
            miss.append(num)
            print('!! 缺源图 %s (%s)' % (num, cn))
            continue

        img = imread_u(src)
        if img is None:
            miss.append(num)
            print('!! 读取失败 %s' % src)
            continue

        if num in WATERMARK_FIX:
            img = remove_watermark(img)

        sh, sw = img.shape[:2]
        # 16:9 源（2048×1152）等比缩放到 1920×1080；非 16:9 则先居中裁切
        if abs(sw / sh - W / H) > 0.01:
            th = int(sw * H / W)
            if th <= sh:
                y0 = (sh - th) // 2
                img = img[y0:y0 + th, :]
            else:
                tw = int(sh * W / H)
                x0 = (sw - tw) // 2
                img = img[:, x0:x0 + tw]

        # 放大用 Lanczos（保纹理），缩小用 Area（抗摩尔）
        interp = cv2.INTER_LANCZOS4 if img.shape[1] < W else cv2.INTER_AREA
        img = cv2.resize(img, (W, H), interpolation=interp)
        dst = os.path.join(DST, ascii_name + '.jpg')
        imwrite_u(dst, img, Q)
        done += 1

        sz = os.path.getsize(dst)
        print('%s  %-28s %-20s %6.0f KB   (源 %dx%d)' %
              (num, ascii_name + '.jpg', cn, sz / 1024, sw, sh))
        rows.append([num, ascii_name, cn, grp, note, '%dx%d' % (sw, sh),
                     '%d KB' % (sz // 1024)])

    print()
    print('完成 %d / %d' % (done, len(MAPPING)))
    if miss:
        print('缺失编号:', miss)

    # 写映射表
    with open(MAP, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['编号', 'ASCII 文件名', '中文场景名', '分组', '画面说明',
                    '源尺寸', '落盘大小'])
        w.writerows(rows)
    print('映射表:', MAP)

    # 写 images_bg.rpy
    # init offset 0（晚于 images.rpy 的 -4）→ 同名 image 后声明覆盖 Solid 占位
    rpy = os.path.join(ROOT, 'YYZA', 'game', 'images_bg.rpy')
    with open(rpy, 'w', encoding='utf-8') as f:
        f.write('# -*- coding: utf-8 -*-\n')
        f.write('## BG 背景图声明 —— 由 tools/bg_import.py 生成，勿手改\n')
        f.write('## 共 %d 张，1920x1080 JPEG，命名遵循 art-bible §2.2\n' % len(rows))
        f.write('## init offset 0 > images.rpy 的 -4，故同名 image 会覆盖其 Solid 占位\n')
        f.write('init offset = 0\n\n')

        f.write('## ---- 规范命名（主声明）----\n')
        for num, ascii_name, cn, grp, note, _, _ in rows:
            f.write('# %s %s —— %s\n' % (num, cn, note))
            f.write('image %s = "images/bg/%s.jpg"\n' % (ascii_name, ascii_name))

        f.write('\n## ---- ch01 别名（让 ch01 零改动直接用上真图）----\n')
        for old, (new, desc) in ALIAS.items():
            f.write('# %s → %s　%s\n' % (old, new, desc))
            f.write('image %s = "images/bg/%s.jpg"\n' % (old, new))

        if MISSING:
            f.write('\n## ---- 缺口（保持 Solid 占位，待补图）----\n')
            for k, v in MISSING.items():
                f.write('# %s : %s\n' % (k, v))
    print('Ren\'Py 声明:', rpy)
    print('  别名 %d 条，缺口 %d 条' % (len(ALIAS), len(MISSING)))

    # 新增地点码提示
    print()
    print('本包新增地点码（需回写 art-bible §2.2 b 表）:')
    for k, v in NEW_CODES.items():
        print('  %-16s %s' % (k, v))


if __name__ == '__main__':
    main()
