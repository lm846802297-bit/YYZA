# ============================================================================
# systems/pattern_theatre_chain_viz.rpy —— 清算链可视化（Phase 4+）
# ----------------------------------------------------------------------------
# 用于觉醒演出中展示 W1 连锁清算链的红箭头连接动画
# 插入在 Act 3 排除演出之后、Act 4 合页之前
#
# 数据来源：W1_CHAIN_VIZ（由 w_series_chain() 提供）
# 数据格式：[(unit, day, killer), ...]
# ============================================================================


## ===========================================================================
## 清算链节点坐标配置
## ===========================================================================
init python:
    # 清算链节点布局（7环，水平排列，居中）
    # 屏幕宽度 1920，节点间距 240px，中心偏移
    CHAIN_LAYOUT = []
    _chain_start_x = 240  # 第一个节点起始 x
    _chain_spacing = 240  # 节点间距
    _node_y = 540         # 节点垂直居中（1080p 高度的一半）

    for _i, (_unit, _day, _killer, _victim) in enumerate(W1_CHAIN_VIZ):
        _x = _chain_start_x + _i * _chain_spacing
        CHAIN_LAYOUT.append({
            "index": _i,
            "unit": _unit,
            "day": _day,
            "killer": _killer,
            "victim": _victim,
            "x": _x,
            "y": _node_y,
        })

    # 箭头连接配置（从节点 i 到节点 i+1）
    CHAIN_ARROWS = []
    for _i in range(len(CHAIN_LAYOUT) - 1):
        _from = CHAIN_LAYOUT[_i]
        _to = CHAIN_LAYOUT[_i + 1]
        CHAIN_ARROWS.append({
            "from_index": _i,
            "to_index": _i + 1,
            "start_x": _from["x"] + 60,   # 节点右边缘
            "start_y": _from["y"],
            "end_x": _to["x"] - 60,       # 节点左边缘
            "end_y": _to["y"],
        })


## ===========================================================================
## ATL 动画：箭头绘制
## ===========================================================================
# 箭头从起点逐渐延伸到终点（模拟红箭头连接效果）
transform chain_arrow_draw(delay=0.0):
    xzoom 0.0
    pause delay
    linear 0.6 xzoom 1.0

## ===========================================================================
## ATL 动画：节点淡入
## ===========================================================================
transform chain_node_fadein(delay=0.0):
    alpha 0.0
    pause delay
    linear 0.4 alpha 1.0


## ===========================================================================
## Screen · 清算链可视化（Act 3.5）
## ===========================================================================
screen pattern_theatre_chain_screen():
    zorder 100
    modal True

    # 深色背景
    frame:
        xfill True
        yfill True
        background Solid("#0a0806")

    # 标题
    text "手帐 · 连环清算":
        xpos 0.5 xanchor 0.5
        ypos 80 yanchor 0.0
        size 32
        color "#b8924a"
        bold True
        font "fonts/SourceHanSerifSC-Regular.otf"

    # 副标题
    text "假如前一案的凶手，成了下一案的死者……":
        xpos 0.5 xanchor 0.5
        ypos 130 yanchor 0.0
        size 16
        color "#8a7d6b"
        font "fonts/SourceHanSerifSC-Regular.otf"

    # 清算链节点和箭头（动态生成）
    for _arrow in CHAIN_ARROWS:
        $ _from_idx = _arrow["from_index"]
        $ _to_idx = _arrow["to_index"]
        $ _delay = _from_idx * 0.6  # 每个箭头延迟出现

        # 箭头线（红色）
        add Solid("#a04030"):
            xpos _arrow["start_x"]
            ypos _arrow["start_y"]
            xsize _arrow["end_x"] - _arrow["start_x"]
            ysize 3
            at chain_arrow_draw(_delay)

        # 箭头尖端（三角形）
        text "〉":
            xpos _arrow["end_x"] - 6
            ypos _arrow["start_y"] + 1 yanchor 0.5
            size 26
            color "#a04030"
            font "fonts/SourceHanSerifSC-Regular.otf"
            at chain_node_fadein(_delay + 0.5)

    # 节点（圆形 + 文字）
    for _node in CHAIN_LAYOUT:
        $ _delay = _node["index"] * 0.6

        # 节点圆圈（金色）
        add Solid("#553f22"):
            xpos _node["x"] - 52
            ypos _node["y"] - 30
            xsize 104
            ysize 60
            at chain_node_fadein(_delay)

        # 死者短名（白色；⛔ 不显示 U-N 内部编号）
        $ _victim_short = "最后一人" if _node["victim"] == "最后" else _node["victim"]
        text _victim_short:
            xpos _node["x"] xanchor 0.5
            ypos _node["y"] yanchor 0.5
            size 20
            color "#ffffff"
            bold True
            font "fonts/SourceHanSerifSC-Regular.otf"
            at chain_node_fadein(_delay)

        # 日期标签（金色小字）
        text "第%d天" % _node["day"]:
            xpos _node["x"] xanchor 0.5
            ypos _node["y"] + 50 yanchor 0.0
            size 18
            color "#d4b886"
            font "fonts/SourceHanSerifSC-Regular.otf"
            at chain_node_fadein(_delay + 0.2)

        # 凶手信息（白色小字；⛔ 不显示「待指认」等长注解）
        $ _killer_short = _node["killer"].split("（")[0].split("·")[0]
        text ("？" if _killer_short == "X" else _killer_short):
            xpos _node["x"] xanchor 0.5
            ypos _node["y"] - 50 yanchor 1.0
            size 18
            color "#d4c5a9"
            font "fonts/SourceHanSerifSC-Regular.otf"
            at chain_node_fadein(_delay + 0.2)


## ===========================================================================
## Label · 清算链演出入口
## ===========================================================================
label pattern_theatre_chain:
    # 检查是否有清算链数据
    if not W1_CHAIN_VIZ:
        # 降级：直接跳到 Act 4
        jump pattern_theatre_act4

    # 显示清算链屏幕
    show screen pattern_theatre_chain_screen
    play sound "audio/sfx/sfx_chain.wav" fadein 0.5

    # 与前后两幕一致，模态演出屏不能挡住脚本的计时器。
    $ renpy.pause(6.0, modal=False)

    # 隐藏屏幕
    hide screen pattern_theatre_chain_screen
    pause 0.5

    # 进入 Act 4
    jump pattern_theatre_act4
