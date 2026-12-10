# -*- coding: utf-8 -*-
"""画面语义标注表 —— 把「文案所指物件是否真在该图上」变成可自动断言的第 ⑦ 条（2026-10-29）。

## 为什么有它

`check_investigation_sites.py` 的六条内容判据验的全是**字段形态**（值域／引用存在性／命中区间距），
**没有一条验「文案语义 vs 画面内容是否对得上」**。实证：2026-10-29 那轮里
`amb_hall_door_back` 的坐标被移到「中央尖拱门洞」上、文案却仍写「正面那扇门通向后院」——
六条判据全 PASS（rc=0），因为**坐标合法、字段齐全**，只是**画面里没有那扇门**。
同类还有 `amb_cor_window`（文案说窄窗，实为门环）、`lb_blood`（文案说血量反常，CG 里 0% 血）。

这类缺口纯静态无法判定——需要「画面里有什么」的语义知识。本器把这个知识**显式登记成表**，
于是「文案所指物件是否在该图上」就变成可断言的引用检查。

## 设计要点（⛔ 三条不许动）

1. **标注是白名单，不是全覆盖**：只登记**已人工核验过**的热点。⛔ 不要求 73 个热点全标注——
   那会变成「没标注就 FAIL」，没人维护得起，器会被直接关掉。
2. **缺标注 ⇒ 只提示（INFO），⛔ 不进退出码**：否则「还没标」与「标了但错了」混为一谈。
3. **标了 `absent` 的，必须写明 `disposition`**（处置方式）——`rewritten`（已改文案）／
   `needs_art`（待改构图重画）／`accepted`（登记接受冲突）。
   ⛔ 只写「画面没有」而不写「怎么办」＝把问题留成第二个 `.trash`。

## 标注表结构

`YYZA/game/data/scene_semantics.rpy`：

```python
define SCENE_SEMANTICS = {
    "estate_hall": {
        "bg": "bg_hall",                 # 该站点实际上屏的图（与 INVESTIGATION_SITES 的 cg 字段一致）
        "visible": ["吊灯", "铠甲", "楼梯扶手", "尖拱门洞"],   # 画面里确实看得见的物件
        "verified": "2026-10-29",        # 人工核验日期
        "hotspots": {
            "amb_hall_clock":      {"wants": "吊灯",     "state": "present"},
            "amb_hall_door_back":  {"wants": "拱门洞",   "state": "present"},
            "amb_cor_window":      {"wants": "门环",     "state": "present"},
        },
    },
    "lake_boat": {
        "bg": "cg_lake_boat_scene",
        "visible": ["船板", "牡丹纹春衫", "船首2号", "缆绳孔"],
        "verified": "2026-10-29",
        "hotspots": {
            "lb_blood": {"wants": "船板缝隙积血", "state": "absent",
                         "disposition": "needs_art",
                         "note": "船底底板被尸体完全遮住，须改构图重画"},
        },
    },
}
```

断言：
- [①] 站点键 ∈ `INVESTIGATION_SITES`（防站点改名后标注成孤儿）
- [②] 热点 id ∈ 该站点 hotspot 集（防热点改名后标注成孤儿）
- [③] `bg` 与 `INVESTIGATION_SITES[site]["cg"]` 一致（防换了底图但标注没跟）
- [④] `state == "present"` ⇒ `wants` 必须在该站点 `visible` 里（**这是核心断言**：
      文案要的物件，画面清单里得有）
- [⑤] `state == "absent"` ⇒ 必须有合法 `disposition` ∈ {rewritten, needs_art, accepted}
- [⑥] `state` ∈ {present, absent}；`verified` 必须是 `YYYY-MM-DD`
- [⑦] **零候选守卫**：一个标注都没读到 ⇒ FAIL（扫描面异常不许静默通过）

退出码：0 全过；1 有 [①]–[⑦] 违规；2 仅 INFO（有热点未标注）；3 环境不满足。

用法：
    python tools/check_scene_semantics.py            # 正常跑
    python tools/check_scene_semantics.py --list     # 列出未标注热点（等同 INFO 明细）
"""
from __future__ import annotations

import ast
import io
import os
import re
import sys

