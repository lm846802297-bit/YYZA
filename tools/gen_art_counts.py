#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""gen_art_counts.py —— 美术「计数与覆盖」现算生成器（外发包 ＋ 缺口立项表）

背景：两份文档里的「共 N 张」「P0 N 条」等数字长期手抄 ⇒ 与条目数脱节（判据 35nb 族）。
本器把数字改为**现算**并写入 AUTO 块（⛔ 手改无效，重跑即覆盖）：

  · 外发包 `docs/06_美术需求/鸦DLC_野户村篇_外发AI绘图说明包_20261013.md` → 文末「§十 AUTO 块」
      BG（A/B/C 组 ＋ §4.6 起的 BG①…）／CG（编号最大值与连续性）／立绘角色数
      ＋ 覆盖对账（施工图 §7.1 待出图 L 号逐个查本包是否提及）
  · 缺口立项表 `docs/06_美术需求/美术缺口立项表_20261018.md` → 文末「§八 AUTO 块」
      W-D／W-M 条目按优先级计数

用法：
    python tools/gen_art_counts.py            # 写入（幂等：同源必得同产物）
    python tools/gen_art_counts.py --check    # 只比对，不改文件
退出码：0＝一致（或已写入）／1＝--check 发现差异／2＝解析异常
"""

import os
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "docs", "06_美术需求", "鸦DLC_野户村篇_外发AI绘图说明包_20261013.md")
LEDGER = os.path.join(ROOT, "docs", "06_美术需求", "美术缺口立项表_20261018.md")
PLAN = os.path.join(ROOT, "docs", "02_系统设计", "鸦DLC_全篇施工图_20261014.md")

B = "<!-- AUTO-ART-COUNTS-BEGIN -->"
E = "<!-- AUTO-ART-COUNTS-END -->"

PKG_SEC = "## 十、计数与覆盖（AUTO · ⛔ 勿手改）"
LEDGER_SEC = "## 八、计数（AUTO · ⛔ 勿手改）"

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def read(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw.count(b"\r\n"):
        print("⚠️  %s 含 CRLF %d 处（本生成器按纯 LF 处理）" % (os.path.basename(path), raw.count(b"\r\n")))
    return raw.decode("utf-8").replace("\r\n", "\n")


def write(path, text):
    """安全写盘：走 tools/wb_io.py 的 write_checked（快照 → .bak → 原子写 → 强制校验 → 失败回滚）。

    🔴 2026-10-18：本器初版用裸 open().write()，被 `tools/check_write_guard.py` 判为
       「写完不看」（新增违规 1）⇒ 改走 wb_io（判据 35hz/35ia）。
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import wb_io
    wb_io.write_checked(path, text, eol="\n", backup_tag="genart")


def rows(text, prefix):
    """取表格行，返回单元格列表（剥离 ** 与首尾空白）。"""
    pat = re.compile(r"^\|\s*\*{0,2}(" + prefix + r")\*{0,2}\s*\|(.*)\|\s*$", re.M)
    out = []
    for m in pat.finditer(text):
        cells = [c.strip().strip("*").strip() for c in m.group(2).split("|")]
        out.append((m.group(1), cells))
    return out


def prio_of(cells):
    last = cells[-1] if cells else ""
    m = re.search(r"(P[012])", last)
    if m:
        return m.group(1)
    if "待拆" in last:
        return "待拆"
    if "已闭" in last or "闭合" in last:
        return "已闭合"
    return "其它"


def block(title, body):
    return "%s\n\n%s\n\n%s\n%s\n" % (B, title, body, E)


# ---------------------------------------------------------------- 外发包

def strip_block(t):
    """剥掉上一轮写入的 AUTO 块 —— ⛔ 否则块内列出的「未提及 L 号」会在下一轮变成「已提及」，
    计数自我污染（判据 35nb：生成器产物别落进自己的扫描区）。"""
    if B not in t:
        return t
    return t.split(B, 1)[0] + t.split(E, 1)[1]


