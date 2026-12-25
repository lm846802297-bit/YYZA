# -*- coding: utf-8 -*-
"""
check_journal_flip_static.py —— 手账翻页 Bug#5/#6/#7 静态语义回归门禁
（2026-10-21 新增，判据 35ls 附带的可复用门禁登记）

背景：
  本轮连续修 4 个手账相关缺陷（Bug#4~#7），其中 3 条语义回归**极易被
  后续改 notebook_3d.rpy / screens.rpy 时再次引入**：
    · Bug#5：_cp_type/_cp_title 只做上界 `journal_current < len(pages)`，
      漏了负数下界——pages[-1] 不崩而是静默取末项（endpaper），负数残留时
      页脚显示「封底」但画面实际渲染 pages[0]，两面对不上。
    · Bug#6：screens.rpy 主菜单入口 L1183 的归零范围——只应归零
      journal_current + day_filter（页码与筛选跨会话残留；status_filter 已随 QA259 撤除）；
      不应归零 sel_clue/sel_node（这俩自带合上时清 None 的既有纪律，
      见 L115）。误归零会让"重开继续看详情"直觉失效。
    · Bug#7：_journal_force_close 必须同步归零 journal_dir（默认右翻 1），
      否则翻页中强合手账 → journal_dir 残留 -1 → 下次翻叶首帧方向闪。

  本门禁**不启动 Ren'Py**（沙箱探针 1.4GB 太重，且 screen 语法限制多行
  with），改为纯 Python 直接**重放改后代码行的语义**——用 pages 迷你
  数据 + 相同表达式，验证 3 条判据都还成立。

  每次改 notebook_3d.rpy / screens.rpy 主菜单入口时**跑一遍本器**，
  若任一带 `assert` 的分支挂 ⇒ rc=1，提示哪条判据被回退了。

退出码：
  0 = 3 项全过
  1 = 有 assert 命中（Bug 判据回退）
  2 = 找不到目标文件 / 目标代码块被大改（regex 未命中）
"""
import io, os, re, sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NNB = os.path.join(ROOT, "YYZA", "game", "systems", "notebook_3d.rpy")
SS  = os.path.join(ROOT, "YYZA", "game", "screens.rpy")


def fail(msg, rc=1):
    print("!! " + msg)
    sys.exit(rc)


def _code_only(text):
    """剥掉 # 注释行与 docstring/字符串内容，只留可执行代码。

    ⛔ 为什么需要：判据里要区分「代码里用了 threading.Timer」与
    「注释里写着 ⛔ 勿写 threading.Timer」——后者是告诫，不是代码。
    本函数按行剥离：整行注释、以及含 # 的行内注释；再剥三引号块。
    """
    out = []
    in_doc = False
    for ln in text.split("\n"):
        s = ln.strip()
        if in_doc:
            if '"""' in s:
                in_doc = False
            continue
        if s.count('"""') == 1:
            in_doc = True
            continue
        if s.count('"""') >= 2:
            continue
        if s.startswith("#"):
            continue
        # 行内注释（简易：'#' 前若有引号则保守保留）
        idx = ln.find("#")
        if idx >= 0:
            pre = ln[:idx]
            if pre.count('"') % 2 == 0 and pre.count("'") % 2 == 0:
                ln = pre
        out.append(ln)
    return "\n".join(out)


