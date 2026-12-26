# -*- coding: utf-8 -*-
# ============================================================================
# systems/hypothesis_system.rpy —— 解答假设系统（手帐新玩法页 · 2026-09-29）
# ----------------------------------------------------------------------------
# 数据源：data/solution_cards.rpy（SOLUTION_CARDS，348 张解答假设卡）。
# 消费方：screens/hypothesis_ui.rpy（hypothesis_panel）＋ systems/notebook_3d.rpy
#   （「假设」条件页入口，照「推理链」迁挂模式）。
#
# API 契约（HSYS-01 任务书，严格遵守）：
#   default hs_results = {}   runtime：sid → "rejected"/"partial"/"verified"/"thought"
#   hs_visible(sid)      → bool（⛔ 卡不可见；layer>0 层门控）
#   hs_drive_state(sid)  → "full"/"partial"/"none"（drive 空也算 none）
#   hs_submit(sid)       → dict(result=…, text=…)，写入 hs_results[sid]。
#                          ⛔ 纯函数式判定：只读写 hs_results，不动其他系统状态
#                          （不加线索、不加经验、不碰 persistent）。
#   hs_stats()           → dict(total/visible/submitted/rejected/verified)
#   hs_cases()           → ["U1"…"U7","P"]（去重排序，U 系在前 P 在后）
#
# 辅助（非契约内，UI/接线用）：
#   hs_has_any()         → 手帐「假设」页是否存在（有可见卡或有提交记录）
#   hs_escape(s)         → 卡面文本展示净化（防插值/文本标签注入＋清 ** 标记）
#   hs_submit_ui(sid)    → UI 提交包装（吞掉返回值——⛔ Function action 返回
#                          非 None 会结束当前交互，见 notebook_3d 翻页同款教训）
# ============================================================================

# ---- 提交结果（存内；sid → "rejected"/"partial"/"verified"/"thought"）----
default hs_results = {}

# ---- 重提次数（联动级别 3·B.5 第二份收据；sid → 已否后再次提交的次数）----
default hs_retries = {}

# ---- 渐进式反证揭示计数（sid → 已揭示反证条数）----
#   每次提交 +1（仅 rejected 态递增），上限为 rebuttals 列表长度。
#   不持久化——每次 run 从 0 开始，玩家必须每次 playthrough 重新「撞」出全部反证。
default hs_reveal_count = {}

# ---- 同案并读：同案同族已提交的被驳卡片对（运行时计算）----
#   不存固定对——运行时扫描 hs_results，按 (case, family) 分组，
#   组内 >=2 张 rejected 卡即标记并读。零硬编码，随卡库自动扩展。

# ---- 推理链联动通知标记 ----
default hs_chain_link_toast = False

# ---- 组合推理模式 ----
default hs_combo_mode = False       # 组合模式开关
default hs_combo_sel = []           # 组合模式下已选卡
default hs_combo_result = None      # 组合提交结果

# ---- 推理成就 ----
default hs_achievements = {}        # achievement_id → True
default hs_achievement_toast = ""   # 当前显示的成就文本

# ---- 排除三态（Portopia 借鉴 §1 · 2026-10-10 P1）----
#   sid → "excluded" / "revisited"；缺省键＝"alive"（伪解仍立着）。
#   · excluded：玩家亲手提交被现象层驳回（hs_submit_ui rejected 分支标记）。
#   · revisited：更高周目达成对应层门后翻转（hs_mark_revisited()；
#     D-20 P3 特例＝L4 解锁）。卡片**不删不藏**（伪解答库 §六 纪律 3：
#     二周目重读被推翻的卡，追记浮现而非消失）。
#   ⛔ 纪律（与 hs_reflect_fired 同口径）：per-run 运行时台账，不持久化；
#     只写现象层标记，不写结论；⛔ 不影响 hs_submit 判定（排除是读法，
#     不是证据——重提仍按现行 hs_submit 判定，零行为变化）。
default hs_excluded = {}

# ---- 侦探风格 ----
default hs_style_label = ""
default hs_style_desc = ""

# ---- 假设共振 ----
default hs_resonance_triggered = {}   # case_id → True
default hs_resonance_toast = ""       # 当前共振通知文本

# ---- 推理时间线（P0 #10）----
default hs_timeline = []              # 时间线列表：[{order, sid, title, result, case}]
default hs_timeline_mode = False      # 时间线模式开关

# ---- 推理笔记自动生成（P0 #12）----
default hs_case_notes = {}            # case_id → 推理摘要文本（提交率≥80%时自动生成）
default hs_notes_mode = False          # 推理笔记模式开关

# ---- 假设残响（P1 #13）----
default hs_resonance_quotes = []      # 已引用过的卡 sid 列表（防重复引用同一卡）
default hs_resonance_show_timer = 0   # 残响显示计时器（0=不显示）
default hs_resonance_text = ""        # 当前显示的残响文本

# ---- 终局推理回放（P1 #14）----
default hs_replay_mode = False        # 推理回放模式开关

# ---- AI角色反应（P1 #15）----
default hs_style_reaction = ""        # 当前显示的AI反应文本

# ---- 案件关联图（P2 #16）----
default hs_graph_mode = False         # 关联图模式开关

# ---- 手帐回响页（P2 #18）----
default hs_echo_mode = False          # 回响页模式开关

# ---- 推理速度追踪（P2 #20）----
default hs_speed_records = []         # 速度记录列表：[{sid, ts}]（ts = time.time()）

# ---- 推理复盘路线图（P3 #24）----
default hs_route_mode = False         # 路线图模式开关

# ---- 推理→线索反馈（跨系统 A·2026-09-29）----
#   玩家首次驳回 ⭕ 伪解卡时，按下方映射发放「推理反思型」奖励线索。
#   幂等：每张 sid 只触发一次（由 hs_reflect_fired 记帐）。
default hs_reflect_fired = {}         # sid → True（本 run 已发过）

# ---- AI 对话→推理反馈（跨系统 C'·2026-09-29 双向闭环）----
#   玩家在 AI 对话中命中带 reflection_clue 字段的 KG 条目 → 发放对应 C_ 反思线索。
#   台账键为 KG id（如 "KG_shizuma_002"），与 hs_reflect_fired（键为 sid）互不干扰。
default hs_ai_reflect_fired = {}      # kg_id → True（本 run 该 KG 已发过）