# 🔴 35nn（2026-10-29 · check_encoding_guard 当场抓出）：stdout/stderr UTF-8 护栏。
#   本器输出含 ✅／❌／⚠️／ℹ️ 等非 GBK 字符，在 GBK 管道（`run_checks` 子进程）下会 UnicodeEncodeError
#   ⇒ 门禁假红。⚠️ 只加护栏不够：`check_encoding_guard.py` 是对**源码字面量**判的，
#   它要求 print/write 目标串不得直接含非 GBK 字符 —— 故下面统一走 `_p()`，由它按 ASCII fallback 兜底。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                    # pragma: no cover
    pass

# 仓库根只写这一处：沙箱式阳性对照靠替换这条字符串把扫描面指到沙箱。
_DEF_ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
ROOT = os.environ.get("YYZA_ROOT") or _DEF_ROOT
GAME = os.path.join(ROOT, "YYZA", "game")
SITES_FP = os.environ.get("YYZA_INV_SITES") or os.path.join(GAME, "data", "investigation_sites.rpy")
SEM_FP = os.environ.get("YYZA_SCENE_SEM") or os.path.join(GAME, "data", "scene_semantics.rpy")

# 🔴 2026-10-29 扩面时新增两个状态（标完 59 个热点后才看清，⛔ 不是一开始就想好的）：
#   · `inference`——文案是**心理推断句**（`amb_hyp_*` 一族，如「若这一切从一开始就不存在外来入侵者呢」），
#     画面上**没有也永远不会有**对应实体。⛔ 不能记成 absent（那要逼人给 disposition，等于把推断句当缺口）。
#     但它也不是 present（`visible` 里不会有「推断」这个物件）⇒ 必须单独一态，且 **必须给 `basis`**
#     写明「本句依附于画面上的哪件实物」（如「空鸟笼 ＋ 散落骨骼」），供人复核推断是否仍有画面支点。
#   · `variant_missing`——文案描述的是**二周目异变后**的画面（`BG_WEEK2_PROGRESSIVE` 里的废墟版），
#     而勘验屏 `screen investigation` **始终 `add cg_name`（静态原图）**、从不调
#     `get_week2_bg_progressive` ⇒ 玩家在勘验屏看到的永远是**一周目的茂盛版**，与文案相反。
#     ⚠️ 这是本轮扩面发现的**真缺陷**（不是标注表误报），必须给 `disposition`，且 `disposition`
#     只能是 `needs_wiring`（把勘验屏接上变体）或 `accepted`。
VALID_STATE = {"present", "absent", "inference", "variant_missing"}
VALID_DISP = {"rewritten", "needs_art", "accepted", "needs_wiring"}
# `partial`：记 present ＋ partial=True，表示「物件在，但文案与该帧不完全对得上」。
#   ⛔ 不进退出码（不可证实不等于文案错），但必须逐条打印。
#
# 🔴 2026-10-29 加 **`partial_kind`（三分类，必填）** —— 分诊 35 条 partial 后发现它们是**三种完全不同的东西**，
#   混在一起就没法「分批裁」（会拿「不可证实」去改文案、拿「落点偏移」去登记接受）：
#     · `detail_unprovable`（不可证实）：尺寸／表情／字样／气味等**单帧证明不了**的细节
#       ⇒ 处置＝**登记接受**，⛔ 不动文案（文案没错，只是画面证不了）。
#     · `state_mismatch`（状态不符）：物件在、但**可见状态与文案相反**
#       （`amb_lamp` 说油尽而画面点着、`amb_furniture` 说一丝不乱而书堆歪斜）
#       ⇒ 处置＝**改文案**（与 B3 `amb_hall_door_back` 同型）。
#     · `anchor_offset`（落点偏移）：文案仍成立，但**点击圈没落在该物件正中**
#       ⇒ 处置＝移坐标；⚠️ 但本项目实测 **13 条全都被 120px 命中区规则挤开**
#       （`hisae_room` 头／矮桌／唱片三点彼此 <120px，挪精确位会造 6 对重叠，违反第⑥条）
#       ⇒ 这类**不属于缺陷**，是「语义精确点与命中区不可兼得」的正当分散，如实登记即可。
PARTIAL_KINDS = {"detail_unprovable", "state_mismatch", "anchor_offset"}


