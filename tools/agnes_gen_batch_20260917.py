# -*- coding: utf-8 -*-
"""
Agnes 批量生成：缺失 CG 全量补图（2026-09-17）
=================================================
用途：按执行单提示词，用 agnes-image-2.5-flash 批量生成缺失 CG
输入：本文件 TASKS 列表（文件名 + ratio + prompt）
输出：generated-images/cg_agnes_20260917/<文件名>.png（2K 原图，后处理走 _cg_fit_1920.py 等）
用法：
    export AGNES_API_KEY=xxx
    python tools/agnes_gen_batch_20260917.py              # 全量
    python tools/agnes_gen_batch_20260917.py --only A6    # 单张/A7/B8
说明：
    - 每张调用 agnes_image.py --size 2K --ratio 16:9（nakamori 用 3:4）
    - 429 限流：脚本内置 30s 退避重试（skill 实测 429 真实存在）
    - 提示词结构遵循各自执行单：案发现场用缺口清单 §9.4 英文全量；
      L5/P2/M11 用执行单中文原文（风格锚定 + 专属段 + 负面词拼接）
    - 🔴 本脚本只生成原图，不接入；接入流程见 docs/04_CG与美术/CG缺口与外发说明_总览_20260915.md §四
"""


import os
import subprocess
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import time
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

PY = r"C:\Users\84680\.workbuddy\binaries\python\versions\3.13.12\python.exe"
AGNES_IMAGE = r"C:\Users\84680\.workbuddy\skills\agnes-ai-multimodal\scripts\agnes_image.py"
OUT_DIR = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\generated-images\cg_agnes_20260917"

# ---------- 通用风格锚定（各执行单共用） ----------
STYLE = ("1990年代日本轻小说插画画风，厚涂油画质感，笔触可见，暗调哥特氛围；"
         "1920x1080 16:9 影院宽幅构图，无任何可读文字与水印角标，1980s-1990s 时代设定，无现代物件。")

# ---------- 任务表 ----------
TASKS = []

# ================= A 案发现场（10 张，缺口清单 §9.4 英文 Prompt 精简为自包含中文） =================
# A6 麦卡托房间·无头尸+桌上人头
# 🔴 v3 重写（2026-09-17 主人用标杆图 v3_A6_cg_makkato_dead_scene_桌面人头惊愕.png 要求对照原文）：
#    原文 d7_church L816-828：无头死尸+桌上的人头；人头戴印商标大礼帽，
#    「从低垂的帽檐下能看到那张因惊愕而扭曲的脸」「圆睁的双目」——脸必须可见！
#    尸体是「无尾晚礼服」（tuxedo）；「肌肤还保有血色，遇害不到一小时」——不能蜡白！
TASKS.append({
    "name": "A6_cg_makkato_dead_scene",
    "ratio": "16:9",
    "prompt": (
        "严格参考所附三张参考图：图1是整体构图与死亡状态基准——复刻该图的桌面人头构图、"
        "惊愕瞪大的表情、大礼帽细节、晨光斜射氛围；图2是麦卡托人物形象基准——发型、脸型、"
        "礼帽、黑燕尾服以图2为准；图3是房间环境基准——书架、书桌、窗户布局以图3为准。"
    ) + STYLE + (
        "老宅二层一间书房/客房内景：沉重木书架满墙、古董书桌、黄铜台灯、右侧一扇窗。"
        "画面中央核心：一张木书桌上横放一颗戴着黑色大礼帽（礼帽印有商标）的人类头颅，"
        "帽檐低垂却挡不住那张脸——因惊愕而扭曲的面容，双目圆睁瞪大到极限，直直看向观者，"
        "头发理整、皮肤保有血色（遇害不到一小时，绝非骷髅）；礼帽是画面中最醒目的黑色物件。"
        "书桌旁的地面上倒着那具『无尾晚礼服』：一具无头尸体仰倒，着纯黑燕尾礼服（tuxedo），"
        "礼服完整包裹身体、绝非骷髅骨架，颈部以衣领/阴影自然处理不露断口。"
        "强烈的金色晨光（3500K，#B8924A）自右侧窗斜射进屋，如神启光柱般打在桌头与尸体上——"
        "『天使降临』金光与死亡的戏剧反差是画面灵魂，室内其余部分沉入冷灰暗影。"
        "纯黑礼帽与燕尾服 × 金色晨光 × 血气肌肤 × 深影，极高对比。"
        "克制处理：无断口特写、无血泊、无内脏、无任何恐怖血腥元素。"
    ) + " 负面：severed neck close-up, blood pool, night, skeleton, exposed bones, skull, bald, hairless, x-ray, anatomy diagram, monster, horrifying",
})

# A1 伊都房间·无头尸
TASKS.append({
    "name": "A1_cg_ito_room_scene",
    "ratio": "16:9",
    "prompt": STYLE + (
        "深夜老宅年轻男子卧室：木书桌散落文件、书架、床、一盏冷白小电灯，略高角度如刑侦现场照片。"
        "画面正中：一具无头尸体脸朝上倒卧书桌旁，着青色羊毛睡袍#5A8098（全画面唯一亮色，在暗室内发光）；"
        "足部露出沉重铁甲靴细节；书桌最底抽屉半开露出文件纸张。"
        "背景：鉴识课警员剪影持手电筒，冷白闪光灯光斑散落，警员只作剪影无面孔。"
        "尸体须绝对死亡：蜡白失血、肌肉松弛、肢体沉重惰性。"
        "整幅画面不得出现任何人类头部——不在尸体上、不在桌上、不在任何角落；此人的头在别处。"
        "青睡袍×深棕#3B2517×石灰白#E8DFC8，夜间电灯+闪光灯高对比。克制处理，无伤口特写、无血浆。"
    ) + " 负面：severed head, close-up wound, bright daylight",
})

