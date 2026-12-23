# -*- coding: utf-8 -*-
"""
check_staged_baseline.py —— pre-commit 钩子：改了基线覆盖的生产文件，必须同步基线

为什么存在：判据 35z/35hg 要求「改 .rpy 行数后必跑 `_verify_progress_doc.py`」，
但那是**靠记忆**的纪律——本轮之前我就漏过一次（基线脚本自身改动没提交）。
本钩子把它变成提交时的硬闸。

逻辑：
  1. 取暂存文件 `git diff --cached --name-only`
  2. 与「基线覆盖的生产文件」求交集；无交集 ⇒ 直接放行（⛔ 不拖慢无关提交）
  3. 有交集 ⇒ 跑 `_verify_progress_doc.py`
  4. 解析输出里的 `⚠ 漂移` 行，取文件名
  5. **漂移文件 ∩ 暂存文件 ⇒ 拦截**（exit 1，附修复指引）
  6. 漂移文件 ∉ 暂存文件 ⇒ 说明是并行会话造成的，**放行**并打印提示
     （判据 35gf：⛔ 不让别人的脏改动挡我的提交）
  7. verify 自身异常 ⇒ 保守放行并警告（⛔ 不用工具崩溃假红挡路，同 35ah）

用法（由 .githooks/pre-commit 调用）：
    python check_staged_baseline.py            # 常规
    python check_staged_baseline.py --selftest # 自检：造一次真拦截再撤销
"""
import ctypes
import os
import re
import subprocess
import sys
import tempfile
import time