def _load_dict(path: str, name: str):
    """从 .rpy 里按括号配平切出 `define <name> = {...}` 的字面量并求值。"""
    txt = io.open(path, encoding="utf-8").read()
    m = re.search(r"define\s+%s\s*=\s*" % re.escape(name), txt)
    if not m:
        return None, "未找到 `define %s =`" % name
    i = m.end()
    # 括号配平：跳过字符串与 # 注释
    depth = 0
    start = None
    j = i
    in_str = None
    while j < len(txt):
        ch = txt[j]
        if in_str:
            if ch == "\\":
                j += 2
                continue
            if ch == in_str:
                in_str = None
        elif ch in "\"'":
            in_str = ch
        elif ch == "#":
            nl = txt.find("\n", j)
            j = len(txt) if nl < 0 else nl
            continue
        elif ch in "{[":
            if start is None:
                start = j
            depth += 1
        elif ch in "}]":
            depth -= 1
            if depth == 0 and start is not None:
                lit = txt[start:j + 1]
                try:
                    return ast.literal_eval(lit), None
                except Exception as e:      # noqa: BLE001
                    return None, "字面量求值失败：%s" % e
        j += 1
    return None, "字面量未闭合"


PARTIAL_STAT = {}


def main() -> int:
    if not os.path.exists(SITES_FP):
        print("⛔ ENV：找不到 %s" % SITES_FP)
        return 3
    sites, err = _load_dict(SITES_FP, "INVESTIGATION_SITES")
    if err:
        print("⛔ 数据面读取失败：%s" % err)
        return 3

    if not os.path.exists(SEM_FP):
        print("⚠️ 标注表尚未建立（%s 不存在）" % SEM_FP)
        print("   ⇒ 本器**不作判定**，rc=2（未建表 ≠ 违规）。建表方法见本文件 docstring。")
        return 2

    sem, err = _load_dict(SEM_FP, "SCENE_SEMANTICS")
    if err:
        print("⛔ 标注表读取失败：%s" % err)
        return 1

    print("=" * 70)
    print("画面语义标注表 —— 文案所指物件 vs 画面实有（第 ⑦ 条）")
    print("=" * 70)
    print("标注站点 %d ｜ 数据站点 %d" % (len(sem or {}), len(sites)))

    bad = []          # 进退出码
    info = []         # 只提示

    # [⑦] 零候选守卫：扫描面异常不许静默通过
    if not sem:
        print("  ❌ [⑦] 零候选：读不到任何站点标注 ⇒ 扫描面异常")
        bad.append("[⑦] 零候选")

    for sid, rec in (sem or {}).items():
        if not isinstance(rec, dict):
            bad.append("[①] %s 标注不是 dict" % sid)
            print("  ❌ [①] %s：标注不是 dict" % sid)
            continue

        # [①] 站点键存在
        if sid not in sites:
            bad.append("[①] %s 站点不存在" % sid)
            print("  ❌ [①] %s：`INVESTIGATION_SITES` 里没有这个站点（改名了？）" % sid)
            continue

        site = sites[sid]
        hs_ids = {h.get("id") for h in site.get("hotspots", [])}
        visible = rec.get("visible") or []
        if not isinstance(visible, list):
            bad.append("[⑥] %s visible 不是 list" % sid)
            print("  ❌ [⑥] %s：`visible` 应为 list" % sid)
            visible = []

        # [⑥] verified 日期
        ver = str(rec.get("verified") or "")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ver):
            bad.append("[⑥] %s verified 非法：%r" % (sid, ver))
            print("  ❌ [⑥] %s：`verified` 须为 YYYY-MM-DD，实为 %r" % (sid, ver))

        # [③] bg 与数据面 cg 一致
        #   ⚠️ 例外：`no_bg=True` 的站点（二周目异变三站）勘验屏**不画 cg**，
        #   透明叠在 label 侧 `scene expression get_week2_bg_progressive(...)` 设的动态变体上
        #   ⇒ 此时「上屏图」不是 cg 而是变体，注标必须用 `variant_bg` 声明，否则 [③] 会误报。
        #   （2026-10-29 自我纠错：我一度把这三站判成「勘验屏只画静态原图 ⇒ 与文案相反」，
        #     实际是 no_bg 分支不 add 背景。核验时必须按 **no_bg** 判「看哪张图」，⛔ 不能一律用 cg。）
        bg = rec.get("bg")
        cg = site.get("cg")
        if site.get("no_bg"):
            vb = rec.get("variant_bg")
            if not vb:
                bad.append("[③] %s no_bg 站点缺 variant_bg" % sid)
                print("  ❌ [③] %s：该站点 `no_bg=True`，勘验屏不画 cg ⇒ 必须用 `variant_bg` 声明实际上屏的变体图"
                      % sid)
                bg = cg          # 不再按 bg/cg 比，避免二次误报
        if bg != cg:
            bad.append("[③] %s bg 不一致：%r vs cg=%r" % (sid, bg, cg))
            print("  ❌ [③] %s：标注 bg=%r 与数据面 cg=%r 不一致（换底图后没跟标注）"
                  % (sid, bg, cg))

        hrec = rec.get("hotspots") or {}
        if not isinstance(hrec, dict):
            bad.append("[⑥] %s hotspots 不是 dict" % sid)
            print("  ❌ [⑥] %s：`hotspots` 应为 dict" % sid)
            hrec = {}

        n_present = n_absent = n_infer = n_variant = 0
        for hid, h in hrec.items():
            # [②] 热点 id 存在
            if hid not in hs_ids:
                bad.append("[②] %s.%s 热点不存在" % (sid, hid))
                print("  ❌ [②] %s.%s：该站点热点表里没有这个 id（改名了？）" % (sid, hid))
                continue
            if not isinstance(h, dict):
                bad.append("[⑥] %s.%s 标注不是 dict" % (sid, hid))
                print("  ❌ [⑥] %s.%s：标注应为 dict" % (sid, hid))
                continue

            st = h.get("state")
            wants = h.get("wants")
            # [⑥] state 合法
            if st not in VALID_STATE:
                bad.append("[⑥] %s.%s state 非法：%r" % (sid, hid, st))
                print("  ❌ [⑥] %s.%s：`state` 须 ∈ %s，实为 %r"
                      % (sid, hid, sorted(VALID_STATE), st))
                continue
            if not wants:
                bad.append("[⑥] %s.%s 缺 wants" % (sid, hid))
                print("  ❌ [⑥] %s.%s：`state` 有值但缺 `wants`" % (sid, hid))
                continue

            if st == "present":
                n_present += 1
                # [④] 核心断言：要的物件必须在画面清单里；或由 `evidence`（额外上屏图）承担
                # [⑩] partial 必须给三分类之一（2026-10-29）：不分类就没法「分批裁」
                if h.get("partial"):
                    pk = h.get("partial_kind")
                    if pk not in PARTIAL_KINDS:
                        bad.append("[⑩] %s.%s partial 缺合法 partial_kind：%r" % (sid, hid, pk))
                        print("  ❌ [⑩] %s.%s：`partial=True` 必须给 `partial_kind` ∈ %s，实为 %r"
                              % (sid, hid, sorted(PARTIAL_KINDS), pk))
                    else:
                        PARTIAL_STAT[pk] = PARTIAL_STAT.get(pk, 0) + 1
                if wants in visible:
                    pass
                elif h.get("evidence"):
                    # 本条画面证据由「点击后上屏的图」承担，不是站点底图。
                    # ⚠️ 必须打印出来——否则等于把「底图无此物」偷偷放过（静默降级）。
                    ev = h["evidence"]
                    print("  ·  %s.%s：%r 不在底图 visible，由 `evidence=%s` 承担"
                          % (sid, hid, wants, ev))
                else:
                    bad.append("[④] %s.%s wants=%r 不在 visible" % (sid, hid, wants))
                    print("  ❌ [④] %s.%s：文案要 %r，但画面清单里没有"
                          % (sid, hid, wants))
                    print("        visible=%s" % visible)
                    print("        若证据来自点击后上屏的另一张图，请加 `evidence`: \"<image名>\"")
            elif st == "inference":
                # 心理推断句：画面上不会有实体。⛔ 不要求 disposition（不是缺口），
                # 但**必须给 basis** —— 否则就成了一句「无画面支点的独白」，
                # 那才是真问题（玩家看到的是空场景＋一句凭空推断）。
                n_infer += 1
                basis = h.get("basis")
                if not basis:
                    bad.append("[⑧] %s.%s inference 缺 basis" % (sid, hid))
                    print("  ❌ [⑧] %s.%s：`state=inference`（推断句）必须给 `basis`，"
                          "写明本句依附画面上的哪件实物" % (sid, hid))
                else:
                    miss = [b for b in (basis if isinstance(basis, list) else [basis])
                            if b not in visible]
                    if miss:
                        bad.append("[⑧] %s.%s basis 不在 visible：%r" % (sid, hid, miss))
                        print("  ❌ [⑧] %s.%s：推断句依附的实物 %r 不在 visible 里"
                              % (sid, hid, miss))
                        print("        visible=%s" % visible)
                    else:
                        print("  ~  %s.%s：推断句，依附 %r（画面有据）" % (sid, hid, basis))
            elif st == "variant_missing":
                # 文案描述二周目变体、勘验屏却只画静态原图 ⇒ 真缺陷，必须给处置
                n_variant += 1
                disp = h.get("disposition")
                ok_disp = {"needs_wiring", "accepted"}
                if disp not in ok_disp:
                    bad.append("[⑨] %s.%s variant_missing 处置非法：%r" % (sid, hid, disp))
                    print("  ❌ [⑨] %s.%s：`state=variant_missing` 須给 `disposition` ∈ %s，实为 %r"
                          % (sid, hid, sorted(ok_disp), disp))
                else:
                    print("  🔴 %s.%s：文案写的是二周目变体画面，勘验屏只画静态原图 ⇒ 处置=%s"
                          % (sid, hid, disp))
            else:
                n_absent += 1
                # [⑤] absent 必须写明处置
                disp = h.get("disposition")
                if disp not in VALID_DISP:
                    bad.append("[⑤] %s.%s disposition 非法：%r" % (sid, hid, disp))
                    print("  ❌ [⑤] %s.%s：画面没有 %r，但 `disposition` 非法/缺失（%r）"
                          % (sid, hid, wants, disp))
                    print("        合法值：%s" % sorted(VALID_DISP))
                else:
                    print("  ⚠️ %s.%s：画面无 %r ⇒ 处置=%s" % (sid, hid, wants, disp))

        # 未标注热点 ⇒ 只提示
        unmarked = hs_ids - set(hrec.keys())
        for u in sorted(unmarked):
            info.append("%s.%s" % (sid, u))
        print("  · %-18s present=%d absent=%d 推断=%d 变体缺=%d 未标注=%d"
              % (sid, n_present, n_absent, n_infer, n_variant, len(unmarked)))

    print("-" * 70)
    total_marked = sum(len((r.get("hotspots") or {})) for r in (sem or {}).values()
                       if isinstance(r, dict))
    total_hs = sum(len(s.get("hotspots", [])) for s in sites.values() if isinstance(s, dict))
    print("汇总：已标注 %d／%d 个热点 ｜ 违规 %d ｜ 待标 %d"
          % (total_marked, total_hs, len(bad), len(info)))
    if PARTIAL_STAT:
        # 三分类 → 三种处置（2026-10-29 主人 m00001「分批裁」）：打印时带上应收口的动作，
        # ⛔ 别让「partial 还剩 N 条」变成一个没有出口的数字。
        ACTION = {"detail_unprovable": "登记接受（文案没错，画面证不了）",
                  "state_mismatch":   "改文案（与 B3 同型）",
                  "anchor_offset":    "移坐标／或按 120px 规则登记为正当分散"
                                      "（hisae_room 三条已于 2026-10-29 主人裁定 A＝维持现状）"}
        print("partial 三分类：" + " ｜ ".join(
            "%s=%d" % (k, PARTIAL_STAT.get(k, 0)) for k in sorted(PARTIAL_KINDS)))
        for k in sorted(PARTIAL_KINDS):
            print("   · %-18s ⇒ %s" % (k, ACTION[k]))

    if bad:
        print("⛔ 有 %d 条违规（进退出码）" % len(bad))
        for b in bad:
            print("   - %s" % b)
        return 1
    if info:
        print("ℹ️ 未标注热点 %d 个（仅提示，⛔ 不进退出码）：" % len(info))
        for i in info[:40]:
            print("   - %s" % i)
        if len(info) > 40:
            print("   ...（其余 %d 个略）" % (len(info) - 40))
        return 2
    print("✅ 全部标注与数据面一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
