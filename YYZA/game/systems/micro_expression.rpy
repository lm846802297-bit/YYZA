# ============================================================================
# systems/micro_expression.rpy —— 微表情测谎系统（#04）
# ----------------------------------------------------------------------------
# 归属：engineering-lead（审讯交互层）
# 依据：脚本/交互系统设计/有翼之暗_交互系统04_微表情测谎系统.md
#
# ★ 核心思路：审讯时嫌疑人立绘随问题命中程度产生表情变化，
#   玩家通过表情判断"哪个方向有秘密"，比系统弹窗提示更沉浸。
# ★ 表情分级：S0平静 / S1微怔 / S2动摇 / S3崩溃
# ★ 与 #03 双证矛盾配合：表情是"指南针"，指认是"武器"
# init offset = -6
# ============================================================================
init offset = -6


init python:
    # ========================================================================
    # 数据模型
    # ========================================================================

    class InterrogationSession:
        """一次审讯会话。

        Attributes:
            suspect_name: 嫌疑人名字
            expression_level: 当前表情等级（0=平静, 1=微怔, 2=动摇, 3=崩溃）
            questions: 可用问题列表 [{id, text, hit_level, secret_id}]
            secrets: 嫌疑人的秘密列表 [{id, question_id, reward_flag}]
            unlocked_secrets: 已解锁的秘密ID列表
        """
        def __init__(self, suspect_name, questions, secrets):
            self.suspect_name = suspect_name
            self.expression_level = 0  # S0 平静
            self.questions = questions
            self.secrets = secrets
            self.unlocked_secrets = []

        def ask_question(self, question_id):
            """玩家提问，返回表情变化和回答。

            Returns:
                (new_expression_level, answer_text, secret_unlocked)
            """
            # 找到这个问题
            q = None
            for question in self.questions:
                if question["id"] == question_id:
                    q = question
                    break
            if not q:
                return self.expression_level, "……", None

            # 判定表情变化
            hit_level = q.get("hit_level", 0)  # 0=没命中, 1=擦边, 2=正中, 3=戳穿
            self.expression_level = max(self.expression_level, hit_level)

            # 检查是否解锁了秘密
            secret_unlocked = None
            if hit_level >= 2:
                # 这个问题命中了秘密，解锁
                secret_id = q.get("secret_id")
                if secret_id and secret_id not in self.unlocked_secrets:
                    self.unlocked_secrets.append(secret_id)
                    secret_unlocked = secret_id
                    # 写入奖励 Flag
                    for s in self.secrets:
                        if s["id"] == secret_id:
                            reward = s.get("reward_flag", "")
                            if reward:
                                add_clue(reward)
                            break

            answer = q.get("answer", "……")
            return self.expression_level, answer, secret_unlocked

        def get_expression_label(self):
            """获取当前表情的文字描述。"""
            labels = {
                0: "平静",
                1: "微怔（眼神闪躲）",
                2: "动摇（额头出汗）",
                3: "崩溃（脸色发白）",
            }
            return labels.get(self.expression_level, "平静")

        def is_breakthrough(self):
            """是否已经突破了嫌疑人的心理防线？"""
            return self.expression_level >= 3


    # 当前审讯会话
    current_interrogation = None
    interrogation_last_answer = ""


    def start_interrogation(suspect_name, questions, secrets):
        """启动一次审讯。"""
        global current_interrogation, interrogation_last_answer
        current_interrogation = InterrogationSession(suspect_name, questions, secrets)
        interrogation_last_answer = ""
        renpy.show_screen("interrogation_screen")

    def end_interrogation():
        """结束审讯并清掉会话（否则工具箱里的「微表情审讯」入口会长期残留旧会话）。"""
        global current_interrogation, interrogation_last_answer
        current_interrogation = None
        interrogation_last_answer = ""

    def ask_question_via_ui(question_id):
        """通过 UI 提问。"""
        global current_interrogation
        if current_interrogation:
            return current_interrogation.ask_question(question_id)
        return 0, "……", None

    def ask_question_ui(question_id):
        """按钮封装：⛔ 吞掉 ask_question_via_ui 的返回值。

        🔴 2026-10-11 修（35eb 族）：`Function(ask_question_via_ui, q["id"])`
        恒返回三元组 `(level, answer, secret)`（非 None）⇒ `behavior.run()`
        返回非 None ⇒ `Button.event` 返回非 None ⇒ Ren'Py 结束当前交互
        （core.py:2776 `while rv is None:`）。宿主 screen interrogation_screen
        由 `:99 renpy.show_screen("interrogation_screen")`（本文件）与
        systems/toolbox_menu.rpy:123 `ShowTransient(...)` 打开，均属 Show 语境
        ⇒ 点一个提问按钮即关屏，紧跟着的追问文本看不到。

        返回语义保留在 ask_question_via_ui 本体（供引擎/探针读判定），按钮走本封装。
        """
        global interrogation_last_answer
        _level, _answer, _secret = ask_question_via_ui(question_id)
        interrogation_last_answer = _answer if _answer else ""


