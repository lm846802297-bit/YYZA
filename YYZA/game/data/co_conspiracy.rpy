# ============================================================================
# data/co_conspiracy.rpy —— 文件 11.3 解答潜力矩阵（上三角）游戏内运行时数据层
# ----------------------------------------------------------------------------
# ★ 定位：真相圣经 §5.1 文件 11 · 11.3「上三角：解答潜力矩阵」的运行时接口。
#   按 §6.9.2.1 一等矩阵接入契约落地：
#     · 稀疏化：键 (a, b)（上三角 a<b；对角线 a==b），值 {type, ref, status,
#               label, evidence, note}；只存 ✅/● 已入库格，❌/○ 不存
#     · 揭示节奏：玩家揭示对应 P 卡 / 达成对应 L 层 → 该格解锁；未揭示显示「?」
#     · 证据 token：evidence 行号+Flag+解编号混排，与文件 25 一致
#     · AI 注入：co_conspiracy_kg_context 仅注入已揭示格，未揭示不泄露主体/类型
# ★ 对称性：上三角对称（(a,b)==(b,a)），本表只存 a<=b 半边。
# ★ 与 11.3 文档关系：○（可开发）/✗（不成立）格不入本表——它们不是"已入库解"，
#   玩家 UI 里对应格渲染为「?」（未揭示），不显示 ○/✗ 标记（避免泄露设计意图）。
# ============================================================================
init -1 python:

    # 角色 ID → 显示名（与 attribution_dlc.rpy / presence_matrix.rpy 同源）
    COCONSPIRACY_NAMES = {
        1: "香月", 2: "木更津", 3: "麦卡托", 4: "多侍摩", 5: "御诸",
        6: "夕颜", 7: "雾绘", 8: "日纱位", 9: "椎月", 10: "欣子",
        11: "菅彦", 12: "宫古",
    }

    # 11.3 上三角「已入库解」稀疏表（生成器 gen_co_conspiracy.py 维护，勿手改）
    COCONSPIRACY_EDGES = {
        (1, 1): {"type": "独", "ref": "L5", "status": "ok", "label": "香月（独·主谋）", "evidence": ["L5", "R08", "R14"], "note": "主线最强"},
        (1, 3): {"type": "证", "ref": "P1/Q6", "status": "ok", "label": "香月×麦卡托（互为 alibi）", "evidence": ["R16", "R14"], "note": "P1 双胞胎共谋"},
        (1, 4): {"type": "接", "ref": "Q3", "status": "ok", "label": "香月×多侍摩（接力）", "evidence": ["R22"], "note": "死后布置→执行"},
        (1, 6): {"type": "=", "ref": "P2", "status": "ok", "label": "香月×夕颜（平等共谋）", "evidence": ["H31", "R19", "R20"], "note": "P2 夕颜共谋"},
        (1, 7): {"type": "M", "ref": "Q4", "status": "ok", "label": "香月×雾绘（主谋+执行）", "evidence": ["11.2"], "note": "Q4 完美替罪羊"},
        (2, 2): {"type": "独", "ref": "L2", "status": "ok", "label": "木更津（独·状况构筑）", "evidence": ["L2"], "note": "主线（已被 L3 推翻）"},
        (2, 11): {"type": "=", "ref": "Q1", "status": "ok", "label": "木更津×菅彦（共犯）", "evidence": ["L2"], "note": "Q1 L2 明指共犯"},
        (4, 4): {"type": "独", "ref": "P4", "status": "ok", "label": "多侍摩（设计者）", "evidence": ["R22", "H32"], "note": "支线＋L5 前件"},
        (4, 5): {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×御诸（接力）", "evidence": ["R22"], "note": "○接（死者设计）"},
        (4, 6): {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×夕颜（接力）", "evidence": ["R22"], "note": "○接（死者设计）"},
        (4, 7): {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×雾绘（接力）", "evidence": ["R22"], "note": "○接（死者设计）"},
        (4, 9): {"type": "使", "ref": "Q11", "status": "ok", "label": "多侍摩×椎月（指使）", "evidence": ["Q11", "D-20"], "note": "砒霜；主线取 Q11；Q10 已作废"},
        (4, 10): {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×欣子（接力）", "evidence": ["R22"], "note": "○接（死者设计）"},
        (4, 11): {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×菅彦（接力）", "evidence": ["R22"], "note": "○接（死者设计）"},
        (4, 12): {"type": "接", "ref": "", "status": "ok", "label": "多侍摩×宫古（接力）", "evidence": ["R22"], "note": "○接（死者设计）"},
        (5, 6): {"type": "=", "ref": "Q7", "status": "ok", "label": "御诸×夕颜（共谋）", "evidence": ["Q7"], "note": "Q7（御诸三年前死→仅前史接力）"},
        (6, 6): {"type": "独", "ref": "Q9", "status": "ok", "label": "夕颜（独·彩蛋）", "evidence": ["R18", "R20", "H31"], "note": "二周目隐藏"},
        (7, 7): {"type": "独", "ref": "L3", "status": "ok", "label": "雾绘（独·比拟杀人）", "evidence": ["L3"], "note": "主线（已被推翻）"},
    }

    # ── 查询接口 ──────────────────────────────────────────────

    def co_conspiracy_ids():
        """返回 12 人角色 ID 列表。"""
        return sorted(COCONSPIRACY_NAMES)

    def co_conspiracy_cell(a, b):
        """返回上三角单格（a,b 自动归一化为 a<=b）；不存在返回 None。"""
        try:
            a, b = int(a), int(b)
        except (TypeError, ValueError):
            return None
        key = (a, b) if a <= b else (b, a)
        cell = COCONSPIRACY_EDGES.get(key)
        return dict(cell) if cell else None

    def co_conspiracy_edges_for_card(ref):
        """按解编号（L5/P1/Q4…）反查对应共犯格；供 P 卡触发门控共用。"""
        if not ref:
            return []
        out = []
        for (a, b), c in COCONSPIRACY_EDGES.items():
            if c.get("ref") and ref in c["ref"].split("/"):
                out.append(dict(c, subject=a, target=b))
        return out

    def co_conspiracy_edge_unlocked(key, e, layer):
        """该格需 current_layer 达到几层才对玩家可见（2026-10-07 补真渐进）。

        依据真相圣经 C.7：L5「香月（执笔者）」是终盘核心反转——
          · 凡涉及香月(id=1)的共犯关系，以及 L5 / Q9 单人解 → layer>=5 才亮；
          · P4 多侍摩(设计者) → layer>=4；
          · L2/L3 一周目伪解、纯接力格(ref=""，死者布置，第4天开棺后) → layer>=1。
        与 co_conspiracy_kg_context 的层口径对齐，并补齐它漏掉的香月共犯格
        （旧屏 default _visible 直接=全量，开局即泄 L5/Q9）。
        """
        a, b = key
        ref = e.get("ref", "") or ""
        if 1 in (a, b):
            need = 5
        elif a == b:
            if "L5" in ref or "Q9" in ref:
                need = 5
            elif "P4" in ref:
                need = 4
            else:
                need = 1
        elif "P4" in ref:
            need = 4
        else:
            need = 1   # 纯接力 ref="" / 其余一周目次要点
        return layer >= need

    def co_conspiracy_has_visible_edge(layer=None):
        """手帐入口是否至少有一个当前层可见的关系格。"""
        if layer is None:
            try:
                layer = current_layer()
            except Exception:
                layer = 0
        return any(
            co_conspiracy_edge_unlocked(key, edge, layer)
            for key, edge in COCONSPIRACY_EDGES.items()
        )

    def co_conspiracy_progress_summary(layer=None):
        """共犯潜力矩阵渐进解锁统计；按当前层过滤，未揭示格不泄露。"""
        if layer is None:
            try:
                layer = current_layer()
            except Exception:
                layer = 0
        visible = [(k, e) for k, e in COCONSPIRACY_EDGES.items()
                   if co_conspiracy_edge_unlocked(k, e, layer)]
        return {
            "unlocked": len(visible),
            "total": len(COCONSPIRACY_EDGES),
            "layers": sorted({
                5 if (1 in k or "L5" in (e.get("ref", "") or "") or "Q9" in (e.get("ref", "") or ""))
                else (4 if "P4" in (e.get("ref", "") or "") else 1)
                for k, e in visible
            }),
        }

    def co_conspiracy_player_label(label):
        """把数据里的缩写/英文换成玩家面可读词。"""
        _s = str(label or "")
        _s = _s.replace("alibi", "不在场证明")
        _s = _s.replace("（独·", "（单独·")
        _s = _s.replace("主谋+执行", "主谋与执行")
        _s = _s.replace("日纱位", "日纱")
        return _s

    def co_conspiracy_guess_feedback(subject, target, layer=None):
        """玩家点击格子的反馈：区分方向镜像、未揭示格、已揭示格。

        未揭示格（含数据里存在但当前层还不能亮的格）与本表没有的格给同一句
        中性反馈，不泄露对象、类型或该关系是否存在（QA266）。"""
        try:
            a, b = int(subject), int(target)
        except (TypeError, ValueError):
            return {"ok": False, "kind": "invalid", "text": "这不是有效的角色组合。"}
        key = (a, b) if a <= b else (b, a)
        cell = COCONSPIRACY_EDGES.get(key)
        if layer is None:
            try:
                layer = current_layer()
            except Exception:
                layer = 0
        if cell is None or not co_conspiracy_edge_unlocked(key, cell, layer):
            return {"ok": False, "kind": "unknown", "text": "这两个人之间，眼下还看不清。"}
        if a == b:
            return {"ok": True, "kind": "solo", "text": co_conspiracy_player_label(cell["label"])}
        if subject > target:
            return {"ok": True, "kind": "mirror", "text": "反过来看，是同一种关系。"}
        return {"ok": True, "kind": "confirmed", "text": co_conspiracy_player_label(cell["label"])}

    def co_conspiracy_evidence_message(token):
        """证据 token 的安全反馈；不虚构剧情跳转。"""
        return "这条证据，眼下还没有能翻到的地方。"

    def co_conspiracy_kg_context(player_text, current_layer=0):
        """AI 知识查询：玩家问"X 和 Y 能不能搭伙/共犯"时注入。
        揭示节奏：只注入 current_layer 已达成 或 纯接力格（死者设计，随案自动）；
        未揭示格不泄露主体/类型（返回中性提示）。"""
        if not player_text or not any(k in player_text for k in
                                      ("搭伙", "共犯", "共谋", "合作", "联手", "不在场证明")):
            return ""
        rows = []
        for (a, b), c in COCONSPIRACY_EDGES.items():
            ref = c.get("ref", "")
            if not matrix_cast_is_revealed(a) or not matrix_cast_is_revealed(b):
                continue
            # 揭示节奏：
            #  · 有 ref（已入库解 L2/L3/L5/P1/P2/P4/Q1/Q4/Q7/Q9）→ 需 current_layer 达到
            #    该解所属层（近似：ref 含 L2/L3 → 层1+；L5 → 层5；P4 → 层4；Q9 → 二周目）
            #  · 纯接力格（ref=""，多侍摩○接）→ 随第 4 天开棺自动（current_layer>=1 即可见）
            layer_need = 0
            if "L5" in ref:
                layer_need = 5
            elif "L2" in ref or "L3" in ref:
                layer_need = 1
            elif "P4" in ref:
                layer_need = 4
            elif ref and "Q9" in ref:
                layer_need = 5
            if ref and current_layer < layer_need:
                continue
            if not ref and current_layer < 1:
                continue
            name_a = matrix_cast_name(a)
            name_b = matrix_cast_name(b)
            _type_text = {
                "独": "单独行动", "证": "互为不在场证明", "接": "接力", "使": "指使",
                "=": "平等共谋", "M": "主谋与执行", "替": "顶替", "扮": "冒充", "轮": "轮演",
            }.get(c.get("type", ""), "关系")
            label = "%s × %s（%s）" % (name_a, name_b, _type_text)
            rows.append(label + "，有材料可以对照")
        if not rows:
            if current_layer < 1:
                return "【旧手记·共犯】目前还没有足够线索来确认共犯关系，继续收集。"
            return ""
        return "【旧手记·共犯】" + "；".join(rows)
