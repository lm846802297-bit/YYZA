# ============================================================================
# systems/archive_library.rpy —— 可搜索档案库（手帐升级 · #01）
# ----------------------------------------------------------------------------
# 归属：engineering-lead（UI 交互层）
# 依据：脚本/交互系统设计/有翼之暗_交互系统01_可搜索档案库_手帐升级.md
#
# ★ 与手帐的关系：手帐=笔记本（线性浏览），档案库=资料室（主动搜索）
# ★ 铁律：不显示总数、不显示"未解锁"、不提示"还有没查到的"
# ★ 搜索范围：仅已获得的线索（H/R/U 三类），未获得的不出现在结果中
# ★ 记录玩家搜索行为（供 L6 收据系统调用）
# init offset = -5
# ============================================================================
init offset = -5

## ---- 档案库 UI 样式 ----
# 与手帐风格统一：主色 #cdbfa0，hover #f3e2bc
style archive_search_box is input:
    xsize 600
    ysize 40
    padding (10, 10, 10, 10)

style archive_result_item is button:
    xfill True
    ypadding 8
    xpadding 12
    background None
    hover_background "#e8e0d0"

style archive_result_title is text:
    color "#2a2a2a"
    size 22
    font "fonts/SourceHanSansCN-Regular.otf"

style archive_result_text is text:
    color "#555"
    size 18
    font "fonts/SourceHanSansCN-Regular.otf"

style archive_result_category is text:
    color "#8b7355"
    size 16
    italic True

style archive_section_header is text:
    color "#6b5335"
    size 20
    bold True
    font "fonts/SourceHanSansCN-Regular.otf"

# 底部按钮样式（统一手帐风格）
# ⛔ 2026-10 修复：本 style 定义在 8.5.3 反复触发 build_style 属性名崩溃
#   （textbutton 无 size / text_size 等属性名在该引擎版本下不可用），且全工程
#   无任何引用（grep 仅本定义）。删除——textbutton 用默认样式渲染即可，不影响功能。


init python:
    # ========================================================================
    # 数据层
    # ========================================================================

    # 搜索历史（供 L6 收据系统调用）
    if not hasattr(store, 'archive_search_history'):
        store.archive_search_history = []

    def archive_search(query):
        """搜索已获得的线索，返回匹配的条目列表。

        匹配规则：标题 + 正文，模糊匹配（任一关键词命中即算）。
        返回：[{cid, title, text, category, score}]
        """
        if not query or not query.strip():
            return []

        query = query.strip().lower()
        keywords = [k for k in query.split() if k]
        if not keywords:
            return []

        results = []
        for cid in store.clue_order:
            if not has(cid):
                continue
            meta = store.clue_meta.get(cid, {})
            title = meta.get("title", "")
            text = meta.get("text", "")
            cat = meta.get("category", "")

            # 计算匹配分数
            score = 0
            title_lower = title.lower()
            text_lower = text.lower()

            for kw in keywords:
                if kw in title_lower:
                    score += 10  # 标题命中权重高
                if kw in text_lower:
                    score += 5   # 正文命中

            if score > 0:
                results.append({
                    "cid": cid,
                    "title": title,
                    "text": text,
                    "category": cat,
                    "score": score,
                })

        # 按分数降序排列
        results.sort(key=lambda x: -x["score"])
        return results

    def archive_filter_by_category(results, cat):
        # 按类别过滤搜索结果（cat 为 "H"/"R"/"U"），供结果列表分组展示（screen :218 调用）
        return [r for r in (results or []) if r.get("category") == cat]

    def archive_log_search(query):
        """记录一次搜索行为（供 L6 收据系统调用）。

        2026-12-25 修：current_day 并非 store 变量（真实来源是 ai_config /
        estate_current_day），current_layer 是函数而非数值——原 getattr 会
        把 day 写成固定 1、把 layer 写成函数对象。改走同源取值并落成 int。
        """
        if query and query.strip():
            try:
                _search_day = int(estate_current_day())
            except Exception:
                _search_day = 1
            try:
                _search_layer = int(current_layer())
            except Exception:
                _search_layer = int(getattr(store, "layer", 0) or 0)
            store.archive_search_history.append({
                "query": query.strip(),
                "day": _search_day,
                "layer": _search_layer,
            })

    def archive_get_search_count():
        """获取搜索次数（供 L6 收据系统调用）。"""
        return len(store.archive_search_history)

    def archive_close_library():
        """关闭档案库：清掉搜索输入/检索结果/已检索标记，避免下次打开残留旧结果。"""
        store.archive_search_input = ""
        store.archive_search_results = []
        store.archive_has_searched = False
        renpy.hide_screen("archive_library")


