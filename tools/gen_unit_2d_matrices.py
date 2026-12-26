#!/usr/bin/env python3
"""gen_unit_2d_matrices.py -- 从真相圣经 22.3 解析 7 张矩阵，生成 data/unit_2d_matrices.rpy"""
import re, sys, os
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径

if sys.path and os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb_io  # 行尾自适应的安全写盘（判据 35we）

MD = os.path.join("脚本", "真相圣经", "有翼之暗_真相圣经_开发版.md")
OUT = os.path.join("YYZA", "game", "data", "unit_2d_matrices.rpy")

NAMES = {0:"香月",1:"木更津",2:"麦卡托",3:"多侍摩",4:"御诸",5:"夕颜",6:"雾绘",7:"日纱位",8:"椎月",9:"欣子",10:"菅彦",11:"宫古"}
# 类型码 → (短名, 中文)
TYPE_MAP = {
    "接": ("接", "接力"),
    "证": ("证", "互为不在场证明"),
    "M":  ("M", "主谋与执行"),
    "替": ("替", "替罪"),
    "＝": ("＝", "平等共谋"),
    "使": ("使", "指使"),
    "扮": ("扮", "身份扮演"),
}

def parse_cell(raw):
    """解析单元格内容 → (type_code, status)"""
    s = raw.strip()
    if not s or s == "—" or s == "❌":
        return None
    if s == "●":
        return ("designer", "designer")
    # 清理 HTML 标签和注释
    s = re.sub(r'<br[^>]*>', '', s)
    s = re.sub(r'\*+', '', s)  # 去掉 markdown 粗体
    s = s.strip()
    # 分离类型码和状态
    status = None
    if "✅" in s:
        status = "ok"
    elif "⚠" in s:
        status = "warn"
    else:
        status = "no"
    # 提取类型码（第一个中文字符或特殊符号）
    type_code = ""
    for ch in s:
        if ch in "接证M替＝使扮":
            type_code = ch
            break
        elif ch == "●":
            type_code = "designer"
            break
    if not type_code:
        # 纯 ✅ 或 ⚠ 无类型码（对角线）
        if "✅" in s and not any(c in s for c in "接证M替＝使扮"):
            type_code = "独"
        elif "⚠" in s and not any(c in s for c in "接证M替＝使扮"):
            type_code = "独"
        else:
            return None
    return (type_code, status)

