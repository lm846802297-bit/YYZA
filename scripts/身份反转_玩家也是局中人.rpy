# ============================================================================
# scripts/身份反转_玩家也是局中人.rpy
# Type Help / 加利宅邸悬案风格
# 你以为你是外来侦探——其实你本来就在案中
# ============================================================================

label week3_identity_reveal:
    scene black with dissolve

    play music "dramatic_reveal.ogg" fadeout 2

    centered "—— 你以为你是谁？——" with dissolve
    pause 2

    # 一周目的回忆
    scene flashback_office with dissolve

    "（闪回：一周目开头）"

    mc "你好，我是侦探香月。我收到了你们的委托，来调查这座洋馆的案子。"

    # 回到三周目
    scene truth_room_white with dissolve

    "你以为这是委托。"

    "你以为你是被请来的。"

    "你以为你是局外人。"

    scene flashback_letter with dissolve

    "（闪回：那封邀请信）"

    mc "这封信……是谁寄的？"

    # 回到现实
    scene truth_room_white with dissolve

    "那封信不是别人寄的。"

    "是你自己寄的。"

    mc "……什么？"

    "你不记得了？"

    scene flashback_writing_letter with dissolve

    "三十年前，木更津写下了那封信。"

    "然后他把自己的意识封进了一个年轻人的身体里——那个年轻人就是你。"

    scene truth_room_white with dissolve

    mc "所以……我是自己请我自己来查案的？"

    "对。"

    "因为你不敢面对真相。你把真相封起来了，然后派了一个'外来的侦探'来查案。"

    mc "我为什么要这么做？"

    "因为真相太残酷了。"

    "你杀了人，木更津。或者说——我们杀了人。"

    mc "……"

    "你不敢承认，所以你创造了一个'香月'——一个清白的、外来的侦探，让他来查案。"

    "你以为你能找到真相，又不用承担责任。"

    scene katsuragi_sad at center

    "香月"
    "但你错了。"

    "香月"
    "真相不会因为你逃避就消失。"

    "香月"
    "它一直在那里——在这座馆里，在你心里。"

    centered "—— 身份反转 · 揭底完成 ——"
    pause 2

    return
