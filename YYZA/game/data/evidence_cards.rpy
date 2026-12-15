# -*- coding: utf-8 -*-
# data/evidence_cards.rpy —— 物证卡片定义表（调查阶段体验升级 · MVP）
#   只有"物理感强"的H类物证需要定义卡片；R/U类和纯信息类保持手帐文本列表。
#   物证卡片是线索的可视化呈现，不是物理物品栏——本质还是H/R/U线索管理。
#   关联：design/调查阶段体验升级_信息版道具系统_挂点方案_20260920.md §三
#   调查阶段：物证袋栏显示这些卡片（可点击查看/选中使用/选中组合）
#   调查阶段结束：自动归档到手帐对应分类

init offset = -1

define EVIDENCE_CARDS = {
    # ---- MVP首批：第一天搜查阶段（5张） ----

    "H16": {
        "name": "断头台",
        "card_color": "#3a3a3a",          # 物体类=深灰
        "front_text": "铡刀锋利，却没有任何使用过的痕迹。",
        "back_text": None,                  # 无背面文本则不可翻转
        # 🆕 B-★3 可读物即 UI（2026-10-03）：物主笔记＝警部现场口述转记
        "owner_note": "（辻村警部蹲在铡刀旁看了很久，忽然说：\n"
                      "「第一天我来的时候，它就是这个样子。」\n"
                      "他没再说下去。)",
        "category": "object",
        "usable": True,                     # 可在地狱之门断头台热点上使用（再观察）
        # P0-A 多层描述
        "gated_texts": [
            {"requires": "H18", "text": "（断头台和门上的小孔——位置上有一种诡异的对应关系。透过小孔的视线，正好落在铡刀上。）"}
        ],
        "icon": "ico_h16_guillotine.png",
    },

    "H18": {
        "name": "门上的小孔",
        "card_color": "#4a2f2f",          # 痕迹类=暗红
        "front_text": "门扉上部有一个赤豆大小的孔，贯穿门板。",
        "back_text": None,
        "category": "object",
        "usable": True,                     # 可在地狱之门小孔热点上使用（再窥视）
        # P0-A 多层描述
        "gated_texts": [
            {"requires": "H16", "text": "（再次透过小孔窥视——这次注意到，小孔的高度正好和断头台铡刀的高度一致。这不是巧合。）"}
        ],
        "icon": "ico_h18_keypin.png",
    },

    "H20": {
        "name": "左手的钥匙",
        "card_color": "#4a3f2a",          # 金属类=暖棕
        "front_text": "有马左手握着的钥匙，不知道能开什么锁。",
        "back_text": "（钥匙的齿形很特殊，似乎不是苍鸦城常见的锁。）",
        # 🆕 纸嫁衣借鉴 B-★3「可读物即 UI」（2026-10-03）
        #   语义：owner_note 是**物主笔记**——把"物证怎么被发现的"写成角色手记，
        #   使物证本身成为叙事文本，而非只是"答案容器"。
        #   设计来源：纸嫁衣《谈招阴之物》翻页提示（研究报告 §1.5）
        #   ⛔ 零分母：笔记是叙事，不含额外线索，不影响任何判定。
        "owner_note": "（钥匙柄上刻着一个极小的字，被磨得快看不清了。\n"
                      "像是「御」，又像是「掘」。木更津先生看了很久，没说话。）",
        "category": "object",
        "usable": True,                     # MVP示例：可在地狱之门门锁上使用
        # P0-A 多层描述：持有特定R钥匙后追加的新描述（与手帐追记同构）
        "gated_texts": [
            {"requires": "R01", "text": "（现在想来，这把钥匙出现在有马左手中本身就不自然——他为什么要握着一把打不开任何门的钥匙？）"},
            {"requires": "R09", "text": "（覆灰是伪证——那么真正被擦过的，是这个锁孔。木更津的手，停在锁上很久。）"},
        ],
        "icon": "ico_h20_key.png",
    },

    "H29": {
        "name": "未拆的信",
        "card_color": "#3a3528",          # 文档类=旧纸色
        "front_text": "抽屉里有一只寄给河原町祗圆的信封，未拆。",
        "back_text": "（信封上似乎沾着一点白色粉末。）",
        # 🆕 B-★3 可读物即 UI：物证本身承载提示（⛔ 不拆信、⛔ 不给内容，只给"为什么没拆"的线索）
        "owner_note": "（信封的封口完好。没有被拆开过的痕迹。\n"
                      "寄信人为什么要让这封信保持完整——或者，收信人为什么一直没拆？）",
        "category": "document",
        "usable": True,                      # 可在伊都房间书桌上使用
        # P0-A 多层描述
        "gated_texts": [
            {"requires": "R03", "text": "（河原町祗圆——这个收件地址，和伊都房间书桌最下面那格抽屉里的白色粉末，似乎有某种关联。）"}
        ],
        "icon": "ico_h29_letter.png",
    },

    "H04": {
        "name": "橘核十余粒",
        "card_color": "#3a3a3a",          # body类=深灰
        "front_text": "有马尸体周围有橘核十数粒。",
        "back_text": None,
        "category": "body",
        "usable": True,                     # 可在伊都房间书桌上使用（放回抽屉）
        # P0-A 多层描述
        "gated_texts": [
            {"requires": "R01", "text": "（橘核的数量——十余粒。如果每一粒对应一个时间点，那么地狱之门密室的时间线，似乎能被这些橘核串起来。）"}
        ],
        # 🆕 A08 · 2026-10-13：3D 旋转观察（物证栏选中 →「◆ 旋转观察」→ 全屏播放 360° 旋转视频）
        #   指向物证 CG（视频路径查 EVIDENCE_ROTATE_BY_CG · 单一事实源）
        "rotate_cg": "cg_ev_orange_pips",
        "icon": "ico_h04_seed.png",
    },
    "H48": {
        "name": "遗失的唱片",
        "card_color": "#3a3528",          # 文档/物品类=旧纸色
        "front_text": "LP唱片《死神与少女》——本以为已经遗失，与尸体同时被找到；它已不能再播放。",
        "back_text": None,
        "category": "object",
        "usable": True,                      # 可在日纱自室矮桌上使用
        # P0-A 多层描述
        "gated_texts": [
            {"requires": "H12", "text": "（《死神与少女》那一面朝上，日纱的头就搁在唱片上。）"}
        ],
        "icon": "ico_h48_record.png",
    },
    "H12": {
        "name": "唱片上的头",
        "card_color": "#3a3a3a",
        "front_text": "「日纱」的头被摆在矮桌的LP唱片上；A面《死神与少女》、B面德沃夏克《美国》。",
        "back_text": None,
        "category": "body",
        "usable": True,
        "icon": "ico_h12_head.png",
    },
    "H19": {
        "name": "无暗道",
        "card_color": "#3a3a3a",
        "front_text": "地狱之门无窗，高处有箭眼（人无法通过）；警方确认无暗道。",
        "back_text": None,
        "category": "object",
        "usable": True,
        "icon": "ico_h19_nopassage.png",
    },
    "H30": {
        "name": "垂着额发的用人",
        "card_color": "#3a3a3a",
        "front_text": "额发遮住眉眼；步履与年龄不相称。",
        "back_text": None,
        "category": "body",
        "usable": True,
        "gated_texts": [
            {"requires": "H49", "text": "（凌晨两点——那个时间，用人在做什么？额发下的眼睛，到底看到了什么？）"}
        ],
        "icon": "ico_h30_servant.png",
    },
    "H49": {
        "name": "凌晨两点",
        "card_color": "#3a3528",
        "front_text": "死亡时间＝凌晨两点左右；头被郑重摆在矮桌上。",
        "back_text": None,
        "category": "document",
        "usable": True,
        "gated_texts": [
            {"requires": "H48", "text": "（日纱大约在凌晨两点遇害。《死神与少女》后来被发现垫在头颅下，仅凭这两条线索，无法判断唱片是否在案发时播放。）"}
        ],
        "icon": "ico_h49_twoam.png",
    },
}

