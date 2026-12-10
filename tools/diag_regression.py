#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diag_regression.py —— 一键回归的「分诊小工具」：把 `--summary-json` 直读成红名单。

为什么存在（判据 35ss·补3，2026-10-25）：
    以前分诊要 `python tools/run_checks.py --quiet | tail -22` 再人肉从截屏里抄文件与尾巴，
    既慢又容易抄错（且 `--quiet` 只给汇总行＋若干行明细，长尾巴会被截）。
    `run_checks.py` 现在有 `--summary-json`（stdout 只给一个 JSON 对象）⇒ 本工具直接吃它，
    一步给出「计数行 ＋ 每个红器的 rc／尾巴 ＋ 复核/ENV 名单」，⛔ 不再需要任何 `tail`。

用法：
    python tools/diag_regression.py                # 现在就跑一次全量回归，再分诊（≈18s）
    python tools/diag_regression.py --gate-only    # 只跑门禁（≈15s）
    python tools/diag_regression.py --from-json 路径.json     # 读已有 JSON（不跑回归）
    python tools/diag_regression.py --from-json -            # 从 stdin 读
    python tools/diag_regression.py --tail 240     # 每条尾巴字符数（默认 160）

⭐ 特例（判据 35ss·补4）：`_verify_progress_doc.py` 红时，本工具改跑它的 `--json` 拿逐条
   `kind/id/file/doc_line/real_line`（⛔ 不再倾倒 26 万字符「对账」正文、tail 也只剩一句结论）。

⛔ 本工具**只陈述事实、不下结论**：某个红灯该不该修、该谁修，仍按 `checkers.json` 的判据与
   归属证据（mtime／`git status`）判（判据 35kb/35mu）。退出码 0＝无红、1＝有红、2＝拿不到 JSON。