def plan_items(plan):
    """施工图 §7.1 的「待出图」条目：首列为整数或 `503–523` 形式的范围行（范围算 1 条）。

    🔴 2026-11-09 拆「共用 AUTO 标记」的静默耦合：
      该块由 `tools/gen_supplement_counts.py` **拥有**（它写），本器只许**读**、⛔ 不许写。
      同一块里既有「| 项 | 现算 |」汇总表，也有「待出图 L 清单」表。
      旧写法「首列是数字就算一条」在清单行格式变化时（加粗／`L` 前缀／改分隔符／换列序）
      会**静默返回 0 条** ⇒ 覆盖对账打印「共 0 条／未提及 0」＝ 假绿，且门禁不会红。
      ⇒ 解析后必须与块内 `| 待出图 | **N** |` 现算值交叉校验，不一致就硬失败（⛔ 不静默）。
    """
    BEGIN = "<!-- AUTO-SUPPLEMENT-BEGIN -->"
    END = "<!-- AUTO-SUPPLEMENT-END -->"
    if BEGIN not in plan or END not in plan:
        raise SystemExit("⛔ 施工图缺 §7.1 AUTO 块标记（BEGIN/END）：无法判定待出图条目，⛔ 不静默返回 0")
    seg = plan.split(BEGIN, 1)[1].split(END, 1)[0]

    m = re.search(r"^\|\s*待出图\s*\|\s*\**\s*(\d+)\s*\**\s*\|\s*$", seg, re.M)
    if not m:
        raise SystemExit("⛔ §7.1 AUTO 块缺「待出图 | **N**」现算行：解析口径已失效，⛔ 不静默返回 0")
    declared = int(m.group(1))

    out = []
    for ln in seg.splitlines():
        mm = re.match(r"^\|\s*(?:\*{2})?\s*`?L?\s*(\d+)\s*(?:[–\-~]\s*\d+)?", ln)
        if mm:
            out.append(int(mm.group(1)))

    if len(out) != declared:
        raise SystemExit(
            "⛔ §7.1 待出图口径不一致：现算 %d 条，L 清单解析 %d 条（前几条 %s）。\n"
            "   ⛔ 别调低本器口径凑绿——先查清单行格式是否变了（gen_supplement_counts.build_block 的清单行构造处）。"
            % (declared, len(out), out[:8]))
    return out


