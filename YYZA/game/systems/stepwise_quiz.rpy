# ============================================================================
# systems/stepwise_quiz.rpy —— 阶梯式强制推理提问
# 灵感：奥术律师 Tyrion Cuthbert
# 调查到关键节点时，游戏停下来问你具体问题——答对才继续
# ============================================================================
init offset = -3

# 只回看已取得的现场证据，不替玩家裁定密室成因。
define L1_QUIZ = [
    {"clue": "H18", "question": "地狱之门的门扉上部，有什么痕迹？", "answer": "有赤豆大小的贯穿小孔", "options": ["有赤豆大小的贯穿小孔", "有一道长裂缝", "嵌着一块玻璃", "有一排铁钉"]},
    {"clue": "H21", "question": "保险柜表面的灰，是什么样的？", "answer": "薄薄一层，覆得很匀", "options": ["厚厚一层，堆在一角", "薄薄一层，覆得很匀", "只积在把手上", "表面没有灰"]},
    {"clue": "H02", "question": "伊都的头颅是在哪里发现的？", "answer": "地狱之门内", "options": ["保险柜里", "唱片旁", "地狱之门内", "门厅的衣帽架上"]},
]

init python:
    def stepwise_quiz_ready():
        return all(has(question["clue"]) for question in L1_QUIZ)

    def stepwise_quiz_choice(step, choice):
        if choice != L1_QUIZ[step]["answer"]:
            return Notify("（这条和现场对不上，换一个试试。）")
        if step + 1 == len(L1_QUIZ):
            return [Notify("（现场的记录重新对上了。）"), Hide("stepwise_quiz_screen")]
        return [Notify("（嗯，和现场对得上。）"), SetScreenVariable("quiz_step", step + 1)]


screen stepwise_quiz_screen():
    modal True
    zorder 100
    default quiz_step = 0
    key "game_menu" action Hide("stepwise_quiz_screen")
    add Solid("#1a1a1a", xysize=(config.screen_width, config.screen_height))

    $ _sq_sc = pref_ui_scale()
    $ _sq_t = max(0.0, min((_sq_sc - 1.0) / 0.75, 1.0))
    $ _sq_fs_title = pref_fs(26, 20, 44)
    $ _sq_fs_sub = pref_fs(14, 11, 26)
    $ _sq_fs_q = pref_fs(22, 17, 38)
    $ _sq_fs_opt = pref_fs(16, 12, 28)
    $ _sq_fs_close = pref_fs(14, 11, 26)
    $ _sq_y_title = 0.05 if _sq_sc <= 1.0 else 0.03
    $ _sq_y_line = 0.085 if _sq_sc <= 1.0 else 0.084
    $ _sq_y_sub = 0.115 if _sq_sc <= 1.0 else 0.105
    $ _sq_y_opts = 0.45 if _sq_sc <= 1.0 else 0.62
    $ _sq_rule_w = 350 if _sq_sc <= 1.0 else int(round(350 + 120 * _sq_t))
    $ _sq_qw = 800 if _sq_sc <= 1.0 else int(round(800 + 440 * _sq_t))
    $ _sq_qh = 150 if _sq_sc <= 1.0 else int(round(150 + 80 * _sq_t))
    $ _sq_qpad = 25 if _sq_sc <= 1.0 else int(round(25 + 15 * _sq_t))
    $ _sq_bw = 500 if _sq_sc <= 1.0 else int(round(500 + 260 * _sq_t))
    $ _sq_bh = 50 if _sq_sc <= 1.0 else int(round(50 + 28 * _sq_t))
    $ _sq_osp = 15 if _sq_sc <= 1.0 else int(round(15 + 9 * _sq_t))

    # 🔴 2026-10-10 修（宪法 C3 零分母）：原写
    #   「—— 现场的三个问题 · 第 [current_quiz_step+1] / [len(L1_QUIZ)] 题 ——」
    #   —— 「第 x / y 题」命中 §一·补2 b3.3 第①类（x/N）＋ 第③类（序数）。
    #   ⇒ 去分母与序数；「三个问题」是**题干自带的叙事信息**（下一行文案就是
    #      「试着用你手里的现象，回答这三问。」）⇒ ⛔ 不因去计数而丢失。
    text "—— 现场的三个问题 ——":
        xalign 0.5 yalign _sq_y_title size _sq_fs_title color "#cdbfa0" bold True
    add "#b8924a" xalign 0.5 yalign _sq_y_line xsize _sq_rule_w ysize 1
    text "试着用你手里的现象，回答这三问。":
        xalign 0.5 yalign _sq_y_sub size _sq_fs_sub color "#888"

    # 问题
    if stepwise_quiz_ready() and 0 <= quiz_step < len(L1_QUIZ):
        $ q = L1_QUIZ[quiz_step]
        frame:
            xalign 0.5 yalign 0.2 xsize _sq_qw ysize _sq_qh background "#2a2520" padding (_sq_qpad, _sq_qpad, _sq_qpad, _sq_qpad)
            text q["question"]:
                size _sq_fs_q color "#f3e2bc" bold True xalign 0.5 yalign 0.5

        # 选项
        vbox:
            xalign 0.5 yalign _sq_y_opts spacing _sq_osp
            for opt in q["options"]:
                button:
                    action stepwise_quiz_choice(quiz_step, opt)
                    xsize _sq_bw ysize _sq_bh background "#3a3530" hover_background "#cdbfa0"
                    text opt:
                        xalign 0.5 yalign 0.5 size _sq_fs_opt color "#f3e2bc"

    textbutton "关闭":
        action Hide("stepwise_quiz_screen") xalign 0.5 yalign 0.94 text_color "#888" text_size _sq_fs_close