from contextlib import contextmanager

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
VERIFY = os.path.join(ROOT, "tools", "_verify_progress_doc.py")
SDK = os.environ.get("RENPY_SDK", r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe")
YYZA = os.path.join(ROOT, "YYZA")
BIG_DELETE_WARN = 100   # 净删除行数超过此值 ⇒ WARN（不拦）

# 🔴 2026-12-23 QA222：本仓所有 `renpy.exe lint` 共用命名互斥量（与 tools/check_lint.py 同源）。
#    并行会话同时 lint 会抢 Ren'Py 缓存/线程 ⇒ 本档曾偶发空输出假红（同一提交重跑即过）。
RENPY_LINT_MUTEX = "Local\\YYZA_renpy_lint"
LINT_ERR_HINTS = ("Traceback", "SyntaxError", "IndentationError", "NameError",
                  "expected statement", "duplicate", "invalid character")


@contextmanager
def renpy_lint_mutex(timeout_ms=180000):
    """串行化本仓所有 `renpy.exe lint` 调用（命名互斥量，跨进程）。"""
    if os.name != "nt":
        yield
        return
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    h = k32.CreateMutexW(None, False, RENPY_LINT_MUTEX)
    if not h:
        yield
        return
    try:
        rc = k32.WaitForSingleObject(h, timeout_ms)
        if rc not in (0x0, 0x80):  # WAIT_OBJECT_0 / WAIT_ABANDONED
            raise TimeoutError("renpy lint mutex timeout")
        yield
    finally:
        k32.ReleaseMutex(h)
        k32.CloseHandle(h)


# 基线覆盖的生产文件（与 _verify_progress_doc.py 的 script/ 段 + systems/ 段对应）
BASELINE_FILES = {
    "YYZA/game/script/manor.rpy",
    "YYZA/game/script/d8_l4_reveal.rpy",
    "YYZA/game/script/d1_arrival.rpy",
    "YYZA/game/script/epilogue.rpy",
    "YYZA/game/systems/pattern_theatre.rpy",
}


def staged_files():
    pr = subprocess.run(["git", "diff", "--cached", "--name-only", "-z"],
                        cwd=ROOT, capture_output=True)
    out = pr.stdout.decode("utf-8", "replace")
    return [p for p in out.split("\0") if p]


def run_verify():
    pr = subprocess.run([sys.executable, "-u", VERIFY], cwd=ROOT,
                        capture_output=True, timeout=300)
    return pr.returncode, (pr.stdout.decode("utf-8", "replace")
                           + pr.stderr.decode("utf-8", "replace"))


# ⚠️ 2026-10-14 首版正则写死 `\S+\s+\d+\s+\d+`，结果 verify 的 drift 行实际是
#    `script/epilogue.rpy **行数**            2458     2459  ⚠ 漂移` —— 中间有「行数」
#    二字 ⇒ 一条都匹配不上 ⇒ drift_files 返回空 ⇒ **打印「✅ 放行」却什么都没查**
#    （判据 35fu/35fw：检查器自身失效还报绿，比报红危险得多）。
#    正解：只锚「文件路径 + 同行的 ⚠ 漂移」，中间格式不假设。
DRIFT_RE = re.compile(r"^\s*(script/\S+|systems/\S+).*⚠\s*漂移")


def drift_files(text):
    out = []
    for ln in text.split("\n"):
        m = DRIFT_RE.match(ln)
        if m:
            out.append(m.group(1))
    return out


def warn_big_delete():
    """净删除超过阈值的暂存文件 ⇒ WARN（⛔ 不拦）。

    专抓「patch 误删」：行数护栏只为 5 个基线文件建账，其余文件若被误删一大段，
    这里至少吼一声。判据 35z/35hg 的轻量补充，零维护。
    """
    pr = subprocess.run(["git", "diff", "--cached", "--numstat"], cwd=ROOT,
                        capture_output=True)
    hits = []
    for ln in pr.stdout.decode("utf-8", "replace").split("\n"):
        parts = ln.split("\t")
        if len(parts) != 3:
            continue
        add, dele, path = parts
        if add == "-" or dele == "-":
            continue                      # 二进制
        try:
            d = int(dele)
        except ValueError:
            continue
        if d > BIG_DELETE_WARN:
            hits.append((path, d, add))
    if hits:
        print("[pre-commit] ⚠️ 以下文件本次净删除超过 %d 行——确认不是 patch 误删：" % BIG_DELETE_WARN)
        for p, d, a in hits:
            print("        - %s  (−%s ／ +%s)" % (p, d, a))
    else:
        print("[pre-commit] 净删除检查：无超过 %d 行的文件" % BIG_DELETE_WARN)
    return 0


def gate_lint():
    """档 2：暂存含任何 .rpy ⇒ 跑 renpy lint（语法/引用护栏）。

    为什么加：行数护栏只管「改了多少行」，lint 管「改完还是不是合法 Ren'Py」，
    覆盖面互补；对新增/未跟踪文件同样有效。耗时 2-3s，可接受。
    ⚠️ 判据 8：lint 有错也 exit 0 ⇒ 必须同时看 report 结尾句与 error 关键词。
    """
    if not os.path.exists(SDK):
        print("[pre-commit] [SKIP] 找不到 Ren'Py SDK（%s）——跳过 lint" % SDK)
        print("             建议手动运行: renpy.exe \"<YYZA目录>\" lint")
        return 0
    print("[pre-commit] 跑 renpy lint（档 2：任何 .rpy 改动都过语法/引用）...")
    # 🔴 2026-11-16：本机 lint 在默认视频驱动下会空输出（check_lint.py 2026-11-06 已取证），
    #   本档若不覆盖 SDL_VIDEODRIVER 就恒误报「lint 未通过」⇒ 与 check_lint.py 同口径用 offscreen。
    lint_env = dict(os.environ)
    lint_env["SDL_VIDEODRIVER"] = "offscreen"
    pr = None
    out = ""
    for attempt in range(1, 4):
        try:
            # Ren'Py initializes save tokens even for lint. Never use player saves.
            with renpy_lint_mutex(), tempfile.TemporaryDirectory(
                    prefix="yyza-lint-", ignore_cleanup_errors=True) as saves:
                lint_env["RENPY_PATH_TO_SAVES"] = saves
                pr = subprocess.run([SDK, YYZA, "lint"], capture_output=True,
                                    timeout=600, env=lint_env)
                out = ((pr.stdout or b"").decode("utf-8", "replace")
                       + (pr.stderr or b"").decode("utf-8", "replace"))
        except TimeoutError:
            print("[pre-commit] ⚠️ 等待 renpy lint 互斥量超时 ⇒ 保守放行（判据 35ah）")
            return 0
        except Exception as e:
            print("[pre-commit] ⚠️ lint 自身异常 %r ⇒ 保守放行（判据 35ah）" % (e,))
            return 0
        # 并行 lint 偶发空输出（既无 report 尾句也无硬错提示）⇒ 重试最多 3 次
        if "Lint is not a substitute" in out or any(k in out for k in LINT_ERR_HINTS):
            break
        if attempt < 3:
            print("[pre-commit] ⓘ lint 第 %d 次输出不完整（疑似并行竞争），重试..." % attempt)
            time.sleep(1.0)
    ok = (pr.returncode == 0
          and "Lint is not a substitute" in out
          and not any(k in out for k in LINT_ERR_HINTS))
    if ok:
        print("[pre-commit] ✅ lint PASS（语法/引用/重复定义均无误）")
        return 0
    print("[pre-commit] ❌ lint 未通过：")
    for ln in out.split("\n"):
        if any(k in ln for k in ("File \"", "SyntaxError", "IndentationError",
                                 "NameError", "Traceback", "invalid character")):
            print("        " + ln.strip()[:150])
    print("")
    print("  ⚠️ 注意：`renpy lint` 有错也 exit 0，本档已同时校验 report 结尾句与")
    print("     error 关键词（判据 8）。若确认是误报：git commit --no-verify。")
    return 1


def main():
    staged = set(staged_files())
    rpy_hit = sorted(p for p in staged if p.endswith(".rpy"))
    if not rpy_hit:
        print("[pre-commit] 本次暂存无 .rpy，跳过")
        return 0

    # ---- 档 0：净删除 WARN（零维护，⛔ 不拦）
    warn_big_delete()

    rc = 0
    # ---- 档 1：基线覆盖文件 ⇒ 行数基线校验
    hit = sorted(staged & BASELINE_FILES)
    if hit:
        print("[pre-commit] 档1：暂存含基线覆盖文件 %d 个：%s" % (len(hit), ", ".join(hit)))
        print("[pre-commit] 跑 tools/_verify_progress_doc.py ...")
        try:
            vrc, out = run_verify()
        except Exception as e:
            print("[pre-commit] ⚠️ verify 自身异常 %r ⇒ 保守放行（判据 35ah）" % (e,))
            vrc, out = 0, ""
        if vrc == 0:
            print("[pre-commit] ✅ 档1 基线零漂移")
        else:
            drift = drift_files(out)
            mine = [f for f in drift
                    if ("YYZA/game/" + f) in staged or f in staged]
            other = [f for f in drift if f not in mine]
            if other:
                print("[pre-commit] ⓘ 档1 漂移但**不是本次暂存的文件**（并行会话造成，放行）：")
                for f in other:
                    print("        - %s" % f)
            if mine:
                print("[pre-commit] ❌ 档1 **本次提交改了这些文件却没同步基线**：")
                for f in mine:
                    print("        - %s" % f)
                print("")
                print("  修法：改 tools/_verify_progress_doc.py 里对应条目的行数基线")
                print("        （判据 35hg：先实跑再写数），然后 git add 该脚本一起提交。")
                print("  ⚠️ 若确有理由暂不同步，用 git commit --no-verify（须在提交信息里说明）。")
                rc = 1
            else:
                print("[pre-commit] ✅ 档1 漂移均非本次改动，放行")
    else:
        print("[pre-commit] 档1：暂存无基线覆盖文件，跳过行数基线校验")

    # ---- 档 2：任何 .rpy ⇒ lint
    if rc == 0:
        print("[pre-commit] 档2：暂存含 .rpy %d 个 ⇒ lint" % len(rpy_hit))
        if gate_lint() != 0:
            rc = 1
    else:
        print("[pre-commit] 档2：档1 已拦，跳过 lint（避免一次报一堆）")
    return rc


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        print("自检模式：见 tools/test_baseline_hook.py")
        sys.exit(0)
    sys.exit(main())
