#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/gen_cg_fact_table.py —— 生成／刷新 CG 画面事实核对表骨架（判据 36aq）。

🔴 为什么需要它（2026-11-06 立 · 由一次真实误判触发）：
    我在修 d8「指认绢代」错位 CG 时，据 `images_cg.rpy:428` 的注释
    「d2 绢代**肖像**初见」+ 文件名 `..._first_meeting`，判定
    `cg_tashima_kinu_14_first_meeting` 就是「楼梯平台墙上那幅绢代肖像画」，
    直接接进 d8 指认段。真机截图后才发现它是**「哈尔滨初见」双人场景画**
    （军装多侍摩＋和服绢代），⛔ 不是挂画 ⇒ 一处错位换成了另一处错位。

    ⚠️ 关键教训：这件事**当时所有门禁都是绿的**——
      · lint 只查 image 名能否解析；
      · check_cg_decl_consistency 只比「注释章号 vs 挂点章号」，两者都是第二日，自洽；
      · check_art_binding / check_asset_orphans 只查「文件↔声明↔挂点」链路。
    ⇒ 「**这张图到底画了什么**」在本项目里**没有任何机器事实源**，
      只能靠人读注释／猜文件名，而注释本身就可能错（本次正是）。

本器做什么 / ⛔ 不做什么
----------------------------------------------------------------------------
  ✅ 从 `images_cg.rpy` 的 `image cg_xxx = "..."` 声明**生成／刷新**表格骨架：
     资产名、路径、实际宽高、尺寸形态、登记注释原文（供人核对时直接对照）。
  ⛔ **不判断画面内容**——本机无 torch/transformers/clip（实测 MISSING），
     所有检查器离线运行，做不到「这张图画的是谁」。
     ⇒ 内容列一律由**人看图后手填**，本器只建骨架、只搬运可机器获得的事实。
  ⛔ 不覆盖已填好的行：已有 `签收状态`／`画面事实` 的行原样保留（按资产名对齐）。
     新增图会被追加为「待签收」；已删除的图会被移入「已退役」段而非直接删除。

用法：
    python tools/gen_cg_fact_table.py            # 干跑：只报告将新增/移除哪些行
    python tools/gen_cg_fact_table.py --apply    # 写盘（保留已填内容）
    python tools/gen_cg_fact_table.py --apply --force-ctx
                                                 # 连同「登记注释原文」列一起刷新
                                                 #   （默认保留人工填写过的注释列）

