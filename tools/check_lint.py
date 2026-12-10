#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ren'Py lint 门禁包装器 —— 把 `renpy.exe <proj> lint` 纳入一键回归。

🔴 为什么需要包装器（本项目已踩）：
    `renpy.exe lint` **有错也返回 exit 0** ⇒ ⛔ 无法靠退出码判 PASS/FAIL。
    ⇒ 必须**解析 lint 的 report 文本**。

判据（基于实测输出结构，2026-10-10 取证）：
    输出形如：
        Ren'Py 8.5.3.xxxx lint report, generated at: ...
        [<问题区：errors / warnings / 各类清单>]
        Statistics:
        <统计>
        Lint is not a substitute for thorough testing...
    ⇒ **「Statistics:」之前的非空内容** ＝ 问题清单。
       · 含 `Errors:`／`error` 段落 ⇒ FAIL
       · 仅有警告类（Obsolete / Warnings / 未使用资源等）⇒ REVIEW（列出，不阻断）
       · 问题区为空 ⇒ PASS

用法：
    python tools/check_lint.py                # 跑 lint 并判定
    python tools/check_lint.py --quiet        # 只报结论
    python tools/check_lint.py --raw          # 打印完整 lint 输出
    python tools/check_lint.py --selftest     # 只跑「在途窗口」判据自试（不碰 SDK）

🔴 2026-10-29（判据 35wl·补3）：硬错行若落在**在途文件**上（`.gitignore` 型探针
   `*_probe.rpy`／`_pt_*.rpy`，或 `git status` 脏且 mtime 在窗口内）⇒ 降级 REVIEW（rc=2）
   并打印 ⏳ 与分钟数；**过窗仍存在 ⇒ 照判 FAIL**（⛔ 窗口只是延迟，不是豁免）。
   判别逻辑在 `tools/gate_inflight.py`（与 `check_my_text_style.py` 同一份口径）。

退出码：0 = PASS ｜ 1 = FAIL（有 error）｜ 2 = REVIEW（仅警告／仅剩在途文件的错）
        ｜ 3 = 环境缺失/超时
