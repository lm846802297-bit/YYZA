# ============================================================================
# data/ending_replay.rpy —— 结局视角回放数据表（P2 真相回放 · 方案 B）
# ----------------------------------------------------------------------------
# ★ 目的：通关后解锁「证据回放」——读 clue_order 顺序逐条复盘，每条线索
#   下方追一行「结局视角批注」，承载麻耶崩坏系「翻回去重读发现伏笔全是
#   误导」的回顾性震撼。信息没变，读法变了。
# ★ 三条结局线（首期）：
#     layer=1  E1 演出说  ——线索从「证据」重读为「道具」
#     layer=3  E3 比拟杀人——线索从「证据」重读为「参照」
#     layer=7  E7 执笔者  ——线索从「证据」重读为「文本」
# ★ 纪律（C.3b 追记）：
#     · 只写「追问 / 重读动作」，不点破结论；
#     · 不破坏 U11 公平性区（不提前泄漏 E7 信息给 E1/E3 玩家）；
#     · 每条批注独立于 CLUE_ANNOTATIONS（后者是 max_layer_ever 阈值追记，
#       本表是结局线视角追记，两者互补不重叠）。
# ★ 结构：
#     ENDING_REPLAY_FILTERS     ——按 layer 定义过滤规则（mode/include/exclude）
#     ENDING_REPLAY_ANNOTATIONS ——按 (layer, cid) 定义批注文本
# ★ init offset = -8：紧跟 clues.rpy (-9) 之后。
# ============================================================================
init offset = -8


## ---- 过滤规则（按 layer）----
# mode: "all"  ——全部线索可见（默认）
#        "subset" ——仅 include_ids 可见
#        "none"   ——无回放（该结局线不开放回放入口）
# label: 结局线名称（UI 显示用）
define ENDING_REPLAY_FILTERS = {
    1: dict(mode="all", label="演出说"),
    3: dict(mode="all", label="比拟杀人"),
    4: dict(mode="all", label="礼拜堂"),
    7: dict(mode="all", label="主谋"),
}


## ---- 结局视角批注（按 (layer, cid)）----
# 每条批注是一句话，以「——」开头（与 CLUE_ANNOTATIONS 口径一致）。
# ⛔ C.3b：只写追问 / 重读动作，不点破结论。
# ⛔ 不破坏 U11 公平性区：E1/E3 批注不得提前泄漏 E7 信息。

define ENDING_REPLAY_ANNOTATIONS = {
    # ========================================================================
    # E1 演出说（layer=1）——线索从「证据」重读为「道具」
    # 玩家已知：凶手把现场当「戏」来演。那些看似随机的布置，其实是「摆」的。
    # ========================================================================
    (1, "H01"): "——原来那具无头尸，是被摆好的。",
    (1, "H02"): "——原来那颗头，是被放进门里的。",
    (1, "H05"): "——原来活体斩首，不是为了杀人，是为了让伤口不会愈合。",
    (1, "H10"): "——原来那具棺中的尸，是被放进去的道具。",
    (1, "R06"): "——墙上对得上的九件物象，像是照着书准备的道具。",
    (1, "R07"): "——原来那座舞台，是提前搭好的。",

    # ========================================================================
    # E3 比拟杀人（layer=3）——线索从「证据」重读为「参照」
    # 这一解答把已对上的现场读作对「国名系列」的仿照。那些看似孤立的现场，
    # 其实是某本书、某张唱片、某个历史案件的「第二现场」。
    # ========================================================================
    (3, "H05"): "——原来活体斩首，是某本书里的写法。",
    (3, "H10"): "——原来那具棺中的尸，是某本书里的画面。",
    (3, "H12"): "——原来那颗摆在唱片上的头，是某张唱片里的画面。",
    (3, "H15"): "——木更津把断头台当成最后一页。可墙上没有第十件物象。",
    (3, "R06"): "——九件物象对上了九部书。第十部是木更津的解释，还没有在墙上找到对应。",
    (3, "R07"): "——原来那座舞台，是每一页的「第二现场」。",

    # ========================================================================
    # E7 执笔者（layer=7）——线索从「证据」重读为「文本」
    # 玩家已知：香月是执笔者。那些看似客观的证据，其实是「被写下来」的。
    # ⚠ 纪律：不直接点破「香月＝凶手」，只写「被写下」的动作。
    # ========================================================================
    (7, "R11"): "——「她」从来没有被验证过。那么，是谁写下这个「她」的？",
    (7, "R12"): "——我从一开始就知道。可「知道」这件事，是我想出来的，还是被写进去的？",
    (7, "R13"): "——最后那四个字，是谁写下的？还是说，那四个字一直在等被写下？",
    (7, "R15"): "——为什么偏偏是我读得懂这些书名？还是说，这些书名本来就是在等我读？",
    (7, "R16"): "——他死了。而我还在这里。那么，「还在」这件事，算不算一种活着？",
    (7, "H27"): "——那行被涂掉的字，已经读不出来了。可是，是谁涂的？",
}


