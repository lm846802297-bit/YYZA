#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""mem_sink.py —— 常驻版「并发安全记忆落库器」（2026-10-27 · 判据 35uj/35uk 副产物）

为什么要有它
------------
2026-10-27 落两条判据（35uj／35uk）时，`MEMORY.md` 与 `MEMORY_DETAIL.md` 正被**另一个
会话每 1–2 分钟整文件重写**（字符数在它手上来回 9,205→8,882→8,883）。那一轮我现写了
一次性脚本 `tools/_tmp_apply_judges.py` ＋ 外层重试壳 `tools/_tmp_apply_loop.sh`，
踩到三件事，每件都值得焊进工具：

  ① **静默窗口根本等不到**：原脚本「等 180s 静默再写」，可并发会话写得更勤 ⇒ 永远等不到。
     正解＝**短静默（默认 40s）＋ 外层重试**，拿到一个窗口就写，写完立刻自校。
  ② **原文精确匹配式锚点在并发下必失败**：想「把 35uh 那行压短」时，原文在 1 分钟内被改过；
     正解＝**按行首编号整行替换**（`^- 35xx｜`），只要编号还在就能定位。
  ③ **新节追加点不是「附录之前」**：并行会话自己也是追加到**文件末尾**
     （实测 `## §35ui` 加在 `## §附录·宪法 17 条速查` 之后）⇒ 按「附录前」插会失败。

它还替你把记忆文件的两条硬规矩做成硬闸：
  · MEMORY.md **≤ 9,400 字符**且**余量 ≥ 600**（写入规范⑧：余量<600 即触发下沉）——
    落了新索引行还想塞满 ⇒ 直接 rc=5 让你先给下沉条目；
  · 判据行形态 `- 35xx｜硬话（DETAIL §35xx）`、正文节形态 `## §35xx｜标题`。

用法
----
    python tools/mem_sink.py --check                 # 只体检（静默窗口／编号占用／字符余量），不写盘
    python tools/mem_sink.py --spec spec.json        # 落库（默认静默 40s；不够就 rc=3 让你重试）
    python tools/mem_sink.py --spec spec.json --retry 20   # 自带重试壳（每次 15s，只对 rc=3 重试）
    python tools/mem_sink.py --spec spec.json --dry  # 只演算并打印将要写的内容，不落盘
    python tools/mem_sink.py --selftest              # 自证：临时沙箱里跑五种情形，⛔ 不碰真记忆文件

spec.json 格式
--------------
    {
      "ids": [
        {"id": "35vx", "title": "标题", "group": "**协作/提交**",
         "index": "- 35vx｜一句硬话（DETAIL §35vx）",
         "body": "### 一、病症 …\\n\\n### 二、判据 …"}
      ],
      "sink": [
        {"id": "35vk", "line": "- 35vk｜更短的硬话（DETAIL §35vk）"}
      ]
    }
  · `ids`  ＝ 新增判据：MEMORY 插入索引行 ＋ DETAIL 末尾追加正文节；
  · `sink` ＝ 下沉已有判据：把 MEMORY 里 `- <id>｜…` 整行替换成 `line`（⛔ 不动 DETAIL 硬话全文）。

退出码
------
    0  落库成功且写后自校通过
    1  用法／spec 错误
    2  ⛔ 编号已被占用（并发抢号或重复落库）——本器拒绝写盘
    3  ⏳ 并发会话在途（文件 N 秒前刚被写）——重试即可，⛔ 不是失败
    4  结构前置断言失败（分组标题缺失/不唯一、DETAIL 已有同名节）
    5  ⛔ MEMORY.md 余量不足（<600）——先补 sink 条目或精简
