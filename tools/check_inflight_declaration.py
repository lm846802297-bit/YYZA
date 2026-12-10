# -*- coding: utf-8 -*-
"""check_inflight_declaration.py —— 「大改动长时间未提交」必须有可见的占用声明（判据 35wd）

═══ 为什么要有这条器（2026-10-29 主人指示）═══
本仓早就有**改动声明**机制（`多agent协作规范.md` §7.2 ＋ `tools/who_edits.py`），
但实测**16 天一次都没被用过**：

    ls .workbuddy/locks/         → 只有 README.md 和 _TEMPLATE.md
    python tools/who_edits.py    → 「locks/ 存在但未解析到任何改动声明」rc=2

⇒ 机制存在 ≠ 机制在用。后果是：别人只能靠 `git status` 逐个猜「这个文件是不是有人在改」。
本轮实证：`d1b_ch3.rpy` **1292 增/1284 删未提交、挂了 128 分钟**，我在 3 个不同环节
想动它都被挡回；而 `.workbuddy/locks/` 里**没有任何声明**说明是谁在改。

═══ 判据 ═══
一个**已跟踪**文件若同时满足：
  · 未提交改动量（增+删） ≥ `MIN_LINES`（默认 300）
  · mtime 距今          ≥ `MIN_MINUTES`（默认 60）
则 `who_edits.py <该文件>` 必须能解析出**至少一条**覆盖它的声明。
否则判红，并点名「哪个文件、多少行、多久、建议挂哪个声明」。

⛔ 这不是封锁：声明只是可见性（§7.2 原文「它**不是锁**」），不阻塞任何人。
⛔ 也不惩罚正常在途：`MIN_LINES`/`MIN_MINUTES` 双阈值，日常小改（<300 行或 <60 分钟）不报。

═══ 退出码 ═══
 0 ＝ 无「大且久」的未声明文件（或全部已声明）
 1 ＝ 有未声明的大改动（点名清单）
 2 ＝ 机制未启用（没有 `who_edits.py` 或 `locks/` 目录）—— ⛔ 不算通过，也不冒充失败
 3 ＝ 环境不满足（不在 git 仓库 / git 不可用）

用法：python tools/check_inflight_declaration.py [--min-lines N] [--min-minutes M] [--json]
"""
import json
import os
import re
import subprocess
import sys
import time

# 🔴 编码护栏（判据：check_encoding_guard 核 B／核 D）：
#   ① 本器会 print 非 GBK 字符（中文、⚠️、·）⇒ 必须先把 stdout/stderr 切 UTF-8；
#   ② 本器 spawn python 子进程（tools/who_edits.py）⇒ 必须给子进程显式 UTF-8 环境，
#      否则子进程 stdout 落 GBK，它一 print 非 GBK 字符就 UnicodeEncodeError
#      ⇒ 我这里拿到的是空输出/异常，会把「有人占用」误判成「无声明」。
#   ⚠️ 环境变量必须**在 spawn 之前**设，且用 setdefault（不覆盖调用方显式指定）。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCKS = os.path.join(ROOT, '.workbuddy', 'locks')
WHO = os.path.join(ROOT, 'tools', 'who_edits.py')

OK, RED, REVIEW, ENV = 0, 1, 2, 3

DEFAULT_MIN_LINES = 300
DEFAULT_MIN_MINUTES = 60

# ⛔ 不报的路径类：过程记录 / 产物区（它们本来就常驻未提交）
SKIP_DIRS = ('.workbuddy/memory/', '.workbuddy/handover/', '.trash/',
             'tools/_archive', '.box-agent-scratch/', 'outputs/')
SKIP_SUFFIX = ('.bak', '.log', '.pyc')


def _arg(name, default, cast=int):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            try:
                return cast(sys.argv[i + 1])
            except Exception:
                pass
    return default


def _utf8_env():
    """给子进程的不覆盖式 UTF-8 环境（核 D 要求的"逐调用 env="正解）。"""
    e = dict(os.environ)
    e.setdefault("PYTHONIOENCODING", "utf-8")
    e["PYTHONUTF8"] = "1"          # Python 3.7+：强制 UTF-8 模式，双保险
    return e


