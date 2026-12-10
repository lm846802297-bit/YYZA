# -*- coding: utf-8 -*-
"""check_spr_hard_feature.py —— 立绘「设定硬特征」的登记与签收门禁（2026-10-26 新建）。

⭐ 为什么需要本器（判据 35oa 族：流程约束必须落成机器防线）：
   《有翼之暗》里有些角色的**身体特征本身就是伏笔**（野长濑「右手四指、缺无名指」＝终局物证）。
   这类特征一旦画错，**所有既有门禁都查不出** —— 登记面只验「名字注册过／盘上有 PNG」，
   bbox 只验「包围盒对不对」，alpha 只验「有没有透明底」，lint 只验「能不能解析」。
   ⇒ **「立在盘上、挂在剧本里、lint 全绿」与「画面对不对」是两条完全不相交的轴。**

   2026-10-25 实证：`spr_nohu_naganase_01` 上屏于 ch03 两处，门禁全绿，但举起的手**五指俱全**
   （要求右手四指），且指根黏连。见 skill `renpy-multi-system-vn-workflow` §24／§25。

本器做什么（只做「登记纪律」，⛔ 不假装会数手指）：
   ① 读 `design/art-bible/立绘硬特征核对表.csv`（唯一事实源）；
   ② 对表里每一条：资产必须**真实存在于盘上**（不存在 ⇒ 违规，防手抄幽灵条目）；
   ③ 每条必须有**签收状态**且只能是 合格／不合格／已停用／限用／待签收 之一（空值 ⇒ 待签收）；
   ④ 标为「合格」的，**必须**同时写上签收日期与证据（⛔ 不许空口签收）；
   ⑤ 标为「已停用」的，**脚本里必须零实际引用**（否则停用了却还在上屏 ⇒ 违规）；
   ⑥ 标为「合格」的，**脚本里必须至少有一处引用**（签了却没人用 ⇒ WARN，不判红）。
   ⑦ 标为「限用」的（2026-11-01 新档，判据 36al）：**质量不合格但有意保留的少数位置**——
      必须同时满足三条，缺一即违规：
        a) 有签收日期与证据（同合格）；
        b) 证据里必须写明**限定条件**（含「限用于」字样，说清用在哪、有什么限制）；
        c) 证据里必须声明**引用数**（`引用 N 处`），且 N 必须等于脚本实际引用数
           —— 防「限用」被当成后门，从 1 处悄悄扩散到全场。
      ⚠️ 本档⛔ 不是「不合格但想用」的免罪符：它把「有意例外」从**口头默契**变成**可机器复核的登记**。

🔴 退出码语义（判据 35pe/35pd，gate 必须可红）：
     rc=0 ＝ 全部条目合规（PASS）
     rc=1 ＝ 存在违规（明细逐条点名）
     rc=2 ＝ 扫描面为空（表不存在／零条目 ⇒ 判「不可信」，⛔ 不许当绿；判据 35ny）

⚠️ 口径（踩过的坑，⛔ 别退回）：
   ① **必须剥 `#` 注释再数引用**：停用后的 show 行常被注释掉，不剥会把「已停用」误判成「仍在上屏」。
   ② 引用只认 `spr_fit_alpha("字面量")`／`show expression` 两类，**变量调用是静态盲区**，只提示不判红。
   ③ ⛔ **本器不判断「画得像不像」** —— 像素级判定仍需人眼／子代理，本器只保证**该签的签了、签了的真有证据**。
   ④ 「待签收」是**允许**的状态（新图刚落地还没人工过目），⛔ 不判红；但会在汇总里单列提醒。

⛔ 只读：不写盘、不改任何文件。`--table` 仅用于阳性对照（指到沙箱伪造表）。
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

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_GAME = os.path.join(REPO, "YYZA", "game")
DEFAULT_TABLE = os.path.join(REPO, "design", "art-bible", "立绘硬特征核对表.csv")

OK_STATES = ("合格", "不合格", "已停用", "限用", "待签收")
LIMIT_MARK = "限用于"
RE_LIMIT_DECL = re.compile(r"引用\s*(\d+)\s*处")
SPR_DIRS = ("spr", os.path.join("spr", "expr"), os.path.join("spr", "cl"))

RE_CALL = re.compile(r"""spr_fit_alpha\(\s*(?:"([^"]+)"|'([^']+)'|([^)]*))""")
RE_SHOW = re.compile(r"""^\s*show\s+expression\s+([A-Za-z_][A-Za-z0-9_]*)[^\n]*?(?:as\s+\w+)?""", re.M)


