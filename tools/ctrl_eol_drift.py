#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/ctrl_eol_drift.py —— **阳性对照**：`tools/check_eol_drift.py`

## 对照什么（两层）

**层 1 · 纯函数差分（`judge()`）** —— 不碰磁盘、不碰 git，4 个用例：

| 用例 | HEAD（基线） | 工作区 | 期望 |
|---|---|---|---|
| A | 纯 LF | 全 CRLF | 判违规（LF→CRLF） |
| B | 纯 LF | 仍是纯 LF | 不判 |
| C | 纯 CRLF | 全 LF | 判违规（CRLF→LF） |
| D | 含 NUL 字节（二进制） | 随便 | 不判（行尾规则不适用） |

**层 2 · 端到端（真 git 仓库）** —— 临时目录 `git init` → 写一个纯 LF 文件并提交
→ 把同一文件改写成 CRLF（**这就是 2026-10-25 事故的最小复现**）→ 跑门禁
⇒ 须 `rc=1` 且命中 `行尾风格漂移`；再把文件改回 LF ⇒ 须 `rc=0`。
再补 `.gitattributes` 的 `*.rpy text eol=lf` ⇒ 同一漂移必须**降级为 WARN、rc=0**
（验「真噪声 vs 无害」这个分层判据本身）。

## 为什么不用 ctrl_gate_common 的沙箱

本门禁的判据**以 git HEAD 为基线**，而 `ctrl_gate_common` 的沙箱只镜像文本输入、
**没有 .git** ⇒ 门禁在沙箱里只能报 `FAIL ②不是 git 工作树`，测不出灵敏度。
故本对照自带一个**一次性临时 git 仓库**（`tempfile.mkdtemp`，跑完删除），
⛔ 不触碰真实工程、⛔ 不改任何仓库内文件。判据 35ft（对照须真能判别）优先于形式统一。

⛔ 只读真实工程；沙箱与临时仓库全部在系统临时目录内。
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GATE = os.path.join(HERE, "check_eol_drift.py")

# 🔴 35up：本项目 `check_encoding_guard.py` 强制要求——spawn python 子进程必须显式传
# UTF-8 环境，否则子进程 stdout 落 GBK，中文输出变乱码/抛 UnicodeEncodeError。
UTF8_ENV = dict(os.environ)
UTF8_ENV["PYTHONIOENCODING"] = "utf-8"
UTF8_ENV["PYTHONUTF8"] = "1"

sys.path.insert(0, HERE)
import check_eol_drift as gate_mod  # noqa: E402
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

fails = []


def check(cond, label, detail=""):
    if cond:
        print("  ✅ %s" % label)
    else:
        print("  ❌ %s%s" % (label, ("：" + detail) if detail else ""))
        fails.append(label)


def layer1():
    print("[层 1] judge() 纯函数差分")
    lf = b"a = 1\nb = 2\nc = 3\n"
    crlf = lf.replace(b"\n", b"\r\n")
    check(gate_mod.judge(crlf, lf) is not None, "A LF→CRLF 判违规")
    check(gate_mod.judge(lf, lf) is None, "B LF→LF 不判")
    check(gate_mod.judge(lf, crlf) is not None, "C CRLF→LF 判违规")
    binw = b"\x00\x01\r\n\x02"
    check(gate_mod.judge(binw, binw) is None, "D 二进制不判")
    # 混合：基线 LF、工作区只把 1 行改 CRLF 也要抓
    one = b"a = 1\r\nb = 2\nc = 3\n"
    check(gate_mod.judge(one, lf) is not None, "E 只 1 行 CRLF 也判（漏 1 行同样失真）")


def _git(cwd, *args):
    return subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True)