init python:
    import time as _hs_time
    from functools import lru_cache

    # ================================================================
    # 推理→线索反馈（跨系统 A·2026-09-29）
    # ---------------------------------------------------------------
    # sid → 首次驳回时发放的 C_ 奖励线索 ID。
    # 原则：只挑 ⭕ 伪解卡的"最具代表性"分支——每张卡有"最亮的一个
    # 反证洞察"，把它升格成一条现象层观察，供手帐沉淀。
    # 未列出的卡：首次驳回不发奖励（避免奖励泛滥稀释意义）。
    # ================================================================
    REASON_REFLECTION_MAP = {
        # U1 第一案（伊都／有马之死）
        "U1-A4": "C_丝线被橘核替换",     # 丝线机关说 → 真正穿过去的东西
        "U1-A6": "C_门的真相",           # 门没锁 → 你以为的密室
        "U1-B2": "C_凶器另有其人",       # 断头台凶器 → 凶器另有其人
        "U1-B4": "C_事后布置的时间",     # 死后斩首 → 是活体
        "U1-C3": "C_甲胄指纹的擦除者",   # 门把手指纹仅二人 → 凶手擦除者
        "U1-C9": "C_不在场的不在场",     # 二信同时送到＝同一人 → 位置伪造
        "U1-W4": "C_密室的方向",         # 密室纯属偶然 → 房间的东西锁着整个宅子
        # U2 畝傍案
        "U2-E7": "C_凶器错位的记忆",     # 山部看漏 → 布置的视线
        # U3 静马案
        "U3-E1": "C_第一发现人的第一手", # 静马案关键疑点 → 第一发现人是当事人
        # P 系列（元层·叠加解）
        "P-P3":  "C_动机之下的动机",     # 椎月执行解 → 动机之下的动机
        "P-P5":  "C_伪解答的反向价值",   # 木更津代言 → 被驳的伪解也有价值
        "P-P7":  "C_推理的盲点",         # 累积模仿解 → 从错误假设开始推
        "P-P8":  "C_真相的多面",         # 首身二次错置 → 真相的多面
        "P-P11": "C_推理的自我怀疑",     # 香月无辜反解 → 你的推理是被更大推理包住
    }

    def hs_reflect_on_rejection(sid):
        """推理→线索反馈（跨系统 A·2026-09-29）。

        由手帐提交动作在驳回或已识破专用陷阱时调用。
        条件：
          1. 卡在此 REASON_REFLECTION_MAP 中
          2. hs_reflect_fired[sid] 未置位（本 run 只发一次，跨存档也不记）
          3. 目标线索未持有（幂等）
        行为：add_clue(cid, silent=True) —— silent 避免弹提示打扰，
              但 clue_order 会追加，玩家在手帐「案件线索」栏可见。
        返回：发放的线索 cid（str）或 ""（未触发／已发）。
        """
        _cid = REASON_REFLECTION_MAP.get(sid)
        if not _cid:
            return ""
        _fired = getattr(store, "hs_reflect_fired", None) or {}
        if _fired.get(sid):
            return ""
        # 幂等保护：目标线索已持有不再触发
        if has(_cid):
            store.hs_reflect_fired[sid] = True
            return ""
        # 从注册表取 title/text（CLUES_H_NEW 已注册 C_）；兜底空
        try:
            add_clue(_cid)
        except Exception:
            return ""
        store.hs_reflect_fired[sid] = True
        return _cid

    # ---- 排除三态（Portopia 借鉴 §1 · 2026-10-10 P1）----
    #   挂在假设卡上的"排除状态"（excluded/revisited/alive 三态，见
    #   default hs_excluded 头注）。⛔ 全部只读判定＋静默标记：
    #   不进 hs_submit 判定、不发 toast、不弹提示（约束 #9/A.5）。

    def hs_mark_excluded(sid):
        """玩家亲手驳回后标记 excluded（由 hs_submit_ui 的 rejected 分支调用）。

        幂等：revisited 态不回退（更高周目重读后，该卡状态保持 revisited）。
        返回当前状态。"""
        if not sid:
            return "alive"
        _ex = getattr(store, "hs_excluded", None)
        if _ex is None:
            _ex = {}
            store.hs_excluded = _ex
        if _ex.get(sid) == "revisited":
            return "revisited"
        _ex[sid] = "excluded"
        return "excluded"

    def hs_exclusion_state(sid):
        """返回该卡的排除三态："alive" / "excluded" / "revisited"。

        供 UI 角标渲染（角标静默呈现，不可点击，无计数——A.5）。"""
        _ex = getattr(store, "hs_excluded", None) or {}
        return _ex.get(sid, "alive")

    # 🆕 2026-10-09（主人裁定 P2）：**AP（外部《解答总集》谱）卡的 C.3b 追记**。
    #   L4 达层后，已被驳回的 AP 卡翻为 revisited，浮现这条"回头一看"的追记。
    #   ⛔ 纪律：只写**追问**，不写结论；⛔ 不剧透真相；⛔ 无开发者术语（过四不）。
    #   ⭐ 设计意图：43 条合起来＝「原来那些猜想，全都站不住」——本作"否定法"主题的载体。
    #   📌 X 系列（创作层）按准入规则 **⛔ 不裁定真伪**——措辞写"书上留着的空"，不写"错的"。
    AP_REVISITED_NOTES = {
        # ---- A 单主体 ----
        "AP-A1": "——她们死在第六天。后面还有三桩。",
        "AP-A2": "——她每天中午去那儿，是惯例。凶手算准了这一点，她只是被算进去的人。",
        "AP-A3": "——送三餐的不是他。",
        "AP-A4": "——他一星期只来两趟。",
        "AP-A5": "——她根本没来过这座宅子。",
        "AP-A6": "——他连多侍摩都看走了眼，怎么会是凶手。",
        "AP-A7": "——他每天往返一个半钟头。夜里，这座宅子里没有他。",
        "AP-A8": "——他说的那句话，是常识，不是判断。",
        "AP-A9": "——鉴识是别处做的，他改不了。",
        "AP-A10": "——书上从没写过这个人。",
        # ---- B 结构 ----
        "AP-B1": "——第一刀，早在这条链子之前就落了。",
        "AP-B2": "——十部作品，凑得太齐了。各干各的，凑不齐。",
        "AP-B3": "——有人是被送上去的，不是自己躺上去的。",
        "AP-B4": "——十个头，不是自己掉的。",
        "AP-B5": "——没有人被雇。动手的人，一直在这座宅子里。",
        # ---- C 比拟轴 ----
        "AP-C1": "——附会凑不出十部。",
        "AP-C2": "——有一样东西，是在他讲这故事之前就摆好了的。",
        # ---- D 死亡性质 ----
        "AP-D1": "——无论是她自己动的手，还是别人替她动的，写这故事的人都还在。",
        # ---- E 身份轴 ----
        "AP-E1": "——若是轮流，那枚戒指就不必存在了。",
        "AP-E2": "——麦卡托死在第九天。香月手上戴着母亲的遗物。",
        "AP-E3": "——他说的是「扮演」。扮，是清醒的。",
        # ---- F 手法 ----
        "AP-F1": "——那间屋子，压根没有机关。",
        "AP-F2": "——那么小的孔，七八米高。而且它已经派过别的用场了。",
        "AP-F3": "——那条道通的是地下，不通向那扇门。",
        "AP-F4": "——钥匙一共两把。都不在他的手里。",
        "AP-F5": "——三面是石壁，没有窗。",
        "AP-F6": "——门是被人从外面锁上的。",
        "AP-F7": "——她们是真的死了。后来还有人死。",
        "AP-F8": "——他没看到凶手的脸。他是被偷袭的那一个。",
        "AP-F9": "——三米高的十字架，一台断头台。绳子做不了这些。",
        "AP-F10": "——那个时间，是验尸的人定的，不是钟。",
        "AP-F11": "——那是形容，不是本事。",
        "AP-F12": "——他们是被活着送上去的。伤口还带着血。",
        "AP-F13": "——两个人，两具尸体。",
        # ---- G 共犯 ----
        "AP-G1": "——一个人就够了。多一个人，只多一张嘴。",
        "AP-G2": "——人越多，越容易散。",
        "AP-G3": "——那套排除法本来就不牢。它不牢，不等于结论是假的。",
        # ---- X 创作层（⛔ 不裁定真伪）----
        "AP-X1": "——棺里是什么，没人打开看过。这是书上留着的空。",
        "AP-X2": "——同上。那口棺，始终没人开过。",
        "AP-X3": "——那封信，始终没人动过。",
        "AP-X4": "——伊都写的那封信，没人读过。",
        "AP-X5": "——那只包，他没打开，也没人替他打开。",
        "AP-X6": "——他到得比所有人都晚，却知道得最早。",
    }

    def hs_revisited_note(sid):
        """revisited 态浮现的追记文本（C.3b 只写追问，不写结论）。

        ✅ 已定稿文本者：**P-P3**（D-20 特例）＋ **43 张 AP 卡**（2026-10-09 P2）。
        其余卡无定稿追记文本 → 返回 ""（revisited 只翻角标，不创作文本）。"""
        if hs_exclusion_state(sid) != "revisited":
            return ""
        if sid == "P-P3":
            return "——这个读法是错的。戒指是凶手放的。"
        return AP_REVISITED_NOTES.get(sid, "")

    def hs_mark_revisited(min_layer=4):
        """达成对应层门后：把本 run 已排除的卡片翻转为 revisited。

        挂点：set_layer(n) 达 min_layer 时由 flags.rpy 调用（L4＝4）。
        ⛔ 幂等且单向：revisited 不回退；只翻转 excluded → revisited。
        返回翻转的 sid 列表（调用方可忽略——纯静默，不演出）。"""
        _ex = getattr(store, "hs_excluded", None) or {}
        _flipped = []
        for _sid, _st in list(_ex.items()):
            if _st == "excluded":
                _ex[_sid] = "revisited"
                _flipped.append(_sid)
        if _flipped:
            store.hs_excluded = _ex
        return _flipped

    # ---- AI 对话→推理反思（跨系统 C'·2026-09-29）----
    def hs_reflect_on_ai_hit(kg_id, cid):
        """AI 对话命中带 reflection_clue 的 KG 条目时调用。
        ⚠️ 由 brain_core.ai_gate_inject 在绿灯/黄灯命中后调用。

        幂等三重保护：
          1. hs_ai_reflect_fired[kg_id] 台账（本 run 该 KG 只发一次）
          2. has(cid) 已拥有则不重发（但台账置位以便下次跳过）
          3. add_clue 内部也会判 has（保底）

        公平性：与 hs_reflect_on_rejection 一致——只 add_clue，不动
          clue_order / timeline_marks / 结局判定。
        返回："C_xxx" 若新发；"" 若已发/无 cid。
        """
        if not kg_id or not cid:
            return ""
        _fired = getattr(store, "hs_ai_reflect_fired", None) or {}
        if _fired.get(kg_id):
            return ""
        if has(cid):
            store.hs_ai_reflect_fired[kg_id] = True
            return ""
        try:
            add_clue(cid)
        except Exception:
            return ""
        store.hs_ai_reflect_fired[kg_id] = True
        return cid

    # 2026-12-14（B01）：案件首现门槛——玩家还没走到案发现场时，该案的假设卡
    #   不进手帐（⛔ 首日手帐不得出现后续案件、死者身份、终章文字）。
    #   取每案**主线强制**的现场线索（script/d3–d7 的 add_clue）：任一持有＝本案已开始。
    #   ⛔ 不按天数判：剧情里没有可靠的日期变量；也⛔ 不要求收齐，避免漏看一处就永久丢卡。
    HS_CASE_ARRIVAL = {
        "U2": ("H08",),            # 畝傍：白粉／死后斩首（d3_amine 现场）
        "U3": ("H41", "H09"),      # 静马：浴室里第一次头身同处（d4_sizuma 现场）
        "U4": ("H10", "H43"),      # 多侍摩：棺中斩首／死后三天才切（d4 开棺·d5 验尸）
        "U5": ("H11",),            # 双胞胎：湖心二号船（d5_makkato 现场）
        "U6": ("H12",),            # 日纱：唱片上的头颅（d6_kagamigi 现场）
        "U7": ("H50", "H14"),      # 麦卡托／最终现场（d7_church）
    }

    # 2026-12-14（B01）：跨案叠加解（P 谱）把全案摊开说，L4 前不进手帐；
    #   直接说破「香月＝麦卡托」「夕颜＝共犯」的几张留到 L5（epilogue 才给）。
    HS_LATE_MIN_LAYER = {
        "P-P1": 5, "P-P2": 5, "P-P5": 5, "P-P11": 5,
    }

    # 2026-12-14（B02）：写明了「谁是凶手」的 L4 卡，要等玩家在 N4 亲口指认之后
    #   才进手帐——n3_oppose 一升 L4 就能翻到手帐，否则指认前答案直接摊在眼前。
    HS_ANSWER_CARDS = frozenset((
        "U1-C7", "U2-S4", "U4-S1", "U5-S3", "U6-F2", "U6-S3", "U7-S3",
    ))

    # 2026-12-14（B01）：单卡揭示门槛（任一持有即可）——卡面自己写出了后面才发生的事，
    #   就等那件事被读到再放行。逐张按卡文判定，⛔ 不按案号/天数一刀切。
    HS_CARD_GATE = {
        # Note details must stay hidden until the actual note is collected.
        "U5-E11": ("H52",), "U5-E12": ("H52",), "U5-F1": ("H52",),
        "U5-F2": ("H52",), "U5-F3": ("H52",), "U5-F4": ("H52",),
        # U5-F5/F6 的卡面同样写出「便条放在袖兜／便条被留下」，须与 E11～F4 同门控。
        "U5-F5": ("H52",), "U5-F6": ("H52",),
        # U6：这几张都建立在「日纱＝椎月」的身份等式上，要等 L4 揭示段。
        #   ⚠️ F01（2026-12-14）：R21 的线索文本是「多侍摩厌恶东正教的缘由」，
        #   并非身份证据；它在 d8_l4_reveal 的 L4 揭示段发放（d8:1241），这里只作
        #   「已读到 L4」的粗粒度进度标记（线索库无专门的死者身份 R 编号，不凭空造号）。
        #   U6-F1 的 drive 同为 R21，仅用于提交文案，该卡属 HS_SUPPORT_ONLY 不会被驳回。
        "U6-F1": ("R21",), "U6-F3": ("R21",), "U6-F8": ("R21",),
        "U6-F9": ("R21",), "U6-F10": ("R21",),
        # 等第六日读过身份与血缘段；R21 兼容已到 L4 的旧档。
        "U6-M4": ("H60", "R21"), "U6-W1": ("H60", "R21"),
        # U2：椎月作为 U-2 实施者＝L4 归因。
        "U2-S12": ("R21", "U95"),
        # U2-S13 的卡面与反证写出「头是双头计第一颗头」（L4 才揭示），须等 L4 进度标记 R21。
        "U2-S13": ("R21",),
        # U7：菅彦／雾绘的死、三人名单与「闭幕」都在最终现场之后。
        "U7-E2": ("H14",), "U7-E3": ("H14",), "U7-E4": ("H14",),
        "U7-M8": ("H14",), "U7-M4": ("H14",), "U7-M6": ("H14",),
        "U7-W2": ("H14",), "U7-S6": ("H14",), "U7-S1": ("H14",),
        "U7-S2": ("H14",), "U7-F5": ("H14",),
        "U7-E10": ("H15", "R32"), "U7-E11": ("H15",),
        "U7-F6": ("R13",), "U7-M9": ("R13",), "U7-M10": ("R13",),
    }

    def hs_visible(sid):
        """该假设卡当前是否对手帐可见。

        · status 分类标记为 ⛔（⛔不投放／⛔已回退）→ False（UI 中永不出现）
          ⚠️ 2026-12-23（QA213）：只看分类标记（行首或完整的「⛔不投放／⛔已回退」），
          ⛔ 不扫备注里的 ⛔——U1-M8／U5-E2 的 status 备注带「⛔ 自造台词／时序纪律」，
          曾因把整串 status 做 ⛔ 包含判断而被误判成不投放而隐藏。
        · status 含 pending/not_implemented（开发占位卡，文案未写）→ False（2026-10-07 四不准则）
        · layer > 0（真解卡）→ current_layer() >= layer 才可见（未到层前不剧透）
        · 本案现场未到（HS_CASE_ARRIVAL）／单卡点名的后期事实未读到（HS_CARD_GATE）→ False
        · 其余（伪解/预设/背景，layer=0）→ True
        """
        card = SOLUTION_CARDS.get(sid)
        if card is None:
            return False
        # 🆕 2026-10-17（P4 乙案收尾 · 主人 m05438「鸦DLC不要接主线手账」/ m05454「鸦接自己的手账」）：
        #    **C1（鸦DLC谱）卡在主线手账面永不可见** —— 假设页卡列表（hypothesis_ui）与
        #    hs_stats／hs_case_heat／hs_check_resonance 等聚合（原线索墙「已收录」标记
        #    wall_panel 已随 2026-11-06「十块砖」面板退役而消失）
        #    全部经本函数 ⇒ 此处一处关死＝全线隔离（共振 G 路径随之自动关闭）。
        #    ⛔ 鸦侧展示走鸦DLC独立手账（nohu_bird_notebook_screen 自筛 case=="C1"，不调本函数）。
        #    ⛔ 不做 AP 式 drive 门控（直接 False）：鸦卡 drive 已填 N##，放行＝主线早手帐直见村中内容（违 C1 不剧透）。
        if str(card.get("case", "")) == "C1":
            return False
        _st = str(card.get("status", "")).lstrip()
        if (_st.startswith("⛔") or "⛔不投放" in _st or "⛔已回退" in _st
                or "pending" in _st or "not_implemented" in _st):
            return False
        _layer = int(card.get("layer", 0) or 0)
        if _layer > 0 and current_layer() < _layer:
            return False
        # 2026-12-14（B01）：本案还没开始（没看到该案现场）⇒ 整案卡不出现。
        _arrival = HS_CASE_ARRIVAL.get(str(card.get("case", "")))
        if _arrival and not any(has(_f) for _f in _arrival):
            return False
        # 2026-12-14（B01）：P 谱跨案叠加解按层放行（默认 L4；说破主谋的几张 L5）。
        if str(card.get("case", "")) == "P":
            if current_layer() < HS_LATE_MIN_LAYER.get(sid, 4):
                return False
            # P7 的触发是动态全集（U 栏已获 ⊇ 未解之物全集），不是固定层号或固定 ID 列表。
            if sid == "P-P7" and not has_all_unresolved():
                return False
        # 2026-12-14（B01）：AP 的「空棺／第三人／未拆之信／旅行包」等晚期旁支，
        #   drive 为空也不能首日出现（它们谈的都是后面才读到的东西）。
        if sid in ("AP-X1", "AP-X2", "AP-X3", "AP-X4", "AP-X5") and current_layer() < 4:
            return False
        # 2026-12-14（B02）：指认前不摊答案卡。
        if sid in HS_ANSWER_CARDS and not getattr(store, "n4_identified", False):
            return False
        # 2026-12-14（B01）：单卡揭示门槛——卡面点名的后期事实尚未读到 ⇒ 先不出现。
        _cg = HS_CARD_GATE.get(sid)
        if _cg and not any(has(_f) for _f in _cg):
            return False
        # 🆕 2026-10-27（判据 35vk）：**可见性门槛 `gate`**（与驳回驱动 drive 分工）。
        #   丙型卡（创作性解答）不得用 drive 兼做门槛，否则玩家一持线索就被判 rejected
        #   ＝违宪法「丙型永不裁定」⇒ 门槛走 gate，drive 保持为空。
        _gate = [str(_f) for _f in (card.get("gate", []) or [])]
        if _gate and not any(has(_f) for _f in _gate):
            return False
        # 🆕 2026-10-09（主人裁定 P3）：**AP（外部《解答总集》谱）卡加 drive 门槛**——
        #    一条驱动线索都没持有时，该卡**不出现在假设列表**（"想得到才出现"）。
        #    ⛔ 只对 AP 卡生效，**不影响既有 U/P 卡的可见性曲线**。
        if str(sid).startswith("AP-"):
            _drive = [str(_f) for _f in (card.get("drive", []) or [])]
            if _drive and not any(has(_f) for _f in _drive):
                return False
        return True

    def hs_drive_state(sid):
        """驳回展示所需 Flag（drive）的持有状态。

        full    = drive 全部 has() → 提交可得完整驳回
        partial = 持有一部分       → 提交只给「还差些证据」
        none    = 一个都没有 / drive 本身为空
        """
        card = SOLUTION_CARDS.get(sid) or {}
        # 🆕 2026-10-27（判据 35vk）：丙型卡（不可证伪）**永不裁定** ⇒ 一律 "none"
        #   （防御：即便卡库数据漂移把 drive 填回非空，也不让 hs_submit 判 rejected）。
        if "不可证伪" in str(card.get("nature", "")):
            return "none"
        drive = list(card.get("drive", []) or [])
        if not drive:
            return "none"
        _owned = sum(1 for _f in drive if (nohu_has(_f) if card.get("case") == "C1" else has(_f)))
        if _owned >= len(drive):
            return "full"
        if _owned > 0:
            return "partial"
        return "none"

    # 卡库的 rebuttals 字段也收录正向依据、背景事实和明确「无反证」的批注。
    # 明文要求悬置的判断（如 U1-M7、U3-W3）也不能据此驳回。按卡号区分。
    # U1-A1 等有后续反证的阶段性读法、U5-M1 等含实质反证的条目仍可被推翻。
    # 2026-12-15：三种情形一律不进驳回——
    #   ① 本条名单；② 反证行全部带「设计内豁免／不可证伪」此类非证据批注（见 hs_can_reject）；
    #   ③ nature 自带「不可证伪」。
    # 本批补入：U1-C6（原文自述「不可证伪·与 C5 并悬」）、U5-E4／U5-M7（上游判据就是「无支撑／无判据」）、
    # U5-F5／U5-F6（上游明写「无独立判据」，仅凭便条位置不能驳倒「没想藏／故意留下」）、
    # U5-E7／U5-M4／U5-M6／U5-M8／U5-W1（上游判词分别为「无支撑」「无支撑」「无支撑／无文本判据」
    # 「建议保留作有可能」「待裁定」，光凭现场线索不能把可能性驳成彻底否定）。
    # 2026-12-17 第六批：U2-E6／U2-G3／U3-E7／U3-E9／U3-E12／U4-E11／U6-E5／U6-E10 上游均判「无支撑」
    #   （U3-E9 兼有「干扰不成立」仍只说明效果未达成，不能反推无此意图）；光凭现场事实不能驳成彻底否定。
    # 2026-12-17 第七批：U2-F5／U2-M12（氛围注解，非独立答案）／U2-M16（无雇佣线索）
    #   ／U3-F9（无物证支撑）均不可被证据判为彻底驳回。
    #   （U1-C3 保留可驳回：它虽「不作独立答案」，但驳回会发放 C_甲胄指纹的擦除者，见 REASON_REFLECTION_MAP。）
    # 2026-12-17 第八批：U6-F8（原作推测语气「恐怕」，不得坐实）／U6-F10／U6-M6（叙述层解读，不得坐实）
    #   ／U6-S6（上游判 ⚠️ 弱、无其他判据）／U7-M9（元层解读，不得坐实）／U5-M9（叙述层事件，非独立动机解）
    #   均不是可被证据彻底驳倒的伪解答。
    # 2026-12-17 第九批：U2-W1／U2-W2（🆕 新洞察，原文以「可能／或」提出候选读法）是开放问题，
    #   反证行只是设计层面的保留意见，不是能彻底驳倒该可能性的证据。
    # 2026-12-17 第二十批：U1-C5 与 C6 同为城崎电话的并悬读法，原作未给声音判定材料；
    #   U2-W3／U2-W7 上游明写多解并存、暂不收敛；U2-F6 只有「支撑不足」，硬排除的是相邻的
    #   意外摔倒变体；U2-F7／U2-M13 是叙述读法而非可证伪手法答案；U2-G13 首行自述与现场不冲突，
    #   U61 只能否定「随手放置」，不能直接否定羞辱动机。线索齐套也不能把这些读法判成彻底驳回。
    # 2026-12-15 续：④ 卡有形式化证明且 kind ∈ {open, unfalsifiable, pending, boundary, fact}
    #   ⇒ 规范 §3.5 判它「未决／不可检验／挂起／边界／事实」，玩家面就⛔ 不能出现「被证据彻底驳倒」。
    #   实测命中 5 张：AP-A10（边界条款，反证行自述「这不是经验证伪」）、AP-B5／AP-C1／AP-D1／AP-F6
    #   （叠加解，证明 kind 分别 open／pending／open／open，且 AP-D1 的反证自述「全部伪解答中唯一在文本内不被排除的一条」）。
    HS_SUPPORT_ONLY = frozenset((
        "U1-A2", "U1-B5", "U1-B6", "U1-C1", "U1-C2", "U1-C5", "U1-C6", "U1-C7", "U1-C8", "U1-C11",
        "U1-C13", "U1-W7", "U1-W8", "U1-W9", "U1-M5", "U1-M7",
        "U2-E3", "U2-E4", "U2-E6", "U2-E11", "U2-E15", "U2-E18", "U2-F1", "U2-F4", "U2-F5", "U2-F6",
        "U2-F7", "U2-F8", "U2-F9", "U2-F10", "U2-G1", "U2-G3", "U2-G4", "U2-G5", "U2-G6", "U2-G9",
        "U2-G13", "U2-G14",
        "U2-M1", "U2-M4", "U2-M5", "U2-M6", "U2-M7", "U2-M8", "U2-M9", "U2-M10",
        "U2-M11", "U2-M12", "U2-M13", "U2-M14", "U2-M16", "U2-S2", "U2-S4", "U2-S6", "U2-S9",
        "U2-W1", "U2-W2", "U2-W3", "U2-W4", "U2-W5", "U2-W7", "U2-W8",
        "U3-E4", "U3-E5", "U3-E6", "U3-E7", "U3-E8", "U3-E9", "U3-E11", "U3-E12",
        "U3-F1", "U3-F2", "U3-F3",
        "U3-F5", "U3-F7", "U3-F9", "U3-G2", "U3-G3", "U3-G7", "U3-G8", "U3-G9", "U3-G10",
        "U3-W1", "U3-W3", "U3-W4", "U3-W5", "U3-W6", "U3-W7", "U3-W8",
        "U4-E1", "U4-E3", "U4-E4", "U4-E5", "U4-E7", "U4-E8", "U4-E9", "U4-E10", "U4-E11",
        "U4-E12", "U4-F1",
        "U4-F2", "U4-F3", "U4-S1", "U4-S2", "U4-S5", "U4-M1", "U4-M2", "U4-M3", "U4-M4",
        "U4-M8", "U4-M10", "U4-W1", "U4-W2",
        "U5-E1", "U5-E3", "U5-E4", "U5-E6", "U5-E7", "U5-E8", "U5-E9", "U5-E11", "U5-E12", "U5-F1", "U5-F3",
        "U5-F4", "U5-F5", "U5-F6", "U5-F7", "U5-F8", "U5-F10", "U5-S1", "U5-S2", "U5-S3", "U5-S4",
        "U5-S5", "U5-M1", "U5-M2", "U5-M3", "U5-M4", "U5-M5", "U5-M6", "U5-M7", "U5-M8", "U5-M9", "U5-W1", "U5-W2",
        "U6-E1", "U6-E2", "U6-E3", "U6-E5", "U6-E7", "U6-E8", "U6-E9", "U6-E10", "U6-E11", "U6-F1",
        "U6-F2", "U6-F4", "U6-F5", "U6-F7", "U6-F8", "U6-F9", "U6-F10",
        "U6-S1", "U6-S2", "U6-S3", "U6-S4", "U6-S5", "U6-S6",
        "U6-M2", "U6-M3", "U6-M4", "U6-M5", "U6-M6", "U6-M9", "U6-M10", "U6-W1",
        "U6-W2",
        "U7-E1", "U7-E2", "U7-E3", "U7-E4", "U7-E7", "U7-E8", "U7-E9", "U7-E10",
        "U7-F1", "U7-F2", "U7-F3", "U7-F4", "U7-F5", "U7-F6",
        "U7-S3", "U7-S4", "U7-S5", "U7-M2", "U7-M3", "U7-M4", "U7-M5", "U7-M8", "U7-M9",
        "U7-M10", "U7-W1", "U7-W2", "U7-W3",
    ))

    # 反证行里带这些字样＝该行不是证据，而是「上游不判／原作不裁定」的说明。
    _HS_NON_EVIDENCE_MARKS = ("设计内豁免", "不可证伪")

    def hs_can_reject(sid):
        """当前卡是否有可用于驳回的证据，不取决于玩家是否已经收齐。"""
        _card = SOLUTION_CARDS.get(sid) or {}
        if not (_card.get("drive") and _card.get("rebuttals")):
            return False
        if "不可证伪" in str(_card.get("nature", "")) or sid in HS_SUPPORT_ONLY:
            return False
        # 形式化证明说「未决／不可检验／挂起／边界／事实」的，就不是能被证据推翻的东西。
        try:
            _kind = str(solution_proof(sid).get("kind", ""))
        except Exception:
            _kind = ""
        if _kind in ("open", "unfalsifiable", "pending", "boundary", "fact"):
            return False
        _raw = [str(r).strip() for r in (_card.get("rebuttals") or []) if str(r).strip()]
        if _raw and all(any(_m in r for _m in _HS_NON_EVIDENCE_MARKS) for r in _raw):
            return False
        return True

    def _hs_rebuttal_rows(sid):
        """提交和展示都按清洗后能看见的条目推进。鸦侧先按章节筛选。"""
        _card = SOLUTION_CARDS.get(sid) or {}
        return [r for r in (_card.get("rebuttals") or []) if hs_player_text(str(r)).strip()]

    def hs_revealed_rebuttals(sid):
        """取当前已揭示的反证列表（渐进式）。

        返回 tuple: (revealed_list, total_count, is_complete)
        · rejected 态：返回前 hs_reveal_count[sid] 条反证
        · 其他态：返回空列表
        """
        _r = (hs_results or {}).get(sid)
        if _r != "rejected":
            return [], 0, False
        # 老存档守卫（2026-12-14）：该类卡在新判定下已不可驳回，但旧存档可能
        # 仍留着 rejected。此时 cards 里的条目是正向说明/研发批注，不能当反证陈列。
        if not hs_can_reject(sid):
            return [], 0, False
        _all = _hs_rebuttal_rows(sid)
        if not _all:
            # 极少见：整条反证原文都是研发批注，清洗后没有可读文本。
            # 不显示空行，也不让驳回态只剩一个标题。
            _all = ["（这一条没有留下可陈列的反证。）"]
        _total = len(_all)
        _cnt = int((hs_reveal_count or {}).get(sid, 0))
        _revealed = _all[:_cnt]
        return _revealed, _total, (_cnt >= _total)

    def hs_main_results():
        """主线统计只看手帐当前可见的卡。《鸦》沿用原记录格式，另在村中手帐查阅。"""
        return {s: r for s, r in (hs_results or {}).items() if hs_visible(s)}

    def _hs_main_retries():
        return {s: int(n) for s, n in (hs_retries or {}).items() if hs_visible(s)}

    def hs_conflict_pairs(case_id=None):
        """同一案件里同类且都被驳回的卡，用于并读提示，不能据此断言命题矛盾。"""
        from collections import defaultdict
        from itertools import combinations
        groups = defaultdict(list)
        for sid, result in hs_main_results().items():
            if result != "rejected":
                continue
            card = SOLUTION_CARDS[sid]
            case, fam = card.get("case"), card.get("fam")
            if case and fam and (case_id is None or case == case_id):
                groups[(case, fam)].append(sid)
        return {frozenset(pair) for ids in groups.values() for pair in combinations(ids, 2)}

    def hs_clear_excluded_on_verified(sid):
        """验证成立时清掉旧的 excluded 标记（只清 excluded，不回退 revisited）。

        2026-12-15：一张卡可能先被驳回（hs_excluded=excluded），之后完成推理链
        再提交成功（hs_results=verified）；旧实现只改 hs_results，角标与档案痕迹
        仍会把它当成“被你亲手驳倒的”。这里在验证成立时清掉旧标记，历史由
        hs_results 的 verified 表达。
        """
        _ex = getattr(store, "hs_excluded", None)
        if isinstance(_ex, dict) and _ex.get(sid) == "excluded":
            _ex.pop(sid, None)

    def hs_submit(sid):
        """提交一个解答假设，根据本次掌握的证据更新判定。

        渐进式揭示机制：
        · 已亲手完成直接证实该卡的推理链 → verified
        · 只有正向依据或尚未找到有效反证 → partial
        · drive 全持有 + 首次驳回 → result="rejected"，揭示第 1 条反证
        · drive 全持有 + 再提交 → reveal_count+1，揭示下一条反证
        · drive 全持有 + 反证已显尽 → 显示完整驳回摘要
        · drive 部分持有 → result="partial"
        · drive 为空 → result="thought"
        写入 hs_results[sid]；返回 {"result": str, "text": str}。
        只有主线的改判会写入玩家行为；村中手帐的提交与重提单独统计。
        """
        card = SOLUTION_CARDS.get(sid)
        if card is None:
            _res = {"result": "thought", "text": "（这张卡不知为何是空白的。）"}
            hs_results[sid] = _res["result"]
            return _res
        _state = hs_drive_state(sid)
        _rows = _hs_rebuttal_rows(sid) if _state == "full" and hs_can_reject(sid) else []
        if _state == "full" and rc_confirms_hypothesis(sid):
            _result = "verified"
            _text = "（你已经把这条判断推了出来。）"
        elif _rows:
            _total = len(_rows)
            _result = "rejected"
            _prev = int((hs_reveal_count or {}).get(sid, 0)) if hs_results.get(sid) == "rejected" else 0
            _new_count = min(max(0, _prev) + 1, _total)
            hs_reveal_count[sid] = _new_count
            _newly_revealed = str(_rows[_new_count - 1])
            if _new_count >= _total:
                _text = "✗ 被证据彻底驳倒。\n" + "\n".join(str(r) for r in _rows)
                if _new_count > 1:
                    _text = "（最后一条反证——）\n" + _newly_revealed + "\n\n" + _text
            elif _new_count == 1:
                _text = "（你撞到了它的软肋。）\n" + _newly_revealed
            else:
                _text = "（又一处站不住——）\n" + _newly_revealed
        elif _state == "full":
            _result = "partial"
            _text = "（这些线索还没有推翻这个想法。）"
            # 2026-12-15：证明库判成「事实／边界／挂起」的卡，说「还没推翻」会像玩家漏了证据。
            #   按形态换一句，措辞留在现象层（⛔ 不出现「条款」「未决」这类研发词）。
            try:
                _kind = str(solution_proof(sid).get("kind", ""))
            except Exception:
                _kind = ""
            if _kind == "fact":
                _text = "（这是书里已经写明的事。）"
            elif _kind == "boundary":
                _text = "（这不是一条线索能推翻的东西。）"
            elif _kind == "pending":
                _text = "（这一条还没有定论。）"
        elif _state == "partial":
            _text = "（这些证据没能戳破它。）"
            _result = "partial"
        else:
            _text = "（你把这个念头记了下来。）"
            _result = "thought"
        # [联动级别 3] 偏执计量（B.5 第二份收据）：同一张已否卡被再次提交 → 重提 +1。
        if _result == "rejected" and (hs_results or {}).get(sid) == "rejected":
            store.hs_retries[sid] = int((hs_retries or {}).get(sid, 0)) + 1
        # [玩家行为 / E6 收据] 自我推翻：这张卡此前是 partial/verified/thought（曾信过/记下过），
        #   这次证据凑齐被亲手否成 rejected —— 玩家亲手推翻过自己的说法（不判对错，只留痕）。
        try:
            _old_state = (hs_results or {}).get(sid)
            if (card.get("case") != "C1" and _result == "rejected"
                    and _old_state in ("partial", "verified", "thought")):
                pb_note_overturn()
        except Exception:
            pass
        if sid in HS_SUPPORT_ONLY:
            hs_reveal_count.pop(sid, None)
            if hs_excluded.get(sid) == "excluded":
                hs_excluded.pop(sid)
        if _result == "verified":
            hs_clear_excluded_on_verified(sid)
        hs_results[sid] = _result
        return {"result": _result, "text": _text}

    def hs_retry_total():
        """重提总次数（∑ hs_retries；供 L6/E6 收据条件行——零分母：仅阈值达标才显现）。"""
        return sum(_hs_main_retries().values())

    def hs_stats():
        """手帐统计（供探针／复盘页；不向玩家暴露计数——零分母铁律）。

        F02（2026-12-14）：「记下」与「用证据检验」分开计——
          · noted     ＝只记下念头（thought）的卡数
          · submitted ＝真正交给证据检验过的卡数（rejected／verified／partial）
        旧版把 thought 也算进 submitted，与 `hs_case_progress()` 的口径不一致
        （同一存档两处报不同的「已提交」）。
        """
        _res = list(hs_main_results().values())
        return {
            "total": sum(1 for c in SOLUTION_CARDS.values() if c.get("case") != "C1"),
            "visible": sum(1 for _sid in SOLUTION_CARDS if hs_visible(_sid)),
            "noted": sum(1 for _r in _res if _r == "thought"),
            "submitted": sum(1 for _r in _res if _r in ("rejected", "verified", "partial")),
            "rejected": sum(1 for _r in _res if _r == "rejected"),
            "verified": sum(1 for _r in _res if _r == "verified"),
        }

    def hs_tested(sid):
        """这张卡是否**用证据检验过**（F02 口径）。

        ⛔ 只是「记下念头」（thought）不算：`hs_case_progress()` 与
        `hs_stats()["submitted"]` 都以此为准，成就「全面思考者」「完美案件」
        也据此判定——否则只把整案记一遍就能拿到「提交过全部假设」。
        """
        return (hs_results or {}).get(sid) in ("rejected", "verified", "partial")

    def hs_cases():
        """卡库案别去重排序（U1–U7 在前，P 在后）。

        🆕 2026-10-17（P4 乙案收尾）：⛔ C1（鸦DLC谱）不进主线案别筛选——
        主线假设页不设「村中所见」按钮（主人 m05438：鸦不接主线手账；选中也恒空＝出戏空态）。
        """
        _cases = sorted({str(_c.get("case", "")) for _c in SOLUTION_CARDS.values()})
        return [ _c for _c in _cases if _c.startswith("U") ] + \
               [ _c for _c in _cases if not _c.startswith("U") and _c != "C1"]

    def hs_available_cases(visible_cards=None):
        """当前确有可见卡的案别，供筛选条使用。

        QA58：卡面虽已由 hs_visible() 门控，筛选条若仍列全部 U2–U7，会在首日
        提前暴露后续案件结构。UI 可把当屏已算出的 (sid, card) 列表传入，避免重复遍历。
        """
        if visible_cards is None:
            _present = {
                str(_card.get("case", ""))
                for _sid, _card in SOLUTION_CARDS.items()
                if hs_visible(_sid)
            }
        else:
            _present = {str(_card.get("case", "")) for _sid, _card in visible_cards}
        return [_c for _c in hs_cases() if _c in _present]

    # 🆕 2026-10-09：案别的**显示名**（⛔ case 值是内部编号，不得原样露给玩家）
    #    AP＝外部《解答总集》谱（跨案的全书性猜想）→ 显示为「另解」
    _CASE_LABELS = {"U1": "第一案",
                    "U2": "第二案",
                    "U3": "第三案",
                    "U4": "第四案",
                    "U5": "第五案",
                    "U6": "第六案",
                    "U7": "第七案",
                    "AP": "另解",
                    "P": "叠加解",
                    # 🆕 2026-10-16 · 鸦 DLC 谱（case 域 `C1`）：案别显示名。
                    #    ⛔ 中性措辞（⛔ 不剧透：不得点出「鸦」或任何村名／案件名）。
                    "C1": "村中所见"}

    def hs_case_label(case_id):
        """案别在 UI 上的显示名（未知案别回退中性称呼，⛔ 不把内部码抛上屏）。"""
        return _CASE_LABELS.get(str(case_id), "一个案件")

    def hs_has_any():
        """手帐「假设」条件页是否存在（零吸引：无可见卡且无提交记录 → 整页不存在）。"""
        for _sid in SOLUTION_CARDS:
            if hs_visible(_sid):
                return True
        return False

    def hs_escape(s):
        """卡面文本展示净化。

        · "[" → "[["（Ren'Py 文本插值转义；防御性——现卡库无 ASCII 方括号，
          但卡文本由 md 生成器产出，未来字段可能引入）
        · "{" → "{{"（文本标签转义，同理）
        · "**" 剥除（生成器带出的 markdown 加粗标记，卡面上不渲染）
        """
        _s = str(s)
        return _s.replace("[", "[[").replace("{", "{{").replace("**", "")

    def hs_reflection_trap_ready(sid):
        # The trap remains unjudged; the late clue only enables reflection.
        return sid == "P-P3" and current_layer() >= 4 and has("R10")

    def hs_reflection_review_pending():
        """A mapped, visible card can still produce a reflection on submission."""
        fired = getattr(store, "hs_reflect_fired", None) or {}
        return any(
            not fired.get(sid) and hs_visible(sid) and
            (hs_drive_state(sid) == "full" or hs_reflection_trap_ready(sid))
            for sid in REASON_REFLECTION_MAP
        )

    def hs_submit_ui(sid):
        """UI 提交包装：调 hs_submit + 时间线/笔记/残响/成就/风格/共振检测并吞掉返回值。

        ⛔ Function action 返回非 None 值会被 Ren'Py 放大为「结束当前交互」
        （notebook_3d 翻页同款教训）——hs_submit 返回 dict，UI 必须走本包装。
        """
        if not hs_visible(sid):
            return None
        _r = hs_submit(sid)
        hs_timeline_add(sid)
        hs_record_speed(sid)
        hs_check_case_notes()
        hs_check_achievements()
        hs_analyze_style()
        hs_check_resonance()
        # 推理→线索反馈（跨系统 A·2026-09-29）：首次驳回时按映射发放反思线索
        if _r.get("result") == "rejected":
            hs_reflect_on_rejection(sid)
            # 排除三态（Portopia 借鉴 §1 P1）：标记 excluded（静默，不发 toast）
            hs_mark_excluded(sid)
        elif hs_reflection_trap_ready(sid):
            # P3 是陷阱，不是独立解答：驱动仍为空，不把提交改判为驳回。
            # 已知额发后的脸，再回看这一卡，才能记入原定的反思。
            hs_reflect_on_rejection(sid)
        # 假设残响：30% 概率在下次打开面板时显示引用
        if renpy.random.random() < 0.3:
            hs_trigger_resonance()
        # 🔴 2026-10-03 优化：提交后清理 hypothesis_ui 卡列表缓存
        # ⚠️ 2026-10-08 修复：screen default 变量不在 store 上，不能写 store._hs_cards_cache
        #   必须用 renpy.restart_interaction() 强制刷新屏幕重绘（已有，保留）
        try:
            pass  # store._hs_cards_cache / _hs_cards_cache_key 无法直接写，由 restart_interaction 处理
        except Exception:
            pass
        renpy.restart_interaction()
        return None

    # --------------------------------------------------------------------
    # 鸦DLC 信息投放表（2026-10-18 主人裁定 m00849「避免剧透」）
    # 权威源：脚本/信息投放表/鸦DLC_信息投放表_20261018.md §三/§四/§七
    # 门控锚 = 已有 store.nohu_chapter（当前章），⛔ 不新增全局 flag。
    # --------------------------------------------------------------------
    BIRD_REBUTTAL_REVEAL = {
        # 鸦卡反证揭示章映射：原作行号 → 鸦DLC 最小揭示章
        2258: 0,   # 村民视线投注帘幕            L0 无剧透（序章村人共识即可见）
        3238: 9,   # 远臣敦促野长濑悔改          L0 无剧透
        5142: 14,  # 乙骨自己的尸体
        5194: 14,  # 同条引用：第十五章开场回顾第十四章的遇害现场
        8560: 25,  # 朝萩的盲点
        8562: 25,  # 对啄雅没有开口的两种猜想
        8564: 25,  # 上等信纸与宫殿的联系
        8586: 25,  # 宫中帘幕后的影子
        8866: 26,  # 麦卡托解释自刺与刀柄为何无血
        8874: 26,  # 终章回看刀柄与凝固的血迹
        8186: 23,  # 樱花河边亲手处理            L2 剧透
        8208: 23,  # 樱花装作没事               L2 剧透
        8888: 26,  # 乙骨受命赶在薪能祭典前作人偶（"替大镜/薪能祭典"是 ch26 H 段内容）  L3 🔴 终局
        8862: 26,  # 野长濑就是大镜             L3 🔴 终局
        8878: 26,  # 只有庚和持统院知道          L3 🔴 终局
        8892: 26,  # 远臣宫殿前方被杀            L3 🔴 终局
    }

    BIRD_CARD_VISIBLE = {
        # 卡可见性：鸦卡最小揭示章（未到不进入手账）。🔴 值＝**剧本章号**（非下标，
        # 见 _bird_chapter 订正注），与 NOHU_CHAPTERS 的 key 同源。
        "C1-A1": 14, "C1-A2": 16, "C1-A3": 20, "C1-A4": 9,
        "C1-A5": 0, "C1-A6": 7, "C1-A7": 25, "C1-A8": 25,
    }

    def _bird_chapter():
        """鸦DLC 当前**剧本章号**（"ch14"→14，"ch26"→26）。

        🔴 2026-10-18 订正（重要 · 门控阈值整体错位）：原实现
        `int(store.nohu_chapter or 0)` 把 `store.nohu_chapter` 当剧本章号，但
        **它是 NOHU_CHAPTERS 的下标**（systems/nohu_explore.rpy L192
        `NOHU_CHAPTERS[_i]`）——下标与剧本章号**错位**（ch14 的下标＝13），
        使 BIRD_CARD_VISIBLE / BIRD_REBUTTAL_REVEAL 的门控阈值**整体错位**
        （真机探针设 1/26 时凑巧通过，因 1≥A5、26≥一切，掩盖了错位）。
        订正为从 `NOHU_CHAPTERS[下标].key` 解析剧本章号（"ch00-01"→0，
        "ch02"→2，"ch26"→26）。用剧本章号做阈值，⛔ 不受章段表加章漂移影响。
        """
        import re
        _i = int(getattr(store, "nohu_chapter", 0) or 0)
        try:
            _t = globals().get("NOHU_CHAPTERS") or []
            # After the final chapter closes, the pointer equals the table length.
            # Exploration continues, so retain the last chapter's unlocks.
            if _t and _i == len(_t):
                _i -= 1
            _key = _t[_i].get("key", "") if 0 <= _i < len(_t) else ""
            _m = re.match(r"ch(\d+)(?:-(\d+))?", str(_key))
            if _m:
                return int(_m.group(1))
        except Exception:
            pass
        return 0

    def _bird_chapter_closed(chapter):
        # 探索地图上的指针指向下一章；钥匙是演完对应场景，不是等它开场。
        chapters = globals().get("NOHU_CHAPTERS") or ()
        try:
            index = int(getattr(store, "nohu_chapter", 0) or 0)
        except (ValueError, TypeError, OverflowError):
            return False
        if not 0 <= index <= len(chapters):
            return False
        return any(ch.get("key") == "ch{:02d}".format(chapter)
                   for ch in chapters[:index])

    def bird_card_revealed(sid):
        """该卡在当前章是否可见（信息投放表 §四 卡可见性门控）。"""
        need = int(BIRD_CARD_VISIBLE.get(sid, 0))
        if need == 25:
            return _bird_chapter_closed(need)
        return _bird_chapter() >= need

    def bird_rebuttals_visible(sid):
        """返回当前章可见的反证列表（信息投放表 §三 反证分级门控）。

        多行号反证按最迟出现的来源解锁。可见列表随剧情只在尾端增长，
        保证旧存档里已有的揭示计数不会指向另一条反证。
        """
        import re
        out = []
        for _r in (SOLUTION_CARDS.get(sid, {}) or {}).get("rebuttals", []) or []:
            _m = re.search(r"\*\*(L\d+(?:[／/]L\d+)*)\*\*", str(_r))
            _refs = [int(n) for n in re.findall(r"L(\d+)", _m.group(1))] if _m else []
            # 未登记或无法解析的原作摘引默认不提前显示。
            _need = max((BIRD_REBUTTAL_REVEAL.get(n, 26) for n in _refs), default=26)
            if _need == 0 or _bird_chapter_closed(_need):
                out.append((_need, _r))
        return [_r for _need, _r in sorted(out, key=lambda row: row[0])]

    def _bird_more_hint(sid):
        """「再提交」引导的显隐判据（2026-10-18 体验批·主人授权）。

        语义＝「已驳回、且可见反证**未显尽**」⇒ 玩家还有可挖的反证。
        🔴 必须**先查提交状态**（hs_results == "rejected"）——未提交的卡不该出
        引导（真机探针实证：探针残留 reveal 计数会让未提交卡误 True）；
        与 hs_submit 内部「全部揭示完毕」同判据（hs_reveal_count >= 可见反证数），
        ⛔ 不引入新计数 flag。分级门控（§三）已把不可见反证滤掉 ⇒ 只看可见集。
        """
        if (hs_results or {}).get(sid) != "rejected":
            return False
        _vis = bird_rebuttals_visible(sid)
        if not _vis:
            return False
        _revealed = int((hs_reveal_count or {}).get(sid, 0))
        return _revealed < len(_vis)

    def _bird_feedback_text(s, sid=None):
        """鸦手账提交反馈文本清洗（2026-10-18 体验微调批）。

        ① 复用主线显示层清洗 `hs_player_text`（剥原作行号／驳回符号／开发括注）
           ——鸦手账屏初建时漏接该管线，实证＝真机截图 `6_ch01_A5_after.png`
           反馈行上屏「L2258 村民的视线投注…」（违玩家面四不·开发者术语）；
        ② 🔴 零分母（宪法 C3）：剥渐进揭示拼接的计数句「（还有 N 条没亮出来。）」——
           该句由 hs_submit 运行时拼串，静态零分母器扫不到（动态盲区）；
           ⛔ 只在鸦侧剥，主线共用函数不动；
        ③ 去重：反馈文本里与详情区「当前章可见反证」清洗后同文的行删掉
           （详情区已按 §三 分级渲染，反馈只留叙事引导句，⛔ 同句播两遍）。
        """
        import re
        _s = hs_player_text(s)
        _s = re.sub(r"（还有\s*\d+\s*条没亮出来。）", "", _s)
        _vis = set()
        if sid:
            try:
                _vis = {hs_player_text(str(_r)).strip()
                        for _r in bird_rebuttals_visible(sid)}
            except Exception:
                _vis = set()
        _lines = [l.strip() for l in _s.split("\n") if l.strip() and l.strip() not in _vis]
        return "\n".join(_lines).strip()

    def bird_last_feedback(sid):
        """Only show feedback generated at or before the current chapter pointer."""
        if getattr(store, "hs_bird_last_sid", None) != sid or not bird_card_revealed(sid):
            return ""
        index = getattr(store, "nohu_chapter", None)
        origin = getattr(store, "nohu_bird_feedback_chapter", None)
        chapters = globals().get("NOHU_CHAPTERS") or ()
        if type(index) is not int or type(origin) is not int:
            return ""
        if not 0 <= origin <= index <= len(chapters):
            return ""
        return getattr(store, "hs_bird_last_text", "") or ""

    def bird_card_result(sid):
        """Show only a verdict recorded in this run and no later than the current chapter."""
        if not bird_card_revealed(sid):
            return ""
        index = getattr(store, "nohu_chapter", None)
        chapters = globals().get("NOHU_CHAPTERS") or ()
        records = getattr(store, "nohu_bird_card_results", None) or {}
        record = records.get(sid) if isinstance(records, dict) else None
        if not isinstance(record, (tuple, list)) or len(record) != 2:
            return ""
        origin, result = record
        if type(index) is not int or type(origin) is not int:
            return ""
        if not 0 <= origin <= index <= len(chapters):
            return ""
        return result if result in ("thought", "rejected", "partial", "verified") else ""

    def _bird_remember_feedback(sid, text, result):
        store.hs_bird_last_sid = sid
        store.hs_bird_last_text = text
        store.hs_bird_last_result = result
        store.nohu_bird_feedback_chapter = getattr(store, "nohu_chapter", None)
        records = getattr(store, "nohu_bird_card_results", None)
        records = dict(records) if isinstance(records, dict) else {}
        records[sid] = (store.nohu_bird_feedback_chapter, result)
        store.nohu_bird_card_results = records

    def hs_submit_bird(sid):
        """鸦DLC 独立手账提交包装（2026-10-18 P4 玩家面接线）。

        与主线 hs_submit_ui 的差别：⛔ 不触发主线耦合副作用
        （hs_reflect_on_rejection 发主线线索／hs_check_resonance 共振奖励／
        hs_analyze_style 风格统计／hs_trigger_resonance 主线残响引用），
        严守「鸦侧三袋与主线零共享」（文件存放规范 §九·补 硬判据③）。

        分级门控（鸦DLC_信息投放表 §三/§四，2026-10-18 主人裁定「避免剧透」）：
        1. 卡可见性（§四）：当前章未到该卡最小揭示章 → 不判定，只记下念头。
        2. 反证分级（§三）：临时把 rebuttals 换成「当前章可见」子集，
           hs_submit 的渐进揭示只在可见反证里进行（🔴 L3 终局真相锁到 ch26）。
           ⛔ 有反证但当前章一条都不可见 → 未到揭示时点，只给 thought。
           ⛔ 用 try/finally 恢复原 rebuttals，防异常后污染 SOLUTION_CARDS。

        只做三件事：hs_submit(sid) ＋ hs_timeline_add(sid) ＋ restart_interaction()。
        ⛔ Function action 返回非 None 会被 Ren'Py 放大为结束交互 —— 必须返回 None。
        """
        _card = SOLUTION_CARDS.get(sid) or {}
        if _card.get("case") != "C1":
            return None
        _orig = list(_card.get("rebuttals") or [])
        _visible = bird_rebuttals_visible(sid)

        # 1) 卡可见性门控（§四）：卡未到提出章 → 不判定
        if not bird_card_revealed(sid):
            _bird_remember_feedback(sid, "（你还没看到能支持这个判断的线索。）", "thought")
            try:
                hs_timeline_add(sid)
            except Exception:
                pass
            renpy.restart_interaction()
            return None

        # 2) 反证分级门控（§三）：有反证但当前章一条都不可见 → 未到揭示时点
        if _orig and not _visible:
            _bird_remember_feedback(sid, "（你把这个念头记了下来。）", "thought")
            try:
                hs_timeline_add(sid)
            except Exception:
                pass
            renpy.restart_interaction()
            return None

        # 3) 临时替换为可见反证（分级门控）；hs_submit 只在可见反证里做渐进揭示
        _downgraded = bool(_visible) and (len(_visible) != len(_orig))
        if _downgraded:
            SOLUTION_CARDS[sid]["rebuttals"] = list(_visible)
        try:
            # A stale verdict is hidden on the card, but hs_submit also reads
            # the shared counter. Restart only this DLC card's old progression.
            if bird_card_result(sid) != "rejected":
                if (hs_results or {}).get(sid) == "rejected":
                    hs_results.pop(sid, None)
                hs_reveal_count.pop(sid, None)
                hs_retries.pop(sid, None)
            _r = hs_submit(sid)
        finally:
            if _downgraded:
                SOLUTION_CARDS[sid]["rebuttals"] = _orig

        # 鸦手账屏反馈文本（hs_submit 返回的 text 不持久，需暂存到 store）
        # 🔴 2026-10-18 体验微调：过显示层清洗（剥行号/计数句/与详情区重复行）
        _bird_remember_feedback(sid, _bird_feedback_text(str((_r or {}).get("text", "")), sid),
                                (_r or {}).get("result", ""))
        try:
            hs_timeline_add(sid)
        except Exception:
            pass
        renpy.restart_interaction()
        return None

    def hs_short_nature(n):
        """列表行短标：nature 取「（」前段并截断；洗掉卡号/层号等开发标记。"""
        _orig = str(n or "")
        # 2026-12-14：✅ 类卡的 nature 只有层号（如「✅ L4 支点」），清洗后剩空 ⇒
        # 列表与详情会露出一个孤零零的「—」。给一个中性的方向词，⛔ 不提示真假。
        _was_check = "✅" in _orig
        _s = _orig.split("（")[0].strip()
        _s = hs_player_text(_s)
        # 裸露卡号（U2-P19／P4／Q5）与「与 U2-E3 同族」这类引用
        _s = re.sub(r"^\s*[A-Z]{1,3}\d{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}\s*", "", _s)
        _s = re.sub(r"^[A-Z]{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}\s*", "", _s)
        _s = re.sub(r"^(?:与|同)\s*[A-Z]{1,3}\d{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}\s*", "", _s)
        _s = re.sub(r"已被\s*[A-Z]{1,3}\d{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}\s*", "已被", _s)
        _s = re.sub(r"\s*[（(]\s*[）)]\s*", "", _s)
        _s = re.sub(r"[ \t]{2,}", " ", _s).strip(" ，、；—-–")
        # 2026-12-11 玩家面短标白名单：nature 在卡库里同时承担研发分类，
        # 不能原样上屏（「正解／陷阱／8.4③／宪法 #3」会剧透或出戏）。
        _nature_labels = {
            "伪解答": "一种说法",
            "叠加解": "另一种读法",
            "创作性解答": "一种读法",
            "一种说法": "一种说法",
            "一种读法": "一种读法",
            "另一种读法": "另一种读法",
            "陷阱": "一种说法",
            "正解": "一种说法",
            "已定论": "一种说法",
            "悬置": "尚无定论",
            "尚无定论": "尚无定论",
            "待查": "尚无定论",
            "待定": "尚无定论",
            "待补": "尚无定论",
            "原作明示": "书中明写",
            "原作既定": "书中明写",
            "圣经既有定性": "书中明写",
            "线索相关": "与线索相关",
        }
        _s = _nature_labels.get(_s, "一种方向" if _was_check else "")
        if not _s:
            return ""
        if len(_s) > 14:
            _s = _s[:14] + "…"
        return _s

    def _hs_player_text_uncached(s):
        """玩家可见文本清洗（2026-10-07 四不准则）。
        洗掉：markdown **、开发批注句（含日期）、emoji、开发括注、**卡库编号**（括号内自包含
        （U2-F1）、行内「与 A6 同源」、缩写「-E11」）、原作行号 Lnnnn、层号 L1-L6、
        Flag 代号 H/P/U/R/Qn、MOT/RF/LP 等、§节号；并修连词、清空括注/冗余空格。
        ⛔ 只在**显示层**洗——数据（solution_cards.rpy）保留开发信息供研发查阅。"""
        if not s:
            return ""
        import re
        _s = str(s).replace("**", "")
        # 卡号/设计编号（U2-P19／D-20）先整段删，避免残留「U2」「按 」碎片
        _s = re.sub(r"[A-Z]{1,3}\d{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}", "", _s)
        _s = re.sub(r"\bD-\d{1,3}\b", "", _s)
        _s = re.sub(r"按\s*L\d{2,}\s*", "", _s)
        # 含日期标记的整句（开发批注句）整句删
        _s = "。".join(g for g in _s.split("。")
                       if "20" not in g or not re.search(r"20\d{2}-\d{2}-\d{2}", g))
        # 开发括注整段删（含括号）
        _s = re.sub(r"（[^）]*(?:待投放|系统级补注|三维绑定|改编原创|原作文本|判据级|绑定表|禁止提出|层绑定|伪解答绑定|上游|初筛|待核|待审计|未审计|原作现成|手帐\s*only|不投放|已回退|待查|待定|下一批|防守条款|检验第)[^）]*）", "", _s)
        # 括号内自包含卡号/Flag 引用整段删（（U2-F1）（A4/A8/A9）（P2／H18））
        _s = re.sub(r"（\s*[A-Z]{1,3}\s*[-－]?\s*\d{1,3}(?:\s*[/／、·]\s*[A-Z]{1,3}\s*[-－]?\s*\d{1,3})*\s*）", "", _s)
        # 行内卡号引用（与 A1 / 同 U2-E11 / 见 H18 / ＝P2）
        _s = re.sub(r"(?<=[与同和按见＝=])\s*(?!L\d)[A-Z]{1,3}\s*[-－]?\s*\d{1,3}(?:\s*[/／、]\s*[A-Z]{1,3}\s*[-－]?\s*\d{1,3})*", "", _s)
        _s = re.sub(r"[-－][A-Z]{1,3}\d{1,3}", "", _s)      # 缩写卡号 -E11 / -M5 / -W8
        _s = re.sub(r"[＋+]\s*[A-Z]{1,3}\d{1,3}", "", _s)
        _s = re.sub(r"(?:MOT|RF|LP|PATTERN|UK|UG|SF|BGM)\s*-?\s*\d+", "", _s)
        # 连词修补
        _s = re.sub(r"与\s+(?=同[源族构纪])", "与此前", _s)
        _s = re.sub(r"同\s+(?=同[源族构纪])", "同一条", _s)
        _s = re.sub(r"同\s+的", "同一条的", _s)
        _s = re.sub(r"与\s+(?=[，。、）])", "", _s)
        _s = re.sub(r"与\s*[、，]\s*", "与", _s)
        _s = re.sub(r"L[1-6]\s*层", "这一层", _s)                  # 层号＋层：保留可读指代
        _s = re.sub(r"L\d{2,}(?:\s*[–\-—~]\s*L?\d+)?", "", _s)   # 原作行号
        _s = re.sub(r"L[1-6](?!\d)", "", _s)                     # 层号
        _s = re.sub(r"[HPURQ]\d{1,3}(?![0-9])", "", _s)          # Flag 代号
        _s = re.sub(r"[HPURQ]\s*[-－]\s*\d{1,3}(?![0-9])", "", _s)  # 连字符形态 U-2 / H-27
        _s = re.sub(r"[✅❌⭕⛔🔴🔵🟡🟢⚠️⭐⏸🆕✨🏆🔺▪◆●⏳]+", "", _s)
        _s = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", "", _s)
        _s = re.sub(r"§\s*[一二三四五六七八九十\d.]+[a-z]?", "", _s)
        _s = re.sub(r"(?:上游件|上游|宪法禁区|冻结清单)\s*", "", _s)
        _s = re.sub(r"（\s*[／/·、，\-—\s]*\s*）", "", _s)
        _s = re.sub(r"（\s*）", "", _s)
        _s = re.sub(r"（\s+", "（", _s)
        _s = re.sub(r"\s+）", "）", _s)
        _s = re.sub(r"[ \t]{2,}", " ", _s)
        _s = re.sub(r"[，、；]{2,}", "，", _s)
        # 🔴 2026-12-11 独立玩家面文本审计：卡库正文仍可能带研发批注，
        #    这里只做显示层归一（⛔ 不改 SOLUTION_CARDS 数据，⛔ 不碰剧透信息）。
        _s = _s.replace("设计内豁免", "本条不作反驳")
        _s = _s.replace("判据级", "依据")
        _s = _s.replace("判据", "依据")
        _s = _s.replace("实装", "呈现")
        _s = re.sub(r"(?<!不)投放", "呈现", _s)
        _s = _s.replace("层绑定", "线索相关")
        _s = _s.replace("三维绑定", "三重关联")
        _s = _s.replace("绑定", "关联")
        _s = _s.replace("动机层", "动机")
        _s = _s.replace("人物层表", "人物表")
        _s = _s.replace("案层实现呈现", "案情推进呈现")
        _s = _s.replace("不得加码", "不宜过度推断")
        _s = _s.replace("尚无定论细节", "细节尚无定论")
        _s = _s.replace("竞争解", "另一种读法")
        _s = _s.replace("可选终点", "一种可能")
        _s = _s.replace("并列变体", "并列读法")
        _s = _s.replace("已改判陷阱", "陷阱")
        _s = _s.replace("改判", "改写")
        _s = _s.replace("头注", "开头说明")
        _s = _s.replace("裁定", "定论")
        _s = _s.replace("待定论", "尚无定论")
        # 🔴 2026-12-14（F03 补漏）：卡库仍有「未裁定／标注待定／标注待查／判定为弱」
        #    这类研发口径直上屏（U2-W3／U2-W9／U3-W3／U5-S6 实证）。只改显示层。
        _s = _s.replace("未定论", "尚无定论")
        _s = _s.replace("标注待定", "尚无定论")
        _s = _s.replace("标注待查", "尚无定论")
        _s = _s.replace("判定为弱", "未必充分")
        # 🔴 2026-12-14（F03 补漏·二）：卡号/层号被摘掉后留下的残句。
        #    P-P11「支点：R11＋R12＋R13（L5 的全部证据…）」→「（的全部证据…）」；
        #    U7-M1「…拆穿者——L5 的“最大受益者”」→「——的“…”」。
        _s = re.sub(r"（\s*的", "（", _s)
        _s = re.sub(r"(——|—)\s*的", r"\1", _s)
        # 数学记号上屏（P-P8「≥2 个明示支点」）：≥/≤ 换可读说法，⛔ 不改数据。
        _s = re.sub(r"≥\s*(\d+)", r"至少 \1", _s)
        _s = re.sub(r"≤\s*(\d+)", r"至多 \1", _s)
        # QA 第十六批：真机走查发现「补可证伪伪解」清洗后残留「补可证伪另一种读法」；
        # 「不可证伪：」是判定口径、不是玩家话。只改显示层，数据仍保留研发分类。
        _s = _s.replace("补可证伪伪解", "另一种读法")
        _s = _s.replace("不可证伪：", "不能据此排除：")
        # 🔴 2026-12-11 第三轮：卡库 summary/rebuttals 仍残留的解答分类与层结构词。
        #    只改显示层；数据仍保留研发分类供内部查阅。
        _s = _s.replace("正向解答候选", "一种可能的读法")
        _s = _s.replace("正向解答", "这一读法")
        _s = _s.replace("真解候选", "一种可能的读法")
        _s = _s.replace("真解答", "这一读法")
        _s = _s.replace("真解", "这一读法")
        _s = _s.replace("伪解答", "另一种读法")
        _s = _s.replace("伪解", "另一种读法")
        _s = _s.replace("归因必须绑", "要把人物和手法一起看")
        _s = _s.replace("人物不得与手法脱钩", "人物不能和手法脱开")
        _s = _s.replace("归因可换", "解释可以换")
        _s = _s.replace("单一归因", "单一解释")
        _s = _s.replace("归因层", "解释的层次")
        _s = _s.replace("归因", "解释")
        _s = _s.replace("事实层", "明写的事实")
        _s = _s.replace("现象层", "现场的样子")
        _s = re.sub(r"第[一二三四五六七八九十\d]+层", "更深一层", _s)
        _s = _s.replace("下一层", "更深一层").replace("更高层", "更深一层").replace("本层", "这一层")
        _s = _s.replace("本卡", "这一条")
        _s = _s.replace("单元", "这一案")
        _s = _s.replace("补表", "补充对照")
        _s = _s.replace("Flag", "标记").replace("flag", "标记")
        _s = _s.replace("新增读法 标记", "新增的一种读法")
        _s = _s.replace("正向候选", "一种可能的读法")
        _s = _s.replace("另一种读法候选", "另一种读法")
        _s = _s.replace("这一读法候选", "这一读法")
        _s = _s.replace("待实现设计定论细节", "细节尚无定论")
        _s = _s.replace("待实现设计定论", "尚无定论")
        _s = _s.replace("待实现设计细化", "细节尚无定论")
        _s = _s.replace("待实现设计", "尚无定论")
        _s = _s.replace("待实现定论", "尚无定论")
        _s = re.sub(r"待\s*[A-Z]?\s*[-－]?\s*\d*\s*实现(?:设计)?(?:定论|裁定|细化)?(?:细节)?", "尚无定论", _s)
        _s = _s.replace("实现时", "写到这一步时")
        _s = _s.replace("实现纪律", "写作纪律")
        _s = _s.replace("实现方式", "做法")
        _s = _s.replace("这一层的实施者", "这一条的实施者")
        _s = _s.replace("错在解释的层次级、对在现象", "错在解释，不在现场")
        _s = _s.replace("错在解释的层次、对在现象", "错在解释，不在现场")
        _s = _s.replace("层次级", "层次")
        _s = _s.replace("被推翻的层", "被推翻的读法")
        _s = _s.replace("疑点见。", "疑点仍悬着。")
        _s = _s.replace("母题注：", "母题：")
        _s = re.sub(r"按\s*(?=[，。；、])", "", _s)
        _s = _s.replace("改编原创", "本作新增")
        _s = _s.replace("孤儿待补", "尚无定论")
        _s = _s.replace("孤儿", "悬置")
        _s = _s.replace("本批", "")
        _s = _s.replace("标注待定（下一批查证）", "尚无定论")
        _s = _s.replace("明示待定", "尚无定论")
        _s = _s.replace("不得自行加码", "不宜过度推断")
        _s = _s.replace("空格是资产，悬置处理", "这里留白")
        _s = _s.replace("待 U-6 实现设计裁定", "尚无定论")
        _s = _s.replace("待 U-6 实现设计细化", "尚无定论")
        _s = _s.replace("待 U-6 实现设计", "尚无定论")
        _s = _s.replace("待实现设计", "尚无定论")
        _s = _s.replace("未裁定", "尚无定论")
        _s = _s.replace("待裁定", "尚无定论")
        _s = _s.replace("未绑定层", "未与后续线索绑定")
        _s = _s.replace("alibi", "不在场证明")
        # QA278：玩家面统一显示「日纱」；「日纱位」是研发口径（原作文本 0 命中）。
        _s = _s.replace("日纱位", "日纱")
        _s = re.sub(r"触发(?:（[^）]*）)?：.*$", "", _s)
        _s = re.sub(r"教训＝[^。]*。", "", _s)
        _s = re.sub(r"已闭合：[^。]*。", "", _s)
        _s = _s.replace("标注待查", "尚无定论").replace("状态待查", "尚无定论").replace("待查", "尚无定论")
        _s = _s.replace("尚无定论定论", "尚无定论")
        _s = _s.replace("圣经既有定性", "书中明写")
        _s = _s.replace("本作新增层", "另一种读法").replace("本作新增", "另一种读法")
        _s = _s.replace("元层", "更深一层").replace("叙述层", "叙述").replace("案件机制", "案情")
        _s = _s.replace("挂科处②", "").replace("挂科", "")
        _s = re.sub(r"(?<![\d.])\d{1,2}\.\d{1,2}[①-⑳]?(?![\d.])", "", _s)
        _s = _s.replace("宪法 #3", "既定规则").replace("宪法#3", "既定规则").replace("宪法", "既定规则")
        _s = _s.replace("查既定规则表", "先核对设定").replace("既定规则表", "设定表")
        _s = _s.replace("既定规则依据", "既定设定")
        _s = re.sub(r"（检验[^）]*）", "", _s)
        _s = _s.replace("U 系列", "这一组案件")
        _s = _s.replace("判定", "判断")
        _s = _s.replace("本作", "这本书")
        _s = _s.replace("玩家", "读者")
        _s = _s.replace("perfect", "完整达成")
        _s = _s.replace("改编", "改写")
        _s = re.sub(r"（[^）]*不得写[^）]*）", "", _s)
        _s = re.sub(r"（[^）]*原写[^）]*）", "", _s)
        _s = re.sub(r"（[^）]*改写[^）]*）", "", _s)
        _s = re.sub(r"（方向注意：[^）]*）", "", _s)
        _s = re.sub(r"留档：[^。]*。", "", _s)
        _s = re.sub(r"公平性红线[^。]*。", "", _s)
        # 删号后的残句清理（⛔ 不产出「由认领」「支点＝。」这类碎片）
        _s = re.sub(r"（\s*层\s*）", "", _s)
        _s = re.sub(r"【[^】]*】", "", _s)
        _s = re.sub(r"\b[HPURQ]\s*[-－]\s*\d{1,3}\b", "", _s)
        _s = _s.replace("由 认领", "无人认领").replace("由认领", "无人认领")
        _s = _s.replace("既定规则依据", "既定设定")
        _s = _s.replace("未定论", "尚无定论")
        _s = _s.replace("状态尚无定论：", "目前：")
        _s = _s.replace("本 WHY 位", "此处")
        _s = re.sub(r"依据\s*「\s*」", "依据", _s)
        _s = re.sub(r"依据\s*[；;，,]\s*", "依据", _s)
        _s = re.sub(r"支点\s*＝\s*。", "支点尚无定论。", _s)
        _s = re.sub(r"＝\s*。", "尚无定论。", _s)
        _s = re.sub(r"[，、；：]\s*[／/]\s*(?=[）】])", "", _s)
        _s = re.sub(r"[（【]\s*[／/]\s*[，、；：]\s*", "（", _s)
        _s = re.sub(r"[，、；：]\s*[／/]\s*", "，", _s)
        _s = re.sub(r"[／/]\s*[）】]", "）", _s)
        _s = re.sub(r"与\s*[／/]\s*", "与", _s)
        _s = re.sub(r"——\s*[，、；：]", "——", _s)
        _s = re.sub(r"[，、；：]\s*——", "——", _s)
        _s = re.sub(r"[，、；：]\s*[）】]", "）", _s)
        _s = re.sub(r"[（【]\s*[，、；：]", "（", _s)
        _s = re.sub(r"[—\-–]+\s*$", "", _s)
        _s = re.sub(r"——\s*～\s*", "——这", _s)
        _s = re.sub(r"依据(?=支点)", "依据；", _s)
        _s = re.sub(r"依据(?=与)", "依据，", _s)
        _s = re.sub(r"状态(?:尚无定论)?[：:]", "目前：", _s)
        _s = re.sub(r"状态\s*(?:尚无定论)?[：:]", "目前：", _s)
        _s = re.sub(r"为\s*的实施者", "是实施者", _s)
        _s = _s.replace("为的实施者", "是实施者")
        _s = re.sub(r"\s+（", "（", _s)
        _s = re.sub(r"([：:])\s*[–—\-]\s*", r"\1", _s)
        _s = re.sub(r"层(人物|手法|实施者|解答)", r"相关\1", _s)
        _s = re.sub(r"([：:])\s*[，、；]\s*", r"\1", _s)
        _s = re.sub(r"^\s*定论[：:]\s*", "", _s)
        _s = re.sub(r"\s*——\s*", "——", _s)
        _s = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", _s)
        _s = re.sub(r"(?<=[，。；：、！？])\s+", "", _s)
        _s = re.sub(r"\s+(?=[，。；：、！？])", "", _s)
        # 🔴 2026-12-11 第二轮：删号/删括注后留下的残句与空标点修整
        _s = re.sub(r"^[\s：:，,、；;。]+", "", _s)
        _s = re.sub(r"[（【]\s*[）】]", "", _s)
        _s = re.sub(r"[（【]\s*[，、；：／/]+\s*[）】]", "", _s)
        _s = re.sub(r"[：:]\s*[。；;]", "。", _s)
        _s = re.sub(r"[，、；]\s*[。；;]", "。", _s)
        _s = re.sub(r"[，、；：]\s*[／/]\s*", "，", _s)
        _s = re.sub(r"[／/]\s*[。；;]", "。", _s)
        _s = re.sub(r"[（【]\s*[／/]\s*", "（", _s)
        _s = re.sub(r"\s*[／/]\s*[）】]", "）", _s)
        _s = re.sub(r"与\s*(?=[，。；：、）】])", "", _s)
        _s = re.sub(r"^正向解答[：:]\s*[。；]?$", "", _s)
        _s = re.sub(r"（[^）]*[A-Z]\d+[^）]*＝[^）]*）", "", _s)
        _s = re.sub(r"必须与\s*分开", "两者不同", _s)
        _s = re.sub(r"#\d+", "", _s)
        _s = re.sub(r"[：:]\s*——\s*", "", _s)
        _s = re.sub(r"\s+[／/]\s*(?=[。；，、])", "", _s)
        _s = re.sub(r"[（【]\s*[）】]", "", _s)
        _s = re.sub(r"^正向解答[。；]?$", "", _s)
        _s = re.sub(r"与\s*(?=冲突|矛盾|相反|一致|相同|有关|无关)", "", _s)
        _s = re.sub(r"是的(?=(?:实施者|真凶|凶手|主谋|执行者|共犯|犯人|作者|答案))", "是", _s)
        _s = re.sub(r"[，、；：]{2,}", "，", _s)
        # 2026-12-11：卡库正文里的覆盖率/百分比与 x/N 也是内部统计口径，
        # 显示层转写为定性说法（⛔ 不改 SOLUTION_CARDS 数据）。
        _s = re.sub(r"覆盖率[^0-9%]{0,8}\d+(?:\.\d+)?%", "能解释的范围有限", _s)
        _s = _s.replace("覆盖率不足", "能解释的太少").replace("覆盖率", "能解释的范围")
        _s = re.sub(r"\b\d+\s*/\s*\d+\s*案", "一案", _s)
        # 删号后的最终残句收口（在全部编号/括注清洗之后执行）
        _s = _s.replace("疑点见。", "疑点仍悬着。")
        _s = _s.replace("单一解释解释", "单一解释")
        _s = _s.replace("9 这一案各配", "每一案各配")
        _s = _s.replace("解释于", "归到")
        _s = _s.replace("是的结论", "这一读法的结论")
        _s = _s.replace("现场现象", "现场情况")
        _s = _s.replace("误诊在被明确归到", "误诊被明确归到")
        _s = _s.replace("现象（", "现场（")
        _s = _s.replace("现象不可改", "现场不可改")
        _s = _s.replace("她是一种可能的读法", "她是一个可能的方向")
        # 🔴 2026-12-14：删号/替换叠加产生的残句（实测自卡库反证条目）
        _s = _s.replace("尚尚无定论", "尚无定论")
        _s = _s.replace("无实施者承接", "没有人承接")
        _s = _s.replace("呈现时须区分", "处理时须区分")
        _s = _s.replace("呈现时不得把", "处理时不要把")
        _s = _s.replace("它是的项", "它是没有说通的地方")
        _s = re.sub(r"（\s*(?:强|弱|中|一般|良好)\s*）", "", _s)
        _s = re.sub(r"（\s*对应关系见\s*）", "", _s)
        _s = re.sub(r"^侧[：:]\s*", "", _s)
        _s = re.sub(r"^目前[：:]\s*", "", _s)
        _s = re.sub(r"^[：:，,、；;。\s]+", "", _s)
        # 🔴 2026-12-14 第二轮扫描：人物卡的「实施者」是人物层表分类词，玩家面改口语。
        _s = _s.replace("这一条的实施者", "这一条里动手的人")
        _s = _s.replace("这一相关实施者", "相关的动手的人")
        _s = _s.replace("实施者候选", "可能的动手的人")
        _s = _s.replace("实施者", "动手的人")
        _s = _s.replace("（人物层）", "（人物一侧）").replace("人物层", "人物")
        _s = _s.replace("手法层", "手法").replace("本 WHY", "此处")
        _s = re.sub(r"（\s*[—\-–]{1,3}\s*）", "", _s)
        _s = re.sub(r"～\s*", "", _s)
        # 🔴 2026-12-14 F03：删号之后残留的**裸卡号与斜杠碎句**（实测 29＋11 条）。
        #    例：删掉「H20／H21」后留下「／：门内把手…」；「见 M5 卡」「A4 需利用…」。
        #    ⛔ 只删「独立成词」的单字母＋1~2 位数字，⛔ 不动「3:00」「1920×1080」这类数字。
        _s = re.sub(r"(?<![A-Za-z0-9])[A-Z]{1,2}\d{1,3}\s*卡", "另一条", _s)
        _s = re.sub(r"(?<![A-Za-z0-9])[A-Z]{1,2}\d{1,3}(?![0-9A-Za-z])", "", _s)
        _s = re.sub(r"^[\s／/：:，、；;]+", "", _s)          # 行首「／ 」「／：」
        _s = re.sub(r"[／/]\s*(?=[：:，。；、）])", "", _s)    # 句中悬空斜杠
        _s = re.sub(r"\s*[／/]\s*$", "", _s)
        # WHY／HOW 是卡库的层内缩写（「WHY-密室：伪装自杀」会直接出现在标题上）
        _s = _s.replace("WHY-密室：", "密室动机：").replace("WHY-", "动机-").replace("HOW-", "手法-")
        _s = _s.replace("HOW", "手法").replace("WHY", "动机").replace("的密室 手法", "密室的解法")
        _s = re.sub(r"[（(]\s*[＝=]\s*[）)]", "", _s)          # 「（＝）」
        _s = re.sub(r"^[：:，、；。\s]+", "", _s)              # 删「（＝）」后留下的行首冒号
        _s = _s.replace("与的", "与").replace("的的", "的").replace("了了", "了")
        # 成对的半角引号转中文引号（本作正文用「」；⛔ 只在本串内成对时替换）
        for _ in range(20):
            _new = re.sub(r'"([^"\n]*)"', "「\\1」", _s, count=1)
            if _new == _s:
                break
            _s = _new
        # 研发判断改叙事口吻（F03 点名的「无层采用」「建议作…保留」）
        _s = _s.replace("无层采用", "案情用不上")
        _s = _s.replace("建议作香月独白保留", "更适合留在香月的独白里")
        _s = _s.replace("原作明写的事实", "书中明写").replace("明写的事实禁区", "书中写定的地方")
        _s = re.sub(r"[·・]\s*禁区，不做行号回指", "，不再回指具体位置", _s)
        _s = _s.replace("（悬置项·全书无下文）——不得回收、不得与白粉（Dohran）串线。",
                        "——此后没有再提，也不必与别的粉末并成一条。")
        _s = _s.replace("原作含糊其辞是留白——可让角色问出，不得回答（不宜过度推断）。",
                        "原作故意含糊，这里只能停在问句上。")
        _s = _s.replace("（悬置、全书无下文、禁止回收）", "（此后没有再提）")
        _s = _s.replace("字同物异，不得串成一条。", "名字相同，其实是两样东西。")
        # 删号残留：孤立的右引号（「…」）随后的括号、两侧带空格的斜杠、标点后的空格
        #   例（U4-E9）：原「⛔ 但无层采用（上游 §8.2 判据「保留（不被硬否）」）」
        #   ⇒ 删号后剩「但案情用不上」）。」；U4-M5 剩「相比 ／ 缺一切支点」。
        if _s.count("」") > _s.count("「"):
            _s = re.sub(r"」\s*[）)]", "）", _s)
            _s = _s.replace("」", "", _s.count("」") - _s.count("「"))
        _s = re.sub(r"\s[／/]\s", "", _s)
        _s = re.sub(r"([，。；：、！？])\s+", r"\1", _s)
        if _s.count("）") > _s.count("（"):
            # 先消掉「删掉括注内容后留下的空括号组」，再从尾部摘掉落单的右括号
            _s = re.sub(r"[（(]\s*[）)]", "", _s)
            for _ in range(4):
                if _s.count("）") <= _s.count("（"):
                    break
                _k = _s.rfind("）")
                _s = _s[:_k] + _s[_k + 1:]
        _s = _s.replace("链步骤", "线索链")
        _s = re.sub(r"相比\s*(?=[缺少])", "相比它们", _s)   # 「相比 ／ 缺一切支点」→「相比它们缺…」
        # 替换留下的空格收口（「书中明写 ，」→「书中明写，」；「见 另一条」→「见另一条」）
        _s = re.sub(r"\s+(?=[，。；：、！？）])", "", _s)
        _s = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", _s)
        _s = re.sub(r"  +", " ", _s)
        # 删号后「为 / 的」「也是的反证」这类断句（U1-B5 实测）
        _s = re.sub(r"为\s*[／/]\s*的", "为", _s)
        _s = _s.replace("也是的反证", "也是它的反证")
        # 🔴 2026-12-14 F03 第四轮：400 卡全量清洗后仍上屏的三处研发写法（均在 summary）。
        #    只做显示层定点归一；卡库数据与真相圣经源文保留原样。
        _s = re.sub(r"Dohran\s*＝\s*舞台演员用白色颜料", "戏剧油彩是舞台演员用的白色颜料", _s)
        _s = _s.replace("呼应「演出」母题", "呼应「演出」这一主题")
        _s = _s.replace("比拟系统本身驱动本案", "比拟本身推动着案情")
        _cn_digits = "零一二三四五六七八九"
        def _hs_day_cn(_m):
            _n = int(_m.group(1))
            if _n <= 10:
                return "第" + _cn_digits[_n] + "天"
            return "第" + str(_n) + "天"
        _s = re.sub(r"Day\s*(\d{1,2})\b", _hs_day_cn, _s)
        # 模板槽位收口（U6-S4 实测）：「手法＝（美国枪）」→「手法是美国枪」；
        # 空槽「动机＝。／人物＝，」→「动机尚无定论。」。
        _s = re.sub(r"(手法|动机|人物|凶手|支点|凶器)＝\s*[（(]([^）)]+)[）)]", r"\1是\2", _s)
        _s = re.sub(r"(手法|动机|人物|凶手|支点|凶器)＝(?=[，。；、）]|$)", r"\1尚无定论", _s)
        _s = re.sub(r"(?<=[一-鿿])\s+(?=[一-鿿])", "", _s)
        _s = _s.strip(" ，、；")
        # 🔴 2026-12-16 F03 第五轮：400 卡玩家面全量复查——删号/删括注后残留的残句、
        #    空主语与研发口吻（均在可见的摘要／可驳回反证里）。只做显示层定点改写；
        #    ⛔ 卡库数据与真相圣经源文保持原样。
        _s = _s.replace("同（本族视角）。", "与同族读法属同一视角。")
        _s = _s.replace("问题：为什么的死因是殴打致死？／主要解答：同（失误说）；或「殴打是凶手的固定手法」（同手法）。", "问题：为什么死者的死因是殴打致死？／主要解答：同「失误说」；或「殴打是凶手的固定手法」。")
        _s = _s.replace("问题：同一个凶手，为什么做密室、却全案不做密室？／主要解答：因为这一案要的不是「藏」，是「被发现的时间点」——密室＝把发现推后（藏），的储藏室＝把发现定时（露）。", "问题：同一个凶手，为什么第一案做密室、第二案却全案不做密室？／主要解答：因为这一案要的不是「藏」，是「被发现的时间点」——第一案的密室＝把发现推后（藏），第二案的储藏室＝把发现定时（露）。")
        _s = _s.replace("头从冷冻库取出发生在（第 3 天放柜子让山部看到）之前，冷冻库／入殓所是关键场所。", "头从冷冻库取出发生在「第 3 天放柜子让山部看到」之前，冷冻库／入殓所是关键场所。")
        _s = _s.replace("戒指是「身份的物证」——与（便笺）、（额发）同族：以随身物指认身份。", "戒指是「身份的物证」——与「便笺」「额发」同族：以随身物指认身份。")
        _s = _s.replace("日纱簇（绢代）是相关的动手的人——与（「日纱」＝绢代）关联。", "日纱簇（绢代）是相关的动手的人——与「日纱＝绢代」那条读法相互关联。")
        _s = _s.replace("支点：（全部证据／三把钥匙）；软证据的性质", "支点：全部证据（三把钥匙）；软证据的性质")
        _s = _s.replace("它把的每条证据反转：", "它把每一条证据都反过来读：")
        _s = _s.replace("支点：（伊都书桌上有一封寄给河原町侦探、未拆的信，原作明示）；（委托信署名伊都，约 12 月 2 日 10 点）", "支点：伊都书桌上有一封寄给河原町侦探、未拆的信（原作明示）；委托信署名伊都（约 12 月 2 日 10 点）")
        _s = _s.replace("它是的必要前件", "它是更深一层结论的必要前件")
        _s = _s.replace("支点（全部原作明示，P 家族中最扎实的一条）：", "支点（全部原作明示，同类读法中最扎实的一条）：")
        _s = _s.replace("须依赖动机补给 M-06（① 将计就计型", "须依赖动机上的补充（① 将计就计型")
        _s = _s.replace("香月是可能的动手的人——无不在场证明（ 判断本这一案未）。", "香月可能是动手的人——没有不在场证明（记录里查不到她的行踪）。")
        _s = _s.replace("她体内流着今镜家的血脉→ 她本来就该在名单上——裁决了 vs 的正面分歧。", "她体内流着今镜家的血脉 → 她本来就该在名单上——了结了「灭口」与「她本就在名单上」这两种说法的正面分歧。")
        _s = _s.replace("的否定理由是错的（「陌生人不能在宅内游荡」——而椎月就在宅内地牢）：原作故意让角色用错误理由否掉假设，模板照搬句式即可。", "否定它的理由本身就站不住：对方说「陌生人不能在宅内游荡」，而椎月就在宅内地牢——书中特意让角色用一个错的理由否掉了这条假设。")
        _s = _s.replace("本条的真实排除力＝（门扉新指纹仅二人）／–（三封信的作者均在宅内人际网内）。", "它真正的排除力在两处：门扉上的新指纹只指向两个人；三封信的作者都在宅内人际网内。")
        _s = _s.replace("与（躯体先发现的计划）方向相反。", "与原计划「躯体先被发现」方向相反。")
        _s = _s.replace("与直接竞争；与（原计划躯体先被发现）冲突——若成立则木更津的核心判词作废。", "与「头先被发现是意外」直接竞争；与原计划「躯体先被发现」冲突——若成立则木更津的核心判词作废。")
        _s = _s.replace("与（外来入侵者）同命运：宅内知识门槛全拒且无任何雇佣线索（动机）。", "与「外来入侵者」同命运：宅内知识门槛全拒，且无任何雇佣线索（动机）。")
        _s = _s.replace("与（椎月）同属「 名单误列的不在场者」（同批修正）。", "与椎月同属「名单误列的不在场者」（同批修正）。")
        _s = _s.replace("固定手法读法的支点＝ 后脑被打昏与本案殴打致死同型——", "固定手法读法的支点是：第一案后脑被打昏，与本案殴打致死同型——")
        _s = _s.replace("状态「—」：与均为另一种读法，且与（躯体先被发现）冲突（悬置检查已标呈现需注明）——此处暂不收敛。", "目前：「运输需要」与「演出」都只是另一种读法，且「演出」与原计划「躯体先被发现」冲突（这一点还没有定论）——此处暂不收敛。")
        _s = _s.replace("依据：（全案故意不做密室）＋两处不上锁——同一个凶手两个完全相反的处理，对照实验成立。", "依据是「全案故意不做密室」＋两处不上锁——同一个凶手两种完全相反的处理，正好构成对照。")
        _s = _s.replace("状态「—」：（针对性羞辱）判断案情用不上；「戏剧性的一幕」为弱解——两解均不收敛。", "目前：「针对性羞辱」这个方向对案情没有帮助；「戏剧性的一幕」也偏弱——两种解释都还不成立。")
        _s = _s.replace("与（夕颜明言「平时房门总是锁着的」）冲突：若是外人，不会知道「平时锁着」。", "与夕颜明言「平时房门总是锁着的」相冲突：若是外人，不会知道「平时锁着」。")
        _s = _s.replace("无支撑：（寿衣说）更自然——换装反而徒增开棺作业风险，动机仅挂（侮辱尸体），同样案情用不上。", "没有支撑：「寿衣说」更自然——换装反而徒增开棺作业的风险，动机也只剩下「侮辱尸体」，同样对案情没有帮助。")
        _s = _s.replace("这一读法，（山部看到头）——使用时点在，取出必在其前（链条）。", "这属于正向解答：山部看到头（第二案）时它已经在被使用——使用时点在第二案，取出必在其前（与上一条连成链条）。")
        _s = _s.replace("与（戒指是她自己的）直接冲突。", "与「戒指是她自己的」直接冲突。")
        _s = _s.replace("正向依据：与（SHIITSUKI 刻印）咬合——物证指认身份的手法与此前同族。", "正向依据：与 SHIITSUKI 刻印相合——用随身物指认身份的手法与此前同族。")
        _s = _s.replace("需解释项：与（「不走运」动机）同源——属叙述解读，不得坐实为案情机制。", "需要解释的是：它与「不走运」这个动机同出一源——属于叙述上的解读，不能坐实成案情机制。")
        _s = _s.replace("一种可能的读法：＋ 连带定论（主线下毒者＝绢代）支撑。", "一种可能的读法：有连带定论（主线下毒者＝绢代）支撑。")
        _s = _s.replace("是解释型而非行动型：它解释", "这一读法是解释型而非行动型：它解释")
        _s = _s.replace("与-b 的分歧：说「代言人」、-b 说「掩护者」——", "两种读法的分歧：一种说「代言人」，另一种说「掩护者」——")
        _s = _s.replace("与关系是竞争：把「凶手」改为「掩护者」，", "与另一种读法的关系是竞争：把「凶手」改为「掩护者」，")
        _s = _s.replace("泛泛的「可能还有人是假的」 不得入库，呈现必须在文本内指名具体是哪一处（例如「静马实为畝傍」）并给出至少 2 个明示支点；指名后可证伪。", "泛泛一句「可能还有人是假的」不能作数，必须在文本里指名具体是哪一处（例如「静马实为畝傍」），并给出至少 2 个明示支点；指名之后才可以证伪。")
        _s = _s.replace("须由 M-13① 白粉即证据型补上（为何独独畝傍的脸被涂白）。", "须由「白粉即证据」这一型补上（为何独独畝傍的脸被涂白）。")
        _s = _s.replace("能解释的范围有限，只解释局部矛盾）、机会检验弱（需补充「替换发生在何时、如何完成」。", "能解释的范围有限（只解释局部矛盾），机会检验也弱（需补充「替换发生在何时、如何完成」）。")
        _s = _s.replace("能解释的范围有限，只补前史不改结论）；证伪条件：若发现伊都其实不希望侦探介入（例如她与凶手有共谋，失效。", "能解释的范围有限（只补前史，不改结论）；证伪条件是：若发现伊都其实不希望侦探介入（例如她与凶手有共谋），这一读法便失效。")
        _s = _s.replace("必须回退到 ＝绢代（致命弱点）。", "必须回退到「凶手是绢代」这个答案（致命弱点）。")
        _s = _s.replace("若的证据全部可反解读，", "若那些证据全部可以反过来读，")
        _s = _s.replace("文本内不可判断：读法 vs 读法不定论孰优孰劣——", "文本内不可判断：两种读法分不出谁高谁低——")
        # 2026-12-17 F03 第十七轮：删号后仍残留的内部工艺词与跨卡引用断句。
        # 只做显示层归一；卡库源文保留卡号、行号和创作备注。
        _s = re.sub(r"（意象出处[^）)]*；动机侧背景[^）)]*）", "", _s)
        _s = _s.replace("无任何层采用", "案情用不上")
        _s = _s.replace("动机侧支点", "动机上的支点")
        _s = _s.replace("动机侧背景", "动机背景")
        _s = _s.replace("（动机侧）", "（动机）")
        _s = _s.replace("下一批查", "还需对照")
        _s = _s.replace("可保留为疑点", "仍可作为疑点")
        _s = _s.replace("没有任何原作事实可回指", "书中没有对应事实支撑")
        _s = _s.replace("原作无对应事实可回指", "书中没有对应事实")
        _s = _s.replace("无原作事实可回指", "书中没有对应事实")
        _s = re.sub(r"——?\s*不得回指原作行号加码。?", "。", _s)
        _s = _s.replace("原作依据", "书中依据")
        _s = _s.replace("不得让答（它答不了不在场证明诡计）", "但它回答不了不在场证明的诡计")
        _s = _s.replace("本条是的手法底座", "这是这一手法的基础")
        _s = re.sub(r"与（([^）]+)）咬合", r"与「\1」吻合", _s)
        _s = _s.replace("与咬合的是", "相吻合的是")
        _s = _s.replace("与咬合", "与已知线索吻合")
        _s = _s.replace("咬合", "吻合")
        _s = re.sub(r"（\s*）", "", _s)
        _s = re.sub(r"[，；;]\s*。", "。", _s)
        _s = re.sub(r"：\s*。", "。", _s)
        _s = re.sub(r"\s+(?=[，。；：、！？）])", "", _s)
        if re.fullmatch(r"[—\-–／/·、，。\s]*", _s):
            return ""
        return _s.strip()

    @lru_cache(maxsize=4096)
    def _hs_player_text_cached(s):
        return _hs_player_text_uncached(s)

    def hs_player_text(s):
        # O02：清洗规则是纯字符串函数，而手帐每次切案/重绘都会重复处理同一批卡面。
        # 只缓存字符串入参；不可哈希的异常入参退回原路径，避免影响调用方。
        if not s:
            return ""
        try:
            return _hs_player_text_cached(str(s))
        except TypeError:
            return _hs_player_text_uncached(str(s))

    def hs_player_title(s):
        """标题显示层清洗：去掉卡号、层号与研发括注（⛔ 不改数据）。"""
        _s = str(s or "")
        # 含卡号/层号的括注整段删（（U3-P06）（H28）（L4）（与 H28 便笺…同族））
        _s = re.sub(r"[（(][^）)]*[HPURQ]\s*[-－]\s*\d{1,3}[^）)]*[）)]", "", _s)
        _s = re.sub(r"[（(][^）)]*(?:[A-Z]{1,3}\d{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}|[A-Z]{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}|[A-Z]{1,3}\d{1,3}|L[1-6])[^）)]*[）)]", "", _s)
        # 裸露卡号/层号
        _s = re.sub(r"[A-Z]{1,3}\d{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}", "", _s)
        _s = re.sub(r"[A-Z]{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}", "", _s)
        _s = re.sub(r"(?<![A-Za-z])[A-Z]{1,3}\d{1,3}(?![A-Za-z0-9])", "", _s)
        _s = hs_player_text(_s)
        _s = re.sub(r"[ \t]{2,}", " ", _s)
        return _s.strip(" —-–·")

    def hs_proposer(s):
        """提出者（玩家可见）：只留第一个「（」之前的角色名；纯开发词则隐藏。"""
        if not s:
            return ""
        p = re.split(r"[（(]", str(s))[0].strip(" —-–；;＋+")
        p = re.sub(r"^\s*[A-Z]{1,3}\d{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}\s*", "", p)
        p = re.sub(r"^\s*[A-Z]{1,3}\s*[-－]\s*[A-Z]{1,3}\d{1,3}\s*", "", p)
        p = hs_player_text(p)
        if p in ("", "—", "-", "可提出", "原作文本", "系统级", "层", "解答", "新洞察"):
            return ""
        # 2026-12-11 玩家面白名单：研发批注（8.4③／not in runtime／上游本批…）
        # 不能原样当作「提出者」上屏。
        if re.search(r"[0-9A-Za-z]", p):
            return ""
        if any(_bad in p for _bad in ("上游", "本批", "洞察", "判据", "层", "解答",
                                      "系统", "原作", "圣经", "真相", "权威", "定性",
                                      "明示", "书中明写", "既定规则", "设定",
                                      "待", "设计", "实装", "投放",
                                      "绑定", "裁定", "默认", "条款", "核心", "支点",
                                      "前提", "母题", "挂科")):
            return ""
        if len(p) > 12:
            return ""
        return p

    def hs_player_unit_coverage_list():
        """玩家视角覆盖率（2026-10-07 重做·对齐设计文档《推理游戏借鉴机制总报告》§3.1）：
        「你的归因解释了 7 个单元中的几个」——回**逐单元布尔列表**（长度 7，U1→U7）。
        口径：某单元存在 ≥1 张被判定为 verified 的假设卡 → 该单元已说通。
        ⛔ 只给玩家侧数据：不含层号 / 真解名 / 覆盖率百分比 / official answer。"""
        _done = set()
        for _sid, _r in hs_main_results().items():
            if _r != "verified":
                continue
            _c = SOLUTION_CARDS.get(_sid)
            if _c and str(_c.get("case", "")).startswith("U"):
                _done.add(str(_c.get("case")))
        return [("U%d" % _i) in _done for _i in range(1, 8)]

    # ================================================================
    # 假设组合推理系统（2-3 张卡组合提交 → 涌现式关系检测）
    # ================================================================

    def hs_combo_toggle():
        """切换组合模式。互斥：打开时关闭其他模式。"""
        _hs_set_mode("hs_combo_mode")
        store.hs_combo_sel = []
        store.hs_combo_result = None

    def hs_combo_visible_selection(sids=None):
        """Read only the distinct, currently visible cards in a combination."""
        if sids is None:
            sids = getattr(store, "hs_combo_sel", None)
        result = []
        for sid in sids or ():
            if isinstance(sid, str) and sid not in result and hs_visible(sid):
                result.append(sid)
                if len(result) == 3:
                    break
        return result

    def hs_combo_visible_result():
        result = getattr(store, "hs_combo_result", None)
        if not isinstance(result, dict):
            return None
        sids = hs_combo_visible_selection()
        if len(sids) < 2 or sids != result.get("sids"):
            return None
        return hs_combo_analyze(sids)

    def hs_combo_select(sid):
        """组合模式下选/取消一张卡（最多 3 张）。"""
        if not hs_visible(sid):
            return
        _sel = hs_combo_visible_selection()
        if sid in _sel:
            _sel.remove(sid)
        elif len(_sel) < 3:
            _sel.append(sid)
        if _sel != store.hs_combo_sel:
            store.hs_combo_sel = _sel
            store.hs_combo_result = None

    def hs_combo_clear():
        """清空组合选择。"""
        store.hs_combo_sel = []
        store.hs_combo_result = None

    def hs_combo_analyze(sids):
        """分析 2-3 张假设卡的关系，返回 dict:
        {
            "type": "synergy"|"conflict"|"progression"|"isolated",
            "text": str,
            "sids": list,
            "titles": list,
        }
        """
        if len(sids) < 2:
            return None
        _cards = [SOLUTION_CARDS.get(s) for s in sids]
        _cards = [_c for _c in _cards if _c]
        if len(_cards) < 2:
            return None

        _titles = [hs_escape(hs_player_title(_c.get("title", ""))) for s, _c in zip(sids, _cards)]
        _cases = [_c.get("case", "") for _c in _cards]
        _fams = [_c.get("fam", "") for _c in _cards]

        # ---- 关系检测 ----
        _all_same_case = len(set(_cases)) == 1
        _all_same_fam = len(set(_fams)) == 1

        if _all_same_case and _all_same_fam:
            # 同案同类只说明可比较，不代表两种说法互斥。
            return {
                "type": "conflict",
                "text": "这些说法谈的是同一件事。把它们放在一起，看看各自能解释什么。",
                "sids": list(sids),
                "titles": _titles,
            }
        elif _all_same_case and not _all_same_fam:
            # 同案异族 → 互补（不同视角看同一案件）
            return {
                "type": "synergy",
                "text": "同一案件的不同切面——把它们叠在一起，案件的形状开始清晰。",
                "sids": list(sids),
                "titles": _titles,
            }
        elif not _all_same_case:
            # 跨案 → 递进（不同案件可能有共同动机/手法）
            return {
                "type": "progression",
                "text": "不同案件放在一起看——也许凶手的手法，有某种一致性。",
                "sids": list(sids),
                "titles": _titles,
            }
        else:
            return {
                "type": "isolated",
                "text": "（这几张卡之间，似乎没有明显的联系。）",
                "sids": list(sids),
                "titles": _titles,
            }

    def hs_combo_submit():
        """组合模式提交：分析并返回结果，同时记录到时间线。"""
        _sids = hs_combo_visible_selection()
        _result = hs_combo_analyze(_sids)
        store.hs_combo_sel = _sids
        store.hs_combo_result = _result
        if _result is None:
            return None
        # 记录到时间线（组合条目）
        _titles = []
        for _s in _sids:
            _c = SOLUTION_CARDS.get(_s, {})
            _titles.append(hs_player_title(_c.get("title", "")))
        store.hs_timeline.append({
            "order": len(store.hs_timeline) + 1,
            "sid": "combo:" + ",".join(_sids),
            "title": "⊕ " + " + ".join(_titles),
            "result": _result.get("type", ""),
            "case": "combo",
        })
        hs_check_achievements()
        return None

    # ================================================================
    # 推理成就系统（追踪推理模式，隐性解锁成就标签）
    # ================================================================
    _ACHIEVEMENT_DEFS = {
        "first_doubt": {
            "name": "最初的怀疑",
            "desc": "第一次用证据去撞一个假设。",
            "trigger": "submitted >= 1",
        },
        "contradiction_finder": {
            "name": "矛盾之眼",
            "desc": "发现同一案件的两种同类说法都被证据驳回。",
            "trigger": "conflict >= 1",
        },
        "thorough": {
            "name": "全面思考者",
            "desc": "用证据检验过同一个案件的全部可见假设。",
            "trigger": "case_full >= 1",
        },
        "stubborn": {
            "name": "不撞南墙不回头",
            "desc": "对同一张被驳的卡反复提交 5 次。",
            "trigger": "retry_single >= 5",
        },
        "intuitive": {
            "name": "直觉者",
            "desc": "在没有持有相关证据时，准确判断了一个假设。",
            "trigger": "correct_none_drive",
        },
        "combo_master": {
            "name": "组合推理者",
            "desc": "完成一次假设组合分析。",
            "trigger": "combo >= 1",
        },
        "layer_breaker": {
            "name": "破层者",
            "desc": "驳回了当前能看到、也能被证据推翻的所有假设。",
            "trigger": "layer_full_reject",
        },
        "cross_case": {
            "name": "跨案推理者",
            "desc": "在三个及以上的案件中用证据检验过假设。",
            "trigger": "case_count >= 3",
        },
        "perfect_case": {
            "name": "完美案件",
            "desc": "将某个案件的全部可见假设用证据检验完毕。",
            "trigger": "case_full_any",
        },
        "speed_demon": {
            "name": "速度达人",
            "desc": "平均提交间隔不到 20 秒。",
            "trigger": "avg_gap < 20",
        },
        "contradiction_ender": {
            "name": "矛盾终结者",
            "desc": "在两组不同案件里，找到一边证实猜想、一边推翻猜想的同一条线索。",
            "trigger": "cross_conflict >= 2",
        },
        "deep_diver": {
            "name": "深潜者",
            "desc": "推理深度评级达到「深潜者」。",
            "trigger": "rating == deep",
        },
        "awakened_reader": {
            "name": "觉醒",
            "desc": "看穿了苍鸦城的另一种读法——这不是谋杀案。",
            "trigger": "hs_reflect_fired >= 10 AND hs_ai_reflect_fired >= 6",
        },
        "sacrificer": {
            "name": "献祭者",
            "desc": "看穿了香月的主动献祭——故事是亲手献出去的。",
            "trigger": "hs_reflect_fired >= 12",
        },
        "complicit_reader": {
            "name": "共谋者",
            "desc": "承认了观众的共谋——观看本身就是参与。",
            "trigger": "hs_reflect_fired >= 14",
        },
    }

    def hs_check_achievements():
        """扫描当前状态，解锁新成就。返回新解锁的成就列表。"""
        _new = []
        _total_submitted = sum(r in ("rejected", "verified", "partial") for r in hs_main_results().values())
        _conflicts = len(hs_conflict_pairs())
        _retries = _hs_main_retries()
        _max_retry = max(_retries.values()) if _retries else 0
        _combo_count = 1 if hs_combo_visible_result() else 0

        # 1. first_doubt
        if _total_submitted >= 1 and "first_doubt" not in store.hs_achievements:
            store.hs_achievements["first_doubt"] = True
            _new.append("first_doubt")

        # 2. contradiction_finder
        if _conflicts >= 1 and "contradiction_finder" not in store.hs_achievements:
            store.hs_achievements["contradiction_finder"] = True
            _new.append("contradiction_finder")

        # 3. thorough (某案件全部可见卡已提交)
        from collections import defaultdict
        case_submitted = defaultdict(set)
        case_total = defaultdict(set)
        for _sid in SOLUTION_CARDS:
            _c = SOLUTION_CARDS[_sid]
            _case = _c.get("case", "")
            if hs_visible(_sid):
                case_total[_case].add(_sid)
                # F02（2026-12-14）：只「记下念头」不算提交——与 hs_case_progress 同口径，
                # 否则把整案记一遍即可拿到「提交过全部假设」。
                if hs_tested(_sid):
                    case_submitted[_case].add(_sid)
        for _case in case_total:
            if case_submitted[_case] == case_total[_case] and len(case_total[_case]) >= 3:
                if "thorough" not in store.hs_achievements:
                    store.hs_achievements["thorough"] = True
                    _new.append("thorough")
                break

        # 4. stubborn
        if _max_retry >= 5 and "stubborn" not in store.hs_achievements:
            store.hs_achievements["stubborn"] = True
            _new.append("stubborn")

        # 提交时尚无线索，后来被直接证实。
        if "intuitive" not in store.hs_achievements and any(
                entry.get("first_result") == "thought" and entry.get("result") == "verified"
                and rc_confirms_hypothesis(entry.get("sid")) for entry in hs_timeline_get()):
            store.hs_achievements["intuitive"] = True
            _new.append("intuitive")

        if _combo_count >= 1 and "combo_master" not in store.hs_achievements:
            store.hs_achievements["combo_master"] = True
            _new.append("combo_master")

        # 不可证伪、只提供正向依据、没有驱动线索的卡不能作为驳回目标。
        _cur_layer = current_layer()
        layer_visible = set()
        layer_rejected = set()
        for _sid in SOLUTION_CARDS:
            _c = SOLUTION_CARDS[_sid]
            _l = int(_c.get("layer", 0) or 0)
            if _l <= _cur_layer and hs_visible(_sid) and hs_can_reject(_sid):
                layer_visible.add(_sid)
                if (hs_results or {}).get(_sid) == "rejected":
                    layer_rejected.add(_sid)
        if layer_visible and layer_rejected == layer_visible and len(layer_visible) >= 3:
            if "layer_breaker" not in store.hs_achievements:
                store.hs_achievements["layer_breaker"] = True
                _new.append("layer_breaker")

        # 7. cross_case (≥3个案件有提交)
        _case_count = sum(bool(case) and bool(ids) for case, ids in case_submitted.items())
        if _case_count >= 3 and "cross_case" not in store.hs_achievements:
            store.hs_achievements["cross_case"] = True
            _new.append("cross_case")

        # 8. perfect_case (某案件全部可见卡已提交，与 thorough 类似但不限≥3)
        if "perfect_case" not in store.hs_achievements and any(
                case_submitted[c] == case_total[c] for c in case_total):
            store.hs_achievements["perfect_case"] = True
            _new.append("perfect_case")

        # 9. speed_demon
        _speed_label, _ = hs_analyze_speed()
        if _speed_label == "直觉派" and "speed_demon" not in store.hs_achievements:
            # 二次确认：检查实际平均间隔
            _recs = store.hs_speed_records or []
            if len(_recs) >= 3:
                _gaps2 = [_recs[i]["ts"] - _recs[i-1]["ts"] for i in range(1, len(_recs)) if _recs[i]["ts"] > _recs[i-1]["ts"]]
                if _gaps2 and sum(_gaps2) / len(_gaps2) < 20:
                    store.hs_achievements["speed_demon"] = True
                    _new.append("speed_demon")

        # 10. 两组不同的跨案对照。hs_conflict_pairs 只统计同案卡片。
        _cross_conflicts = sum(c["type"] == "verified" for c in hs_case_graph())
        if _cross_conflicts >= 2 and "contradiction_ender" not in store.hs_achievements:
            store.hs_achievements["contradiction_ender"] = True
            _new.append("contradiction_ender")

        # 11. deep_diver (推理深度评级为深潜者)
        _rating = hs_replay_rating(_total_submitted, len([s for s in SOLUTION_CARDS if hs_visible(s)]))
        if _rating == "深潜者" and "deep_diver" not in store.hs_achievements:
            store.hs_achievements["deep_diver"] = True
            _new.append("deep_diver")

        if _new:
            _def = _ACHIEVEMENT_DEFS.get(_new[0], {})
            store.hs_achievement_toast = _def.get("name", "")
        return _new

    def hs_achievement_names():
        """已解锁成就名列表（供 UI 展示）。"""
        return [_ACHIEVEMENT_DEFS[a]["name"] for a in store.hs_achievements if a in _ACHIEVEMENT_DEFS]

    def hs_achievement_toast_show():
        """显示成就通知（在 hypothesis_submit_ui 中调用）。"""
        if store.hs_achievement_toast:
            return True
        return False

    # ================================================================
    # 线索-假设关联提示（≥3 次提交后显现）
    # ================================================================
    def hs_clue_hints():
        """检测玩家持有的线索与未提交假设的关联。

        返回 list of (hint_text, sid) 对，最多 3 条。
        仅在提交过 >= 3 张卡后显现。
        """
        _total_submitted = sum(r in ("rejected", "verified", "partial") for r in hs_main_results().values())
        if _total_submitted < 3:
            return []

        _hints = []
        _clues_owned = [c for c in CLUES.keys() if has(c)] + \
                       [c for c in CLUES_H_NEW.keys() if has(c)]
        if not _clues_owned:
            return []

        for _sid in SOLUTION_CARDS:
            if not hs_visible(_sid):
                continue
            if _sid in (hs_results or {}):
                continue
            _card = SOLUTION_CARDS[_sid]
            _drive = list(_card.get("drive", []) or [])
            # 检查玩家是否持有部分 drive 线索
            _matched = [d for d in _drive if d in _clues_owned]
            if 0 < len(_matched) < len(_drive):
                # 有部分关联但不完整
                _hint = "（你手上有能撞这张卡的线索——但还不够。）"
                _hints.append((_hint, _sid))
            elif len(_matched) == len(_drive) and _drive:
                # 全部关联——强烈提示
                _hint = "（这条线索……也许正好能检验某个判断。）"
                _hints.append((_hint, _sid))
            if len(_hints) >= 3:
                break
        return _hints

    # ================================================================
    # 侦探风格分析（≥5 次提交后输出推理风格标签）
    # ================================================================

    def hs_analyze_style():
        """分析玩家推理模式，输出侦探风格标签。

        判定逻辑（按优先级）：
        1. 执着型：单卡重试 ≥3 次
        2. 矛盾型：矛盾检测 ≥3 组
        3. 组合型：组合推理 ≥3 次
        4. 全面型：总提交 ≥10 且 提交率 ≥60%
        5. 直觉型：总提交 <5 但 verified ≥2
        6. 独行型：总提交 <5
        7. 默认：推理者
        """
        _results = hs_main_results().values()
        _total_sub = sum(r in ("rejected", "verified", "partial") for r in _results)
        _rejected = sum(r == "rejected" for r in _results)
        _verified = sum(r == "verified" for r in _results)
        _conflicts = len(hs_conflict_pairs())
        _retries = _hs_main_retries()
        _max_retry = max(_retries.values()) if _retries else 0
        _combo_count = 1 if hs_combo_visible_result() else 0
        _visible = len([s for s in SOLUTION_CARDS if hs_visible(s)])
        _rate = _total_sub / max(_visible, 1)

        _label, _desc = "", ""

        if _total_sub < 5:
            # 提交太少，不分析
            store.hs_style_label = ""
            store.hs_style_desc = ""
            return

        if _max_retry >= 3:
            _label = "执着型"
            _desc = "你不撞南墙不回头——这让你错过了什么，又让你发现了什么。"
        elif _conflicts >= 3:
            _label = "矛盾型"
            _desc = "你天生对矛盾敏感——别人看到答案，你看到裂缝。"
        elif _combo_count >= 3:
            _label = "组合型"
            _desc = "你习惯把碎片拼起来——单独无意义的判断，组合后开始说话。"
        elif _total_sub >= 10 and _rate >= 0.6:
            _label = "全面型"
            _desc = "你不放过任何可能性——每个角落都被你翻过一遍。"
        elif _total_sub < 8 and _verified >= 2:
            _label = "直觉型"
            _desc = "你不需要很多证据——但你的直觉很少错。"
        elif _total_sub < 5:
            _label = "独行型"
            _desc = "你只提交自己真正相信的判断——沉默，但精准。"
        else:
            _label = "推理者"
            _desc = "你在探索与判断之间保持着某种平衡。"

        store.hs_style_label = _label
        store.hs_style_desc = _desc
        hs_update_style_reaction()

    # ================================================================
    # 案件热度可视化（每案件热度值 0-100）
    # ================================================================
    def hs_conflict_pair_counts(pairs=None):
        """全量配对集 → `{案别: 配对数}`（O02·2026-12-14）。

        筛选器每屏要给每个案别算一次热度，而热度里的「并读」项只用到
        **本案配对数**。旧口径每案各跑一遍 `hs_conflict_pairs(case_id)`
        （整库过滤＋分组＋组合），案别越多重复越贵；此函数一次遍历给出全部案别计数。
        ⛔ 只数不判定，与 `hs_conflict_pairs` 同源同义。
        """
        _counts = {}
        for _pair in (pairs if pairs is not None else hs_conflict_pairs()):
            for _s in _pair:
                _c = SOLUTION_CARDS[_s].get("case")
                if _c:
                    _counts[_c] = _counts.get(_c, 0) + 1
        # 每对内的两张卡同案（hs_conflict_pairs 按 (case, fam) 分组），
        # 上面按卡累加会把一对记两次 ⇒ 除以 2 还原配对数。
        return {_c: _n // 2 for _c, _n in _counts.items()}

    def hs_case_heat(case_id, pairs=None, pair_count=None):
        """计算某案件的热度值（0-100）。

        热度 = 提交率 × 40 + 矛盾数 × 20 + 证实数 × 20 + 驳回数 × 20
        上限 100。

        O02（2026-12-14）：`pair_count` 可传入**已算好的本案配对数**
        （来自 `hs_conflict_pair_counts()`），避免每案各跑一遍
        `hs_conflict_pairs(case_id)`。`pairs` 参数接受全量配对集（兼容写法）。
        ⛔ 语义不变：两者都不传时仍走原路径。
        """
        _total_visible = 0
        _submitted = 0
        _rejected = 0
        _verified = 0
        _partial = 0
        _case_cards = []
        for _sid in SOLUTION_CARDS:
            _c = SOLUTION_CARDS[_sid]
            if _c.get("case") == case_id and hs_visible(_sid):
                _total_visible += 1
                _case_cards.append(_sid)
        for _sid in _case_cards:
            _r = (hs_results or {}).get(_sid)
            if _r in ("rejected", "verified", "partial"):
                _submitted += 1
            if _r == "rejected":
                _rejected += 1
            elif _r == "verified":
                _verified += 1
            elif _r == "partial":
                _partial += 1

        _rate = _submitted / max(_total_visible, 1) * 40
        if pair_count is not None:
            _n_conf = pair_count                        # O02：调用方已算好，零重复
        elif pairs is not None:
            _n_conf = sum(1 for pair in pairs
                          if all(SOLUTION_CARDS[_s].get("case") == case_id for _s in pair))
        else:
            _n_conf = len(hs_conflict_pairs(case_id))   # 兼容旧口径：单案现算
        _conf = min(_n_conf * 20, 40)  # 只计算本案的并读提示
        _ver = min(_verified * 20, 40)
        _rej = min(_rejected * 10, 20)
        _heat = min(int(_rate + _conf + _ver + _rej), 100)
        return _heat

    def hs_case_heat_label(heat):
        """热度值 → 文字标签。"""
        if heat >= 80:
            return "🔥 炽热"
        if heat >= 60:
            return "🌤 活跃"
        if heat >= 30:
            return "🌫 模糊"
        if heat >= 10:
            return "🌑 冷淡"
        return "— 沉寂"

    def hs_case_heat_color(heat):
        """热度值 → 颜色。"""
        if heat >= 80:
            return "#c04040"
        if heat >= 60:
            return "#c08040"
        if heat >= 30:
            return "#808060"
        if heat >= 10:
            return "#606060"
        return "#404040"

    # ================================================================
    # 案件难度标记（P3 #23）
    # ================================================================

    _DIFFICULTY_DEFS = {
        "直觉可破": "#6ab870",
        "反复摸索": "#b8924a",
        "死磕型": "#c07040",
    }

    def hs_case_difficulty(case_id):
        """根据玩家在该案件的表现标记难度。

        返回 tuple: (label, color) 或 ("", "") 表示未判定。
        逻辑：
        · 直觉可破：提交率 ≥80% 且 驳回率 <30%
        · 死磕型：驳回率 ≥70% 或 重试总数 ≥5
        · 反复摸索：默认
        · 未判定：提交数 <2
        """
        _total = 0
        _submitted = 0
        _rejected = 0
        _retry_total = 0
        for _sid in SOLUTION_CARDS:
            _card = SOLUTION_CARDS.get(_sid) or {}
            if _card.get("case") != case_id:
                continue
            if not hs_visible(_sid):
                continue
            _total += 1
            _r = (hs_results or {}).get(_sid)
            if _r in ("rejected", "verified", "partial"):
                _submitted += 1
            if _r == "rejected":
                _rejected += 1
            _retry_total += int((hs_retries or {}).get(_sid, 0))

        if _submitted < 2 or _total == 0:
            return "", ""

        _sub_rate = _submitted / _total
        _rej_rate = _rejected / _submitted if _submitted > 0 else 0

        if _sub_rate >= 0.8 and _rej_rate < 0.3:
            return "直觉可破", _DIFFICULTY_DEFS["直觉可破"]
        if _rej_rate >= 0.7 or _retry_total >= 5:
            return "死磕型", _DIFFICULTY_DEFS["死磕型"]
        return "反复摸索", _DIFFICULTY_DEFS["反复摸索"]

    # ================================================================
    # 假设共振事件（案件提交率 ≥80% 且有矛盾时触发）
    # ================================================================

    def hs_resonance_visible_cases():
        """历史触发记录保留；只展示当前至少有一张可见卡的主线案件。"""
        _pending = {_case for _case, _triggered in (store.hs_resonance_triggered or {}).items()
                    if _triggered and _case and _case != "C1"}
        if not _pending:
            return []
        return sorted({_card["case"] for _sid, _card in SOLUTION_CARDS.items()
                       if _card.get("case") in _pending and hs_visible(_sid)})

    def hs_resonance_case_message(case_id):
        return "◎ 共振（{}）：这个案件在你说出全部判断之后，开始自己说话了。".format(hs_case_label(case_id))

    def hs_visible_resonance_toast():
        _message = store.hs_resonance_toast
        if _message and any(_message == hs_resonance_case_message(_case)
                            for _case in hs_resonance_visible_cases()):
            return _message
        return ""

    def hs_check_resonance():
        """扫描所有案件，检查是否触发共振。

        条件：案件可见卡 ≥3 且 提交率 ≥80% 且 矛盾数 ≥1
        触发后：设置共振通知 + 发放奖励线索（C_推理共振）
        """
        from collections import defaultdict
        _case_stats = defaultdict(lambda: {"total": 0, "submitted": 0, "has_conflict": False})
        _conflict_sids = set()
        for _p in hs_conflict_pairs():
            for _s in _p:
                _conflict_sids.add(_s)

        for _sid in SOLUTION_CARDS:
            _c = SOLUTION_CARDS[_sid]
            _case = _c.get("case", "")
            # 🆕 2026-10-17（P4 乙案·G 防线）：⛔ 鸦卡（C1）不进共振统计——绝不发主线
            #    「C_推理共振」线索、toast 不漏内部编号「C1」（hs_visible 已挡，此行为双保险）。
            if _case == "C1":
                continue
            if not hs_visible(_sid):
                continue
            _case_stats[_case]["total"] += 1
            # ⚠ 这里的「说出判断」**有意包含只记下的念头**（thought）——共振奖励的语义
            #   是玩家对这个案形成了自己的说法，不是「用证据检验过」；
            #   ⛔ 与 `hs_tested()`／成就口径不同，别顺手统一（F02 注释 2026-12-14）。
            if _sid in (hs_results or {}):
                _case_stats[_case]["submitted"] += 1
            if _sid in _conflict_sids:
                _case_stats[_case]["has_conflict"] = True

        _new_toast = ""
        for _case, _st in _case_stats.items():
            if _case in store.hs_resonance_triggered:
                continue
            if _st["total"] >= 3 and _st["submitted"] / _st["total"] >= 0.8 and _st["has_conflict"]:
                store.hs_resonance_triggered[_case] = True
                _new_toast = hs_resonance_case_message(_case)
                # 发放共振奖励线索
                if not has("C_推理共振"):
                    add_clue("C_推理共振", title="推理共振", text="当你把全部判断说出来之后，案件本身开始回应你。", category="C", silent=True)

        store.hs_resonance_toast = _new_toast
        return bool(_new_toast)

    # ================================================================
    # 推理时间线（P0 #10）
    # ================================================================

    def hs_timeline_add(sid):
        """提交后记录一条时间线。幂等：同一 sid 只更新结果，不重复追加。

        时间线条目：{order, sid, title, result, case}
        · order：递增序号（提交顺序）
        · result：当前判定结果（rejected/verified/partial/thought）
        """
        _card = SOLUTION_CARDS.get(sid) or {}
        _r = (hs_results or {}).get(sid, "")
        _title = hs_player_title(_card.get("title", ""))
        _case = _card.get("case", "")
        # 查找是否已有该 sid 的条目 → 更新结果
        for _entry in store.hs_timeline:
            if _entry.get("sid") == sid:
                _entry.setdefault("first_result", _entry.get("result"))
                _entry["result"] = _r
                _entry["title"] = _title
                return  # 已存在，仅更新
        # 新增条目
        store.hs_timeline.append({
            "order": len(store.hs_timeline) + 1,
            "sid": sid,
            "title": _title,
            "first_result": _r,
            "result": _r,
            "case": _case,
        })

    def _hs_set_mode(mode_name):
        """通用模式切换：开启指定模式，关闭其他互斥模式。"""
        _modes = [
            "hs_timeline_mode", "hs_combo_mode", "hs_notes_mode",
            "hs_replay_mode", "hs_graph_mode", "hs_echo_mode", "hs_route_mode"
        ]
        for m in _modes:
            setattr(store, m, m == mode_name)
        return None

    # 终局成就 key 由 ending_profile 写入、epilogue 消费，不能按面板提示清掉。
    _EPILOGUE_ACH_TOKENS = ("awakened_reader", "sacrificer", "complicit_reader")

    def hs_panel_close():
        """关闭假设面板：退出工具模式并清掉一次性提示，避免提前关屏后重开重播。"""
        _hs_set_mode(None)
        store.hs_chain_link_toast = False
        store.hs_resonance_toast = ""
        # 残响文本只清显示；hs_resonance_quotes 是已引用历史，不清以保持换卡顺序。
        store.hs_resonance_text = ""
        store.hs_resonance_show_timer = 0
        if store.hs_achievement_toast not in _EPILOGUE_ACH_TOKENS:
            store.hs_achievement_toast = ""
        return None

    def hs_timeline_toggle():
        """切换时间线模式。互斥：打开时关闭其他模式。"""
        _hs_set_mode("hs_timeline_mode")
        return None

    def hs_timeline_get():
        """获取时间线列表（供 UI 使用）。"""
        rows = []
        for entry in store.hs_timeline:
            sid = entry.get("sid", "")
            if sid.startswith("combo:"):
                members = sid[6:].split(",")
                if len(members) >= 2 and hs_combo_visible_selection(members) == members:
                    rows.append(entry)
            elif hs_visible(sid):
                rows.append(entry)
        return [dict(entry, order=i) for i, entry in enumerate(rows, 1)]

    # ================================================================
    # 案件进度总览（P0 #11）
    # ================================================================

    def hs_case_progress():
        """各案件提交进度总览。

        返回 list of dict: {case, total, submitted, rejected, verified, rate}
        零分母：rate 为百分比浮点数（0-100），rate 为 0 的案件也返回（供 UI 判断是否显示）。
        """
        from collections import defaultdict
        case_data = defaultdict(lambda: {"total": 0, "submitted": 0, "rejected": 0, "verified": 0})
        for _sid in SOLUTION_CARDS:
            _c = SOLUTION_CARDS[_sid]
            _case = _c.get("case", "")
            if not hs_visible(_sid):
                continue
            case_data[_case]["total"] += 1
            _r = (hs_results or {}).get(_sid)
            if hs_tested(_sid):
                case_data[_case]["submitted"] += 1
            if _r == "rejected":
                case_data[_case]["rejected"] += 1
            elif _r == "verified":
                case_data[_case]["verified"] += 1

        _progress = []
        for _case in sorted(case_data.keys()):
            _d = case_data[_case]
            _rate = int(_d["submitted"] / max(_d["total"], 1) * 100)
            _progress.append({
                "case": _case,
                "total": _d["total"],
                "submitted": _d["submitted"],
                "rejected": _d["rejected"],
                "verified": _d["verified"],
                "rate": _rate,
            })
        return _progress

    def hs_progress_bar_color(rate):
        """进度条颜色：红→黄→绿渐变。"""
        if rate >= 80:
            return "#6a8542"
        if rate >= 50:
            return "#b8924a"
        if rate >= 20:
            return "#c08040"
        if rate > 0:
            return "#8a6040"
        return "#4a4438"

    # ================================================================
    # 推理笔记自动生成（P0 #12）
    # ================================================================

    def hs_gen_case_note(case_id):
        """为指定案件生成推理摘要文本。

        条件：案件可见卡 ≥3 且 提交率 ≥80%。
        内容：已提交卡列表 + 关键发现（矛盾/证实/驳回统计）。
        """
        _submitted = []
        _rejected = []
        _verified = []
        _total_visible = 0
        for _sid in SOLUTION_CARDS:
            _c = SOLUTION_CARDS[_sid]
            if _c.get("case") != case_id:
                continue
            if not hs_visible(_sid):
                continue
            _total_visible += 1
            _r = (hs_results or {}).get(_sid)
            _title = hs_player_title(_c.get("title", ""))
            if _r == "rejected":
                _submitted.append(_title)
                _rejected.append(_title)
            elif _r == "verified":
                _submitted.append(_title)
                _verified.append(_title)
            elif _r == "partial":
                _submitted.append(_title)

        if _total_visible < 3 or len(_submitted) / max(_total_visible, 1) < 0.8:
            return None

        # 构建摘要文本
        _lines = ["【推理摘要 — {}】".format(hs_case_label(case_id))]
        _lines.append("")
        if _verified:
            _lines.append("✓ 已证实：")
            for _t in _verified:
                _lines.append("  · {}".format(hs_escape(_t)))
            _lines.append("")
        if _rejected:
            _lines.append("✗ 已驳倒：")
            for _t in _rejected:
                _lines.append("  · {}".format(hs_escape(_t)))
            _lines.append("")
        if hs_conflict_pairs(case_id):
            _lines.append("⚡ 这起案子里，同一个问题有不止一种说法被驳回了。")
            _lines.append("")
        _lines.append("（这份摘要是你所有判断的切片——案件的面貌，正在你的推理中成形。）")
        return "\n".join(_lines)

    def hs_check_case_notes():
        """扫描所有案件，提交率≥80% 时自动生成推理笔记。"""
        for _cp in hs_case_progress():
            if _cp["rate"] >= 80 and _cp["total"] >= 3:
                _case = _cp["case"]
                if _case not in store.hs_case_notes:
                    _note = hs_gen_case_note(_case)
                    if _note:
                        store.hs_case_notes[_case] = _note

    def hs_case_note(case_id):
        """获取某案件的推理笔记文本（可能为空）。"""
        return store.hs_case_notes.get(case_id, "")

    def hs_notes_toggle():
        """切换推理笔记模式。互斥：打开时关闭其他模式。"""
        _hs_set_mode("hs_notes_mode")
        return None

    # ================================================================
    # 假设残响（P1 #13）
    # ================================================================

    _RESONANCE_TEMPLATES = [
        "「{title}」……（有人在低声重复你的判断。）",
        "「{title}」……（这句话在他口中听起来不太一样。）",
        "「{title}」——（有人用你的话，说出了另一种意思。）",
        "「{title}」……（你说过这句话，但他说的时候，语气不同。）",
        "「{title}」……（你的判断，正在以另一种方式回响。）",
    ]

    def hs_get_resonance_quote():
        """随机生成一条引用玩家判断的残响文本。

        逻辑：从已提交且有结果的卡中随机选一张（排除已引用过的），
        用模板生成引用文本。全部引用完一轮后重置。
        返回空串表示没有可引用的内容。
        """
        _submitted_sids = []
        for _sid, _r in hs_main_results().items():
            if _r in ("rejected", "verified", "partial"):
                # 🔴 2026-10-18 隔离补丁：鸦DLC 卡（case="C1"）不进主线残响
                #   避免主线手账引用鸦卡标题，守「鸦侧与主线零共享」。
                if (SOLUTION_CARDS.get(_sid) or {}).get("case") == "C1":
                    continue
                _submitted_sids.append(_sid)

        # 排除已引用过的
        _unused = [s for s in _submitted_sids if s not in store.hs_resonance_quotes]
        if not _unused:
            # 全部引用过 → 重置，允许重复
            store.hs_resonance_quotes = []
            _unused = list(_submitted_sids)
        if not _unused:
            return ""

        # 随机选一张
        _sid = renpy.random.choice(_unused)
        _card = SOLUTION_CARDS.get(_sid) or {}
        _title = hs_player_title(_card.get("title", ""))
        _template = renpy.random.choice(_RESONANCE_TEMPLATES)
        _text = _template.format(title=hs_escape(_title))

        # 记录已引用
        store.hs_resonance_quotes.append(_sid)

        return _text

    def hs_trigger_resonance():
        """触发一次残响显示（在对话场景中调用）。"""
        _text = hs_get_resonance_quote()
        if _text:
            store.hs_resonance_text = _text
            store.hs_resonance_show_timer = 4.0
        return _text

    # ================================================================
    # 终局推理回放（P1 #14）
    # ================================================================

    def hs_replay_toggle():
        """切换推理回放模式。互斥：打开时关闭其他模式。"""
        _hs_set_mode("hs_replay_mode")
        return None

    def hs_replay_summary():
        """生成推理回放汇总数据。

        返回 dict: {
            "total_submitted": int,
            "total_visible": int,
            "rejected": int,
            "verified": int,
            "partial": int,
            "style_label": str,
            "style_desc": str,
            "achievements": [str],
            "resonance_cases": [str],
            "timeline_count": int,
            "notes_count": int,
            "note_cases": [str],
        }
        """
        _total_visible = len([s for s in SOLUTION_CARDS if hs_visible(s)])
        _results = hs_main_results()
        _submitted = [s for s, r in _results.items() if r in ("rejected", "verified", "partial")]
        _rejected = len([s for s, r in _results.items() if r == "rejected"])
        _verified = len([s for s, r in _results.items() if r == "verified"])
        _partial = len([s for s, r in _results.items() if r == "partial"])
        _achievements = hs_achievement_names()
        _resonance_cases = hs_resonance_visible_cases()
        _note_cases = sorted(case_id for case_id in (store.hs_case_notes or {})
                             if hs_gen_case_note(case_id))
        _notes_count = len(_note_cases)
        _timeline_count = len(hs_timeline_get())

        _mode_label, _mode_desc = hs_classify_mode()
        _speed_label, _speed_desc = hs_analyze_speed()
        _summary = {
            "total_submitted": len(_submitted),
            "total_visible": _total_visible,
            "rejected": _rejected,
            "verified": _verified,
            "partial": _partial,
            "style_label": store.hs_style_label,
            "style_desc": store.hs_style_desc,
            "achievements": _achievements,
            "resonance_cases": _resonance_cases,
            "timeline_count": _timeline_count,
            "notes_count": _notes_count,
            "note_cases": _note_cases,
            "mode_label": _mode_label,
            "mode_desc": _mode_desc,
            "speed_label": _speed_label,
            "speed_desc": _speed_desc,
        }
        _summary["overall_title"], _summary["overall_desc"] = _hs_rate_summary(_summary)
        return _summary

    def hs_replay_rating(submitted, visible):
        """推理深度评级（零分母：只显示评级名称，不显示百分比）。"""
        if visible == 0:
            return "未开始"
        _rate = submitted / visible
        if _rate >= 0.9:
            return "深潜者"
        if _rate >= 0.7:
            return "探索者"
        if _rate >= 0.4:
            return "旁观者"
        if _rate >= 0.1:
            return "过客"
        return "未开始"

    # ================================================================
    # 推理综合评分（P3 #22）
    # ================================================================

    _OVERALL_TITLES = {
        (3, 3): "深邃的推理者",
        (3, 2): "敏锐的深潜者",
        (3, 1): "专注的探索者",
        (2, 3): "敏锐的探索者",
        (2, 2): "稳重的推理者",
        (2, 1): "审慎的旁观者",
        (1, 3): "直觉的过客",
        (1, 2): "谨慎的旁观者",
        (1, 1): "初窥门径",
    }

    def hs_overall_rating():
        summary = hs_replay_summary()
        return summary["overall_title"], summary["overall_desc"]


    def _hs_rate_summary(_rep):
        """综合深度+风格+速度+成就，给出一个定性标签。

        返回 tuple: (title, desc)
        逻辑：
        · 深度分：深潜者=3, 探索者=2, 旁观者=1, 其余=0
        · 成就分：≥5=3, ≥3=2, ≥1=1
        · 组合查表，不在表中的组合用默认描述
        """
        _rating = hs_replay_rating(_rep["total_submitted"], _rep["total_visible"])

        _depth_score = {"深潜者": 3, "探索者": 2, "旁观者": 1}.get(_rating, 0)
        _ach_count = len(_rep["achievements"])
        _ach_score = 3 if _ach_count >= 5 else (2 if _ach_count >= 3 else (1 if _ach_count >= 1 else 0))

        _title = _OVERALL_TITLES.get((_depth_score, _ach_score), "未定形")

        _parts = []
        if _rep["style_label"]:
            _parts.append(_rep["style_label"])
        if _rep.get("mode_label"):
            _parts.append(_rep["mode_label"])
        if _rep.get("speed_label"):
            _parts.append(_rep["speed_label"])

        if _parts:
            _desc = "·".join(_parts) + "——你的推理面貌。"
        else:
            _desc = "（推理还在成形中。）"

        return _title, _desc

    # ================================================================
    # AI角色反应（P1 #15）
    # ================================================================

    _STYLE_REACTIONS = {
        "执着型": [
            "（你盯着同一块石头翻来覆去——但也许那块石头下面埋着别的东西。）",
            "（这种倔强……有时候是种才能，有时候是种执念。）",
            "（你越是不肯放手，越有可能发现别人忽略的东西。）",
            "（执着的人，要么最接近真相，要么最远离真相。）",
        ],
        "矛盾型": [
            "（你对裂缝的敏感……别人看到的是答案，你看到的是裂缝。）",
            "（这种敏锐，有时候让你比任何人都接近真相——有时候让你谁也信不过。）",
            "（你看到了别人看不到的矛盾——但矛盾本身，不一定是答案。）",
            "（矛盾之眼……你用它看见了什么，又错过了什么？）",
        ],
        "组合型": [
            "（你习惯把碎片拼起来——单独无意义的判断，在你手里开始说话。）",
            "（碎片拼合……这是你的天赋，也是你的习惯。）",
            "（你比任何人都擅长连接——但有时候，连接本身就是陷阱。）",
        ],
        "全面型": [
            "（你不放过任何可能性——每个角落都被你翻过一遍。）",
            "（这种彻底……有时候让你无所不知，有时候让你一无所知。）",
            "（你看到了所有的碎片——但碎片不等于全貌。）",
        ],
        "直觉型": [
            "（你的直觉……很少错，但很少错不等于不会错。）",
            "（不需要很多证据就能下判断——这种能力，是天赋还是赌注？）",
            "（直觉指引你……但直觉也会欺骗你。）",
        ],
        "独行型": [
            "（你只说真正相信的——沉默，但精准。）",
            "（你的沉默里藏着什么？还是什么都没藏？）",
            "（只说确信的话——这是谨慎，还是犹豫？）",
        ],
        "推理者": [
            "（你在探索与判断之间保持着某种平衡——这不容易。）",
            "（你的节奏……不急不躁，这种平衡感，有时候不容易维持。）",
            "（你也算不上执着，算不上敏锐——可你一直看得清。）",
        ],
    }

    def hs_style_reaction_generate():
        """根据当前推理风格生成一条AI角色反应文本。"""
        _label = store.hs_style_label
        if not _label:
            return ""
        _reactions = _STYLE_REACTIONS.get(_label)
        if not _reactions:
            return ""
        return renpy.random.choice(_reactions)

    def hs_update_style_reaction():
        """更新AI角色反应文本（在 hs_analyze_style 后调用）。"""
        store.hs_style_reaction = hs_style_reaction_generate()

    # ================================================================
    # 案件关联图（P2 #16）
    # ================================================================

    def hs_graph_toggle():
        """切换案件关联图模式。互斥：打开时关闭其他模式。"""
        _hs_set_mode("hs_graph_mode")
        return None

    def hs_case_graph():
        """只关联玩家查过的卡。同一对案件保留最具体的关联，不从不同案件的正反结论推断矛盾。"""
        from collections import defaultdict
        from itertools import combinations
        families = defaultdict(set)
        evidence = defaultdict(set)
        verified = defaultdict(set)
        rejected = defaultdict(set)
        for sid, result in hs_main_results().items():
            if result not in ("rejected", "verified", "partial"):
                continue
            card = SOLUTION_CARDS[sid]
            case, family = card.get("case"), card.get("fam")
            if not case:
                continue
            if family:
                families[family].add(case)
            for clue in card.get("drive") or ():
                if not has(clue):
                    continue
                evidence[clue].add(case)
                if result == "verified":
                    verified[clue].add(case)
                elif result == "rejected":
                    rejected[clue].add(case)

        links = {}
        for groups, kind in ((families, "family"), (evidence, "chain")):
            for cases in groups.values():
                for pair in combinations(sorted(cases), 2):
                    links[pair] = kind

        # 必须是同一条已获证据在不同案中，一边有证实，一边有驳回。
        # 不按卡片数量计数，重复提交和同一案的多种说法都不能重复计功。
        for clue, cases in verified.items():
            for a in cases:
                for b in rejected.get(clue, ()):
                    if a != b:
                        links[tuple(sorted((a, b)))] = "verified"

        labels = {"family": "同类判断", "chain": "用到了同一条线索",
                  "verified": "同一条线索，一处证实了猜想，一处推翻了猜想"}
        return [{"case_a": a, "case_b": b, "type": kind, "detail": labels[kind]}
                for (a, b), kind in sorted(links.items())]

    def hs_graph_connections_text():
        """玩家只看到案件名称与实际关联。"""
        marks = {"family": "≈", "verified": "◐", "chain": "⇢"}
        return ["{} {} ↔ {}  {}".format(marks[c["type"]], hs_case_label(c["case_a"]),
                                        hs_case_label(c["case_b"]), c["detail"])
                for c in hs_case_graph()]

    # ================================================================
    # 推理模式分类（P2 #17）
    # ================================================================

    _MODE_DEFS = {
        "专精型": "你把精力集中在一两个案件上——深入，但也许错过了全局。",
        "发散型": "你像在案件之间跳跃——每个都看一眼，但也许哪个都没看穿。",
        "连环型": "你按顺序推进——像串珠子一样，一个接一个。",
        "直觉型": "你的跳跃没有规律——也许你的直觉比逻辑更准。",
        "平衡型": "你在专注与发散之间保持着某种平衡——这不容易。",
    }

    def hs_classify_mode():
        """根据玩家的提交案件分布，分类推理模式。

        返回 tuple: (label, desc)
        逻辑：
        · 专精型：≥60% 的提交集中在同一案件
        · 发散型：提交分布在 ≥5 个不同案件
        · 连环型：提交顺序严格按案件编号递增
        · 直觉型：提交顺序无明显规律
        · 平衡型：默认
        """
        _tl = hs_timeline_get()
        _case_seq = [e.get("case", "") for e in _tl if e.get("case") and not e.get("sid", "").startswith("combo:")]
        if len(_case_seq) < 3:
            return "", ""

        # 统计各案件提交数
        from collections import Counter
        _case_counts = Counter(_case_seq)
        _total = len(_case_seq)
        _max_case = _case_counts.most_common(1)[0]
        _max_ratio = _max_case[1] / _total if _total > 0 else 0
        _case_count = len(_case_counts)

        if _max_ratio >= 0.6:
            _label = "专精型"
        elif _case_count >= 5:
            _label = "发散型"
        else:
            # 检查顺序性：案件编号是否大致递增
            _case_nums = []
            for _c in _case_seq:
                if _c.startswith("U"):
                    _case_nums.append(int(_c[1:]))
                elif _c.startswith("P"):
                    _case_nums.append(100)  # P 系列排在最后
            _increasing = 0
            for i in range(1, len(_case_nums)):
                if _case_nums[i] >= _case_nums[i-1]:
                    _increasing += 1
            _inc_ratio = _increasing / max(len(_case_nums) - 1, 1)
            if _inc_ratio >= 0.7:
                _label = "连环型"
            elif _inc_ratio <= 0.3:
                _label = "直觉型"
            else:
                _label = "平衡型"

        return _label, _MODE_DEFS.get(_label, "")

    # ================================================================
    # 手帐回响页（P2 #18）
    # ================================================================

    _ECHO_TEMPLATES = [
        "你写下的判断，有的被现实驳回，有的被现实印证——每一笔都在替你排除一种可能。",
        "一次次提交里，你看走过眼，也看对过方向——手帐都记着。",
        "你试过的假设，有的碎了，有的立住了——它们都成了你脚下的路。",
        "手帐里的念头，有的已被划掉，有的还在发光——那都是你走过的地方。",
    ]

    _ECHO_VERSED = [
        "在案件的阴影里，你试图看清每一张脸。",
        "真相不是被找到的——它是被排除出来的。",
        "每一个错误的假设，都是一盏被吹灭的灯——但黑暗退去一寸。",
        "你写下、推翻、再写下——这不是犹豫，这是你与真相的对话。",
        "手帐里没有白写的字。每一个被划掉的判断，都在为下一个判断让路。",
        "真相像一面镜子——你必须站到正确的位置，才能看见自己。",
    ]

    def hs_echo_toggle():
        """切换手帐回响页模式。互斥：打开时关闭其他模式。"""
        _hs_set_mode("hs_echo_mode")
        return None

    def hs_echo_generate():
        """生成手帐回响文本——文学化的推理历程回顾。"""
        _rep = hs_replay_summary()
        _submitted = _rep["total_submitted"]
        if _submitted == 0:
            return "（手帐还是空白的——你还没有写下任何判断。）"

        _lines = []

        # 段落一：数据化的回顾
        _template = renpy.random.choice(_ECHO_TEMPLATES)
        _lines.append(_template.format(
            submitted=_submitted,
            rejected=_rep["rejected"],
            verified=_rep["verified"],
        ))

        # 段落二：案件层面的回顾
        if _rep["note_cases"]:
            _case_list = "、".join(hs_case_label(case_id) for case_id in _rep["note_cases"])
            _lines.append("你深入了这些案件：{}——每个案件的面貌，都是你推理的切片。".format(
                _case_list))

        # 段落三：风格与成就
        if _rep["style_label"]:
            _lines.append("（{}）——这不是评判，这是你的推理在回响。".format(_rep["style_desc"]))

        if _rep["achievements"]:
            _lines.append("◎ 有些成就已在暗中亮起——它们记录着你不一定察觉到的坚持。")

        # 段落四：诗意收尾
        _lines.append("")
        _lines.append(renpy.random.choice(_ECHO_VERSED))

        return "\n".join(_lines)

    # ================================================================
    # 假设镜像（P2 #19）
    # ================================================================

    def hs_mirror_get(sid):
        """获取某张被驳卡的「镜像」——同案中已证实的对照卡。

        返回 list of dict: {sid, title, text}
        逻辑：找同 case 中 verified 的卡，且与该卡共享 family。
        只返回最多 2 张，避免信息过载。
        """
        _card = SOLUTION_CARDS.get(sid) or {}
        _case = _card.get("case", "")
        _fam = _card.get("fam", "")
        if not _case or not hs_visible(sid):
            return []

        _mirrors = []
        for _sid2 in SOLUTION_CARDS:
            if _sid2 == sid or not hs_visible(_sid2):
                continue
            _card2 = SOLUTION_CARDS.get(_sid2) or {}
            _r2 = (hs_results or {}).get(_sid2)
            if _r2 != "verified":
                continue
            if _card2.get("case", "") != _case:
                continue
            # 优先同 family
            _same_fam = (_card2.get("fam", "") == _fam and _fam)
            _mirrors.append({
                "sid": _sid2,
                "title": hs_player_title(_card2.get("title", "")),
                "text": _card2.get("summary", ""),
                "_same_fam": _same_fam,
            })

        # 同 family 优先排序
        _mirrors.sort(key=lambda m: not m["_same_fam"])
        # 清理内部标记
        for m in _mirrors:
            del m["_same_fam"]

        return _mirrors[:2]

    # ================================================================
    # 推理速度追踪（P2 #20）
    # ================================================================

    _SPEED_DEFS = {
        "直觉派": "你的提交间隔很短——你相信第一反应。",
        "审慎型": "你的提交间隔很长——你在反复权衡。",
        "波动型": "你的节奏忽快忽慢——有时候果断，有时候犹豫。",
        "稳态型": "你的节奏很稳定——不急不躁，每一步都有分寸。",
    }

    def hs_record_speed(sid):
        """记录一次提交的时间戳。"""
        store.hs_speed_records.append({"sid": sid, "ts": _hs_time.time()})

    def hs_analyze_speed():
        """分析玩家的推理速度模式。

        返回 tuple: (label, desc)
        逻辑：
        · 直觉派：平均间隔 < 30 秒
        · 审慎型：平均间隔 > 120 秒
        · 波动型：间隔方差 > 平均值的 0.8 倍
        · 稳态型：默认
        """
        _records = store.hs_speed_records or []
        if len(_records) < 3:
            return "", ""

        # 计算连续提交的间隔
        _gaps = []
        for i in range(1, len(_records)):
            _gap = _records[i]["ts"] - _records[i-1]["ts"]
            if _gap > 0:
                _gaps.append(_gap)

        if len(_gaps) < 2:
            return "", ""

        _avg = sum(_gaps) / len(_gaps)
        _var = sum((g - _avg) ** 2 for g in _gaps) / len(_gaps)
        _std = _var ** 0.5
        _cv = _std / _avg if _avg > 0 else 0

        if _avg < 30:
            _label = "直觉派"
        elif _avg > 120:
            _label = "审慎型"
        elif _cv > 0.8:
            _label = "波动型"
        else:
            _label = "稳态型"

        return _label, _SPEED_DEFS.get(_label, "")

    # ================================================================
    # 推理复盘路线图（P3 #24）
    # ================================================================

    _ROUTE_EVENTS = {
        "first":    ("🌱", "首次触及"),
        "reject":   ("✗",  "被驳倒"),
        "verify":   ("✓",  "被证实"),
        "conflict": ("⚡", "跨案对照"),
        "retry":    ("↻",  "反复推敲"),
    }

    def hs_route_toggle():
        """切换路线图模式。互斥：打开时关闭其他模式。"""
        _hs_set_mode("hs_route_mode")
        return None

    def hs_route_generate():
        """生成推理复盘路线图文本。

        按时间线顺序展示案件跳转序列，每个节点标记关键事件。
        返回 list of str（每行一个文本元素）。
        """
        _tl = [e for e in hs_timeline_get() if e.get("case") and not e.get("sid", "").startswith("combo:")]
        _lines = []
        if not _tl:
            _lines.append("（还没有提交过任何假设——路线图还是空白的。）")
            return _lines

        # 构建节点列表：每个案件一个节点，按首次出现顺序
        _nodes = []  # [{case, first_order, events: {type: count}}]
        _case_map = {}  # case → node index
        _prev_case = ""

        for _entry in _tl:
            _case = _entry.get("case", "")
            _res = _entry.get("result", "")
            _order = _entry.get("order", 0)

            if _case not in _case_map:
                _idx = len(_nodes)
                _case_map[_case] = _idx
                _nodes.append({"case": _case, "first_order": _order, "events": {}})

            _node = _nodes[_case_map[_case]]
            _events = _node["events"]

            # 记录事件
            if _res == "rejected":
                _events["reject"] = _events.get("reject", 0) + 1
            elif _res == "verified":
                _events["verify"] = _events.get("verify", 0) + 1

            # 检测跳转
            if _prev_case and _prev_case != _case:
                _events.setdefault("first", 0)
                _events["first"] += 1  # 标记新案件首次触及

            _prev_case = _case

        # 与关联图、成就共用同一批有实际线索交集的案件对。
        _conflict_cases = {c[k] for c in hs_case_graph() if c["type"] == "verified"
                           for k in ("case_a", "case_b")}
        for _case in _conflict_cases:
            if _case in _case_map:
                _nodes[_case_map[_case]]["events"]["conflict"] = 1

        # 检测重试事件
        for _sid, _cnt in _hs_main_retries().items():
            if int(_cnt) >= 2:
                _card = SOLUTION_CARDS.get(_sid) or {}
                _case = _card.get("case", "")
                if _case in _case_map:
                    _nodes[_case_map[_case]]["events"]["retry"] = int(_cnt)

        # 生成路线图文本
        _lines.append("🔍 推理复盘路线图")
        _lines.append("")
        _lines.append("你的推理旅程：")
        _lines.append("")

        # 路线图主体：案件跳转序列
        if len(_nodes) <= 4:
            # 短路线：一行展示
            _route_parts = []
            for _i, _node in enumerate(_nodes):
                _case = _node["case"]
                _events = _node["events"]
                # 构建节点文本
                _marks = []
                if "verify" in _events:
                    _marks.append("✓")
                if "reject" in _events:
                    _marks.append("✗")
                if "conflict" in _events:
                    _marks.append("⚡")
                if "retry" in _events:
                    _marks.append("↻")
                _mark_str = " ".join(_marks) if _marks else "・"
                _route_parts.append("{} [{}]".format(hs_case_label(_case), _mark_str))
            _lines.append("  ".join(_route_parts))
        else:
            # 长路线：分行展示
            for _i, _node in enumerate(_nodes):
                _case = _node["case"]
                _events = _node["events"]
                _marks = []
                if "verify" in _events:
                    _marks.append("✓")
                if "reject" in _events:
                    _marks.append("✗×{}".format(_events["reject"]))
                if "conflict" in _events:
                    _marks.append("⚡")
                if "retry" in _events:
                    _marks.append("↻×{}".format(_events["retry"]))
                _mark_str = " ".join(_marks) if _marks else "・"
                _arrow = "  ↓" if _i < len(_nodes) - 1 else ""
                _lines.append("  {} {}{}".format(hs_case_label(_case), _mark_str, _arrow))

        _lines.append("")

        # 关键节点详解
        _has_events = False
        for _node in _nodes:
            _events = _node["events"]
            if not _events:
                continue
            _has_events = True
            _case = _node["case"]
            _details = []
            if "first" in _events:
                _details.append("🌱 首次触及")
            if "reject" in _events:
                _details.append("✗ 被驳倒过")
            if "verify" in _events:
                _details.append("✓ 被证实过")
            if "conflict" in _events:
                _details.append("⚡ 同一线索在两案中得出了不同结论")
            if "retry" in _events:
                _details.append("↻ 反复推敲过")
            _lines.append("{}: {}".format(hs_case_label(_case), " ｜ ".join(_details)))

        if not _has_events:
            _lines.append("（还没有关键事件。）")

        # 总结
        _total_nodes = len(_nodes)
        _total_events = sum(sum(n["events"].values()) for n in _nodes)
        _lines.append("")
        _lines.append("这些就是你走过的路。")

        return _lines