# A2 地狱之门·伊都头颅×有马躯体同框
TASKS.append({
    "name": "A2_cg_arima_hellgate",
    "ratio": "16:9",
    "prompt": STYLE + (
        "地狱之门石室（灰白大理石门+地狱浮雕纠缠人像为背景）："
        "门前地面并置：伊都头颅（戴帽/背光弱化面部）+ 有马无头躯体（深色西装）；"
        "橘核十数粒散落躯体周围（叙事核心，必须清晰可辨）；角落断头台剪影。"
        "无电灯——链条油灯1800K唯一暖源 × 墙孔冷蓝光束 × 地面冷雾。"
        "图中仅一颗头（伊都的，面部弱化）；断口与血浆喷溅不特写。"
        "石灰白×冷灰#4A5560×油灯黄#D4A574。克制处理。"
    ) + " 负面：close-up severed neck, blood spray, bright light",
})

# A4 湖心二号船·无头尸
TASKS.append({
    "name": "A4_cg_lake_boat_scene",
    "ratio": "16:9",
    "prompt": STYLE + (
        "晨雾湖面中景：白色船身+蓝『2』字清晰可辨的二号船，船中横卧无头尸（晨雾+距离弱化）；"
        "水面镜面反光，远岸剪影。5500K弱晨光穿雾、低对比、体积雾极高。"
        "青灰雾#5A6B7A×冷月光#C8D4DC×白船身。无头（0颗头）、尸体不特写、断口不画。克制处理。"
    ) + " 负面：gore, close-up body, harsh sunlight",
})

# A5 日纱自室·尸体×LP唱片
TASKS.append({
    "name": "A5_cg_hisae_scene",
    "ratio": "16:9",
    "prompt": STYLE + (
        "用人自室清晨冷光：日纱（灰褐褪色棉布#6B5A48+白围裙）倒卧；"
        "唱机旁头颅×黑胶唱片同框构图（画面核心，以阴影/角度弱化）；旧订婚戒指微光。"
        "晨光5000K冷调+室内无灯，中高对比；灰褐×苍白×冷蓝窗光。"
        "图中仅一颗头（与LP唱片同框）；断口不特写、无恐怖化表情。克制处理。"
    ) + " 负面：gore close-up, warm cozy light",
})

# A3 开棺·棺中多侍摩
TASKS.append({
    "name": "A3_cg_ossuary_body",
    "ratio": "16:9",
    "prompt": STYLE + (
        "入殓所石棺中近景俯角：白色装束尸体横卧棺内，身首异位以白布半覆弱化；"
        "棺内衬布陈旧，地面落灰。地下火把/油灯1600K极暖极暗；石棺石灰白×火光橙×深影。"
        "亡者须绝对死亡：蜡白失血、肌肉松弛。断口不特写、无腐坏细节。克制处理。"
    ) + " 负面：decomposition detail, gore close-up",
})

# B10 礼拜堂·菅彦缚十字架头供圣坛
TASKS.append({
    "name": "B10_cg_sugihiko_cross",
    "ratio": "16:9",
    "prompt": STYLE + (
        "礼拜堂内景：菅彦（灰西装#4A4A55+白衬衫+银框眼镜）被绳缚于两米高金色俄罗斯十字架；"
        "头颅供于圣坛（轮廓/覆布弱化）；两尊圣母像分列；天花板耶和华像俯视——"
        "神明注视下的祭品，仪式感为画面核心。单点电灯强冷白6000K主+圣坛烛光1800K辅，极高对比。"
        "暗金#B8924A×深棕长椅#2E1E12×电灯冷白#F0E8D0。图中仅一颗头（在圣坛，弱化面部）。"
        "克制处理：酷刑细节不特写、头颅不特写。"
    ) + " 负面：torture detail, close-up severed head, gore",
})

# C11 门厅衣帽架·有马头颅（重制·低优先）
TASKS.append({
    "name": "C11_cg_arima_hatstand",
    "ratio": "16:9",
    "prompt": STYLE + (
        "门厅衣帽架中近景：戴帽人头挂于架钩，帽子戴到眼眉上（非缎带）、眼睛睁着朝向门口方向（克制处理：半影）；"
        "红毯血迹；金吊灯暖光背景虚化。金吊灯2700K暖光×高窗冷光，高对比。"
        "赤褐#6B2A26×暗金#B8924A×深影。图中仅一颗头（在衣帽架）。厚涂anime画风，禁写实渲染。"
    ) + " 负面：photorealistic, 3d render, gore",
})

# A7 重生·断头台雾绘（暂定接入待重生）
TASKS.append({
    "name": "A7_cg_kirie_gallows_scene",
    "ratio": "16:9",
    "prompt": STYLE + (
        "地狱之门石室（同A2场景系）：断头台被拖至屋中央；"
        "白裙少女横卧台上（纯白连衣裙#F5F0E8，全书唯一白色角色），右手握砍刀自然垂落；"
        "头颅已斩——以高角度背影/白纱/阴影处理；表情安宁（若正面可见）。"
        "断头台台面横卧、不可靠边缘（恐惧感）：尸体须绝对死亡——蜡白失血、肌肉松弛、肢体沉重惰性，绝无活人生息。"
        "图中仅一颗头（在断头台脚侧石地）；油灯1800K+冷蓝光束；纯白裙×石灰白×暗金×深影。"
        "克制处理：断口与头颅特写不画、无痛苦表情、无大面积血泊。"
    ) + " 负面：severed head close-up, gore, suffering expression",
})

