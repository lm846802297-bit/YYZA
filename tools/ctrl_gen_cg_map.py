#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_gen_cg_map.py —— `gen_cg_map.py` 资产名校验的阳性对照（判据 35ve / 35xy 同族）。

⭐ 为什么必须有它：2026-11-01 给生成器加了一道硬闸 `enforce_asset_names()` ——
   「表里的资产名必须对得上盘上真名」。这道闸**天生是靠宽容态工作的**：
   它把「不在盘上」分成「真待出图（已登记）」与「名字写错（幽灵）」两类，
   而区分二者的开关就是 `PLANNED` 这张人工登记表。
   ⛔ 一个只会喊「找不到图」的闸没有价值 —— 真正要防的是**它有一天变成什么都能过**：
      · 为了让红灯消失，把错名字塞进 PLANNED ⇒ 幽灵名洗白；
      · 图回来了忘了删登记 ⇒ 永久停在「⏳待出图」；
      · PLANNED 变成陈年抽屉 ⇒ 谁都能往里塞。
   本对照逐一注入这几种滥用，断言主器**仍然报红**，且归因正确。

对照矩阵（层 1＝纯函数白盒，⛔ 不碰磁盘）：
   ① ghost        MAP 指向盘上没有、且未登记的名字     ⇒ 必须报「① 幽灵资产名」
   ② expired      PLANNED 里的名字已在盘上            ⇒ 必须报「② 拟命名登记过期」
   ③ orphan       PLANNED 里有名字但没任何卡引用       ⇒ 必须报「③ 孤儿拟命名」
   ④ noanchor     有卡引用，但依据里没有出处锚         ⇒ 必须报「③ 拟命名无依据」
   ⑤ good_pending 真·待出图（无图＋有锚＋有卡引用）     ⇒ ⛔ 不得报红（阴性对照）
   ⑥ good_normal  全部在盘上、PLANNED 为空             ⇒ ⛔ 不得报红（阴性对照）

层 2＝真实仓库实测：`enforce_asset_names()` 必须通过，且**盘上名字集合非空**
      （判据 35vm：0 违例也可能是「扫了 0 个」——空集合会让每张卡都进 ①，
       所以要显式断言射程，⛔ 不能只看 rc）。
层 3＝注入式端到端：内存里把某张卡改成旧名（`cg_nohu_body` 这种真实发生过的正名前旧名），
      必须真的 `SystemExit` 且退出信息点到那张卡 —— 证明层 1 的纯函数确实接在
      生成器的实际路径上，不是一个没人调用的孤立函数。