# ------------------------------------------------------------------
# 辅助函数：获取当前调查阶段可显示的物证卡片列表
#   只返回：①在EVIDENCE_CARDS中有定义 ②玩家已收集 ③usable=True或可组合的
#   可组合判定：在CLUE_COMBINATIONS中至少有一条组合涉及该线索
# ------------------------------------------------------------------
init python:

    def can_select_evidence(cid):
        """持有并符合物证袋资格；类别筛选只影响列表，不取消已选物证。"""
        if not isinstance(cid, str) or not has(cid):
            return False
        card = EVIDENCE_CARDS.get(cid)
        return bool(card and (card.get("usable", False) or any(
            cid in combo.get("required", []) for combo in CLUE_COMBINATIONS.values())))

    def get_selected_evidence():
        """只读：界面重绘或预测时不得修改存档状态。"""
        cid = getattr(store, "selected_evidence", None)
        return cid if can_select_evidence(cid) else None

    def refresh_hisae_evidence_text_after_load():
        """按旧版原文修正日纱案笔记，保留已持有线索和记录顺序。"""
        meta = getattr(store, "clue_meta", {})
        note = meta.get("U125")
        if note and note.get("text") == "堀井说：唱片中心孔都变形了，放不上唱针——那不是「不能播放」，是被人故意弄坏的。":
            corrected = CLUES_U["U125"]
            note["text"] = corrected["text"]
            note["title"] = corrected["title"]
        for pair, cid, old_text in (
            (("H48", "H49"), "V23", "《死神与少女》的唱片在凌晨两点走到尽头、缓缓停转。日纱的死亡时刻，恰好是最后一个音符落下的瞬间。音乐的终点，被设计成了死亡的信号。"),
            (("H30", "H49"), "V25", "垂着额发、步履与年龄不相称的用人，在凌晨两点——唱片停转、日纱死亡的时刻——就在这层楼。她或许看见了什么；又或许，她看见的远比说出口的多。"),
        ):
            row = meta.get(cid)
            if row and row.get("text") == old_text:
                corrected = EVIDENCE_COMBINATIONS[pair]
                row["text"] = corrected["text"]
                row["title"] = corrected["title"]

    def repair_legacy_spoiler_notes_after_load():
        """Sanitize exact old journal strings without changing collected facts."""
        meta = getattr(store, "clue_meta", {}) or {}
        beats = getattr(store, "notebook_timeline_beats", ()) or ()
        r06 = meta.get("R06")
        if r06 and r06.get("text") == "九桩现场物象对应九部国名系列：每部书对应一位死者。第十部《日本樫鸟之谜》不在现场——那是雾绘的自杀之书。":
            r06["text"] = "墙上能对上的九件物象，对应奎因国名系列的九部作品。木更津提到的《日本樫鸟之谜》是第十部；第十件物象还没有在墙上找到。"
        elif r06 and r06.get("text") == "十部奎因国名系列与死者的系统对应。":
            r06["text"] = CLUES["R06"]["text"]
        # 已完成的旧档持有的是奖励发放时拷贝的文案，不会随推理链配置更新。
        core = meta.get("C_真相核心")
        if core and core.get("text") == "十部比拟、一应俱全的舞台、几十亿分之一的再生——数字不多不少，舞台刚好齐全。这场游戏，是排好的。":
            core["text"] = CLUES_H_NEW["C_真相核心"]["text"]
        repairs = (
            ("H10", "已死一月的多侍摩，头在棺中被斩下；腐烂得异常迟缓。", True, None, CLUES["H10"]["text"]),
            ("H10", "多侍摩棺中被斩首，头经冷冻、腐烂迟缓。", True, None, CLUES["H10"]["text"]),
            ("U53", "多侍摩的头曾被人调包带离畝傍的房间，第四天开棺时却又回到棺内——中间怎么回去的，无人写过。", True, None, CLUES_U["U53"]["text"]),
            ("U62", "万里绘在教堂圣坛桌里捡到一本古书，三根细绳装订，茶色纸上印着拉丁文，无人能读懂内容，木更津收下后再无下文。", True, None, CLUES_U["U62"]["text"]),
            ("U16", "畝傍遇害的那一小时里，香月的动线没有任何第二位证人。", True, None, CLUES_U["U16"]["text"]),
            ("U102", "祖父的遗嘱要在他死后再过五十天才能开封。木更津直说「很奇妙啊」，菅彦也怀疑它和这起案子有关。可直到全书闭幕，那纸遗嘱也没有开封——为何偏要规定五十天，原作未置一词。", True, None, CLUES_U["U102"]["text"]),
            ("H37", "凶手的计划原本是：躯体先被发现——山部修完楼梯未必会去畝傍的房间，储藏室的躯体却必定会在十二点被发现。头先被发现是意外。", True, None, CLUES["H37"]["text"]),
            ("H08", "畝傍：脸涂白粉、死后斩首、躯体在储藏室。", True, None, CLUES["H08"]["text"]),
            ("U78", "雾绘在礼拜堂管风琴前弹奏巴赫《帕萨卡里亚舞曲》；终章坐实她系被嫁祸后，那幕「究竟是何意义」叙述者明问却永不重访，意义悬置。", True, None, CLUES_U["U78"]["text"]),
            ("U93", "服丧的夕颜对深夜来访的香月竭尽全力地说：「……到了明天，一切都会崩塌。」次日，麦卡托死亡。她为何能预先断言，此后再无人提起。",
             has("H13"), CLUES_U["U93"]["text"], None),
            ("U97", "麦卡托提醒香月：「你最好注意一下双胞胎。」事后得知，他说这话时早已撞见湖心的无头尸，却未报警。被追问为何警告，他只答「因为我麦卡托是天才嘛」。警告的依据，原作再未交代。",
             has("H56"), "麦卡托提醒香月：「你最好注意一下双胞胎。」他当时没说原因。", CLUES_U["U97"]["text"]),
            ("U19", "「日纱」遇害的凌晨，香月的动线没有任何第二位证人。", True, None, CLUES_U["U19"]["text"]),
            ("U18", "双胞胎遇害的那一小时里，香月的动线没有任何第二位证人。",
             "d5_lake_window" in beats or has("R17") or has("H52"), "香月曾去湖边。警方尚未公布遇害时段，目前不能据此判断他的不在场证明。", CLUES_U["U18"]["text"]),
        )
        for cid, legacy, revealed, early_text, late_text in repairs:
            row = meta.get(cid)
            if not row:
                continue
            # 旧版曾把哨兵 False 写进 text（见下方守卫）；这里一并救回。
            if row.get("text") != legacy and row.get("text") is not False:
                continue
            replacement = late_text if revealed else early_text
            # False＝该条无对应改写文本（历史哨兵）；⛔ 不能用 `is not None`，
            # 否则会把布尔 False 写进 row["text"]，旧存档手帐显示异常。
            if replacement:
                row["text"] = replacement
                if cid in ("U16", "U53"):
                    row["title"] = CLUES_U[cid]["title"]
                if cid == "H10":
                    row["title"] = CLUES[cid]["title"]
                    if row.get("keywords") == ["斩首", "冷冻", "棺"]:
                        row["keywords"] = list(CLUES[cid]["keywords"])
                if cid == "H08" and row.get("keywords") == ["白粉", "斩首", "储藏室"]:
                    row["keywords"] = list(CLUES["H08"]["keywords"])

    def restore_selected_evidence_after_load():
        store.selected_evidence = get_selected_evidence()

    def get_evidence_bag_items():
        """获取物证袋中应显示的物证卡片ID列表。
        筛选条件：有卡片定义 + 已收集 + (usable=True 或 可参与组合)。
        用于勘验屏底部物证袋栏。
        """
        if not hasattr(store, "collected"):
            return []
        bag = [cid for cid in store.collected if can_select_evidence(cid)]
        # 按类别排序：body(身体相关) → object(物品) → document(文档) → 其他
        cat_order = {"body": 0, "object": 1, "document": 2}
        bag.sort(key=lambda cid: cat_order.get(EVIDENCE_CARDS.get(cid, {}).get("category", ""), 3))
        # 筛选：store.evidence_filter = "all"/"body"/"object"/"document"
        _flt = getattr(store, "evidence_filter", "all")
        if _flt != "all":
            bag = [cid for cid in bag if EVIDENCE_CARDS.get(cid, {}).get("category") == _flt]
        return bag

    def get_evidence_card(cid):
        """获取单张物证卡片定义，无则返回None。"""
        return EVIDENCE_CARDS.get(cid)

    # ------------------------------------------------------------------
    # A08 · 物证 3D 旋转观察（2026-10-13）
    #   两条入口共用本数据与专用通道：
    #     ① 物证栏（勘验屏）：选中带 rotate_cg 的物证 →「◆ 旋转观察」；
    #     ② 剧情插入镜：`call evidence_rotate("<cg>")`（5 处物证 CG 展示点）。
    #   全屏播放 360° 旋转视频；袋内 site=None ⇒ 关闭时不触发收束判定（纯观察，零进度影响）。
    #   🔴 播放范式（2026-10-13 真机实测）：屏内 `add Movie(play=...)` **收不到 "show"
    #     transform 事件 ⇒ 不自播放（V1 实测黑屏）**；必须「手动 renpy.music.play 到专用
    #     movie 通道 ＋ `add Movie(channel=...)` 纯显示」（V2 实测出帧）。
    #   关联：design/art-bible/3D资产需求单_v1_20261004.md §A08
    # ------------------------------------------------------------------
    EV_ROTATE_CHANNEL = "_ev_rotate"

    # 物证 CG 名 → 旋转视频（⭐ 单一事实源；袋内按钮与剧情插入镜都查此表）
    #   对齐依据：美术/苍鸦城 3D 资产_去水印/README_交付说明.md §三（movie_ev_*_rotate ↔ E1~E5）
    EVIDENCE_ROTATE_BY_CG = {
        "cg_ev_ring_shiitsuki": "movie/movie_ev_ring_rotate.webm",
        "cg_ev_brocade_note":   "movie/movie_ev_note_rotate.webm",
        "cg_ev_orange_pips":    "movie/movie_ev_pips_rotate.webm",
        "cg_ev_two_letters":    "movie/movie_ev_letters_rotate.webm",
        "cg_ev_cleaver_weapon": "movie/movie_ev_cleaver_rotate.webm",
    }

    def ensure_rotate_channel():
        """注册旋转观察专用 movie 通道（movie=True ⇒ 帧交由 Movie displayable 渲染）。
        注册参数镜像 Ren'Py Movie.ensure_channel（display/video.py），保证与内建 Movie 行为一致。"""
        try:
            if not renpy.audio.music.channel_defined(EV_ROTATE_CHANNEL):
                renpy.audio.music.register_channel(
                    EV_ROTATE_CHANNEL, renpy.config.movie_mixer, loop=True,
                    stop_on_mute=False, movie=True, framedrop=False, force=True)
        except Exception:
            pass

    def get_rotate_video_by_cg(cg):
        """按物证 CG 名取旋转视频路径；无则 None。"""
        return EVIDENCE_ROTATE_BY_CG.get(cg)

    def get_evidence_rotate_video(cid):
        """按物证卡 id 取旋转视频：卡上 rotate_cg → 视频表；无则 None。"""
        card = EVIDENCE_CARDS.get(cid)
        if not card:
            return None
        video = EVIDENCE_ROTATE_BY_CG.get(card.get("rotate_cg"))
        return video if video and renpy.loadable(video) else None

    def start_rotate_playback(cg):
        """起播旋转视频到专用通道（幂等）。无对应视频返回 False。"""
        _v = EVIDENCE_ROTATE_BY_CG.get(cg)
        if not _v or not renpy.loadable(_v):
            return False
        ensure_rotate_channel()
        try:
            renpy.music.play(_v, channel=EV_ROTATE_CHANNEL, loop=True)
        except Exception:
            return False
        return True

    def stop_rotate_playback():
        """停旋转视频通道（关闭浮层时调用，避免关闭后仍在后台解码）。"""
        try:
            renpy.music.stop(channel=EV_ROTATE_CHANNEL, fadeout=0)
        except Exception:
            pass

    def restore_evidence_rotate_after_load():
        # The overlay is saved, but a cold start may not restore its movie channel.
        closeup = getattr(store, "investigation_closeup", None)
        video = closeup and closeup.get("video")
        if not video:
            return
        for cg, path in EVIDENCE_ROTATE_BY_CG.items():
            if path == video and renpy.loadable(path) and start_rotate_playback(cg):
                return
        # Return to inspection rather than restoring a black overlay.
        stop_rotate_playback()
        store.investigation_closeup = None

    def open_evidence_rotate(cid):
        """袋内：打开物证旋转观察浮层（复用 store.investigation_closeup lightbox 骨架）。
        无 rotate_cg 或起播失败时不动作（防御）。site=None ⇒ 关闭时不判收束。"""
        if not can_select_evidence(cid):
            return
        card = EVIDENCE_CARDS[cid]
        _cg = card.get("rotate_cg")
        if not _cg or not start_rotate_playback(_cg):
            return
        _cap = card.get("name") or "一件物证"
        _san = globals().get("hs_player_title")
        store.investigation_closeup = {
            "site": None,
            "video": EVIDENCE_ROTATE_BY_CG.get(_cg),
            "caption": _san(_cap) if callable(_san) else _cap,
        }

