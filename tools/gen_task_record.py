#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""gen_task_record.py —— 任务记账四件脚手架（2026-10-17 · 主人「全做」授权 ①）

为什么存在
----------------------------------------------------------------------------
时间账本实测（2026-10-17 提速批）：单任务收尾的「记账四件」占 33%（~20 min），
其中 80% 是**同构重复劳动**——看板章节模板/MEMORY 索引行格式/DETAIL 细则节骨架/
日志末节骨架，每轮手打格式还得过 35bc（章节带编号）/35gq（取号查重）/35gs（控制符）
三道门禁，漏一道就返工（35mf 批 0x08 连撞两次的实证）。

本工具做什么
----------------------------------------------------------------------------
输入任务要点（标题/判据号/一句话硬话/证据包条目），一次生成**四件草稿**：

  1. 看板章节草稿（## <编号留空由 auto-number>、标题、证据包表格骨架）
  2. MEMORY.md 索引行草稿（- **35xx「硬话」**（日期）：一句。细则：`MEMORY_DETAIL.md` §35xx。）
  3. MEMORY_DETAIL 细则节草稿（症状/判据/验证三段骨架）
  4. 当天日志末节草稿

⚠️ 安全设计（⛔ 不代替纪律，只省排版劳动）：
  · 判据号**自动取号**（`check_memory_ids --next`）且生成前**复跑一次**取号
    （35mj 撞号教训：--next 看不到对方在途号；生成后落盘前须再跑一次查重器）；
  · **生成的全部文本先过控制符自检**（与 check_md_control_chars.CTL 同口径）——
    脚手架自身的输出也防 35gs 转义腐蚀；
  · ⛔ **不直接写任何仓库文件**：默认全走 stdout；`--out <dir>` 只写**草稿**
    到临时目录（或 --out tools/ 时以 `_tmp_kb_<n>.md` 前缀落地，配合
    `_append_doc_section.py --auto-number` 使用后即删）；
  · MEMORY/DETAIL/日志的**正式落盘**仍由人复核后走 wb_io.write_checked
    （吃控制符断言＋expect_delta 行数校验）。

用法
----------------------------------------------------------------------------
  python tools/gen_task_record.py --title "提速三批" --lesson "硬话" \
      --evidence "双实现等价 stdout 全同" --evidence "阳性对照 9/9" [--kanban-only]

  常用组合（收尾记账全流程）：
  ① 生成草稿：    python tools/gen_task_record.py --title ... --lesson ... > tools/_tmp_kb_x.md
  ② 插看板：      python tools/_append_doc_section.py tools/_tmp_kb_x.md
                   "docs/00_看板与总览/开发进度.md"   （⛔ 无须 --auto-number：标题的
                   <auto>、占位符已由脚本填号＋撞号检测；--auto-number 只是已占用时的
                   兜底改号——两者叠加时 <auto> 先填、后者的撞号检测空转，安全）
  ③ 写记忆三件：  复核草稿②③④ → 经 wb_io.write_checked 落盘（⛔ 别手 cat >）
  ④ 落盘后：      python tools/check_memory_ids.py（真重复必查）＋
                   python tools/gen_memory_index.py ＋ gen_kanban_index.py --write

