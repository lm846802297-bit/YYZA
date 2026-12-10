# -*- coding: utf-8 -*-
"""check_kg_priority.py —— KG 静态条目 priority 下限门禁（2026-10-15 新建）

为什么存在（判据 35gq 的「第五种形态」：已登记的器恒绿 / 规则只被昂贵探针守着）
  `tools/run_probes.py --runtime` 的 iwin_probe 静态断言抓出一条真红灯：
  `brain_knowledge.rpy` 的 `KG_makkato_009`（麦卡托「连环清算」）`"priority": 41`
  —— 低于 `brain_core.rpy` 的排序截断档（`brain_core.rpy:418` 降序排序 ＋
  `:425-426` `budget = ai_config.get("gate_budget", 8)`／`hits[:budget]`），
  会被整条丢弃 ⇒ 该 KG 条目**永不进上下文**（玩家问到「连环清算」拿不到）。
  该红灯自 `d4a48eac`（2026-10-09）起活了 **6 天**，没有任何**已登记**门禁发现：
  已登记的 `tools/check_brain_kg.py` 只查 id 唯一性/必需字段，**全文既无 `sys.exit(`
  也无 `def main(`** ⇒ 恒 rc=0；而守着这条规则的 `run_probes.py` **未登记**、
  且跑到它的断言要起 6 个 Ren'Py 副本（≈2m50s / ≈8.6 GB）。

  本器＝把该规则**下沉成廉价 gate**：一次正则扫静态数据表，⛔ 不必起 Ren'Py。

判据口径（⛔ 单一事实源，判据 35af）
  · 下限阈值**不在此硬编码**：运行时从 `tests/_iwin_probe.py` 的断言原文解析
    （`priority … < N`，当前 N=50）。解析不到、或出现多个不同值 ⇒ 报扫描面异常（判红）。
    ⇒ 探针改阈值时本器自动跟随；两处口径若漂移会被本器的解析断言当场抓住。
  · 只扫**静态数据表** `YYZA/game/systems/ai_brain/brain_knowledge.rpy`。
    ⚠️ `brain_core.rpy` 里 41–44 是**引擎计算型**条目档位（在场者 44／共犯潜力 43／
    二维矩阵·穷举·死者接力 42／覆盖率·W 系列 41）——⛔ 本判据不适用于那些，
    因为它们是运行时算出来的、不经过静态表排序。
  · 扫描面归零（目标文件缺失／条目数 0／阈值解析不到）⇒ 判红（恒绿防线，判据 35id/35ga④）。

用法：python tools/check_kg_priority.py [--selftest]
退出码：0 ＝ 全过；N ＝ 违规条目数 ＋ 扫描面异常数（上限 255）。
"""
import os
import re
import sys

# 编码护栏（2026-10-15 末：本器 print 含 🔴/✅ 等非 GBK 字符，
#   核 B 要求护栏紧贴 import sys 之后——早于 import 会 NameError〔判据 35hk〕）。
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KG_REL = "YYZA/game/systems/ai_brain/brain_knowledge.rpy"
PROBE_REL = "tests/_iwin_probe.py"
MIN_ENTRIES_EXPECTED = 50  # 扫描面下限（实测 101 条；跌破＝数据表被截断/换文件）

ID_RE = re.compile(r'"id"\s*:\s*"([A-Za-z0-9_]+)"')
PR_RE = re.compile(r'"priority"\s*:\s*(\d+)')
THRESH_RE = re.compile(r'priority[^\n]*?<\s*(\d+)')


def parse_threshold(probe_text):
    """从探针断言原文解析下限阈值。返回 (值 or None, 命中的不同值列表)。"""
    vals = sorted({int(m.group(1)) for m in THRESH_RE.finditer(probe_text)})
    if len(vals) == 1:
        return vals[0], vals
    return None, vals


def scan_text(text, minimum):
    """逐行扫静态表：`"priority": N` 归属到**最近一个上文** `"id"`。

    返回 (entries, fails)；entries ＝ [(行号, id or "?", priority)]。
    """
    entries, fails = [], []
    last_id = None
    for i, ln in enumerate(text.split("\n")):
        m_id = ID_RE.search(ln)
        if m_id:
            last_id = m_id.group(1)
        m_pr = PR_RE.search(ln)
        if m_pr:
            pr = int(m_pr.group(1))
            entries.append((i + 1, last_id, pr))
            if pr < minimum:
                fails.append("FAIL %s:%d id=%s priority=%d < %d（会被 gate_budget 排序截断丢弃）"
                             % (KG_REL, i + 1, last_id or "?", pr, minimum))
    return entries, fails


