#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_archive_refs.py —— 判据 35oq 常驻门禁：被移走的脚本不得被活代码引用。

背景（判据 35oq · 2026-10-20 立）：批量归档/移动脚本后必须复核「活代码对归档物的引用」。
只按文件名前缀/文本 grep 会漏——对目录的引用为 0、命中全是文件名前缀（实测 74 处命中
全是 `tools/_verify_xxx.py` 之类前缀）⇒ 必须扫**调用面**。本器把该判据机器化。

检查面：
  · 归档面：`tools/_archive_bak_*`／`tools/_archive_products_*` 下的 `.py`；
  · 移走清单＝归档面里、`tools/` 根**无同名件**者（副本不算）；
  · 活代码面：`tools/**/*.py`（排除归档区）＋ `YYZA/game/**/*.py|*.rpy`（排除 cache/saves/.trash）；
  · 真调用（行内含 subprocess／os.system／run(／[sys.executable）⇒ FAIL；
    仅文本提及 ⇒ REVIEW 候选（须人工三分：真调用／注释指引／历史叙述）。
  · ⛔ `ctrl_*.py` 对照件从活代码面**排除**：对照件源码本就含注入载荷字符串
    （如 `subprocess.run(...)`＋归档路径），若计入则门禁被自己的对照件永久打红。

射程自检（判据 35ny）：归档目录／被移走清单／活代码面任一为空 ⇒ FAIL
（rc=0 不等于射程里还有东西，⛔ 不许空转判绿）。

🔴 2026-10-25 性能修复（判据 35ss · 主人 m00132「全做」授权）：
  原实现 = `for name in moved: for p in live: open(p).read()` ⇒
  **443 被移走 × 684 活代码 = 303,012 次全文匹配**，累计扫 ~3.9 GB 文本，
  单器实测 66.2s（占全量回归 71.7s 的 92%，＝全项目最慢器，也是「回归太慢」的唯一根因）。
  改为「每文件只读一次 ＋ 词段单趟预筛（**超集**）＋ 命中后才跑原逐行判据」⇒ 实测 **78.81s → 0.23s**（`.py` 面，≈340×）。
  ⛔ 预筛必须**超集（宁多勿漏）**：被移走脚本名全由 `[\\w.-]` 构成 ⇒ 其出现处必完整落在
  **某一个 `[\\w.-]` 连续段**内（不可能跨段）；段内再做「按长度分桶的后缀比对」，
  与原 `name in 段` 等价（含 `xfoo.py` 命中 `foo.py` 这类后缀情形）。
  ✅ 等价性验收：候选集 (name,file)／命中行／真调用数与旧实现**逐位相等**（27／33／0）。

🔴 2026-10-25 射程修复（判据 35su）：本文件 docstring 早已声明活代码面含
  `YYZA/game/**/*.rpy`，但 `_walk()` 写死 `.py` ⇒ 实测 **365 个 `.rpy` 从未被扫描**
  （射程声明 ≠ 射程实现）。现按扩展名参数化：归档面 `.py`、活代码面 `.py + .rpy`。

用法：
    python tools/check_archive_refs.py [--archive-root DIR]... [--live-root DIR]...

退出码：0＝无真调用 ｜ 1＝有真调用（或射程空）｜ 2＝仅提及候选（REVIEW）
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 登记式豁免表（判据 35oq 三分之「历史叙述」类）：name → {why, added}
# ⛔ 只豁免「提及」，**真调用永不豁免**（CALL_PAT 命中先判 FAIL，豁免表管不到）；
# ⛔ 表须可审计：每条带 why＋added，新增豁免须先三分再登记。
EXEMPT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "archive_refs_exempt.json")

# 🔴 判据 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌/🔍 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 2026-11-06 射程修复：归档族名不再写死两族。08:xx 大规模归档整理后
# `_archive_bak_*`／`_archive_products_*` 已整批退役，盘上只剩 `_archive_legacy_checkers_*`
# 与 `probes_archive` ⇒ 旧 glob 两头落空、射程恒空（rc=1 每天照报，器却什么都没查）。
# 改为族前缀通配：任何归档目录（改名前/改名后）都自动进射程，⛔ 不再因改名空转。
ARCHIVE_GLOBS = ("tools/_archive*", "tools/probes_archive")
CALL_PAT = re.compile(r"(subprocess|os\.system|run\s*\(|\[sys\.executable)")
# `_archive` 前缀覆盖全部归档族（含新出现的 legacy_checkers）——活代码面必须把它们排除，
# 否则归档脚本的名字会「自己匹配自己」，把归档内自引用误算成真调用（假红）。
SKIP_DIR_PREFIXES = ("_archive", "probes_archive", "_st_ctrl", "cache", "saves",
                     ".trash", "_bak_game", "_bak_theater", "__pycache__")

# 判据 35su：面按扩展名参数化（此前写死 .py ⇒ .rpy 面恒空）
ARCHIVE_EXTS = (".py",)
LIVE_EXTS = (".py", ".rpy")

# 判据 35ss：词段正则。'.' 与 '-' 必须留在段内——
#   '.' 在 ⇒ `foo.py` 不被拆成 foo／py（拆了名字必漏）；
#   '-' 在 ⇒ `foo-bar.py` 不被拆（同上）。
# ⇒ 被移走脚本名（全由 [\w.-] 构成）出现时必完整落在某一个段内，故「段内后缀比对」是超集。
# ⚠️ `re.ASCII` 必须加：Python 的 `\w` 默认含 CJK 汉字 ⇒ 中文剧本/文档会变成
#    「单个巨段」或海量汉字段，词段扫描白跑一遍（实测 .rpy 面 +3.2s）。
#    被移走脚本名一律 ASCII ⇒ 只在 ASCII 词字符上切段既等价又快（实测降到 0.6s）。
TOKEN_PAT = re.compile(r"[\w.\-]+", re.ASCII)


def _walk(base, exts=ARCHIVE_EXTS):
    out = []
    for dp, dn, fn in os.walk(base):
        # 前缀匹配（归档目录名带日期后缀，精确匹配会漏 ⇒ 归档内自引用被误算进活代码面）
        dn[:] = [d for d in dn if not any(d.startswith(p) for p in SKIP_DIR_PREFIXES)]
        for f in fn:
            if f.endswith(tuple(exts)):
                out.append(os.path.join(dp, f))
    return out


def _resolve_roots(flag, default_globs, default_list):
    if flag:
        return [os.path.abspath(x) for x in flag]
    roots = []
    for g in default_globs:
        for m in glob.glob(os.path.join(ROOT, g)):
            if os.path.isdir(m):
                roots.append(m)
    roots += [os.path.join(ROOT, x) for x in default_list]
    return roots


def _index(moved):
    """预筛索引：名字全集／词干集／按长度分桶（判据 35ss）。"""
    names = sorted(moved)
    moved_set = set(names)
    stems = {}
    for n in names:
        s = n[:-3] if n.endswith(".py") else n
        if len(s) >= 4:                      # 与旧实现一致：short stem 只认全名
            stems[s] = n
    by_len = {}
    for n in names:
        by_len.setdefault(len(n), set()).add(n)
    lens = sorted(by_len, reverse=True)
    return moved_set, stems, set(stems), by_len, lens


def _scan(live, moved, exempt):
    """扫活代码面。返回 (calls, mentions, cand)。

    cand＝预筛后的候选 {(name, 相对路径)}——供等价性验收（与旧实现逐位比对）。
    """
    moved_set, stems, stem_set, by_len, lens = _index(moved)
    calls, mentions, cand = [], [], set()

    for p in live:
        try:
            t = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue

        # ── 预筛：单趟词段扫描（判据 35ss）──
        hit = set()
        for m in TOKEN_PAT.finditer(t):
            seg = m.group()
            if ".py" in seg:
                if seg in moved_set:
                    hit.add(seg)
                else:                        # `name in 段` 等价：任一分桶长度后缀命中
                    n_seg = len(seg)
                    for L in lens:
                        if L > n_seg:
                            continue
                        tail = seg[-L:]
                        if tail in by_len[L]:
                            hit.add(tail)
            if stem_set:
                if seg in stem_set:
                    hit.add(stems[seg])
                elif "-" in seg:             # '-' 是合法词边界（非 \w 非 '.'）⇒ 拆开再比
                    for part in seg.split("-"):
                        if part in stem_set:
                            hit.add(stems[part])
        if not hit:
            continue

        # ── 逐行判据（⛔ 原逻辑原样保留，未做任何放宽）──
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        for name in sorted(hit):
            circ = name[:-3] if name.endswith(".py") else name
            # 词边界匹配（🔴 2026-10-20 修：stem 子串匹配会误伤同名变量——
            #   实测两字符 stem（如某归档件的 stem）命中了 img24／seg18／_g2 等 63 处无关代码 ⇒
            #   词边界＋最短长度 4（短名只认全名 `X.py`）。
            stem_re = None
            if len(circ) >= 4:
                stem_re = re.compile(r"(?<![\w.])" + re.escape(circ) + r"(?![\w.])")
            if name not in t and (stem_re is None or not stem_re.search(t)):
                continue                     # 预筛超集，这里做精确复核
            cand.add((name, rel))
            for i, l in enumerate(t.splitlines(), 1):
                if name in l or (stem_re is not None and stem_re.search(l)):
                    rec = (rel, i, l.strip()[:100])
                    if CALL_PAT.search(l):
                        calls.append((name, rec))        # 真调用：永不豁免
                    elif name not in exempt:
                        mentions.append((name, rec))     # 提及：豁免表管
    return calls, mentions, cand


def main(argv=None):
    ap = argparse.ArgumentParser(description="判据 35oq：被移走脚本的活代码引用门禁")
    ap.add_argument("--archive-root", action="append", default=None)
    ap.add_argument("--live-root", action="append", default=None)
    a = ap.parse_args(argv)

    arch_roots = _resolve_roots(a.archive_root, ARCHIVE_GLOBS, [])
    live_roots = _resolve_roots(a.live_root, [], ["tools", os.path.join("YYZA", "game")])
    tools_root = os.path.join(ROOT, "tools")

    moved = set()
    for r in arch_roots:
        for p in _walk(r, ARCHIVE_EXTS):
            base = os.path.basename(p)
            if not os.path.exists(os.path.join(tools_root, base)):
                moved.add(base)
    live = []
    for r in live_roots:
        if os.path.isdir(r):
            live.extend(_walk(r, LIVE_EXTS))
    # 对照件（ctrl_*.py）是测试夹具，源码含注入载荷 ⇒ 不计入活代码面（见 docstring）
    live = [p for p in set(live) if not os.path.basename(p).startswith("ctrl_")]
    live = sorted(live)

    # ── 射程自检（判据 35ny：rc=0 ≠ 射程里有东西）──
    if not arch_roots:
        print("❌ FAIL —— 未找到归档目录（射程为空：判据 35ny）")
        return 1
    if not moved:
        print("❌ FAIL —— 归档目录内无「被移走」脚本（射程为空：判据 35ny）")
        return 1
    if not live:
        print("❌ FAIL —— 活代码扫描面为空（射程为空：判据 35ny）")
        return 1
    print(f"射程：归档目录 {len(arch_roots)} 个｜被移走脚本 {len(moved)} 个｜活代码文件 {len(live)} 个")

    exempt = set()
    try:
        _d = json.load(open(EXEMPT_FILE, encoding="utf-8"))
        exempt = {k for k, v in _d.items()
                  if isinstance(v, dict) and v.get("active", True)}
    except Exception as _e:
        print(f"⚠️ 豁免表读取失败（按无豁免处理）：{_e!r}")
    print(f"豁免表：{len(exempt)} 条登记（仅豁免提及，真调用永不豁免）")

    calls, mentions, _cand = _scan(live, moved, exempt)

    if calls:
        print(f"❌ FAIL —— 活代码对「被移走脚本」的真调用 {len(calls)} 处（判据 35oq）：")
        for name, (rel, ln, txt) in calls[:20]:
            print(f"   {name} ← {rel}:{ln}: {txt}")
        return 1
    if mentions:
        print(f"🔍 REVIEW —— 无真调用，但有 {len(mentions)} 处文本提及"
              f"（须人工三分：真调用／注释指引／历史叙述）：")
        for name, (rel, ln, txt) in mentions[:15]:
            print(f"   {name} ← {rel}:{ln}: {txt}")
        return 2
    print("✅ PASS —— 被移走脚本零活代码引用")
    return 0


if __name__ == "__main__":
    sys.exit(main())