def layer2():
    print("[层 2] 临时 git 仓库端到端")
    tmp = tempfile.mkdtemp(prefix="_eoldrift_")
    try:
        _git(tmp, "init", "-q")
        _git(tmp, "config", "user.email", "ctrl@local")
        _git(tmp, "config", "user.name", "ctrl")
        _git(tmp, "config", "core.autocrlf", "false")
        p = os.path.join(tmp, "sample.rpy")
        lf = b"label a:\n    pass\nlabel b:\n    pass\n"
        io.open(p, "wb").write(lf)
        _git(tmp, "add", "sample.rpy")
        _git(tmp, "commit", "-q", "-m", "base")
        # 改回 LF：应 PASS
        r0 = subprocess.run([sys.executable, GATE, tmp], capture_output=True, env=UTF8_ENV)
        out0 = (r0.stdout or b"").decode("utf-8", "replace")
        check(r0.returncode == 0, "端到端 · 未漂移时 rc=0", out0.strip().splitlines()[-1:] and out0.strip().splitlines()[-1])
        # 事故复现：整文件 LF→CRLF
        io.open(p, "wb").write(lf.replace(b"\n", b"\r\n"))
        r1 = subprocess.run([sys.executable, GATE, tmp], capture_output=True, env=UTF8_ENV)
        out1 = (r1.stdout or b"").decode("utf-8", "replace")
        check(r1.returncode == 1, "端到端 · 整文件漂移时 rc=1", "rc=%d" % r1.returncode)
        check("行尾风格漂移" in out1, "端到端 · 输出点名违规", out1.strip()[:120])
        check("sample.rpy" in out1, "端到端 · 报出文件名")
        # 层 2b：命中 .gitattributes 归一后 ⇒ 降级为 WARN、rc 归 0（真机 `docs/00_**`／`tools/*.py` 即此类）
        io.open(os.path.join(tmp, ".gitattributes"), "w", encoding="utf-8",
                newline="").write("*.rpy text eol=lf\n")
        r2 = subprocess.run([sys.executable, GATE, tmp], capture_output=True, env=UTF8_ENV)
        out2 = (r2.stdout or b"").decode("utf-8", "replace")
        check(r2.returncode == 0, "端到端 · 有 text eol=lf 归一时 rc=0（不计真噪声）",
              "rc=%d" % r2.returncode)
        check("WARN" in out2 and "归一" in out2, "端到端 · 归一文件报 WARN 而非 FAIL",
              out2.strip()[:120])
    finally:
        cleanup_safe(tmp)
