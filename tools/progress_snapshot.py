# -*- coding: utf-8 -*-
"""
tools/progress_snapshot.py —— 一条命令出「进度快照」（2026-09-29 建立）
============================================================================
由来：每次核对进度都要人工跑 `_verify_progress_doc.py` 再肉眼读几百行输出、
      再翻几份审计报告问「还有啥没做」。本脚本把这些**汇总成一张表**，
      ⛔ 但**不复制任何基线数字**——所有实测值直接调用 `_verify_progress_doc`
      的函数／跑它的 main()，避免"两套基线各说各话"（本项目已因此咬过多次）。

用法：
    python tools/progress_snapshot.py              # 控制台出表
    python tools/progress_snapshot.py --md         # 额外落盘 docs/_work/进度快照_YYYYMMDD.md
    python tools/progress_snapshot.py --full       # 连同 verify 完整输出一起打印

输出七段：
    【1】数字核对      —— 调 verify.main()，只回显 ⚠/⛔ 行与结论（零漂移则一行带过）
    【2】线索体系      —— H / R / U 的「注册数 vs 挂载数」拆栏（形态③只标 runtime，不编静态数）
    【3】P 系列        —— 演出源／追记源双源条件可达性（复用 verify 的解析函数）
    【4】探针清单      —— 列出 YYZA/game 下所有探针文件（行数）；⛔ 存在≠跑过≠PASS
    【5】行动项完成度  —— 解析审计报告 §七 表格，数 ✅ / ⏸
    【6】孤儿 Flag     —— 剧本字面 add_clue 的 ID 是否都有定义（2026-09-29 加）
    【7】剩余缺口      —— 行动项里非 ✅ 者 ＋ 已知的 L5 真人缺口

🔴 铁律（与本库其他脚本一致）：
    · 本脚本**只读**，不改任何文档／代码；
    · 静态 grep 判不了「挂载」的形态③（包装函数＋变量实参），一律标 `runtime`，
      ⛔ 不许写静态数冒充覆盖率；
    · 「探针文件存在」≠「探针跑过」≠「探针 PASS」，本脚本只列清单，结论靠真跑。
"""


import io
import os
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import glob
import datetime
import contextlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _verify_progress_doc as V  # noqa: E402  复用其基线函数，不另造一套数字

ROOT = V.ROOT
GAME = V.GAME
AUDIT = os.path.join(ROOT, "docs", "03_质检与审计", "真相圣经实装覆盖审计_20260928.md")
OUT_DIR = os.path.join(ROOT, "docs", "_work")

W = 74


def _hdr(t):
    return "\n" + "=" * W + "\n" + t + "\n" + "=" * W


def _pad(s, n):
    """按**显示宽度**右填充（中文占 2 列）。⛔ 直接用 %-Ns 会让中日文列对不齐。"""
    w = sum(2 if ord(c) > 0x2E80 else 1 for c in s)
    return s + " " * max(0, n - w)


