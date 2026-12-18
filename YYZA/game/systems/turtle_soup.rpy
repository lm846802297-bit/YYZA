# ============================================================================
# systems/turtle_soup.rpy —— 对 U 谜团自由提问（海龟汤，重做版 2026-10-03）
# ----------------------------------------------------------------------------
# 手册 §7.7 规格：U 谜团的"自由调查"入口——对每条 U 从预设问句库提问，
#   系统只回 是 / 否 / 无关 / 无法回答。问句库覆盖不到的脑洞，给香月一句
#   "没人能回答这个"（不代劳也不假装全知）。
# ⛔ 设计要点（圣经 §1.7 留白条款）：
#   · "无法回答" 的比例本身在传达理性边界——有些谜题，这本圣经也回答不了。
#   · 只答事实层问题；不判凶手、不替玩家下归因结论。
#   · 数据源 = data/clues.rpy CLUES_U（U01-U19／U53-U56 可选条目，本作真实现象）。
#   · 原 generic 壳（"半夜的钢琴声/隔壁凶案现场"）已废弃。
# ============================================================================
init offset = -3


# ============================================================================
# 数据：海龟汤题库（情景取自 CLUES_U 真实条目）
#   answer 取值：是 / 否 / 无关 / 无法回答
# ============================================================================
define TURTLE_SOUPS = {
    "U11": {
        "title": "时间轴上的空白",
        "scenario": "香月的动线，在每一起命案时段都是空白；且没有第二位证人。",
        "questions": [
            {"q": "命案发生时，香月在洋馆里吗？", "answer": "是"},
            {"q": "有第二个人能证明他当时的位置吗？", "answer": "否"},
            {"q": "香月自己记得当时在做什么吗？", "answer": "是"},
            {"q": "这份空白，是香月刻意留下的吗？", "answer": "无法回答"},
            {"q": "空白的那段时间里，发生过另一起事件吗？", "answer": "无关"},
            {"q": "他当时是一个人吗？", "answer": "无法回答"},
        ],
    },
    "U14": {
        "title": "黑色的旅行包",
        "scenario": "畝傍遇害的上午，静马背着一个黑色旅行包走上二楼，未作任何说明。",
        "questions": [
            {"q": "旅行包是静马自己的吗？", "answer": "是"},
            {"q": "包里装的是尸体相关的东西吗？", "answer": "无法回答"},
            {"q": "静马上楼后，畝傍还活着吗？", "answer": "是"},
            {"q": "他下楼时包还在吗？", "answer": "无法回答"},
            {"q": "这个包和畝傍的死有关吗？", "answer": "无法回答"},
            {"q": "包里装着书吗？", "answer": "无关"},
        ],
    },
    "U01": {
        "title": "痛哭过度",
        "scenario": "日纱为双胞胎痛哭过度。",
        "questions": [
            {"q": "她哭的是双胞胎本人吗？", "answer": "是"},
            {"q": "这场痛哭，是一场表演吗？", "answer": "无法回答"},
            {"q": "哭过之后，她的行为有变化吗？", "answer": "是"},
            {"q": "她认识的双胞胎，是姐妹两人吗？", "answer": "无关"},
            {"q": "过度——是因为她比旁人知道得更多吗？", "answer": "无法回答"},
        ],
    },
    "U07": {
        "title": "歪斜的肖像画",
        "scenario": "楼梯平台那幅肖像画，水平微歪。",
        "questions": [
            {"q": "画是原本就挂歪的吗？", "answer": "是"},
            {"q": "画后面藏着东西吗？", "answer": "无法回答"},
            {"q": "有人动过它吗？", "answer": "无法回答"},
            {"q": "画上画的是今镜家的人吗？", "answer": "是"},
            {"q": "歪斜的角度，指向某个房间吗？", "answer": "无关"},
        ],
    },
    "U02": {
        "title": "白色粉末",
        "scenario": "委托信信封上残留的白色粉末。",
        "questions": [
            {"q": "粉末在信封的表面吗？", "answer": "是"},
            {"q": "粉末来自这栋宅邸内部吗？", "answer": "是"},
            {"q": "粉末是某种药物的残留吗？", "answer": "无法回答"},
            {"q": "寄信人手上沾着粉末吗？", "answer": "无法回答"},
            {"q": "粉末与命案直接相关吗？", "answer": "无法回答"},
        ],
    },
    "U13": {
        "title": "楼梯的时刻",
        "scenario": "日纱说，山部从九点五十分开始修理楼梯的扶手。",
        "questions": [
            {"q": "山部确实在修扶手吗？", "answer": "是"},
            {"q": "修到一半时，他离开过吗？", "answer": "无法回答"},
            {"q": "九点五十分这个时间，是日纱唯一在场的证词吗？", "answer": "是"},
            {"q": "扶手被破坏过吗？", "answer": "是"},
            {"q": "修理声能盖住其他动静吗？", "answer": "无关"},
        ],
    },
    "U15": {
        "title": "看漏的人",
        "scenario": "山部记得住上下楼的每一个人——木更津却说，他可能漏掉了一个人。",
        "questions": [
            {"q": "山部在案发时段一直在楼下守着吗？", "answer": "是"},
            {"q": "有人比他更清楚谁经过吗？", "answer": "无法回答"},
            {"q": "漏掉的那个人，是从他眼皮底下过去的吗？", "answer": "是"},
            {"q": "漏掉的人是凶手吗？", "answer": "无法回答"},
            {"q": "山部的记性本身可靠吗？", "answer": "是"},
        ],
    },
    "U55": {
        "title": "入殓所的钥匙",
        "scenario": "菅彦主动说：「我叫人把入殓所的钥匙拿来。」",
        "questions": [
            {"q": "钥匙是菅彦主动提议要拿的吗？", "answer": "是"},
            {"q": "入殓所里放着尸体吗？", "answer": "是"},
            {"q": "钥匙平时由菅彦保管吗？", "answer": "无法回答"},
            {"q": "他是想帮众人验尸吗？", "answer": "无法回答"},
            {"q": "钥匙只有一把吗？", "answer": "无关"},
        ],
    },
    "U57": {
        "title": "蓝色麦秆帽",
        "scenario": "一顶无人认领的蓝色麦秆帽在中庭里随风翻滚，最后隐入梧桐之绿。",
        "questions": [
            {"q": "帽子的主人在这栋宅邸里吗？", "answer": "是"},
            {"q": "主人还活着吗？", "answer": "无法回答"},
            {"q": "帽子是案发时才出现的吗？", "answer": "无法回答"},
            {"q": "帽子是故意留下的吗？", "answer": "无法回答"},
            {"q": "帽子是今镜家人的吗？", "answer": "无法回答"},
        ],
    },
    "U60": {
        "title": "方花格手帕",
        "scenario": "有马的衣袋里有一块方花格的手帕——与木更津、辻村使用的素色手帕不同，是全书唯一写明具体花纹的随身物。",
        "questions": [
            {"q": "手帕是有马本人的吗？", "answer": "无法回答"},
            {"q": "手帕是女性送的礼物吗？", "answer": "无法回答"},
            {"q": "衣袋里的手帕是案发前就在的吗？", "answer": "是"},
            {"q": "花纹与宅邸里某处装饰呼应吗？", "answer": "无关"},
            {"q": "手帕与有马的死有关吗？", "answer": "无法回答"},
        ],
    },
    "U16": {
        "title": "畝傍案的那一小时",
        "scenario": "畝傍遇害的那一小时里，香月的动线没有任何第二位证人。",
        "questions": [
            {"q": "那一小时里，洋馆还有其他人在吗？", "answer": "是"},
            {"q": "畝傍是独自待在房里的吗？", "answer": "是"},
            {"q": "香月事后能说明自己那一小时在哪吗？", "answer": "是"},
            {"q": "这一小时和另外几起命案的空白是同一段吗？", "answer": "否"},
            {"q": "香月那小时的空白，是有人刻意抹去的吗？", "answer": "无法回答"},
            {"q": "畝傍的死法，和前面伊都案一样吗？", "answer": "否"},
        ],
    },
    "U17": {
        "title": "午夜的走廊",
        "scenario": "静马遇害的那个小时，香月的动线没有任何第二位证人。",
        "questions": [
            {"q": "静马遇害发生在深夜吗？", "answer": "是"},
            {"q": "走廊上当时只有静马一人吗？", "answer": "是"},
            {"q": "香月当时在走廊附近吗？", "answer": "无法回答"},
            {"q": "静马曾与香月有过争执吗？", "answer": "是"},
            {"q": "这小时空白与畝傍案空白完全一样吗？", "answer": "否"},
            {"q": "静马是被缢杀的吗？", "answer": "否"},
        ],
    },
    "U18": {
        "title": "湖上的沉默",
        "scenario": "双胞胎遇害的那一小时里，香月的动线没有任何第二位证人。",
        "questions": [
            {"q": "双胞胎是在湖边遇害的吗？", "answer": "是"},
            {"q": "她们是被同一人所杀吗？", "answer": "无法回答"},
            {"q": "姐妹两人死在同一地点吗？", "answer": "是"},
            {"q": "香月事后到过湖边吗？", "answer": "是"},
            {"q": "湖上当时有别的小船吗？", "answer": "无法回答"},
            {"q": "她们的死，与麦卡托的提醒有关吗？", "answer": "无关"},
        ],
    },
    "U19": {
        "title": "凌晨的宅邸",
        "scenario": "案发当夜，目前没有独立证人能证实香月在相关时段的行踪。",
        "questions": [
            {"q": "当时已有证人证实香月的行踪吗？", "answer": "否"},
            {"q": "遇害的是宅邸里的女性吗？", "answer": "是"},
            {"q": "香月那时醒着吗？", "answer": "无法回答"},
            {"q": "凶手是翻窗离开的吗？", "answer": "无关"},
            {"q": "香月当时一直待在房间里吗？", "answer": "无法回答"},
            {"q": "没有独立证人就等于香月作案了吗？", "answer": "否"},
        ],
    },
    "U56": {
        "title": "二选一的猜想",
        "scenario": "香月听完木更津谈恐吓信，在心里猜想凶手是静马或菅彦；木更津随即说，事情没有这么简单。",
        "questions": [
            {"q": "香月把这句猜想当众说出来了吗？", "answer": "否"},
            {"q": "木更津认可这个猜想已能锁定凶手吗？", "answer": "否"},
            {"q": "在香月心里，静马是怀疑对象之一吗？", "answer": "是"},
            {"q": "这段对话已经证明静马寄出了恐吓信吗？", "answer": "否"},
            {"q": "菅彦自己承认是凶手吗？", "answer": "否"},
            {"q": "真正的凶手，就在这两人之中吗？", "answer": "无法回答"},
        ],
    },
    "U12": {
        "title": "醒着的夜",
        "scenario": "案发之夜，香月自称到四点仍未入睡——却无人能证明他当时在何处。",
        "questions": [
            {"q": "香月说的「到四点没睡」，是他自己的说法吗？", "answer": "是"},
            {"q": "那晚有人亲眼见过深夜的香月吗？", "answer": "否"},
            {"q": "香月说自己当时在房间里吗？", "answer": "是"},
            {"q": "他的房间与命案现场相邻吗？", "answer": "无关"},
            {"q": "他说的是实话吗？", "answer": "无法回答"},
            {"q": "这一夜的空白，属于动线空白的哪一起案子？", "answer": "无法回答"},
        ],
    },
    "U53": {
        "title": "棺中的疑问",
        "scenario": "第四天开棺，多侍摩的头在棺内。开棺所见不能说明，它此前是否被移出过棺材。",
        "questions": [
            {"q": "仅凭开棺所见，能确认此前发生过调包吗？", "answer": "否"},
            {"q": "第四天开棺的人，看见头在棺内吗？", "answer": "是"},
            {"q": "有人目击过它被移出或放回吗？", "answer": "无法回答"},
            {"q": "带离头颅的人，与放回者是同一人吗？", "answer": "无法回答"},
            {"q": "这件事与某起命案直接相关吗？", "answer": "无法回答"},
            {"q": "棺材中途被打开过吗？", "answer": "无法回答"},
        ],
    },
    "U54": {
        "title": "一天三次",
        "scenario": "宫古说，储藏室一天要去三次；这天她也和往常一样去取食物。",
        "questions": [
            {"q": "一天三次是宫古自己说的吗？", "answer": "是"},
            {"q": "这天的行程与平日相同吗？", "answer": "是"},
            {"q": "她去储藏室是为了取食物吗？", "answer": "是"},
            {"q": "有人同行或撞见过她吗？", "answer": "无法回答"},
            {"q": "储藏室与案发地点相邻吗？", "answer": "无关"},
            {"q": "她的话本身可靠吗？", "answer": "无法回答"},
        ],
    },
    "U03": {
        "title": "随身文库本",
        "scenario": "香月随身带《荷兰鞋之谜》文库本。",
        "questions": [
            {"q": "书是香月自己买的吗？", "answer": "是"},
            {"q": "他随身带着这本书吗？", "answer": "是"},
            {"q": "《荷兰鞋之谜》是推理小说吗？", "answer": "是"},
            {"q": "书里有他做的批注吗？", "answer": "无法回答"},
            {"q": "这本书与案件有关吗？", "answer": "无关"},
        ],
    },
    "U04": {
        "title": "没有回头",
        "scenario": "「我没有回头。」",
        "questions": [
            {"q": "这句话是香月说的吗？", "answer": "是"},
            {"q": "他说这话时，正在离开某个现场吗？", "answer": "是"},
            {"q": "身后有人喊他吗？", "answer": "无法回答"},
            {"q": "不回头是因为害怕看到什么吗？", "answer": "无法回答"},
            {"q": "后来他后悔没有回头吗？", "answer": "无关"},
        ],
    },
    "U05": {
        "title": "知情不报",
        "scenario": "「我一开始就知道你的真实身份。」",
        "questions": [
            {"q": "这句话是对香月说的吗？", "answer": "是"},
            {"q": "说话的人知道香月的真实身份吗？", "answer": "是"},
            {"q": "这个身份与今镜家有关吗？", "answer": "是"},
            {"q": "说话的人一直隐瞒着这件事吗？", "answer": "是"},
            {"q": "说破之后，两人的关系改变了吗？", "answer": "无法回答"},
        ],
    },
    "U06": {
        "title": "正好就在",
        "scenario": "咖啡馆的「正好就在」。",
        "questions": [
            {"q": "「正好就在」是某人的证词吗？", "answer": "是"},
            {"q": "说的是案发时段某人的位置吗？", "answer": "是"},
            {"q": "证词提到咖啡馆有人在场吗？", "answer": "是"},
            {"q": "「正好」是巧合还是安排好的？", "answer": "无法回答"},
            {"q": "这句话能证明不在场吗？", "answer": "无法回答"},
        ],
    },
    "U08": {
        "title": "身手不相称",
        "scenario": "日纱的身手，与她的年龄并不相称。",
        "questions": [
            {"q": "日纱的实际年龄很大吗？", "answer": "无法回答"},
            {"q": "她的身手更像年轻人吗？", "answer": "是"},
            {"q": "她曾当众展示过身手吗？", "answer": "无法回答"},
            {"q": "身手与她的帮佣身份不符吗？", "answer": "是"},
            {"q": "这身手能解释某些案件手法吗？", "answer": "无关"},
        ],
    },
    "U51": {
        "title": "理想主人公",
        "scenario": "「初出茅庐的推理小说家——我，和我小说中的理想主人公近似的他——木更津。」",
        "questions": [
            {"q": "香月是推理小说家吗？", "answer": "是"},
            {"q": "木更津与香月小说里的主人公相似吗？", "answer": "是"},
            {"q": "这个相似是巧合吗？", "answer": "无法回答"},
            {"q": "香月笔下的主人公是照自己写的吗？", "answer": "无关"},
            {"q": "木更津知道这件事吗？", "answer": "无法回答"},
        ],
    },
    "U52": {
        "title": "靠的根本不是推理",
        "scenario": "木更津在门厅看见人头后说：「很遗憾，靠的根本不是推理。」",
        "questions": [
            {"q": "人头出现在门厅吗？", "answer": "是"},
            {"q": "木更津看见的是今镜家死者的头吗？", "answer": "是"},
            {"q": "「靠的不是推理」——靠的是什么呢？", "answer": "无法回答"},
            {"q": "他这句话是说给在场的谁听的吗？", "answer": "是"},
            {"q": "这句话暗示破案另有他途吗？", "answer": "无关"},
        ],
    },
    "U59": {
        "title": "耗尽的灯油",
        "scenario": "地狱之门内唯一的那盏油灯，灯油已经耗尽。",
        "questions": [
            {"q": "这盏灯是室内的常明灯吗？", "answer": "是"},
            {"q": "灯油耗尽说明此前有人点过很久吗？", "answer": "是"},
            {"q": "灯是谁点燃的？", "answer": "无法回答"},
            {"q": "灯油是故意耗尽不换的吗？", "answer": "无法回答"},
            {"q": "黑暗里有别的光源吗？", "answer": "无关"},
        ],
    },
}


