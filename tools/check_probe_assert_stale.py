# -*- coding: utf-8 -*-
"""check_probe_assert_stale.py —— 探针断言「过期」门禁（v3：措辞 + 结构双轨）。

⭐⭐ 治什么（两种真实失效形态，⛔ 都不是理论风险）：
  ① **措辞类**：探针 `_chk("谁写的" in _a5, …)`；实装换措辞（`谁写的`→`谁安排的`，
     2026-10-10 裁定「词根统一」）探针没跟 ⇒ 一跑就 FAIL，**看着像新 bug，实为断言过期**。
     实证：`_si_probe` 这条假红潜伏到 2026-10-26（因该探针挂 `label start` 从未执行，判据 35mx）。
  ② **结构类**：探针 `_chk("mr_check_all_newly_available()" in _body, …)` 断言某函数体含某行；
     实装重构后那行没了 ⇒ 同样报 FAIL、同样像新 bug。
     实证：`_mr_probe`／`_search_probe` 共 22 条这类断言。

🔴🔴 作用域纪律（v1 假阳的教训，⛔ 永久适用）：
   v1 拿**整个实装库**比断言字符串 ⇒ 报「谁写的」在实装里 6 次 ⇒ 判 `_si_probe` 过期。
   **那是假阳**：6 次全在**剧情台词**里（`kazuki "（…又是谁写的？）"`），属现象层正常对白，
   `开发进度.md:8973` 明列「⛔ 分诊保留（合规）」。
   ⇒ 必须沿「断言对象 → 其数据源」追溯到**那一小块**再比，见 `tools/_probe_scope.py`：
       ① 措辞·返回常量：`_a5=si_answer()` → `def si_answer` → `return SI_BAN_L5_MOTIVE[0]`
       ② 结构·源文件　：`_toast_src = _rd(os.path.join("screens","x.rpy"))`
       ③ 结构·label块 ：`_body = _blocks.get(_lab)` ← `re.split(…, _trig_src)`
   ⛔ 三类都解析不出 ⇒ 标「作用域未知」并跳过，**不许退回全库比**。

🔴 退出码语义（判据 35pe/35pd）：
     rc=0 ＝ 无过期嫌疑
     rc=1 ＝ 有过期嫌疑（逐条点名 探针:行号 ＋ 内容 ＋ 作用域 ＋ 命中数）
     rc=2 ＝ 扫描面为空（探针 0 ／ 实装 0 ／ 参与校验 0 ⇒ 不可信；判据 35ny）

⚠️ 其他口径：
   · **必须剥 `#` 注释**：实证「谁写的」原文 2 处、剥注释后 0 处（只残余注释）。
   · 白名单只留**真非断言**的：id 形态（`R15`）、`store.`/表变量（验的是运行期状态，
     不读源码）、纯符号。⛔ 不再一刀切跳过全部结构类（v2 就是这么漏掉 22 条的）。
   · `_chk` 与 `_srch_chk` 都算断言。

⛔ 只读：不写盘、不改任何文件。`--game` 仅用于阳性对照。
"""
import argparse
import glob
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DEFAULT_GAME = os.path.join(REPO, "YYZA", "game")

sys.path.insert(0, HERE)
import _probe_scope as PS  # noqa: E402

# `_chk("X" in expr, …)` / `_srch_chk("X" in expr, …)`
RE_CHK = re.compile(r'_(?:srch_)?chk\(\s*"([^"]{2,80})"\s*(not\s+)?in\s+([^,]+?)\s*,', re.S)

# 真非断言：id 形态 / 纯符号
# 🔴 2026-10-27 修正：**删掉「纯标识符」这条规则**。
#   实证：它把 `timer`／`mr_pending_notify` 两条**合法结构断言**误拦
#   （`_chk("timer" in _toast_src, …)` 是在查源文件里有没有 timer 语句）
#   ⇒ 结构·源文件 4 条被压成 3 条，漏检而不自知。
#   ⇒ 判据：**「纯标识符」不等于「无意义」**——它在 `in <源码变量>` 语境下正是要查的关键字。
#     真无意义的断言（如 `_chk("x" in y)` 查单个字母）由「长度 ≥2」＋作用域校验兜住。
SKIP_PATTERNS = [
    re.compile(r"^[A-Z]{1,3}\d{2,}$"),
    re.compile(r"^[\s\W]+$"),
]
# 验运行期状态（不读源码 ⇒ 无法静态核，⛔ 不判红也不假绿，单列）
SKIP_EXPR = re.compile(r"^(?:store|INVESTIGATION_MAP|CLUES|_common_ids|_state|_flags)\b|"
                       r"\bmr_available_ids\(|_newB$|_r\d\[")


