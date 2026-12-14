#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MEMORY_DETAIL.md 节索引生成器（幂等 · 可重跑）。

用法：
    python tools/gen_memory_index.py            # 生成/刷新索引
    python tools/gen_memory_index.py --check    # 只检查是否过期（不写盘），过期 exit=1

🔴 幂等的正确语义（本版第三稿才做对，前两稿都错在行号基准）：
    索引块**插在文件开头**，因此它**占据真实行号**：文件第 1 个节的实际行号
    ＝ 头部(标题/说明/---) 行数 ＋ 索引块行数 ＋ 节在"无索引正文"中的偏移。
    ⇒ 做法：
        ① `cur_body` ＝ 当前文本**剥掉索引块**后的正文（用于算节序，避免自指）；
        ② `head` ＝ 正文中第一个 `## ` 之前的部分（标题/说明/---），索引块插在其后；
        ③ **显示行号 ＝ len(head) + 1(空行) + 索引块行数 + 节在 cur_body 中相对 head 末行的偏移**；
        ④ 索引块行数依赖行号数字位数 ⇒ **迭代到长度稳定**（实测 2 轮内收敛）。
    ⛔ 错误做法（前两稿）：直接在当前文本上减索引行数，或只算"正文坐标"⇒ 与真实行号差一个索引块长度，
       永远报过期。
