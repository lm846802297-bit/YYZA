# -*- coding: utf-8 -*-
"""gen_probe_snapshot.py —— 12 个真机探针的「结论快照」生成器（2026-10-26 新建）。

⭐ 为什么需要快照（主人 2026-10-26 点名）：
   探针产物是**逐次覆盖**的（每次跑都 `io.open(..., "w")` 重写），
   所以「上一次的结论」永远消失。⇒ 改动前后无法比对「哪条结论变了」。

   2026-10-26 实证代价：`_si_probe` 的 L5 断言自 2026-10-10 起就是**错的**
   （实装改措辞后探针没同步），但因为没人保留旧结论，这个假红潜伏了 11 个月 ——
   它 11 个月里根本没被跑过，跑起来才暴露。

本器做什么：
   ① 读 `PROBE_MANIFEST`（与 `check_probe_mount.py` 同一份事实源，⛔ 不另抄一份）
   ② 对每个探针产物：抽 PASS/FAIL 计数、FAIL 明细、产物 mtime、字节数
   ③ 与**上一份快照**（`docs/03_质检与审计/探针结论快照_<date>.json`）逐条 diff：
      · 新增 FAIL / FAIL 消失 / PASS 数变化 / 产物过期 ⇒ 逐条列出
   ④ 输出 Markdown（人看）＋ JSON（机器可比对）

⛔ 只读产物、只写快照文档；⛔ 不跑探针（跑探针是 `_run_migrated_probes.py` 的事）。

用法：
    python tools/gen_probe_snapshot.py                    # 生成当天快照并与上一份比对
    python tools/gen_probe_snapshot.py --baseline <path>  # 指定比对基线
    python tools/gen_probe_snapshot.py --no-diff          # 只生成不比对
"""
import argparse
import glob
import io
import os
import re
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SNAP_DIR = os.path.join(ROOT, "docs", "03_质检与审计")

# 从 check_probe_mount 复用清单（⛔ 不另抄一份：抄了就漂移）
sys.path.insert(0, HERE)
import wb_io  # noqa: E402  判据 35hz/35ia：写盘一律走 write_checked
try:
    from check_probe_mount import PROBE_MANIFEST
except Exception as e:  # pragma: no cover
    print("!! 无法导入 PROBE_MANIFEST：%r" % (e,))
    sys.exit(2)

RE_PASS = re.compile(r"^\s*(?:PASS|✅)\s+(.*)$")
RE_FAIL = re.compile(r"^\s*(?:FAIL|❌)\s+(.*)$")
RE_COUNT = re.compile(r"PASS\s*=\s*(\d+)\s*[｜|/]\s*FAIL\s*=\s*(\d+)")


def read_text(p):
    try:
        return io.open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def analyse(env, pats, desc):
    """返回该探针的结论摘要。"""
    files = []
    for pat in pats:
        files.extend(glob.glob(os.path.join(ROOT, pat)))
    if not files:
        return {"env": env, "desc": desc, "files": 0, "mtime": None,
                "pass": 0, "fail": 0, "fails": [], "verdict": "从未产出"}

    newest = max(files, key=os.path.getmtime)
    txt = read_text(newest) if newest.endswith(".txt") else ""

    n_pass = n_fail = 0
    fails = []
    if txt:
        for line in txt.split("\n"):
            m = RE_COUNT.search(line)
            if m:
                n_pass = max(n_pass, int(m.group(1)))
                n_fail = max(n_fail, int(m.group(2)))
                continue
            if RE_FAIL.match(line):
                fails.append(RE_FAIL.match(line).group(1)[:110])
            elif RE_PASS.match(line):
                n_pass += 1
        if fails:
            n_fail = max(n_fail, len(fails))

    if not txt:
        verdict = "截图产物（无断言文本）"
    elif fails or n_fail:
        verdict = "FAIL"
    elif n_pass:
        verdict = "PASS"
    else:
        verdict = "无断言（统计型/说明型产物）"

    return {
        "env": env,
        "desc": desc,
        "files": len(files),
        "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(newest))),
        "mtime_ts": os.path.getmtime(newest),
        "pass": n_pass,
        "fail": n_fail,
        "fails": fails,
        "verdict": verdict,
        "newest": os.path.relpath(newest, ROOT).replace("\\", "/"),
    }