# 探针日志（2026-10-27 加）：运行期断言的正解——从**探针自己的日志**复核实测值，
#  ⛔ 不改探针、⛔ 不静态猜。
#  原理：`_chk(cond, "msg（{}）".format(实际值))` 在日志里落成 `OK: msg（实际值）`，
#  ⇒ 只要日志该行含断言的期望串 ⇒ 这条运行期断言「实测通过」。
#  ⚠️ 前提：日志必须**新鲜**（mtime 在 N 天内），否则是旧结论冒充 ⇒ 不采信。
PROBE_LOGS = {
    "_mr_probe": "tools/_mr_probe.log",
    "_search_probe": "tools/_search_probe.log",
    "_si_probe": "tools/_si_probe.log",
    "_l5_hardcore_probe": "tools/_l5_hardcore_probe.log",
}
LOG_FRESH_DAYS = 7


def find_log(probe_rel, root):
    """由探针文件名（不含 .rpy）找其日志；找不到返回 None。"""
    stem = os.path.splitext(os.path.basename(probe_rel))[0]
    cand = PROBE_LOGS.get(stem)
    if cand:
        p = os.path.join(REPO, cand)
        if os.path.exists(p):
            return p
    # 兜底：tools/<stem>.log
    p = os.path.join(REPO, "tools", stem + ".log")
    return p if os.path.exists(p) else None


def _msg_hint(clean, m):
    """取 `_chk(cond, "说明文本" ...)` 里的说明文本（作日志精确定位的线索）。"""
    seg = clean[m.end():m.end() + 260]
    mm = re.search(r'"([^"]{4,90})"', seg)
    return mm.group(1) if mm else ""


def verify_runtime_in_log(expected, log_path, fresh_days, hint=""):
    """在探针日志里找「OK: …期望串…」的行。返回 (状态, 证据行, 日志天数)。

    ⚠️ `hint`（断言的说明文本片段）用于**优先精确命中**：同一个串可能出现在多行 OK 里
    （实证：`MR_L5_001` 在 4 行日志出现，其中只有「B L5 一周目 → MR_L5_001 冒出」
    是 `_mr_probe:893` 那条断言的判定行）⇒ ⛔ 不能简单取 hits[-1]，
    必须先用 hint 过滤，命中不了再退回取最后一条并标「间接证据」。
    """
    import time as _t
    if not log_path:
        return "no-log", "", None
    days = (_t.time() - os.path.getmtime(log_path)) / 86400.0
    txt = io.open(log_path, encoding="utf-8", errors="replace").read()
    hits = [l.strip() for l in txt.split("\n") if expected in l and " OK: " in l]
    if not hits:
        return ("stale-log" if days > fresh_days else "not-run"), "", round(days, 1)
    if days > fresh_days:
        return "stale-log", hits[-1], round(days, 1)

    # 优先：hint 出现在同一行 ⇒ 就是这条断言的判定行
    if hint:
        core = re.sub(r"[（(].*$", "", hint).strip()[:16]
        for h in hits:
            if core and core in h:
                return "verified", h, round(days, 1)
        # 退一步：hint 的任何 6 字以上片段
        for seg in re.split(r"[\s（）()＝=→·]+", hint):
            if len(seg) >= 6 and any(seg in h for h in hits):
                return "verified", next(h for h in hits if seg in h), round(days, 1)
    return "verified-indirect", hits[-1], round(days, 1)