CLI: python tools/ctrl_gen_cg_map.py        # rc=0 全部符合，rc=1 有不符合
"""
from __future__ import annotations

import io
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_cg_map as g  # noqa: E402

OK, BAD = "PASS", "FAIL"
_rows: "list[tuple[str, str, str]]" = []


def ck(name: str, ok: bool, detail: str) -> None:
    _rows.append(("✅" if ok else "❌", name, detail))


# ── 层 1：纯函数白盒 ────────────────────────────────────────────────────────
def layer1() -> None:
    # 共享夹具：盘上已有的名字（模拟）
    on_disk = {"cg_on_disk_a", "cg_on_disk_b"}

    # ① 幽灵：卡指向一个既不在盘上、也没登记的名字
    v = g.asset_name_violations(
        {"CG-01": "cg_ghost_missing"}, {}, {}, on_disk)
    ck("① ghost", any(x.startswith("① 幽灵资产名") for x in v),
       "命中「① 幽灵资产名」" if v else "漏报：幽灵名竟然通过")

    # ② 登记过期：PLANNED 里的名字其实已在盘上
    v = g.asset_name_violations(
        {"CG-01": "cg_on_disk_a"}, {}, {"cg_on_disk_a": "命名 W-D01"}, on_disk)
    ck("② expired", any("② 拟命名登记过期" in x for x in v),
       "命中「② 登记过期」" if v else "漏报：图已在盘仍挂拟命名")

    # ③ 孤儿：PLANNED 里有名字，但没有任何卡引用它
    v = g.asset_name_violations(
        {"CG-01": "cg_on_disk_a"}, {}, {"cg_nobody_refs": "命名 W-D01"}, on_disk)
    ck("③ orphan", any("③ 孤儿拟命名" in x for x in v),
       "命中「③ 孤儿拟命名」" if v else "漏报：无人引用的拟命名被放过")

    # ④ 无出处锚：有卡引用、也没在盘上，但依据是「随便写的」
    v = g.asset_name_violations(
        {"CG-01": "cg_pending_x"}, {}, {"cg_pending_x": "随便写的"}, on_disk)
    ck("④ noanchor", any("③ 拟命名无依据" in x for x in v),
       "命中「③ 无依据」" if v else "漏报：无出处的拟命名被放过")

    # ⑤ 真·待出图：无图 + 有锚 + 有卡引用 ⇒ ⛔ 不得误伤
    v = g.asset_name_violations(
        {"CG-01": "cg_pending_x"}, {},
        {"cg_pending_x": "命名沿用 P0 投喂单 W-D12（鸦DLC_P0_外发投喂单_20261020.md）"},
        on_disk)
    ck("⑤ good_pending", not v, "合法拟命名未误伤" if not v else "误伤：%s" % v[0][:80])

    # ⑥ 全在盘上、PLANNED 空 ⇒ ⛔ 不得误伤
    v = g.asset_name_violations(
        {"CG-01": "cg_on_disk_a", "CG-02": "cg_on_disk_b"}, {}, {}, on_disk)
    ck("⑥ good_normal", not v, "正常表未误伤" if not v else "误伤：%s" % v[0][:80])

    # ⑦ 反证「③ 孤儿」不是靠 ① 顺带抓到的：名字在盘上也会被孤儿判据单独抓到
    v = g.asset_name_violations(
        {"CG-01": "cg_on_disk_a"}, {}, {"cg_on_disk_b": "命名 W-D01"}, on_disk)
    ck("⑦ orphan_on_disk", any("③ 孤儿拟命名" in x for x in v),
       "盘上名字的孤儿登记也能抓" if v else "漏报：在盘上的孤儿登记被放过")


# ── 层 2：真实仓库实测（含射程自检）────────────────────────────────────────
def layer2() -> None:
    names = g.cg_names_on_disk()
    # 判据 35vm：0 违例 ≠ 扫了 0 个。盘上一个名字都没有时，所有卡都会进 ① ⇒ 会红；
    # 但「集合非空」仍要显式断言 —— 防止有人把 CG_DIR 改错、结果恰好绕过 ①。
    ck("盘上名字集合非空", len(names) >= 50,
       "images/cg/ 命中 %d 个名字（下限 50）" % len(names))
    try:
        g.enforce_asset_names()
        ok, detail = True, "真实仓库 96 张卡全部对得上盘上真名"
    except SystemExit as e:
        ok, detail = False, "真实仓库竟被拦：%s" % str(e).splitlines()[0][:90]
    ck("真实仓库通过", ok, detail)
    ck("PLANNED 与实况一致",
       all(n not in names for n in g.PLANNED),
       "PLANNED %d 条，无一条已在盘上" % len(g.PLANNED))


# ── 层 3：注入式端到端（证明纯函数确实接在生成器路径上）────────────────────
def layer3() -> None:
    saved = dict(g.MAP)
    try:
        g.MAP["CG-02"] = ("cg_nohu_body", "旧名（正名前）")
        try:
            g.enforce_asset_names()
            ck("端到端注入", False, "改回旧名竟通过 —— enforce_asset_names 没接进生成路径")
        except SystemExit as e:
            msg = str(e)
            ck("端到端注入", "CG-02" in msg and "cg_nohu_body" in msg,
               "旧名 cg_nohu_body 被拦且点到 CG-02")
    finally:
        g.MAP.clear()
        g.MAP.update(saved)


def main() -> int:
    layer1()
    layer2()
    layer3()
    w = max(len(n) for _i, n, _d in _rows)
    print("=" * 78)
    for flag, name, detail in _rows:
        print("%s %-*s  %s" % (flag, w, name, detail))
    bad = sum(1 for f, _n, _d in _rows if f == "❌")
    print("=" * 78)
    if bad:
        print("OVERALL: %s  （%d/%d 不符合 —— 资产名校验的牙被拔了）" % (BAD, bad, len(_rows)))
        return 1
    print("OVERALL: %s  （%d/%d 全部符合：4 类滥用全拦 · 2 个合法件不误伤 · 端到端接得通）"
          % (OK, len(_rows), len(_rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
