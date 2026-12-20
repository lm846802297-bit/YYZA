# ============================================================================
# systems/memory_chamber.rpy —— 理性边界陈列馆（重做版 2026-10-03）
# ----------------------------------------------------------------------------
# 手册 A.1 权威定义："死结局、被推翻的结论、永久未解各有陈列格；陈列即『理性边界』主题。"
# （原版 head 声称"密室庄记忆陈列馆 #09 · epilogue 已接入"系假声明——epilogue:63 是
#   注释撤除；且原壳物品按钮 NullAction 点不了、房间切换失效、角色名错误。）
# 重做定位：
#   · 五个陈列区——【死结局】persistent.achieved_endings（L1–L6＋E7，达成才入册）
#                    【被推翻】RETRO_FALSIFICATIONS（RF1–RF4 二周目证伪案）
#                    【永久未解】U_PERMANENT_MYSTERIES（8 条圣经留白）
#                    【走岔的路】persistent.e_bad_ends（2026-10-11 主人裁定 C1 新增）
#                    【绕远的路】persistent.e_rejoin_traces（2026-10-11 补读取侧，同批）
#       ⭐ 2026-10-11 同批补读取侧（判据 35dw「写了 ≠ 读得到」）：①【死结局】每条尾附
#         该层的**分支结案版本**（数据源 ending_branch_marks ← persistent.l3_variants /
#         l4_variants，此前几乎零消费者）；②新增【绕远的路】区接 persistent.e_rejoin_traces
#         （此前 4 处写入、零读取）。⛔ 两者均只读、只列已留痕项（零分母）。
#   · 挂 quick_menu"陈列"按钮，随时回看——陈列即理性边界，不判对错、不给答案。
#   · 零新美术资产、零 emoji、零 persistent 写入（只读）。
# ⛔ 铁律：本屏只读，不 add_clue / 不改层 / 不写任何 persistent 键。
# ----------------------------------------------------------------------------
# 🔴 2026-10-11 补【走岔的路】区（主人裁定 C1）：
#   ⭐ 来历：失败结局（死亡/迷失/误判密室/中途离席）原先**错记进 achieved_endings**
#     （层号 1/2）⇒ 本屏【死结局】区把它们当「一层的解答」陈列（误报）。
#     修法（裁定 A）：失败结局改走独立键 `persistent.e_bad_ends`，⛔ 不再占层。
#     ⇒ 它们会从【死结局】区消失 ⇒ 本区**正确地**接收它们（⛔ 不丢内容，只是归位）。
#   ⭐ 与【死结局】的差别：那一区是「你交出的陈词」，本区是「你没走回来的那一次」。
# ============================================================================
init offset = -11