# 🔴 2026-10-03 修「打开档案库必崩/卡死」三连：
#   ① input value 曾为 ScreenVariableInputValue("")（空变量名）→ 渲染即
#      00inputvalues.rpy:158 cs.scope[""] → KeyError: ''（当日 traceback 实证）。
#   ② 变量载体改了两轮才定案（2026-10-04 实测）：
#      · screen 级 default + ScreenVariableInputValue → 打开即卡死（interaction 重启环）；
#      · store 级 default + ScreenVariableInputValue → KeyError（cs.scope 不回落 store）；
#      · ✅ 终解＝store 级 default + **VariableInputValue**（直接读写 store，零屏内副作用）；
#        检索回调 archive_do_search（:32x）同步改读 store，口径一致。
#   ③ 同文件 2 处 `padding 20/30`（整数）→ padding_property 索引 int 崩溃，已改四元组。
default archive_search_input = ""
default archive_search_results = []
default archive_has_searched = False


# ============================================================================
# Screen：档案库主界面
# ============================================================================
init python:
    def arl_ui_scale():
        try:
            scale = float(getattr(preferences, "text_size_scale", 1.0) or 1.0)
        except Exception:
            scale = 1.0
        return max(0.75, min(1.75, scale))

    def arl_fs(base, minimum, maximum):
        return int(round(max(minimum, min(maximum, base * arl_ui_scale()))))


