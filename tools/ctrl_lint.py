#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_lint.py —— `tools/check_lint.py` 的沙箱式阳性对照（判据 35fg）

⭐ 为什么用「桩」而不是真跑 Ren'Py SDK（2026-10-12 m06545 决策，理由写死在案）：
   `check_lint.py` 是**包装器** —— 它自己不含判据，真正被检验的是它把
   `renpy.exe <proj> lint` 的输出**解析**成 PASS/REVIEW/FAIL 的那段逻辑
   （`parse_report()`：`Statistics:` 之前的非空内容 ＝ 问题清单；含 `Errors:` ⇒ rc=1；
    仅警告 ⇒ rc=2；空 ⇒ rc=0；Traceback ⇒ rc=1）。
   · 真跑一次 `renpy.exe lint` ≈ 40–60 s，而元门禁 ⑤ 会在**每次回归**里实跑全部对照
     ⇒ 真跑会把 `run_checks.py` 拖长数十秒；
   · 且它把 SDK 路径（`C:\\Renpy\\renpy-8.5.3-sdk`）与整个 `YYZA` 工程写死在判据里
     ⇒ 换机即 rc=3，无法作为稳定测试。
   ⇒ 本对照**桩掉外部 SDK**：patch 沙箱里的门禁副本，让它拿到一段**固定的 lint 报告文本**，
     再验证判据真能判红。这不是「假绿」：被替换掉的那一行**只负责取原始文本**，
     判定逻辑（`parse_report()` ＋ 统计健全性断言）全程原样参与。
     ⛔ 全程只改 `_st_ctrl/ctrl_lint/` 沙箱副本，真实工程零写入。

🔴 2026-10-20 扩为**双场景**（判据 35fg①「每个判据都要有对照」）：
   · 场景 1（原有）：报告里加一个 `Errors:` 段落 ⇒ rc 0→1 且打印『lint 报出硬错』；
   · 场景 2（新增）：把报告的统计改成 **0 计数**
     （`The game contains 0 menus, 0 images, and 0 screens.`，且无 dialogue blocks 行
      ⇒ 仿真「lint 未加载到脚本」）⇒ rc 0→1 且打印『lint 统计异常』
     （＝ 2026-10-20 新增的统计健全性断言）。
   背景：该断言为 `check_lint.py` 的「0 计数假绿」盲区而加 —— 实测 2026-10-20 10:37
   与 10-14 各出现一次：lint 扫到空/残缺 script 集时问题清单同样为空，旧逻辑最多 rc=2
   而不会被当 FAIL。若日后有人删掉该断言，场景 2 会立刻判红 ⇒ 防「断言被静默移除」。

退出码：0＝两个场景都成立 ｜ 1＝任一场景抓不到／基线不干净／沙箱自检失败
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GATE = "check_lint.py"
# `check_lint.py` 目前是 CRLF；OUT_FIXED 是多行打桩文本，必须按门禁文件的真实行尾生成，
# 否则 `_patch_gate` 写入后与 `_eol_fix` 对齐的注入锚点混行尾 ⇒ 注入 0 命中。
# 这里动态读一次，门禁以后改 LF 也自动跟随。
_GATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), GATE)
with open(_GATE_PATH, "rb") as _f:
    _GATE_BYTES = _f.read()
_GATE_EOL = "\r\n" if b"\r\n" in _GATE_BYTES else "\n"

# 🔴 对照锚点纪律（2026-11-16）：
#   ① 优先单行锚点：多行锚在 CRLF 门禁文件上会被 `_patch_gate` 原样匹配，LF 字符串必 0 命中。
#   ② 多行打桩文本按 `_GATE_EOL` 生成；改 `check_lint` 的 subprocess/重试结构时同步核对 5 场景。
# 仅为让 `os.path.isdir(PROJ)`（PROJ="YYZA"）在沙箱里成立而镜像一个占位输入
PROBE_INPUT = "YYZA/game/script/d0_branch_prologue.rpy"
# 🔴 判据 35wl·补3（2026-10-29）：门禁现在 `import gate_inflight`（在途窗口 helper）
#   ⇒ 沙箱必须一起镜像，否则沙箱内 ImportError ⇒ **基线红**（与 ctrl_my_text_style 同病）。
FILES = [PROBE_INPUT, "tools/gate_inflight.py"]

