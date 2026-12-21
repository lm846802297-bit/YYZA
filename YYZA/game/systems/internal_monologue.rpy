# ============================================================================
# systems/internal_monologue.rpy —— 内心独白倾向系统（#05）
# ----------------------------------------------------------------------------
# 归属：engineering-lead（叙事交互层）
# 依据：脚本/交互系统设计/有翼之暗_交互系统05_内心独白倾向系统.md
#
# ★ 核心思路：根据玩家收集的线索，香月的内心OS会有不同倾向，
#   作为软提示给方向感，同时塑造人物（不是全知侦探，也在被证据牵着走）。
# ★ 铁律：只给方向，不给答案（遵守代劳纪律 H.3.4）
# ★ 三种倾向：指向X / 怀疑X / 迷茫
# init offset = -7
# ============================================================================
init offset = -7


init python:
    # ========================================================================
    # 数据模型
    # ========================================================================

    class MonologueSystem:
        """内心独白系统。

        根据当前收集的线索，判断倾向并生成对应的内心OS。
        """
        def __init__(self):
            self.hint_timer = 0  # 卡关计时（秒）
            self.last_clue_count = 0  # 上次检查时的线索数

        def check_tendency(self):
            """判断当前的推理倾向。

            Returns:
                (tendency_type, description)
                tendency_type: "pointing" / "doubting" / "lost"
            """
            # 这里简化处理：根据当前层数和线索数判断
            # 实际项目中可以根据具体线索标签分类统计
            collected = len(store.collected)

            if collected < 5:
                return ("lost", "现在手里的线索太碎了……得再找找，把它们串起来。")
            elif collected < 15:
                return ("pointing", "所有线索好像都指向同一个方向……但总觉得哪里不对。")
            else:
                return ("doubting", "等等，这个方向好像有问题……有没有反证来着？")

        def on_new_clue(self, cid):
            """获得新线索时触发。"""
            tendency, desc = self.check_tendency()
            return desc

        def on_stuck(self, seconds=300):
            """卡关超过设定时间时触发（软提示）。"""
            tendency, desc = self.check_tendency()
            # 根据倾向生成不同的提示
            if tendency == "lost":
                return "我是不是漏了什么细节？……那天晚上好像还有人看到了什么。"
            elif tendency == "pointing":
                return "所有线索都指向他……但总觉得太顺利了，是不是哪里错了？"
            else:
                return "等等，这个推理有漏洞吧？……再想想，反证是什么来着？"

        def before_choice(self, choice_context=""):
            """选择点前的内心独白。"""
            tendency, desc = self.check_tendency()
            return "选哪个好呢……总觉得[choice_context]会有问题，但又说不上来为什么。"


    # 全局独白系统实例
    monologue = MonologueSystem()


    def get_monologue_hint(event="new_clue", context=""):
        """获取一段内心独白。

        Args:
            event: 触发事件（new_clue / stuck / before_choice）
            context: 上下文（如选择点描述）
        """
        if event == "new_clue":
            return monologue.on_new_clue(context)
        elif event == "stuck":
            return monologue.on_stuck()
        elif event == "before_choice":
            return monologue.before_choice(context)
        else:
            return "……"


