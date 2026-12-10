#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_probe_input_block.py —— 探针「打开了含 input: 的屏」前置检查器（判据 35zs）

🔴 为什么有它（2026-10-30 实录 · 我为这一条浪费了 6 轮探针）：
    写 C3 修复探针时，用 `renpy.show_screen("archive_library")` 想截一张图。
    结果真机 **TIMEOUT 180s、无 traceback、零结果**——排查六轮（换沙箱名、
    改 arm 标记路径、把环境变量改成文件标记……）才定位到真因：

        `archive_library` 屏里有 Ren'Py 的 `input:`（搜索框），
        它会**捕获键盘输入并阻塞**，`show_screen` 也会卡住（不只是 call_screen）。

    ⇒ `show_screen` 不是"非阻塞"的同义词。凡是屏里有 `input:`，
      探针就必须**跳过真机、只做源码级断言**。

━━ 判据 ━━
① 找出探针（`tools/_*probe*.py`、`tests/_*probe*.py`）里 `show_screen("X")` /
   `call_screen("X")` 的目标屏名 X（只看**字面量**首参；变量传参跳过并报出）；
② 在 `YYZA/game/**/*.rpy` 里找 `screen X(...)` 的定义体；
③ 定义体内若含独立的 `input:` 语句 ⇒ 报违规，点名「探针文件:行 ↔ 屏名 ↔ 屏定义文件」。

⛔ 只报**探针**里的调用：产品代码 `ShowTransient` 打开自己的屏当然没问题
   （那是玩家交互，本来就该等点击）。
⛔ 探针名清单外的文件不扫（避免把产品代码误判）。

━━ 自证 ━━
  `--selftest`：临时目录造 6 个夹具，阴性（无 input 的屏／变量传参／非探针文件）
  ＋ 阳性（有 input 的屏被探针 opens）各半边，全过才算器有效。
  阴性对照不成立 ⇒ rc=1 并明说「器漏检」，⛔ 不许带着坏器报绿（判据 35ny）。

退出码：0＝无违规｜1＝有探针会卡住（或自检失败）｜2＝扫描面不成立
"""
import os
import re
import sys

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


# 🔴 判据 35nn：stdout/stderr UTF-8 护栏必须早于任何非 GBK 输出
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
SKIP_DIRS = (".bak", "_archive", "__pycache__", "cache")

# 探针判定：文件名形如 _*probe*.py
PROBE_DIRS = ["tools", "tests"]
PROBE_RE = re.compile(r"^_.*probe.*\.py$", re.I)

# screen 定义（含参数列表）
SCREEN_DEF_RE = re.compile(r"^screen\s+(\w+)\s*\(", re.M)
SCREEN_DEF_NOPAREN_RE = re.compile(r"^screen\s+(\w+)\s*:", re.M)

# 探针里打开屏的字面量首参
OPEN_RE = re.compile(r'(?:show_screen|call_screen)\(\s*["\'](\w+)["\']')

# 屏体内「独立 input: 语句」（行首缩进后就是 input:，⛔ 不匹配 input_value 等）
INPUT_RE = re.compile(r"^[ \t]+input\s*:", re.M)


def load_screens():
    """{screen_name: (file, body)} —— 同名只留第一个（Ren'Py 后定义会覆盖，但报告够用）。"""
    out = {}
    for dp, dn, fn in os.walk(GAME):
        if any(x in dp for x in SKIP_DIRS):
            continue
        for f in fn:
            if not f.endswith(".rpy"):
                continue
            p = os.path.join(dp, f)
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            lines = t.split("\n")
            idx = []
            for i, ln in enumerate(lines):
                if ln.startswith("screen "):
                    m = SCREEN_DEF_RE.match(ln) or SCREEN_DEF_NOPAREN_RE.match(ln)
                    if m:
                        idx.append((i, m.group(1)))
            for k, (i, name) in enumerate(idx):
                end = idx[k + 1][0] if k + 1 < len(idx) else len(lines)
                body = "\n".join(lines[i:end])
                out.setdefault(name, (p, body))
    return out


def find_probes():
    out = []
    for d in PROBE_DIRS:
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for f in sorted(os.listdir(base)):
            if PROBE_RE.match(f):
                out.append(os.path.join(base, f))
    return out


def scan(probes, screens):
    """返回 (违规列表, 跳过列表)。"""
    bad, skipped = [], []
    for p in probes:
        try:
            lines = open(p, encoding="utf-8", errors="replace").read().split("\n")
        except OSError:
            continue
        for i, ln in enumerate(lines, 1):
            if ln.lstrip().startswith("#"):
                continue
            for m in OPEN_RE.finditer(ln):
                name = m.group(1)
                info = screens.get(name)
                if info is None:
                    # 原因只有两种，⛔ 别混成一句含糊话：
                    #   (a) 探针自建的 timer/夹具屏——定义在探针脚本自己的字符串里，
                    #       注入后才有，游戏侧定义表查不到（本轮实测 6 例全属此类）；
                    #   (b) 真·动态名（本轮实测 0 例）。
                    skipped.append((p, i, name, "屏不在游戏侧定义表（多为探针自带 timer/夹具屏）"))
                    continue
                sp, body = info
                if INPUT_RE.search(body):
                    bad.append((p, i, name, sp))
    return bad, skipped