init python:
    # ========================================================================
    # 数据模型
    # ========================================================================

    class MemoryItem:
        """一件陈列物（死结局 / 走岔的路 / 绕远的路 / 被推翻结论 / 永久未解）。"""
        def __init__(self, item_id, name, description, detail, section):
            self.item_id = item_id
            self.name = name
            self.description = description
            self.detail = detail
            self.section = section   # "endings"/"badends"/"rejoin"/"overturned"/"unresolved"

    def _mem_unresolved_available():
        # 必须在当前存档抵达密室庄入口；跨周目的历史不替代本周目进度。
        return has("R24")

    def _mem_open_unresolved():
        """首次点开【永久未解】时播一次过场；之后只显示陈列。"""
        if not getattr(persistent, "pm_intro_seen", False):
            # 先落一次性标记：过场中途退出也不重播。
            persistent.pm_intro_seen = True
            # call_in_new_context 默认清 screens 层，会把陈列馆一起清掉；
            # 过场结束后按原页签重开，否则玩家会被丢回游戏场景。
            renpy.call_in_new_context("permanent_mysteries_intro")
            renpy.show_screen("memory_chamber_screen", initial_section="unresolved")

    def _mem_tab_color(current, expected):
        # 当前页提亮并加下划线；非当前页降低一级，避免五个页签同色难辨位置。
        return "#f6e7c1" if current == expected else "#a99675"

    def _mem_overturned_cases():
        # 陈列已完成的证伪，旧档不能仅凭跨周目记录跳过当前线索门。
        week = getattr(store, "week_count", 1)
        cleared = getattr(persistent, "retro_cleared", None) or ()
        return [case for case in RETRO_FALSIFICATIONS
                if week >= case["week"] and case["id"] in cleared
                and retro_case_ready(case)]

    def _mem_collect():
        """从既有数据源聚合三区陈列（幂等、只读、不写 persistent）。"""
        items = []

        # —— 死结局区：已达成才入册（persistent.achieved_endings 只读）——
        # 2026-10-07 四不准则：⛔ 结局标题不再用层名（木更津・演出 / 读者之位…），
        #   改用玩家视角的叙事小标题（有画面感、不点破结构、不出现「读者/层」等词）。
        _end_names = {
            1: ("最初的那盏灯", "你在一层就满意了——现象还没读完，就交出了陈词。"),
            2: ("只看见舞台", "你读出了状况，却把舞台当成了真凶。"),
            3: ("影子替人说的话", "比拟成立，可凶手是活人，不是比喻。"),
            4: ("名单上的绢代", "你指认了绢代——可你读到的那一稿，未必是全部的真相。"),
            5: ("书外面的位置", "你站到了书外——而书里还有人没写完。"),
            6: ("清单上的名字", "你按下了不接受。控诉清单上，写的是你自己。"),
            7: ("写给死者的曲子", "藏起来的安魂曲——走到最后才听得见。"),
        }
        if _l4_review_branch() != "truth":
            _end_names[4] = (ending_title_text(4), ending_line_text(4))
        for _l in sorted(achieved_ending_layers()):
            if _l in _end_names:
                _n, _d = _end_names[_l]
                # 🔴 2026-10-11 补读取侧（判据 35dw）：该层的**分支结案版本**（哪一版落地）。
                #   数据源 `ending_branch_marks`（systems/ending_profile.rpy，只读）←
                #   persistent.l3_variants / l4_variants（此前几乎零消费者）。
                #   ⛔ 只列已留痕版本（零分母：无占位／无计数／无「未解锁」）；无则空串。
                _marks = "／".join(ending_branch_marks(_l))
                items.append(MemoryItem(
                    item_id="end%d" % _l, name=_n,
                    description=_d, detail=_marks, section="endings",
                ))
        if not items:
            items.append(MemoryItem(
                item_id="end_none", name="（尚无死结局）",
                description="这里陈列你走过的每一段结案陈词。",
                detail="走完任意一段陈词后，它会出现在这里。", section="endings",
            ))

        # —— 走岔的路区：失败结局（persistent.e_bad_ends 只读）——
        # 🔴 2026-10-11 主人裁定 C1 新增。⛔ 不显示计数/缺口（零分母）；
        #   ⛔ 不含层号、⛔ 不点名真凶（守 C4 不剧透）。
        _bad_names = {
            "d0_letter_back": ("封口朝下", "你把信放回桌上。最后也没有拆开。"),
            "d1_arrive_threshold": ("没有走过去", "警车还停在那里。你没有走向那扇门。"),
            "d1b_salon_outside": ("留在座位上", "你没有起身。那边的声音渐渐听不真切。"),
            "d2_morning_empty": ("空着的地方", "早晨过去了，脑子里空着的那一处还在。"),
            "d3_deadlock_stuck": ("隔着一扇门", "你没有回屋。隔着门，已经听不清屋里的人在说什么。"),
            "d3_mitsue_silence": ("等她开口", "烛火照着两个人的影子。你没有开口，她也没有。"),
            "maid_watched": ("门外的脚步", "你没能看清那道影子的脸。天亮以后，房间里没有人应门。"),
            "d3_morning_door": ("清早的会客厅", "会客厅比昨天还干净。你转身，没有进去。"),
            "d5_makkato_hall": ("门还开着一条缝", "你留在楼上。玄关传来的声音很远。"),
            "d5_sunset_stay": ("湖面暗下去", "天彻底暗了。你仍坐在湖边。"),
            "d6_blank_stare": ("那张矮桌", "你盯着矮桌看了很久，后来忘了自己为什么站在那里。"),
            "d7_gather_leave": ("侧门之外", "你从侧门离开。再听见椅子挪动时，你没有回去。"),
            "d7_night_dawn": ("没有关上的窗", "你没有出门。窗外那盏灯亮了一夜。"),
            "d8_pause_leave": ("走廊尽头的窗", "楼上的灯亮到天明。你一直没有上去。"),
            "n3_errand_stay": ("空下来的椅子", "烛光照着一排空椅子。你没有往楼梯那边去。"),
            "d1_gate_wrong": ("说得通的答案", "你把它写进了结案——于是没有再回头看一眼。"),
            "d4_snow_killed": ("跟得太近", "雪夜，你追着那行脚印走到了尽头。"),
            "d4_snow_lost": ("走了很久", "你朝一个方向走，那个方向不再通向任何地方。"),
            "d4_snow_death": ("留在了那一夜", "雪替你把这一夜收了起来。"),
            "d7_cost_skip": ("正好不在", "有些话只讲一次，而你出去了。"),
        }
        for _b in (getattr(persistent, "e_bad_ends", []) or []):
            if _b in _bad_names:
                _bn, _bd = _bad_names[_b]
                items.append(MemoryItem(
                    item_id="bad_%s" % _b, name=_bn,
                    description=_bd, detail="", section="badends",
                ))

        # —— 绕远的路区：回主线足迹（persistent.e_rejoin_traces 只读）——
        # 🔴 2026-10-11 补读取侧（判据 35dw「写了 ≠ 读得到」；同族先例＝e_bad_ends →
        #   本屏【走岔的路】，2026-10-11 主人裁定 C1）。此前 4 处写入、**零读取**：
        #   写点 `script/d4_branch_snow.rpy:212/236`(d4_snow_found)／`:270`(d4_snow_newplace)／
        #   `script/d5_branch_sunset.rpy:161`(d5_sunset_alone)／`script/d4_branch_snow.rpy:416`(d4_snow_meta，2026-10-12 m05631① 补)，登记器
        #   `systems/flags.rpy:590-600 register_rejoin_trace`。
        #   ⭐ 与【走岔的路】的差别：那一区＝「你没走回来的那一次」，本区＝「你绕远了、又回到主线上」。
        #   ⛔ 不显示计数／缺口（零分母）⛔ 不含层号与机制词 ⛔ 不判对错。
        _rejoin_names = {
            "d4_snow_found": ("追出去的那一夜", "雪夜里你追了出去，脚印断在那片白桦林里，你又自己回到了这条路上。"),
            "d4_snow_newplace": ("往灯光那头走", "你没有回头。那一夜你走到了另一处，然后回到了这条路上。"),
            "d5_sunset_alone": ("一个人去了湖边", "你没有等谁。湖还是那个湖，路还是这条路。"),
            "d4_snow_meta": ("回过神时，已站在城门前", "你走进了雪那一边，又站回了城门前——像什么都没发生过。"),
        }
        for _r in (getattr(persistent, "e_rejoin_traces", []) or []):
            if _r in _rejoin_names:
                _rn, _rd = _rejoin_names[_r]
                items.append(MemoryItem(
                    item_id="rejoin_%s" % _r, name=_rn,
                    description=_rd, detail="", section="rejoin",
                ))

        # —— 被推翻区：RETRO 四案（RF1–RF4）——
        for _c in _mem_overturned_cases():
            items.append(MemoryItem(
                item_id=_c["id"],
                name="被推翻的结论",
                description="一周目你信过的读法——二周目被一条新证据掀翻。",
                detail="%s → 原来的说法，塌回更早的一稿。" % (
                    _c["falsify_question"],),
                section="overturned",
            ))

        # —— 永久未解区：U_PERMANENT_MYSTERIES 8 条（圣经留白）——
        if _mem_unresolved_available():
            for _m in U_PERMANENT_MYSTERIES:
                items.append(MemoryItem(
                    item_id=_m["id"], name="永远的问号",
                    description=_m["question"],
                    detail=_m["note"], section="unresolved",
                ))

        return items