def strip_comments(text):
    """剥 `#` 行注释（按引号状态机，⛔ 不能简单 split('#')）。保留行号。"""
    out = []
    for line in text.split("\n"):
        quote = None
        cut = None
        i = 0
        while i < len(line):
            ch = line[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                quote = ch
            elif ch == "#":
                cut = i
                break
            i += 1
        out.append(line if cut is None else line[:cut])
    return "\n".join(out)


def iter_rpy(game):
    for base, _dirs, files in os.walk(game):
        for f in files:
            if f.endswith(".rpy"):
                yield os.path.join(base, f)


def rel(path, game):
    try:
        return os.path.relpath(path, game).replace("\\", "/")
    except ValueError:
        return path


def on_disk(name, game):
    root = os.path.join(game, "images")
    return any(os.path.exists(os.path.join(root, d, name + ".png")) for d in SPR_DIRS)


def main():
    ap = argparse.ArgumentParser(description="立绘设定硬特征：登记与签收门禁")
    ap.add_argument("--game", default=DEFAULT_GAME, help="YYZA/game 目录")
    ap.add_argument("--table", default=DEFAULT_TABLE, help="核对表 CSV 路径")
    ap.add_argument("--max-print", type=int, default=30)
    args = ap.parse_args()

    game = os.path.abspath(args.game)
    table = os.path.abspath(args.table)

    print("=" * 78)
    print("check_spr_hard_feature —— 立绘设定硬特征：登记 × 签收 × 引用一致性")
    print("=" * 78)
    print("表: %s" % table)
    print("游戏目录: %s" % game)

    if not os.path.isdir(game):
        print("❌ 目录不存在: %s" % game)
        return 2
    if not os.path.exists(table):
        print("\n❌ 核对表不存在 ⇒ 扫描面为空，不可信（判据 35ny）")
        print("=" * 78)
        return 2

    rows = []
    with io.open(table, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("资产名", "").strip():
                rows.append(r)

    print("条目: %d" % len(rows))
    if not rows:
        print("\n❌ 核对表零条目 ⇒ 扫描面为空，不可信（判据 35ny）")
        print("=" * 78)
        return 2

    # ---------- 引用面 ----------
    files = sorted(iter_rpy(game))
    refs = {}
    for path in files:
        raw = io.open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
        clean = strip_comments(raw)
        for m in RE_CALL.finditer(clean):
            lit = m.group(1) or m.group(2)
            if not lit:
                continue
            ln = clean.count("\n", 0, m.start()) + 1
            refs.setdefault(lit, []).append("%s:%d" % (rel(path, game), ln))
    print("扫描面: .rpy %d 个 ｜ 立绘引用唯一名 %d 个" % (len(files), len(refs)))

    # ---------- 逐条核 ----------
    bad = []
    waiting = []
    ok_cnt = 0
    off_cnt = 0
    limit_cnt = 0
    for r in rows:
        name = r["资产名"].strip()
        state = (r.get("签收状态") or "").strip()
        date = (r.get("签收日期") or "").strip()
        ev = (r.get("证据") or "").strip()
        feat = (r.get("硬特征") or "").strip()

        if not feat:
            bad.append("%-32s 缺「硬特征」列（⛔ 表格不许留空规格）" % name)
            continue
        if state and state not in OK_STATES:
            bad.append("%-32s 签收状态「%s」不合法（允许：%s）" % (name, state, "／".join(OK_STATES)))
            continue
        if not state:
            state = "待签收"

        if not on_disk(name, game):
            bad.append("%-32s ⛔ 盘上找不到 PNG（幽灵条目，防手抄）" % name)
            continue

        used = len(refs.get(name, []))
        if state == "合格":
            if not date or not ev:
                bad.append("%-32s ⛔ 标「合格」但缺签收日期或证据（⛔ 不许空口签收）" % name)
                continue
            if used == 0:
                print("   ⚠ %-30s 签收了但脚本零引用（WARN，不判红）" % name)
            ok_cnt += 1
        elif state == "已停用":
            if used:
                bad.append("%-32s ⛔ 标「已停用」但脚本仍有 %d 处实际引用（先 %s）"
                           % (name, used, refs[name][0]))
                continue
            off_cnt += 1
        elif state == "限用":
            # ⑦ 限用档：质量不合格但有意保留 ⇒ 必须有日期＋证据＋限定条件＋引用数对账
            if not date or not ev:
                bad.append("%-32s ⛔ 标「限用」但缺签收日期或证据（⛔ 不许空口限用）" % name)
                continue
            if LIMIT_MARK not in ev:
                bad.append("%-32s ⛔ 标「限用」但证据未写明限定条件（须含「%s」）"
                           % (name, LIMIT_MARK))
                continue
            m = RE_LIMIT_DECL.search(ev)
            if not m:
                bad.append("%-32s ⛔ 标「限用」但证据未声明引用数（须写「引用 N 处」）" % name)
                continue
            decl = int(m.group(1))
            if decl != used:
                bad.append("%-32s ⛔ 标「限用」声明引用 %d 处，实际 %d 处（限用越界；先 %s）"
                           % (name, decl, used, refs[name][0] if used else "无引用"))
                continue
            if used == 0:
                print("   ⚠ %-30s 限用了但脚本零引用（WARN，可回收）" % name)
            limit_cnt += 1
        elif state == "不合格":
            if used:
                bad.append("%-32s ⛔ 标「不合格」却仍在上屏 %d 处（%s）" % (name, used, refs[name][0]))
                continue
        else:  # 待签收
            waiting.append("%-32s 待人工目视签收（引用 %d 处）" % (name, used))

    # ---------- 汇总 ----------
    print("\n① 统计")
    print("   合格 %d ｜ 已停用 %d ｜ 限用 %d ｜ 待签收 %d ｜ 违规 %d"
          % (ok_cnt, off_cnt, limit_cnt, len(waiting), len(bad)))

    if waiting:
        print("\n② 待签收（新图未过目，⛔ 不判红，但请尽快补签）: %d" % len(waiting))
        for w in waiting[: args.max_print]:
            print("   · %s" % w)

    if bad:
        print("\n③ 违规: %d" % len(bad))
        for b in bad[: args.max_print]:
            print("   ❌ %s" % b)
        if len(bad) > args.max_print:
            print("   … 其余 %d 条略（--max-print 调整）" % (len(bad) - args.max_print))

    print("\n" + "=" * 78)
    if bad:
        print("OVERALL: FAIL  （违规 %d 条 · 合格 %d · 已停用 %d · 限用 %d · 待签收 %d）"
              % (len(bad), ok_cnt, off_cnt, limit_cnt, len(waiting)))
        print("=" * 78)
        return 1
    print("OVERALL: PASS  （条目 %d · 合格 %d · 已停用 %d · 限用 %d · 待签收 %d · 违规 0）"
          % (len(rows), ok_cnt, off_cnt, limit_cnt, len(waiting)))
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