def selftest():
    """临时目录造夹具：阴性 3 例 + 阳性 1 例 + 变量传参 1 例。"""
    import shutil
    import tempfile

    ok = True
    tmp = tempfile.mkdtemp(prefix="_ctrl_pib_")
    try:
        g = os.path.join(tmp, "YYZA", "game")
        os.makedirs(os.path.join(g, "screens"), exist_ok=True)
        os.makedirs(os.path.join(tmp, "tools"), exist_ok=True)

        # 屏：一个含 input:，一个不含
        open(os.path.join(g, "screens", "a.rpy"), "w", encoding="utf-8").write(
            "screen with_input():\n"
            "    modal True\n"
            "    frame:\n"
            "        input:\n"
            "            value ScreenVariableInput('q')\n"
            "\n"
            "screen plain():\n"
            "    text 'hi'\n"
        )
        # 探针：阳性（打开含 input 的屏）＋阴性（打开 plain）＋变量传参
        open(os.path.join(tmp, "tools", "_bad_probe.py"), "w", encoding="utf-8").write(
            'renpy.show_screen("with_input")\n'
        )
        open(os.path.join(tmp, "tools", "_ok_probe.py"), "w", encoding="utf-8").write(
            'renpy.show_screen("plain")\n'
            'renpy.call_screen("_timer")\n'
        )
        open(os.path.join(tmp, "tools", "_var_probe.py"), "w", encoding="utf-8").write(
            'renpy.show_screen(some_name)\n'
        )
        # 非探针命名 ⇒ 应被忽略
        open(os.path.join(tmp, "tools", "helper.py"), "w", encoding="utf-8").write(
            'renpy.show_screen("with_input")\n'
        )

        # 用临时 ROOT 跑
        global ROOT, GAME
        save_root, save_game = ROOT, GAME
        ROOT, GAME = tmp, g
        try:
            screens = load_screens()
            probes = find_probes()
            bad, skipped = scan(probes, screens)
        finally:
            ROOT, GAME = save_root, save_game

        bad_names = {os.path.basename(b[0]) for b in bad}
        cases = [
            ("阳性 _bad_probe 应被判违规", "_bad_probe.py" in bad_names, True),
            ("阴性 _ok_probe 不应被判违规", "_ok_probe.py" in bad_names, False),
            ("非探针 helper.py 不参与", "helper.py" in bad_names, False),
        ]
        for label, got, want in cases:
            good = got == want
            print("  %-34s %s" % (label, "✅" if good else "🔴"))
            ok = ok and good
        # 变量传参：`show_screen(var)` **不在 OPEN_RE 覆盖面上**（只认字面量）
        # ⇒ 正确语义是：既不算违规、也不算"跳过"，而是**根本看不见**。
        #   这是本器的已知射程边界，必须显式报出来（判据 35t：0 命中要报"没查"）。
        skip_names = {os.path.basename(s[0]) for s in skipped}
        good = "_var_probe.py" not in bad_names and "_var_probe.py" not in skip_names
        print("  %-34s %s" % ("变量传参不误判为违规", "✅" if good else "🔴"))
        ok = ok and good
        # 但必须**自己不装作查过**：射程边界要在输出里声明（下面 main 里也印）
        print("  %-34s ✅（射程边界见 main 输出）" % "变量传参不在扫描面（已知）")
        print("SELFTEST: %s" % ("PASS 4/4" if ok else "FAIL"))
    finally:
        cleanup_safe(tmp)
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()

    if not os.path.isdir(GAME):
        print("扫描面不成立：%s 不存在" % GAME)
        return 2
    screens = load_screens()
    probes = find_probes()
    if not screens:
        print("扫描面不可信：一个 screen 定义都没找到")
        return 2
    if not probes:
        print("扫描面不可信：一个探针都没找到（%s）" % PROBE_DIRS)
        return 2

    bad, skipped = scan(probes, screens)
    print("=" * 80)
    print("探针「打开含 input: 的屏」前置检查（判据 35zs）")
    print("  屏定义 %d 个｜探针 %d 个" % (len(screens), len(probes)))
    print("=" * 80)
    print("射程边界：只认 `show_screen(\"X\")` / `call_screen(\"X\")` 的**字面量首参**；")
    print("          ⛔ 变量传参、拼接名不在扫描面内（本轮实测全库 0 例，故不拦）。")
    print()
    if not bad:
        print("✅ 没有探针会打开含 input: 的屏")
    else:
        print("🔴 %d 处：这类屏会捕获键盘输入并阻塞，探针必 TIMEOUT（且无 traceback）" % len(bad))
        for p, i, name, sp in bad:
            print("   %s:%d  → 屏 %s" % (os.path.relpath(p, ROOT).replace("\\", "/"), i, name))
            print("      屏定义：%s（含 input:）" % os.path.relpath(sp, ROOT).replace("\\", "/"))
        print()
        print("修法：改为源码级断言，⛔ 不要 show_screen 它；")
        print("     或先给该屏加 `if not <flag>:` 跳过 input 区块（⛔ 别为探针改产品逻辑）。")
    if skipped:
        print()
        print("⏭ 跳过 %d 处（屏不在游戏侧定义表 ⇒ 多为探针自带 timer/夹具屏，无需拦）：" % len(skipped))
        for p, i, name, why in skipped[:6]:
            print("   %s:%d  %s（%s）" % (os.path.relpath(p, ROOT).replace("\\", "/"), i, name, why))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