def main():
    with open(MD, "r", encoding="utf-8") as f:
        lines = f.readlines()
    
    # 找 22.3 的 7 张矩阵
    unit_headers = []
    for i, line in enumerate(lines):
        m = re.match(r'^### 22\.3-U-(\d)\s', line)
        if m:
            unit_headers.append((i, int(m.group(1))))
    
    print(f"Found {len(unit_headers)} matrices")
    
    all_cells = []
    for line_idx, unit in unit_headers:
        # 找表格起始
        table_start = None
        for j in range(line_idx, min(line_idx+20, len(lines))):
            if '| ↓A＼B→' in lines[j]:
                table_start = j
                break
        if table_start is None:
            print(f"  U-{unit}: table not found")
            continue
        
        # 读 12 行数据（跳过表头和分隔行）
        data_start = table_start + 2
        for row_i in range(12):
            abs_i = data_start + row_i
            if abs_i >= len(lines):
                break
            row_line = lines[abs_i].strip()
            if not row_line.startswith('|'):
                continue
            cells = [c.strip() for c in row_line.split('|')[1:-1]]  # 去掉首尾空
            if len(cells) < 12:
                continue
            # cells[0] 是行标签（如 "**1香月**"），cells[1:] 是 12 列
            col_data = cells[1:]
            for col_i in range(12):
                if col_i < row_i:
                    continue  # 只存上三角
                raw = col_data[col_i] if col_i < len(col_data) else ""
                parsed = parse_cell(raw)
                if parsed:
                    tc, status = parsed
                    a, b = row_i, col_i
                    # 生成标签
                    if a == b:
                        label = f"{NAMES[a]}（单人）"
                    else:
                        type_label = TYPE_MAP.get(tc, (tc, tc))[1]
                        label = f"{NAMES[a]}×{NAMES[b]}（{type_label}）"
                    all_cells.append({
                        "unit": unit,
                        "a": a, "b": b,
                        "type": tc,
                        "status": status,
                        "label": label,
                    })
    
    print(f"Total cells: {len(all_cells)}")
    
    # 按 unit 分组统计
    for u in range(1, 8):
        u_cells = [c for c in all_cells if c["unit"] == u]
        ok = sum(1 for c in u_cells if c["status"] == "ok")
        warn = sum(1 for c in u_cells if c["status"] == "warn")
        print(f"  U-{u}: {len(u_cells)} cells (ok={ok} / warn={warn})")
    
    # 生成 .rpy
    out_lines = []
    out_lines.append("# ============================================================================")
    out_lines.append("# data/unit_2d_matrices.rpy —— 文件 22.3 逐单元二维矩阵（7 张）游戏内运行时数据层")
    out_lines.append("# ----------------------------------------------------------------------------")
    out_lines.append("# ★ 定位：真相圣经 §6.3 文件 22 · 22.3「逐单元二维矩阵」的运行时接口。")
    out_lines.append("#   按 §6.9.2.2 一等矩阵接入契约落地：")
    out_lines.append("#     · 稀疏化：键 (unit, a, b)（上三角 a<=b），值 {type, status, label}")
    out_lines.append("#     · 揭示节奏：玩家推进到 U-N → 解锁该单元整张表")
    out_lines.append("#     · 与 22.2 在场者表的分工：22.2 是单人×日历日，本表是双人共犯×单元")
    out_lines.append("# ★ 数据源：tools/gen_unit_2d_matrices.py 从真相圣经 22.3 生成（勿手改常量区）")
    out_lines.append("# ★ 2026-09-29 更新：椎月 54 格已改 ❌（D-23 理由延伸，R-2 不适用）")
    out_lines.append("# ============================================================================")
    out_lines.append("")
    out_lines.append("init -1 python:")
    out_lines.append("")
    out_lines.append("    # 角色 ID → 显示名（与 presence_matrix.rpy 同源）")
    out_lines.append("    UNIT2D_NAMES = {")
    for k in sorted(NAMES):
        out_lines.append(f"        {k}: \"{NAMES[k]}\",")
    out_lines.append("    }")
    out_lines.append("")
    out_lines.append("    # 类型码 → 中文名")
    out_lines.append("    UNIT2D_TYPE_NAMES = {")
    for tc, (short, full) in sorted(TYPE_MAP.items()):
        out_lines.append(f"        \"{tc}\": \"{full}\",")
    out_lines.append("        \"独\": \"单人\",")
    out_lines.append("        \"designer\": \"单人\",")
    out_lines.append("    }")
    out_lines.append("")
    out_lines.append("    # 状态码 → 中文（玩家面：⛔ 不显示 ok/warn/no 原码）")
    out_lines.append("    UNIT2D_STATUS_NAMES = {")
    out_lines.append("        \"ok\": \"合得上\", \"warn\": \"有点勉强\",")
    out_lines.append("        \"no\": \"凑不到一块\", \"designer\": \"—\",")
    out_lines.append("    }")
    out_lines.append("")
    out_lines.append("    # 单元名（⛔ 不带 U-N 内部编号）")
    out_lines.append("    UNIT2D_UNIT_NAMES = {")
    out_lines.append("        1: \"伊都·有马\", 2: \"畝傍\",")
    out_lines.append("        3: \"静马\", 4: \"多侍摩开棺\",")
    out_lines.append("        5: \"双子\", 6: \"日纱与椎月\",")
    out_lines.append("        7: \"麦卡托·菅彦·雾绘\",")
    out_lines.append("    }")
    out_lines.append("")
    out_lines.append("    # 22.3 逐单元二维矩阵（生成器 gen_unit_2d_matrices.py 维护，勿手改）")
    out_lines.append("    UNIT2D_CELLS = {")
    
    for cell in all_cells:
        key = f"({cell['unit']}, {cell['a']}, {cell['b']})"
        tc = cell['type']
        status = cell['status']
        label = cell['label']
        out_lines.append(f"        {key}: {{\"type\": \"{tc}\", \"status\": \"{status}\", \"label\": \"{label}\"}},")
    
    out_lines.append("    }")
    out_lines.append("")
    out_lines.append("    # ── 查询接口 ──────────────────────────────────────────────")
    out_lines.append("")
    out_lines.append("    def unit2d_units():")
    out_lines.append("        \"\"\"返回 7 个单元号列表。\"\"\"")
    # 🔴 键是 (unit, a, b) 三元组，值里没有 'unit' 键 ⇒ 必须从键取首元（判据 35wg）
    out_lines.append("        return sorted({k[0] for k in UNIT2D_CELLS.keys()})")
    out_lines.append("")
    out_lines.append("    def unit2d_names():")
    out_lines.append("        \"\"\"返回 12 人角色名。\"\"\"")
    out_lines.append("        return dict(UNIT2D_NAMES)")
    out_lines.append("")
    out_lines.append("    def unit2d_cell(unit, a, b):")
    out_lines.append("        \"\"\"返回单格（a,b 自动归一化为 a<=b）；不存在返回 None。\"\"\"")
    out_lines.append("        try:")
    out_lines.append("            unit, a, b = int(unit), int(a), int(b)")
    out_lines.append("        except (TypeError, ValueError):")
    out_lines.append("            return None")
    out_lines.append("        key = (unit, a, b) if a <= b else (unit, b, a)")
    out_lines.append("        cell = UNIT2D_CELLS.get(key)")
    out_lines.append("        return dict(cell) if cell else None")
    out_lines.append("")
    out_lines.append("    def unit2d_cells_for_unit(unit):")
    out_lines.append("        \"\"\"返回指定单元的全部格子。\"\"\"")
    out_lines.append("        try:")
    out_lines.append("            unit = int(unit)")
    out_lines.append("        except (TypeError, ValueError):")
    out_lines.append("            return []")
    out_lines.append("        out = []")
    out_lines.append("        for (u, a, b), c in UNIT2D_CELLS.items():")
    out_lines.append("            if u == unit:")
    out_lines.append("                out.append(dict(c, unit=u, a=a, b=b))")
    out_lines.append("        return out")
    out_lines.append("")
    out_lines.append("    def unit2d_counts(unit):")
    out_lines.append("        \"\"\"返回指定单元的 ✅/⚠ 计数。\"\"\"")
    out_lines.append("        cells = unit2d_cells_for_unit(unit)")
    out_lines.append("        ok = sum(1 for c in cells if c.get(\"status\") == \"ok\")")
    out_lines.append("        warn = sum(1 for c in cells if c.get(\"status\") == \"warn\")")
    out_lines.append("        return {\"ok\": ok, \"warn\": warn, \"total\": len(cells)}")
    out_lines.append("")
    out_lines.append("    def unit2d_solo(unit):")
    out_lines.append("        \"\"\"返回指定单元的对角线（单人）格。\"\"\"")
    out_lines.append("        return [c for c in unit2d_cells_for_unit(unit) if c.get(\"a\") == c.get(\"b\")]")
    out_lines.append("")
    out_lines.append("    def unit2d_pairs(unit):")
    out_lines.append("        \"\"\"返回指定单元的上三角（双人共犯）格。\"\"\"")
    out_lines.append("        return [c for c in unit2d_cells_for_unit(unit) if c.get(\"a\") != c.get(\"b\")]")
    out_lines.append("")
    out_lines.append("    def unit2d_d6_identity_known():")
    out_lines.append("        beats = getattr(store, \"notebook_timeline_beats\", ()) or ()")
    out_lines.append("        return \"d6_identity_revealed\" in beats or has(\"H60\")")
    out_lines.append("")
    out_lines.append("    def unit2d_visible_units():")
    out_lines.append("        \"\"\"剧情已揭示、且通过后续身份/证据门的单元集合。\"\"\"")
    out_lines.append("        revealed = getattr(store, \"revealed_units\", []) or []")
    out_lines.append("        visible = set()")
    out_lines.append("        for unit in revealed:")
    out_lines.append("            try:")
    out_lines.append("                visible.add(int(unit))")
    out_lines.append("            except (TypeError, ValueError):")
    out_lines.append("                continue")
    out_lines.append("        if not has(\"H10\"):")
    out_lines.append("            visible.discard(4)")
    out_lines.append("        if not unit2d_d6_identity_known():")
    out_lines.append("            visible.discard(6)")
    out_lines.append("        return visible")
    out_lines.append("")
    out_lines.append("    def unit2d_kg_context(player_text, revealed_units=()):")
    out_lines.append("        \"\"\"AI 知识查询：玩家问\"X 和 Y 在 U-N 能不能共犯\"时注入。")
    out_lines.append("        revealed_units＝玩家已揭示的单元集合；")
    out_lines.append("        只注入 revealed 单元对应的格，未揭示的不泄露。\"\"\"")
    out_lines.append("        if not player_text or not any(k in player_text for k in")
    out_lines.append("          (\"共犯\", \"搭伙\", \"共谋\", \"联手\", \"同谋\", \"一起\", \"合作\")):")
    out_lines.append("            return \"\"")
    out_lines.append("        revealed = set(int(u) for u in (revealed_units or ()))")
    out_lines.append("        if 6 in revealed and not unit2d_d6_identity_known():")
    out_lines.append("            revealed.discard(6)")
    out_lines.append("        rows = []")
    out_lines.append("        for (u, a, b), c in UNIT2D_CELLS.items():")
    out_lines.append("            if u not in revealed:")
    out_lines.append("                continue")
    out_lines.append("            if not matrix_cast_is_revealed(a + 1) or not matrix_cast_is_revealed(b + 1):")
    out_lines.append("                continue")
    out_lines.append("            name_a = matrix_cast_name(a + 1)")
    out_lines.append("            name_b = matrix_cast_name(b + 1)")
    out_lines.append("            type_name = UNIT2D_TYPE_NAMES.get(c.get(\"type\", \"\"), c.get(\"type\", \"\"))")
    out_lines.append("            status_text = UNIT2D_STATUS_NAMES.get(c.get(\"status\"), \"\")")
    out_lines.append("            if status_text == \"—\":")
    out_lines.append("                status_text = \"\"")
    out_lines.append("            suffix = (\"·\" + status_text) if status_text else \"\"")
    out_lines.append("            if a == b:")
    out_lines.append("                rows.append(f\"{name_a}（单人·{type_name}{suffix}）\")")
    out_lines.append("            else:")
    out_lines.append("                rows.append(f\"{name_a}×{name_b}（{type_name}{suffix}）\")")
    out_lines.append("        if not rows:")
    out_lines.append("            return \"【旧手记·共犯】你尚未揭示任何单元，继续收集线索。\"")
    out_lines.append("        return \"【旧手记·共犯】\" + \"；\".join(rows)")
    out_lines.append("")
    out_lines.append("    def unit2d_progress_summary():")
    out_lines.append("        \"\"\"渐进解锁统计。\"\"\"")
    out_lines.append("        units = unit2d_units()")
    out_lines.append("        total = len(UNIT2D_CELLS)")
    out_lines.append("        return {")
    out_lines.append("            \"total_cells\": total,")
    out_lines.append("            \"units\": units,")
    out_lines.append("        }")
    out_lines.append("")
    # 🔴 运行时状态：原先这段只存在于产物里（手写追加），一重跑就被模板吃掉 ⇒ 现纳入模板（判据 35wg）
    out_lines.append("# ── 运行时状态 ──────────────────────────────────────────────────────────────")
    out_lines.append("# 已揭示的单元列表（由剧情调用 unit2d_reveal_unit 添加）")
    out_lines.append("default revealed_units = []")
    out_lines.append("")  # 收尾换行（产物末行必须有 \n，否则 diff 会报 "No newline at end of file"）
    
    content = "\n".join(out_lines)
    # 🔴 判据 35we：⛔ 用 open(...,'w') 的平台默认行尾（Windows ⇒ CRLF）；行尾自适应写盘
    wb_io.write_auto(OUT, content, backup_tag="genu2d")
    
    print(f"\nGenerated: {OUT}")
    print(f"Lines: {len(out_lines)}")

if __name__ == "__main__":
    guard()   # 🔴 判据 36as
    main()
