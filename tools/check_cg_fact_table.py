#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_cg_fact_table.py —— CG 画面事实核对表「签收纪律」门禁（判据 36aq）。

🔴 为什么需要本器（2026-11-06 立 · 由一次真实误判触发）
----------------------------------------------------------------------------
修 d8「指认绢代」错位 CG 时，我据 `images_cg.rpy` 旧注「d2 绢代**肖像**初见」
＋ 文件名 `..._first_meeting`，判定 `cg_tashima_kinu_14_first_meeting` 就是
「楼梯平台墙上那幅绢代肖像」，直接接进 d8。真机截图后才发现它是
**「哈尔滨初见」双人场景画**（军装男＋和服女背影），一处错位换成另一处。

🔴 当时所有门禁全绿：
   · lint                       — 只查 image 名能否解析；
   · check_cg_decl_consistency  — 只比「注释章号 vs 挂点章号」，两者同属第二日、自洽；
   · check_art_binding / orphans— 只查「文件↔声明↔挂点」链路。
   ⇒ 「**这张图到底画了什么**」在本项目里**没有机器事实源**。

⚠️ 本器 ⛔ **不判断画面内容**（本机无 torch/transformers/clip，检查器全离线，
   做不到「这张图画的是谁」）。它只做**纪律**：
   把「人看过图并签收过」这件事变成可机器复核的登记，并让**未签收**显式可见。

判据（前三条计 FAIL，第四条只计数）
----------------------------------------------------------------------------
  ❌ R1 【表未建】`design/art-bible/CG画面事实核对表.csv` 不存在 ⇒ FAIL
        （⛔ 不许静默跳过：表没了＝这条防线没了）
  ❌ R2 【表有·盘上无图】条目声明的文件路径在盘上找不到 ⇒ FAIL
        （防手抄幽灵条目；与 check_asset_orphans 互补：那边查「盘上有图没人认领」，
         这边查「表里有人认领、盘上没有」）
  ❌ R3 【空口签收】`核对状态` 非「待签收」时，`核对日期` 或 `证据` 为空 ⇒ FAIL
        （⛔ 不许不写证据就签收；这是立绘核对表 check_spr_hard_feature 已验证的同款纪律）
  ⚠️ R4 【待签收量】只统计并打印，⛔ 不判红、⛔ 不计入退出码
        （本表是全量 610 条，逐张人看图是长期工作；把待签收判红会让整条门禁恒红、
         进而被放行表豁免掉——那是比没门禁更糟的结局）

  ⚠️ R5 【注释有误待订正】只统计并点名，⛔ 不判红
        （「已判明注释错但还没改」是正在进行的工作，不是可放行的稳态；
         但也不该让门禁因此变红——它需要的是被看见，不是被拦）

退出码：0 = PASS ｜ 1 = 有 FAIL（R1/R2/R3）｜ 2 = 表存在但解析失败/结构不符

用法：
  python tools/check_cg_fact_table.py                       # 查真实仓库
  python tools/check_cg_fact_table.py --table T --game G    # 查沙箱（阳性对照用）

⛔ 本器不校验「画面事实是否写得对」——那只能靠人看图。本器守的是：
   ① 表必须存在；② 表里的图必须真在盘上；③ 签收必须带证据。
"""
import csv
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(REPO, "YYZA", "game")
TABLE = os.path.join(REPO, "design", "art-bible", "CG画面事实核对表.csv")

SIGNED_OK = ("一致", "注释有误已订正", "限用")
PENDING = ("待签收", "")
NEED_FIX = ("注释有误待订正",)


def _parse(argv):
    """解析 `--table T` / `--game G`。⛔ 未知参数／缺值一律抛 ValueError（判据 36as：
    未知参数不得被静默忽略 —— 写错 `--tabel` 会「照常检查真实仓库」并报绿，比报错更坏）。"""
    table, game = TABLE, GAME
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--table", "--game"):
            if i + 1 >= len(argv):
                raise ValueError("%s 缺少取值" % a)
            if a == "--table":
                table = argv[i + 1]
            else:
                game = argv[i + 1]
            i += 2
        else:
            raise ValueError("未知参数 %r（用法：check_cg_fact_table.py [--table T] [--game G]）" % a)
    return table, game


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--help" in argv or "-h" in argv:
        print(__doc__ or "check_cg_fact_table.py [--table T] [--game G]")
        return 0
    try:
        table, game = _parse(argv)
    except ValueError as e:
        print("❌ 参数错误：%s" % e)
        return 2

    print("=" * 70)
    print("CG 画面事实核对表 · 签收纪律（check_cg_fact_table）")
    print("=" * 70)

    if not os.path.exists(table):
        print("❌ R1 表未建：%s 不存在" % table)
        print("   ⇒ 跑 `python tools/gen_cg_fact_table.py --apply` 建骨架")
        return 1

    try:
        with open(table, encoding="utf-8", newline="") as f:
            rows = [r for r in csv.DictReader(f) if (r.get("资产名") or "").strip()]
    except Exception as e:
        print("❌ 解析失败: %r" % (e,))
        return 2
    if not rows:
        print("❌ 表存在但 0 条有效条目（结构不符）")
        return 2

    fails = []
    pending, need_fix, signed = [], [], []

    for r in rows:
        name = (r.get("资产名") or "").strip()
        rel = (r.get("文件路径") or "").strip()
        state = (r.get("核对状态") or "").strip()
        date = (r.get("核对日期") or "").strip()
        ev = (r.get("证据") or "").strip()

        # R2 表里有、盘上没有
        if rel and not os.path.exists(os.path.join(game, rel)):
            fails.append(("R2", name, "文件不存在: %s" % rel))

        # R3 空口签收
        if state in SIGNED_OK and (not date or not ev):
            fails.append(("R3", name,
                          "状态「%s」但缺 %s" % (state,
                                                "日期" if not date else "证据")))

        if state in PENDING:
            pending.append(name)
        elif state in NEED_FIX:
            need_fix.append(name)
        elif state in SIGNED_OK:
            signed.append(name)

    print("  条目总数          : %d" % len(rows))
    print("  已签收(一致/已订正/限用) : %d" % len(signed))
    print("  ⚠️ 待签收（人未看图）    : %d" % len(pending))
    print("  ⚠️ 注释有误待订正        : %d" % len(need_fix))

    if need_fix:
        print("\n  ⚠️ R5 注释有误待订正（已判明但仍未改，需尽快处理）：")
        for n in need_fix[:20]:
            print("     · %s" % n)
        if len(need_fix) > 20:
            print("     ... 共 %d 条" % len(need_fix))

    if pending:
        print("\n  ⚠️ R4 待签收样例（前 10，⛔ 不判红）:")
        for n in pending[:10]:
            print("     · %s" % n)
        if len(pending) > 10:
            print("     ... 共 %d 条（补齐：逐张看图后填「画面事实」+状态+日期+证据）"
                  % len(pending))

    if fails:
        print("\n❌ 必须修复：")
        by_rule = {}
        for rule, name, why in fails:
            by_rule.setdefault(rule, []).append((name, why))
        for rule in sorted(by_rule):
            print("  %s（%d 条）:" % (rule, len(by_rule[rule])))
            for name, why in by_rule[rule][:10]:
                print("     · %s — %s" % (name, why))
            if len(by_rule[rule]) > 10:
                print("     ... 共 %d 条" % len(by_rule[rule]))
        return 1

    print("\n✅ PASS —— 表在位、条目文件全在盘、无空口签收")
    print("   （⛔ 本器不判「画面事实写得对不对」：那只能靠人看图，见表内「画面事实」列）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