SUB = '                r = subprocess.run([renpy, os.path.abspath(PROJ), "lint", "--check-unclosed-tags"],'
SUB_STUB = '                r = type("_R", (), {"stdout": b"", "stderr": b"", "returncode": 0})()  # ctrl stub'
CAPTURE = '                                   capture_output=True, timeout=TIMEOUT, env=_lint_env)'
CAPTURE_STUB = '                pass  # ctrl stub'
# 🔴 2026-11-16：`check_lint` 已加命名互斥量＋空统计三次重试 ⇒ 打桩拆成两条**单行**锚点
#    （subprocess 首行 / capture 行），避免多行锚在 CRLF 的 check_lint.py 上 0 命中。
#    同时把 `with renpy_lint_mutex():` 换成 `if True:`，避免对照被真实 lint 排队。
#    ⛔ 不要再按旧的 `try:/except TimeoutExpired/dt` 整块替换——锚点已随重试块改变。

OUT = '    out = (r.stdout or b"").decode("utf-8", "replace")'

OUT_FIXED = '''    out = "\\n".join([
        "Ren'Py 8.5.3.26051504 lint report, generated at: ctrl",
        "",
        "Statistics:",
        "  8,672 dialogue blocks",
    ])'''.replace("\n", _GATE_EOL)

# 桩：只换掉「取原始文本」那一行，判定逻辑原样参与
PATCH = [
    ('    renpy = find_renpy()', '    renpy = "ctrl_stub_renpy"'),
    (SUB, SUB_STUB),
    (CAPTURE, CAPTURE_STUB),
    # ⚠️ 2026-12-10：门禁已把 mutex 并入多 with 列表（with renpy_lint_mutex(), tempfile...）
    #    旧锚点 `with renpy_lint_mutex():` 命中 0 次 ⇒ 改为摘掉该 with 项。
    ('with renpy_lint_mutex(), tempfile.TemporaryDirectory(',
     'with tempfile.TemporaryDirectory('),
    (OUT, OUT_FIXED),
]

# ── 场景 1 锚点／注入：在 `Statistics:` 之前插一个 Errors 段（原有判据）──
ANCHOR_ERR = '\n        "Statistics:",\n'
INJ_ERR = '\n        "Errors:",\n        "ctrl 注入的硬错行",\n        "Statistics:",\n'

# ── 场景 2 锚点／注入：把非零统计换成 0 计数报告（新增统计健全性判据）──
ANCHOR_ZERO = '        "  8,672 dialogue blocks",\n'
INJ_ZERO = '        "The game contains 0 menus, 0 images, and 0 screens.",\n'


def _scenario(title, anchor, injected, expect):
    print()
    print("#### %s" % title)
    return run_control(
        gate=GATE,
        files=FILES,
        injections=[{"rel": "tools/" + GATE, "old": anchor, "new": injected}],
        expect=expect,
        patch_gate=PATCH,
        note="桩掉 renpy.exe，只验判据",
        base_rc=None, mut_rc_delta=1, base_allow_fail=True,
    )