# ============================================================================
# Screen：内心独白弹窗（轻量提示）
# ============================================================================
screen monologue_overlay(msg="", heading="✦ 内心独白"):
    """内心独白/现场长文弹层（QA103/QA104：在 screen action 交互中替代 renpy.say 防嵌套交互异常）。"""
    modal True
    zorder 260
    key "K_ESCAPE" action Hide("monologue_overlay")
    key "game_menu" action Hide("monologue_overlay")
    add Solid("#00000099")

    # QA169：字号、框宽、内边距与分隔线随系统字号档缩放；≤1.0 档保持基线几何。
    #        >1.0 档超长正文才放进定高滚动区，避免长「现场记录」把按钮挤出屏幕。
    $ _mo_sc = pref_ui_scale()
    $ _mo_fs_head = pref_fs(24, 18, 42)
    $ _mo_fs_msg = pref_fs(20, 15, 34)
    $ _mo_fs_btn = pref_fs(18, 14, 32)
    $ _mo_lead = pref_fs(6, 4, 12)

    if _mo_sc <= 1.0:
        frame:
            xalign 0.5
            yalign 0.5
            xsize 680
            background "#211c16"
            padding (36, 28, 36, 28)

            vbox:
                spacing 16
                text heading size _mo_fs_head color "#cdbfa0" bold True
                add Solid("#8b7355") xsize 608 ysize 1
                text msg:
                    substitute False
                    size _mo_fs_msg
                    color "#f3e2bc"
                    line_leading _mo_lead
                textbutton "收起":
                    action Hide("monologue_overlay")
                    xalign 1.0
                    text_color "#cdbfa0"
                    text_size _mo_fs_btn
    else:
        $ _mo_t = min(1.0, max(0.0, (_mo_sc - 1.0) / 0.75))
        $ _mo_fw = int(round(680 + 440 * _mo_t))
        $ _mo_pad_h = int(round(36 + 24 * _mo_t))
        $ _mo_pad_v = int(round(28 + 20 * _mo_t))
        $ _mo_padding = (_mo_pad_h, _mo_pad_v, _mo_pad_h, _mo_pad_v)
        $ _mo_sp = int(round(16 + 10 * _mo_t))
        $ _mo_div_w = _mo_fw - _mo_pad_h * 2
        $ _mo_vp_max = int(round(200 + 180 * _mo_t))
        $ _mo_chars_per_line = max(8, int((_mo_div_w - 28) / max(1.0, _mo_fs_msg * 1.02)))
        $ _mo_lines = max(1, (len(str(msg)) + _mo_chars_per_line - 1) // _mo_chars_per_line)
        $ _mo_line_h = int(round(_mo_fs_msg * 1.45 + _mo_lead))
        $ _mo_content_h = _mo_lines * _mo_line_h
        $ _mo_need_scroll = _mo_content_h > _mo_vp_max

        frame:
            xalign 0.5
            yalign 0.5
            xsize _mo_fw
            background "#211c16"
            padding _mo_padding

            vbox:
                xfill True
                spacing _mo_sp
                text heading size _mo_fs_head color "#cdbfa0" bold True
                add Solid("#8b7355") xsize _mo_div_w ysize 1
                if _mo_need_scroll:
                    viewport:
                        xfill True
                        ysize _mo_vp_max
                        scrollbars "vertical"
                        mousewheel True
                        draggable True
                        vbox:
                            xfill True
                            text msg:
                                substitute False
                                size _mo_fs_msg
                                color "#f3e2bc"
                                line_leading _mo_lead
                else:
                    text msg:
                        substitute False
                        size _mo_fs_msg
                        color "#f3e2bc"
                        line_leading _mo_lead
                textbutton "收起":
                    action Hide("monologue_overlay")
                    xalign 1.0
                    text_color "#cdbfa0"
                    text_size _mo_fs_btn


# ============================================================================
# 便捷调用函数
# ============================================================================
init python:
    def say_monologue(event="new_clue", context=""):
        """显示一段内心独白。

        QA103：在 screen action（Function 动作）里调用时，当前 interaction 尚未
        结束，直接 renpy.say 会触发 Ren'Py「Cannot start an interaction in the
        middle of an interaction」异常（工具箱「内心独白 · 软提示」一点即崩）。
        检测到正在交互时改走轻量弹层屏，不嵌套交互；脚本里仍保持原来的对白行为。
        """
        text = get_monologue_hint(event, context)
        if renpy.game.context().interacting:
            renpy.show_screen("monologue_overlay", msg="（%s）" % text)
            return
        # 用方括号表示内心OS
        renpy.say(None, "（%s）" % text)

    def trigger_stuck_hint():
        """卡关触发软提示（5分钟无操作后调用）。"""
        say_monologue("stuck")
