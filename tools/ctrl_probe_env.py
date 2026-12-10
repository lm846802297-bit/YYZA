# -*- coding: utf-8 -*-
"""tools/ctrl_probe_env.py —— `check_probe_env.py` 的阳性对照（2026-10-30）。

## 对照手法（⛔ 不碰真实工程文件）

被测器支持 `YYZA_ROOT` ⇒ 在 OS 临时目录造最小假工程（只有 `tools/x.py`），
往里面**注入**各种写法，断言各自的判定。判据 35je。

## 六枪（一枪一条 · 判据 35ek）

| 枪 | 注入内容 | 期望 |
| --- | --- | --- |
| ① | `env["RENPY_SKIP_SPLASHSCREEN"] = "0"`（**本轮真 bug 的原样复现**） | **rc=1**，且点名该行 |
| ② | `env["RENPY_SKIP_SPLASHSCREEN"] = "false"` | rc=1 |
| ③ | `env["RENPY_SKIP_SPLASHSCREEN"] = ""` | rc=1（空串也算假值） |
| ④ | `env["RENPY_SKIP_MAIN_MENU"] = "1"`（正确用法） | **rc=0** |
| ⑤ | `env["RENPY_PATH_TO_SAVES"] = p`（非 SKIP 族，不该管） | **rc=0** |
| ⑥ | 变量名只出现在**注释**里 | **rc=0**（⛔ 文本匹配会误报，本器走 AST 不报） |

①～③ 是阳性（必须红），④～⑥ 是阴性（必须绿）。
⑥ 尤其关键：`RENPY_SKIP_SPLASHSCREEN` 这个词在判据说明的注释里出现几十次，
若器改回 grep 文本，⑥ 会立刻变红 —— 它就是防「实现退化」的那道闸。

## 退出码
0 ＝ 六枪全部成立；1 ＝ 有枪不成立；3 ＝ ENV
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(HERE, "check_probe_env.py")
NL = chr(10)

CASES = [
    ("①", "RENPY_SKIP_SPLASHSCREEN 写成 \"0\"（本轮真 bug 原样）",
     'env["RENPY_SKIP_SPLASHSCREEN"] = "0"', 1, True),
    ("②", "RENPY_SKIP_SPLASHSCREEN 写成 \"false\"",
     'env["RENPY_SKIP_SPLASHSCREEN"] = "false"', 1, True),
    ("③", "RENPY_SKIP_SPLASHSCREEN 写成 \"\"",
     'env["RENPY_SKIP_SPLASHSCREEN"] = ""', 1, True),
    ("④", "RENPY_SKIP_MAIN_MENU 写成 \"1\"（正确）",
     'env["RENPY_SKIP_MAIN_MENU"] = "1"', 0, False),
    ("⑤", "RENPY_PATH_TO_SAVES（非 SKIP 族，不该管）",
     'env["RENPY_PATH_TO_SAVES"] = "/tmp/saves"', 0, False),
    ("⑥", "变量名只在注释里（实现退化成 grep 就会误报）",
     '# 注意：不能设 env["RENPY_SKIP_SPLASHSCREEN"] = "0"', 0, False),
]


def build(tmp):
    d = os.path.join(tmp, "tools")
    os.makedirs(d, exist_ok=True)
    os.makedirs(os.path.join(tmp, "tests"), exist_ok=True)
    return d


def write_case(d, body):
    p = os.path.join(d, "probe_under_test.py")
    with io.open(p, "w", encoding="utf-8", newline=NL) as f:
        f.write("import os" + NL + NL)
        f.write("env = dict(os.environ)" + NL)
        f.write(body + NL)
    return p


def run(root):
    env = dict(os.environ)
    env["YYZA_ROOT"] = root
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, GATE], capture_output=True, env=env, timeout=120)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def main():
    tmp = tempfile.mkdtemp(prefix="pe_ctrl_")
    try:
        d = build(tmp)
        print("沙箱：%s" % tmp)
        fails = 0
        for no, label, body, want_rc, want_named in CASES:
            # ⚠️ 不加缩进：注入的是**模块级**语句（`env[...] = ...` / 注释行）。
            #   原写成 "    " + body 会让非注释行变成 IndentationError，
            #   器会因 SyntaxError 静默跳过该文件 ⇒ 阳性枪全部假绿。
            write_case(d, body)
            rc, out = run(tmp)
            named = "RENPY_SKIP_SPLASHSCREEN" in out and "probe_under_test.py" in out
            ok = (rc == want_rc) and (named == want_named)
            print("  %s %-46s rc=%d（期望 %d）｜点名=%s %s"
                  % (no, label[:46], rc, want_rc, named, "✅" if ok else "❌"))
            if not ok:
                fails += 1
                print("     " + NL.join(out.splitlines()[-6:]))
        print(NL + "-" * 70)
        if fails:
            print("❌ %d 枪不成立" % fails)
            return 1
        print("✅ 六枪全部成立（3 阳性必红 / 3 阴性必绿，含注释误报守卫）")
        return 0
    finally:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