def check(root=None):
    """返回 (rc, 打印行列表)。rc ＝ 违规数 ＋ 扫描面异常数。"""
    root = root or ROOT
    out = []
    kg = os.path.join(root, KG_REL)
    probe = os.path.join(root, PROBE_REL)
    dead = 0

    if not os.path.exists(kg):
        out.append("FAIL 扫描面异常：目标文件不存在 %s" % KG_REL)
        return 1, out
    if not os.path.exists(probe):
        out.append("FAIL 扫描面异常：阈值来源不存在 %s（下限口径无单一事实源）" % PROBE_REL)
        return 1, out

    with open(kg, encoding="utf-8") as f:
        kg_text = f.read()
    with open(probe, encoding="utf-8") as f:
        probe_text = f.read()

    minimum, vals = parse_threshold(probe_text)
    if minimum is None:
        out.append("FAIL 扫描面异常：%s 解析不到唯一 priority 下限（命中值=%s）"
                   % (PROBE_REL, vals))
        dead += 1

    entries, fails = ([], []) if minimum is None else scan_text(kg_text, minimum)
    if minimum is not None:
        if len(entries) == 0:
            out.append("FAIL 扫描面异常：%s 解析到 0 条 priority（规则已空转）" % KG_REL)
            dead += 1
        elif len(entries) < MIN_ENTRIES_EXPECTED:
            out.append("FAIL 扫描面异常：%s 仅解析到 %d 条 priority（<%d，疑数据表被截断）"
                       % (KG_REL, len(entries), MIN_ENTRIES_EXPECTED))
            dead += 1
        out.extend(fails)

        # 🔴 2026-10-26（判据 29ey·补 · 全仓「已解析未断言字段」普查 §三·4／§三·5 落地）：
        #   本器的**全部价值**在「priority < 下限」上；而 `scan_text()` 是「priority 行归属到
        #   最近一个上文 id」⇒ 一条 KG 条目**丢了 priority**（或写成非数字）时正则直接跳过
        #   ⇒ 该条目**永不参与截断检查**，而兜底 `MIN_ENTRIES_EXPECTED = 50` 在 101 条语料上
        #   毫无敏感度（要丢 51 条才响）⇒ 静默漏检一整条。
        #   同理 `id` 写坏（少引号／中文）：priority 会被算给**上一条**，报错行号指错条目。
        #   ⇒ 两条对账判据（都计入「扫描面异常」，rc>0）：
        n_id = len(ID_RE.findall(kg_text))
        if n_id != len(entries):
            out.append("FAIL 扫描面异常：%s 的 id 数（%d）≠ priority 数（%d）"
                       "（有条目缺 priority ⇒ 永不参与下限检查；或 id 写坏 ⇒ 归属错行）"
                       % (KG_REL, n_id, len(entries)))
            dead += 1
        ids = ID_RE.findall(kg_text)
        _bad_id = [i for i in ids if not re.match(r"^KG_[A-Za-z0-9_]+_\d{3}$", i)]
        _dup_id = sorted({i for i in ids if ids.count(i) > 1})
        if _bad_id or _dup_id:
            out.append("FAIL 扫描面异常：%s 的 id 形态不合 `KG_<组>_<三位号>`／有重名"
                       "（形态坏=%s ｜ 重名=%s）⇒ priority 会归属到上一条，报错行号指错条目"
                       % (KG_REL, _bad_id[:3], _dup_id[:3]))
            dead += 1

    if minimum is not None:
        out.append("  扫描面：%s（%d 行／%d 条目）｜下限 %d 来自 %s"
                   % (KG_REL, len(kg_text.split("\n")), len(entries), minimum, PROBE_REL))
        out.append("RESULT: %s（违规 %d ＋ 扫描面异常 %d）"
                   % ("FAIL" if (fails or dead) else "PASS", len(fails), dead))
    return min(len(fails) + dead, 255), out


def _selftest():
    cases = [
        ("干净文本（≥下限）", '"id": "KG_a",\n"priority": 60,\n"id": "KG_b",\n"priority": 50,', 50, 0, 2),
        ("单条 41（本轮真缺陷形态）",
         '"id": "KG_makkato_009",\n"keys": ["连环清算"],\n"priority": 41,', 50, 1, 1),
        ("priority 在 id 之前（归属应为 ?）", '"priority": 41,', 50, 1, 1),
        ("多条违规", '"priority": 41,\n"priority": 30,', 50, 2, 2),
        ("边界 50 不算违规", '"priority": 50,', 50, 0, 1),
        ("空文本⇒0 条目", "", 50, 0, 0),
    ]
    bad = 0
    for name, text, mini, want_fails, want_entries in cases:
        entries, fails = scan_text(text, mini)
        ok = (len(fails) == want_fails and len(entries) == want_entries)
        print("  [%s] %s（fails=%d 期望 %d；entries=%d 期望 %d）"
              % ("OK" if ok else "🔴", name, len(fails), want_fails, len(entries), want_entries))
        bad += 0 if ok else 1
    # 阈值解析
    for probe_text, want, note in [
        ("# KG 条目 priority 不得 < 50（低于默认档会被 gate_budget=8", 50, "注释形态"),
        ('if int(_pm4.group(1)) < 50:', None, "比较式（无 priority 字样⇒解析不到，应报异常）"),
        ("priority < 60\npriority < 50", None, "两处不同值⇒报异常"),
    ]:
        got, vals = parse_threshold(probe_text)
        ok = got == want
        print("  [%s] 阈值解析·%s ⇒ %s（期望 %s；命中值=%s）"
              % ("OK" if ok else "🔴", note, got, want, vals))
        bad += 0 if ok else 1
    # 真实工程只读跑一次
    rc, _ = check()
    print("  [%s] 真实工程实跑 rc=%d（期望 0）" % ("OK" if rc == 0 else "🔴", rc))
    bad += 0 if rc == 0 else 1
    print("  ⇒ selftest %s（%d 例）" % ("全部通过" if not bad else "有 %d 例失败" % bad, len(cases) + 4))
    return bad


def main():
    argv = sys.argv[1:]
    if "--selftest" in argv:
        return min(_selftest(), 255)
    rc, out = check()
    for ln in out:
        print(ln)
    return rc


if __name__ == "__main__":
    sys.exit(main())