# B8 重生·储藏室畝傍无头躯干（暂定接入待重生）
TASKS.append({
    "name": "B8_cg_unebi_storage",
    "ratio": "16:9",
    "prompt": STYLE + (
        "一楼储藏室（食堂对侧房舍改造，简陋如山庄仓库）：无窗；白色水泥地板中央畝傍无头尸体仰面呈『大』字形"
        "（姿势精确：肩在上方、两臂向两侧伸展、两腿向下张开，双脚指向画面下方，整个身体读作汉字『大』字形）；"
        "鲜血横流成泊（暗血赤褐#6B2A26低饱和）；高处置物架上食物完好未被血污；可选鉴识剪影。"
        "尸体须绝对死亡：蜡白失血、肌肉松弛、肢体沉重惰性。"
        "🔴 图中0颗头（头不在这间储藏室）；裸灯泡冷白顶光5500K+冷藏室温感薄雾，高对比。"
        "白地#E8DFC8×暗血赤褐×深棕货架。断口不特写。"
    ) + " 负面：severed head, bright window, daylight",
})

# ================= L5 重演六帧（执行单 L5） =================
L5_STYLE = ("1990年代日本轻小说插画画风，厚涂油画质感，笔触可见，暗调哥特氛围；"
            "全画面去饱和冷色调（石青#4A5C6B、阴云#2A3540、炭黑），雾气弥漫；"
            "暖光只允许出现在烛火/灯火等小面积光源；人形剪影是画面唯一高对比暗块，看不到任何五官细节。"
            "1920x1080 16:9 宽幅，画面中不得出现任何可读文字，1980s-1990s 设定。")
L5_NEG = " 负面：清晰的人脸，五官，眼睛，正脸特写，可读的文字，字幕，报纸头条，现代服装，现代物件，电灯，LED，霓虹，明亮欢快色彩，高饱和度，Q版，SD，chibi，多手指，坏手，肢体错误，水印，角标，logo，签名，印章，边框，3D渲染，照片写实，超写实，赛璐璐平涂，美式漫画，西式卡通"

L5_PERSON = ("一个瘦高男性的背影或侧影剪影：身穿十九世纪末样式的深色长外套与深色西裤，头戴压得很低的圆顶硬帽或礼帽，"
             "帽檐与浓雾一起把整张脸吞没在黑暗里，绝对看不见五官；身形挺拔瘦削，动作从容不迫；"
             "整幅画面他是唯一的人形暗块，边缘被雾气轻微晕开。")

TASKS.append({
    "name": "L5_01_cg_replay_d1_gate",
    "ratio": "16:9",
    "prompt": L5_STYLE + L5_PERSON + (
        "冬夜大宅庭园：日耳曼哥特式石造庭园深处，两根石柱夹着一扇高大的铁叶木门（地狱之门），铁艺纹样繁复；"
        "石阶与枯木覆薄雪，空中飘细雪，一盏老式手提风灯暖黄光晕，其余沉在青灰色夜色里。"
        "中景背影：他的剪影站在铁叶木门前，一手提老式风灯，另一手正把沉重的铁门缓缓推合——门缝只剩一道竖直细线；"
        "帽子压得很低，背影静止、动作轻得像怕惊醒什么；雪地上只有他一个人的脚印。"
        "氛围：整座宅邸都在沉睡，只有他知道这扇门为什么必须关上。"
    ) + L5_NEG,
})

TASKS.append({
    "name": "L5_02_cg_replay_d3_storage",
    "ratio": "16:9",
    "prompt": L5_STYLE + (
        "二十世纪初日耳曼哥特式宅邸内部：深色木镶板墙、暗红长毛地毯、黄铜烛台壁灯与老式吊灯，光线昏暗烛焰低垂，空气浮尘埃薄雾。"
        "空景（⛔ 本帧画面里没有任何人）：走廊尽头一扇深色木门虚掩，门缝漏出一线昏黄烛光投在地毯上；"
        "门前地毯上没有脚印与拖痕，纤尘不染；走廊两侧壁灯烛焰低垂，雾气在光柱里浮动。"
        "构图核心：门明明开过——但整条走廊空无一人，像门是自己开的。"
    ) + L5_NEG,
})

TASKS.append({
    "name": "L5_03_cg_replay_d4_corridor",
    "ratio": "16:9",
    "prompt": L5_STYLE + L5_PERSON + (
        "二十世纪初日耳曼哥特式宅邸内部：深色木镶板墙、暗红长毛地毯，走廊深长、门廊重重。"
        "远景：长走廊尽头，他的剪影背对观者，刚从走廊拐角那一侧转出来，静止立在暗红地毯中央；"
        "手中提灯光晕只照亮脚下一小圈；两侧木门全部紧闭，壁灯烛焰在身后排成一列渐远的光点。"
        "氛围：他走的是自己每晚都走的那条路——只是这一次，没有人知道他从哪一侧回来。"
    ) + L5_NEG,
})