init python:
    def mc_ui_scale():
        try:
            scale = float(getattr(preferences, "text_size_scale", 1.0) or 1.0)
        except Exception:
            scale = 1.0
        return max(0.75, min(1.75, scale))

    def mc_fs(base, minimum, maximum):
        return int(round(max(minimum, min(maximum, base * mc_ui_scale()))))


# ========================================================================
# Screen：理性边界陈列馆
# ========================================================================
screen memory_chamber_screen(initial_section="endings"):
    modal True
    zorder 250
    default mem_section = initial_section
    key "game_menu" action Hide("memory_chamber_screen")

    add Solid("#0a0a0a", xysize=(config.screen_width, config.screen_height))

    $ _mc_s = mc_ui_scale()
    $ _mc_g = max(0.0, min(1.0, (_mc_s - 1.0) / 0.75))
    $ _title_fs = mc_fs(26, 20, 36)
    $ _sub_fs = mc_fs(14, 11, 20)
    $ _tab_fs = mc_fs(16, 12, 24)
    $ _card_title_fs = mc_fs(16, 12, 24)
    $ _card_desc_fs = mc_fs(13, 11, 20)
    $ _card_detail_fs = mc_fs(12, 10, 18)
    $ _empty_fs = mc_fs(14, 11, 20)
    $ _bottom_fs = mc_fs(14, 11, 20)
    $ _title_y = int(round(40 + 12 * _mc_g))
    $ _div_y = int(round(84 + 18 * _mc_g))
    $ _div_w = int(round(380 + 100 * _mc_g))
    $ _sub_y = int(round(122 + 24 * _mc_g))
    $ _tabs_y = int(round(166 + 34 * _mc_g))
    $ _tab_gap = int(round(20 + 8 * _mc_g))
    $ _panel_y = int(round(221 + 54 * _mc_g))
    $ _panel_w = int(round(900 + 380 * _mc_g))
    $ _panel_pad = int(round(20 + 10 * _mc_g))
    $ _view_gap = int(round(10 + 6 * _mc_g))
    $ _card_px = int(round(14 + 6 * _mc_g))
    $ _card_py = int(round(10 + 6 * _mc_g))
    $ _card_gap = int(round(4 + 2 * _mc_g))

    text "理性边界 · 陈列馆":
        xalign 0.5 ypos _title_y size _title_fs color "#cdbfa0" bold True

    add "#b8924a" xalign 0.5 ypos _div_y xsize _div_w ysize 1

    text "有些答案你没找到，有些结论你亲手推翻——它们都陈列在这里，不解释，只陈列。":
        xalign 0.5 ypos _sub_y size _sub_fs color "#888"

    $ _mem_items = _mem_collect()
    $ _has_overturned = any(i.section == "overturned" for i in _mem_items)

    # 五区页签（2026-10-11：+【绕远的路】）
    hbox:
        xalign 0.5 ypos _tabs_y spacing _tab_gap
        textbutton "死结局":
            action SetScreenVariable("mem_section", "endings")
            text_color _mem_tab_color(mem_section, "endings")
            text_hover_color "#f6e7c1" text_size _tab_fs
            text_underline mem_section == "endings"
        if _has_overturned:
            textbutton "被推翻的读法":
                action SetScreenVariable("mem_section", "overturned")
                text_color _mem_tab_color(mem_section, "overturned")
                text_hover_color "#f6e7c1" text_size _tab_fs
                text_underline mem_section == "overturned"
        if _mem_unresolved_available():
            textbutton "永久未解":
                action [SetScreenVariable("mem_section", "unresolved"), Function(_mem_open_unresolved)]
                text_color _mem_tab_color(mem_section, "unresolved")
                text_hover_color "#f6e7c1" text_size _tab_fs
                text_underline mem_section == "unresolved"
        textbutton "走岔的路":
            action SetScreenVariable("mem_section", "badends")
            text_color _mem_tab_color(mem_section, "badends")
            text_hover_color "#f6e7c1" text_size _tab_fs
            text_underline mem_section == "badends"
        textbutton "绕远的路":
            action SetScreenVariable("mem_section", "rejoin")
            text_color _mem_tab_color(mem_section, "rejoin")
            text_hover_color "#f6e7c1" text_size _tab_fs
            text_underline mem_section == "rejoin"

    # 陈列区（2026-12-11：条目少时收短面板，条目多时保留 480 并给滚动条）
    $ _active_section = "endings" if mem_section == "overturned" and not _has_overturned else mem_section
    $ _shown = [i for i in _mem_items if i.section == _active_section]
    $ _mem_h = (480 + 180 * _mc_g) if len(_shown) >= 4 else ((380 + 140 * _mc_g) if len(_shown) == 3 else (300 + 120 * _mc_g))
    $ _panel_h = int(round(_mem_h))
    $ _view_w = _panel_w - 2 * _panel_pad - 16
    $ _view_h = _panel_h - 2 * _panel_pad
    $ _card_text_w = _view_w - 24 - 2 * _card_px
    frame:
        xalign 0.5 ypos _panel_y xsize _panel_w ysize _panel_h background "#2a2520" padding (_panel_pad, _panel_pad)

        if _shown:
            viewport:
                mousewheel True
                draggable True
                scrollbars "vertical"
                xalign 0.5 xsize _view_w ysize _view_h
                vbox:
                    xfill True
                    spacing _view_gap
                    for _it in _shown:
                        frame:
                            xfill True background "#1c1814" padding (_card_px, _card_py)
                            vbox:
                                spacing _card_gap
                                text _it.name:
                                    size _card_title_fs color "#cdbfa0" bold True xmaximum _card_text_w
                                text _it.description:
                                    size _card_desc_fs color "#f3e2bc" xmaximum _card_text_w
                                text _it.detail:
                                    size _card_detail_fs color "#8b7355" xmaximum _card_text_w
        else:
            text "这个区域还没有陈列。" xalign 0.5 yalign 0.5 size _empty_fs color "#888"

    # 底部
    # 🔴 2026-10-11 修：memory_chamber_screen 由 Show() 叠加层打开（screens.rpy:753），
    #    Return() 不关屏、modal True 吞 ESC 卡死。正解＝Hide()。
    textbutton "合上":
        action Hide("memory_chamber_screen")
        xalign 0.5 yalign 0.94 text_color "#888" text_size _bottom_fs