"""
import io
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DETAIL = ".workbuddy/memory/MEMORY_DETAIL.md"
BEGIN = "<!-- AUTO-INDEX-BEGIN"
END = "<!-- AUTO-INDEX-END -->"
READ_CAP = 26000


def hint(title):
    for k, v in (
        ("权威", "权威源 / 基准"), ("资产", "资产规格"), ("工程铁律", "工程硬规则"),
        ("UI", "界面归属"), ("改编", "改编口径"), ("图片", "AI 出图"),
        ("配音", "语音合成"), ("审计", "审计记录"), ("原型", "设计原型"),
        ("编码", "编码事故与恢复"), ("瘦身", "历史瘦身存档（⛔ 归档，一般不读）"),
        ("存档", "历史存档（⛔ 归档，一般不读）"), ("裁下", "历史存档（⛔ 归档，一般不读）"),
        ("附录", "附录存档"), ("待点名", "主人点头才动"),
        ("探针", "探针与真机"), ("最易再犯", "高频错误清单"), ("已结", "已结事项"),
    ):
        if k in title:
            return v
    if re.match(r"\d{4}-\d{2}", title):
        return "按日期的历史记录（⛔ 归档）"
    return "—"


def strip_index(txt):
    """剥掉索引块，并**规范化其两侧空行**。

    🔴 幂等关键（第 3 稿踩过）：若只删 `BEGIN..END`，插入时补的空行会**逐轮累积**，
       `len(head)` 每轮都变 ⇒ 永不收敛、每次重建都仍报过期。
       ⇒ 规范形：`<head 去掉尾部空行> + "\\n\\n" + <正文去掉首部空行>`。
    """
    m = re.search(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", txt, re.S)
    if not m:
        return txt, False
    before = txt[:m.start()].rstrip("\n")
    after = txt[m.end():].lstrip("\n")
    return before + "\n\n" + after, True


def assemble(body, block):
    """把索引块插到 head 之后，产出的文本**再经 strip_index 正好还原 body**（幂等）。"""
    lines = body.split("\n")
    first = next((i for i, l in enumerate(lines) if l.startswith("## ")), None)
    if first is None:
        return body
    head_txt = "\n".join(lines[:first])       # 以空行结尾
    rest_txt = "\n".join(lines[first:])
    return head_txt + "\n" + block + rest_txt


def analyze(body):
    """在「无索引正文」中找出 head 与各节。返回 (head_lines, [(标题, 相对 head 末行的偏移, 字符量)])."""
    blines = body.split("\n")
    first = next((i for i, l in enumerate(blines) if l.startswith("## ")), None)
    if first is None:
        return [], []
    head = blines[:first]                       # 索引块插在 head 之后
    hs = [(i, l) for i, l in enumerate(blines) if l.startswith("## ") and "节索引" not in l]
    secs = []
    for k, (i, l) in enumerate(hs):
        e = hs[k + 1][0] if k + 1 < len(hs) else len(blines)
        # 偏移：相对 head 的长度（head 之后紧跟 1 个空行 + 索引块）
        subs = [(j, blines[j][4:].strip())
                for j in range(i + 1, e) if blines[j].startswith("### ")]
        secs.append((l[3:].strip(), i - len(head), len("\n".join(blines[i:e])), subs))
    return head, secs


def render(head, secs, nums, subnums):
    """渲染索引块。

    🔴 行号**不靠公式推算**（推过、错 3 行）：改为由调用方传入
       `nums`/`subnums` —— 它们是**从「组装后的成品文本」里实测出来的真实行号**。
       ⛔ 公式法脆弱：head/索引块/空行的计数稍有偏差就整列偏移；
          实测法**按构造正确**（在成品里找到该标题的行号）。

    ⭐ 子节索引：对 >READ_CAP 的父节，额外列出其 `###` 子节行号——
    因为**父节整体读会被截断，但任一子节都读得完**（实测子节 283–3975 字符）。
    """
    L = ["## 📑 节索引（自动生成 · 按需 Read 用）", "",
         f"共 **{len(secs)}** 节。⭐ **行＝文件实际行号**（`read offset=<行>` 即可）。",
         "⚠️ 标 `需分N次读` 的父节：**改读它的子节**（下方附子节行号），"
         "任一子节都 < 26000 字符、一次读得完。",
         "",
         "| # | 节 | 行 | 字符 | 单次可读 | 用途 |",
         "|:--:|---|--:|--:|:--:|---|"]
    rows = []
    for n, (title, off, size, subs) in enumerate(secs, 1):
        ln = nums.get(title, 0)
        flag = "✅" if size <= READ_CAP else f"⚠️ 需分{-(-size // READ_CAP)}次读"
        L.append(f"| {n} | {title.replace('|', chr(92)+'|')} | {ln} | {size} | {flag} | {hint(title)} |")
        rows.append((title, ln, size))
        if size > READ_CAP and subs:
            L.append(f"| | ↳ **子节**（{len(subs)} 个，逐节读） | | | | |")
            for j, st in subs:
                L.append(f"| | ↳ {st.replace('|', chr(92)+'|')} | {subnums.get(st, 0)} | | ✅ | |")
    L += ["", END, ""]
    return BEGIN + " · 由 tools/gen_memory_index.py 生成，⛔ 勿手改；改动后重跑本脚本 -->\n" + "\n".join(L), rows


def measure(lines):
    """在**成品文本**里实测每个 `##` / `###` 标题的行号（1-based，取首次出现）。"""
    pos = {}
    for i, l in enumerate(lines):
        if l.startswith("## ") and "节索引" not in l:
            pos.setdefault(l[3:].strip(), i + 1)
        elif l.startswith("### "):
            pos.setdefault(l[4:].strip(), i + 1)
    return pos


def build(txt):
    """生成索引块，行号**实测自成品文本**，迭代到不动点（通常 2–3 轮）。

    🔴 为什么不用公式：head / 索引块 / 空行的行数稍有偏差，整列行号就全错
       （本项目实测偏 +3）。⛔ 改用「组装 → 在成品里实测标题行号 → 再组装」，
       行号与最终文件**按构造一致**。
    ⚠️ 组装必须用 `assemble()`（与写盘同一条路径），否则实测的成品 ≠ 落盘成品。
    """
    body, _ = strip_index(txt)
    head, secs = analyze(body)
    nums, subnums = {}, {}
    out, rows = None, None
    for _ in range(8):
        cand, cand_rows = render(head, secs, nums, subnums)
        composed = assemble(body, cand)
        pos = measure(composed.split("\n"))
        new_nums = {t: pos[t] for t, *_ in secs if t in pos}
        new_sub = {}
        for _, _, _, subs in secs:
            for _, st in subs:
                if st in pos:
                    new_sub[st] = pos[st]
        if new_nums == nums and new_sub == subnums:
            return cand, cand_rows
        nums, subnums, out, rows = new_nums, new_sub, cand, cand_rows
    return out, rows


def main():
    # 🔴 判据 36as：⛔ 未知参数不得静默落进「裸跑＝写盘」分支
    guard(("--check", "--help", "-h"))
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check_only = "--check" in sys.argv
    raw = open(DETAIL, "rb").read()
    txt = raw.decode("utf-8")
    body, has_idx = strip_index(txt)
    new_block, rows = build(txt)

    if check_only:
        m = re.search(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", txt, re.S)
        if not m:
            print("索引状态: ⚠️ 不存在")
            return 1
        stale = m.group(0).rstrip("\n") != new_block.rstrip("\n")
        print("索引状态:", "⚠️ 过期（重跑 tools/gen_memory_index.py）" if stale else "✅ 最新")
        return 1 if stale else 0

    head, secs = analyze(body)
    txt2 = assemble(body, new_block)

    shutil.copyfile(DETAIL, DETAIL + ".bak_genindex")
    tmp = DETAIL + ".tmp_genindex"
    with io.open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(txt2)
    os.replace(tmp, DETAIL)

    r2 = open(DETAIL, "rb").read()
    print(f"索引已写入：{len(rows)} 节")
    print(f"  {len(raw)} -> {len(r2)} B | CRLF="
          f"{r2.count(chr(13).encode()+chr(10).encode())} "
          f"FFFD={r2.decode('utf-8').count(chr(0xFFFD))}")

    # 自检：写入后再生成一次，应逐字相同（幂等自证）
    # ⚠️ 必须按字节读（不经 universal newlines 翻译）：本文件正文 CRLF、索引块 LF，
    #    用 open(..., encoding=...) 读会把 CRLF→LF，重算行号整体偏 6 ⇒ 永远假报 ❌（2026-12-14 修）
    txt3 = open(DETAIL, "rb").read().decode("utf-8")
    again, _ = build(txt3)
    same = again.replace("\r\n", "\n").rstrip("\n") == new_block.replace("\r\n", "\n").rstrip("\n")
    print("  幂等自检:", "✅ 一致" if same else "❌ 不一致")

    from collections import defaultdict
    num = defaultdict(list)
    for t, ln, size in rows:
        mm = re.match(r"(§?[〇一二三四五六七八九十百]+[、·]?)", t)
        if mm:
            num[mm.group(1)].append(ln)
    coll = {k: v for k, v in num.items() if len(v) > 1}
    if coll:
        print("\n⚠️ 节号碰撞（历史报告碎片，建议人工归并）：")
        for k, v in sorted(coll.items()):
            print(f"   「{k}」×{len(v)}: " + "; ".join(f"L{x}" for x in v))
    over = [(t, ln, s) for t, ln, s in rows if s > READ_CAP]
    if over:
        print("\n⚠️ 超单次 read 上限的节（读该节需分段）：")
        for t, ln, s in over:
            print(f"   L{ln} {s} 字符  {t[:52]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