def _git(args):
    # 🔴 2026-10-31 修（本轮 closeout 实证的 CRASH 假红）：`text=True` 不给 `encoding=`
    #   ⇒ 父端按本机 locale(cp936/GBK) 解码 git 的 **UTF-8** stderr
    #   ⇒ 只要有中文路径的 CRLF 漂移文件，git 就会打
    #   `warning: in the working copy of 'docs/00_看板与总览/…', CRLF will be replaced…`
    #   那行 UTF-8（含 0x80）⇒ subprocess 的 reader 线程抛
    #   `UnicodeDecodeError: 'gbk' codec can't decode byte 0x80 in position 51`
    #   ⇒ stderr 出现行首 `Traceback (most recent call last):` ⇒ run_checks 判 **CRASH**
    #   ⇒ 门禁明明 rc=0 却被算成 FAIL（实测：本轮 --closeout 的第 2 个 FAIL）。
    #   正解＝父端显式按 UTF-8 解码（判据 35hk／核 E 同族）。
    return subprocess.run(['git'] + args, cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return OK
    as_json = "--json" in sys.argv
    min_lines = _arg('--min-lines', DEFAULT_MIN_LINES)
    min_minutes = _arg('--min-minutes', DEFAULT_MIN_MINUTES)

    # 环境
    chk = _git(['rev-parse', '--is-inside-work-tree'])
    if chk.returncode != 0 or chk.stdout.strip() != 'true':
        print("ENV: 不在 git 工作区内")
        return ENV

    # 机制是否启用
    if not os.path.isdir(LOCKS) or not os.path.isfile(WHO):
        print("REVIEW: 改动声明机制未启用（缺 .workbuddy/locks/ 或 tools/who_edits.py）")
        print("        ⇒ ⛔ 不冒充通过：本条无从判定")
        return REVIEW

    print("=" * 78)
    print("在途大改动 · 占用声明核查（判据 35wd）")
    print("阈值：改动 ≥ %d 行 且 mtime ≥ %d 分钟" % (min_lines, min_minutes))
    print("=" * 78)

    # 取未提交改动量
    # 🔴 2026-10-29 修（本轮实证推翻了自己十几轮引用的数据）：
    #   `git diff HEAD --numstat` 报的是**表面行数**——若文件经历整文件 EOL 漂移
    #   （LF→CRLF），会把每一行都算成「删+增」⇒ 严重虚高。
    #   实测（2026-10-29）：
    #       d1b_ch3.rpy   表面 1292 行 → 真实内容   8 行
    #       d3_amine.rpy  表面 1965 行 → 真实内容  21 行
    #       epilogue.rpy  表面 2555 行 → 真实内容   7 行
    #       d1_arrival.rpy 表面 1207 行 → 真实内容  6 行
    #   ⇒ 用 `--ignore-cr-at-eol` 取**真实内容改动**做阈值判断，并同时报两个数
    #     （⛔ 不掩饰 EOL 漂移，它本身是 `check_eol_drift` 的缺陷，只是不该算进"改动量"）。
    num = _git(['diff', 'HEAD', '--ignore-cr-at-eol', '--numstat'])
    if num.returncode != 0:
        print("ENV: git diff 失败：%s" % (num.stderr or '').strip()[:120])
        return ENV
    # 表面值（仅用于展示"其中多少是 EOL 漂移"）
    num_raw = _git(['diff', 'HEAD', '--numstat'])
    surf = {}
    for _ln in (num_raw.stdout or '').splitlines():
        _p = _ln.split('	')
        if len(_p) >= 3 and _p[0] != '-' and _p[1] != '-':
            try:
                surf[_p[2].strip().strip('"').replace(chr(92), '/')] = int(_p[0]) + int(_p[1])
            except ValueError:
                pass

    now = time.time()
    big = []
    for ln in (num.stdout or '').splitlines():
        parts = ln.split('\t')
        if len(parts) < 3:
            continue
        a, d, path = parts[0], parts[1], parts[2].strip().strip('"')
        if a == '-' or d == '-':          # 二进制
            continue
        try:
            n = int(a) + int(d)
        except ValueError:
            continue
        if n < min_lines:
            continue
        p = path.replace('\\', '/')
        if p.endswith(SKIP_SUFFIX) or any(p.startswith(x) or ('/' + x) in ('/' + p) for x in SKIP_DIRS):
            continue
        full = os.path.join(ROOT, p)
        if not os.path.isfile(full):
            continue
        age = (now - os.path.getmtime(full)) / 60.0
        if age < min_minutes:
            continue
        big.append((p, n, age))

    if not big:
        print("\n✅ 无「大且久」的未提交文件")
        print("RESULT: PASS（阈值内无候选）")
        if as_json:
            print(json.dumps({"result": "PASS", "candidates": []}, ensure_ascii=False))
        return OK

    print("\n候选 %d 个（改动大 且 挂得久）：" % len(big))
    undeclared = []
    for p, n, age in sorted(big, key=lambda x: -x[1]):
        r = subprocess.run([sys.executable, WHO, p], cwd=ROOT,
                           capture_output=True, text=True, encoding='utf-8', errors='replace',
                           env=_utf8_env())
        rc = r.returncode
        # 🔴 2026-10-29 修（本轮实证踩到）：`who_edits.py <文件>` 的退出码语义是
        #   0 ＝ **无冲突**（没人声明占这个文件）｜1 ＝ **有冲突**（已被别人声明）｜2 ＝ 机制未启用。
        #   ⛔ 别按"0=成功"的直觉读 —— 我第一版就这么读反了，把 rc=1（已声明）当成了「未声明」。
        #   出处：who_edits.py 文件头「退出码 … 1 = **有冲突**（我要改的文件已被别人声明）」。
        if rc == 1:
            mark = '✅ 已有占用声明'
        elif rc == 0:
            mark = '❌ 无占用声明'
            undeclared.append((p, n, age, 'rc=0 无声明'))
        elif rc == 2:
            mark = '⚠️ 声明机制未解析到任何声明'
            undeclared.append((p, n, age, 'rc=2 无声明'))
        else:
            mark = '⚠️ who_edits 异常 rc=%d' % rc
            undeclared.append((p, n, age, 'rc=%d 异常' % rc))
        print("  %-52s %5d 行  %6.0f 分钟  %s" % (p, n, age, mark))
        # 🔴 2026-10-29：把「表面虚高」显性化。若表面 diff 远大于真实内容改动，
        #   说明该文件有整文件 EOL 漂移（那是 `check_eol_drift` 的缺陷，
        #   ⛔ 不该混进「改动量」里虚报工作量，但也 ⛔ 不该静默掩盖）。
        _s = surf.get(p, 0)
        if _s and _s > n * 1.5 and (_s - n) >= 50:
            print("      ⚠️ 表面 diff %d 行，其中 %d 行是**纯换行符漂移**（真实内容仅 %d 行）"
                  % (_s, _s - n, n))
            print("         ⇒ 该文件很可能有 LF→CRLF 漂移，另见 check_eol_drift")

    print("\n" + "-" * 78)
    if undeclared:
        print("❌ 以下文件改动大且挂得久，但**没有占用声明**（别人只能靠 git status 猜）：")
        for p, n, age, why in undeclared:
            print("   · %s（%d 行 / %.0f 分钟 / %s）" % (p, n, age, why))
        print()
        print("   建议（不阻塞，只求你挂一下）：")
        print("     1. cp .workbuddy/locks/_TEMPLATE.md .workbuddy/locks/<你的会话标识>.md")
        print("     2. 把「- 范围：」写成上面这些路径（可写目录级，如 YYZA/game/script/）")
        print("     3. 收工 rm 该文件")
        print("   规范出处：docs/00_看板与总览/多agent协作规范.md §7.2")
        print("RESULT: FAIL（%d 个未声明的大改动）" % len(undeclared))
        if as_json:
            print(json.dumps({"result": "FAIL",
                              "undeclared": [{"path": p, "lines": n,
                                              "minutes": round(age), "why": w}
                                             for p, n, age, w in undeclared]},
                             ensure_ascii=False))
        return RED

    print("✅ 全部候选都有可见的占用声明")
    print("RESULT: PASS（%d 个候选，全部已声明）" % len(big))
    if as_json:
        print(json.dumps({"result": "PASS", "candidates": len(big)}, ensure_ascii=False))
    return OK


if __name__ == '__main__':
    sys.exit(main())