"""
import ctypes
import os
import re
import subprocess
import sys
import tempfile
import time

from contextlib import contextmanager

# 🔴 2026-10-31 收尾清理由 cleanup_safe 兜底（判据 35xo）：
#    `shutil.rmtree(p, ignore_errors=True)` 在本机 audit hook 拦截时**仍会抛**
#    （异常在 sys.audit 里，早于 ignore_errors 处理）⇒ 写在 finally 里会把
#    已算好的结果整个作废。⚠️ 空目录常侥幸通过，有内容才稳定复现。
try:
    from safe_rmtree import cleanup_safe  # noqa: E402
except Exception:                       # noqa: BLE001
    def cleanup_safe(p, on_fail="silent", tries=4):
        import shutil as _sh
        try:
            _sh.rmtree(p, ignore_errors=True)
        except Exception:
            pass
        return not os.path.exists(p)


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

# 🔴 判据 35wl·补3：在途窗口 helper（沙箱式对照必须把 tools/gate_inflight.py 一起镜像，
#    否则沙箱内 import 失败 ⇒ 基线红；这里再兜一层 try，取不到就**退化为全部硬判**
#    —— 退化方向是「更严」，⛔ 绝不能是「更松」，否则就是假绿）。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import gate_inflight as _gi
except Exception:                                    # pragma: no cover
    _gi = None

RENPY_CANDIDATES = [
    r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe",
    r"C:\Renpy\renpy-8.5.3-sdk\renpy.py",
]
PROJ = "YYZA"
TIMEOUT = 600
RENPY_LINT_MUTEX = "Local\\YYZA_renpy_lint"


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


# 视为「硬错」的段落关键词（lint 报告里的分区标题）
ERR_KEYS = ("Errors:", "Error:")
# 视为「警告」的段落关键词
WARN_KEYS = ("Warnings:", "Warning:", "Obsolete", "Unused", "Obsolete Image Manipulators:")


def find_renpy():
    for c in RENPY_CANDIDATES:
        if os.path.exists(c):
            return c
    return None


def parse_report(out):
    """解析 lint 输出，返回 (errors, warns, stats_lines, denoised)。

    结构：问题区 在 `Statistics:` 之前；之后是统计与固定结尾。
    `denoised`＝被判为「运行环境受限」而降噪（不计 hard）的行，供自检/对照观测。
    """
    lines = out.replace("\ufeff", "").split("\n")
    # 找 Statistics 分界
    si = next((i for i, l in enumerate(lines) if l.strip().startswith("Statistics:")), None)
    problem = lines[:si] if si is not None else lines
    stats = lines[si + 1:] if si is not None else []

    # 去掉报告头（第 1 行 "Ren'Py ... lint report"）与固定结尾
    problem = [l for l in problem
               if not re.match(r"^\s*Ren'Py .* lint report", l)
               and "Lint is not a substitute" not in l
               and "Remember to update Ren'Py" not in l]
    # 统计区也要去掉固定结尾两行（否则会混进「统计」展示）
    stats = [l for l in stats
             if "Lint is not a substitute" not in l
             and "Remember to update Ren'Py" not in l
             and "before releasing" not in l]

    errors, warns = [], []
    cur_kind = None
    ctx_left = 0
    for l in problem:
        s = l.strip()
        if not s:
            continue
        # 解析错误的**源码上下文行**（缩进源码行 ＋ `^` 指示行）不计警告
        if ctx_left:
            ctx_left -= 1
            continue
        # ── 解析错误（`File "x.rpy", line N: msg`）一律归**硬错** ──
        # 判据 35lt·补3·补（2026-11-02 · 主人 m06202②）：`expected '=' not found`
        # 这类消息**不含 "error"** ⇒ 旧逻辑把它归进警告、`errors` 为空 ⇒ 只能靠
        # 「统计区为空」才发现语法错误。而语法错误会让 lint **当场中止**（不打印
        # Statistics）⇒ 归硬错才能走**已接线的** 📌 归属分支（判据 35lt·补3）。
        # ⚠️ 必须放在 `cur_kind` 分流**之前**：否则一旦 lint 先打了 `Warnings:`，
        #    解析错误会被当成警告吞掉。
        # 🔴 证伪（引擎侧取证，2026-11-02）：lint 自己的 `report()` 用
        #    `"%s:%d " % (filename, linenumber)`（`renpy/lint.py:63`），
        #    `problem_listing()` 用 `filename:` + `    * line  12 msg`
        #    （`renpy/lint.py:88-120`）—— **都不会**是 `File "...", line N:` 形态；
        #    后者只来自 lexer 的 `ParseError.message`（`renpy/lexer.py:79`）
        #    ⇒ ⛔ 不会把良性警告误判成硬错（判据 35u 的反向钉见 ctrl_lint.py 场景 5）。
        if _PARSE_ERR_RE.search(s):
            errors.append(s)
            # 引擎把语法错误印成 3 行：消息行 ＋ 缩进源码行 ＋ `^` 指示行
            # （⛔ 2 行：实测 renpy 的 parse-error 排版，见 check_lint --raw）。
            # 这两行**不能**算进 `warns`，否则「⚠️ 警告 N 条」会把语法错误的上下文
            # 报成警告 ⇒ 报告失真。
            ctx_left = 2
            continue
        if any(s.startswith(k) for k in ERR_KEYS):
            cur_kind = "err"
            continue
        if any(s.startswith(k) for k in WARN_KEYS):
            cur_kind = "warn"
            continue
        # 报告头/统计噪声过滤
        if s.startswith(("Statistics:",)):
            break
        # 归属
        if cur_kind == "err":
            errors.append(s)
        elif cur_kind == "warn":
            warns.append(s)
        else:
            # 未归类的独立条目：按关键词判性质
            low = s.lower()
            if "error" in low or "traceback" in low or "exception" in low:
                errors.append(s)
            else:
                warns.append(s)
    # ── offscreen 运行环境噪声降噪（改动点B，判据 35lt·补5）───────────────────
    #  ⛔ 保持返回值 **3 元**：ctrl_lint.py / selftest_checkers.py / 本文件 selftest
    #    均按 `(errors, warns, stats_lines)` 三元解包 ⇒ 改 4 元会带崩共享对照件。
    #    噪声观测改走独立函数 split_offscreen_noise()（供阴阳对照取证）。
    #  ⛔ 只降「offscreen 指纹 + 抽不到路径」的环境噪声；真硬错保持「严」。
    errors, _denoised = split_offscreen_noise(errors)
    return errors, warns, [l.strip() for l in stats if l.strip()]


# ── 在途窗口（判据 35wl·补3，2026-10-29）───────────────────────────────────
#  lint 的硬错行形如 `game/script/x.rpy:12 …`（相对 basedir=YYZA）或绝对/带 YYZA 前缀。
#  抽路径只为判「这一条错落在哪个文件上」，⛔ 不改任何 lint 判据本身。
_RPY_PATH_RE = re.compile(r"([^\s\"'()]+\.rpy)")


def lint_rel(line):
    """从一条 lint 硬错里抽出**仓库相对**路径；抽不到返回 ""（＝无法归因 ⇒ 当硬错）。"""
    m = _RPY_PATH_RE.search(line or "")
    if not m:
        return ""
    p = m.group(1).replace("\\", "/").removeprefix("./")
    low = p.lower()
    if low.startswith("yyza/"):
        return p
    if low.startswith("game/") or low.startswith("script/"):
        return "YYZA/" + p
    return p


# ── offscreen 运行环境噪声降噪（判据 35lt·补5，2026-11-06 · 主人裁定方案①）──────
#   注入 SDL_VIDEODRIVER=offscreen（改动点A）后，若 game code 里有并行探针开屏
#   （call_screen→set_mode→GL2Draw.init），lint 报告**头部**会印一段 traceback，
#   收尾行 `renpy.pygame.error.error: offscreen not available`。这些行**不含
#   `x.rpy:N`** 定位、纯属「运行环境受限」，照旧归硬错 ⇒ 门禁**被自己的环境噪声
#   拦红**（假红）。必须同步降噪。
#   ⛔ 窄豁免：只认显式 offscreen 指纹，不放宽到其他崩溃；真解析错误（带
#   `File "x.rpy", line N:`）永远抽得到路径 ⇒ 不受影响。
_OFFSCREEN_MARK = "offscreen not available"


def split_offscreen_noise(errors):
    """把 offscreen 运行环境噪声从硬错里剥出，返回 (kept, denoised)。

    三重钉死的窄豁免（⛔ 不放宽「严」方向）：
      ① 仅当**某行本身**含显式指纹 `_OFFSCREEN_MARK`，或它是该 traceback 的
         `Full traceback:` 引导行，**且**该行抽不到 `.rpy` 路径（`lint_rel` 为空）⇒ 降噪；
      ② 真解析错误必带 `File "x.rpy", line N:`（`_PARSE_ERR_RE` 形态）⇒ 抽得到路径
         ⇒ **不受影响**（即使报告整体含 offscreen 指纹也不降）；
      ③ 其余无路径硬错（非 offscreen 指纹）仍进 kept ⇒ 保持「严」，不假绿。
    ⛔ 纯分流：不改判红集合以外的判定，不打印。
    """
    has_mark = any(_OFFSCREEN_MARK in e for e in errors)
    kept, denoised = [], []
    for e in errors:
        s = e.strip()
        is_noise = (has_mark and not lint_rel(e)
                    and (_OFFSCREEN_MARK in e or s == "Full traceback:"))
        (denoised if is_noise else kept).append(e)
    return kept, denoised


# ── 解析错误（lint 遇到语法错误会**当场中止**，不打印 Statistics）────────────────
#   判据 35lt·补3（2026-11-02 · 主人 m05911①）：这种红灯旧逻辑只印一句「统计异常」，
#   红灯归谁看不出来。lint 报告本身带 `File "x.rpy", line N: msg` ⇒ 路径可抽 ⇒ 归属可自报。
_PARSE_ERR_RE = re.compile(r'File "([^"]+)", line (\d+): ([^\n]*)')


def parse_error_rows(out):
    r"""抽出 lint 报告里的**解析错误**行，返回 `[(rel, lineno, msg), ...]`。

    ⛔ 纯产出：不改判红集合、不打印。抽不到路径的行 `rel=""`（照旧由调用方当硬错）。

    正则口径（2026-11-02 · 主人 m06048③ 取证）：只认 `File "x.rpy", line N: msg`。
    引擎侧证据＝`renpy/sl2` 无关、`renpy/lexer.py:79` 的 `ParseError.message`
    `f'File "{filename}", line {lineno}: {self.msg}'`（**只有行号、没有 column**）；
    全 SDK 正则搜 `line %d, column`／`, column %d` 在错误格式串里 **0 命中**
    （唯一带 column 的是 `renpy/text/text.py:1146` 的运行期 `text overflow` 警告，
    lint 不走那条路）⇒ **不放宽**，⛔ 别凭印象加 `(?:, column \d+)?`。
    """
    rows = []
    for m in _PARSE_ERR_RE.finditer(out or ""):
        raw = m.group(0)
        rows.append((lint_rel(raw), m.group(2), m.group(3).strip()))
    return rows


def judge_errors(errors, root=None, minutes=None, now=None, dirty=None):
    """按在途窗口把硬错分成 (inflight=[(line, age_min)], hard=[line])。

    · 抽不到路径的行、以及 helper 不可用时 ⇒ **一律进 hard**（严的方向）
    · `clean`（既非探针也不脏）与 `stale`（过窗）同样进 hard —— 窗口只是延迟
    """
    rows = [(e, lint_rel(e)) for e in errors]
    if _gi is None:
        return [], [e for e, _r in rows]
    known = [(e, r) for e, r in rows if r]
    unknown = [e for e, r in rows if not r]
    infl, hard = _gi.partition(known, lambda r: r[1],
                               root=root, minutes=minutes, now=now, dirty=dirty)
    return infl, [r[0] for r in hard] + unknown


def owner_lines(hard, root=None, minutes=None, now=None, dirty=None):
    """对 hard 错里的「过窗在途文件」产出 📌 归属协议行（判据 35lt·补3 · 主人 m04021 ①）。

    · 只认 `stale`（未提交且已过窗）——`inflight` 根本到不了 hard；`clean`（已提交）
      与抽不到路径的行无法归因，⛔ 不硬凑。
    · `run_checks.paths_in` 只认 `📌 归属：` 开头的行 ⇒ 本函数输出会被收进 📮 名单
      与 `--summary-json` 的 `owners` 字段（判据 35lt·补4）。
    ⛔ 纯产出：不改判红集合、不打印。
    """
    if _gi is None:
        return []
    win = _gi.resolve_minutes() if minutes is None else float(minutes)
    out = []
    for e in hard or []:
        rel = lint_rel(e)
        if not rel:
            continue
        st, age = _gi.inflight_state(rel, root=root, minutes=minutes,
                                     now=now, dirty=dirty)
        if st != "stale":
            continue
        if age is None:
            out.append("📌 归属：%s（mtime 不可信 ⇒ 归该文件的改动者）" % rel)
        else:
            out.append("📌 归属：%s（未提交且已过 %.0f 分钟窗口（实龄 %.0f 分钟）"
                       "⇒ 归该文件的改动者）" % (rel, win, age))
    return out


def _selftest_inflight():
    """`--selftest`：验在途窗口判据 ＋ 解析错误抽取（造临时文件，⛔ 不调 SDK、不碰真工程）。"""
    import tempfile
    ok = True
    tmp = tempfile.mkdtemp(prefix="lint_win_")
    try:
        d = os.path.join(tmp, "YYZA", "game", "script")
        os.makedirs(d)
        fresh = os.path.join(d, "_pt_selftest.rpy")
        old = os.path.join(d, "_pt_selftest_old.rpy")
        plain = os.path.join(d, "plain.rpy")
        for p in (fresh, old, plain):
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write('"甲"\n')
        # 写后自证（判据 35hz·补：写盘特征必须自带读回/体积证据——本器因此能过 check_write_guard）
        _want = len('"甲"\n'.encode("utf-8"))
        for p in (fresh, old, plain):
            if os.path.getsize(p) != _want:
                raise RuntimeError("自证夹具写盘不符：%s（%d != %d）"
                                   % (os.path.basename(p), os.path.getsize(p), _want))
        past = time.time() - 45 * 60
        os.utime(old, (past, past))
        # 只把 _pt_ 两个当探针；plain.rpy 不脏也非探针 ⇒ clean
        dirty = {}
        cases = [
            ("探针＋刚写 ⇒ 降级",
             judge_errors(["YYZA/game/script/_pt_selftest.rpy:3 'x' is not defined."],
                          root=tmp, minutes=30, dirty=dirty)[0:2], (1, 0)),
            ("探针＋45 分钟 ⇒ 仍硬判（反向钉）",
             judge_errors(["YYZA/game/script/_pt_selftest_old.rpy:2 bad"],
                          root=tmp, minutes=30, dirty=dirty)[0:2], (0, 1)),
            ("普通文件＋新鲜 ⇒ 仍硬判（⛔ 新鲜不是免罪符）",
             judge_errors(["YYZA/game/script/plain.rpy:7 bad"],
                          root=tmp, minutes=30, dirty={}, now=time.time())[0:2], (0, 1)),
            ("抽不到路径 ⇒ 硬判",
             judge_errors(["Summary of lint errors: 3"], root=tmp,
                          minutes=30, dirty=dirty)[0:2], (0, 1)),
        ]
        for name, (infl, hard), (want_i, want_h) in cases:
            good = (len(infl) == want_i and len(hard) == want_h)
            ok = ok and good
            print("  %s %-34s inflight=%d hard=%d（期望 %d/%d）"
                  % ("✅" if good else "❌", name, len(infl), len(hard), want_i, want_h))
    finally:
        import shutil
        cleanup_safe(tmp)
    print("  %s lint_rel 映射 3 例" % ("✅" if (
        lint_rel("game/script/a.rpy:1 x") == "YYZA/game/script/a.rpy"
        and lint_rel("YYZA/game/script/b.rpy:2 y") == "YYZA/game/script/b.rpy"
        and lint_rel("no path here") == "") else "❌",))
    ok = ok and (lint_rel("game/script/a.rpy:1 x") == "YYZA/game/script/a.rpy")
    # 解析错误抽取（判据 35lt·补3 · 2026-11-02 · 主人 m05911①）：用**引擎真实**的
    # `ParseError.message` 形态（`renpy/lexer.py:79`：`File "<fn>", line <N>: <msg>`）
    # 造一条 ⇒ 必须抽到路径＋行号＋消息；后续缩进行／Statistics 行**不许**误抽
    # （判据 35u：注入真的生效，抽不到就是漏检）。
    _pe_src = ("File \"game/systems/x.rpy\", line 143: expected '=' not found.\n"
               "     default persistent.ft = set()\n"
               "                     ^\n"
               "Statistics: 0 errors, 0 warnings.")
    _pe_rows = parse_error_rows(_pe_src)
    _pe_ok = (len(_pe_rows) == 1
              and _pe_rows[0][0] == "YYZA/game/systems/x.rpy"
              and _pe_rows[0][1] == "143"
              and _pe_rows[0][2] == "expected '=' not found.")
    ok = ok and _pe_ok
    print("  %s parse_error_rows 引擎形态抽取（路径归一＋行号＋不误抽）"
          % ("✅" if _pe_ok else "❌"))
    # 判据 35lt·补3·补（2026-11-02 · 主人 m06202②）：解析错误必须进**硬错**
    #   （`expected '=' not found` 不含 "error" ⇒ 旧逻辑归警告、errors 为空）。
    #   反向钉（证伪，判据 35u）：**良性警告不许被误判成硬错** —— lint 自己的
    #   `report()`（renpy/lint.py:63）用 `path:line msg`，`problem_listing()` 用
    #   `filename:` + `* line N msg`，都不会是 `File "...", line N:` 形态。
    _pe_src2 = ("Ren'Py 8.5.3 lint report\n\n"
                "File \"game/systems/x.rpy\", line 143: expected '=' not found.\n"
                "     default persistent.ft = set()\n"
                "                        ^\n\n"
                "Statistics:\n"
                "  8,672 dialogue blocks")
    _pe_e, _pe_w, _ = parse_report(_pe_src2)
    _pe2_ok = (len(_pe_e) == 1 and len(_pe_w) == 0
               and _pe_e[0].startswith('File "game/systems/x.rpy", line 143'))
    ok = ok and _pe2_ok
    print("  %s 解析错误 ⇒ 归硬错＋上下文行不计警告（errors=%d warns=%d）"
          % ("✅" if _pe2_ok else "❌", len(_pe_e), len(_pe_w)))
    _pe_src3 = ("Ren'Py 8.5.3 lint report\n\n"
                "Warnings:\n"
                "  game/script/y.rpy:34 Warning: unused image\n\n"
                "Statistics:\n"
                "  8,672 dialogue blocks")
    _pe_e3, _pe_w3, _ = parse_report(_pe_src3)
    _pe3_ok = (len(_pe_e3) == 0 and len(_pe_w3) == 1)
    ok = ok and _pe3_ok
    print("  %s 反向：良性警告不误判硬错（errors=%d warns=%d）"
          % ("✅" if _pe3_ok else "❌", len(_pe_e3), len(_pe_w3)))
    print("SELFTEST %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    args = sys.argv[1:]
    quiet = "--quiet" in args
    if "--selftest" in args:
        return _selftest_inflight()

    renpy = find_renpy()
    if not renpy:
        print("!! 找不到 renpy.exe —— 检查 RENPY_CANDIDATES")
        return 3
    if not os.path.isdir(PROJ):
        print(f"!! 项目目录不存在: {PROJ}")
        return 3

    t0 = time.time()
    # ── 改动点A（判据 35lt·补5，2026-11-06 · 主人裁定方案①）──────────────────────
    #  🔴 根因：`lint` 命令未声明 `uses_display` ⇒ `post_init()`（arguments.py:352-353）
    #     强制 `SDL_VIDEODRIVER=dummy`；dummy 下硬件渲染器 gl2/angle2/gles2 全失败
    #     （无 OpenGL）⇒ 回退 `sw`；`SWDraw.init` → `pygame.display.set_mode(...)`
    #     （swdraw.py:708）在 dummy 上 **CPU 空转 ~98% 永不返回** ⇒ lint 卡死到 TIMEOUT。
    #  ✅ 解法：覆盖为 `offscreen`（软件离屏驱动，无需真实窗口）——lint 三臂实测
    #     ~10s 完成 rc=0，报告与判定干净（判据 35lt·补4 语义等价已证）。
    #  ⚠️ 必须连同 game code 的执行环境一起给（子进程独立 env）——`--filename`
    #     只重定向 stdout、**不阻止** game code 执行，解决不了开屏崩溃（见改动点B）。
    _lint_env = dict(os.environ)
    _lint_env["SDL_VIDEODRIVER"] = "offscreen"
    # 判据 35hz·补（2026-11-15）：加 `--check-unclosed-tags` 抓未闭合文本标签。
    # 阳性对照（临时工程，2026-11-15 实测）：
    #   `"这是 {b}未闭合的加粗标签 测试。"` → 不加 flag ⇒ rc=0 无报警；
    #   加 flag ⇒ `game/script.rpy:3 One or more text tags were left open at the end of the string: 'b'`
    # 存量扫描（真仓 2026-11-15）：加 flag 后零 unclosed 报警 ⇒ 开启安全，不引历史债。
    # ⭐ 与本仓 {fact}/{claim}/{shader} 自定义标签强相关——check_my_text_style.py 剥标签后看不见这类错。
    # 🔴 单次 lint 偶发统计区为空（并行 Ren'Py 进程改写缓存/抢线程，2026-11-16 实证）；
    #    此时不是「零台词」，而是**读数不可信**。无硬错、无 Traceback 时重试最多 3 次，
    #    取第一次有非零计数的报告；持续空才走下面的 FAIL。
    out = err = ""
    errors, warns, stats = [], [], []
    r = None
    for attempt in range(1, 4):
        try:
            # Ren'Py initializes save tokens even for lint. Never use player saves.
            with renpy_lint_mutex(), tempfile.TemporaryDirectory(prefix="yyza-lint-", ignore_cleanup_errors=True) as saves:
                _lint_env["RENPY_PATH_TO_SAVES"] = saves
                r = subprocess.run([renpy, os.path.abspath(PROJ), "lint", "--check-unclosed-tags"],
                                   capture_output=True, timeout=TIMEOUT, env=_lint_env)
        except subprocess.TimeoutExpired:
            if attempt == 3:
                print(f"!! lint 超时（{TIMEOUT}s）")
                return 3
            time.sleep(1.0)
            continue
        except TimeoutError:
            print("!! 等待 renpy lint 互斥量超时")
            return 3
        out = (r.stdout or b"").decode("utf-8", "replace")
        err = (r.stderr or b"").decode("utf-8", "replace")
        errors, warns, stats = parse_report(out)
        _counts = [int(_m.group(1).replace(",", ""))
                   for _s in stats
                   for _m in re.finditer(r"([\d,]+)\s+(?:dialogue blocks|menus|images|screens)", _s)]
        if any(_c > 0 for _c in _counts) or errors or "Traceback" in out or "Traceback" in err:
            break
        if attempt < 3:
            time.sleep(1.0)
    dt = time.time() - t0

    if "--raw" in args:
        print("=" * 78)
        print(out)
        if err.strip():
            print("--- stderr ---")
            print(err)
        print("=" * 78)

    # 崩溃/异常优先
    if "Traceback" in out or "Traceback" in err:
        print("❌ lint 崩溃（Traceback）：")
        for l in (err or out).splitlines():
            if "Error" in l or "error" in l:
                print("   ", l.strip()[:100])
        return 1

    if not quiet:
        print(f"renpy lint 完成：rc={r.returncode}（⚠️ lint 有错也 exit 0，故 rc 不可信）  {dt:.1f}s")
        print(f"  报告 {len(out)} 字符；硬错 {len(errors)} 条；警告 {len(warns)} 条")
        if stats:
            print("  统计:")
            for s in stats[:6]:
                print(f"     {s[:96]}")

    if errors:
        # 🔴 判据 35wl·补3：先按「在途窗口」分流，再决定 FAIL／REVIEW
        _infl, _hard = judge_errors(errors)
        if _hard:
            print()
            print("❌ FAIL —— lint 报出硬错：")
            for e in _hard[:20]:
                print(f"   {e[:110]}")
            if len(_hard) > 20:
                print(f"   …还有 {len(_hard)-20} 条")
            # 判据 35lt·补3 之 ①（主人 m04021）：过窗在途的红灯点名归属（📌 协议行，
            # run_checks.paths_in 只认 `📌 归属：` 开头的行）。⛔ 纯输出，不改判红。
            _own = owner_lines(_hard)
            if _own:
                for _o in _own[:8]:
                    print("   " + _o)
                print("   ⇒ 由该文件的改动者提交后重跑：python tools/check_lint.py")
            if _infl:
                print()
                print("⏳ 另有 %d 条在路上文件（已降级，不参与本次判红）：" % len(_infl))
                for (e, _rel), _age in _infl[:6]:
                    print("   %s" % _gi.describe(_rel or lint_rel(e), _age))
            return 1
        # 只剩在途文件的错 ⇒ REVIEW（⛔ 非豁免：过窗仍存在即判红）
        _win = _gi.resolve_minutes()
        print()
        print("⏳ 在途文件上的 lint 硬错 %d 条 —— 已降级 REVIEW"
              "（🔴 非豁免：过 %.0f 分钟仍存在即判红）" % (len(_infl), _win))
        for (e, _rel), _age in _infl[:12]:
            print("   %s  %s" % (_gi.describe(_rel or lint_rel(e), _age), e[:70]))
        return 2

    # ── 统计健全性（2026-10-20 加）：lint 若**未加载到脚本**（basedir 用错 / game/ 瞬时为空 /
    #    与文件改写竞态），会输出「0 menus, 0 images, and 0 screens」且无 dialogue blocks 行；
    #    此时「Statistics: 之前的非空行」同样为空（仅余 It is advised 等噪声 ⇒ 旧逻辑最多 rc=2），
    #    旧逻辑会把它当「没问题」放过 —— 实测已发生（2026-10-20 10:37 与 10-14 各一次）。
    #    正解：**至少一个非零计数**才允许判绿（catches 空加载，且与 ctrl_lint.py 的桩报告兼容：
    #    桩只给 "8,672 dialogue blocks"，blocks>0 ⇒ 不受影响）。
    counts = []
    for _s in stats:
        for _m in re.finditer(r"([\d,]+)\s+(?:dialogue blocks|menus|images|screens)", _s):
            counts.append(int(_m.group(1).replace(",", "")))
    if not any(c > 0 for c in counts):
        print()
        print("❌ FAIL —— lint 统计异常：未见到任何非零计数（疑似未加载到脚本）")
        print(f"   统计区原文（前 3 行）: {stats[:3]}")
        # 判据 35lt·补3（2026-11-02 · 主人 m05911①）：lint 因语法错误当场中止时，
        # 报告里带 `File "x.rpy", line N: msg` ⇒ 把归属自报出来，别只印一句「统计异常」。
        _perr = parse_error_rows(out)
        if _perr:
            print("   解析错误 %d 处：" % len(_perr))
            for _rel, _ln, _msg in _perr[:6]:
                print("     %s:%s %s" % (_rel or "(路径抽不到)", _ln, _msg[:80]))
            _own2 = owner_lines(["File \"%s\", line %s: x" % (_rel, _ln)
                                 for _rel, _ln, _msg in _perr if _rel])
            for _o in _own2[:8]:
                print("   " + _o)
            if _own2:
                print("   ⇒ 由该文件的改动者提交后重跑：python tools/check_lint.py")
        print("   排查：① renpy.exe 的 basedir 是否为 YYZA（须含 game/）"
              "② game/ 下 .rpy 是否可读 ③ 是否有并行实例正在改写线程")
        return 1

    if warns:
        print()
        print(f"🔍 REVIEW —— 无硬错，但有 {len(warns)} 条警告（⛔ 不阻断，须人工判断）：")
        for w in warns[:12]:
            print(f"   {w[:110]}")
        if len(warns) > 12:
            print(f"   …还有 {len(warns)-12} 条")
        return 2

    print("✅ PASS —— lint 无错无警告")
    return 0


if __name__ == "__main__":
    sys.exit(main())