def find_prev():
    hist = sorted(glob.glob(os.path.join(SNAP_DIR, "探针结论快照_*.json")))
    return hist[-1] if hist else None


def load_prev(path):
    try:
        import json
        d = json.load(io.open(path, encoding="utf-8"))
        return {x["env"]: x for x in d.get("probes", [])}
    except Exception:
        return {}


def load_history():
    """读全部历史快照，按日期升序返回 [(date, {env: probe})]。"""
    import json
    hist = []
    for p in sorted(glob.glob(os.path.join(SNAP_DIR, "探针结论快照_*.json"))):
        m = re.search(r"(\d{8})", os.path.basename(p))
        if not m:
            continue
        try:
            d = json.load(io.open(p, encoding="utf-8"))
            hist.append((m.group(1), {x["env"]: x for x in d.get("probes", [])}))
        except Exception:
            continue
    return hist


def build_trend(hist, min_points=2):
    """生成趋势行：每条探针在历次快照里的 FAIL 数 / PASS 数走向。

    ⭐ 为什么需要趋势（主人 2026-10-26 点名）：
       单点 diff 只能看「这次 vs 上次」；若某探针的 PASS 数**连续几次缓慢下降**
       （例：49→47→45），每次都只是「变化」而不一定是「FAIL」，单点比对看不出退化。
       趋势视图把历次的 FAIL/PASS 排成一行，退化一眼可见。

    返回 (rows, notes)：
      rows  = [(env, [(date, fail, pass, verdict), …], 趋势判定)]
      notes = 提示文本列表（数据不足 / 退化 / 恢复）
    """
    notes = []
    if len(hist) < min_points:
        notes.append("历史快照仅 %d 份（趋势至少需 %d 份）⇒ 趋势视图暂缺。" % (len(hist), min_points))
        return [], notes

    envs = sorted({e for _d, snaps in hist for e in snaps})
    rows = []
    for env in envs:
        seq = []
        for date, snaps in hist:
            p = snaps.get(env)
            if not p:
                seq.append((date, None, None, "—"))
            else:
                seq.append((date, p.get("fail", 0), p.get("pass", 0), p.get("verdict", "?")))
        known = [x for x in seq if x[3] != "—"]

        # 退化判定（2026-10-26 修：⛔ 不能用「首尾比」）
        #   🔴 实证 bug：SI_PROBE 序列 F0→F0→F2→F0，首尾都是 0 ⇒ 判「平稳」，
        #      而真实退化在**中间**（第 3 次掉到 F2）。⇒ 必须看**全程**：
        #      ① 任一时刻 FAIL > 序列首个 FAIL ⇒ 曾退化过（并给出最大值）
        #      ② PASS 出现过下降再回升 ⇒ 也算「曾下降」（疑漏断言），单列
        verdict = "平稳"
        fails = [x[1] for x in known]
        passes = [x[2] for x in known]
        if len(known) >= 2:
            f_first, f_max = fails[0], max(fails)
            p_first, p_min = passes[0], min(passes)
            if f_max > f_first:
                i_max = fails.index(f_max)
                verdict = "🔴 曾 FAIL 上升（第 %d 次达 %d）" % (i_max + 1, f_max)
            elif fails[-1] < f_first and f_max == f_first:
                verdict = "🟢 改善"
            elif len(passes) >= 3 and p_min < p_first:
                i_min = passes.index(p_min)
                verdict = "🟡 PASS 曾下降（第 %d 次至 %d）" % (i_min + 1, p_min)
        rows.append((env, seq, verdict))

        if verdict.startswith("🔴"):
            notes.append("%s：FAIL 序列 %s（峰值 %d，需查那次为何失败）"
                         % (env, fails, max(fails)))
        elif verdict.startswith("🟡"):
            notes.append("%s：PASS 序列 %s（曾降至 %d，需查是否漏断言）"
                         % (env, passes, min(passes)))
    return rows, notes