"""
import io
import json
import os
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 🔴 判据 35hk 第二形态：本工具 spawn 子进程（run_checks／_verify_progress_doc），
#    子进程 stdout 若落 GBK，被调器一 print「✅/⚠️」就 UnicodeEncodeError ⇒ 分诊假红。
#    模块级 setdefault 一处到底（`check_spawn_env_wide.py` 会检查这一条是否存在）。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")


def load(args):
    """返回 summary JSON（dict）或 None。"""
    src = None
    for i, a in enumerate(args):
        if a == "--from-json" and i + 1 < len(args):
            src = args[i + 1]
        elif a.startswith("--from-json="):
            src = a.split("=", 1)[1]
    if src is not None:
        try:
            raw = sys.stdin.read() if src == "-" else io.open(src, encoding="utf-8").read()
            return json.loads(raw)
        except Exception as e:                       # noqa: BLE001 —— 读/解析失败都当「拿不到」
            print("!! 读不到 JSON（%s）：%s" % (src, e), file=sys.stderr)
            return None

    cmd = [sys.executable, os.path.join("tools", "run_checks.py"), "--summary-json"]
    if "--gate-only" in args:
        cmd.append("--gate-only")
    if "--all" in args:
        cmd.append("--all")
    for i, a in enumerate(args):                     # 透传 --jobs N
        if a == "--jobs" and i + 1 < len(args):
            cmd += ["--jobs", args[i + 1]]
        elif a.startswith("--jobs="):
            cmd.append(a)
    print("[diag] 跑回归：%s" % " ".join(cmd[1:]), file=sys.stderr)
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True)
    out = (r.stdout or b"").decode("utf-8", "replace").strip()
    if not out:
        print("!! 回归没有吐出 JSON（rc=%s）" % r.returncode, file=sys.stderr)
        print((r.stderr or b"").decode("utf-8", "replace")[-800:], file=sys.stderr)
        return None
    try:
        return json.loads(out.splitlines()[-1])
    except Exception as e:                           # noqa: BLE001
        print("!! JSON 解析失败：%s" % e, file=sys.stderr)
        return None


def verify_progress_doc_findings():
    """跑 `_verify_progress_doc.py --json` 取逐条漂移（⛔ 只读解析、不改任何文件）。

    为什么单列：该器不带 `--json` 会把几十万字符「对账」正文倒到 stdout，尾巴只剩一句结论，
    分诊看不到「哪一条`kind`／`id`／文档行 vs 实际行」（判据 35ss·补4，2026-10-25 实测 26 万字符）。
    """
    path = os.path.join("tools", "_verify_progress_doc.py")
    if not os.path.isfile(os.path.join(ROOT, path)):
        return None
    r = subprocess.run([sys.executable, path, "--json"], cwd=ROOT, capture_output=True)
    out = (r.stdout or b"").decode("utf-8", "replace").strip()
    if not out.startswith("{"):
        return None
    try:
        return json.loads(out)
    except Exception:                                # noqa: BLE001 —— 取不到就回落尾巴
        return None


def print_vp_findings(n_tail):
    """打印 `_verify_progress_doc.py --json` 的逐条漂移；返回 True＝已打印明细。"""
    d = verify_progress_doc_findings()
    if not d:
        print("      ↳ ⚠️ `--json` 取不到明细（回落上面的尾巴）")
        return False
    fs = d.get("findings") or []
    print("      ↳ 逐条漂移（该器 `--json`）：%d 条 ｜ drifts=%s（＝退出码）"
          % (len(fs), d.get("drifts")))
    for x in fs:
        where = "%s  %s → %s" % (x.get("file") or "（文档正文，无具体文件）",
                                 x.get("doc_line"), x.get("real_line"))
        print("        - %s ｜ %s ｜ %s" % (x.get("kind"), x.get("id"), where))
        note = (x.get("note") or "").strip()
        if note:
            print("            %s" % note[:n_tail])
    if not fs:
        print("        （findings 为空：红可能来自该器其它分支，看上面尾巴）")
    return True


def main():
    args = sys.argv[1:]
    if "-h" in args or "--help" in args:
        print(__doc__)
        return 0
    data = load(args)
    if not data:
        return 2

    n_tail = 160
    for i, a in enumerate(args):
        if a == "--tail" and i + 1 < len(args):
            try:
                n_tail = max(40, int(args[i + 1]))
            except ValueError:
                pass

    c = data.get("counts") or {}
    sc = data.get("scope") or {}
    print("=" * 100)
    print("分诊：%d 个检查器%s ｜ ✅ %d ｜ 🔍 %d ｜ 🟡 %d ｜ ❌ %d ｜ 墙钟 %ss ｜ 串行合计 %ss"
          % (sc.get("checkers", 0), "（仅门禁）" if sc.get("gate_only") else "",
             c.get("pass", 0), c.get("review", 0), c.get("env", 0), c.get("fail", 0),
             data.get("secs"), data.get("serial_sum")))
    print("=" * 100)

    fails = data.get("fails") or []
    if fails:
        print()
        print("❌ 红（%d）—— ⛔ 先判归属再动手（并行会话在途改动看 mtime／git status，判据 35kb）：" % len(fails))
        for f in fails:
            print("  · %s   rc=%s" % (f.get("file"), f.get("rc")))
            if f.get("file") == "_verify_progress_doc.py" and print_vp_findings(n_tail):
                continue                             # 已用 --json 给出逐条明细，⛔ 不再打尾巴
            tail = (f.get("tail") or "").replace("\r", " ").replace("\n", " | ")
            print("      %s" % tail[:n_tail])
    else:
        print()
        print("✅ 没有红。")

    for key, label in (("reviews", "🔍 需人工复核（rc≠0 但有候选，⛔ 非失败）"),
                       ("envs", "🟡 环境不满足（缺依赖 ⇒ rc=3；换解释器复跑，⛔ 别改图/改码）")):
        lst = data.get(key) or []
        if lst:
            print()
            print("%s：%s" % (label, "、".join(lst)))

    print()
    print("⇒ 退出码 %s（0＝无红、1＝有红）" % data.get("exit"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
