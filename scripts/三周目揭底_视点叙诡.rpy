# ============================================================================
# scripts/三周目揭底_视点叙诡.rpy
# 视点不可靠叙诡——"香月身体里住着另一个人"
# ============================================================================

label week3_reveal_perspective:
    scene black with dissolve

    # 三周目L5，视角开始扭曲
    play music "epic_reveal.ogg" fadeout 2

    centered "——第三周目 · 全景视角——" with dissolve
    pause 2

    scene study_room_white with dissolve

    # 香月（其实是木更津）站在房间中央
    show katsuragi neutral at center
    with dissolve

    "香月"
    "……你终于来了。"

    "香月"
    "不对——应该说，你终于想起来了。"

    show textbox show

    mc "什么意思？我……我是香月啊。"

    "香月"
    "你以为你是香月？"

    "香月"
    "那你告诉我——你为什么知道那扇门后面的机关怎么开？"

    mc "我……我不知道为什么，但我就是知道。"

    "香月"
    "因为那不是你的记忆。"

    "香月"
    "那是我的记忆。"

    show katsuragi smile

    "香月"
    "我叫木更津。我在这座馆里待了三十年——研究每一个密室、每一条机关、每一个人的秘密。"

    "香月"
    "然后有一天，我把我的意识，封进了一个年轻人的身体里。"

    mc "你说什么……？"

    "香月"
    "你以为你是受邀来查案的侦探？你以为你是局外人？"

    show katsuragi angry

    "香月"
    "你就是我！我就是你！我们是同一个人——不同时代的同一个意识！"

    # 闪回：所有伏笔
    scene flashback_hallway with dissolve

    "香月（画外音）"
    "你还记得吗？第一天到洋馆，你说你头有点晕。"

    "香月（画外音）"
    "那不是晕船——那是我们两个人的意识在打架。"

    scene flashback_study with dissolve

    "香月（画外音）"
    "你说这扇门你好像在哪里见过。"

    "香月（画外音）"
    "因为我早就来过这里——在你出生之前。"

    scene flashback_mechanism with dissolve

    "香月（画外音）"
    "你说你突然知道这个机关怎么开了，你不知道为什么。"

    "香月（画外音）"
    "因为那是我的知识——我花了三十年研究出来的机关。"

    # 回到现实
    scene study_room_white with dissolve
    show katsuragi neutral at center

    mc "所以……我一直都是你？"

    "香月"
    "我们一直都是同一个人。"

    "香月"
    "你以为你在查案——其实你是在面对你自己。"

    show katsuragi smile

    "香月"
    "欢迎回到真相，木更津。"

    "香月"
    "或者……你还是想叫自己香月？"

    centered "—— 视点叙诡 · 揭底完成 ——"
    pause 2

    return