def main():
    ap = argparse.ArgumentParser(description="12 个真机探针的结论快照")
    ap.add_argument("--baseline", default="", help="比对基线 JSON（默认取最近一份快照）")
    ap.add_argument("--no-diff", action="store_true", help="只生成不比对")
    ap.add_argument("--stale-days", type=int, default=30)
    args = ap.parse_args()

    today = time.strftime("%Y%m%d")
    results = [analyse(env, pats, desc) for env, _lab, pats, desc in PROBE_MANIFEST]

    prev_path = "" if args.no_diff else (args.baseline or (find_prev() or ""))
    prev = load_prev(prev_path) if prev_path and os.path.exists(prev_path) else {}

    # ---------- 逐条 diff ----------
    diffs = []
    now = time.time()
    for r in results:
        env = r["env"]
        if r.get("mtime_ts"):
            r["days"] = round((now - r["mtime_ts"]) / 86400.0, 1)
        else:
            r["days"] = None
        if not prev:
            continue
        p = prev.get(env)
        if not p:
            diffs.append("🆕 %-30s 新增条目" % env)
            continue
        if p.get("verdict") != r["verdict"]:
            diffs.append("⚠️ %-30s 结论变化：%s → %s" % (env, p.get("verdict"), r["verdict"]))
        if p.get("pass") != r["pass"] or p.get("fail") != r["fail"]:
            diffs.append("📊 %-30s 计数变化：PASS %s→%s ／ FAIL %s→%s"
                         % (env, p.get("pass"), r["pass"], p.get("fail"), r["fail"]))
        new_f = [f for f in r["fails"] if f not in (p.get("fails") or [])]
        gone_f = [f for f in (p.get("fails") or []) if f not in r["fails"]]
        for f in new_f:
            diffs.append("❌ %-30s 新增 FAIL：%s" % (env, f))
        for f in gone_f:
            diffs.append("✅ %-30s FAIL 消失：%s" % (env, f))

    # ---------- JSON ----------
    os.makedirs(SNAP_DIR, exist_ok=True)
    jpath = os.path.join(SNAP_DIR, "探针结论快照_%s.json" % today)
    import json
    wb_io.write_checked(jpath, json.dumps({
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "baseline": os.path.basename(prev_path) if prev_path else None,
        "probes": results,
    }, ensure_ascii=False, indent=1), "\n", must_contain=('"probes"',))

    # ---------- Markdown ----------
    mdpath = os.path.join(SNAP_DIR, "探针结论快照_%s.md" % today)
    L = []
    L.append("# 真机探针结论快照 · %s" % time.strftime("%Y-%m-%d"))
    L.append("")
    L.append("> 由 `tools/gen_probe_snapshot.py` 生成，⛔ 勿手改。")
    L.append("> 用途：探针产物是**逐次覆盖**的，本快照保留每次的结论，供日后比对「哪次改动让哪条结论变了」。")
    L.append("> 清单与 `tools/check_probe_mount.py` 的 `PROBE_MANIFEST` 同源（13 条）。")
    L.append("")
    if prev_path:
        L.append("**比对基线**：`%s` ｜ 差异 %d 条" % (os.path.basename(prev_path), len(diffs)))
    else:
        L.append("**比对基线**：无（首份快照）")
    L.append("")
    L.append("| 探针 | 说明 | 结论 | PASS | FAIL | 产物 | 最后产出 | 天数 |")
    L.append("|---|---|---|---:|---:|---:|---|---:|")
    for r in results:
        v = r["verdict"]
        mark = {"PASS": "✅ PASS", "FAIL": "❌ FAIL", "从未产出": "⛔ 从未产出"}.get(v, v)
        L.append("| `%s` | %s | %s | %d | %d | %d | %s | %s |"
                 % (r["env"], r["desc"], mark, r["pass"], r["fail"], r["files"],
                    r.get("mtime") or "—", r.get("days") if r.get("days") is not None else "—"))
    L.append("")

    all_fails = [(r["env"], f) for r in results for f in r["fails"]]
    if all_fails:
        L.append("## FAIL 明细")
        L.append("")
        for env, f in all_fails:
            L.append("- `%s`：%s" % (env, f))
        L.append("")

    if prev_path:
        L.append("## 与基线比对")
        L.append("")
        if diffs:
            for d in diffs:
                L.append("- %s" % d)
        else:
            L.append("- （无变化）")
        L.append("")

    stale = [r for r in results if r.get("days") is not None and r["days"] > args.stale_days]
    never = [r for r in results if r["verdict"] == "从未产出"]
    if stale or never:
        L.append("## 需补跑")
        L.append("")
        for r in never:
            L.append("- ⛔ `%s` 从未产出 ⇒ `python tools/_run_migrated_probes.py --only %s`"
                     % (r["env"], r["env"].replace("YYZA_", "")))
        for r in stale:
            L.append("- ⚠️ `%s` 最后产出 %s（%s 天前）" % (r["env"], r["mtime"], r["days"]))
        L.append("")

    # ---------- 趋势视图（2026-10-26 加）----------
    hist = load_history()
    trend_rows, trend_notes = build_trend(hist)
    L.append("## 趋势")
    L.append("")
    if not trend_rows:
        for n in trend_notes:
            L.append("- %s" % n)
        L.append("")
    else:
        L.append("> 历次快照的 FAIL/PASS 走向。**单点 diff 只看「这次 vs 上次」**；")
        L.append("> 连续缓慢下降（如 PASS 49→47→45）在单点里不算变化，却在趋势里一眼可见。")
        L.append("")
        L.append("| 探针 | " + " | ".join(d for d, _s in hist) + " | 趋势 |")
        L.append("|---|" + "---:|" * len(hist) + "---|")
        for env, seq, verdict in trend_rows:
            cells = []
            for date, fail, p_, v in seq:
                cells.append("—" if fail is None else "F%d/P%d" % (fail, p_))
            L.append("| `%s` | %s | %s |" % (env, " | ".join(cells), verdict))
        L.append("")
        if trend_notes:
            L.append("**趋势警示**")
            L.append("")
            for n in trend_notes:
                L.append("- ⚠️ %s" % n)
            L.append("")

    wb_io.write_checked(mdpath, "\n".join(L) + "\n", "\n",
                        must_contain=("# 真机探针结论快照",))

    # ---------- 控制台 ----------
    print("=" * 78)
    print("gen_probe_snapshot —— 真机探针结论快照")
    print("=" * 78)
    print("%-30s %-10s %5s %5s  %s" % ("ENV", "结论", "PASS", "FAIL", "最后产出"))
    for r in results:
        print("%-30s %-10s %5d %5d  %s" % (r["env"], r["verdict"], r["pass"], r["fail"],
                                           r.get("mtime") or "—"))
    n_fail = sum(1 for r in results if r["verdict"] == "FAIL")
    n_never = len(never)
    print("\n汇总：PASS %d ｜ FAIL %d ｜ 从未产出 %d ｜ 共 %d"
          % (sum(1 for r in results if r["verdict"] == "PASS"), n_fail, n_never, len(results)))
    if prev_path:
        print("比对基线：%s ｜ 差异 %d 条" % (os.path.basename(prev_path), len(diffs)))
        for d in diffs:
            print("  " + d)
    if trend_rows:
        print("\n趋势（%d 份快照）：" % len(hist))
        n_bad = 0
        for env, seq, v in trend_rows:
            if v != "平稳":
                print("  %-30s %s" % (env, v))
                n_bad += 1
        if not n_bad:
            print("  全部平稳")
    print("\n📄 %s" % os.path.relpath(mdpath, ROOT))
    print("📄 %s" % os.path.relpath(jpath, ROOT))
    # ⛔ 退出码恒 0：本器是「记录」不是「判定」，判红会与 check_probe_mount 重复
    return 0


if __name__ == "__main__":
    sys.exit(main())