def _scenario_owners():
    """场景 4／4（判据 35lt·补3 之 ① · 主人 m04021）：`owner_lines` 注入式——

    过窗脏文件必须出 📌 归属行；clean／抽不到路径必须不出；窗口关死（minutes=0）
    仍出（🔴 硬判 ≠ 不归属）。另钉主接线：main 的 hard 分支必须真调 `owner_lines(_hard)`。
    🔴 夹具必须真落盘（真实 mtime）：`age_minutes` 读的是 `os.path.getmtime`，
    光给 dirty 集合拿到的是 unknown ⇒ 静默跳过 ⇒ 对照假绿（判据 35vw 同族）。
    ⛔ 不碰真实仓库：夹具放 tempfile，经 `root=` 传入。
    """
    import tempfile
    import time as _t
    print()
    print("#### 场景 4／4：owner_lines 注入（stale⇒📌／clean⇒无／关窗⇒仍📌／接线钉）")
    tmp = tempfile.mkdtemp(prefix="ctrl_lint_owners_")
    try:
        sdir = os.path.join(tmp, "YYZA", "game", "script")
        os.makedirs(sdir)
        _now = _t.time()
        for _name in ("_pt_owner.rpy", "committed.rpy"):
            _p = os.path.join(sdir, _name)
            with open(_p, "w", encoding="utf-8", newline="\n") as _f:
                _f.write("# fixture\n")
            os.utime(_p, (_now - 3600.0, _now - 3600.0))   # 1 小时前 ⇒ 过 30 分钟窗
        gate_abs = os.path.abspath(os.path.join("tools", GATE))
        code = """# -*- coding: utf-8 -*-
import importlib.util, sys, time
sys.stdout.reconfigure(encoding="utf-8")
spec = importlib.util.spec_from_file_location("ck", r'%(gate)s')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
root = r'%(tmp)s'
dirty = {"YYZA/game/script/_pt_owner.rpy"}
now = time.time()
stale = "game/script/_pt_owner.rpy:12 硬错甲（注入）"
clean = "game/script/committed.rpy:34 硬错乙（注入）"
nopth = "完全抽不到路径的错行（注入）"
own = m.owner_lines([stale, clean, nopth], root=root, dirty=dirty, minutes=30.0, now=now)
ok1 = len(own) == 1 and own[0].startswith("📌 归属：YYZA/game/script/_pt_owner.rpy")
own0 = m.owner_lines([stale], root=root, dirty=dirty, minutes=0.0, now=now)
ok2 = len(own0) == 1 and "📌 归属：" in own0[0]
ownc = m.owner_lines([clean], root=root, dirty=dirty, minutes=30.0, now=now)
ok3 = ownc == []
ownn = m.owner_lines([nopth], root=root, dirty=dirty, minutes=30.0, now=now)
ok4 = ownn == []
src = open(r'%(gate)s', encoding="utf-8", newline="").read()
ok5 = "owner_lines(_hard)" in src
print("OWN_OK", ok1, ok2, ok3, ok4, ok5)
""" % {"gate": gate_abs, "tmp": tmp}
        ep = os.path.join(tmp, "_eval.py")
        with open(ep, "w", encoding="utf-8", newline="\n") as _f:
            _f.write(code)
        _env = dict(os.environ)
        _env["PYTHONIOENCODING"] = "utf-8"   # 判据 35nn：子进程必须 UTF-8
        _env["PYTHONUTF8"] = "1"
        r = subprocess.run([sys.executable, ep], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=_env)
        out = (r.stdout or "") + (r.stderr or "")
        good = (r.returncode == 0 and "OWN_OK True True True True True" in out)
        print("  %s rc=%d ｜ stale⇒📌／关窗⇒仍📌／clean⇒无／无路径⇒无／main 接线钉"
              % ("✅" if good else "🔴", r.returncode))
        if not good:
            for _l in out.strip().split("\n")[-6:]:
                print("     %s" % _l[:104])
            return 1
        return 0
    finally:
        import shutil
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except PermissionError:
            pass   # 运行时审计钩子保护 Temp ⇒ 清理失败不判对照失败（判据 35xo）