def pkg_block(pkg_raw, plan):
    pkg = strip_block(pkg_raw)
    bg_a = len(rows(pkg, r"A\d{2}"))
    bg_b = len(rows(pkg, r"B\d{2}"))
    bg_c = len(rows(pkg, r"C\d{2}"))
    bg_x = len(re.findall(r"^####\s+(?:4\.\d+\.\d+\s+)?BG([" + CIRCLED + r"])", pkg, re.M))
    _cg = set()
    for m in re.finditer(r"^####\s+(?:4\.\d+\.\d+\s+)?CG-(\d+)", pkg, re.M):
        _cg.add(int(m.group(1)))
    for m in re.finditer(r"^\|\s*\*{0,2}CG-(\d+)\*{0,2}\s*\|", pkg, re.M):
        _cg.add(int(m.group(1)))
    cg = sorted(_cg)
    cg_gaps = [n for n in range(1, (max(cg) if cg else 0) + 1) if n not in cg]
    # ⛔ 不出图（审计降级）／✅ 已在位（补登记、本包不重出）：两者都**不增加实交量**
    bg_no = len(re.findall(r"^\|\s*[ABC]\d{2}\s*\|[^\n]*⛔ 不出图", pkg, re.M))
    bg_inplace = len(re.findall(r"^\|\s*[ABC]\d{2}\s*\|[^\n]*✅ 已在位", pkg, re.M))
    # 立绘角色数：§1.x 用 `### 1.1 CH-01`，新增的 §1.8 少年组用 `#### 1.8.1 CH-07`
    # ⇒ 两种层级都要接，且按 CH 号去重（⛔ 不能数标题行，否则子节重复计数）
    chs = len({m.group(1) for m in
               re.finditer(r"^#{3,4}\s+(?:1\.\d+(?:\.\d+)?\s+)?CH-(\d+)", pkg, re.M)})

    # 施工图 §7.1 待出图 L 号（拍点）；本包通常引用「拍点＋2~5 行的逐字行」⇒ 用 ±8 窗口判定
    ls = plan_items(plan)
    miss = [n for n in ls if not any(("L%d" % k) in pkg for k in range(max(1, n - 8), n + 9))]

    lines = [
        "> 重建：`python tools/gen_art_counts.py`｜精确复核：`--check`｜现算源：本文件 ＋ `docs/02_系统设计/鸦DLC_全篇施工图_20261014.md` §7.1",
        "> ⛔ 本块由机器写入，手改无效。",
        "",
        "| 类别 | 数量 | 说明 |",
        "| --- | ---: | --- |",
        "| BG · §3.1 A 组 | %d | 核心必交 |" % bg_a,
        "| BG · §3.2 B 组 | %d | 时段／天气差分 |" % bg_b,
        "| BG · §3.3 C 组 | %d | 场景扩展 |" % bg_c,
        "| BG · §4.6 起新增（BG①…） | %d | 补图批新增底图 |" % bg_x,
        "| BG 小计 | %d | A＋B＋C＋新增 |" % (bg_a + bg_b + bg_c + bg_x),
        "| BG · ⛔ 不出图（2026-10-18 审计降级） | %d | B05~B07：全仓代码零引用 |" % bg_no,
        "| BG · ✅ 已在位（补登记，本包不重出） | %d | villagers 三件 |" % bg_inplace,
        "| CG · 编号最大值 | %d | 编号连续：%s |" % (max(cg) if cg else 0, "✅ 无缺号" if not cg_gaps else "❌ 缺 " + ",".join(map(str, cg_gaps))),
        "| CG · §4.1~4.4（CG-01~CG-50） | %d | 原四批 |" % len([n for n in cg if n <= 50]),
        "| CG · §4.5 P0 十条（CG-51~CG-60） | %d | 2026-10-18 |" % len([n for n in cg if 51 <= n <= 60]),
        "| CG · §4.6 P0 归一补遗（CG-61~CG-66） | %d | 2026-10-18 |" % len([n for n in cg if 61 <= n <= 66]),
        "| CG · §4.7 P1 补图（CG-67~CG-85） | %d | 2026-10-18 |" % len([n for n in cg if 67 <= n <= 85]),
        "| CG · §4.8 P2 补图（CG-86~CG-95） | %d | 2026-10-18 |" % len([n for n in cg if n >= 86]),
        "| CG 小计 | %d | 上列合计 |" % len(cg),
        "| 立绘角色（§一 CH-xx） | %d | 含主角 1／村民 5／少年组 4 |" % chs,
        "",
        "**覆盖对账 · 施工图 §7.1 待出图 `L` 号**：共 **%d** 条，本包文中已提及 **%d** 条，⛔ 完全未提及 **%d** 条。" % (len(ls), len(ls) - len(miss), len(miss)),
        "",
        "> ⚠️ 「文中提及」只是**线索**（提及 ≠ 已有规格条目）；未提及者是**确定**漏项。",
        ">",
        "> ℹ️ **`L` 基线说明**：本包的 §4.5~§4.8 引的是**实际逐字行**，施工图 §7.1 引的是**拍点行**；两者常差 **+3 行**（逐字多在拍点后 2~4 行）。覆盖对账用 **±8 窗口**宽容匹配，故不受该偏移影响。",
        "",
    ]
    if miss:
        lines.append("未提及：")
        lines.append("")
        lines.append("`" + "` `".join("L%d" % n for n in miss) + "`")
        lines.append("")
    return block(PKG_SEC, "\n".join(lines))


# ---------------------------------------------------------------- 立项表