screen archive_library():
    modal True
    zorder 100

    key "game_menu" action Function(archive_close_library)
    add Solid("#1a1a1a")

    $ _s = arl_ui_scale()
    $ _g = max(0.0, min(1.0, (_s - 1.0) / 0.75))
    $ _title_fs = arl_fs(32, 24, 42)
    $ _input_fs = arl_fs(20, 15, 28)
    $ _btn_fs = arl_fs(18, 15, 26)
    $ _hist_fs = arl_fs(14, 11, 20)
    $ _empty_fs = arl_fs(20, 15, 28)
    $ _cat_fs = arl_fs(20, 15, 28)
    $ _row_title_fs = arl_fs(20, 15, 28)
    $ _row_text_fs = arl_fs(16, 12, 22)
    $ _end_fs = arl_fs(16, 12, 22)
    $ _footer_fs = arl_fs(33, 25, 42)
    $ _title_y = int(round(60 + 4 * _g))
    $ _search_y = int(round(120 + 26 * _g))
    $ _hist_y = int(round(178 + 42 * _g))
    $ _res_y = int(round(260 + 52 * _g))
    $ _field_pad = int(round(8 + 6 * _g))
    $ _input_w = int(round(580 + 240 * _g))
    $ _search_gap = int(round(10 + 4 * _g))
    $ _res_w = int(900 + 400 * _g)
    $ _res_h = int(460 + 160 * _g)
    $ _res_pad = int(round(20 + 10 * _g))
    $ _view_w = _res_w - 2 * _res_pad - 20
    $ _view_h = _res_h - 2 * _res_pad
    $ _row_gap = int(round(10 + 4 * _g))
    $ _row_inner_gap = int(round(2 + 2 * _g))
    $ _row_px = int(round(12 + 4 * _g))
    $ _row_py = int(round(6 + 4 * _g))
    $ _row_text_w = _view_w - 24 - 2 * _row_px
    $ _footer_gap = int(round(30 + 10 * _g))

    # 顶部栏
    text "苍鸦城档案库" size _title_fs color "#cdbfa0" font "fonts/SourceHanSansCN-Regular.otf":
        xalign 0.5
        ypos _title_y

    # 搜索框
    hbox:
        xalign 0.5
        ypos _search_y
        spacing _search_gap

        frame:
            background "#f5f0e6"
            xsize _input_w + 2 * _field_pad
            padding (_field_pad, _field_pad)

            input:
                id "archive_search_input"
                value VariableInputValue("archive_search_input")
                color "#333"
                size _input_fs
                pixel_width _input_w
                xfill True
                prefix ""
                suffix ""

        textbutton "检索":
            action Function(archive_do_search)
            text_color "#cdbfa0"
            text_size _btn_fs

    # 最近搜索记录（供 L6 收据系统展示）
    if len(store.archive_search_history) > 0:
        # 2026-10-07：原内联 [color='#6b5335']%d[/color] 会被 substitute 当
        #   Python 表达式求值 → SyntaxError 崩屏。改纯文本（外层 color #888）。
        text "已翻检 %d 次" % len(store.archive_search_history):
            xalign 0.5
            ypos _hist_y
            size _hist_fs
            color "#888"

    # 结果区域
    frame:
        xalign 0.5
        ypos _res_y
        xsize _res_w
        ysize _res_h
        background "#f5f0e6"
        padding (_res_pad, _res_pad)

        $ _search_visible_ids = set(notebook_visible_clue_ids())
        $ shown_results = [item for item in archive_search_results if item["cid"] in _search_visible_ids]
        if not shown_results:
            # 空状态：区分"还没搜"与"搜了没有"
            if getattr(store, "archive_has_searched", False):
                text "没有这样的记录。" size _empty_fs color "#888":
                    xalign 0.5
                    yalign 0.5
            else:
                text "输入关键词，翻检洋馆里的记录。" size _empty_fs color "#888":
                    xalign 0.5
                    yalign 0.5
        else:
            viewport:
                id "archive_results_view"
                xsize _view_w
                ysize _view_h
                mousewheel True
                draggable True
                scrollbars "vertical"
                vbox:
                    xfill True
                    spacing _row_gap
                    # 按类别分组显示
                    for cat in ["H", "R", "U"]:
                        $ cat_results = archive_filter_by_category(shown_results, cat)
                        if cat_results:
                            text "%s" % archive_category_label(cat):
                                size _cat_fs
                                bold True
                                color "#6b5335"

                            for item in cat_results[:10]:  # 每类最多显示10条
                                button:
                                    action ShowTransient("archive_detail", cid=item["cid"], _zorder=251)
                                    xfill True
                                    xpadding _row_px
                                    ypadding _row_py
                                    background None
                                    hover_background "#e8e0d0"

                                    vbox:
                                        spacing _row_inner_gap
                                        text "%s" % item["title"]:
                                            size _row_title_fs color "#2a2a2a" xmaximum _row_text_w
                                        text "%s" % item["text"][:80]:
                                            size _row_text_fs color "#666" xmaximum _row_text_w

                            if len(cat_results) > 10:
                                # 🔴 2026-10-30 修（宪法 C3 零分母）：原文「……还有 %d 条结果」
                                #   把**还剩几条检索结果**直接报数 ⇒ 与「还剩 n」同型。
                                #   ⇒ 只说"列表到这儿为止"，⛔ 不给数字、⛔ 不给分母。
                                #   ⚠️ 措辞须与条件一致：`len > 10` 表示**还有更多但没列出**，
                                #      ⛔ 不能写成"再往下就没有了"（那是反义）。
                                text "……（这一页到头了，换个词再找找）" size _end_fs color "#888"

    # 底部按钮
    hbox:
        xalign 0.5
        yalign 0.95
        spacing _footer_gap

        textbutton "关闭":
            action Function(archive_close_library)
            text_color "#cdbfa0"
            text_hover_color "#f3e2bc"
            text_size _footer_fs

        textbutton "返回手帐":
            action Function(archive_close_library)
            text_color "#cdbfa0"
            text_hover_color "#f3e2bc"
            text_size _footer_fs


