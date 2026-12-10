# -*- coding: utf-8 -*-
"""
tools/check_kanban_index.py —— 校验看板类文档「自动索引」里的行号是否仍然对得上
============================================================================

为什么需要它
----------------------------------------------------------------------------
`gen_kanban_index.py --write` 生成的索引带行号，但**手工编辑正文之后不重跑**就会腐化
（行号全错、目录失效）。本脚本专门体检「索引里写的行号是否真指向那一章」。

核（四段，任一红即计入错处条数）
----------------------------------------------------------------------------
    ① 行号可达（`verify`）—— 索引标的行号真指向那一章
    ② 章号单调（`check_order`）—— 平行序进基线、新增乱序计 FAIL（判据 35ub·②）
    ③ 索引完备（`check_coverage`）—— 索引有、正文无 = 骗人（拦）；正文有、索引无 = 待重生成（只提示）
    ④ 行数只增不减（`check_rowcount_floor`，判据 35ub·补6）—— 索引表格行数低于
       `tools/kanban_index_rows.json` 冻结的下限即 FAIL（索引被吃掉 ⇒ 导航静默少章）

用法
----------------------------------------------------------------------------
    python tools/check_kanban_index.py              # 校验三份文档（默认）
    python tools/check_kanban_index.py --idempotent # 额外跑一次 --write 验证幂等
    python tools/check_kanban_index.py --update-baseline            # 清账：从 HEAD 冻结两份基线
    python tools/check_kanban_index.py --update-baseline --baseline-worktree  # 同上，但取工作区

退出码
----------------------------------------------------------------------------
    0 = 全部行号正确（且幂等，若加了 --idempotent）
    N = 错处条数（上限 255）。⛔ 验收写 `exit != 0`。

铁律
----------------------------------------------------------------------------
1. ⛔ **不复制任何基线数字**：章节数、条数一律现算现比。
2. ⛔ 只**读**文件（默认模式），不写；`--idempotent` 才调 `gen_kanban_index.py --write`。
3. 判定「行号正确」＝该行以 `## ` 开头且行内含索引里写的章节号；结构块（📜/📑）豁免编号。
"""
import io
import json
import os
import re
import sys
import subprocess
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

# 🔴 2026-10-10 修：Windows GBK 控制台下 print 含 emoji（✅ 等）会
#   `UnicodeEncodeError: 'gbk' codec can't encode character '\u2705'`
#   ⇒ 本工具曾因此 rc=1 被误判为「门禁 FAIL」（实为**工具自身崩溃**，非内容违规）。
#   ⭐ 同款坑已在 `check_clue_semantics.py` 等处踩过 ⇒ 新脚本一律先 reconfigure。
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs", "00_看板与总览")

TARGETS = {
    "开发进度": os.path.join(DOCS, "开发进度.md"),
    "待办清单": os.path.join(DOCS, "待办清单_20260915.md"),
    "历史归档": os.path.join(DOCS, "历史轮次章节_归档_20260929.md"),
}
PY = sys.executable
GEN = os.path.join(ROOT, "tools", "gen_kanban_index.py")

ROW = re.compile(
    # 🔴 2026-10-10 修：`§` 必须是**字面**（原 `§?` 可选 ⇒ 会吞普通表格行，
    #   把 `| — | ✅ 交付（2 个 commit） | — | 9558 |` 误当索引条目报 §—）
    #   现只认两种索引形态：`| §<编号> | …` 或 `| — | …`（无编号结构块）
    r"^\|\s*(?:§(?P<num>[^|]+?)|(?P<dash>—))\s*\|\s*(?P<title>[^|]*?)\s*\|\s*"
    r"(?P<date>[^|]*?)\s*\|\s*(?P<ln>\d+)\s*\|$"
)


_CN = {c: i for i, c in enumerate("零一二三四五六七八九")}
CHAP = re.compile(r"^## ([零一二三四五六七八九十百千]+)、")


def read(path):
    raw = open(path, "rb").read()
    text = raw.decode("utf-8")
    lines = text.split("\n")
    if b"\r\n" in raw:
        lines = [l[:-1] if l.endswith("\r") else l for l in lines]
    return lines


def cn2int(s):
    """中文数字 → int（支持到「千」）。判据 35ub 用，⛔ 不追求通用大数。"""
    total = num = 0
    for ch in s:
        if ch in _CN:
            num = _CN[ch]
        elif ch == "十":
            total += (num or 1) * 10
            num = 0
        elif ch == "百":
            total += (num or 1) * 100
            num = 0
        elif ch == "千":
            total += (num or 1) * 1000
            num = 0
        else:
            return None
    return total + num


