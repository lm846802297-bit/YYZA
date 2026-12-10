#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：关键 CSV 台账门禁 `check_csv_eol_uniform.py`（判据 35dh④／35rd）。

## 🔴 为什么这份对照**不能**走 `run_control` 的 `injections`
`ctrl_gate_common` 的注入实现会调 `_eol_fix(new, eol)` —— 把注入文本里的**裸 LF 全部
转成该文件的 eol**。这对绝大多数判据是对的（否则多行锚在 CRLF 文件上必然 0 命中），
但对**「行尾统一」这类判据是致命的**：
    注入的缺陷恰恰是「混入裸 LF」⇒ 被 `_eol_fix` 自动修好 ⇒ 门禁看不到缺陷 ⇒ 对照假绿。
    （本件首版实测：基线绿、注入后仍绿，打印「❌ 命中「行尾不统一」」却 rc=0 —— 自相矛盾，
      正是这个假绿暴露出来的。）

⇒ 本对照改为**自建沙箱 ＋ 按字节写样本**（`open(p,"wb")`），完全绕开 `_eol_fix`。
   这是唯一能忠实构造「裸 LF」缺陷的写法。

## 三层断言
  ① 基线 `ok`（纯 CRLF ＋ 等长 ＋ 引号内逗号）⇒ rc=0 ＋「全部通过」
     ⭐ 引号内逗号必须**绿**：这是本判据最容易过宽的形态（⛔ 见逗号就报红）。
  ② `bad_eol`（混 1 处裸 LF）⇒ rc=1 ＋「行尾不统一」
  ③ `bad_col`（内嵌未转义逗号 ⇒ 该行 7 列）⇒ rc=1 ＋「列数」