def ledger_block(ledger):
    wd = rows(ledger, r"W-D\d{2}")
    wm = rows(ledger, r"W-M\d{2}")

    def tally(rr):
        d = {}
        for _, cells in rr:
            d[prio_of(cells)] = d.get(prio_of(cells), 0) + 1
        return d

    a, b = tally(wd), tally(wm)

    def row(name, t, total):
        return "| %s | %d | %d | %d | %d | %d |" % (
            name, total, t.get("P0", 0), t.get("P1", 0), t.get("P2", 0),
            total - t.get("P0", 0) - t.get("P1", 0) - t.get("P2", 0))

    lines = [
        "> 重建：`python tools/gen_art_counts.py`｜精确复核：`--check`｜⛔ 本块由机器写入，手改无效。",
        "",
        "| 篇 | 总条目 | P0 | P1 | P2 | 其它／待拆 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        row("鸦 DLC（§2.1 `W-D`）", a, len(wd)),
        row("主游戏（§3.2 `W-M`）", b, len(wm)),
        "| **合计** | **%d** | **%d** | **%d** | **%d** | **%d** |" % (
            len(wd) + len(wm), a.get("P0", 0) + b.get("P0", 0), a.get("P1", 0) + b.get("P1", 0),
            a.get("P2", 0) + b.get("P2", 0),
            (len(wd) - sum(a.get(k, 0) for k in ("P0", "P1", "P2"))) + (len(wm) - sum(b.get(k, 0) for k in ("P0", "P1", "P2")))),
        "",
        "> ⚠️ 优先级以**本表 §2.1／§3.2 的 `优先级` 列为准**；与施工图 §7.1 的 P0/P1/P2 分档若不一致，以本表为准并回改施工图。",
        "",
    ]
    return block(LEDGER_SEC, "\n".join(lines))


# ---------------------------------------------------------------- 主流程

def apply_block(text, new_block):
    """把 AUTO 块写入/替换到位，且**幂等**（同源必得逐字节同产物）。"""
    nb = new_block.rstrip("\n")
    if B in text:
        head = text.split(B, 1)[0]
        tail = text.split(E, 1)[1]
    else:
        head = text.rstrip("\n") + "\n\n---\n\n"
        tail = ""
    head = head.rstrip("\n")
    tail = tail.strip("\n")
    out = head + "\n\n" + nb + ("\n\n" + tail if tail else "")
    return out.rstrip("\n") + "\n"


def main():
    # 🔴 判据 36as：⛔ 未知参数不得静默落进「裸跑＝写盘」分支
    guard(("--check", "--help", "-h"))
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check = "--check" in sys.argv
    pkg, ledger, plan = read(PKG), read(LEDGER), read(PLAN)
    jobs = [(PKG, pkg, pkg_block(pkg, plan)), (LEDGER, ledger, ledger_block(ledger))]

    problems = 0
    for path, old, nb in jobs:
        new = apply_block(old, nb)
        name = os.path.basename(path)
        if old == new:
            print("✅ %-52s 无差异" % name)
            continue
        problems += 1
        if check:
            print("❌ %-52s 需重跑（AUTO 块与现算不一致）" % name)
        else:
            write(path, new)
            print("✍️  %-52s 已写入 AUTO 块（%d→%d 字符）" % (name, len(old), len(new)))

    # 解析自证
    _cg = set()
    for m in re.finditer(r"^####\s+(?:4\.\d+\.\d+\s+)?CG-(\d+)", pkg, re.M):
        _cg.add(int(m.group(1)))
    for m in re.finditer(r"^\|\s*\*{0,2}CG-(\d+)\*{0,2}\s*\|", pkg, re.M):
        _cg.add(int(m.group(1)))
    cg = sorted(_cg)
    print("   外发包：CG %d 张（最大编号 CG-%02d）｜BG A/B/C＝%d/%d/%d｜立绘 CH＝%d 个" % (
        len(cg), max(cg) if cg else 0,
        len(rows(pkg, r"A\d{2}")), len(rows(pkg, r"B\d{2}")), len(rows(pkg, r"C\d{2}")),
        len({m.group(1) for m in
             re.finditer(r"^#{3,4}\s+(?:1\.\d+(?:\.\d+)?\s+)?CH-(\d+)", pkg, re.M)})))
    print("   立项表：W-D %d 条｜W-M %d 条" % (len(rows(ledger, r"W-D\d{2}")), len(rows(ledger, r"W-M\d{2}"))))

    if check and problems:
        print("\n--check：❌ %d 个产物与现算不一致 ⇒ 跑 `python tools/gen_art_counts.py` 重写" % problems)
        return 1
    print("\n--check：✅ 无差异" if check else "\n✅ 完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