BASE_ORDER = os.path.join(ROOT, "tools", "kanban_order_baseline.json")


def _load_order_baseline():
    """已知历史乱序基线：{doc 名: [[前一号, 本章号], …]}。"""
    try:
        with open(BASE_ORDER, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


BASE_ROWS = os.path.join(ROOT, "tools", "kanban_index_rows.json")


def _read_text(path):
    try:
        return open(path, "rb").read().decode("utf-8", "replace")
    except OSError:
        return ""


def _load_rows_baseline():
    """索引行数下限基线：{doc 名: 索引表格行数}（判据 35ub·补6，2026-10-27）。

    ⚠️ 与 `kanban_order_baseline.json` 同一纪律（判据 35ub·补2）：基线只冻结
    **已提交入库**的历史读数，⛔ 别拿工作区现算——并行会话刚追加、尚未提交的
    增量一旦被顺手冻结成「下限」，下一轮它自己就成了合法值。
    """
    try:
        with open(BASE_ROWS, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict):
        return {}
    # `_README` 之类说明键以 `_` 开头 ⇒ 不算文档名
    return {k: v for k, v in d.items() if not str(k).startswith("_") and isinstance(v, int)}


def _count_index_rows_text(text):
    """索引表格行数（⛔ 不依赖索引块标记：顶部精简 ＋ 文末全量合计）。

    判据 35ub·补6 只关心「行数不许变少」，故用全文件口径 ——
    少依赖一个标记字面量，就少一处与 `gen_kanban_index.py` 的双事实源。
    """
    if not text:
        return None
    lines = text.split("\n")
    if "\r\n" in text:
        lines = [l[:-1] if l.endswith("\r") else l for l in lines]
    return sum(1 for l in lines if ROW.match(l.strip()))


def _count_index_rows(path):
    return _count_index_rows_text(_read_text(path))


def check_rowcount_floor(name, path, base=None):
    """🔴 判据 35ub·补6（2026-10-27）：索引**行数只增不减**。

    背景：该断言原先只活在生成器内部（`gen_kanban_index.py:338/361`，同一轮
    「写前 vs 写后」对账）⇒ 两轮之间的流失**谁都不管**：手工删索引行、旧版工具
    回退覆盖、`--append-end` 与重生成交错，都能让文末索引静默少几条，而
    `verify()` 只校验「在册的行号是否还对」——**少掉的行根本不在册**（判据 35vn
    同族：行号对 ≠ 条目齐）。这里把下限跨轮次钉住。

    判定：`cur < base` ⇒ 计 FAIL（1 处）；无基线 ⇒ 只提示不拦（并行期新文档）。
    """
    cur = _count_index_rows(path)
    if cur is None:
        return 0
    ref = (base or {}).get(name)
    if not isinstance(ref, int):
        print("  ℹ️ %-6s 索引行数无下限基线（跑 --update-baseline 冻结；判据 35ub·补6）" % name)
        return 0
    if cur < ref:
        print("  ⛔ %-6s 索引行数减少：%d < 下限 %d（索引被吃掉？判据 35ub·补6）"
              % (name, cur, ref))
        return 1
    print("  ✅ %-6s 索引行数下限通过：%d ≥ %d（只增不减）" % (name, cur, ref))
    return 0


def _read_ref(path, ref="HEAD"):
    """读 git 快照（判据 35ub·补2）：基线只冻结「已提交入库」的历史乱序。

    ⛔ 别用工作区：并行会话刚造成、尚未提交的乱序会被顺手冻结成「历史」，从此豁免。
    """
    rel = os.path.relpath(path, ROOT).replace("\\", "/")
    try:
        r = subprocess.run(["git", "show", "%s:%s" % (ref, rel)], cwd=ROOT,
                           capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return ""
    if r.returncode != 0:
        return ""
    return r.stdout.decode("utf-8", "replace")


def _scan_inversions_text(text):
    """返回 [(行号, 本章号, 前一号), …]（只算 >20 的真章号）。"""
    if not text:
        return []
    lines = text.split("\n")
    if "\r\n" in text:
        lines = [l[:-1] if l.endswith("\r") else l for l in lines]
    prev, bad = None, []
    for i, l in enumerate(lines, 1):
        m = CHAP.match(l)
        if not m:
            continue
        n = cn2int(m.group(1))
        if n is None or n <= 20:
            # 「## 一、起因」这类是**章内小节**（每章都从「一」重开），不是章节号
            continue
        if prev is not None and n <= prev:
            bad.append((i, n, prev))
        prev = n
    return bad


def _scan_inversions(path):
    return _scan_inversions_text(_read_text(path))


def check_order(name, path, baseline=None):
    """🔴 判据 35ub：章号必须单调递增（并行会话「先追加 §875、再追加 §874」这类乱序
    此前只能靠索引行号错位间接暴露，而索引是按出现顺序生成的 ⇒ 乱序**永远不报**）。

    🔴 2026-10-27 升级（判据 35ub ②）：**历史乱序进基线、新增乱序计 FAIL** ——
       基线＝`tools/kanban_order_baseline.json`（按「前一号/本章号」对人，⛔ 不按行号：
       并行会话天天插行，行号每天都在变）。理顺历史后跑 `--update-baseline` 清账。
    """
    bad = _scan_inversions(path)
    known = set()
    for x in (baseline or {}).get(name, []):
        if isinstance(x, (list, tuple)) and len(x) == 2:
            known.add((int(x[0]), int(x[1])))
    new = [b for b in bad if (b[2], b[1]) not in known]
    old = [b for b in bad if (b[2], b[1]) in known]
    stale = known - {(b[2], b[1]) for b in bad}
    if new:
        print("  ⛔ %-6s 新增章号乱序 %d 处（计 FAIL，判据 35ub）" % (name, len(new)))
        for ln, n, p in new[:8]:
            print("      L%d：第 %d 章 出现在第 %d 章之后" % (ln, n, p))
    if old:
        print("  ⚠️ %-6s 已知历史乱序 %d 处（基线豁免；理顺后跑 --update-baseline 清账）"
              % (name, len(old)))
    if stale and not new:
        print("  ℹ️ %-6s 基线里 %d 条已不再出现（可 --update-baseline 清账）" % (name, len(stale)))
    if not bad and not stale:
        print("  ✅ %-6s 章号单调递增" % name)
    return len(new)



def canon_num(s):
    """索引编号 / 章号 → 规范键（'927' 或 '209.4'）。

    🔴 2026-10-27（判据 35vn）：正文与索引对同一章的写法可能不同——`二百〇九·四`／
    `二百零九·四`／`二百零九.四` 三种混用过。⛔ 不做规范化就做集合比对 ⇒ 31 条假「索引有正文无」。
    """
    s = (s or "").strip().replace("〇", "零").replace(" ", "")
    if re.search(r"[0-9A-Za-z]", s):
        # 🔴 35vn 补（2026-10-27）：非中文编号（如伪造的 `CTRL99`）⛔ 不许归一成 0 ——
        #   否则它会混进索引集合、把 floor 拉到 0，造成 13 条假「漏收」。
        return None
    parts = re.split(r"[·・.]", s)
    head_s = re.sub(r"[^零一二三四五六七八九十百千]", "", parts[0])
    if not head_s:
        return None
    head = cn2int(head_s)
    if head is None:
        return None
    if len(parts) == 1:
        return str(head)
    tail = parts[1]
    t2 = cn2int(re.sub(r"[^零一二三四五六七八九十百千]", "", tail)) if tail else None
    return "%d.%s" % (head, t2 if t2 is not None else tail)


def _split_main(key):
    try:
        return int(key.split(".")[0])
    except (ValueError, AttributeError):
        return -1


def check_coverage(name, path):
    """🔴 判据 35vn（2026-10-27）：索引**完备性** —— 行号对了不等于「该有的条目都在」。

    背景：`--append-end` 会把新章追加到**索引块之后**，而索引只有重跑
    `gen_kanban_index.py --write` 才会收它 ⇒ 索引自洽（行号全对）、却**静默漏收新章**。
    本函数做双向集合比对（编号先规范化）：
      · 正文有、索引无 ⇒ 新章未入索引（导航看不见它）
      · 索引有、正文无 ⇒ 索引指向不存在的章（导航骗人）
    ⚠️ 只比对「主号 ≥ 索引里最小的非点号编号」的条目 —— 章内小节（`## 一、`/`## 二十五、`
    每章从「一」重开）不参与，否则假红一片（同 `check_order` 的 n<=20 豁免思路）。
    """
    if not os.path.exists(path):
        return 0
    lines = read(path)
    idx = {}
    for l in lines:
        m = ROW.match(l.strip())
        if not m:
            continue
        num = (m.group("num") or "").strip()
        if not num:
            continue
        k = canon_num(num)
        if k:
            idx.setdefault(k, []).append(int(m.group("ln")))
    body = {}
    title = {}
    for i, l in enumerate(lines, 1):
        if not l.startswith("## "):
            continue
        k = canon_num(l[3:].split("、")[0])
        if k:
            body.setdefault(k, []).append(i)
            title.setdefault(k, l[3:].split("、", 1)[-1].strip())
    mains = [_split_main(k) for k in idx if "." not in k]
    if not idx or not body or not mains:
        print("  ℹ️ %-6s 无编号章节可对（跳过完备性）" % name)
        return 0
    floor = min(mains)
    miss = sorted([k for k in body if _split_main(k) >= floor and k not in idx],
                  key=lambda x: (_split_main(x), x))
    extra = sorted([k for k in idx if _split_main(k) >= floor and k not in body],
                   key=lambda x: (_split_main(x), x))
    bad = 0
    if miss:
        # 🔴 2026-10-27（判据 35vn·①）：**只提示不拦**。理由：新增章节是在索引块之后追加的，
        #    缺口由「下次 `gen_kanban_index.py --write`」即可自愈；而并行会话高频追加 ⇒
        #    若判红会变成「永远红」，正是 35ur 说的「训练人忽略红灯」。真该拦的是**索引骗人**
        #    （指向不存在的章）——那种缺口不会自愈，只能人工修。
        #    ⚠️ 2026-10-27 补（35vn·②）：首条缺口的**标题**要打进这一行——缺口头只报个数时，
        #       阳性对照无法区分「注入造出来的缺口」与「基线本来就有的缺口」（实测踩过：
        #       基线已有漏收 ⇒ 对照里该串恒现 ⇒ 元门禁 ⑤ 假红）。
        _t = (title.get(miss[0], "") or "")[:16]
        print("  ⚠️ %-6s 索引漏收 %d 个正文已有章节（首个：「%s」·重跑 gen_kanban_index.py --write 即可收）"
              % (name, len(miss), _t))
        for k in miss[:40]:
            print("      §%s「%s」见于 L%s，索引里还没有它"
                  % (k, (title.get(k) or "")[:24], body[k][0]))
    if extra:
        print("  ⛔ %-6s 索引有 %d 条指向不存在的章节（判据 35vn）" % (name, len(extra)))
        for k in extra[:8]:
            print("      §%s 索引标 L%s，正文无此章" % (k, idx[k][0]))
        bad += len(extra)
    if not bad:
        print("  ✅ %-6s 索引完备（索引 %d 条，正文主号 ≥%d 的 %d 章全部对得上）"
              % (name, len(idx), floor, len([k for k in body if _split_main(k) >= floor])))
    return bad


def verify(name, path):
    if not os.path.exists(path):
        print("  ⛔ 文件不存在：%s" % os.path.relpath(path, ROOT))
        return 1
    lines = read(path)
    bad = n = 0
    for l in lines:
        m = ROW.match(l.strip())
        if not m:
            continue
        n += 1
        ln = int(m.group("ln"))
        # 「—」＝有意不编号的结构块 ⇒ num 为 None
        num = (m.group("num") or "").strip()
        if ln < 1 or ln > len(lines):
            print("      ⛔ 行号越界 %d（§%s）" % (ln, num))
            bad += 1
            continue
        actual = lines[ln - 1]
        if not num:
            # 🔴 2026-10-10 修：「—」条目＝**索引内的导航行**（指向章节内的 `###` 子节），
            #   其目标行**不是 `## `**（是 `###`）⇒ 只校验行号范围，⛔ 不校验 `## ` 前缀
            #   原实现一律要求 `## ` ⇒ 每次重建索引都会误报 1 条（追查了 4 轮正则才定位）
            continue
        if not actual.startswith("## "):
            print("      ⛔ §%s 标 %d 行，实际是 %r" % (num, ln, actual[:50]))
            bad += 1
            continue
        if num not in actual:
            print("      ⛔ §%s 标 %d 行，该行标题不含此编号：%r" % (num, ln, actual[:50]))
            bad += 1
    flag = "✅" if bad == 0 else "⛔"
    print("  %s %-6s 校验 %3d 条，错 %d 条（共 %d 行）" % (flag, name, n, bad, len(lines)))
    return bad


def main():
    argv = sys.argv[1:]
    idempotent = "--idempotent" in argv
    if "--update-baseline" in argv:
        use_head = "--baseline-worktree" not in argv
        data, note = {}, ("HEAD 快照" if use_head else "工作区（--baseline-worktree）")
        rows_data = {"_README": "看板索引『行数下限』基线（判据 35ub·补6）：每份文档的索引表格行数，"
                                "只增不减。刷新＝python tools/check_kanban_index.py --update-baseline"
                                "（默认取 HEAD 快照，只冻结已提交入库的读数）。"}
        for name, path in TARGETS.items():
            text = _read_ref(path) if use_head else ""
            if not text:
                if use_head:
                    print("  ⚠️ %-6s 读不到 HEAD 版本 ⇒ 退回工作区（判据 35ub·补2）" % name)
                    note = "工作区（HEAD 读取失败）"
                text = _read_text(path)
            inv = [[p, n] for _ln, n, p in _scan_inversions_text(text)]
            if inv:
                data[name] = inv
            # 🔴 判据 35ub·补6：行数下限取「快照 vs 工作区」的**较小值** ——
            #   冻结当下必须自身是绿的（⛔ 写一个当下就红的下限＝自己造红灯）；
            #   两者不一致时把两个读数都打出来，留给下一轮查是「谁少了」。
            n_ref = _count_index_rows_text(text)
            n_wt = _count_index_rows(path)
            cand = [x for x in (n_ref, n_wt) if isinstance(x, int)]
            if not cand:
                continue
            rows_data[name] = min(cand)
            if len(cand) == 2 and cand[0] != cand[1]:
                print("  ⚠️ %-6s 索引行数快照 %d ≠ 工作区 %d ⇒ 下限取 %d"
                      % (name, cand[0], cand[1], min(cand)))
        import wb_io  # 共享写盘层：写完自动回读校验 ＋ 留备份（判据 35ia／35kl，⛔ 别裸 open+replace）
        wb_io.write_checked(BASE_ORDER,
                            json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                            "\n", backup_tag="kanbanorder")
        print("已更新乱序基线（源：%s）：%s ⇒ %s"
              % (note, os.path.relpath(BASE_ORDER, ROOT),
                 "、".join("%s %d 处" % (k, len(v)) for k, v in data.items()) or "无"))
        print("  ⮭ 基线只该冻结「已提交入库」的历史乱序（判据 35ub·补2）")
        wb_io.write_checked(BASE_ROWS,
                            json.dumps(rows_data, ensure_ascii=False, indent=1) + "\n",
                            "\n", backup_tag="kanbanrows")
        print("已更新索引行数下限基线（源：%s）：%s ⇒ %s"
              % (note, os.path.relpath(BASE_ROWS, ROOT),
                 "、".join("%s %d 行" % (k, v) for k, v in rows_data.items()
                          if not str(k).startswith("_")) or "无"))
        return 0
    total = 0
    print("=" * 74)
    print("索引行号校验")
    print("=" * 74)
    order_base = _load_order_baseline()
    rows_base = _load_rows_baseline()
    for name, path in TARGETS.items():
        total += verify(name, path)
        total += check_order(name, path, order_base)
        total += check_coverage(name, path)  # 🔴 35vn：行号对 ≠ 条目齐
        total += check_rowcount_floor(name, path, rows_base)  # 🔴 35ub·补6：行数只增不减

    if idempotent:
        print("\n  --- 幂等检查：再跑一次 gen_kanban_index.py --write ---")
        before = {k: len(read(v)) for k, v in TARGETS.items()}
        subprocess.run([PY, GEN, "--write"], capture_output=True, text=True, cwd=ROOT,
                       encoding="utf-8", errors="replace")
        after = {k: len(read(v)) for k, v in TARGETS.items()}
        for k in before:
            if before[k] == after[k]:
                print("      ✅ %-6s %d 行不变" % (k, after[k]))
            else:
                print("      ⛔ %-6s %d -> %d（增长 %d）" % (k, before[k], after[k], after[k] - before[k]))
                total += 1
        for name, path in TARGETS.items():
            total += verify(name, path)
            total += check_coverage(name, path)

    print("=" * 74)
    print("✅ 索引行号全部正确" if total == 0 else "⛔ 共 %d 处问题" % total)
    print("=" * 74)
    return min(total, 255)


if __name__ == "__main__":
    sys.exit(main())