## 沙箱
`tempfile.mkdtemp()`（OS 临时目录，判据 35je）＋ `atexit` 必删；⛔ 不碰真实工程。
门禁副本的 `TARGETS` 改指沙箱样本、`MIN_LINES` 降为 2（样本只有 3 行）。
"""
import atexit
import os
import re
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe  # 判据 35tw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GATE = "check_csv_eol_uniform.py"

# ── 样本（全部按字节写，⛔ 不经 _eol_fix）──
OK = (b"\xe6\x89\xb9\xe6\xac\xa1,\xe6\x96\x87\xe4\xbb\xb6\xe5\x90\x8d,\xe5\xa4\x87\xe6\xb3\xa8\r\n"
      b"a.jpg,x.png,\"ROI 1,2,3,4\"\r\n"
      b"b.jpg,y.png,ok\r\n")
BAD_EOL = (b"\xe6\x89\xb9\xe6\xac\xa1,\xe6\x96\x87\xe4\xbb\xb6\xe5\x90\x8d,\xe5\xa4\x87\xe6\xb3\xa8\r\n"
           b"a.jpg,x.png,\"ROI 1,2,3,4\"\n"          # ← 裸 LF
           b"b.jpg,y.png,ok\r\n")
BAD_COL = (b"\xe6\x89\xb9\xe6\xac\xa1,\xe6\x96\x87\xe4\xbb\xb6\xe5\x90\x8d,\xe5\xa4\x87\xe6\xb3\xa8\r\n"
           b"a.jpg,x.png,ROI 1,2,3,4\r\n"            # ← 未转义逗号 ⇒ 7 列
           b"b.jpg,y.png,ok\r\n")

SAMPLE_REL = "tools/_ctrl_samples/csv_eol_sample.csv"


def _build(sb):
    """建沙箱：拷门禁 ＋ 改 TARGETS/MIN_LINES ＋ 按字节放样本。"""
    os.makedirs(os.path.join(sb, "tools", "_ctrl_samples"), exist_ok=True)
    src = open(os.path.join(HERE, GATE), encoding="utf-8").read()

    # 🔴 2026-10-25 修复（判据 35ta 同族：锚点写死 ⇒ 上游扩枚举即静默失效）：
    #   旧版用**整块字面量**匹配 `TARGETS = (\n    "…",\n)` ⇒ 门禁一加第 2 份 CSV
    #   （`spr_png_映射表.csv` 于 2026-10-24 加入）当场 0 命中、对照失效。
    #   现改为**结构化替换整块**：只认「TARGETS = ( … )」这对括号，内容写什么都行。
    #   ⛔ 不写死条目数、不写死文件名 ⇒ 上游再扩也不漂。
    new_targets, n = re.subn(
        r"^TARGETS\s*=\s*\([^)]*\)",
        'TARGETS = (\n    "%s",\n)' % SAMPLE_REL,
        src, count=1, flags=re.M)
    if n != 1:
        print("🔴 patch 锚点未命中：TARGETS 定义不是 `TARGETS = (...)` 形态（须同步本对照）")
        return False
    src = new_targets

    # MIN_LINES 同理：只认「MIN_LINES = <数字>」，⛔ 不写死 100（门禁可能调大调小）
    src, n2 = re.subn(r"^MIN_LINES\s*=\s*\d+", "MIN_LINES = 2", src, count=1, flags=re.M)
    if n2 != 1:
        print("🔴 patch 锚点未命中：MIN_LINES 定义变了（须同步本对照）")
        return False

    # ROOT 指向沙箱
    # ⚠️ 用 lambda 作替换值：Windows 路径含 `\U`（如 `C:\Users\…`），
    #    re.subn 的字符串替换串会把 `\U` 当转义解析 ⇒ `bad escape \U`（本轮实测踩到）。
    src, n3 = re.subn(
        r'^ROOT\s*=\s*os\.path\.dirname\(os\.path\.dirname\(os\.path\.abspath\(__file__\)\)\)',
        lambda m: 'ROOT = r"%s"' % sb, src, count=1, flags=re.M)
    if n3 != 1:
        print("🔴 patch 锚点未命中：ROOT 推导式变了（须同步本对照）")
        return False

    open(os.path.join(sb, "tools", GATE), "w", encoding="utf-8", newline="").write(src)
    return True


def _put(sb, data):
    p = os.path.join(sb, SAMPLE_REL.replace("/", os.sep))
    with open(p, "wb") as f:      # 🔴 按字节写，⛔ 不经 _eol_fix
        f.write(data)
    return p


def _run(sb):
    # 🔴 判据 35hk / 编码门禁核 D：spawn python 子进程必须给它 UTF-8 环境，
    #    ⛔ 否则子进程 stdout 落 GBK，它一 print ✅/❌ 就 UnicodeEncodeError ⇒ 假红。
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, os.path.join(sb, "tools", GATE)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120, env=env)
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def main():
    sb = tempfile.mkdtemp(prefix="ctrl_csveol_")
    atexit.register(lambda: cleanup_safe(sb))
    ok_all = True

    if not _build(sb):
        return 1

    cases = [
        ("① 基线 ok（CRLF＋等长＋引号内逗号）", OK, 0, ("全部通过",), True),
        ("② 注入裸 LF", BAD_EOL, 1, ("行尾不统一",), False),
        ("③ 注入内嵌未转义逗号", BAD_COL, 1, ("列数",), False),
    ]
    print("=" * 88)
    print("阳性对照（自建沙箱·按字节写样本）：%s" % GATE)
    print("=" * 88)
    for name, data, want_rc, wants, must_green in cases:
        _put(sb, data)
        out, rc = _run(sb)
        hit = all(w in out for w in wants)
        good = (rc == want_rc) and hit
        if not good:
            ok_all = False
        mark = "✅" if good else "❌"
        print("%s %s" % (mark, name))
        print("    rc=%d（期望 %d）｜命中 %s ｜%s"
              % (rc, want_rc, "✅" if hit else "❌",
                 "须绿" if must_green else "须红"))
        if not good:
            for l in out.strip().splitlines()[:6]:
                print("      | %s" % l[:110])

    print("-" * 88)
    print("对照%s（3 例：基线绿／裸LF红／列数红）" % ("成立" if ok_all else "不成立"))
    print("CTRL-FINAL csv_eol ok=%s" % ok_all)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