def _scenario_inflight():
    """场景 3／3（判据 35wl·补3）：`--selftest` 双向成立（新鲜⇒降级／过窗⇒仍硬判）。

    ⚠️ 这里**不走沙箱**：`--selftest` 自己造临时文件、不读 SDK、不写工程
    （⛔ 若哪天它开始写真实仓库，本层的「真实文件零改动」就该出现——所以下面同时核 rc）。
    """
    print()
    print("#### 场景 3／3：在途窗口双向（--selftest：新鲜⇒降级／45 分钟⇒仍硬判）")
    _env = dict(os.environ)
    _env["PYTHONIOENCODING"] = "utf-8"      # 判据 35nn／check_encoding_guard 核 D：子进程必须 UTF-8
    _env["PYTHONUTF8"] = "1"
    r = subprocess.run([sys.executable, os.path.join("tools", GATE), "--selftest"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=_env)
    out = (r.stdout or "") + (r.stderr or "")
    hit = ("SELFTEST PASS" in out)
    good = (r.returncode == 0 and hit)
    # 🔴 反向钉：必须能看到「45 分钟 ⇒ 仍硬判」那条，⛔ 不许只剩单向
    rev = ("45 分钟" in out and "✅" in out)
    print("  %s rc=%d ｜ SELFTEST PASS=%s ｜ 含反向钉=%s"
          % ("✅" if good and rev else "🔴", r.returncode, hit, rev))
    if not (good and rev):
        for l in out.strip().split("\n")[-6:]:
            print("     %s" % l[:104])
        return 1
    return 0


# ── 场景 5 锚点／注入：解析错误必须归**硬错**（判据 35lt·补3·补 · 主人 m06202②）──
#   旧逻辑：`expected '=' not found` 不含 "error" ⇒ `parse_report()` 把它归成警告
#   ⇒ `errors` 为空 ⇒ 只能靠「统计区为空」才发现语法错误（且 📌 归属走的是统计异常分支）。
#   现在：解析错误一律归硬错 ⇒ 直接走**已接线的硬错分支**（📌 归属在那里，判据 35lt·补3）。
#   🔴 证伪（引擎侧取证）：lint 自己的 `report()` 用 `"%s:%d " % (fn, ln)`
#   （`renpy/lint.py:63`），`problem_listing()` 用 `filename:` + `    * line  12 msg`
#   （`renpy/lint.py:88-120`）—— **都不会**是 `File "...", line N:` 形态；后者只来自
#   lexer 的 `ParseError.message`（`renpy/lexer.py:79`）⇒ ⛔ 不会把良性警告误判成硬错。
#   ⚠️ 锚点必须插在 `Statistics:` **之前**：`parse_report()` 先按 `Statistics:` 分区、
#      再对问题清单逐行分类 ⇒ 插进统计区根本进不了 `parse_report()`。
ANCHOR_PARSE = '        "",\n        "Statistics:",'
INJ_PARSE = ('        "File \\"game/script/d0_branch_prologue.rpy\\", line 12: '
             'expected \'=\' not found.",\n'
             '        "",\n        "Statistics:",')


def _scenario_parse_error():
    """场景 5／5（判据 35lt·补3·补 · 主人 m06202②）：解析错误 ⇒ 归**硬错**并走硬错分支。

    · 端到端（桩报告）：插一条 `File "...", line N: msg` ⇒ rc 0→1，
      且打印「lint 报出硬错」（⛔ 不再只印「统计异常」）；
    · 白盒：`parse_error_rows()` 必须抽出 `YYZA/game/...`（`game/`⇒`YYZA/` 归一）、
      行号与消息在位、无关行不误抽；`parse_report()` 必须把解析错误放进
      `errors`（硬错）且**良性警告不误判**（判据 35u 的反向钉）。
    """
    print()
    print("#### 场景 5／5：解析错误 ⇒ 归硬错（走硬错分支，不再只印「统计异常」）")
    import tempfile
    rc_e = _scenario("  (a) 端到端：插解析错误 ⇒ rc 0→1 且走**硬错**分支",
                     ANCHOR_PARSE, INJ_PARSE,
                     ["lint 报出硬错", "d0_branch_prologue.rpy"])
    gate_abs = os.path.abspath(os.path.join("tools", GATE))
    tools_dir = os.path.abspath("tools")
    code = '''# -*- coding: utf-8 -*-
import importlib.util, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r'%(tools)s')
spec = importlib.util.spec_from_file_location("ck", r'%(gate)s')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
rows = m.parse_error_rows("\\n".join([
    'File "game/script/a.rpy", line 12: syntax error here',
    'File "YYZA/game/systems/b.rpy", line 34: boom',
    'no parse error on this line',
]))
ok1 = rows[0][0] == "YYZA/game/script/a.rpy" and rows[0][1] == "12"
ok2 = rows[1][0] == "YYZA/game/systems/b.rpy" and rows[1][1] == "34"
ok3 = len(rows) == 2
_pe = ("Ren'Py 8.5.3 lint report\\n\\n"
       "File \\"game/script/a.rpy\\", line 12: expected '=' not found.\\n"
       "     default x = set()\\n"
       "                     ^\\n\\nStatistics:\\n  8,672 dialogue blocks")
_e, _w, _ = m.parse_report(_pe)
ok4 = len(_e) == 1 and len(_w) == 0 and _e[0].startswith('File "game/script/a.rpy"')
_warn = ("Ren'Py 8.5.3 lint report\\n\\nWarnings:\\n"
         "  game/script/c.rpy:9 Warning: unused image\\n\\nStatistics:\\n  8,672 dialogue blocks")
_e2, _w2, _ = m.parse_report(_warn)
ok5 = len(_e2) == 0 and len(_w2) == 1
print("PER_OK", ok1, ok2, ok3, ok4, ok5)
''' % {"gate": gate_abs, "tools": tools_dir}
    tmp = tempfile.mkdtemp(prefix="ctrl_lint_parse_")
    try:
        ep = os.path.join(tmp, "_eval.py")
        with open(ep, "w", encoding="utf-8", newline="\n") as _f:
            _f.write(code)
        _env = dict(os.environ)
        _env["PYTHONIOENCODING"] = "utf-8"      # 判据 35nn：子进程必须 UTF-8
        _env["PYTHONUTF8"] = "1"
        r = subprocess.run([sys.executable, ep], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=_env)
        out = (r.stdout or "") + (r.stderr or "")
        good = (r.returncode == 0 and "PER_OK True True True True True" in out)
        print("  %s rc=%d ｜ parse_error_rows 归一／行号／不误抽 ＋ 解析错误⇒硬错 ＋ 警告不误判"
              % ("✅" if good else "🔴", r.returncode))
        if not good:
            for _l in out.strip().split("\n")[-6:]:
                print("     %s" % _l[:104])
            return 1
        return rc_e
    finally:
        import shutil
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except PermissionError:
            pass   # 运行时审计钩子保护 Temp ⇒ 清理失败不判对照失败（判据 35xo）


r1 = _scenario("场景 1／5：报告加 Errors 段 ⇒ 判红『lint 报出硬错』（rc 0→1）",
               ANCHOR_ERR, INJ_ERR, ["lint 报出硬错"])
r2 = _scenario("场景 2／5：报告改 0 计数 ⇒ 判红『lint 统计异常』（rc 0→1）",
               ANCHOR_ZERO, INJ_ZERO, ["lint 统计异常"])
r3 = _scenario_inflight()
r4 = _scenario_owners()
r5 = _scenario_parse_error()

print()
if r1 == 0 and r2 == 0 and r3 == 0 and r4 == 0 and r5 == 0:
    print("✅ 五场景对照全部成立（1／5 硬错判据 ＋ 2／5 统计健全性 ＋ 3／5 在途窗口双向"
          " ＋ 4／5 📌 归属注入 ＋ 5／5 解析错误⇒硬错）")
    sys.exit(0)
print("🔴 五场景对照未全过：场景1=%d 场景2=%d 场景3=%d 场景4=%d 场景5=%d（0＝成立）"
      % (r1, r2, r3, r4, r5))
sys.exit(1)
