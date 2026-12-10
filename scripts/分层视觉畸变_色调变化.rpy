# ============================================================================
# scripts/分层视觉畸变_色调变化.rpy
# 每深入一层，洋馆的色调变化：暖黄→冷蓝→红绿对比→黑白→纯白
# ============================================================================

label layer_visual_transformation:
    scene black with dissolve

    centered "—— 螺旋六层 · 视觉畸变 ——" with dissolve
    pause 2

    # L1 · 表象层（暖黄色）
    scene layer1_warm with dissolve
    pause 1.5

    centered "L1 · 表象层"
    centered "暖黄色的灯光，看起来一切都很正常。"
    centered "你以为这只是一座普通的旧洋馆。"
    pause 2

    # L2 · 转折层（冷蓝色）
    scene layer2_blue with dissolve
    pause 1.5

    centered "L2 · 转折层"
    centered "灯光变冷了。"
    centered "阴影变长了，走廊好像也变得更深了。"
    pause 2

    # L3 · 对峙层（红绿对比）
    scene layer3_red_green with dissolve
    pause 1.5

    centered "L3 · 对峙层"
    centered "蜡烛开始忽明忽暗。"
    centered "红色的火光和绿色的阴影交织在一起——你开始分不清哪里是真的。"
    pause 2

    # L4 · 真容层（黑白）
    scene layer4_black_white with dissolve
    pause 1.5

    centered "L4 · 真容层"
    centered "色彩褪去了。"
    centered "整个世界变成了一张黑白照片——只有真相是真实的，其他都是修饰。"
    pause 2

    # L5 · 真相层（纯白）
    scene layer5_white with dissolve
    pause 1.5

    centered "L5 · 真相层"
    centered "一切归于纯白。"
    centered "没有阴影，没有色彩，没有修饰——只有赤裸裸的真相。"
    pause 2

    return