# ------------------------------------------------------------------
# 现场物证组合表（2026-09-20 · 打磨5）
#   与手帐推理拼图 CLUE_COMBINATIONS（H中文ID→R钥匙、受P0-3静默锁定）严格分离：
#   本表只在勘验屏物证袋内生效，两张编号物证关联 → 产出一条 U 类「现场洞察」，
#   静默入手帐，不投放R钥匙、不影响层判定、不做错误提示（失败无声，防穷举）。
#   键为 sorted tuple（无序），try_combine_evidence 据此匹配。
#   时序纪律：每组两张物证必须在同一可达搜查阶段都能收集（见各组注释）。
#   🔴 2026-09-27 U 编号空间对账修复：产出 id 由 **U20–U25 → V20–V25**——
#     原 U20–U25 与 **AI 对话 scripted 线索**（`clues.rpy` CLUES_U，U20–U50）**撞号**
#     （同一 game id 两套含义 → `add_clue` 的 `clue_meta[cid]` 后写覆盖、手帐条目含义翻面）。
#     ⛔ `category` 仍**显式 = "U"**（手帐 U 页不变）；仅 id 前缀改 V（= 现场洞察）。见看板 §二百〇一。
# ------------------------------------------------------------------
define EVIDENCE_COMBINATIONS = {
    # === 地狱之门（d1搜查阶段：H16/H18/H19勘验屏收集，H20初勘已持有）===
    ("H16", "H18"): {
        "result": "V20",
        "title": "窥视孔对准的位置",
        "insight": "（透过门上的小孔，恰好能看见断头台。）",
        "text": "门上小孔的高度与角度，正对着室内的断头台。俯身窥视时，铡刀的位置一览无余——这道孔，仿佛是为了让人「看见死亡」而特意留下的。",
    },
    ("H19", "H20"): {
        "result": "V21",
        "title": "反锁的密室",
        "insight": "（钥匙在死者手中，屋里又没有暗道——门是从里面锁上的。）",
        "text": "华丽的钥匙攥在死者左手，四壁敲遍也没有暗道，箭眼高在七八米处人无法通过。唯一的出口是那扇门，而它从内部反锁。凶手杀人之后，是如何从这间反锁的石室里消失的？",
    },
    ("H16", "H19"): {
        "result": "V24",
        "title": "从正门离开的人",
        "insight": "（凶器在室内，却没有暗道——凶手是从正门走出去的。）",
        "text": "断头台就摆在石室里，铡刀角度异常；而室内不存在任何暗道。既然无处遁形，凶手只能是从正门离开，再从外部把现场做成一间密室。",
    },
    # === 日纱自室（d6搜查阶段：H12/H30/H48/H49均在本现场勘验屏收集）===
    ("H12", "H48"): {
        "result": "V22",
        "title": "盛着头颅的唱片",
        "insight": "（失踪的唱片，最终垫在了日纱的头颅下。）",
        "text": "从有马房间、又从「我」屋里消失的那张唱片，此刻在日纱自室的矮桌上，A面朝上承着头颅。它没有遗失——被凶手一路带到了这里，当成了盛放头颅的盆。",
    },
    ("H48", "H49"): {
        "result": "V23",
        "title": "唱片与案发时间",
        "insight": "（能确定的是日纱约在凌晨两点遇害，不是唱片在那时停了下来。）",
        "text": "日纱约在凌晨两点遇害。《死神与少女》的唱片被找到时垫在头颅下，但它在案发时是否播放、何时停止，都不能从眼前的摆放推定。",
    },
    ("H30", "H49"): {
        "result": "V25",
        "title": "额发后的眼睛",
        "insight": "（那个垂着额发的用人，凌晨两点左右在哪里？）",
        "text": "我记得那个用人垂着额发，步履与年龄不相称。日纱约在凌晨两点遇害，但她当时身在何处，又是否看见了什么，还得另外查证。",
    },
}
