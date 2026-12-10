# -*- coding: utf-8 -*-
"""
tools/gen_supplement_counts.py —— 施工图 §七「补图清单」计数与章映射生成器（2026-10-18）
================================================================================

为什么要有这个脚本
--------------------------------------------------------------------------------
`docs/02_系统设计/鸦DLC_全篇施工图_20261014.md` §七 的两处计数（§7.0 前言「68 条」／
§7.0 表「待出图 61 条」）是**手抄的派生数字**——实测已漂移两次：
· 2026-10-18 建表时口径 66／61（旧「68 条」是 2026-10-14 的过期口径）；
· 主人裁定「D. 改『合计』为生成式」（m10252「都做吧」）。
⇒ 本脚本把「计数 ＋ `L` → 章 映射」做成**现算并写入 AUTO 块**，消除手抄。

用法
--------------------------------------------------------------------------------
    python tools/gen_supplement_counts.py            # 写入 AUTO 块（幂等；check_gen_drift 用这个）
    python tools/gen_supplement_counts.py --check    # 只比对，不写；有差异 exit 1

退出码
--------------------------------------------------------------------------------
    0 = 写入成功／无差异
    1 = 一致性检查失败（分级漏项／重复／章映射缺口）或 --check 有差异

铁律
--------------------------------------------------------------------------------
1. ⛔ 只改 AUTO 块（`<!-- AUTO-SUPPLEMENT-BEGIN -->` … `-END -->`）——正文行是 R 挂点基线。
2. ⛔ 行尾原样保持（施工图是纯 LF）；走 tools/wb_io.py 的 write_checked。
3. 数字一律**现算**，⛔ 不复制任何基线（判据 35iu 同族）。
4. 「已收口」判据＝条目正文里含 `✅`，或「带反引号素材名且不含『缺』」。
"""
import os
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import wb_io
except Exception:  # pragma: no cover
    wb_io = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLUEPRINT = os.path.join("docs", "02_系统设计", "鸦DLC_全篇施工图_20261014.md")
SCRIPT_DIR = os.path.join("YYZA", "game", "script")

BEGIN = "<!-- AUTO-SUPPLEMENT-BEGIN -->"
END = "<!-- AUTO-SUPPLEMENT-END -->"

SEC7 = re.compile(r"^## 七、")
ITEM = re.compile(r"^\s*[·]\s*\[L(\d+)(?:\s*[–\-~]\s*L?(\d+))?\]\s*(.*)$")
ITEM_CL = re.compile(r"^\s*-\s*【清单】L(\d+)(?:\s*[–\-~]\s*L?(\d+))?\s*(.*)$")
NONL = re.compile(r"^\s*-\s*人物[:：]\s*(.*)$")
TIER = re.compile(r"^\|\s*(?:🔴|🟡|🟢|✅)?\s*(P\d|已收口)\s*\|\s*(\d+)\s*\|(.*)$")
LREF = re.compile(r"L(\d+)(?:\s*[–\-~]\s*L?\d+)?")
CHRANGE = re.compile(r"第(.+?)章\s*＝\s*L(\d+)\s*[–\-~]\s*L(\d+)")
CHROW = re.compile(r"^\|\s*(序|第[一二三四五六七八九十]+章)\s*\|\s*L(\d+)\s*[–\-~]\s*L(\d+)\s*\|")
ASSET = re.compile(r"`[^`]+\.(?:jpg|jpeg|png|webp)`")


def read(path):
    if wb_io:
        return wb_io.read_norm(path)
    raw = open(path, "rb").read()
    return raw.decode("utf-8"), "\n", raw


def section7(text):
    """§七 正文行（⛔ 跳过本生成器自己的 AUTO 块——否则会把块内计数表当成分级表重读）。"""
    lines = text.split("\n")
    out = []
    inside = False
    in_auto = False
    for i, l in enumerate(lines):
        if BEGIN in l:
            in_auto = True
            continue
        if END in l:
            in_auto = False
            continue
        if in_auto:
            continue
        if SEC7.match(l):
            inside = True
            continue
        if inside and l.startswith("## "):
            break
        if inside:
            out.append((i, l))
    return out


def parse_items(sec):
    """→ (items, tier_rows) ; item = {"L": int|None, "range": (lo,hi)|None, "what": str}

    ⛔「已收口」不由本函数猜：以 §7.0 分级表的「✅ 已收口」行 L 号为准（单一事实源），
    再回查条目正文做一致性核对（见 build_block 的 `suspect`）。
    """
    items, tier_rows = [], []
    for _, l in sec:
        m = TIER.match(l)
        if m:
            tier_rows.append((m.group(1), int(m.group(2)),
                              [int(x.group(1)) for x in LREF.finditer(m.group(3))]))
            continue
        m = ITEM.match(l)
        if not m:
            m = ITEM_CL.match(l)
        if m:
            lo = int(m.group(1))
            hi = int(m.group(2)) if m.group(2) else None
            if l.lstrip().startswith("·"):
                what = (m.group(3) or "").strip() or l.split("]", 1)[-1].strip()
            else:
                what = (m.group(3) or "").strip()
            items.append({"L": lo, "range": (lo, hi) if hi else None, "what": what})
            continue
        m = NONL.match(l)
        if m:
            items.append({"L": None, "range": None, "what": m.group(1).strip()})
    return items, tier_rows


def chapters(text=None):
    """→ [(label, lo, hi)]：取自施工图 §六 分章施工表（权威：一章一行 L 区间），
    ⛔ 不回落到「章脚本头注」——实测只有 2 个章脚本写了 L 区间，其余解析不出来。"""
    out = []
    src = text if text is not None else read(BLUEPRINT)[0]
    inside = False
    for l in src.split("\n"):
        if l.startswith("## 六、"):
            inside = True
            continue
        if inside and l.startswith("## "):
            break
        if not inside:
            continue
        m = CHROW.match(l)
        if m:
            out.append((m.group(1), int(m.group(2)), int(m.group(3))))
    return sorted(out, key=lambda x: x[1])


