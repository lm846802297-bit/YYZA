#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_cg_decl_consistency.py —— CG 登记注释的「章节标记」与「实际挂点」一致性检查（只读）

为什么要有这个器
----------------------------------------------------------------------------
2026-10-29 抓出一处跨四章的挂错，根因不在剧本、而在**登记注释本身写错了**：
`images.rpy:203` 写的是「第三章 · 回想：雪晨倒在家中的叔叔（原作 L1085）」，
可这张 `cg_nohu_body` 的画面其实是「水边泥岸上俯卧的躯体」＝**远臣倒在鹭之池畔**。
后续 ch03／ch14／ch24 三章的作者（含我自己）都照着这条注释去挂，
结果四处全错、而它真正该在的 ch08／ending_main 反而没挂。

⇒ 登记注释是本项目「图名 ↔ 画面」的唯一书面事实源。它一旦错，
    错误会沿着它扩散到多个章节，且**没有任何门禁会报**（lint 只查未定义 image）。

⚠️ 本项目有**两套编号体系并存**（2026-10-30 实测，⛔ 不可互相换算）
----------------------------------------------------------------------------
  · 《鸦》DLC／密室庄  ⇒ **第N章**（`chapter_title_intro("第三章"…)` 或 `label nohu_chNN_*`）
  · 苍鸦城主线         ⇒ **第N日**（`chapter_title_intro("第三日"…)`）
  · 序／尾声           ⇒ 单独标记，不参与数字比较
「第三日」与「第三章」是不同时间轴上的两件事，⛔ 不能当成同一个数比。

判据（两侧都必须取到证据才判）
----------------------------------------------------------------------------
对每张在 `images.rpy` 里带标记的 CG：
  · A 侧＝**登记声明的标记**（注释里「第X章」→ ('章',X)；「第X日」→ ('日',X)；「序」/「尾声」）
  · B 侧＝**实际挂点所在的标记集合**（按该行之前最近的 `label nohu_chNN_*` /
    `chapter_title_intro` 反查，⛔ 不用文件名）
  · 若 A ∉ B ⇒ 报候选：该图被挂在它声称之外的位置。

⚠️ 三类必须绕开的假阳性（都实测踩过）
----------------------------------------------------------------------------
1. **多章文件**：`nohu_ch00-01.rpy` 同时有第 0 章与第 1 章。按**文件名**取章号会把
   第 1 章的挂点误判成第 0 章（实测报 3 组假阳）⇒ 必须按该行之前最近的 label 反查。
2. **订正注释里的否定式引用**：我先给 `cg_nohu_body` 写了一段
   「原注写『第三章…』——**错的**」，若按「找第一个标记」会把它又解析成第 3 章，
   等于把刚修好的错判回来 ⇒ 含 `订正／原注／原写／曾写／错的` 的行**整段跳过**，
   并**优先采用行内注释**（紧跟名字，最贴切）。
3. **跨体系误比**：主线图登记「第一日」、挂点也在「第一日」⇒ 自洽；
   ⛔ 不能因为「第一日 ≠ 第一章」就报错。

射程（⛔ 不做的事）
----------------------------------------------------------------------------
· ⛔ 不判断「画面到底画了什么」——那要看图，本器只看**书面声明**与**挂点位置**是否自洽；
· ⛔ 不自动改标记：改成哪个要人去读画面与原文（属内容决策）；
· 本器**只报 REVIEW**，不拦退出码 —— 不一致可能是「该图确实跨章复用」的合法情形。

退出码
----------------------------------------------------------------------------
0 = 无候选；1 = 有候选（REVIEW）；2 = 数据源缺失或解析不到任何声明；3 = 环境不满足。
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.environ.get("CGDECL_GAME_ROOT", os.path.join(HERE, "YYZA", "game"))

CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}

# 上方注释里出现这些字样 ⇒ 是「订正/沿革」说明，其中的标记是**被否定的旧说法**，必须跳过
NEG_MARKERS = ("订正", "原注", "——**错", "错的", "原写", "曾写")


def cn2int(s):
    """中文数字（一~二十六）→ int"""
    if s.startswith("十"):
        return 10 + (CN.get(s[1], 0) if len(s) > 1 else 0)
    if "十" in s:
        a, b = s.split("十", 1)
        return CN.get(a, 0) * 10 + (CN.get(b, 0) if b else 0)
    return CN.get(s)


def parse_marker(text):
    """从一段注释里取出章节标记 → ('章', n) / ('日', n) / ('序', 0) / ('尾声', 0) / None"""
    if not text:
        return None
    m = re.search(r"第([一二三四五六七八九十]+)(章|日)", text)
    if m:
        return (m.group(2), cn2int(m.group(1)))
    if re.search(r"尾声", text):
        return ("尾声", 0)
    if re.search(r"序章|序 ·|序·", text):
        return ("序", 0)
    return None


def collect_declared(path):
    """从 images.rpy 收「cg 名 → 声明标记」"""
    if not os.path.exists(path):
        return {}
    lines = open(path, encoding="utf-8").read().split("\n")
    out = {}
    for i, l in enumerate(lines):
        m = re.match(r'\s*"(cg_[a-z0-9_]+)",?\s*(?:#\s*(.*))?$', l)
        if not m:
            continue
        name, inline = m.group(1), (m.group(2) or "")

        mk = parse_marker(inline)          # ① 行内注释优先
        if mk is None:                      # ② 回退到上方紧邻注释（跳过订正/沿革段）
            ups = []
            j = i - 1
            while j >= 0 and lines[j].strip().startswith("#") and len(ups) < 6:
                raw = lines[j].strip().lstrip("#").strip()
                if not any(k in raw for k in NEG_MARKERS):
                    ups.append(raw)
                j -= 1
            mk = parse_marker(" ".join(ups))

        if mk is not None:
            out.setdefault(name, mk)
    return out