def main():
    ap = argparse.ArgumentParser(description="探针断言是否已与被测实装脱节（v3 措辞+结构）")
    ap.add_argument("--game", default=DEFAULT_GAME)
    ap.add_argument("--max-print", type=int, default=50)
    args = ap.parse_args()

    game = os.path.abspath(args.game)
    print("=" * 78)
    print("check_probe_assert_stale —— 探针断言 × 被测实装（v3 措辞 + 结构双轨）")
    print("=" * 78)
    print("扫描面: %s" % game)

    if not os.path.isdir(game):
        print("\n❌ 目录不存在 ⇒ 扫描面为空，不可信（判据 35ny）")
        print("=" * 78)
        return 2

    allrpy = glob.glob(os.path.join(game, "**", "*.rpy"), recursive=True)
    probes = [f for f in allrpy if re.search(r"[\\/]_[^\\/]*probe", f, re.I)]
    impl = [f for f in allrpy if f not in probes]
    if not probes or not impl:
        print("\n❌ 探针 %d ／ 实装 %d ⇒ 扫描面为空，不可信" % (len(probes), len(impl)))
        print("=" * 78)
        return 2

    impl_blob = "\n".join(PS.strip_comments(io.open(f, encoding="utf-8", errors="replace").read())
                          for f in impl)
    print("探针 %d ｜ 实装 %d（剥注释后 %d 字符）" % (len(probes), len(impl), len(impl_blob)))

    stale = []
    unknown = []
    runtime = []
    runtime_ok = []
    runtime_weak = []
    by_kind = {}
    checked = skipped = 0

    for f in sorted(probes):
        try:
            clean = PS.strip_comments(io.open(f, encoding="utf-8", errors="replace").read())
        except OSError:
            continue
        rel = os.path.relpath(f, game).replace("\\", "/")
        for m in RE_CHK.finditer(clean):
            s, neg, expr = m.group(1), bool(m.group(2)), m.group(3).strip()
            ln = clean.count("\n", 0, m.start()) + 1
            if any(p.search(s) for p in SKIP_PATTERNS):
                skipped += 1
                continue
            if SKIP_EXPR.search(expr):
                # 🔴 2026-10-27：不再只标「不适用」——改为**从探针日志复核实测值**。
                #   实证：`_mr_probe` 真机跑后 415 条 OK／0 FAIL，`凑不成`／`排过了`
                #   两条都能在日志找到「OK: …（实际值）…」⇒ 完全可核，⛔ 不必改成探针。
                # 🔴 反向断言（`not in`）⛔ 不能靠「日志里出现该串」判通过 —— 语义相反：
                #   通过时日志里恰恰**不该**出现它（或出现在"不可用"名单里）。
                #   实证：`_mr_probe:385` 是 `_chk("MR_W2_001" not in mr_available_ids(), …)`，
                #   而日志 OK 行里照样含 MR_W2_001（因为它出现在**别的**可用列表里）
                #   ⇒ 若按「出现即通过」，会把反向断言误判成已复核。
                #   ⇒ 反向运行期断言只认「该探针日志整体无 FAIL」（弱证据），单列。
                if neg:
                    # ⚠️ ALL PASS 是**独立一行**（`====== PROBE ALL PASS ======`），
                    #    不含 " OK: " ⇒ ⛔ 不能走 verify_runtime_in_log（它按 OK 行过滤）。
                    lp = find_log(f, game)
                    if lp:
                        import time as _t2
                        _d = (_t2.time() - os.path.getmtime(lp)) / 86400.0
                        _txt = io.open(lp, encoding="utf-8", errors="replace").read()
                        if "PROBE ALL PASS" in _txt and _d <= LOG_FRESH_DAYS:
                            runtime_weak.append("%s:%d 「%s」 not in（探针日志 ALL PASS · %.1f 天前，弱证据）"
                                                % (rel, ln, s[:22], _d))
                        else:
                            runtime.append("%s:%d 「%s」 not in（日志无 ALL PASS 或已过期 %.1f 天）"
                                           % (rel, ln, s[:22], _d))
                    else:
                        runtime.append("%s:%d 「%s」 not in（无探针日志）" % (rel, ln, s[:22]))
                    continue
                st, ev, days = verify_runtime_in_log(s, find_log(f, game), LOG_FRESH_DAYS,
                                                     _msg_hint(clean, m))
                if st == "verified":
                    runtime_ok.append("%s:%d 「%s」 ← %s" % (rel, ln, s[:24], ev[-58:]))
                elif st == "stale-log":
                    runtime.append("%s:%d 「%s」 日志 %s 天前（超 %d 天不采信）"
                                   % (rel, ln, s[:24], days, LOG_FRESH_DAYS))
                elif st == "not-run":
                    runtime.append("%s:%d 「%s」 日志在但无该断言记录（%s 天前）"
                                   % (rel, ln, s[:24], days))
                else:
                    runtime.append("%s:%d 「%s」 无探针日志" % (rel, ln, s[:24]))
                continue
            scope, kind, why = PS.resolve(clean, expr, game, impl_blob)
            if scope is None:
                unknown.append("%s:%d 「%s」 —— %s" % (rel, ln, s[:26], why))
                continue
            checked += 1
            by_kind[kind] = by_kind.get(kind, 0) + 1
            n = scope.count(s)
            if not neg and n == 0:
                stale.append((rel, ln, s, "正向断言，作用域内 0 命中", kind, why, n))
            elif neg and n >= 3:
                stale.append((rel, ln, s, "反向断言，作用域内仍 %d 次" % n, kind, why, n))

    print("\n① 断言统计")
    print("   参与校验 %d ｜ 跳过 %d ｜ 运行期复核(强) %d ｜ 运行期复核(弱) %d ｜ 未复核 %d ｜ 未知 %d ｜ 过期 %d"
          % (checked, skipped, len(runtime_ok), len(runtime_weak), len(runtime), len(unknown), len(stale)))
    for k in sorted(by_kind):
        print("     · %-16s %d 条" % (k, by_kind[k]))

    if runtime_ok:
        print("\n② 运行期断言 · 已从探针日志复核通过: %d" % len(runtime_ok))
        for r in runtime_ok[:6]:
            print("   ✅ %s" % r)
        if len(runtime_ok) > 6:
            print("   … 其余 %d 条略" % (len(runtime_ok) - 6))

    if runtime_weak:
        print("\n③ 运行期反向断言 · 弱证据（探针日志 ALL PASS，⛔ 不到单条粒度）: %d" % len(runtime_weak))
        for r in runtime_weak[:8]:
            print("   ○ %s" % r)

    if runtime:
        print("\n④ 运行期断言 · 未能复核（⛔ 不判红也不假绿，需真机跑该探针）: %d" % len(runtime))
        for r in runtime[:8]:
            print("   · %s" % r)
        if len(runtime) > 8:
            print("   … 其余 %d 条略" % (len(runtime) - 8))
        print("   ⇒ 补跑：`YYZA_<PROBE>=1` 起一次游戏，再跑本器")

    if unknown:
        print("\n⑤ 作用域未知（⛔ 不拿全库猜——v1 的错就是这么来的）: %d" % len(unknown))
        for u in unknown[:8]:
            print("   · %s" % u)
        if len(unknown) > 8:
            print("   … 其余 %d 条略" % (len(unknown) - 8))

    if stale:
        print("\n⑥ 过期嫌疑（逐条核：实装改了 / 探针误改）: %d" % len(stale))
        for rel, ln, s, d, kind, why, n in stale[: args.max_print]:
            print("   ❌ %s:%d 「%s」" % (rel, ln, s[:34]))
            print("        %s ｜ %s（命中 %d）" % (d, kind, n))
            print("        作用域: %s" % why[:88])
        if len(stale) > args.max_print:
            print("   … 其余 %d 条略" % (len(stale) - args.max_print))
        print("\n   ⇒ 修法：查该串的裁定记录（看板／git log）：")
        print("     实装是**有意改的** ⇒ 改探针断言；实装是**误改** ⇒ 改实装。")

    print("\n" + "=" * 78)
    if stale:
        print("OVERALL: FAIL  （过期嫌疑 %d · 参与校验 %d）" % (len(stale), checked))
        print("=" * 78)
        return 1
    if checked == 0:
        print("OVERALL: CHECK  ⛔ 零条参与校验 ⇒ 不可信（判据 35ny），检查抽取正则")
        print("=" * 78)
        return 2
    print("OVERALL: PASS  （参与校验 %d · 复核强 %d／弱 %d · 未复核 %d · 跳过 %d · 未知 %d）"
          % (checked, len(runtime_ok), len(runtime_weak), len(runtime), skipped, len(unknown)))
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