TASKS.append({
    "name": "L5_04_cg_replay_d5_cafe",
    "ratio": "16:9",
    "prompt": L5_STYLE + L5_PERSON + (
        "冬日欧洲小镇临街老咖啡馆窗边：木框玻璃窗凝水汽霜花，窗外覆雪石板街道与枯树，远处教堂尖塔与宅邸剪影；"
        "屋内黄铜台灯暖光，与窗外青灰雪天对照。"
        "中景侧影：他的剪影坐在窗边木桌旁，帽檐压低遮住整张脸，面前摊着几页空白稿纸（只有折痕，绝不出现任何字迹）"
        "与一杯冒热气咖啡；窗外青灰雪光透过霜花玻璃落在桌面，远处雪街行人稀疏。"
        "氛围：他一下午没有挪动过——不在场证明无懈可击，近得让人不安。"
    ) + L5_NEG,
})

TASKS.append({
    "name": "L5_05_cg_replay_d6_room",
    "ratio": "16:9",
    "prompt": L5_STYLE + (
        "一间狭小用人房（二十世纪初日耳曼哥特式宅邸内）：⛔ 本帧画面只有她，没有他。"
        "空景内视角：一个少女的剪影抱膝坐在窄床角落，脚踝垂着一段铁链，床头的墙面刻满密密麻麻的『正』字计数刻痕；"
        "房门在画面边缘紧紧关着，门缝下没有一丝灯光、门板上没有任何新近碰触的痕迹；"
        "只有一盏壁灯的微光照着少女的轮廓（不得出现清晰脸）。"
        "氛围：房间里的每一件东西都属于她——除了任何『第二个人』来过的证据。"
    ) + L5_NEG,
})

TASKS.append({
    "name": "L5_06_cg_replay_d7_hall",
    "ratio": "16:9",
    "prompt": L5_STYLE + L5_PERSON + (
        "二十世纪初日耳曼哥特式宅邸最大大厅：双层红毯大楼梯前像舞台散场一样空旷——"
        "地毯上安静地放着一顶黑色高筒礼帽（画面中唯一清晰的高对比物件），几张空白稿纸从楼梯散落；"
        "他的剪影背对观者站在大厅深处暗影里，即将走出画面。"
        "氛围：戏演完了，最后一件道具退场——台上的东西，一件也不该留下。"
        "远景俯视感。"
    ) + L5_NEG,
})

# ================= P2 点缀（A 类 8 + B 类 11，执行单 P2） =================
P2_STYLE = ("1990年代日本轻小说插画画风，厚涂油画质感，笔触可见，暗调哥特氛围；"
            "1920x1080 16:9 宽幅；画面空无一人或仅模糊人形剪影（不得有清晰人脸五官）；"
            "画面中不得出现任何可读文字，1980s-1990s 设定，无现代物件，无水印角标。")
P2_NEG = " 负面：清晰人脸，五官，可读文字，现代物件，电灯，LED，霓虹，明亮欢快色彩，高饱和度，Q版，坏手，肢体错误，水印，角标，logo，签名，3D渲染，照片写实，赛璐璐平涂"

TASKS.append({"name": "P2_A1_moonlight_blade", "ratio": "16:9", "prompt": P2_STYLE +
    "深夜哥特式宅邸房间内部：深色木镶板墙，一扇高大拱形木窗开着，满月挂在窗外夜空，"
    "月光穿过窗棂投射在深色木地板上形成一把倾斜的银色光刃，光刃边缘锐利如刀；"
    "房间空无一人，只有月光与阴影的对比，空气静止如凝固。" + P2_NEG})

TASKS.append({"name": "P2_A2_fireplace_icon", "ratio": "16:9", "prompt": P2_STYLE +
    "一间俄式装饰宅邸起居室：石砌高大火炉正在燃烧，火光映照对面墙上一幅东正教圣像画（金色画框、褪色颜料），"
    "壁炉前铜茶炊蒸汽已散；房间空无一人，只有壁炉火光与圣像金色在黑暗中安静存在，空气温暖而陈旧。" + P2_NEG})

TASKS.append({"name": "P2_A3_snow_window_birch", "ratio": "16:9", "prompt": P2_STYLE +
    "一间日式榻榻米和室窗边视角：窗外是覆雪的白桦林，白桦树干笔直、积雪在枝桠堆积，天空阴沉灰白；"
    "室内空旷和室，只有窗框与木地板，与窗外自然风景形成强烈反差——这个空间似乎是世外之地；画面空无一人。" + P2_NEG})

TASKS.append({"name": "P2_A4_room_candle", "ratio": "16:9", "prompt": P2_STYLE +
    "深夜日式宅邸起居室一隅：一支白蜡烛在黄铜烛台上静静燃烧，烛焰微微摇曳，暖黄光晕照亮近旁深色木桌面与铜茶炊轮廓，"
    "光晕之外的一切缓缓隐入黑暗；画面空无一人，只有烛焰与黑暗在呼吸。" + P2_NEG})

TASKS.append({"name": "P2_A5_church_altar_candle", "ratio": "16:9", "prompt": P2_STYLE +
    "东正教风格礼拜堂圣坛内部（白昼）：苍白天光从高处狭窗斜落于圣坛之上，"
    "圣坛前排列黄铜烛台，烛焰在白昼光里近乎透明地静静燃烧，暖金微光仍照亮圣像画与金色十字架；"
    "画面庄重静默，空无一人，只有天光、烛焰与金色在空气中存在。" + P2_NEG})