# ============================================================================
# 状态：当前海龟汤
# ============================================================================
default current_soup = None
default current_soup_questions = []


# ============================================================================
# Screen：海龟汤主界面
# ============================================================================
screen turtle_soup_screen():
    modal True
    zorder 250
    key "K_ESCAPE" action Hide("turtle_soup_screen")

    add Solid("#0a0a0a", xysize=(config.screen_width, config.screen_height))

    $ _ts = float(getattr(preferences, "text_size_scale", 1.0) or 1.0)
    $ _title_fs = max(min(int(24 * _ts), 30), 20)
    $ _body_fs = max(min(int(16 * _ts), 21), 15)
    $ _small_fs = max(min(int(13 * _ts), 18), 13)
    $ _panel_w = int(max(820, min(1180, config.screen_width * 0.86)))

    frame:
        xalign 0.5
        yalign 0.5
        xsize _panel_w
        ymaximum 980
        background Solid("#17130e")
        padding (28, 24)

        vbox:
            xfill True
            spacing 12

            if current_soup and current_soup in TURTLE_SOUPS:
                $ soup_data = TURTLE_SOUPS[current_soup]
                $ _questions = list(soup_data.get("questions", []) or [])
                $ _q_rows = [_questions[_i:_i + 2] for _i in range(0, len(_questions), 2)]
                $ _q_full_w = _panel_w - 84
                $ _q_half_w = int((_q_full_w - 10) / 2)

                text "对未解之物提问 · [soup_data['title']]":
                    xfill True
                    size _title_fs
                    color "#f3e2bc"
                    bold True

                add Solid("#b8924a"):
                    xsize 300
                    ysize 1

                text "只能问是／否的问题。有些问题——没有人能回答。":
                    xfill True
                    size _small_fs
                    color "#9d8b6f"

                # 情景描述：限高内部滚动，长情景不再把问题按钮挤出屏幕。
                frame:
                    xfill True
                    background Solid("#241f14")
                    padding (18, 14)

                    vbox:
                        xfill True
                        spacing 6
                        text "情景":
                            size _small_fs
                            color "#b8924a"
                            bold True
                        viewport:
                            xfill True
                            yfill False
                            ymaximum 132
                            mousewheel True
                            draggable True
                            vbox:
                                xfill True
                                text "[soup_data['scenario']]":
                                    xfill True
                                    size _body_fs
                                    color "#f3e2bc"
                                    line_spacing 5

                # 已问问题列表
                frame:
                    xfill True
                    background Solid("#1c1814")
                    padding (18, 14)

                    vbox:
                        xfill True
                        spacing 8
                        text "问过的问题":
                            size _small_fs
                            color "#b8924a"
                            bold True
                        if current_soup_questions:
                            viewport:
                                xfill True
                                yfill False
                                ymaximum 238
                                mousewheel True
                                draggable True
                                vbox:
                                    xfill True
                                    spacing 7
                                    for q in current_soup_questions:
                                        frame:
                                            xfill True
                                            background Solid("#241f14")
                                            padding (11, 9)
                                            text "· [q['q']] → [q['a']]":
                                                xfill True
                                                size _body_fs
                                                color "#f3e2bc"
                                                line_spacing 4
                        else:
                            text "还没问过——从下面选一个问题。":
                                xfill True
                                size _small_fs
                                color "#7d715f"

                # 可问问题：两列自适应换行；问题很多时在固定区域内滚动。
                frame:
                    xfill True
                    background Solid("#241f14")
                    padding (14, 12)

                    vbox:
                        xfill True
                        spacing 8
                        text "可以问":
                            xfill True
                            size _small_fs
                            color "#b8924a"
                        if _q_rows:
                            vbox:
                                xfill True
                                spacing 8
                                for _q_row in _q_rows:
                                    hbox:
                                        xfill True
                                        spacing 10
                                        for q in _q_row:
                                            button:
                                                xsize (_q_half_w if len(_q_row) == 2 else _q_full_w)
                                                action Function(ask_soup_question, q["q"], q["answer"])
                                                background Solid("#342d20")
                                                hover_background Solid("#4a3d22")
                                                padding (12, 10)
                                                text q["q"]:
                                                    xfill True
                                                    size _small_fs
                                                    color "#f3e2bc"
                                                    line_spacing 3
                        else:
                            text "暂时没有可问的问题。":
                                xfill True
                                size _small_fs
                                color "#7d715f"
            else:
                text "这里暂时没有可展开的追问。":
                    xfill True
                    size _body_fs
                    color "#9d8b6f"

            # ⛔ 2026-10-06 真机探针实锤：show_screen 模式下 Return() 不 dismiss 屏（会卡死），
            #   正解用 Hide() 对称关闭（open_turtle_soup 用 renpy.show_screen 打开）。
            textbutton "合上":
                action Hide("turtle_soup_screen")
                xalign 1.0
                text_color "#c9b47a"
                text_hover_color "#f3e2bc"
                text_size _small_fs


# ============================================================================
# 函数：提问
# ============================================================================
init python:
    def open_turtle_soup(soup_id):
        """打开一条 U 的海龟汤提问屏。"""
        global current_soup, current_soup_questions
        current_soup = soup_id
        current_soup_questions = []
        renpy.show_screen("turtle_soup_screen")

    def ask_soup_question(q_text, q_answer):
        """记一条提问（幂等：同一问题只记一次）。"""
        global current_soup_questions
        if not any(x["q"] == q_text for x in current_soup_questions):
            current_soup_questions.append({"q": q_text, "a": q_answer})

    def soup_answer_for(question):
        """外部取单条回答（供手帐详情页直接显示）。"""
        for data in TURTLE_SOUPS.values():
            for q in data["questions"]:
                if q["q"] == question:
                    return q["answer"]
        return "无法回答"