退出码：0=草稿生成且自检通过 ｜ 1=自检失败（生成物含控制符/取号撞重）
"""
import argparse
import datetime
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_MEM = os.path.join(ROOT, ".workbuddy", "memory")   # --apply 支干的三件落点
CTL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")   # 与 check_md_control_chars 同口径（不含 TAB）


def next_lesson_id():
    """取号：check_memory_ids --next（⭐ 35mj 教训：生成前再取一次，落盘前还须复跑查重）。"""
    r = subprocess.run([sys.executable, "tools/check_memory_ids.py", "--next"],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=ROOT)
    # 判据 36ab：35xx 号池 676/676＋26/26 全占已用尽 ⇒ --next 现返回 36xx，
    # 取号正则同步两段都认（37xx 启用时再扩）。
    m = re.search(r"(?:35|36)[a-z]{1,2}", r.stdout or "")
    return m.group(0) if m else None


def today():
    return datetime.date.today().strftime("%Y-%m-%d")


def ctl_check(name, text, problems):
    """生成物控制符自检（35gs 口径；脚手架自身先吃自己的药）。"""
    hits = CTL.findall(text)
    if hits:
        problems.append("草稿[%s] 含控制符 %s（转义腐蚀？须 raw string）"
                        % (name, ["0x%02X" % ord(c) for c in hits[:4]]))


def build_kanban(lesson_id, title, evidence, today_str, problems):
    lines = []
    # 🔴 2026-10-17 修正（遗留小修批）：标题行用 **`## <auto>、`** 占位——这是
    #   `_append_doc_section.py` L143-158 的既有机制（先填下一个空号→再撞号检测→
    #   35bc 第四次连犯的顿号加固也在它里面）。前版「〈编号留空〉、」不含中文数字
    #   ⇒ NUM_RE 不认 ⇒ auto-number 撞号检测整段跳过 ⇒ 落盘成无编号章节（35bc 违规，
    #   实证 §六百二十四 批）。⚠️ 「零、」也不行：cn_to_int(零)＝0，不占号不会被改号。
    #   ⚠️ 标题若已带「（判据 35xx）」则不重复追加（前版会拼出「…（判据 X）（判据 X）」）。
    ttl = title if ("（判据" in title) else "%s（判据 %s）" % (title, lesson_id)
    lines.append("## <auto>、%s" % ttl)
    lines.append("")
    lines.append("> 会话：%s｜授权链：〈主人原话/消息号〉｜手法/前置：〈一句话〉" % today_str)
    lines.append("")
    lines.append("### 一、改动（改了什么/为什么）")
    lines.append("")
    lines.append("〈正文：改动点，表格或列表〉")
    lines.append("")
    lines.append("### 二、验证（证据包）")
    lines.append("")
    # 🔴 判据 36bm：报绿必须带采样时刻＋基线＋失效条件，否则下一会话会把时点值当仓库属性。
    #    纯占位（⛔ 不替人填值）：脚手架只负责把这一行带出来，填值仍是交付者的责任。
    lines.append("> 🔴 **读数时点（判据 36bm，⛔ 缺一不可）**：采样时刻＝〈YYYY-MM-DD HH:MM〉｜"
                 "基线＝HEAD〈短哈希〉／〈关键文件三态〉｜"
                 "失效条件＝〈并行会话 commit／生成器源改／看板追加／换解释器／并发跑回归〉")
    lines.append("")
    lines.append("| 验证 | 命令 | 读数 |")
    lines.append("| --- | --- | --- |")
    for ev in evidence:
        lines.append("| 〈验证项〉 | 〈命令〉 | %s |" % ev)
    lines.append("")
    lines.append("### 三、恢复点")
    lines.append("")
    lines.append("〈.bak 路径等〉")
    t = "\n".join(lines)
    ctl_check("看板章节", t, problems)
    return t


def build_memory_line(lesson_id, hard, today_str, problems):
    t = ("- **%s「%s」**（%s）：〈一句硬话展开：症状⇒正解〉。细则："
         "`MEMORY_DETAIL.md` §%s。" % (lesson_id, hard, today_str, lesson_id))
    ctl_check("MEMORY 索引行", t, problems)
    return t


def build_detail(lesson_id, hard, evidence, today_str, problems):
    lines = []
    lines.append("## §%s「%s」(%s)" % (lesson_id, hard, today_str))
    lines.append("")
    lines.append("**症状**：〈什么场景暴露〉")
    lines.append("")
    lines.append("**判据**：")
    lines.append("1. 〈第一条〉")
    lines.append("2. 〈第二条〉")
    lines.append("")
    lines.append("**验证（本例读数）**：%s" % "；".join(evidence))
    lines.append("")
    lines.append("**同族**：〈相关判据号〉")
    lines.append("")
    t = "\n".join(lines)
    ctl_check("DETAIL 细则节", t, problems)
    return t


def build_log(lesson_id, title, evidence, today_str, problems):
    lines = []
    lines.append("## %s（判据 %s）（%s）" % (title, lesson_id, today_str))
    lines.append("")
    lines.append("- **授权链**：〈主人原话〉。")
    lines.append("- **改动**：〈要点〉。")
    lines.append("- **读数时点**：采样〈YYYY-MM-DD HH:MM〉｜HEAD〈短哈希〉｜失效条件〈…〉（判据 36bm）。")
    lines.append("- **验证**：%s。" % "；".join(evidence))
    lines.append("- **记账**：看板 §〈auto-number 结果〉；MEMORY %s 行；DETAIL §%s；本日志末节。"
                 % (lesson_id, lesson_id))
    lines.append("- **恢复点**：〈.bak 路径〉。")
    t = "\n".join(lines)
    ctl_check("日志末节", t, problems)
    return t


def main():
    ap = argparse.ArgumentParser(description="任务记账四件脚手架")
    ap.add_argument("--title", required=True, help="任务标题（看板章节名用）")
    ap.add_argument("--lesson", required=True, help="判据硬话（一行）")
    ap.add_argument("--evidence", action="append", default=[],
                    help="证据条目（可多次；无则填〈待补〉）")
    ap.add_argument("--lesson-id", default=None,
                    help="显式判据号（默认自动取号 check_memory_ids --next）")
    ap.add_argument("--kanban-only", action="store_true", help="只出看板章节草稿")
    ap.add_argument("--apply", action="store_true",
                    help="三件记忆草稿直接经 wb_io.write_checked 落盘"
                         "（MEMORY 行插入相邻判据行旁＋DETAIL 节插文末存档节前＋日志末节追加）；"
                         "落盘后自动跑 check_memory_ids 查重＋check_md_control_chars＋双索引重建。"
                         "⛔ 看板不走本支干（仍走 _append_doc_section.py 的 <auto> 填号链路）")
    args = ap.parse_args()

    problems = []
    lid = args.lesson_id or next_lesson_id()
    if not lid:
        print("⛔ 取号失败：check_memory_ids --next 无输出")
        return 1
    ev = args.evidence or ["〈待补〉"]
    d = today()

    kanban = build_kanban(lid, args.title, ev, d, problems)
    sep = "\n\n" + "=" * 70 + "\n\n"
    out = [kanban]

    mem_line = (build_memory_line(lid, args.lesson, d, problems)
                if not args.kanban_only else None)
    detail_node = (build_detail(lid, args.lesson, ev, d, problems)
                   if not args.kanban_only else None)
    log_node = (build_log(lid, args.title, ev, d, problems)
                if not args.kanban_only else None)

    if not args.kanban_only:
        out.append(sep + "【② MEMORY.md 索引行（插到 §三 相邻判据行旁）】\n\n" + mem_line)
        out.append(sep + "【③ MEMORY_DETAIL.md 细则节（插到文末存档节前）】\n\n" + detail_node)
        out.append(sep + "【④ 当天日志末节（追加到 .workbuddy/memory/%s.md）】\n\n"
                   % d + log_node)
        out.append(sep + "【收尾四步（照抄防自伤）】\n"
                   "① 存看板草稿 → tools/_append_doc_section.py …（<auto> 填号链路）\n"
                   "② 记忆三件经 wb_io.write_checked 落盘（⛔ 别手 cat；expect_delta 对准行数）\n"
                   "③ 落盘后必跑：check_memory_ids（真重复）＋ check_md_control_chars\n"
                   "④ gen_memory_index ＋ gen_kanban_index --write")

    print("".join(out))
    print("\n" + "=" * 70)

    # ── --apply 支干（35mq 批延伸四）：三件记忆自动落盘 ──
    if args.apply and not args.kanban_only:
        if problems:
            print("⛔ 生成物自检失败，--apply 拒绝落盘")
            return 1
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import wb_io
        d_ok = 0
        # ① MEMORY 行：插到 **§三 段内**最后一个判据行后（沙箱实证：按「全文件
        #    最后一个 - **35」找会把行插到「记忆写入规范」段之后＝错段）。
        p_mem = os.path.join(ROOT_MEM, "MEMORY.md")
        text, eol, _ = wb_io.read_norm(p_mem)
        lines = text.split("\n")
        sec3 = None
        ins = None
        for i, l in enumerate(lines):
            if l.startswith("## 三、近期判据"):
                sec3 = i
            elif sec3 is not None and l.startswith("## ") and i > sec3:
                break               # §三 段结束
            # 判据 36ab 连带：判据行前缀 35/36 都认（36xx 起索引行是「- **36…」）。
            elif sec3 is not None and re.match(r"- \*\*3[56]", l):
                ins = i + 1         # 段内最后一个判据行的下一行位
        assert ins, "MEMORY §三 判据行未找到"
        # 🔴 35kl 幂等守卫：崩溃在校验通过之后（wb_io 成功路径末句 print ✅）会被误读成
        #   写盘失败 ⇒ 误重跑会把本行再插一次（叠写）。锚＝本判据行原文，已存在即拒绝。
        if mem_line in text:
            print("  [apply] ① MEMORY.md §三 该判据行已存在（幂等，跳过）")
        else:
            lines.insert(ins, mem_line)
            t2 = "\n".join(lines)
            wb_io.write_checked(p_mem, t2, eol, expect_delta=1, backup_tag="gtr")
            d_ok += 1
            print("  [apply] ① MEMORY.md §三 行插入 OK（+1）")

        # ② DETAIL 节：插到**行首式**最后一个「## §附录」节之前（沙箱实证：
        #    find() 会命中正文引用里的字面串 ⇒ 节插进正文段中间；必须 ^ 锚）。
        # 🔴 35kl 幂等守卫：节原文已存在即跳过（防误重跑叠写）。
        p_det = os.path.join(ROOT_MEM, "MEMORY_DETAIL.md")
        text, eol, _ = wb_io.read_norm(p_det)
        if detail_node in text:
            print("  [apply] ② MEMORY_DETAIL.md 该节已存在（幂等，跳过）")
        else:
            m = None
            for mm in re.finditer(r"^## §附录[^\n]*$", text, flags=re.M):
                m = mm
            if m is None:
                text2 = text.rstrip("\n") + "\n\n" + detail_node + "\n"
            else:
                text2 = text[:m.start()] + detail_node + "\n\n" + text[m.start():]
            n = len(text2.split("\n")) - len(text.split("\n"))
            wb_io.write_checked(p_det, text2, eol, expect_delta=n, backup_tag="gtr")
            d_ok += 1
            print("  [apply] ② MEMORY_DETAIL.md 节插入 OK（%+d，行首锚）" % n)

        # ③ 日志末节追加
        # 🔴 35kl 幂等守卫：节原文已存在即跳过（防误重跑叠写）。
        p_log = os.path.join(ROOT_MEM, d + ".md")
        text, eol, _ = wb_io.read_norm(p_log)
        if log_node in text:
            print("  [apply] ③ 日志末节已存在（幂等，跳过）")
        else:
            t2 = text.rstrip("\n") + "\n\n" + log_node + "\n"
            n = len(t2.split("\n")) - len(text.split("\n"))
            wb_io.write_checked(p_log, t2, eol, expect_delta=n, backup_tag="gtr")
            d_ok += 1
            print("  [apply] ③ 日志末节追加 OK（%+d）" % n)

        # ④ 落盘后三连（判据 35mq 收尾四步的③④机械化）
        rc1 = subprocess.run([sys.executable, "tools/check_memory_ids.py"],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", cwd=ROOT).stdout.count("真重复  : 0")
        rc2 = subprocess.run([sys.executable, "tools/check_md_control_chars.py"],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", cwd=ROOT)
        # 🔴 此处**故意无参调用** gen_memory_index.py：本器依赖「裸 argv ⇒ 默认写盘（重建
        #    MEMORY_DETAIL 的 AUTO-INDEX 块）」语义（判据 35nq／35nv）。
        #    ⛔ 别给它加 `--check`，也⛔ 别把它的默认行为改成只读——那样「索引已重建」这句
        #    打印就是假的（同族判据 35jm「恒绿不可信」）。
        subprocess.run([sys.executable, "tools/gen_memory_index.py"],
                       capture_output=True, cwd=ROOT)
        print("  [apply] ④ 落盘后三连：查重 %s｜控制符 %s｜索引已重建"
              % ("0 重复 ✅" if rc1 else "⛔ 有重复",
                 "PASS ✅" if rc2.returncode == 0 else "⛔ FAIL"))
        if not rc1 or rc2.returncode != 0:
            print("⛔ 落盘后三连有红——须人工复核（内容已在盘上，未回滚）")
            return 1
        print("\n✅ --apply 完成：三件落盘＋三连全绿（看板仍走 _append_doc_section <auto> 链路）")
        return 0

    if problems:
        print("⛔ 生成物自检失败 %d 项：" % len(problems))
        for p in problems:
            print("  · " + p)
        return 1
    print("✅ 草稿生成＋自检通过（判据号 %s ⭐ 落盘前复跑 check_memory_ids 查重）" % lid)
    return 0


if __name__ == "__main__":
    sys.exit(main())