def marker_at(path, lineno, cache={}):
    """该行所属的章节标记 → ('章',n) / ('日',n) / ('序',0) / ('尾声',0) / None

    ⚠️ 不用文件名推断（多章文件会错），只看该行之前最近的 label / chapter_title_intro。
    """
    if path not in cache:
        try:
            cache[path] = open(path, encoding="utf-8").read().split("\n")
        except OSError:
            cache[path] = None
    lines = cache[path]
    if lines is None:
        return None

    for i in range(min(lineno, len(lines)) - 1, -1, -1):
        l = lines[i]
        m = re.search(r'chapter_title_intro\(\s*["\']([^"\']+)["\']', l)
        if m:
            mk = parse_marker(m.group(1))
            if mk:
                return mk
        m2 = re.search(r"label\s+nohu_ch(\d+)_", l)
        if m2:
            return ("章", int(m2.group(1)))
    return None


def collect_hooks():
    """cg 名 → [(标记, 文件, 行号)]"""
    occ = {}
    script_dir = os.path.join(GAME, "script")
    files = []
    for dp, _dn, fns in os.walk(script_dir):
        for fn in fns:
            if fn.endswith(".rpy"):
                files.append(os.path.join(dp, fn))
    for fn in os.listdir(GAME):
        if fn.endswith(".rpy"):
            files.append(os.path.join(GAME, fn))

    for p in files:
        try:
            lines = open(p, encoding="utf-8").read().split("\n")
        except OSError:
            continue
        for i, l in enumerate(lines):
            # ⚠️ 2026-10-31 补：必须同时认 `frame_cg_*` 变体。
            #   本项目 376 条 cg 各自动获得 7 个 `_at_<variant>` 别名，
            #   剧本里大量写 `scene frame_cg_xxx_at_ash`（实测 62 处挂点 / 44 个 base）。
            #   ⛔ 只认 `cg_` 开头会把这类挂点整个漏掉 ⇒ 该图的「实际挂点章号」少算，
            #      进而误报「登记章号与挂点不符」（cg_nohu_mercator 就是这样被误报的：
            #      它在 ch16 用的是 frame_cg_nohu_mercator，ch25 才用裸名）。
            m = re.match(
                r"""\s*(?:scene|show)\s+(?:expression\s+)?["']?(?:frame_)?(cg_[a-z0-9_]+)""",
                l,
            )
            if m:
                _name = re.sub(r"_at_(?:ash|gold|frost|dusk|moss|ember|ink|neutral)$",
                               "", m.group(1))
                occ.setdefault(_name, []).append(
                    (marker_at(p, i + 1), os.path.basename(p), i + 1))
    return occ


def fmt(mk):
    if mk is None:
        return "（无标记）"
    kind, n = mk
    return kind if kind in ("序", "尾声") else "%s%d" % (kind, n)


def main():
    decl_path = os.path.join(GAME, "images.rpy")
    if not os.path.exists(decl_path):
        print("数据源缺失：%s" % decl_path)
        return 2

    declared = collect_declared(decl_path)
    if not declared:
        print("未从 images.rpy 解析出任何带标记的登记（结构与预期不符？）")
        return 2

    hooks = collect_hooks()

    print("=" * 78)
    print("CG 登记标记 ↔ 实际挂点 一致性（check_cg_decl_consistency）")
    print("=" * 78)
    print("登记声明 %d 条 ｜ 剧本中被引用的 cg %d 个" % (len(declared), len(hooks)))
    # 体系分布读数（让人一眼看出本器覆盖了哪些体系）
    from collections import Counter
    kc = Counter(k for k, _n in declared.values())
    print("声明体系分布：%s" % "／".join("%s×%d" % (k, v) for k, v in kc.most_common()))

    findings = []
    for name, amk in sorted(declared.items()):
        occ = hooks.get(name, [])
        # 只在**同一体系**内比较（章↔章、日↔日），跨体系不比
        same = [(mk, f, ln) for mk, f, ln in occ if mk and mk[0] == amk[0]]
        if not same:
            continue
        nums = {n for (_k, n), _f, _ln in same}
        if amk[1] not in nums:
            findings.append((name, amk, sorted(nums), same))

    if not findings:
        print("\n✅ 无候选：所有带标记登记的 CG，都只挂在其声称的位置")
        return 0

    print("\n🟡 候选 %d 条（REVIEW · ⛔ 不阻断）\n" % len(findings))
    for name, amk, nums, same in findings:
        print("  %s" % name)
        print("     登记声明：%s" % fmt(amk))
        print("     实际挂点：%s" % "、".join(fmt((amk[0], n)) for n in nums))
        for mk, f, ln in same[:6]:
            print("        %s:%d（%s）" % (f, ln, fmt(mk)))
        if len(same) > 6:
            print("        …共 %d 处" % len(same))
        print("     ⇒ 两者不符。可能是「该图跨章复用」（合法）或「登记标记写错」（会误导后续挂点）。")
        print("       ⚠️ 后者危害大：本项目已发生过一次（cg_nohu_body 原注写「第三章·叔叔」，")
        print("          实际画的是池畔的远臣，导致 ch03/ch14/ch24 三章共四处照错注释挂错）。")
        print()

    print("⇒ 处置：读该 CG 的画面与登记注释，判断是①补登「跨章复用」说明，还是②订正标记。")
    print("   ⛔ 本器不自动改：改成哪个要对着画面与原文定，属内容决策。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