TASKS.append({"name": "P2_A6_snow_window_garden", "ratio": "16:9", "prompt": P2_STYLE +
    "从室内望向窗外的视角：一扇高大的木框玻璃窗，窗玻璃凝着水汽与霜花，窗外是覆雪石板庭园与枯树，远处宅邸石造轮廓；"
    "窗内一侧暗色木镶板墙，与窗外青灰雪天对照；画面空无一人，只有窗玻璃水汽在模糊窗外的一切。" + P2_NEG})

TASKS.append({"name": "P2_A7_hellgate_facade", "ratio": "16:9", "prompt": P2_STYLE +
    "白昼哥特洋馆建筑外观：日耳曼哥特风格宅邸正面，粗糙砖墙上门廊画出一个半圆，"
    "正面窗户全被厚实铁叶门覆盖，铁叶纹样厚重肃穆；整体色调暗淡，宛如蹲伏的巨型老汉，"
    "青色屋脊从中央向左右斜切，两翼各耸立一座淡青色锥形塔顶、塔尖朝天，轮廓恰呈『山』字；"
    "画面空无一人，只有建筑在阴沉天色下的沉默压迫感。" + P2_NEG})

TASKS.append({"name": "P2_A8_lake_mirror", "ratio": "16:9", "prompt": P2_STYLE +
    "一片白昼的湖面：湖水如镜、微波不澜，清晰倒映周围山峦影子，风已停、水面纹丝不动，静得近乎不祥；"
    "湖心远处隐约一点白色船影静静漂浮；画面空无一人，只有这片过于安静的湖与倒影。" + P2_NEG})

# B 类 11
TASKS.append({"name": "P2_B1_cafe_main", "ratio": "16:9", "prompt": P2_STYLE +
    "一家临街老咖啡馆窗边：木框玻璃窗凝着水汽，窗外覆雪石板街道与枯树；窗内一张木桌放着一杯热咖啡，"
    "咖啡杯冒着热气，阳光透过窗户投射在桌面；画面空无一人，只有咖啡热气与窗外雪景安静存在，氛围温暖而日常。" + P2_NEG})

TASKS.append({"name": "P2_B2_cafe_kozuki", "ratio": "16:9", "prompt": P2_STYLE +
    "同一临街老咖啡馆窗边：木框玻璃窗凝水汽，窗外覆雪石板街道与枯树；窗内木桌上放一个空咖啡杯，"
    "一只模糊人形手影从画面边缘伸向杯子，手影边缘被雾气晕开看不清细节；画面空无一人（只有模糊手影），"
    "氛围诡异而超现实。" + P2_NEG})

TASKS.append({"name": "P2_B3_corridor_main", "ratio": "16:9", "prompt": P2_STYLE +
    "一条深夜哥特式宅邸走廊：深色木镶板墙、暗红长毛地毯、两侧黄铜烛台壁灯烛焰低垂；"
    "走廊深长，尽头隐入黑暗；画面空无一人，只有烛火与地毯暗红安静存在，氛围寂静孤独，仿佛只有脚步声在回响。" + P2_NEG})

TASKS.append({"name": "P2_B4_corridor_kozuki", "ratio": "16:9", "prompt": P2_STYLE +
    "一条深夜哥特式宅邸走廊：深色木镶板墙、暗红长毛地毯、两侧黄铜烛台壁灯烛焰低垂；走廊深长，"
    "尽头有一个模糊人形剪影站在黑暗中，剪影边缘被雾气晕开看不清细节；画面空无一人（只有尽头人形剪影），"
    "氛围诡异而超现实，仿佛走廊尽头有人在等待。" + P2_NEG})

TASKS.append({"name": "P2_B5_scene_main", "ratio": "16:9", "prompt": P2_STYLE +
    "一个深夜宅邸房间：案发现场氛围，地面有隐约暗色痕迹（不展示具体细节），房间空无一人，"
    "月光透过窗户投射在地板形成冰冷光影；只有月光的冷蓝与地面暗色安静存在，氛围压抑而沉重。" + P2_NEG})

TASKS.append({"name": "P2_B6_scene_kozuki", "ratio": "16:9", "prompt": P2_STYLE +
    "一个深夜宅邸房间：案发现场氛围，地面有隐约暗色痕迹，月光透过窗户投射在地板；"
    "一个模糊人形剪影站在房间中央，剪影边缘被雾气晕开看不清细节，仿佛在观察什么；"
    "画面空无一人（只有中央人形剪影），氛围诡异而超现实。" + P2_NEG})

TASKS.append({"name": "P2_B7_dark_deep", "ratio": "16:9", "prompt": P2_STYLE +
    "一个深夜宅邸房间：案发现场氛围，俯视视角拍摄，地面有隐约暗色痕迹；"
    "一个模糊人形剪影站在房间中央低头看着地面，仿佛在审视什么；剪影边缘被雾气晕开看不清细节；"
    "画面空无一人（只有中央人形剪影），氛围压抑而诡异，仿佛这个人在看着自己写的稿子。" + P2_NEG})

TASKS.append({"name": "P2_B8_freeze_frame", "ratio": "16:9", "prompt": P2_STYLE +
    "一条深夜宅邸走廊：从走廊一端望向另一端，尽头有一个模糊人形剪影站在黑暗中；"
    "画面色调偏黑白灰，只有走廊尽头的剪影和烛火是唯一暖色点缀；画面像一张定格的照片，时间仿佛停止了，"
    "氛围寂静而超现实。" + P2_NEG})

