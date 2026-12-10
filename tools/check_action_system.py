#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_action_system.py —— 玩家行动系统一致性检查（P2/P3 全量版）。

核 38 项：P0 骨架／P2-P3 接线／剧本杀借鉴后果接入（P1/P2/P3）／复盘仪式／
结局行动映射／回归保护／宪法纪律／命名空间。
rc=0＝全过；rc=1＝有项不过。
"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
try:
    import drift_attrib as _da          # 漂移归属·主人 m02538 第②条
except Exception:                       # noqa: BLE001
    # ⚠️ 阳性对照沙箱会把本器**拷到 %TEMP%** 再跑 ⇒ `tools/` 不在 sys.path 上。
    #   归属只是辅助信息，⛔ 绝不能因为它让门禁崩掉。
    class _da:                          # type: ignore[no-redef]
        @staticmethod
        def print_attr(label, paths, base=None, prefix="      ↳ 归属"):
            print("%s %s：（漂移归属不可用：drift_attrib 未在 sys.path）" % (prefix, label))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def rd(p):
    return io.open(os.path.join(ROOT, p), encoding="utf-8", errors="replace").read()

ep = rd(r"YYZA\game\script\epilogue.rpy")
ax = rd(r"YYZA\game\systems\action_system.rpy")
rv = rd(r"YYZA\game\screens\action_review.rpy")
pb = rd(r"YYZA\game\systems\player_behavior.rpy")
d1a = rd(r"YYZA\game\script\d1_arrival.rpy")
d1b = rd(r"YYZA\game\script\d1b_ch3.rpy")
d2 = rd(r"YYZA\game\script\d2_encounter.rpy")
d3 = rd(r"YYZA\game\script\d3_amine.rpy")
d4 = rd(r"YYZA\game\script\d4_sizuma.rpy")
d5 = rd(r"YYZA\game\script\d5_makkato.rpy")
d6 = rd(r"YYZA\game\script\d6_kagamigi.rpy")
d7 = rd(r"YYZA\game\script\d7_church.rpy")
d8 = rd(r"YYZA\game\script\d8_l4_reveal.rpy")
sfl = rd(r"YYZA\game\data\statement_flips.rpy")
sfe = rd(r"YYZA\game\systems\statement_flip.rpy")

C = []
def ck(tag, ok, detail=""):
    C.append((tag, bool(ok), str(detail) if detail else ""))

# ── ① P0 骨架 ──
ck("P0 action_system 骨架", "def act_record(" in ax and "default action_log" in ax)
ck("P0 act_done（⛔ 无 act_has( 结尾，避 check_rpy C-06）",
   "def act_done(" in ax and "def act_has(" not in ax)
# ⚠️ 2026-10-10 P1 清理：兼容别名与死接口**已删除** ⇒ 断言改为「必须不存在」
# ⚠️ 断言只看**代码行**（⛔ 排除注释——清理说明里会提到这些名字，防误报）
_ax_code = "\n".join(l for l in ax.split("\n") if re.match(r"^[ \t]*[A-Za-z_]", l))
ck("P1 兼容别名已删（act_has/act_has_this_week）",
   "act_has = act_done" not in _ax_code and "act_has_this_week =" not in _ax_code)
ck("P1 死接口已删（by_kind/by_stage/signature/summary_rows）",
   "def act_by_kind(" not in _ax_code and "def act_by_stage(" not in _ax_code
   and "def action_ending_signature(" not in _ax_code
   and "def style_summary_rows(" not in _ax_code)
ck("P0 回顾屏 label", "label open_action_review:" in rv)

# ── ② P2 终局接入 ──
ck("P2 回顾屏接入终局", "call open_action_review" in ep)
ck("修正A 回顾屏按周目过滤", '_r.get("week") != _week' in ax)
ck("修正A 本周目计数函数", "def act_count_this_week(" in ax)
ck("P2 空记录保护（不打扰）", "if act_count_this_week() > 0:" in ep)

# ── ③ P3 行动点接线（6 处）──
ck("P3 行动点 d1s06 演说⑤", 'act_record("d1s06_speak_up"' in d1b)
ck("P3 行动点 d3 观察山部", 'act_record("d3_watch_yamabe"' in d3)
ck("P3 行动点 d4 立场（认同）", 'act_record("d4_trust_kisarazu"' in d4)
ck("P3 行动点 d4 立场（验证）", 'act_record("d4_verify_ossuary"' in d4)
ck("P3 行动点 d5 留心麦卡托", 'act_record("d5_watch_makkato"' in d5)
ck("P3 行动点 d6 访日纱房间", 'act_record("d6_visit_hisae_room"' in d6)
ck("P3 行动点 d7 集会", 'act_record("d7_attend_lecture"' in d7)

