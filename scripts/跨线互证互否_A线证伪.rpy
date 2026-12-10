# ============================================================================
# scripts/跨线互证互否_A线证伪.rpy
# AKIBA LOST风格——A线证词要到B线才能证伪
# ============================================================================

label week2_cross_line_contradiction:
    scene black with dissolve

    centered "—— 跨线互证 · 你之前相信的是假的 ——" with dissolve
    pause 2

    # 一周目香月线的回忆
    scene flashback_butler_testimony with dissolve

    "（闪回：一周目 · 管家的证词）"

    butler "我整晚都在厨房做饭，一步都没离开过。"

    mc "好的，我相信你。"

    # 二周目麦卡托线
    scene gate_ledger with dissolve
    pause 1

    # 麦卡托在看登记簿
    show macseado look_down at left

    macseado "……不对。"

    mc_week2 "怎么了？"

    macseado "门房登记簿——管家22:15出现在大厅，23:40出现在二楼。"

    macseado "他说他整晚在厨房？他撒谎。"

    # 香月线的回忆
    scene flashback_kitchen with dissolve

    "（你想起一周目，你完全相信了管家的话。）"

    mc_week2 "原来……我一周目相信的证词，是假的。"

    macseado "对。因为你是香月——你只会听证词，不会去翻登记簿。"

    macseado "我是麦卡托——我会去翻那些冷冰冰的、被动的硬件记录。"

    scene truth_room with dissolve
    show macseado smile at center

    macseado "这就是为什么你需要第二周目。"

    macseado "有些真相，换个视角才能看到。"

    centered "—— 跨线证伪 · 完成 ——"
    pause 2

    return