TASKS.append({"name": "P2_B9_ossuary_light", "ratio": "16:9", "prompt": P2_STYLE +
    "一个深夜置棺室：房间昏暗，只有烛光从一侧投射进来，地上放着一具封闭的棺材剪影，"
    "棺材轮廓在烛光中若隐若现；房间空无一人，只有烛光与棺材剪影安静存在，氛围压抑沉重，"
    "仿佛所有秘密都要在这个房间里揭开。" + P2_NEG})

TASKS.append({"name": "P2_B10_final_morning", "ratio": "16:9", "prompt": P2_STYLE +
    "一个清晨的哥特式宅邸走廊：阳光透过高大的拱形窗户投射在深色木地板上，形成明亮光斑；"
    "走廊空无一人，只有阳光与空气安静存在；氛围温暖宁静，仿佛一切都已经结束，一个新的开始即将到来。" + P2_NEG})

TASKS.append({"name": "P2_B11_e5_farewell", "ratio": "16:9", "prompt": P2_STYLE +
    "黄昏的哥特式宅邸前庭或道路：五周目尾声告别氛围，暮色中空旷的道路向远方延伸，"
    "道路一侧是宅邸的剪影，另一侧是覆雪的田野，远处山影模糊；"
    "画面空无一人，只有暮色、雪地与远影安静存在，氛围怅惘而释然，仿佛一场漫长的故事终于走到了尾声。" + P2_NEG})

# ================= M11 木更津离开（执行单 M11，1 帧） =================
# 🔴 v2（2026-09-17 主人反馈「跟原人物不一样」后重写）：
#    图生图规范 = [保留元素] + [新场景/动作] + [风格光照]；
#    锚点只挂人物立绘一张（避免多图稀释人物保真），场景走文字 + 场景锚第二张
M11_PROMPT = (
    "严格参考所附人物立绘图：图中人物是本画面的唯一人物基准，"
    "其发型、脸型、深藏青三件套西装（深藏青西装外套、马甲、西裤）、白衬衫、暗红领带、"
    "深色软呢礼帽（fedora，非高筒礼帽）、圆框眼镜——以上全部造型特征必须与参考图人物完全一致，"
    "头发颜色、肤色、身材不得改变。"
    "保持参考图人物的这些元素不变，把人物放置到以下新场景中："
    "冬季傍晚的荒凉山道，远景：覆着薄雪的石子路从近处蜿蜒伸向远方，道路两侧枯草压着残雪，"
    "远处青灰色山峦剪影与阴沉暮色，铅灰色冬季天空，细雪飘落，雪雾从山间漫出；"
    "近景路面有两串刚踩出的脚印——只有去的方向，没有回头的路。"
    "人物背对观者沿山路向远处山影走去（背身视角，看不见脸），步子不快不慢，微微垂首，肩线松弛——带挫败与决绝；"
    "人物背影只占画面高度约百分之八（极远景），雪雾正吞没他与来路，越走越小。"
    "1990年代日本轻小说插画画风，厚涂油画质感，笔触可见，暗调哥特氛围；"
    "全画面暮色青灰冷调：天暮暗蓝、雪面冷蓝白、山影深青，昏黄即将沉没的冷蓝色白光，雪雾弥漫，无暖色光源；"
    "深藏青大衣的背影是画面中部唯一稍深的色块，暗红领带的一缕红是唯一暖色；"
    "1920x1080 16:9 宽幅，无任何可读文字，1980s-1990s 设定，无水印角标。"
    " 负面：黑燕尾服，tuxedo，高筒丝绸礼帽，silk top hat，黑斗篷，披风，cape，手杖，walking cane，"
    "蝴蝶领结，bow tie，白手套，正脸，露脸，转头回望，回眸，微笑，从容，华丽，演出感，"
    "现代服装，手机，LED，霓虹，明亮欢快色彩，高饱和度，暖色阳光，Q版，SD，chibi，"
    "多手指，坏手，肢体错误，文字，水印，角标，logo，签名，印章，边框，3D渲染，照片写实，"
    "超写实，赛璐璐平涂，cel shading，美式漫画，西式卡通，正太，少女，第二个人物，多余人物"
)
TASKS.append({
    "name": "M11_cg_kisarazu_leave_01",
    "ratio": "16:9",
    "prompt": M11_PROMPT,
})

# ================= nakamori 立绘（P0-E，3:4 竖幅 1200×1600） =================
NAKAMORI_PROMPT = (
    "1930年代日本刑警立绘，写实油画风，暗调、柔和光影、面部细节丰富："
    "一位赤脸膛、魁梧壮实的日本中年男性刑警，身穿1930年代深色警服（带肩章、警帽、警徽），"
    "脸膛通红如刚跑上楼般气喘吁吁，神情严肃而略带急躁；3/4侧面，头部到膝盖构图；"
    "风格与项目内 horii/tsujimura 立绘同族。"
    "1200x1600 3:4 竖幅全身/半身人像，纯色深灰背景，人物主体完整，无水印角标，无文字。"
    " 负面：现代警服，蓝色现代制服，卡通，Q版，chibi，赛璐璐，明亮环境，正脸特写镜头畸变，"
    "多手指，坏手，肢体错误，文字，水印，logo，签名，3D渲染，照片写实"
)
TASKS.append({
    "name": "nakamori_spr_01",
    "ratio": "3:4",
    "prompt": NAKAMORI_PROMPT,
})