def layer3():
    """层 3 · `--fix-eol` 动作出口（2026-10-29 判据 35ug·补：报数必须给动作）。"""
    print("[层 3] --fix-eol 动作出口（临时 git 仓库）")
    tmp = tempfile.mkdtemp(prefix="_eolfix_")
    try:
        _git(tmp, "init", "-q")
        _git(tmp, "config", "user.email", "ctrl@local")
        _git(tmp, "config", "user.name", "ctrl")
        _git(tmp, "config", "core.autocrlf", "false")
        p = os.path.join(tmp, "sample.rpy")
        lf = b"label a:\n    pass\nlabel b:\n    pass\n"
        io.open(p, "wb").write(lf)
        _git(tmp, "add", "sample.rpy")
        _git(tmp, "commit", "-q", "-m", "base")
        # ① 先造漂移 ⇒ 归一后必须 PASS 且内容逐字节等于 HEAD 版
        io.open(p, "wb").write(lf.replace(b"\n", b"\r\n"))
        r = subprocess.run([sys.executable, GATE, "--root", tmp, "--fix-eol", "sample.rpy"],
                           capture_output=True, env=UTF8_ENV)
        out = (r.stdout or b"").decode("utf-8", "replace")
        check(r.returncode == 0, "A 漂移文件 --fix-eol ⇒ rc=0", "rc=%d ｜ %s" % (r.returncode, out.strip()[:100]))
        check(io.open(p, "rb").read() == lf, "B 改完逐字节等于 HEAD 版（内容未被动过）")
        check(os.path.exists(p + ".bak_eolfix"), "C 原件留有 .bak_eolfix 备份")
        r2 = subprocess.run([sys.executable, GATE, tmp], capture_output=True, env=UTF8_ENV)
        check(r2.returncode == 0, "D 修完整树复判 rc=0（动作与判据闭环）")
        # ② 已干净时再跑：幂等、且不动文件（不重复写）
        before = os.stat(p).st_mtime_ns
        r3 = subprocess.run([sys.executable, GATE, "--root", tmp, "--fix-eol", "sample.rpy"],
                            capture_output=True, env=UTF8_ENV)
        out3 = (r3.stdout or b"").decode("utf-8", "replace")
        check(r3.returncode == 0 and "无需改" in out3, "E 已归一 ⇒ 幂等 rc=0（无需改）", out3.strip()[:100])
        check(os.stat(p).st_mtime_ns == before, "F 幂等时不重写文件（mtime 不变）")
        # ③ 反向：文件不存在 ⇒ rc=1 并点名；HEAD 没基线（新文件）⇒ rc=1 且明说不敢动
        r4 = subprocess.run([sys.executable, GATE, "--root", tmp, "--fix-eol", "nope.rpy"],
                            capture_output=True, env=UTF8_ENV)
        out4 = (r4.stdout or b"").decode("utf-8", "replace")
        check(r4.returncode == 1 and "文件不存在" in out4, "G 不存在 ⇒ rc=1 且点名", out4.strip()[:100])
        io.open(os.path.join(tmp, "new.rpy"), "wb").write(b"x = 1\r\n")
        r5 = subprocess.run([sys.executable, GATE, "--root", tmp, "--fix-eol", "new.rpy"],
                            capture_output=True, env=UTF8_ENV)
        out5 = (r5.stdout or b"").decode("utf-8", "replace")
        check(r5.returncode == 1 and "HEAD 里没有" in out5, "H 新文件无基线 ⇒ rc=1 不敢动", out5.strip()[:100])
        # ④ 反向：不带文件路径 ⇒ 用法错 rc=2（⛔ 别静默当成扫描根）
        r6 = subprocess.run([sys.executable, GATE, "--fix-eol"], capture_output=True, env=UTF8_ENV)
        check(r6.returncode == 2, "I 缺路径 ⇒ rc=2（不误判为扫描根）", "rc=%d" % r6.returncode)
        # ⑤ 窗口机制 --fix-stale（判据 35ug·补2，2026-10-29 主人 m01942 ③）
        #    🔴 重点是「不许碰在途件」——这条只有真跑起来才测得出来
        lf2 = b"label c:\n    pass\n"
        crlf2 = lf2.replace(b"\n", b"\r\n")
        q = os.path.join(tmp, "stale.rpy")
        io.open(q, "wb").write(lf2)
        _git(tmp, "add", "stale.rpy")
        _git(tmp, "commit", "-q", "-m", "stale-base")
        io.open(q, "wb").write(crlf2)
        old = time.time() - 2 * 86400.0
        os.utime(q, (old, old))
        r7 = subprocess.run([sys.executable, GATE, "--root", tmp, "--fix-stale", "6"],
                            capture_output=True, env=UTF8_ENV)
        out7 = (r7.stdout or b"").decode("utf-8", "replace")
        check(r7.returncode == 0 and "待修" in out7 and "干跑" in out7,
              "J --fix-stale 干跑只报待修、rc=0", out7.strip()[:110])
        check(io.open(q, "rb").read() == crlf2, "K 干跑一个文件都没改（⛔ 预览不许写盘）")
        r8 = subprocess.run([sys.executable, GATE, "--root", tmp, "--fix-stale", "6", "--apply"],
                            capture_output=True, env=UTF8_ENV)
        out8 = (r8.stdout or b"").decode("utf-8", "replace")
        check(r8.returncode == 0 and io.open(q, "rb").read() == lf2,
              "L --apply 修掉老化件且内容归一为 HEAD 风格", out8.strip()[:110])
        # 在途件：刚写过（mtime=现在）⇒ 必须被跳过、文件逐字节不动
        f = os.path.join(tmp, "fresh.rpy")
        io.open(f, "wb").write(lf2)
        _git(tmp, "add", "fresh.rpy")
        _git(tmp, "commit", "-q", "-m", "fresh-base")
        io.open(f, "wb").write(crlf2)
        r9 = subprocess.run([sys.executable, GATE, "--root", tmp, "--fix-stale", "6", "--apply"],
                            capture_output=True, env=UTF8_ENV)
        out9 = (r9.stdout or b"").decode("utf-8", "replace")
        check("在途跳过" in out9 and "fresh.rpy" in out9,
              "M 在途件被点名跳过（⛔ 不碰别会话正在写的文件）", out9.strip()[:110])
        check(io.open(f, "rb").read() == crlf2, "N 在途件一个字节都没动")
        r10 = subprocess.run([sys.executable, GATE, "--root", tmp, "--fix-stale"],
                             capture_output=True, env=UTF8_ENV)
        check(r10.returncode == 2, "O 缺小时数 ⇒ rc=2（⛔ 别静默当成回车跑）",
              "rc=%d" % r10.returncode)
        # 纯函数层：窗口分档与「0 ＝ 不拦」都要钉住
        fake = [("x.rpy", "漂移")]
        try:
            os.utime(os.path.join(tmp, "fresh.rpy"), (time.time(), time.time()))
        except OSError:
            pass
        fixable, inflight, unknown = gate_mod.stale_plan(tmp, [("fresh.rpy", "漂移")], 6.0)
        check(not fixable and len(inflight) == 1, "P stale_plan：新件 ⇒ 归在途（不修）")
        fixable2, inflight2, _u2 = gate_mod.stale_plan(tmp, [("fresh.rpy", "漂移")], 0.0)
        check(len(fixable2) == 1 and not inflight2, "Q stale_plan：hours=0 ⇒ 明说全修，不再拦在途")
        fixable3, _i3, unknown3 = gate_mod.stale_plan(tmp, [("nope_absent.rpy", "漂移")], 6.0)
        check(not fixable3 and len(unknown3) == 1, "R stale_plan：取不到 mtime ⇒ unknown（⛔ 不猜）")
    finally:
        cleanup_safe(tmp)


if __name__ == "__main__":
    print("=" * 68)
    print("ctrl_eol_drift.py ｜ 阳性对照：check_eol_drift.py（判据 35ug）")
    print("=" * 68)
    layer1()
    layer2()
    layer3()
    print("-" * 68)
    if fails:
        print("❌ 对照未通过：%d 项（%s）" % (len(fails), "；".join(fails)))
        sys.exit(1)
    print("✅ 对照通过（层 1 五项 ＋ 层 2 六项 ＋ 层 3 十八项｜含 --fix-stale 窗口九例）")
    print("   真工程只读复核：python tools/check_eol_drift.py")
    sys.exit(0)