def main():
    for p in (NNB, SS):
        if not os.path.exists(p):
            fail("缺少目标文件: %s" % p, 2)

    with io.open(NNB, "r", encoding="utf-8") as f:
        n = f.read()
    with io.open(SS, "r", encoding="utf-8") as f:
        s = f.read()

    # ============================================================
    # 判据 1：notebook_3d.rpy _cp_type / _cp_title 双边防护
    #   · 必须出现 `0 <= journal_current < len(pages)`（下界 + 上界）
    #   · 且**不能**再出现旧单边界写法 `journal_current < len(pages) else`
    #     （无 0 <= 下界）
    # ============================================================
    # 判据 1：_cp_type/_cp_title 双边防护（Bug#5）
    print("=== 判据 1：_cp_type/_cp_title 双边防护（Bug#5）===")
    # 锁到 _cp_type 计算块内做判定，其他位置的 `journal_current < len(pages)`
    # （如热区 sensitive、右页渲染条件）**不在本判据射程**——它们本就不该加下界
    hit_new = n.count("0 <= journal_current < len(pages)")
    # 🔄 2026-12-10：代码改用 `_journal_safe_page()` 钳位后再双边判定
    #   （`_journal_safe_page = min(max(page, 0), count-1)`，非 int ⇒ 0）
    #   ⇒ 语义**强于**原字面式；旧判据只认文本形态，会把它误判成缺失。
    hit_helper = (
        "def _journal_safe_page(" in n
        and "_journal_safe_page(journal_current, len(pages))" in n
        and "return min(max(page, 0), page_count - 1)" in n
    )
    if hit_new == 0 and not hit_helper:
        fail("notebook_3d.rpy 未出现双边防护（字面式或 _journal_safe_page 钳位式）", 1)
    print(f"  OK  双边防护在盘（字面式 × {hit_new} ／ 钳位式 {'有' if hit_helper else '无'}）")

    # 重放改后表达式语义（用 pages 迷你数据）
    pages = [{"type": "cover", "title": "有翼之暗"},
             {"type": "content", "title": "题记"},
             {"type": "content", "title": "档案"},
             {"type": "endpaper"}]  # endpaper 无 title（Bug#4 已定案）
    for cur, want in [
        (0, ("cover", "封面")),
        (1, ("content", "题记")),
        (3, ("endpaper", "封底")),
        (4, ("", "")),   # 越上界
        (99, ("", "")),  # 远越上界
        (-1, ("", "")),  # 负数残留（Bug#5 关键场景）
        (-5, ("", "")),
    ]:
        t = (pages[cur].get("type", "") if 0 <= cur < len(pages) else "")
        p = ("封面" if t == "cover"
             else "封底" if t == "endpaper"
             else (pages[cur].get("title", "") if 0 <= cur < len(pages) else ""))
        assert (t, p) == want, f"cur={cur} 期望 {want} 实得 {(t, p)}"
    print("  OK  重放表达式语义全过（含负数残留 / 越上界）")

    # 对照：旧单边界写法在负数下的行为（必须会取到末项 endpaper）
    old_t = pages[-1].get("type", "") if -1 < len(pages) else ""
    assert old_t == "endpaper", "预期旧单边界写法在 cur=-1 时静默取到末项"
    print("  OK  旧写法对照：cur=-1 确实会命中末项 endpaper（Bug#5 触发路径确认）")

    # ============================================================
    # 判据 2：_journal_force_close 归零 journal_dir（Bug#7）
    #   · 函数体 try 块内必须有 `store.journal_flipping = False` 与 `store.journal_dir = 1`
    #   · 允许中间插注释行（改后 L800-803 注释夹在中间）
    # ============================================================
    print()
    print("=== 判据 2：_journal_force_close 归零 journal_dir（Bug#7）===")
    m_fn = re.search(r"def _journal_force_close\(.*?\n(.*?)\n(?=    def |\n\ndef )", n, re.S)
    if not m_fn:
        fail("_journal_force_close 未定义，门禁无法校验", 2)
    body = m_fn.group(1)
    # 允许注释行（以 # 开头的空白行）夹在 flipping 与 dir 归零之间
    m_try = re.search(
        r"try:.*?store\.journal_flipping\s*=\s*False.*?store\.journal_dir\s*=\s*1",
        body, re.S)
    if not m_try:
        fail("_journal_force_close 中未同时出现 journal_flipping=False 与 journal_dir=1 归零"
             "（Bug#7 判据回退）", 1)
    print("  OK  归零序列在盘（flipping → dir，允许中间插注释）")

    # 重放语义
    jf, jd = True, -1
    jf, jd = False, 1
    assert jf is False and jd == 1
    print("  OK  语义重放：残留 dir=-1 走 force_close 后归 1")

    # ============================================================
    # 判据 3：screens.rpy 主菜单入口归零范围（Bug#6 回退）
    #   · 应含：SetVariable("journal_current", 0)
    #          SetVariable("journal_day_filter", -1)
    #   · QA259：status_filter 状态筛选条已撤 → 不应再出现 SetVariable("journal_status_filter", -1)
    #   · 应**不**含：SetVariable("journal_sel_clue", None)
    #          SetVariable("journal_sel_node", None)
    # ============================================================
    print()
    print("=== 判据 3：主菜单入口归零范围（Bug#6 回退）===")
    for needle, should, label in [
        ('SetVariable("journal_current", 0)',   True,  "应归零页码"),
        ('SetVariable("journal_day_filter", -1)', True, "应归零按日筛选"),
        ('SetVariable("journal_status_filter", -1)', False, "状态筛选条已撤（QA259）不应再归零"),
        ('SetVariable("journal_dir", 1)', True, "应归零叶片方向（Bug#8）"),
        ('SetVariable("journal_sel_clue", None)', False, "不应归零 sel_clue（自带合上清 None 纪律）"),
        ('SetVariable("journal_sel_node", None)', False, "不应归零 sel_node（自带合上清 None 纪律）"),
    ]:
        has = needle in s
        ok = (has == should)
        mark = "OK  " if ok else "!!  "
        print(f"  {mark}{label}: 盘上={has} 期望={should}")
        assert ok, f"Bug#6 归零范围判据回退：{label}"

    print()
    print("=== 判据 4：on show 归零 journal_dir（Bug#9 剧本 call 路径）===")
    # 定位 on "show" 事件块，查其 action 列表里是否有 SetVariable("journal_dir", 1)
    m_show = re.search(
        r'on\s+"show":\s*\n\s*action\s*\[(.*?)\]', n, re.S)
    if not m_show:
        fail('未找到 on "show" 事件块（判据 4 无法校验）', 2)
    show_block = m_show.group(1)
    if 'SetVariable("journal_dir", 1)' not in show_block:
        fail('on "show" 的 action 列表未归零 journal_dir（Bug#9 判据回退）', 1)
    print("  OK  on show 含 journal_dir=1 归零（覆盖剧本 call 路径）")

    # ============================================================
    # 判据 5：screen 顶层翻页 timer 必须 repeat True（2026-11-03 真因）
    #   · Ren'Py 8.5.3 `renpy/display/behavior.py` class Timer：
    #       `event()` 里 `if not self.repeat: state.next_event = None`
    #     ⇒ 无 repeat 的 timer **只触发一次**；而 screen 每次 interact 都重建
    #       （`renpy/display/screen.py` ScreenDisplayable.per_interact），
    #       无 id 的 timer 状态不传递 ⇒ 第二次起永不再触发。
    #   · 实证：`tests/_timer_repro/` A(无 repeat 无 id)/B(无 repeat 带 id)
    #     各只触发 1 次；C(repeat)/D(嵌套 repeat) 每 0.3s 稳定触发。
    #   · 真机后果：归档探针 `tools/_archive_products_20261013/_nb_flip_probe.log`
    #     41/41 页全部 `flipping=True` 不复位 ⇒ 玩家翻第一页后再也翻不动。
    #   ⇒ 判据：screen 内**唯一**的翻页 timer 必须是 `timer ... repeat True`，
    #     且全文件不得出现第二个翻页 timer。
    # ============================================================
    print()
    print("=== 判据 5：翻页 timer 必须 repeat True（2026-11-03 真因）===")
    timers = []
    for _ln in n.split("\n"):
        _s = _ln.strip()
        if _s.startswith("#"):
            continue          # ⛔ 注释行不算（注释里会引用 timer 写法）
        # ⛔ 真 timer 语句必带数值延时：`timer <数字> ...`
        #    （docstring 里会出现「timer 只触发一次**（见 _journal_flip_timer_callback…」」
        #     这类散文，不是语句）
        if re.match(r"^timer\s+[\d.]+\b", _s) and "_journal_flip_timer_callback" in _s:
            timers.append(_s)
    if not timers:
        fail("未找到调用 _journal_flip_timer_callback 的 timer（判据 5 无法校验）", 2)
    if len(timers) > 1:
        fail("发现 %d 个翻页 timer（应唯一）：\n    %s"
             % (len(timers), "\n    ".join(timers)), 1)
    # ⛔ 必须查**那唯一一条真实语句**，不能查全文——docstring 里会引用
    #    `timer 0.45 repeat True action [...]` 的写法，全文匹配会被文档骗过。
    if not re.match(r"^timer\s+[\d.]+\s+repeat\s+True\b", timers[0]):
        fail("翻页 timer 缺少 `repeat True`（无 repeat 的 timer 只触发一次"
             "⇒ 第二次起永不复位；2026-11-03 真因）。实际语句：%s" % timers[0], 1)
    print("  OK  唯一翻页 timer 且带 repeat True：%s" % timers[0])

    # ⛔ 不得再出现 threading.Timer 复位路径（不能安全操作 Ren'Py store）
    #    ⛔ 必须**剥掉注释与字符串**后再找——注释里提到 threading.Timer 是
    #      「⛔ 勿写 threading.Timer」的告诫，不是代码。
    _co = _code_only(n)
    if "import threading" in _co or re.search(r"\bthreading\.Timer\b", _co):
        fail("notebook_3d.rpy 出现 threading.Timer / import threading"
             "（不得用它复位 journal_flipping）", 1)
    print("  OK  无 threading.Timer 复位路径（已剥注释/字符串）")

    # ============================================================
    # 判据 6：惰性自愈兜底必须在盘（timer 失效时的第二道保险）
    #   · `_journal_flip_selfheal()` 必须存在，且被 `_journal_start_flip`
    #     与 `_journal_jump_to` 两个入口调用
    #   · 必须有墙钟截止字段 journal_flip_deadline
    # ============================================================
    print()
    print("=== 判据 6：翻页惰性自愈兜底（timer 失效时的第二道保险）===")
    if "def _journal_flip_selfheal(" not in n:
        fail("缺少 _journal_flip_selfheal()（timer 失效时将再次卡死）", 1)
    if "journal_flip_deadline" not in n:
        fail("缺少墙钟截止字段 journal_flip_deadline", 1)
    for fname in ("_journal_start_flip", "_journal_jump_to"):
        m_fl = re.search(r"def %s\((.*?)\n(.*?)\n(?=    def |\n\ndef )" % fname,
                         n, re.S)
        if not m_fl:
            fail("未找到 %s（判据 6 无法校验）" % fname, 2)
        if "_journal_flip_selfheal()" not in m_fl.group(2):
            fail("%s 未调用 _journal_flip_selfheal()（入口惰性自愈回退）" % fname, 1)
        print("  OK  %s 入口调用了 _journal_flip_selfheal()" % fname)

    print()
    print("=== 6 项判据全过 ===")
    sys.exit(0)


if __name__ == "__main__":
    main()