# ---------- 锚点图（用现有立绘/场景做锚定，主人 2026-09-17 要求） ----------
# 图生图锚点：每张任务的参考图（本地路径，agnes_image.py 自动转 Data URI）
ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
ANCHORS = {
    # 案发现场 A 系列（双锚：第一张人物立绘 + 第二张场景 BG）
    "A6_cg_makkato_dead_scene": [ROOT + r"\generated-images\cg_batch_20260915\v3_A6_cg_makkato_dead_scene_桌面人头惊愕.png",
                                 ROOT + r"\美术\透明底人物立绘\本轮成果-麦卡托-香月\麦卡托鲇_01_玄关扶帽檐.png",
                                 ROOT + r"\YYZA\game\images\bg\bg_guestroom_night.jpg"],
    "A1_cg_ito_room_scene": [ROOT + r"\美术\透明底人物立绘\本轮成果_伊都_加奈绘\今镜伊都\今镜伊都_01_古董房枯坐.png",
                             ROOT + r"\YYZA\game\images\bg\bg_room_ito_night_12b.jpg"],
    "A2_cg_arima_hellgate": [ROOT + r"\美术\有翼之暗_BG\images\08_地狱之门.png"],
    "A4_cg_lake_boat_scene": [ROOT + r"\YYZA\game\images\cg\cg_lake_boat.jpg"],
    "A5_cg_hisae_scene": [ROOT + r"\美术\透明底人物立绘\本轮成果_日纱_万里绘\久保日纱\久保日纱_01_走廊恭立.png",
                          ROOT + r"\YYZA\game\images\bg\bg_servant_room_dawn_45d.jpg"],
    "A3_cg_ossuary_body": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "B10_cg_sugihiko_cross": [ROOT + r"\美术\透明底人物立绘\本轮成果_菅彦_雾绘\今镜菅彦\今镜菅彦_01_客厅拘谨.png",
                              ROOT + r"\YYZA\game\images\cg\cg_church_truth.jpg"],
    "C11_cg_arima_hatstand": [ROOT + r"\YYZA\game\images\cg\cg_arima_01.jpg"],
    "A7_cg_kirie_gallows_scene": [ROOT + r"\美术\透明底人物立绘\本轮成果_菅彦_雾绘\今镜雾绘\今镜雾绘_01_白裙捧书.png",
                                   ROOT + r"\美术\有翼之暗_BG\images\08_地狱之门.png"],
    "B8_cg_unebi_storage": [ROOT + r"\美术\透明底人物立绘\服装差分\今镜畝傍\今镜畝傍_白衬衣开衫_去背.png",
                            ROOT + r"\美术\有翼之暗_BG\images\72_冰室储藏室.png"],
    # L5 重演六帧（同族剪影锚：既有 cg_silhouette_* 系列）
    "L5_01_cg_replay_d1_gate": [ROOT + r"\YYZA\game\images\cg\cg_silhouette_redhall_night_r13.jpg"],
    "L5_02_cg_replay_d3_storage": [ROOT + r"\YYZA\game\images\cg\cg_silhouette_redhall_night_r13.jpg"],
    "L5_03_cg_replay_d4_corridor": [ROOT + r"\YYZA\game\images\cg\cg_silhouette_redhall_night_r13.jpg"],
    "L5_04_cg_replay_d5_cafe": [ROOT + r"\YYZA\game\images\cg\cg_silhouette_redhall_night_r13.jpg"],
    "L5_05_cg_replay_d6_room": [ROOT + r"\YYZA\game\images\cg\cg_silhouette_redhall_night_r13.jpg"],
    "L5_06_cg_replay_d7_hall": [ROOT + r"\YYZA\game\images\cg\cg_silhouette_redhall_night_r13.jpg"],
    # P2 A 类（暗调哥特标杆：cg_church_final.jpg 替代缺失的 chapel_night_33）
    "P2_A1_moonlight_blade": [ROOT + r"\YYZA\game\images\cg\cg_church_final.jpg"],
    "P2_A2_fireplace_icon": [ROOT + r"\YYZA\game\images\cg\cg_church_final.jpg"],
    "P2_A3_snow_window_birch": [ROOT + r"\YYZA\game\images\cg\cg_church_final.jpg"],
    "P2_A4_room_candle": [ROOT + r"\YYZA\game\images\cg\cg_church_final.jpg"],
    "P2_A5_church_altar_candle": [ROOT + r"\YYZA\game\images\cg\cg_church_truth.jpg"],
    "P2_A6_snow_window_garden": [ROOT + r"\YYZA\game\images\cg\cg_church_final.jpg"],
    "P2_A7_hellgate_facade": [ROOT + r"\YYZA\game\images\cg\cg_gate.jpg"],
    "P2_A8_lake_mirror": [ROOT + r"\YYZA\game\images\cg\cg_lake_boat.jpg"],
    # P2 B 类（黑白灰标杆：cg_ossuary_open.jpg 替代缺失的 ossuary_dark）
    "P2_B1_cafe_main": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "P2_B2_cafe_kozuki": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "P2_B3_corridor_main": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "P2_B4_corridor_kozuki": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "P2_B5_scene_main": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "P2_B6_scene_kozuki": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "P2_B7_dark_deep": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "P2_B8_freeze_frame": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "P2_B9_ossuary_light": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "P2_B10_final_morning": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    "P2_B11_e5_farewell": [ROOT + r"\YYZA\game\images\cg\cg_ossuary_open.jpg"],
    # M11 木更津离开（人物锚：木更津立绘；场景锚：雪径黄昏空镜顶位）
    "M11_cg_kisarazu_leave_01": [ROOT + r"\美术\透明底人物立绘\本轮成果_山部_木更津\木更津悠也\木更津悠也_01_扶手椅基准.png",
                                  ROOT + r"\YYZA\game\images\bg\bg_birch_trail_dusk_snow_fog_75e.jpg"],
    # nakamori 立绘（写实油画风参照：horii / tsujimura）
    "nakamori_spr_01": [ROOT + r"\YYZA\game\images\spr\spr_horii_01.png",
                        ROOT + r"\YYZA\game\images\spr\spr_tsujimura_01.png"],
}