# ============================================================================
# Screen：审讯界面
# ============================================================================
screen interrogation_screen():
    modal True
    # QA99：补 ESC 出口，与「结束审讯」按钮同语义（modal 屏原无键盘出口）。
    key "K_ESCAPE" action [Function(end_interrogation), Hide("interrogation_screen")]
    zorder 100

    add Solid("#1a1a1a")

    # QA161：字号随设置档位缩放；<=1.0 档保持原布局，>1.0 档改纵向流式避免遮挡。
    $ _ie_sc = pref_ui_scale()
    $ _ie_fs_title = pref_fs(28, 22, 46)
    $ _ie_fs_expr = pref_fs(18, 14, 30)
    $ _ie_fs_emoji = pref_fs(80, 60, 120)
    $ _ie_fs_face0 = pref_fs(20, 15, 32)
    $ _ie_fs_face = pref_fs(18, 14, 30)
    $ _ie_fs_answer = pref_fs(17, 14, 28)
    $ _ie_fs_pick = pref_fs(18, 14, 30)
    $ _ie_fs_q = pref_fs(18, 14, 30)
    $ _ie_fs_btn = pref_fs(16, 13, 27)

    if current_interrogation:
        $ _ie_lvl = current_interrogation.expression_level
        $ _ie_emoji = "😐" if _ie_lvl == 0 else ("😯" if _ie_lvl == 1 else ("😰" if _ie_lvl == 2 else "😱"))
        $ _ie_face_label = "平静" if _ie_lvl == 0 else ("微怔 · 眼神闪躲" if _ie_lvl == 1 else ("动摇 · 额头出汗" if _ie_lvl == 2 else "崩溃 · 防线失守"))
        $ _ie_face_color = "#888" if _ie_lvl == 0 else ("#aaa" if _ie_lvl == 1 else ("#bbb" if _ie_lvl == 2 else "#ccc"))
        $ _ie_face_fs = _ie_fs_face0 if _ie_lvl == 0 else _ie_fs_face
        $ _ie_line = (current_interrogation.suspect_name + "：「" + interrogation_last_answer + "」") if interrogation_last_answer else "选一个问题，听对方如何回答。"
        $ _ie_has_ans = bool(interrogation_last_answer)

        if _ie_sc <= 1.0:
            # 标题
            text "🔍 审讯 · [current_interrogation.suspect_name]":
                xalign 0.5
                yalign 0.05
                size _ie_fs_title
                color "#cdbfa0"
                bold True

            # 装饰线
            add "#b8924a" xalign 0.5 yalign 0.09 xsize 300 ysize 1

            # 表情状态指示
            frame:
                xalign 0.5
                yalign 0.13
                background "#2a2520"
                padding (20, 10, 20, 10)

                text "📊 当前表情：[current_interrogation.get_expression_label()]":
                    size _ie_fs_expr
                    color "#8b7355"

            # 嫌疑人立绘占位（后续替换为真实立绘差分）
            frame:
                xalign 0.5
                yalign 0.28
                xsize 320
                ysize 320
                background "#3a3530"

                text _ie_emoji:
                    xalign 0.5
                    yalign 0.4
                    size _ie_fs_emoji
                text _ie_face_label:
                    xalign 0.5
                    yalign 0.65
                    size _ie_face_fs
                    color _ie_face_color

            # 回答显示（QA95）：问完立刻显示对方刚才那句话，不再只沉默地换表情
            frame:
                xalign 0.5
                yalign 0.56
                xsize 900
                ysize 110
                background "#2a2520"
                padding (18, 12, 18, 12)

                text _ie_line:
                    size _ie_fs_answer
                    color ("#f3e2bc" if _ie_has_ans else "#777")
                    xalign 0.5
                    yalign 0.5
                    xmaximum 860
                    text_align 0.5

            # 问题列表
            frame:
                xalign 0.5
                yalign 0.75
                xsize 800
                ysize 180
                background "#2a2520"
                padding (15, 15, 15, 15)

                has vbox
                text "选择要问的问题：" size _ie_fs_pick color "#8b7355":
                    xalign 0.5

                null height 10

                # 问题按钮
                vbox:
                    spacing 8
                    xalign 0.5
                    for q in current_interrogation.questions:
                        textbutton q["text"]:
                            action Function(ask_question_ui, q["id"])
                            text_color "#cdbfa0"
                            text_size _ie_fs_q

            # 底部按钮
            hbox:
                xalign 0.5
                yalign 0.95
                spacing 30

                textbutton "结束审讯":
                    # 🔴 2026-10-11 修：本屏由 renpy.show_screen("interrogation_screen") 打开
                    #    （micro_expression.rpy:99，叠加层）——叠加层里 Return() 无调用方接收，
                    #    点了不关屏、modal True 吞 ESC 直接卡死。正解＝对称的 Hide()。
                    # QA97：关闭时一并清掉会话，避免工具箱「微表情审讯」残留旧入口。
                    action [Function(end_interrogation), Hide("interrogation_screen")]
                    text_color "#888"
                    text_size _ie_fs_btn
        else:
            vbox:
                xalign 0.5
                yalign 0.5
                spacing 12

                text "🔍 审讯 · [current_interrogation.suspect_name]":
                    xalign 0.5
                    size _ie_fs_title
                    color "#cdbfa0"
                    bold True

                add "#b8924a" xalign 0.5 xsize 480 ysize 1

                frame:
                    xalign 0.5
                    background "#2a2520"
                    padding (28, 10, 28, 10)

                    text "📊 当前表情：[current_interrogation.get_expression_label()]":
                        size _ie_fs_expr
                        color "#8b7355"

                frame:
                    xalign 0.5
                    xsize 340
                    ysize 340
                    background "#3a3530"

                    text _ie_emoji:
                        xalign 0.5
                        yalign 0.18
                        size _ie_fs_emoji
                    text _ie_face_label:
                        xalign 0.5
                        yalign 0.68
                        size _ie_face_fs
                        color _ie_face_color

                frame:
                    xalign 0.5
                    xsize 1480
                    ysize 116
                    background "#2a2520"
                    padding (28, 16, 28, 16)

                    text _ie_line:
                        size _ie_fs_answer
                        color ("#f3e2bc" if _ie_has_ans else "#777")
                        xalign 0.5
                        yalign 0.5
                        xmaximum 1400
                        text_align 0.5

                frame:
                    xalign 0.5
                    xsize 1480
                    background "#2a2520"
                    padding (24, 12, 24, 12)

                    vbox:
                        xalign 0.5
                        spacing 8

                        text "选择要问的问题：":
                            xalign 0.5
                            size _ie_fs_pick
                            color "#8b7355"

                        null height 4

                        vbox:
                            xalign 0.5
                            spacing 8
                            for q in current_interrogation.questions:
                                textbutton q["text"]:
                                    action Function(ask_question_ui, q["id"])
                                    text_color "#cdbfa0"
                                    text_size _ie_fs_q

                hbox:
                    xalign 0.5
                    spacing 40

                    textbutton "结束审讯":
                        action [Function(end_interrogation), Hide("interrogation_screen")]
                        text_color "#888"
                        text_size _ie_fs_btn


# ============================================================================
# 示例测试数据
# ============================================================================
init python:
    # 山部的审讯（示例）
    INTERROGATION_SAMPLE = {
        "suspect_name": "山部",
        "questions": [
            {
                "id": "q1",
                "text": "你昨晚六点在哪里？",
                "hit_level": 2,  # 正中秘密
                "secret_id": "S1",
                "answer": "我……我在自己房间里。",
            },
            {
                "id": "q2",
                "text": "储藏室的食材是你放的吗？",
                "hit_level": 1,  # 擦边
                "secret_id": "",
                "answer": "是、是的。每天都是我去放。",
            },
            {
                "id": "q3",
                "text": "你听到过畝傍的声音吗？",
                "hit_level": 0,  # 没命中
                "secret_id": "",
                "answer": "没有。我什么都没听到。",
            },
        ],
        "secrets": [
            {
                "id": "S1",
                "reward_flag": "R08",
            },
        ],
    }