# ── ③b P4 探索行动点（5 处）──
ck("P4 行动点 d1 地狱之门", 'act_record("d1_visit_gate"' in d1a)
ck("P4 行动点 d2 伊都房间", 'act_record("d2_visit_ito_room"' in d2)
ck("P4 行动点 d2 肖像廊", 'act_record("d2_visit_portrait_hall"' in d2)
ck("P4 行动点 d3 储藏室", 'act_record("d3_visit_storage"' in d3)
ck("P4 行动点 d5 湖船", 'act_record("d5_visit_lakeboat"' in d5)
ck("P4 信任联动（trust 参数首次实用）",
   'trust={"kisarazu": 3}' in d5)

# ── ③c 剧本杀借鉴「说与不说」后果接入（2026-10-12 · 规格文档 §四 P1）──
#   ⭐ 治「选完就忘」：每个被接上的 id 必须在别处至少被消费 1 次
ck("P1-a d2 不说 → E6 收据（player_behavior）",
   'act_done("d2_say_nothing")' in pb)
# ⚠️ 2026-10-13 主人裁定：删掉 d6 那段「咽下去的话」现象层回响（属追加自拟旁白）。
#   ⇒ d3_let_it_go 现仅由 P1-a 的 E6 收据消费（下方断言保证「至少被消费 1 次」）
ck("P1-a d3 不追问 → E6 收据（player_behavior）",
   'act_done("d3_let_it_go")' in pb)
ck("P1-b d4 追问伪典 → 终局 p2 门控（epilogue）",
   'act_done("d4_ask_about_book")' in ep)
# ⛔ 反例防线：不得把「咽下去的话」做成可见性/线索条件（宪法：收集即披露）
ck("⛔ 不新增可见性字段（visible_to/CLUE_VISIBILITY 死表不得复活）",
   "visible_to" not in pb and "CLUE_VISIBILITY" not in pb)

# ── ③d 剧本杀借鉴 P2/P3 后果接入（2026-10-13 · 规格文档 §五 P2/P3）──
#   ⭐ 治「选完就忘」：每个被接上的 id 必须在别处至少被消费 1 次
ck("P2-a d8 不再追问 → E6 收据", 'act_done("d8_stop_asking")' in pb)
ck("P2-b d3 追下山部 → 终局 p2 门控", 'act_done("d3_press_yamabe")' in ep)
ck("P3-1 d3 追问寓言 → E6 收据", 'act_done("d3_ask_about_fable")' in pb)
ck("P3-1 d1 陪着等 → E6 收据", 'act_done("d1_sit_and_wait")' in pb)
ck("P3-2 d3 追问寓言 → 终局 p2 门控", 'act_done("d3_ask_about_fable")' in ep)
# ── P3 第二批（2026-10-14 · 26 个 d* 零消费 id 全量审计后的四支）──
#   选点判据：① 姊妹支已成对且已消费 ② 可达收据屏（反向走 label 图）
#   ③ 旁路（store.*／jump／局部变量）确为空 ⇒ 只补「没做」那一支
ck("P3 d8 追问动机到底 → E6 收据", 'act_done("d8_press_motive")' in pb)
ck("P3 d3 未留心山部时辰 → E6 收据", 'act_done("d3_watch_yamabe_off")' in pb)
ck("P3 d4 未追问伪典来路 → E6 收据", 'act_done("d4_listen_about_book")' in pb)
ck("P3 d3 未追问寓言 → E6 收据", 'act_done("d3_let_her_talk")' in pb)
# ⛔ 反例：走坏结局那一支（d8_steal_a_glance）永远到不了收据屏 ⇒ 不得登记
ck("⛔ 收据不登记永不出现的分支（d8_steal_a_glance）",
   'act_done("d8_steal_a_glance")' not in pb)
# ⛔ 反例②（2026-10-14 审计发现并修复的死行）：d8_pretend_unaware 同样跳
#   n4_unresolved_outro（full_restart 收尾）⇒ 原先误登记为「那一刻，你低下了头」，
#   永不显示 ⇒ 已删。此为判据 35gm 的实例：登记前必须反向走可达性。
ck("⛔ 收据不登记 n4_unresolved_outro 分支（d8_pretend_unaware 死行已删）",
   'act_done("d8_pretend_unaware")' not in pb)