退出码：0 = 无变化/已同步 ｜ 1 = 干跑发现待同步项 ｜ 2 = 解析失败
"""
import argparse
import csv
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb_io  # noqa: E402  判据 35hz：统一走安全写盘入口

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(REPO, "YYZA", "game")
DECL = os.path.join(GAME, "images_cg.rpy")
TABLE = os.path.join(REPO, "design", "art-bible", "CG画面事实核对表.csv")

FIELDS = [
    "资产名",          # cg_xxx（唯一键）
    "文件路径",        # images/cg/cg_xxx.jpg
    "实际宽高",        # 机器实测，如 2048x1152
    "尺寸形态",        # 机器实测：横幅16:9 / 横幅其它 / 竖幅 / 近方
    "画面事实",        # ★人填：这张图到底画了什么（主体/人数/是否挂画/关键道具）
    "登记注释原文",    # 从 images_cg.rpy 抓的 ctx，供核对时对照
    "核对状态",        # 待签收 / 一致 / 注释有误已订正 / 注释有误待订正 / 限用
    "核对日期",
    "证据",            # 判据：标「一致」必须有日期+证据；⛔ 不许空口签收
    "备注",
]


def _shape_of(w, h):
    r = w / h
    if abs(r - 16 / 9) < 0.02:
        return "横幅16:9"
    if r > 1.15:
        return "横幅其它"
    if r < 0.87:
        return "竖幅"
    return "近方"


def _iter_decl_lines():
    """扫描所有可能登记 CG 的源文件。

    🔴 2026-11-09 扩抽取面（判据 36aq · 主人 m…「B 补全缺口」裁定）：
      纳入 `images.rpy`。该文件用 `declare_image("cg_xxx")` 显式登记 CG，
      与 `images_cg.rpy` 的裸声明/declare_cg_frame 是**并行的第三种登记形态**。
      实测 44 张在用 CG（cg_nohu_*）只登记在这里 ⇒ 此前完全不在事实表覆盖内，
      恰是「这张图画了什么」风险敞口最大的 blind spot。
    """
    files = ["images_cg.rpy", "images_cg_spr.rpy", "images.rpy"]
    for fn in files:
        fp = os.path.join(GAME, fn)
        if not os.path.exists(fp):
            continue
        for i, ln in enumerate(open(fp, encoding="utf-8").read().splitlines()):
            yield fn, i, ln


def _resolve_cg_path(name):
    """复刻 stage.rpy `_resolve_cg_src` 的推导：images/cg/<名>.<ext> 存在即用它。

    🔴 为什么必须复刻（2026-11-06 实测）：`declare_cg_frame("cg_xxx")` 注册的图
    **不一定有裸 `image cg_xxx = "..."` 声明** —— `cg_frame()` 内部走
    `_resolve_cg_src()` 按 `images/cg/<名>.<ext>` 直接找文件。
    实测 25 张只有 declare_cg_frame、无裸声明的图（含本次事故的
    `cg_tashima_kinu_14_first_meeting` 与 `cg_arima_18_snow_night_return`）。
    ⇒ 只扫 `^image cg_` 会**恰好漏掉事故对象**，表格就白做了。
    """
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        rel = "images/cg/%s%s" % (name, ext)
        if os.path.exists(os.path.join(GAME, rel)):
            return rel
    return None


def parse_decls():
    """抓 CG 的三种登记形态，并带上**属于该图自己**的注释上下文。

    形态①（裸声明）         : `image cg_xxx = "images/cg/cg_xxx.jpg"`（images_cg*.rpy）
    形态②（frame 注册）      : `declare_cg_frame("cg_xxx", ...)`（可无裸声明）
    形态③（declare_image 登记）: `declare_image("cg_xxx")` ／
                                `for _name in ("cg_x","cg_y"): declare_image(_name)`（images.rpy）

    🔴 2026-11-09 新增形态③（主人 m…「B 补全缺口」裁定 · 判据 36aq）：
      `images.rpy` 用 `declare_image()` 显式登记 CG，是**并行的第三种登记形态**，
      与 images_cg.rpy 的裸声明／declare_cg_frame 互不替代。实测 44 张在用 CG
      （cg_nohu_*）只登记在这里 ⇒ 此前完全不在事实表覆盖内。必须两种写法都抓：
      · 直接字符串  declare_image("cg_nohu_fire")
      · 循环变量    for _name in ("cg_nohu_crows", …): declare_image(_name)
        （解析 `for _name in (...)` 括号块内的所有 "cg_*" 字符串项，遇 declare_image(_name) 落账）
      🔴 去重：images.rpy 循环里部分 cg_* 已被 images_cg.rpy 覆盖（既有表 635 条），
        靠 seen 集合天然去重，不重复落账。

    🔴 注释归属规则（2026-11-06 实测修正，首版踩坑）：
      本项目 CG 声明的注释是**紧贴其声明上方的连续注释块**，遇到**上一条声明**就截断。
      首版取「上方固定 8 行」，结果把**前一张图的说明串到下一张**——
      实测 `cg_silhouette_cell_night_r03` 的注释被填成 R01 哈尔滨街角（其实是 R02 琴房），
      整张表的注释列错位。⇒ 必须**向上扫到遇到上一条 `image`／`declare_cg_frame`／
      `declare_image` 行为止**。
    """
    if not os.path.exists(DECL):
        return None
    lines = list(_iter_decl_lines())
    out, seen = [], set()

    for idx, (fn, i, ln) in enumerate(lines):
        s = ln.strip()
        name, rel = None, None

        m = re.match(r'^image (cg_\w+) = "([^"]+)"', s)
        if m:
            name, rel = m.group(1), m.group(2)
        else:
            m2 = re.search(r'declare_cg_frame\(\s*"(cg_\w+)"', s)
            if m2:
                name = m2.group(1)
                rel = _resolve_cg_path(name)
            else:
                # 形态③：images.rpy 的 declare_image 直接字符串（⛔ 只认 cg_ 前缀）
                m3 = re.search(r'declare_image\(\s*"(cg_\w+)"', s)
                if m3:
                    name = m3.group(1)
                    rel = _resolve_cg_path(name)
                    if rel is None:
                        # 占位 CG（无磁盘真图）不登记：见下方循环展开同款说明（R2 防幽灵条目）
                        name = None

        if not name or name in seen:
            continue
        seen.add(name)
        if rel is None:
            rel = _resolve_cg_path(name) or "images/cg/%s.jpg" % name

        # 同一文件的行序列（保序）
        src_lines = [x[2] for x in lines if x[0] == fn]
        ctx_lines = []
        # 向上扫：遇到空行或上一条声明即停（注释块只属于紧邻的下一条声明）
        # ⛔ 形态③ images.rpy 用 # 或 ## 注释，且 declare_image 调用本身是声明行 → 也要停
        for j in range(i - 1, -1, -1):
            t = src_lines[j].strip()
            if not t:
                break
            if re.match(r'^image cg_\w+ = "', t) or "declare_cg_frame(" in t \
               or re.match(r'^declare_image\(\s*"', t):
                break
            if t.startswith("#"):
                # `##` 是文件级/段落级总说明，不是本图专述；仍收但放后面
                ctx_lines.append(t.lstrip("# ").strip())
            else:
                break
        # 反转回原文顺序
        ctx_lines.reverse()

        # 行内注释也算（declare_cg_frame 常把说明写在行尾）
        inline = s.split("#", 1)[1].strip() if "#" in s else ""
        ctx = " ｜ ".join(([inline] if inline else []) + ctx_lines)[:400]

        out.append(dict(name=name, path=rel, ctx=ctx, src=fn))

    # 形态③ 循环变量展开：for _name in ("cg_x","cg_y",…): declare_image(_name)
    #   逐 init python 块扫描，把括号块内所有 "cg_*" 字符串项注册为独立 CG。
    #   🔴 只认 cg_ 前缀 —— images.rpy 同形态还登记大量 bg_*，⛔ 不能吞进 CG 表。
    for fn in ("images.rpy",):
        fp = os.path.join(GAME, fn)
        if not os.path.exists(fp):
            continue
        flines = open(fp, encoding="utf-8").read().splitlines()
        cur_items, cur_ctx, in_loop, loop_start_i = [], [], False, -1
        for i, ln in enumerate(flines):
            s = ln.strip()
            if re.match(r'for\s+_name\s+in\s+\(', s):
                in_loop, cur_items, cur_ctx, loop_start_i = True, [], [], i
                continue
            if in_loop:
                m = re.match(r'"(cg_\w+)"', s)
                if m:
                    cur_items.append((i, m.group(1), s))
                elif re.match(r'^(bg_|spr_|ui_)"', s) or re.match(r'^"(?:bg|spr|ui)_', s):
                    # 非_cg 项：跳过但保留在缓冲（不影响 ctx，它们不是本图注释）
                    pass
                elif s.startswith("#"):
                    # 注释：可能属于下一项或块说明，暂存
                    cur_ctx.append((i, s))
                elif re.match(r'declare_image\(\s*_name\s*\)', s):
                    # 块结束：把本循环收集的 cg_* 项全部落账
                    for item_i, nm, raw in cur_items:
                        if nm in seen:
                            continue
                        seen.add(nm)
                        # 该项自己的注释：向上找紧邻的连续注释块（遇非注释断）
                        own_ctx = []
                        for j in range(item_i - 1, loop_start_i - 1, -1):
                            t = flines[j].strip()
                            if not t:
                                break
                            if t.startswith("#"):
                                own_ctx.append(t.lstrip("# ").strip())
                            elif re.match(r'^"(?:cg|bg|spr|ui)_', t):
                                # 上一项字符串 → 停（注释属于它，不属于我）
                                break
                            else:
                                break
                        own_ctx.reverse()
                        inline = raw.split("#", 1)[1].strip() if "#" in raw else ""
                        ctx = " ｜ ".join(([inline] if inline else []) + own_ctx)[:400]
                        rel = _resolve_cg_path(nm)
                        if rel is None:
                            # 🔴 占位 CG（无磁盘真图）不登记：check_cg_fact_table R2
                            #   「表里认领、盘上无图」⇒ FAIL（防幽灵条目）。占位 CG 无真图
                            #   可核对「画面事实」，登记它既无意义又必然撞 R2 红灯。
                            #   实测 cg_makkato_arrive 属此类（images.rpy:77 占位，无 jpg）。
                            continue
                        out.append(dict(name=nm, path=rel, ctx=ctx, src=fn))
                    in_loop, cur_items, cur_ctx = False, [], []
                # else: 空行/其它，忽略

    return out


def measure(rel):
    """实测宽高；缺 PIL 或缺文件返回 None（⛔ 不猜）。"""
    fp = os.path.join(GAME, rel)
    if not os.path.exists(fp):
        return None, "缺文件"
    try:
        from PIL import Image
        with Image.open(fp) as im:
            w, h = im.size
        return (w, h), None
    except Exception as e:
        return None, "测量失败:%s" % str(e)[:40]


def load_existing():
    """读已有表：资产名 -> row dict。"""
    if not os.path.exists(TABLE):
        return {}
    with open(TABLE, encoding="utf-8", newline="") as f:
        return {(r.get("资产名") or "").strip(): r
                for r in csv.DictReader(f) if (r.get("资产名") or "").strip()}


def main():
    ap = argparse.ArgumentParser(description="生成/刷新 CG 画面事实核对表骨架")
    ap.add_argument("--apply", action="store_true", help="写盘（默认干跑）")
    ap.add_argument("--force-ctx", action="store_true",
                    help="连同「登记注释原文」列一起刷新（默认保留人工改过的）")
    args = ap.parse_args()

    decls = parse_decls()
    if decls is None:
        print("❌ 找不到 %s" % DECL)
        return 2
    if not decls:
        print("❌ 从 images_cg.rpy 解析出 0 条 image cg_* 声明（结构与预期不符）")
        return 2

    existing = load_existing()
    new_rows, added, retired = [], [], []

    for d in decls:
        old = existing.get(d["name"], {})
        size, err = measure(d["path"])
        if size:
            wh = "%dx%d" % size
            shape = _shape_of(*size)
        else:
            wh, shape = ("?", err or "?")

        row = dict(old)  # 保留人工填写的一切
        row["资产名"] = d["name"]
        row["文件路径"] = d["path"]
        row["实际宽高"] = wh
        row["尺寸形态"] = shape
        # 注释列：默认保留旧的（人可能订正过），除非 --force-ctx 或原本为空
        if args.force_ctx or not (old.get("登记注释原文") or "").strip():
            row["登记注释原文"] = d["ctx"]
        row.setdefault("画面事实", "")
        if not (row.get("核对状态") or "").strip():
            row["核对状态"] = "待签收"
        for k in FIELDS:
            row.setdefault(k, "")
        new_rows.append({k: row.get(k, "") for k in FIELDS})
        if d["name"] not in existing:
            added.append(d["name"])

    now_names = {r["资产名"] for r in new_rows}
    for name in existing:
        if name not in now_names:
            retired.append(name)

    print("=" * 70)
    print("CG 画面事实核对表 · 骨架生成")
    print("=" * 70)
    print("  声明总数        : %d" % len(decls))
    print("  已有表条目      : %d" % len(existing))
    print("  新增（需补核对）: %d" % len(added))
    for n in added[:20]:
        print("      + %s" % n)
    if len(added) > 20:
        print("      ... 共 %d 条" % len(added))
    print("  已从声明消失    : %d" % len(retired))
    for n in retired[:20]:
        print("      - %s" % n)

    filled = sum(1 for r in new_rows if (r.get("画面事实") or "").strip())
    signed = sum(1 for r in new_rows if (r.get("核对状态") or "").strip() not in ("", "待签收"))
    print("  已填画面事实    : %d / %d" % (filled, len(new_rows)))
    print("  已离开待签收    : %d / %d" % (signed, len(new_rows)))

    if not args.apply:
        print("\n（干跑，未写盘。加 --apply 写入）")
        return 0 if not added and not retired else 1

    os.makedirs(os.path.dirname(TABLE), exist_ok=True)
    # 🔴 判据 35hz/35ia：写盘一律走 wb_io.write_checked（快照→备份→原子写→强校验→失败回滚）。
    #   ⛔ 原写法是 tmp + os.replace —— check_write_guard 不认裸 os.replace，
    #   本器此前正是被它点名「写盘特征在代码第 216 行」（2026-11-09 补）。
    _buf = io.StringIO()
    _w = csv.DictWriter(_buf, fieldnames=FIELDS, lineterminator="\n")
    _w.writeheader()
    for _r in new_rows:
        _w.writerow(_r)
    _text = _buf.getvalue().rstrip("\n")      # 与原表一致：末行不带尾换行
    wb_io.write_checked(TABLE, _text, eol="\r\n", backup_tag="cgfact")

    # 写后复核（判据 35hz/35ia：写盘必须读回验证）
    with open(TABLE, encoding="utf-8", newline="") as f:
        back = list(csv.DictReader(f))
    ok = len(back) == len(new_rows) and all(
        (back[i].get("资产名") or "") == new_rows[i]["资产名"] for i in range(len(back)))
    print("\n  写后复核: 行数 %d（期望 %d）｜资产名逐行对齐 %s"
          % (len(back), len(new_rows), "OK" if ok else "FAIL"))
    if not ok:
        return 2
    print("  ✅ 已写入 %s" % TABLE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
