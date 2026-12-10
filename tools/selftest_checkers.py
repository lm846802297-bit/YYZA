#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查器自测（反向测试固化）—— 确保「检查器真能抓错」，而不只是「显示 OK」。

🔴 为什么需要它（2026-10-10 建 · 补一个真实缺口）：
    我这几轮为验证检查器写了 **5 套反向测试**（v6/v7/v8/v9/v10/v11），
    **每套都是临时脚本，验证完就删** ⇒ **下次改了检查器，不知道它还能不能抓错**。
    ⭐ 本项目已踩过「检查器静默失效」的坑（MEMORY 35t：`check_hypothesis_cards`
       报「0 张卡合规」实为**一张都没查**）——
       **反向测试的价值就在回归时重跑**，删掉等于没做。

⛔ 无 pytest（实测本机两个 Python 环境都没有）⇒ 用**纯标准库**实现，
   不引入依赖（符合主人「依赖只记录不装」的裁定）。

用法：
    python tools/selftest_checkers.py            # 跑全部自测
    python tools/selftest_checkers.py --list     # 列出用例
    python tools/selftest_checkers.py -k ids     # 只跑名字含 ids 的

退出码：0 = 全部通过 ｜ 1 = 有失败 ｜ 2 = 环境问题
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 🔴 2026-10-31：删除一律走 rmtree_safe（判据 35tw）。
#   裸 shutil.rmtree 在本桌面环境会被 audit hook 打穿：
#   `sys.audit("shutil.rmtree", …)` 在 rmtree **内部最先**执行，抛在
#   「忽略错误」逻辑生效**之前** ⇒ ignore_errors=True **兜不住**（已自造 hook 复现）。
#   实测拒绝是**瞬时抖动**而非永久锁定（ctrl_gate_common.py:232 记 281 个残留全清空）。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from safe_rmtree import rmtree_safe  # noqa: E402
os.chdir(ROOT)
PY = sys.executable


# 🔴 2026-10-31：沙箱建目录一律 exist_ok=True。
#   实测（固定名版本连跑 5 次）：若上一轮 rmtree_safe 被 audit hook 拒了、
#   目录还在，裸 os.makedirs 会抛 FileExistsError [WinError 183] ⇒ run-checks 自测项红。
#   ⛔ 这缺陷在「掺 pid 型」沙箱名下被掩盖了（每次新名永不撞），换固定名才暴露。


def _sandbox(tag):
    """自测沙箱路径 —— 🔴 必须放 OS 临时目录，⛔ 不放仓库内。

    2026-10-31 修（判据 35xs 同族）：原用 ROOT/_st_ids1 等**固定名**，
    而本机会话运行时对「引用了的文件/目录」上锁（CHAT_REFERENCE_PROTECTED，
    报错原文是 retention scan incomplete for 用户目录），
    一旦某个沙箱被锁住，shutil.rmtree(ignore_errors=True) 删不掉，
    **下一轮永远删不掉、永远失败** —— 实测四个残留 _st_ids1/_st_ids2/
    _st_rc/_st_ctrl 全部 PermissionError，三个自测项稳定红。

    实证：把同样的逻辑换到项目外的新目录跑，rc=1 且输出含「真重复」
    ⇒ 自测内容本身正确，红的唯一原因是沙箱名被锁死。

    ✅ 正解 = tools/ctrl_gate_common.py:117 的既有做法：放 OS 临时目录
    （sitecustomize 白名单，rmtree 走原生、不过批量守卫、也不会被本项目锁住）。
    ⚠️ 名字加 pid，避免并发会话互撞。
    """
    # ⚠️ 用**固定名**（⛔ 不掺 pid）：掺 pid 等于每次新建一个目录，
    #   一旦某次清理被拒就永久累积 —— 实测掺 pid 版本跑几轮后临时目录积了 **22 个**残留。
    #   固定名 + 开头先 rmtree_safe 清一遍 ⇒ 最多只有一个在用，且能被下一轮收走。
    #   并发风险：两个会话同时跑会互撞，但本工具是门禁项、由 run_checks 串行调度，
    #   且沙箱内文件是确定性的（写死内容），互撞最多导致一次重跑。
    return os.path.join(tempfile.gettempdir(), "yyza_selftest_" + tag)