# ── ③e P2-c 复盘仪式（旧信息翻面第 2 条）──
ck("P2-c 翻面表第 2 条已登记", '"FLIP_L3_KAMINOITE"' in sfl)
ck("P2-c 翻面引擎一次性 flag", "default sf_l3_done" in sfe)
ck("P2-c 挂点在 R09 发放之后（d8_l4_reveal）",
   'sf_available("FLIP_L3_KAMINOITE")' in d8
   and d8.index('sf_available("FLIP_L3_KAMINOITE")') >
       d8.index('add_clue("R09"'))
# ⛔ 铁律：quote 必须原作原句（原作 L8030）
ck("P2-c quote 取自原作 L8030",
   "至于上锁者，我也无意隐晦，正是神之圣手。" in sfl)
# ⛔ 铁律 ②：note 不得出现判定词
_nt = sfl.split('"FLIP_L3_KAMINOITE"')[1][:1200]
ck("P2-c note 无判定词（矛盾/错误/应该/相反）",
   not re.search(r"(矛盾|错误|应该|相反)", _nt))

# ── ④ 结局行动映射 ──
_n = len(re.findall(r'act_done\("|act_count\(\) >=', ep))
ck("结局行动映射 ≥13 处", _n >= 13, "n=%d" % _n)
# 🔴 2026-10-29（主人 m02538 第②条）：地板型计数「漂了」也要能问一句「谁加的」。
#   只在实测 ≠ 地板时打印，⛔ 不改判定、⛔ 不改退出码。
if _n != 13:
    _da.print_attr("结局行动映射（地板 13 ／ 实测 %d%s）"
                   % (_n, "·地板已过期" if _n > 13 else ""), [r"YYZA\game\script\epilogue.rpy"])


# ── ⑤ 回归保护：原线索条件不得被删 ──
for cond, name in [('has("R16") and has("R14")', "p1"),
                   ('has("H31") and has("R19")', "p2"),
                   ('has("U51") and has("U52")', "p5"),
                   ('has("R02") and has("H10")', "p8"),
                   ('has("H29") and has("R03")', "p9")]:
    ck("回归保护 %s 原条件保留" % name, cond in ep)
ck("回归保护 结局分支数未变", ep.count('_l5_primary = "p') >= 12,
   "n=%d" % ep.count('_l5_primary = "p'))
_NBR = ep.count('_l5_primary = "p')
if _NBR != 12:
    _da.print_attr("结局分支数（地板 12 ／ 实测 %d%s）"
                   % (_NBR, "·地板已过期" if _NBR > 12 else ""), [r"YYZA\game\script\epilogue.rpy"])

# ── ⑥ 宪法纪律 ──
ck("C3 回顾屏无计数文案", not re.search(r"\d+\s*[／/]\s*\d+|共\s*\d+\s*件", rv))
_rv_player = [l for l in rv.split("\n") if not l.lstrip().startswith("#")]
ck("C4 回顾屏玩家面无机制词",
   not [l for l in _rv_player if re.search(r"(机制词|层名|flag|解锁度)", l)])
ck("C4 选项文案不含条件提示", "需要" not in ep.split("香月与麦卡托共谋")[1][:300])
ck("层门纪律声明（行动不参与层门判定）", "永不参与层门判定" in ax)

# ── ⑦ 命名空间 ──
_all_src = ep + d1b + d3 + d4 + d5 + d6 + d7
ids = re.findall(r'act_record\("([^"]+)"', _all_src)
ck("行动 id 命名规范（小写+下划线）",
   bool(ids) and all(re.match(r"^[a-z0-9_]+$", i) for i in ids), "%d 个" % len(ids))
flags = re.findall(r'flag="(L5_ACT_[A-Z_]+)"', _all_src)
ck("flag 独立命名空间 L5_ACT_*",
   bool(flags) and all(f.startswith("L5_ACT_") for f in flags), "%d 个" % len(flags))

ok = sum(1 for _, o, _ in C if o)
for tag, o, dt in C:
    print("%s %s%s" % ("PASS" if o else "FAIL", tag, (" | " + dt) if dt else ""))
print("\n汇总: PASS=%d FAIL=%d" % (ok, len(C) - ok))
sys.exit(0 if ok == len(C) else 1)