def find_chapter(l, chs):
    for label, lo, hi in chs:
        if lo <= l <= hi:
            return label
    return None


def build_block(text):
    sec = section7(text)
    items, tier_rows = parse_items(sec)
    chs = chapters(text)
    tier_map = {t: sorted(v) for t, _, v in tier_rows}
    closed_set = set(tier_map.get("已收口", []))
    l_items = [i for i in items if i["L"] is not None]
    all_l = sorted(i["L"] for i in l_items)
    closed_items = [i for i in l_items if i["L"] in closed_set]
    pend = sorted(i["L"] for i in l_items if i["L"] not in closed_set)
    # 一致性：分级（含已收口行） vs 明细
    graded = sorted(sum(tier_map.values(), []))
    dup = sorted({x for x in graded if graded.count(x) > 1})
    diff_missing = sorted(set(all_l) - set(graded))
    diff_extra = sorted(set(graded) - set(all_l))

    # 章映射
    mapped = {}
    unmapped = []
    for l in pend:
        c = find_chapter(l, chs)
        if c is None:
            unmapped.append(l)
        mapped[l] = c or "—"

    # 回查：正文带 ✅ 却未列进「已收口」行 ⇒ 疑似漏归类
    suspect = [i["L"] for i in l_items if "✅" in i["what"] and i["L"] not in closed_set]

    counts = {
        "总条目": len(items),
        "带L号": len(l_items),
        "已收口": len(closed_items),
        "待出图": len(pend),
        "P0": len(tier_map.get("P0", [])),
        "P1": len(tier_map.get("P1", [])),
        "P2": len(tier_map.get("P2", [])),
    }
    ok_grade = (not dup) and (not diff_missing) and (not diff_extra) and (not suspect)
    ok_map = not unmapped

    lines = [BEGIN, "", "#### 7.1 计数与章映射（AUTO · `tools/gen_supplement_counts.py` 生成 · ⛔ 勿手改）", ""]
    lines += ["| 项 | 现算 |", "| --- | ---: |"]
    for k in ("总条目", "带L号", "已收口", "待出图", "P0", "P1", "P2"):
        v = counts[k]
        lines.append("| %s | %s%s%s |" % (k, "**" if k == "待出图" else "", v, "**" if k == "待出图" else ""))
    lines.append("| 分级覆盖 | %s |" % ("✅ %d/%d（无漏项／无重复）" % (len(graded), len(all_l)) if ok_grade else "❌ 漏项 %s／越界 %s／重复 %s" % (diff_missing, diff_extra, dup)))
    lines.append("| 章映射 | %s |" % ("✅ %d/%d" % (len(pend) - len(unmapped), len(pend)) if ok_map else "❌ 未映射 %s" % unmapped))
    lines.append("")
    lines.append("| `L` | 章 | 档 | 一眼识别 |")
    lines.append("| --- | --- | --- | --- |")
    tier_of = {}
    for t, _, v in tier_rows:
        for l in v:
            tier_of[l] = t
    by_l = {i["L"]: i for i in l_items}
    for l in pend:
        what = by_l.get(l, {}).get("what", "")
        rng = by_l.get(l, {}).get("range")
        label = "%d–%d" % rng if rng else str(l)
        lines.append("| %s | %s | %s | %s |" % (label, mapped.get(l, "—"), tier_of.get(l, "—"), what.replace("|", "｜")))
    for i in items:
        if i["L"] is None:
            lines.append("| （无 L 号） | — | — | %s |" % i["what"].replace("|", "｜"))
    lines.append("")
    lines.append(END)
    return "\n".join(lines), ok_grade and ok_map, counts


def main():
    # 🔴 判据 36as：⛔ 未知参数不得静默落进「裸跑＝写盘」分支
    guard(("--check", "--help", "-h"))
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check = "--check" in sys.argv[1:]
    text, eol, _ = read(BLUEPRINT)
    block, ok, counts = build_block(text)
    if BEGIN in text and END in text:
        pre = text.split(BEGIN)[0].rstrip("\n")
        post = text.split(END, 1)[1]
        new = pre + "\n" + block + post
    else:
        anchor = "\n## 八、变更记录"
        if anchor not in text:
            print("[gen] ⛔ 找不到插入锚点（## 八、变更记录）")
            return 1
        i = text.index(anchor)
        new = text[:i] + "\n" + block + "\n" + text[i:]
    same = (new == text)
    print("[gen] 总条目 %d ｜ 带L号 %d ｜ 已收口 %d ｜ 待出图 %d ｜ P0/P1/P2 = %d/%d/%d" % (
        counts["总条目"], counts["带L号"], counts["已收口"], counts["待出图"], counts["P0"], counts["P1"], counts["P2"]))
    if not ok:
        print("[gen] ⛔ 一致性检查未过（见块内 ❌ 行）")
    if check:
        print("[gen] --check：%s" % ("✅ 无差异" if same else "❌ AUTO 块需刷新"))
        return 0 if (same and ok) else 1
    if same:
        print("[gen] ✅ 已是最新（幂等）")
        return 0 if ok else 1
    if wb_io:
        wb_io.write_checked(BLUEPRINT, new, eol=eol, backup_tag="gensupp",
                            must_contain=(BEGIN, END))
    else:
        open(BLUEPRINT, "wb").write(new.encode("utf-8"))
    print("[gen] ✅ 已写入 AUTO 块")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