# ---------- 主流程 ----------
KEY_FILE = r"C:\Users\84680\.workbuddy\agnes_api_key.txt"

# 人物保真任务：这些任务必须严格保留参考图里的人物形象（发型/脸型/服装），只改变场景姿势
PERSON_TASKS = {
    "A1_cg_ito_room_scene",
    "A5_cg_hisae_scene",
    "B10_cg_sugihiko_cross",
    "A7_cg_kirie_gallows_scene",
    "B8_cg_unebi_storage",
    "M11_cg_kisarazu_leave_01",
    "nakamori_spr_01",
}
# 含尸体/遗骸的任务：需要「皮肤完整、绝非骷髅、头发保留」对冲指令
DEAD_TASKS = {
    "A6_cg_makkato_dead_scene",
    "A1_cg_ito_room_scene",
    "A4_cg_lake_boat_scene",
    "A5_cg_hisae_scene",
    "A3_cg_ossuary_body",
    "B8_cg_unebi_storage",
    "B10_cg_sugihiko_cross",
    "A7_cg_kirie_gallows_scene",
}
DEAD_FIX = (
    " 尸体处理规范（必须遵守）：遗体身着完整衣物，皮肤完整覆盖、肌肉组织完好、"
    "绝不呈现骷髅骨架，骨骼绝不外露，无 X 光/解剖图效果；头发完整保留（发色按人物设定），"
    "头部若有头发则不得剃光，死亡不是骷髅。"
    " 负面补充：skeleton, exposed bones, skull, bald, hairless, x-ray style, anatomy diagram, horrifying, monster"
)
KEEP_PREFIX = (
    "严格参考所附参考图：第一张参考图是人物基准，图中人物的发型、脸型、五官、"
    "服装款式、服装颜色、配饰必须与参考图人物完全一致，不得改变其外貌与服装；"
    "若附有第二张参考图，则第二张是场景基准，场景的建筑布局、色调、材质、光影氛围"
    "必须以第二张参考图为准（人物除外，人物按第一张基准绘制）；"
    "只把该人物放置到新场景中，改变场景、姿势与构图。"
)

def load_key():
    """从私有凭据文件读 Key（绝不硬编码进脚本）。"""
    with open(KEY_FILE, encoding="utf-8") as f:
        return f.read().strip()

def run_one(t, force=False):
    """调用 agnes_image.py 生成单张，带 429 退避重试。返回文件名或 None（失败）。"""
    out = os.path.join(OUT_DIR, t["name"] + ".png")
    if os.path.exists(out) and not force:
        print(f"[skip] {t['name']} 已存在", flush=True)
        return out
    key = load_key()
    prompt = t["prompt"]
    anchors = [a for a in ANCHORS.get(t["name"], []) if os.path.exists(a)]
    if t["name"] in PERSON_TASKS and anchors:
        # 双锚：第一张人物立绘 + 后续场景 BG，prompt 前缀声明各自基准
        prompt = KEEP_PREFIX + prompt
    if t["name"] in DEAD_TASKS:
        prompt = prompt + DEAD_FIX
    cmd = [
        PY, AGNES_IMAGE,
        "--prompt", prompt,
        "--size", "2K",
        "--ratio", t["ratio"],
        "--out", out,
        "--key", key,
    ]
    for a in anchors:
        cmd += ["--image", a]
    if t["name"] in PERSON_TASKS and not anchors:
        print(f"[warn] {t['name']} 人物保真任务但锚点缺失", flush=True)
    for attempt in range(4):
        print(f"[gen] {t['name']} (attempt {attempt+1}/4)...", flush=True)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=360,
                           encoding="utf-8", errors="replace")
        if r.returncode == 0 and os.path.exists(out):
            print(f"[ok] {t['name']} -> {out}", flush=True)
            return out
        err = (r.stderr or r.stdout or "")[-300:]
        print(f"[retry] {t['name']} 失败: {err}", flush=True)
        if "429" in err or "rate" in err.lower():
            time.sleep(30)  # 限流退避
        else:
            time.sleep(3)
    print(f"[fail] {t['name']} 4 次尝试后仍失败", flush=True)
    return None

if __name__ == "__main__":
    only = None
    force = False
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    if "--force" in sys.argv:
        force = True
    os.makedirs(OUT_DIR, exist_ok=True)
    ok, fail = 0, 0
    for task in TASKS:
        if only and not task["name"].startswith(only.upper()):
            continue
        if os.path.exists(os.path.join(OUT_DIR, task["name"] + ".png")) and not force:
            print(f"[skip-exists] {task['name']}", flush=True)
            ok += 1
            continue
        r = run_one(task, force=force)
        if r:
            ok += 1
        else:
            fail += 1
    print(f"\n===== 完成：成功 {ok} / 失败 {fail} =====", flush=True)
    sys.exit(1 if fail else 0)