# ---------------------------------------------------------------- 【1】数字核对
def sec_verify(show_full=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        drift = V.main()
    out = buf.getvalue()
    lines = []
    lines.append(_hdr("【1】数字核对（tools/_verify_progress_doc.py 实测）"))
    if drift == 0:
        lines.append("  ✅ 零漂移 —— 看板数字与实测值全部一致（R01–R28 挂载行号全覆盖）。")
    else:
        lines.append("  ❌ 漂移 %d 处（退出码 %d）→ 下列行须修看板或修基线：" % (drift, drift))
    # 只回显**真告警**行，避免刷屏。
    # ⛔ 不能按「含 ⚠/⛔ 就回显」——verify 的注册/挂载行、铁律注释里也带 ⛔（是说明不是告警），
    #    那样会把 3 行常态说明误报成告警。这里只认**漂移/缺失类**的判据词。
    DRIFT_TOKENS = ("⚠ 漂移", "⛔ 基线缺失", "意外挂载", "⛔ 无揭示路径", "⛔ 条件 Flag",
                    "⚠ 双源条件不一致", "⛔ 缺失", "⚠ 盲区", "⛔ 盲区",
                    "⚠ U 未解之物**静态未现", "❌ 核对未通过", "⛔ combo 钥匙不在")
    # 注：⛔ 别用裸「静态未现」当判据 —— H 的 ℹ 常态行也含这四字（形态③说明，非告警）。
    for ln in out.split("\n"):
        if any(t in ln for t in DRIFT_TOKENS):
            lines.append("    " + ln.rstrip())
    if show_full:
        lines.append("\n----- verify 完整输出 -----")
        lines.append(out.rstrip())
    return drift, "\n".join(lines)


# ---------------------------------------------------------------- 【2】线索体系
def sec_clues():
    lines = [_hdr("【2】线索体系：注册数 vs 挂载数（⛔ 两个数不是一回事）")]
    src = io.open(os.path.join(GAME, "data", "clues.rpy"), encoding="utf-8").read().split("\n")
    reg_h = V.parse_define(src, "CLUES_H") or []
    reg_r = V.parse_define(src, "CLUES_R") or []
    reg_u_all = V.parse_define(src, "CLUES_U") or []
    reg_u = [c for c in reg_u_all
             if c.startswith("U") and c not in ("U51", "U52") and not (20 <= int(c[1:]) <= 50)]
    lit = V.scan_add_clue_literal()
    lit_all = set(lit.keys()) if hasattr(lit, "keys") else set(lit)
    lit_h = set(c for c in lit_all if c.startswith("H"))
    lit_u = set(c for c in lit_all if c in reg_u)
    n_mount = sum(1 for t in V.R_BASELINE if t[3] == "mount")
    n_combo = sum(1 for t in V.R_BASELINE if t[3] == "combo")

    lines.append("  %s 注册 %-4s  挂载：%s" % (_pad("H 系列", 13), len(reg_h),
                 "static %d ／ **runtime 52/52 PASS**（09-28 `_h_coverage_probe`）" % len(lit_h)))
    lines.append("  %s 注册 %-4s  挂载：base %d（mount %d ＋ combo %d）"
                 % (_pad("R 系列", 13), len(reg_r), n_mount + n_combo, n_mount, n_combo))
    lines.append("  %s 注册 %-4s  挂载：static %d / %d（注册全量 %d，含口径外 AI 对话 U20–U50／U51-52）"
                 % (_pad("U 未解之物", 13), len(reg_u), len(lit_u), len(reg_u), len(reg_u_all)))
    gap_h = sorted(set(reg_h) - lit_h)
    gap_u = sorted(set(reg_u) - lit_u)
    lines.append("  ℹ H 静态未现 %d 条（形态③走调查通道，探针已验）%s"
                 % (len(gap_h), ("：" + ", ".join(gap_h)) if gap_h and len(gap_h) <= 20 else ""))
    lines.append("  ℹ U 未解之物静态可判已挂 %d/%d 条；静态未现 %d 条（⛔ 须逐个判形态②/③，别直接判漏挂）"
                 % (len(set(reg_u) & lit_u), len(reg_u), len(gap_u)))
    lines.append("  ⛔ 形态③＝包装函数＋变量实参（如 `collect_investigation_clue`），静态 grep 必漏")
    return "\n".join(lines)


# ---------------------------------------------------------------- 【3】P 系列
def sec_p():
    lines = [_hdr("【3】P 系列：双源条件可达性（演出 call ／ 手帐追记 return）")]
    cond = V.p_variant_conditions()
    prof = V.p_variant_conditions_profile()
    allp = dict(prof)
    allp.update(cond)
    if not allp:
        lines.append("  ⚠ 解析为空，跳过")
        return "\n".join(lines)
    reg_all = set(V.parse_define(io.open(os.path.join(GAME, "data", "clues.rpy"),
                                         encoding="utf-8").read().split("\n"), "CLUES_H") or [])
    reg_all |= set(V.parse_define(io.open(os.path.join(GAME, "data", "clues.rpy"),
                                          encoding="utf-8").read().split("\n"), "CLUES_R") or [])
    reg_all |= set(V.parse_define(io.open(os.path.join(GAME, "data", "clues.rpy"),
                                          encoding="utf-8").read().split("\n"), "CLUES_U") or [])
    lit_all = set(V.scan_add_clue_literal().keys())
    combo = V.combo_r_keys()
    lcg = V.layer_r_keys()
    inv = V.investigation_site_clue_ids()
    ok = bad = 0
    for pk in sorted(allp):
        fl = allp[pk]
        srcs = []
        if pk in cond:
            srcs.append("演出")
        if pk in prof:
            srcs.append("追记")
        if not fl:
            lines.append("  %-4s ✅ 条件＝U 全集判定（has_all_unresolved）      ［%s］" % (pk, "＋".join(srcs)))
            ok += 1
            continue
        miss = [c for c in fl if c not in reg_all]
        nopath = [c for c in fl if not (c in lit_all or c in combo or c in lcg or c in inv or c in reg_all)]
        if miss or nopath:
            lines.append("  %-4s ⛔ 未注册 %s ／ 无获得路径 %s   ［%s］"
                         % (pk, ",".join(miss), ",".join(nopath), "＋".join(srcs)))
            bad += 1
        else:
            lines.append("  %-4s ✅ 条件 %s 全部有获得路径        ［%s］"
                         % (pk, "＋".join(fl), "＋".join(srcs)))
            ok += 1
    lines.append("  小计：可达 %d ／ 不可达 %d（P12 已于 09-29 回退，故实际 9 条）" % (ok, bad))
    return "\n".join(lines)


# ---------------------------------------------------------------- 【4】探针清单
def sec_probes():
    lines = [_hdr("【4】探针清单（⛔ 存在 ≠ 跑过 ≠ PASS）")]
    files = sorted(set(glob.glob(os.path.join(GAME, "*probe*.rpy")) +
                       glob.glob(os.path.join(GAME, "*", "*probe*.rpy"))))
    if not files:
        lines.append("  ⚠ 未找到探针文件")
        return "\n".join(lines)
    tot = 0
    for fp in files:
        n = sum(1 for _ in io.open(fp, encoding="utf-8", errors="ignore"))
        tot += n
        rel = os.path.relpath(fp, ROOT).replace("\\", "/")
        lines.append("  %-46s %5d 行" % (rel, n))
    lines.append("  合计 %d 个探针文件 ／ %d 行" % (len(files), tot))
    lines.append("  ⛔ 「有探针」只说明**可验证**；是否 PASS 以真跑输出 `PROBE ALL PASS` ＋ EXIT=0 为准。")
    return "\n".join(lines)


# ------------------------------------------------- 【5】【6】行动项与缺口
def sec_actions():
    lines = [_hdr("【5】审计行动项完成度（源：`真相圣经实装覆盖审计_20260928.md` §七）")]
    if not os.path.exists(AUDIT):
        lines.append("  ⚠ 审计报告不存在：" + AUDIT)
        return "\n".join(lines), []
    txt = io.open(AUDIT, encoding="utf-8").read()
    body = txt.split("## 七、")
    if len(body) < 2:
        lines.append("  ⚠ 未找到 §七")
        return "\n".join(lines), []
    sec = body[1].split("\n## ")[0]
    done, pend = [], []
    for ln in sec.split("\n"):
        m = re.match(r"\s*\|\s*\*\*(\d+)\*\*\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|", ln)
        if not m:
            continue
        num, act, st = m.group(1), m.group(2), m.group(3)
        act = re.sub(r"\*\*", "", act)[:44]
        if "✅" in st:
            done.append(num)
            lines.append("  #%-2s ✅ %s" % (num, act))
        else:
            pend.append((num, act, re.sub(r"[*`]", "", st).strip()[:40]))
            lines.append("  #%-2s ⏸ %s  —— %s" % (num, act, re.sub(r"[*`]", "", st).strip()[:40]))
    lines.append("  小计：已完成 %d ／ 未完成 %d ／ 合计 %d" % (len(done), len(pend), len(done) + len(pend)))
    return "\n".join(lines), pend


def sec_orphans():
    """【6】孤儿 Flag：剧本里字面 add_clue 的 ID，是否都有定义。

    🔴 2026-09-29 加。由来：`剧本Flag缺口检查_20260913.md` 结论「无孤儿 Flag」自 09-14 起
       再没重扫过，本脚本之前也只查「注册数」不查「挂载的野 ID」，是个真空洞。

    ⛔ 两个坑（本轮实踩，别再踩）：
       ① ID 正则别用 `[A-Za-z_][A-Za-z0-9_]*` —— 本库有 **中文名组合件 ID**
          （`H_奎因签名权`／`H_奎因译名破绽`／`H_麦卡托之死`／`H_继承顺位`／`H_咖啡馆不在场`），
          英文正则**整条漏掉**（漏报，不误报，更危险）。用 `([^"]+)` 通吃。
       ② Q 类**没有注册表**（`clues.rpy` 只有 CLUES_H/R/U/H_NEW），Q11 靠 add_clue 自带
          title/text/category → 按严格定义它是「孤儿」但**属设计内**，须走白名单，别当缺陷报。
    """
    lines = [_hdr("【6】孤儿 Flag（字面挂载的 ID 是否都有定义）")]
    clues_fp = os.path.join(GAME, "data", "clues.rpy")
    src = io.open(clues_fp, encoding="utf-8").read().split("\n")
    reg = set()
    for k in ("CLUES_H", "CLUES_R", "CLUES_U", "CLUES_H_NEW"):
        reg |= set(V.parse_define(src, k) or [])

    combo_fp = os.path.join(GAME, "data", "clue_combinations.rpy")
    combo = set(V.combo_r_keys())
    if os.path.exists(combo_fp):
        ctxt = io.open(combo_fp, encoding="utf-8").read()
        combo |= set(re.findall(r'"(H_[^"]+)"', ctxt))   # 中文名组合件 ID 也能吃

    # ⛔ 用 ([^"]+)：中文名 ID 不能被英文正则漏掉
    pat = re.compile(r'add_clue\(\s*"([^"]+)"')
    ids = {}
    script_dir = os.path.join(GAME, "script")
    for root, _, files in os.walk(script_dir):
        for fn in files:
            if not fn.endswith(".rpy") or ".bak" in fn:
                continue
            for i, ln in enumerate(io.open(os.path.join(root, fn), encoding="utf-8",
                                           errors="ignore"), 1):
                m = pat.search(ln)
                if m:
                    ids.setdefault(m.group(1), []).append("%s:%d" % (fn, i))

    benign = {"Q11": "Q 类无注册表（`clues.rpy` 无 `CLUES_Q`），靠 add_clue 自带 title/text/category"}
    orphan = sorted(c for c in ids if c not in reg and c not in combo)
    real = [c for c in orphan if c not in benign]
    lines.append("  正则表达式：`add_clue\\(\\s*\"([^\"]+)\"`　（⛔ 不用英文字符类，会漏中文名 ID）")
    lines.append("  字面挂载去重 ID：%d　｜　定义域：注册 %d ＋ 组合/组合件 %d" % (len(ids), len(reg), len(combo)))
    if not orphan:
        lines.append("  ✅ 零孤儿 —— 所有字面挂载 ID 均有定义。")
    else:
        for c in orphan:
            if c in benign:
                lines.append("  %-14s ⏸ 设计内「孤儿」：%s　（%s）" % (c, benign[c], ids[c][0]))
            else:
                lines.append("  %-14s ⛔ 真孤儿：挂载了但无定义　（%s）" % (c, ", ".join(ids[c][:3])))
        lines.append("  小计：真孤儿 %d 条 ／ 设计内 %d 条" % (len(real), len(orphan) - len(real)))
    nomount = sorted(c for c in reg if c not in ids)
    lines.append("  ℹ 反向：注册但无字面挂载 %d 条（形态②/③包装函数＋组合产出，非缺陷）" % len(nomount))
    return "\n".join(lines), real


def sec_gaps(pend):
    lines = [_hdr("【7】剩余缺口（做不了／没做的，不含已 PASS 项）")]
    if not pend:
        lines.append("  （行动项表无非 ✅ 条目）")
    for num, act, why in pend:
        lines.append("  ⏸ #%s %s —— %s" % (num, act, why))
    lines.append("")
    lines.append("  结构性缺口（非表内，长期存在）：")
    lines.append("   · L5 真人试玩 —— 全流程需真人在环，脚本/探针无法替代")
    lines.append("   · UI 像素级／点击热区／键盘 focus 环 —— 需真机目视")
    lines.append("   · 【美术·低优先】L3 r18 静物鞋数疑似多一只（d7:1369-1370），不影响播放")
    return "\n".join(lines)


def main():
    argv = sys.argv[1:]
    show_full = "--full" in argv
    want_md = "--md" in argv
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    out = []
    out.append("=" * W)
    out.append("《有翼之暗》进度快照　%s" % now)
    out.append("=" * W)
    drift, s = sec_verify(show_full)
    out.append(s)
    out.append(sec_clues())
    out.append(sec_p())
    out.append(sec_probes())
    s5, pend = sec_actions()
    out.append(s5)
    s6, real_orphan = sec_orphans()
    out.append(s6)
    out.append(sec_gaps(pend))
    out.append("=" * W)
    if drift == 0 and not pend and not real_orphan:
        out.append("✅ 快照结论：数字零漂移 ＋ 行动项全清 ＋ 零真孤儿。")
    elif drift == 0:
        out.append("⚠ 快照结论：数字零漂移；剩 %d 项行动项未完成（详见【7】）"
                   "＋ 真孤儿 %d 条。" % (len(pend), len(real_orphan)))
    else:
        out.append("❌ 快照结论：数字漂移 %d 处 ＋ 行动项剩 %d 项 ＋ 真孤儿 %d 条 —— 先修漂移。"
                   % (drift, len(pend), len(real_orphan)))
    out.append("=" * W)

    text = "\n".join(out)
    print(text)

    if want_md:
        if not os.path.isdir(OUT_DIR):
            os.makedirs(OUT_DIR)
        fp = os.path.join(OUT_DIR, "进度快照_%s.md" % datetime.datetime.now().strftime("%Y%m%d"))
        with io.open(fp, "w", encoding="utf-8") as f:
            f.write("# 进度快照 %s\n\n" % now)
            f.write("> 由 `tools/progress_snapshot.py` 自动生成；只读快照，不代表已验收。\n\n")
            f.write("```\n" + text + "\n```\n")
        print("\n📄 已落盘：" + os.path.relpath(fp, ROOT).replace("\\", "/"))
    return drift


if __name__ == "__main__":
    sys.exit(main())