def _load(mod_path, name):
    """动态加载 tools/ 下的模块（用于直接调其解析函数）。"""
    spec = importlib.util.spec_from_file_location(name, mod_path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ══════════════════════════════════════════════════════════════════
# 用例：每个返回 (name, passed, detail)
# ══════════════════════════════════════════════════════════════════

def t_ids_no_dup():
    """check_memory_ids：DETAIL 内重复 ⇒ FAIL。"""
    sb = _sandbox("ids1")
    rmtree_safe(sb)
    os.makedirs(os.path.join(sb, "tools"), exist_ok=True)
    os.makedirs(os.path.join(sb, ".workbuddy", "memory"), exist_ok=True)
    shutil.copy("tools/check_memory_ids.py", os.path.join(sb, "tools"))
    open(os.path.join(sb, ".workbuddy/memory/MEMORY_DETAIL.md"), "w",
         encoding="utf-8", newline="").write("### 35aa（x）\n### 35aa（y）\n")
    open(os.path.join(sb, ".workbuddy/memory/MEMORY.md"), "w",
         encoding="utf-8", newline="").write("写入规范：① 落 DETAIL ② 索引版 ③ 超 26000 须下沉 ④ 下沉＝原文搬迁 ⑤ .bak 只留最近一次 ⑥ 退役标 ~~ 留原文\n")
    r = subprocess.run([PY, "tools/check_memory_ids.py"], cwd=sb,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = r.returncode == 1 and "真重复" in r.stdout
    rmtree_safe(sb)
    return ok, f"rc={r.returncode}"


def t_ids_pair_ok():
    """check_memory_ids：MEMORY↔DETAIL 配对 ⇒ 不算重复（设计意图）。"""
    sb = _sandbox("ids2")
    rmtree_safe(sb)
    os.makedirs(os.path.join(sb, "tools"), exist_ok=True)
    os.makedirs(os.path.join(sb, ".workbuddy", "memory"), exist_ok=True)
    shutil.copy("tools/check_memory_ids.py", os.path.join(sb, "tools"))
    open(os.path.join(sb, ".workbuddy/memory/MEMORY_DETAIL.md"), "w",
         encoding="utf-8", newline="").write("### 35aa（细则）\n")
    open(os.path.join(sb, ".workbuddy/memory/MEMORY.md"), "w",
         encoding="utf-8", newline="").write("写入规范：① 落 DETAIL ② 索引版 ③ 超 26000 须下沉 ④ 下沉＝原文搬迁 ⑤ .bak 只留最近一次 ⑥ 退役标 ~~ 留原文\n- **35aa 指针**\n")
    r = subprocess.run([PY, "tools/check_memory_ids.py"], cwd=sb,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    rmtree_safe(sb)
    return ok, f"rc={r.returncode}"


def t_lint_parse():
    """check_lint：report 解析（无问题→0 / 警告→2 / Errors→1）。"""
    m = _load("tools/check_lint.py", "cl")
    cases = [
        ("Ren'Py 8.5 lint report, generated at: x\n\nStatistics:\n\nx\n", 0, 0),
        ("Ren'Py 8.5 lint report, generated at: x\n\nWarnings:\n\ngame/a.rpy:1 warn\n\nStatistics:\n\nx\n", 2, 0),
        ("Ren'Py 8.5 lint report, generated at: x\n\nErrors:\n\ngame/a.rpy:1 Error: bad\n\nStatistics:\n\nx\n", 1, 1),
    ]
    for txt, want_rc, want_err in cases:
        e, w, s = m.parse_report(txt)
        got = 1 if e else (2 if w else 0)
        if got != want_rc or len(e) != want_err:
            return False, f"期望 rc={want_rc} 得 {got}"
    return True, "3 用例通过"


def t_run_checks_semantics():
    """run_checks：ok_rc 内 PASS / review_rc 内 REVIEW / 其他 FAIL / 崩溃 CRASH。"""
    sb = _sandbox("rc")
    rmtree_safe(sb)
    os.makedirs(os.path.join(sb, "tools"), exist_ok=True)
    shutil.copy("tools/run_checks.py", os.path.join(sb, "tools"))
    for name, rc in (("check_pass.py", 0), ("check_review.py", 1), ("check_fail.py", 3),
                     ("check_env.py", 3)):
        open(os.path.join(sb, "tools", name), "w", encoding="utf-8",
             newline="").write(f"import sys\nprint('{name}')\nsys.exit({rc})\n")
    open(os.path.join(sb, "tools", "check_crash.py"), "w", encoding="utf-8",
         newline="").write("raise RuntimeError('boom')\n")
    # 🔴 2026-10-25（判据 35st / 35ss）两个新对照：
    #   ① check_env.py：rc=3 且登记 env_rc=[3] ⇒ 必须判 ENV（⛔ 不许计入 FAIL/拉红退出码）
    #   ② check_tb_narrate.py：只**转述**一行缩进的「Traceback (most recent call last):」且 rc=0
    #      ⇒ 必须 PASS，⛔ 不许判 CRASH（旧「子串包含」口径会误杀 check_gate_controls 这类转述器）
    open(os.path.join(sb, "tools", "check_tb_narrate.py"), "w", encoding="utf-8",
         newline="").write("import sys\n"
                           "print('    Traceback (most recent call last):')\n"
                           "print('  RuntimeError: 子对照件崩溃（本器只转述）')\n"
                           "sys.exit(0)\n")

    reg = {"checkers": [
        {"file": "check_pass.py", "kind": "gate", "ok_rc": [0], "review_rc": [], "desc": "p"},
        {"file": "check_review.py", "kind": "screen", "ok_rc": [0], "review_rc": [1], "desc": "r"},
        {"file": "check_fail.py", "kind": "gate", "ok_rc": [0], "review_rc": [], "desc": "f"},
        {"file": "check_crash.py", "kind": "gate", "ok_rc": [0], "review_rc": [], "desc": "c"},
        {"file": "check_env.py", "kind": "gate", "ok_rc": [0], "review_rc": [], "env_rc": [3], "desc": "e"},
        {"file": "check_tb_narrate.py", "kind": "gate", "ok_rc": [0], "review_rc": [], "desc": "n"},
    ]}
    open(os.path.join(sb, "tools", "checkers.json"), "w", encoding="utf-8",
         newline="").write(json.dumps(reg, ensure_ascii=False))
    r = subprocess.run([PY, "tools/run_checks.py"], cwd=sb, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    o = r.stdout
    ok = (r.returncode == 1 and "✅ PASS" in o and "🔍 REVIEW" in o
          and "❌ FAIL" in o and "💥" in o
          # 🟡 ENV：check_env.py 必须出现在 ENV 段，且**恰好只有一个**真崩溃行
          #    （check_tb_narrate.py 若被误判 CRASH 就会变成 2 个 💥 ⇒ 当场红）
          and "🟡 ENV" in o and "check_env.py" in o and o.count("💥") == 1)
    # 🔴 2026-10-25（判据 35ss 补充）③ `--json` 纯净性对照：stdout 必须能**一次 json.loads()**
    #   吃下（旧行为＝JSON 后继续印人类可读行 ⇒ 必须 raw_decode 截尾巴，机器端易拌）；
    #   同时人类可读汇总必须仍在 stderr 里（⛔ 不许为了纯净把汇总吞掉）。
    r2 = subprocess.run([PY, "tools/run_checks.py", "--json"], cwd=sb, capture_output=True,
                        text=True, encoding="utf-8", errors="replace")
    try:
        _data = json.loads(r2.stdout)
        json_pure = isinstance(_data, list) and len(_data) == 6
    except Exception:
        json_pure = False
    ok = ok and json_pure and "✅ PASS" in (r2.stderr or "") and r2.returncode == 1
    # 🔴 2026-10-25（判据 35ss·补）④ `--summary-json` 对照：stdout 必须是**单个 JSON 对象**
    #   且字段齐全、计数与本例台账一致（pass=2＝check_pass/check_tb_narrate；env=1＝check_env
    #   〔ENV 单列、不计入 PASS〕；fail=2＝check_fail/check_crash；review=1＝check_review）。⛔ 若哪天它又退回
    #   「印完 JSON 继续印人话」，json.loads 会当场炸 ⇒ 这是「不许尾巴」的机器化看守。
    r3 = subprocess.run([PY, "tools/run_checks.py", "--summary-json"], cwd=sb,
                        capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        _s = json.loads(r3.stdout)
        summary_ok = (isinstance(_s, dict) and _s.get("exit") == 1
                      and _s["counts"] == {"pass": 2, "review": 1, "env": 1, "fail": 2}
                      and [f["file"] for f in _s["fails"]] and len(_s["fails"]) == 2
                      and _s["serial_sum"] >= 0 and _s["scope"]["checkers"] == 6)
    except Exception:
        summary_ok = False
    ok = ok and summary_ok and r3.returncode == 1
    rmtree_safe(sb)
    return ok, f"rc={r.returncode}"


def t_hook_syntax():
    """pre-commit：基本结构校验（无 sh 时用静态判据兜底）。

    ⚠️ 本机实测无 `sh`/`bash` 可直接调（MinGit 的 sh 路径特殊）⇒ 不能只依赖 `sh -n`，
    否则该用例**永远跳过 = 永远不测**（正是本项目 35t「静默跳过」的病）。
    ⇒ 无 sh 时退化为**静态判据**：
      · 首行必须是 shebang（`#!/bin/sh`）
      · 必须含 `exit 0`（放行路径）与 `exit 1`（拦截路径）
      · 行尾必须是 **LF**（CRLF 会让 sh 解析失败 —— 本项目已记此坑）
    """
    p = ".githooks/pre-commit"
    if not os.path.exists(p):
        return False, "钩子不存在"
    raw = open(p, "rb").read()
    txt = raw.decode("utf-8", "replace")

    sh = shutil.which("sh") or shutil.which("bash")
    if sh:
        r = subprocess.run([sh, "-n", p], capture_output=True)
        return r.returncode == 0, f"sh -n rc={r.returncode}"

    # 静态兜底
    probs = []
    if not txt.startswith("#!"):
        probs.append("缺 shebang")
    if "exit 0" not in txt:
        probs.append("缺 exit 0（放行路径）")
    if "exit 1" not in txt:
        probs.append("缺 exit 1（拦截路径）")
    if raw.count(b"\r\n") > 0:
        probs.append(f"含 CRLF×{raw.count(chr(13).encode()+chr(10).encode())}（sh 会解析失败）")
    return not probs, ("静态校验通过（无 sh 可用）" if not probs else "; ".join(probs))


def t_json_valid():
    """登记表 JSON 可解析 + 必填字段齐。"""
    for f, key in (("tools/checkers.json", "checkers"),
                   ("tools/generators.json", "generators")):
        if not os.path.exists(f):
            return False, f"{f} 缺失"
        d = json.load(open(f, encoding="utf-8"))
        if key not in d or not d[key]:
            return False, f"{f} 缺 {key}"
    return True, "2 个登记表可解析"


def t_checkers_files_exist():
    """登记表里引用的检查器文件都存在。"""
    d = json.load(open("tools/checkers.json", encoding="utf-8"))
    miss = [c["file"] for c in d["checkers"]
            if not os.path.exists(os.path.join("tools", c["file"]))]
    return not miss, f"缺失 {miss}" if miss else f"{len(d['checkers'])} 个全在"


CASES = [
    ("ids-dup", t_ids_no_dup),
    ("ids-pair", t_ids_pair_ok),
    ("lint-parse", t_lint_parse),
    ("run-checks", t_run_checks_semantics),
    ("hook-syntax", t_hook_syntax),
    ("json-valid", t_json_valid),
    ("checkers-exist", t_checkers_files_exist),
]


def main():
    args = sys.argv[1:]
    if "--list" in args:
        for n, _ in CASES:
            print(n)
        return 0
    filt = None
    if "-k" in args:
        i = args.index("-k")
        if i + 1 < len(args):
            filt = args[i + 1]

    print("=" * 84)
    print("检查器自测（反向测试固化）")
    print("=" * 84)
    passed = failed = 0
    for name, fn in CASES:
        if filt and filt not in name:
            continue
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, f"{type(e).__name__}: {e}"
        icon = "✅" if ok else "❌"
        print(f"  {icon} {name:18s} {detail[:60]}")
        passed += ok
        failed += (not ok)

    print("=" * 84)
    print(f"通过 {passed} / 失败 {failed}")
    if failed:
        print("⛔ 有自测失败 —— 检查器可能已失效，⛔ 别信它的『绿』")
        return 1
    print("✅ 全部自测通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