screen archive_detail(cid):
    modal True
    zorder 110

    key "game_menu" action Hide("archive_detail")
    add Solid("#000000cc")

    $ _s = arl_ui_scale()
    $ _g = max(0.0, min(1.0, (_s - 1.0) / 0.75))
    $ _panel_w = int(700 + 320 * _g)
    $ _panel_min_h = int(500 + 280 * _g)
    $ _panel_pad = int(round(30 + 14 * _g))
    $ _detail_h = int(round(376 + 220 * _g))
    $ _detail_gap = int(round(12 + 4 * _g))
    $ _detail_spacing = int(round(20 + 10 * _g))
    $ _title_fs = arl_fs(28, 21, 40)
    $ _cat_fs = arl_fs(18, 14, 26)
    $ _body_fs = arl_fs(20, 15, 28)
    $ _sub_fs = arl_fs(16, 12, 22)
    $ _link_fs = arl_fs(16, 12, 22)
    $ _note_head_fs = arl_fs(18, 14, 26)
    $ _note_fs = arl_fs(16, 12, 22)
    $ _close_fs = arl_fs(33, 25, 42)
    $ _null_h = int(round(16 + 8 * _g))
    $ _null_h2 = int(round(20 + 8 * _g))
    $ _detail_text_w = _panel_w - 2 * _panel_pad - 30

    frame:
        xalign 0.5
        yalign 0.5
        xsize _panel_w
        yminimum _panel_min_h
        background "#f5f0e6"
        padding (_panel_pad, _panel_pad)

        vbox:
            spacing _detail_gap

            # 正文、旧书和追记可滚动；关闭按钮不随内容滚动。
            viewport:
                id "archive_detail_body"
                xfill True
                ysize _detail_h
                mousewheel True
                draggable True
                scrollbars "vertical"

                vbox:
                    xfill True
                    spacing _detail_spacing
                    $ detail = store.clue_meta.get(cid, {}) if has(cid) else {}
                    # 标题
                    # 2026-10-07：原用内联 [color=#..]..[/color] 标签——本工程 substitute
                    #   对 [..] 求 Python 表达式，color=#.. 非法 → SyntaxError 崩屏。
                    #   改用 color 属性（与全工程一致）。
                    text "%s" % (detail.get("title", "没有这样的记录。")):
                        size _title_fs
                        bold True
                        color "#6b5335"
                        xmaximum _detail_text_w

                    # 分类标签
                    text "%s" % archive_category_label(detail.get("category", "")):
                        size _cat_fs
                        italic True
                        color "#8b7355"

                    # 正文
                    text "%s" % (detail.get("text", "")):
                        size _body_fs
                        line_leading 1.5
                        color "#333"
                        xmaximum _detail_text_w

                    # 相关旧书：正文提到哪部奎因作品，底部冒一个可点链接（链式互链）
                    $ _body_text = detail.get("text", "")
                    $ _quinn_layer = getattr(persistent, "max_layer_ever", 0)
                    $ _linked = [_w for _w in QUINN_WORKS if _quinn_layer >= _w["reveal_layer"] and _w["title"] in _body_text]
                    if _linked:
                        null height _null_h
                        text "── 提到的旧书 ──":
                            size _sub_fs bold True color "#6b5335"
                        for _w in _linked:
                            textbutton "翻开《%s》" % _w["title"]:
                                text_color "#b8924a" text_size _link_fs
                                action ShowTransient("quinn_works_screen", focus_id=_w["id"], _zorder=252)

                    # 批注（追记）
                    if detail and visible_annotations(cid):
                        null height _null_h2
                        text "── 追记 ──":
                            size _note_head_fs bold True color "#6b5335"
                        for note in visible_annotations(cid):
                            text "· %s" % note:
                                size _note_fs
                                line_leading 1.4
                                color "#555"
                                xmaximum _detail_text_w

            # 关闭按钮
            hbox:
                xalign 1.0
                textbutton "关闭":
                    action Hide("archive_detail")
                    text_color "#6b5335"
                    text_size _close_fs


# ============================================================================
# 搜索动作（回调函数）
# ============================================================================
init python:
    # 2026-10-07 真机审计：archive_category_label 被两处屏引用却从未定义
    #   （NameError，点开档案详情即崩）。类别码口径与手帐页签一致：
    #   H=案件线索 / R=推理钥匙 / U=未解之物。
    def archive_category_label(cat):
        return {
            "H": "案件线索",
            "R": "推理钥匙",
            "U": "未解之物",
        }.get(cat, str(cat))

    def archive_do_search():
        """执行搜索（由输入框回调触发）。"""
        query = (getattr(store, "archive_search_input", "") or "").strip()
        if not query:
            # 空/纯空白检索不算“已检索”：保留初始提示，也不写入检索历史。
            store.archive_has_searched = False
            store.archive_search_results = []
            return
        store.archive_has_searched = True
        archive_log_search(query)
        store.archive_search_results = archive_search(query)