"""
import argparse
import io
import json
import os
import re
import shutil
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import wb_io  # noqa: E402
# 🔴 2026-10-30 加：收尾清理一律走 cleanup_safe（判据 35xo / 35tw）。
#    本机实测（3/3）：`shutil.rmtree(p, ignore_errors=True)` 在桌面端 audit hook
#    拦截时**仍会抛 PermissionError** —— 因为异常发生在 `sys.audit` 钩子里，
#    早于 `ignore_errors` 的处理；而它写在 `finally:` 里 ⇒ 会把**已经算好的
#    7/7 结果整个作废**，外部只看到 traceback（元门禁第 ⑥ 段因此长期假红）。
#    ⚠️ 粘连坑：目录里有内容时更稳复现（空目录常侥幸通过，⛔ 别用空目录试）。
try:
    from safe_rmtree import cleanup_safe  # noqa: E402
except Exception:                       # noqa: BLE001
    def cleanup_safe(p, on_fail="silent", tries=4):   # 兜底：至少不抛
        try:
            shutil.rmtree(p, ignore_errors=True)
        except Exception:
            pass
        return not os.path.exists(p)

MEM = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY.md")
DET = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY_DETAIL.md")

MEM_LIMIT = 9400          # 写入规范⑧ 硬上限
MEM_RESERVE = 600         # 余量下限（<600 ⇒ 触发下沉）


def disk_chars(text_lf, eol="\n"):
    """把 `wb_io.read_norm()` 的归一文本换算成**落盘后的原始字符数**（含 CRLF 的 \\r）。

    🔴 口径统一（2026-11-07）：写入规范⑧ 的「字符数 / 余量＝9400−字符数」按
       **注入时实际读到的字符**算 ⇒ 必须是磁盘 EOL 口径。此前本器用归一的 `len(text)`
       （LF 文件正确，CRLF 文件少算每行 1 个 \\r）⇒ 与 `run_checks.py` 软提醒
       （`open(..., newline="")` 保留 CRLF）打架：同一份 MEMORY.md 一个报 783、一个报 558，
       会误判是否触发下沉。⇒ 三处统一走本函数／原始读法，⛔ 别再各算各的。
    ⚠️ 只改**长度计算**，⛔ 不改 `split("\\n")` 与行首正则依赖的归一文本本体。
    """
    return len(text_lf) + text_lf.count("\n") * (len(eol) - 1)
CALM_SEC = 40.0           # 静默窗口：两文件都在这秒数内被写过 ⇒ 判「在途」
RETRY_GAP = 15.0
# `--auto-plan`（判据 35wr·补，2026-10-29 主人 m03041 ④）：自动挑下沉目标
AUTOPLAN_MIN_GAIN = 8     # 单行至少省 8 字符才值得下沉（再小就只是把索引搅乱）
AUTOPLAN_MAX_ITEMS = 20   # 一次草案最多 20 条（再多就分两轮，方便复核）
SUNK_MARK = "已下沉"       # 已下沉过的行不重复挑


def _age(path):
    return time.time() - os.path.getmtime(path) if os.path.exists(path) else 1e9


def _id_line_ok(index):
    """索引行形态：`- 35xx｜…`（⛔ 不许缩进、不许缺竖线）。

    ⚠️ 编号形态**不止** `3[0-9a-z]{3}` —— 实测本仓还有 `29ex`／`29ey·补5`／`35wk·七`
    这类带 `·` 后缀的号（2026-10-27 自证时被自己的校验器挡住，属真 bug）。
    """
    return re.match(r"^- [^｜|]+?[｜|]", index) is not None


def _strip_id(line):
    """取行首编号：`- <id>｜…` ⇒ `<id>`；无竖线 ⇒ None。"""
    m = re.match(r"^- ([^｜|]+?)\s*[｜|]", line)
    return m.group(1) if m else None


def check_spec(spec):
    """结构校验：返回错误串列表（空＝通过）。"""
    errs = []
    if not isinstance(spec, dict):
        return ["spec 必须是 JSON 对象"]
    ids = spec.get("ids", [])
    if not isinstance(ids, list) or not ids:
        if not spec.get("sink"):
            errs.append("ids 与 sink 至少给一个")
    seen = set()
    for it in ids:
        if not isinstance(it, dict):
            errs.append("ids 元素必须是对象")
            continue
        for k in ("id", "title", "group", "index", "body"):
            if not it.get(k):
                errs.append("ids[%s] 缺字段 %s" % (it.get("id", "?"), k))
        if it.get("id", "") in seen:
            errs.append("ids 内编号重复：%s" % it.get("id"))
        seen.add(it.get("id", ""))
        if it.get("index") and not _id_line_ok(it["index"]):
            errs.append("ids[%s].index 形态不对（应为 `- %s｜…`）" % (it.get("id"), it.get("id")))
        # ⚠️ 收尾括号**全角半角都行**（本仓索引行写的是全角 `）`，自证时被 ASCII 判定挡住）
        if it.get("index") and not it["index"].rstrip().endswith((")", "）")):
            errs.append("ids[%s].index 应以「（DETAIL §%s）」收尾" % (it.get("id"), it.get("id")))
        if it.get("body") and "\r" in it["body"]:
            errs.append("ids[%s].body 不得含 CR（本器统一 LF）" % it.get("id"))
        # 🔴 2026-10-27 补（实证：35ut/35uu 落库后 DETAIL 出现**重复节头**）：
        #    本器自己会拼 `## §<id>｜<title>`，若 body/title 里也带节头 ⇒ 文件里两行同标题，
        #    `gen_memory_index` 只认第一处 ⇒ 索引与正文错位、人读时以为「写了两遍」。
        if it.get("title", "").lstrip().startswith("#"):
            errs.append("ids[%s].title 不得自带 `#`（节头由本器拼）" % it.get("id"))
        if it.get("body", "").lstrip().startswith("## §"):
            errs.append("ids[%s].body 不得自带 `## §` 节头（本器会拼 `## §<id>｜<title>`）"
                        % it.get("id"))
    for it in spec.get("sink", []) or []:
        if not isinstance(it, dict) or not it.get("id") or not it.get("line"):
            errs.append("sink 元素缺 id/line")
            continue
        if not _id_line_ok(it["line"]):
            errs.append("sink[%s].line 形态不对" % it["id"])
        if _strip_id(it["line"]) != it["id"]:
            errs.append("sink[%s].line 的行首编号与 id 不一致" % it["id"])
    return errs


def occupancy(mem_text, det_text, spec):
    """编号占用双检：MEMORY 的 `- id｜` 行 ＋ DETAIL 的 `## §id` 节头。"""
    hits = []
    for it in spec.get("ids", []) or []:
        i = it["id"]
        if re.search(r"^- %s｜" % re.escape(i), mem_text, re.M):
            hits.append("%s：MEMORY.md 已有 `- %s｜` 索引行" % (i, i))
        # ⚠️ 边界断言：`^## §35un` 会误吃 `## §35un·补` 这类**更长的兄弟号**
        #    ⇒ 必须要求编号后跟分隔（空白／`｜`／行尾），否则并发会话写 35un·补 时
        #    本器会以为 35un 已被占用（假占用＝rc=2 拒绝落库）。
        # 🔴 2026-10-30 修射程（判据 35xw）：标题级别必须覆盖 ##/###/####，且容忍 `§` 前缀。
        #    实测 DETAIL 判据节 582 个，而严格 `^## §<id>` 只认 192 ⇒ **390 条被判「无正文」**，
        #    表现为「明明有节却拒绝下沉／误报无正文」。代码块风险已体检：仅 1 条候选落在 ``` 内。
        if re.search(r"^#{2,4}\s+§?%s(?![0-9A-Za-z·])" % re.escape(i), det_text, re.M):
            hits.append("%s：MEMORY_DETAIL.md 已有 `## §%s` 节" % (i, i))
    return hits


def build(mem_text, det_text, spec, eol="\n"):
    """在内存里演算出写后内容。返回 (new_mem, new_det, notes) 或抛 ValueError(rc, msg)。

    `eol` 只用于长度硬闸的磁盘口径换算（见 `disk_chars`），⛔ 不参与文本演算。
    """
    notes = []
    new_mem = mem_text

    # ① 下沉：按行首编号整行替换（判据：⛔ 不用原文精确匹配，并发下锚点必失效）
    for it in spec.get("sink", []) or []:
        pat = re.compile(r"^- %s｜.*$" % re.escape(it["id"]), re.M)
        found = pat.findall(new_mem)
        if not found:
            raise ValueError(4, "下沉目标不存在：MEMORY.md 里没有 `- %s｜` 行" % it["id"])
        if len(found) > 1:
            raise ValueError(4, "下沉目标不唯一：`- %s｜` 出现 %d 次" % (it["id"], len(found)))
        old_len = len(found[0])
        if len(it["line"]) > old_len:
            raise ValueError(4, "下沉[%s] 新行比原行更长（%d > %d）——下沉只会变短"
                             % (it["id"], len(it["line"]), old_len))
        new_mem = pat.sub(lambda m: it["line"], new_mem, count=1)
        notes.append("下沉 %s：%d → %d 字符" % (it["id"], old_len, len(it["line"])))

    # ② 新增索引行：插在分组标题（必须唯一）之后的**第一个空行前**
    for it in spec.get("ids", []) or []:
        g = it["group"]
        head = re.compile(r"^%s\s*$" % re.escape(g), re.M)
        if len(head.findall(new_mem)) != 1:
            raise ValueError(4, "分组标题 `%s` 出现 %d 次（要求恰好 1 次）"
                             % (g, len(head.findall(new_mem))))
        lines = new_mem.split("\n")
        gi = next(i for i, l in enumerate(lines) if l.strip() == g.strip())
        ins = gi + 1
        while ins < len(lines) and lines[ins].startswith("- "):
            ins += 1
        lines.insert(ins, it["index"])
        new_mem = "\n".join(lines)
        notes.append("插入索引行 %s（%s 段第 %d 条）" % (it["id"], g, ins - gi))

    # ③ DETAIL 正文节：**追加到文件末尾**（实测并行会话也这么做；按「附录前」插会失败）
    new_det = det_text
    add_lines = 0
    for it in spec.get("ids", []) or []:
        block = "## §%s｜%s\n\n%s\n" % (it["id"], it["title"], it["body"].strip("\n"))
        # 🔴🔴 2026-10-28 · 判据 35kl ④ **幂等守卫**（防误重跑叠写）：
        #   为什么必须有：`wb_io.write_checked` 的崩溃发生在**校验通过之后**
        #   （成功路径末句 print("✅ 校验通过") 在 GBK 下抛 UnicodeEncodeError，文件已落盘），
        #   操作者误判「写盘失败」再跑一遍 ⇒ **二次追加**同一节。
        #   判据＝**节头已存在**（⛔ 不用整段 block 判：正文被后续会话修订一个字就判不出，仍会叠写）。
        _head = "## §%s｜%s" % (it["id"], it["title"])
        if _head in new_det:
            notes.append("⏭ 幂等跳过 DETAIL 节 §%s（已存在，未追加）" % it["id"])
            continue
        new_det = new_det.rstrip("\n") + "\n\n" + block
        add_lines += block.count("\n") + 1
        notes.append("追加 DETAIL 节 §%s（+%d 行）" % (it["id"], block.count("\n") + 1))

    # ④ 长度硬闸（磁盘 EOL 口径，与 run_checks 软提醒／check_memory_ids 一致）
    n_new = disk_chars(new_mem, eol)
    if n_new > MEM_LIMIT - MEM_RESERVE:
        raise ValueError(5, "MEMORY.md 写后 %d 字符 > 上限-%d（%d）——先补 sink 条目"
                         % (n_new, MEM_RESERVE, MEM_LIMIT - MEM_RESERVE))
    return new_mem, new_det, notes


def plan_sinks(mem_text, det_text, target_headroom=MEM_RESERVE,
               max_items=AUTOPLAN_MAX_ITEMS, min_gain=AUTOPLAN_MIN_GAIN,
               eol="\n"):
    """⚠️ 只演算：挑「最长且 DETAIL 真有正文」的索引行，出下沉草案（判据 35wr·补）。

    为什么要有它：MEMORY.md 的余量靠人手工数长度、手工挑哪几行能压（本轮之前一直如此），
    而并行会话又涨得快 ⇒ 「取号前先看余量」有了，但**挑哪几行**仍靠手算。
    本函数把「挑」也机器化：⛔ 只读，不改盘；产物是可直接喂 `--spec` 的 sink 草案。

    返回 `(picked, headroom, gained, need, cands)`：
      · `picked`  ＝按收益降序挑中的条目（每项 `{id,line,old,gain,why}`）
      · `headroom`＝当前余量；`gained`＝挑中合计省下的字符；`need`＝距下限还差多少
      · `cands`  ＝**全部**合格候选（含没挑中的，供人复核）
    """
    cands = []
    for line in mem_text.split("\n"):
        m = re.match(r"^- ([^｜|]+?)\s*[｜|]", line)
        if not m:
            continue
        i = m.group(1)
        if SUNK_MARK in line:
            continue
        # 🔴 必须是 DETAIL **真有**正文节：边界断言同 `occupancy()`——`^## §35x` 会误吃 `§35x·补`。
        #    ⛔ 宁可不挑，也不能把「DETAIL 没正文」的行压成指针（那会把硬话整段弄丢）。
        #    射程同 `occupancy()`：覆盖 ##/###/#### ＋ 容忍 `§`（2026-10-30 · 判据 35xw）。
        if not re.search(r"^#{2,4}\s+§?%s(?![0-9A-Za-z·])" % re.escape(i), det_text, re.M):
            continue
        new_line = "- %s｜%s ⇒ §%s" % (i, SUNK_MARK, i)
        gain = len(line) - len(new_line)
        if gain < min_gain:
            continue
        cands.append({"id": i, "line": new_line, "old": line, "gain": gain,
                      "why": "DETAIL 有 §%s 正文" % i})
    cands.sort(key=lambda r: (-r["gain"], r["id"]))
    headroom = MEM_LIMIT - disk_chars(mem_text, eol)
    need = max(0, target_headroom - headroom)
    # 余量已经够（need=0）就只挑「收益最大的几条」当缓冲，⛔ 别一次压 20 行——
    #   草案是给人复核的，越短越好审。
    limit = max_items if need else min(max_items, 5)
    picked, gained = [], 0
    for r in cands:
        if len(picked) >= limit or (need and gained >= need):
            break
        picked.append(r)
        gained += r["gain"]
    return picked, headroom, gained, need, cands


def apply(spec, mem_path=MEM, det_path=DET, calm_sec=CALM_SEC, dry=False, quiet=False):
    """落库主流程。返回 (rc, notes)。⛔ 不 sleep、不重试（重试在 main 里）。"""
    # 🔴 2026-10-27 补：**入口即校验**。原来只在 main() 校验 ⇒ 任何绕过 main 的调用（自证、
    #    未来的批量调用）都能把「body 自带节头」这类坏 spec 写进记忆文件（实证：35ut/35uu
    #    落库后 DETAIL 出现重复节头）。宁可在入口拦一次，也不指望每个调用方都记得先校验。
    _errs = check_spec(spec)
    if _errs:
        return 1, _errs
    if os.path.exists(mem_path) and os.path.exists(det_path):
        if calm_sec and min(_age(mem_path), _age(det_path)) < calm_sec:
            return 3, ["⏳ 并发在途（MEMORY %ds 前 / DETAIL %ds 前，阈值 %ds）——⛔ 未写盘"
                       % (_age(mem_path), _age(det_path), calm_sec)]
    mem_text, mem_eol, _ = wb_io.read_norm(mem_path)
    det_text, det_eol, _ = wb_io.read_norm(det_path)
    hits = occupancy(mem_text, det_text, spec)
    if hits:
        return 2, ["⛔ 编号已被占用，拒绝写盘："] + hits
    try:
        new_mem, new_det, notes = build(mem_text, det_text, spec, eol=mem_eol)
    except ValueError as e:
        return e.args[0], [e.args[1]]
    d_mem = new_mem.count("\n") - mem_text.count("\n")
    d_det = new_det.count("\n") - det_text.count("\n")
    if dry:
        n_dry = disk_chars(new_mem, mem_eol)
        notes.append("[dry] MEMORY %+d 行 → %d 字符（余量 %d）｜DETAIL %+d 行"
                     % (d_mem, n_dry, MEM_LIMIT - n_dry, d_det))
        return 0, notes

    if new_mem != mem_text:
        wb_io.write_checked(mem_path, new_mem, mem_eol, expect_delta=d_mem,
                            backup_tag="memsink")
    if new_det != det_text:
        wb_io.write_checked(det_path, new_det, det_eol, expect_delta=d_det,
                            backup_tag="memsink")

    # 🔴 写后自校（判据 35hz）：⛔ 不信 write_checked 的返回值，回读文件再核一遍
    mem_now, _, _ = wb_io.read_norm(mem_path)
    det_now, _, _ = wb_io.read_norm(det_path)
    bad = []
    if mem_now != new_mem:
        bad.append("MEMORY.md 回读内容与演算不一致")
    if det_now != new_det:
        bad.append("MEMORY_DETAIL.md 回读内容与演算不一致")
    for it in spec.get("ids", []) or []:
        if it["index"] not in mem_now:
            bad.append("%s 索引行没写进去" % it["id"])
        # 节头两种排版都算（`## §x｜` 与 `## §x ｜`，并行会话用过带空格那种）
        if not re.search(r"^## §%s\s*[｜|]" % re.escape(it["id"]), det_now, re.M):
            bad.append("%s 正文节没写进去" % it["id"])
    n_now = disk_chars(mem_now, mem_eol)
    if n_now > MEM_LIMIT:
        bad.append("MEMORY.md %d 字符 > 上限 %d" % (n_now, MEM_LIMIT))
    if bad:
        raise RuntimeError("写后自校失败：" + "；".join(bad))
    notes.append("✅ 写后自校通过：MEMORY %d 字符（余量 %d）｜DETAIL %d 行"
                 % (n_now, MEM_LIMIT - n_now, det_now.count("\n")))
    if not quiet:
        notes.append("→ 记得跑 `python tools/gen_memory_index.py` 刷新 DETAIL 节索引"
                     "（再 `python tools/check_gen_drift.py` 复核）")
    return 0, notes


def _selftest():
    """自证五情形（⛔ 不碰真记忆文件）：沙箱里建两份假记忆文件，跑 apply 并断言结果。"""
    import tempfile
    ok = 0
    fails = []
    _leak = []               # 2026-11-01（主人裁定）：清理失败计数上报（footer 可见，⛔ 不改 rc）
    # ⚠️ 沙箱 ⛔ 不要落 `tools/`（工作区）：那里会触发 retention 扫描，
    #    实测报 `retention scan incomplete for <工作区>\tools\memsink_selftest_*`。
    #    ⇒ 落 OS 临时目录（判据 35je），与本仓其它对照件一致。
    tmp = tempfile.mkdtemp(prefix="memsink_selftest_")
    try:
        mem = os.path.join(tmp, "MEMORY.md")
        det = os.path.join(tmp, "MEMORY_DETAIL.md")
        base_mem = ("# 索引\n\n**协作/提交**\n- 35aa｜旧硬话（DETAIL §35aa）\n"
                    "- 35bb｜另一条很长的旧硬话硬话硬话（DETAIL §35bb）\n\n**引擎/资产**\n- 35cc｜引擎条（DETAIL §35cc）\n")
        base_det = "# 细则\n\n## §35aa｜旧节的标题\n正文。\n"
        spec = {"ids": [{"id": "35zz", "title": "自证用判据", "group": "**协作/提交**",
                         "index": "- 35zz｜自证用硬话（DETAIL §35zz）",
                         "body": "### 一、自证\n正文示例。\n"}],
                "sink": [{"id": "35bb", "line": "- 35bb｜短了（DETAIL §35bb）"}]}

        def reset():
            for p, t in ((mem, base_mem), (det, base_det)):
                with open(p, "w", encoding="utf-8", newline="\n") as f:
                    f.write(t)

        # ① 正常落库：索引行插入/下沉生效/正文节追加到末尾
        reset()
        rc, notes = apply(spec, mem, det, calm_sec=0, quiet=True)
        m = open(mem, encoding="utf-8").read()
        d = open(det, encoding="utf-8").read()
        if (rc == 0 and "- 35zz｜自证用硬话" in m and "- 35bb｜短了" in m
                and d.rstrip().endswith("正文示例。")):
            ok += 1
        else:
            fails.append("① 正常落库 rc=%s" % rc)
        # ② 重复落库 ⇒ rc=2（幂等守卫，判据 35kl：⛔ 不许叠写）
        rc2, _ = apply(spec, mem, det, calm_sec=0, quiet=True)
        if rc2 == 2 and open(mem, encoding="utf-8").read() == m:
            ok += 1
        else:
            fails.append("② 重复落库未拦住 rc=%s" % rc2)
        # ③ 余量不足 ⇒ rc=5（MEMORY 已 9,400 上限、余量要求 600）
        reset()
        pad = "\n".join("- 35%02d｜%s（DETAIL §35%02d）" % (i % 100, "填充" * 30, i % 100)
                        for i in range(200))
        with open(mem, "w", encoding="utf-8", newline="\n") as f:
            f.write(base_mem + "\n" + pad + "\n")
        rc3, _ = apply(spec, mem, det, calm_sec=0, quiet=True)
        if rc3 == 5:
            ok += 1
        else:
            fails.append("③ 余量硬闸未触发 rc=%s" % rc3)
        # ④ 静默窗口：刚被写的文件 ⇒ rc=3（不写盘）
        reset()
        rc4, _ = apply(spec, mem, det, calm_sec=600, quiet=True)
        if rc4 == 3 and open(mem, encoding="utf-8").read() == base_mem:
            ok += 1
        else:
            fails.append("④ 静默守卫未触发 rc=%s" % rc4)
        # ⑤ 状态 §35zz·补 在场 ⛔ 不许拦 35zz（边界断言：`^## §35zz` 无边界会假占用）
        reset()
        with open(det, "w", encoding="utf-8", newline="\n") as f:
            f.write(base_det + "\n## §35zz·补｜更长的兄弟号\n正文。\n")
        rc5, _ = apply(spec, mem, det, calm_sec=0, quiet=True)
        if rc5 == 0 and "- 35zz｜自证用硬话" in open(mem, encoding="utf-8").read():
            ok += 1
        else:
            fails.append("⑤ 兄弟号 `35zz·补` 被当成 35zz 占用 rc=%s" % rc5)
        # ⑥ body 自带节头 ⇒ rc=1（实证 bug：35ut/35uu 落库后 DETAIL 出现重复节头，
        #    因为本器又拼了一次 `## §<id>｜<title>`；`gen_memory_index` 只认第一处 ⇒ 索引错位）
        reset()
        bad = {"ids": [{"id": "35zy", "title": "自证用重复节头", "group": "**协作/提交**",
                        "index": "- 35zy｜自证用硬话（DETAIL §35zy）",
                        "body": "## §35zy｜我自己又写了一遍节头\n正文。\n"}]}
        rc6, _ = apply(bad, mem, det, calm_sec=0, quiet=True)
        if rc6 == 1 and "## §35zy" not in open(det, encoding="utf-8").read():
            ok += 1
        else:
            fails.append("⑥ body 自带节头未拦住 rc=%s" % rc6)
        # ⑦ `--auto-plan` 的挑靶（判据 35wr·补）：**双向**——
        #    正：最长的行被挑中、新行不超原长、省下的字符算对；
        #    反：DETAIL 里**没正文**的那行 ⛔ 绝不能挑（挑了＝把硬话整段压成指针＝丢信息）。
        plan_mem = ("# 索引\n\n**协作/提交**\n"
                    "- 35p1｜" + "很长" * 20 + "（DETAIL §35p1）\n"
                    "- 35p2｜" + "中等" * 8 + "（DETAIL §35p2）\n"
                    "- 35p3｜也有正文但没进 DETAIL（DETAIL §35p3）\n")
        plan_det = "## §35p1｜有正文\n正文。\n\n## §35p2｜有正文\n正文。\n"
        _picked, _hr, _gain, _need, _cands = plan_sinks(
            plan_mem, plan_det, target_headroom=10 ** 6, max_items=5)
        _ids = [r["id"] for r in _cands]
        _p1 = next((r for r in _cands if r["id"] == "35p1"), None)
        _ok7 = (_p1 is not None and "35p3" not in _ids and "35p2" in _ids
                and len(_p1["line"]) <= len(_p1["old"])
                and _p1["line"].startswith("- 35p1｜")
                and _gain == sum(r["gain"] for r in _picked))
        if _ok7:
            ok += 1
        else:
            fails.append("⑦ --auto-plan 挑靶不到位（挑中=%s）" % ",".join(
                r["id"] for r in _picked))

        # ⑧ 口径统一（2026-11-07 / 判据 35ve 自证）：`disk_chars()` 必须等于
        #    `open(..., newline="")` 读到的**原始字符数**，且 LF 文件不虚增。
        #    正例＝CRLF 文件（每个 \n 多 1 个 \r）；反例①＝LF 文件（不加）；
        #    反例②＝混合行尾按 read_norm 的判定走；反例③＝空文本不炸。
        _probe = os.path.join(tmp, "_eol_probe.md")
        _cases = [
            ("CRLF 正例", "A\nB\nC\n", "\r\n"),
            ("LF 反例", "A\nB\nC\n", "\n"),
            ("空文本", "", "\r\n"),
            ("单行无换行", "ABC", "\r\n"),
        ]
        _ok8 = True
        for _name, _norm_src, _eol in _cases:
            # ⚠️ 夹具必须**按 eol 落盘**（disk_chars 的语义＝归一文本写回后的字符数），
            #    ⛔ 别拿 LF 字节去要求 CRLF 换算（那是拿错误前提验证，会假红）。
            with open(_probe, "wb") as _f:
                _f.write(_norm_src.replace("\n", _eol).encode("utf-8"))
            _norm, _got_eol, _ = wb_io.read_norm(_probe)
            _want = len(io.open(_probe, encoding="utf-8", newline="").read())
            _got = disk_chars(_norm, _got_eol)
            if _got != _want:
                _ok8 = False
                fails.append("⑧ 口径 %s：disk_chars=%d ≠ 原始读法=%d" % (_name, _got, _want))
            # 反例：CRLF 且确有换行时，旧口径「归一 len」必须**少算**（证明改动有牙）
            if _eol == "\r\n" and _norm_src.count("\n"):
                if len(_norm) >= _want:
                    _ok8 = False
                    fails.append("⑧ 口径 %s：归一 len=%d 未少于原始 %d（夹具失效）"
                                 % (_name, len(_norm), _want))
                if len(_norm) + _norm_src.count("\n") != _want:
                    _ok8 = False
                    fails.append("⑧ 口径 %s：换算差值不等于换行数" % _name)
        # 混合行尾：read_norm 判定 eol → 按该 eol 重写 → disk_chars 必须等于重写后原始读数
        with open(_probe, "wb") as _f:
            _f.write("A\r\nB\nC\r\n".encode("utf-8"))
        _mixed, _m_eol, _ = wb_io.read_norm(_probe)
        with open(_probe, "wb") as _f:
            _f.write(_mixed.replace("\n", _m_eol).encode("utf-8"))
        _want_m = len(io.open(_probe, encoding="utf-8", newline="").read())
        if disk_chars(_mixed, _m_eol) != _want_m:
            _ok8 = False
            fails.append("⑧ 口径 混合行尾：disk_chars=%d ≠ 重写后 %d"
                         % (disk_chars(_mixed, _m_eol), _want_m))
        if _ok8:
            ok += 1
    finally:
        # ⛔ 不用裸 rmtree：见文件头 import 处注释（会把已算好的结果作废）
        # 2026-11-01（主人裁定）：silent→warn＋接住 bool —— 7bb5b047 把「audit hook 拦
        # 清理⇒崩溃」修成静默后，泄漏变成无声积累（实测 tools/19＋%TEMP%/15 目录）。
        # 现在失败可见：warn 打 stderr 一行；bool 进 _leak 由 footer 计数上报；
        # 强制执行在 check_gate_controls ⑥·补 fresh 断言（泄漏⇒该项红）。rc 仍只看通过数。
        if not cleanup_safe(tmp, on_fail="warn"):
            _leak.append(tmp)
    total = 8
    print("=" * 70)
    print("mem_sink --selftest：%d/%d 通过" % (ok, total))
    for f in fails:
        print("  ❌ " + f)
    if _leak:
        print("  ⚠️ 沙箱清理失败 %d 处（audit hook 拦截，重试后仍在）⇒ 元门禁⑥·补将红：" % len(_leak))
        for _lp in _leak:
            print("      " + _lp)
    print("=" * 70)
    return 0 if ok == total else 1


def _check():
    """只体检：静默窗口／现有编号尾部／字符余量。返回 rc。"""
    mem_text, mem_eol, _ = wb_io.read_norm(MEM)
    det_text, _, _ = wb_io.read_norm(DET)
    n_mem = disk_chars(mem_text, mem_eol)
    ids = sorted(set(re.findall(r"^- (3[0-9a-z]{3})｜", mem_text, re.M)))
    print("MEMORY.md %d 字符（上限 %d，余量 %d，下限 %d）｜%d 行｜EOL=%s"
          % (n_mem, MEM_LIMIT, MEM_LIMIT - n_mem, MEM_RESERVE,
             mem_text.count("\n"), "CRLF" if mem_eol == "\r\n" else "LF"))
    print("MEMORY_DETAIL.md %d 字符｜%d 行｜%d 个 `## §` 节"
          % (len(det_text), det_text.count("\n"),
             len(re.findall(r"^## §", det_text, re.M))))
    print("索引行编号 %d 个，尾部：%s" % (len(ids), "、".join(ids[-6:])))
    print("静默窗口 %.0fs｜距上次写：MEMORY %.0fs／DETAIL %.0fs ⇒ %s"
          % (CALM_SEC, _age(MEM), _age(DET),
             "可写" if min(_age(MEM), _age(DET)) >= CALM_SEC else "⏳ 在途，稍后重试"))
    print("余量 %d 字符 ⇒ %s" % (MEM_LIMIT - n_mem,
                              "够" if MEM_LIMIT - n_mem >= MEM_RESERVE else "⛔ 不足，需先下沉"))
    return 0


def _auto_plan(out_path=None, target=None, max_items=AUTOPLAN_MAX_ITEMS):
    """`--auto-plan`：出「该压哪几行」的草案。⛔ 只读真记忆文件，不写盘。

    给 `out_path` 才落一份 spec JSON（可直接 `--spec <它> --dry` 复核、再 `--spec <它>` 落库）；
    不给就只打印表格 ＋ 草案 JSON（人看）。
    """
    mem_text, mem_eol, _ = wb_io.read_norm(MEM)
    det_text, _, _ = wb_io.read_norm(DET)
    n_mem = disk_chars(mem_text, mem_eol)
    picked, headroom, gained, need, cands = plan_sinks(
        mem_text, det_text,
        target_headroom=MEM_RESERVE if target is None else target,
        max_items=max_items, eol=mem_eol)
    print("MEMORY.md %d 字符（上限 %d，余量 %d，下限 %d）｜EOL=%s"
          % (n_mem, MEM_LIMIT, headroom, MEM_RESERVE,
             "CRLF" if mem_eol == "\r\n" else "LF"))
    print("候选 %d 条（DETAIL 有正文且已下沉标记不在行内）｜本次挑中 %d 条"
          % (len(cands), len(picked)))
    if not picked:
        print("✅ 无需下沉：%s"
              % ("余量已够" if headroom >= MEM_RESERVE else "⛔ 但没有合格候选（需人写新正文）"))
        return 0 if headroom >= MEM_RESERVE else 1
    print("-" * 70)
    for r in picked:
        print("  %-10s %3d→%3d（省 %3d）｜%s" % (r["id"], len(r["old"]), len(r["line"]),
                                                r["gain"], r["why"]))
    print("-" * 70)
    print("合计省 %d 字符 ⇒ 写后 %d 字符（余量 %d ≥ %d ⇒ %s）"
          % (gained, n_mem - gained, headroom + gained, MEM_RESERVE,
             "✅ 够" if headroom + gained >= MEM_RESERVE else "⚠️ 仍不足，需再挑或补正文"))
    if not need:
        print("ℹ️ 当前余量 %d 已 ≥ 下限 ⇒ 本次挑的是「收益最大的几条」，"
              "要更激进可加 --auto-max" % headroom)
    spec = {"sink": [{"id": r["id"], "line": r["line"]} for r in picked]}
    errs = check_spec(spec)
    if errs:
        print("🔴 草案自身不合 spec（本器 bug，⛔ 别拿去落库）：")
        for e in errs:
            print("   · " + e)
        return 1
    if out_path:
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(spec, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("💾 草案已写到 %s ⇒ 复核：`python tools/mem_sink.py --spec %s --dry`"
              % (out_path, out_path))
    else:
        print("草案 JSON（⛔ 未写盘；要看结果就存成文件再 --spec）：")
        print(json.dumps(spec, ensure_ascii=False, indent=2))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(add_help=True,
                                 description="并发安全的记忆落库器（MEMORY.md 索引行 ＋ DETAIL 正文节）")
    ap.add_argument("--spec", help="spec.json 路径")
    ap.add_argument("--check", action="store_true", help="只体检，不写盘")
    ap.add_argument("--dry", action="store_true", help="演算但不落盘")
    ap.add_argument("--selftest", action="store_true", help="沙箱自证四情形（⛔ 不碰真记忆文件）")
    ap.add_argument("--retry", type=int, default=1, help="总尝试次数（只对 rc=3 在途重试，默认 1）")
    ap.add_argument("--calm", type=float, default=CALM_SEC, help="静默窗口秒数（默认 40）")
    ap.add_argument("--auto-plan", action="store_true",
                    help="只读：自动挑「最长且 DETAIL 有正文」的索引行，出下沉草案（⛔ 不写盘）")
    ap.add_argument("--plan-out", default=None,
                    help="配合 --auto-plan：把草案 spec JSON 写到该路径")
    ap.add_argument("--plan-target", type=int, default=None,
                    help="配合 --auto-plan：期望余量下限（默认 %d）" % MEM_RESERVE)
    ap.add_argument("--auto-max", type=int, default=AUTOPLAN_MAX_ITEMS,
                    help="配合 --auto-plan：草案最多几条（默认 %d）" % AUTOPLAN_MAX_ITEMS)
    args = ap.parse_args(argv)

    if args.selftest:
        return _selftest()
    if args.check:
        return _check()
    if args.auto_plan:
        return _auto_plan(out_path=args.plan_out, target=args.plan_target,
                          max_items=args.auto_max)
    if not args.spec:
        print("⛔ 需要 --spec spec.json｜--check｜--selftest 之一")
        return 1
    try:
        with open(args.spec, "r", encoding="utf-8") as f:
            spec = json.load(f)
    except (OSError, ValueError) as e:
        print("⛔ 读 spec 失败：%s" % e)
        return 1
    errs = check_spec(spec)
    if errs:
        print("⛔ spec 不合法：")
        for e in errs:
            print("   · " + e)
        return 1

    for attempt in range(1, max(1, args.retry) + 1):
        rc, notes = apply(spec, calm_sec=args.calm, dry=args.dry)
        print("--- 第 %d/%d 次尝试 rc=%d %s ---"
              % (attempt, max(1, args.retry), rc, time.strftime("%H:%M:%S")))
        for n in notes:
            print("  " + n)
        if rc != 3 or attempt == args.retry:
            return rc
        time.sleep(RETRY_GAP)
    return 3


if __name__ == "__main__":
    sys.exit(main())