## ---- 检查者模式：被「检查过」的线索集合（P3-E · 周目二印记）----
## 概念：一周目手帐＝「底稿」，通关后二周目＝「检查稿」。
##   有结局回放批注的线索＝被「重新审视」过的线索，二周目起在手帐标题旁
##   显示「◆」印记（暗金色），提示玩家「这条已经检查过了」。
## ⛔ 纪律：纯显示层标记，不含信息；不修改 clue_order/collected/timeline_marks。
##   印记仅在 check_week2_unlocked() 为 True 时显示（persistent 门控，跨存档）。
define CHECKER_MARKS = {
    # E1 演出说（线索重读为「道具」）
    "H01", "H02", "H05", "H10", "R06", "R07",
    # E3 比拟杀人（线索重读为「参照」）——H05/R06/R07 已去重
    "H12", "H15",
    # E7 执笔者（线索重读为「文本」）
    "R11", "R12", "R13", "R15", "R16", "H27",
}


## ---- 回放可用判定（供 UI 门控）----
init python:
    def replay_available(layer=None):
        """当前结局层有效，或已存在正式结局时，回放入口可用。"""
        return replay_layer(layer) is not None

    def checker_mark(cid):
        """P3-E 检查者模式：该线索是否在二周目+显示「◆」检查印记。

        条件（全部满足才返回 True）：
          · cid 在 CHECKER_MARKS 集合内
          · check_week2_unlocked() 为 True（persistent.week_ever_reached >= 2）
        ⛔ 纯判定，无副作用；不修改任何数据层。
        """
        if cid not in CHECKER_MARKS:
            return False
        try:
            return check_week2_unlocked()
        except Exception:
            return False

    def _formal_layer(value):
        """合法层号（1–7）；非法返回 None。

        B07（2026-12-14）：口径统一到 `systems/week.rpy::_week_int_or_none`——
        周目恢复与正式结局必须用同一份合法性判断，否则 `4.9`／`"+5"` 会被周目算成
        4／5 层，而陈列馆与回放算成「无」，两边显示不一致。
        """
        return _week_int_or_none(value)

    def achieved_ending_layers():
        """供标题、陈列馆和成就共用。旧记录的数字字符串也只算一次。"""
        _raw = getattr(persistent, "achieved_endings", None) or ()
        return {_lv for _lv in map(_formal_layer, _raw) if _lv is not None}

    def ending_slot_name(layer):
        """结局层 → 自动命名存档槽（`record_ending` 的写入名，读档页同名读取）。"""
        return "ending-E{}".format(int(layer))

    def select_resumable_ending(achieved, slot_available):
        """读档页「回到结局」按钮的唯一选槽口径（F04·2026-12-14）。

        规则（⛔ 未经主人裁定**不**改成按时间排序——交接文档 F04 原注）：
          1. 仍按层号 **7→1 取最高**；
          2. 但该层必须同时「已达成」且「命名槽可读」，否则继续向下找——
             旧版只看 achieved 就把槽名写死，最高层槽被坏档/覆盖/缺失时
             按钮指向一个读不了的槽，且旁边的分支标记还停在别的层；
          3. 选槽与「这是哪一层的分支标记」共用本函数返回的 layer，
             UI 不得再用 `if 4 in achieved` 另判（否则按钮进 E7、标记却是 E4）。

        `slot_available(slot)` 由调用方传入（真机＝`named_resume_slot_available`），
        便于脱离 Ren'Py 存档系统做纯函数回归。

        Returns: (layer, slot)；无可回结局时 (None, None)。
        """
        for _lv in range(7, 0, -1):
            if _lv not in (achieved or ()):
                continue
            _slot = ending_slot_name(_lv)
            try:
                if slot_available(_slot):
                    return _lv, _slot
            except Exception:
                continue
        return None, None

    def replay_layer_from(ending_history, layer=None):
        """从结局记录列表解析回放层；允许调用方传入运行态记录。"""
        explicit_layer = _formal_layer(layer)
        if explicit_layer is not None:
            return explicit_layer
        for value in reversed(ending_history or []):
            recorded_layer = _formal_layer(value)
            if recorded_layer is not None:
                return recorded_layer
        return None

    def replay_layer(layer=None):
        """返回指定回放结局层；未指定有效层时取最近达成的正式结局。"""
        return replay_layer_from(
            getattr(persistent, "achieved_endings", None) or [], layer)

    def replay_annotation(cid, layer=None):
        """取指定结局线（默认最近达成）下 cid 的批注文本。"""
        layer = replay_layer(layer)
        if layer is None:
            return None
        return ENDING_REPLAY_ANNOTATIONS.get((layer, cid))

    def replay_filter(layer):
        """取 layer 的过滤规则（无则返回 mode=all 默认）。"""
        return ENDING_REPLAY_FILTERS.get(layer, dict(mode="all", label="未知结局"))

    def replay_clue_ids(layer=None):
        """按过滤规则返回回放可见的 cid 列表（保持 clue_order 顺序）。"""
        if layer is None:
            layer = replay_layer()
        if layer is None:
            return []
        flt = replay_filter(layer)
        mode = flt.get("mode", "all")
        if mode == "none":
            return []
        # 旧档的显示顺序可能比实际收集进度多一项；保留顺序，但以持有状态为准。
        ids = [cid for cid in store.clue_order if has(cid)]
        if mode == "subset":
            include = set(flt.get("include_ids", []))
            return [cid for cid in ids if cid in include]
        return ids
