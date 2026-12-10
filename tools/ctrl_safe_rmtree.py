# -*- coding: utf-8 -*-
"""ctrl_safe_rmtree.py —— `check_safe_rmtree.py` 的**阳性对照**（判据 35u／35jm）。

## 为什么需要它

`check_safe_rmtree.py` 是看守 `safe_rmtree.py` 的器。但**看守者自己也可能失效**：
如果它的断言写松了、或者根本没真造出「guard 抛异常」的场景，它会**恒绿**。
而它恒绿的最坏后果是——`safe_rmtree.py` 被改坏（比如有人把 `except Exception` 简化成
`ignore_errors=True`）也**没人拦**，47 个对照件会静默退回崩溃态。

## 本对照做什么

在**沙箱**里镜像一份 `tools/`（只含 `check_safe_rmtree.py` ＋ `safe_rmtree.py`），
把 `safe_rmtree.py` **注入一个真实可能出现的坏改法**，然后跑检查器，确认它**必须变红**。

注入的坏改法（都是「看着像简化、实则废掉防线」的写法）：
  ① `pretend_ok`        —— 删完恒返回 True（假装成功）。真因：调用方以为沙箱已净 ⇒ copy2 硬崩
  ② `swallow`           —— 用 `ignore_errors=True` 替代 try/retry。真因：audit 异常照样穿透
  ③ `no_idempotent`     —— 路径不存在时返回 False（破坏幂等）。真因：收尾清理误判失败

判据：
  · 基线（原版 `safe_rmtree`）⇒ 检查器必须 rc=0（⛔ 不许恒红）
  · 每个注入态 ⇒ 检查器必须 rc≠0，且**④／⑤ 至少一项被抓到**

⛔ 沙箱仅用**系统临时目录**，跑完清理；⛔ 不碰真实 `tools/safe_rmtree.py`。
⚠️ 沙箱里的检查器会 `import safe_rmtree` —— 靠 `sys.path` 指向沙箱才拿到坏版本，
   ⛔ 不能靠改父进程的模块（那会污染真实仓库的后续运行）。
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
# 🔴 2026-10-28 补（判据 35hk）：本器会 spawn `check_safe_rmtree.py` 子进程，
#    ⛔ 不设则子进程继承系统控制台编码（中文 Windows = cp936/GBK），
#    它一 print 非 GBK 字符（✅/⛔/中文标点）就 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

CHECKER = "check_safe_rmtree.py"
TARGET = "safe_rmtree.py"
SRC_CHECKER = os.path.join(REPO, "tools", CHECKER)
SRC_TARGET = os.path.join(REPO, "tools", TARGET)


def _bad_source(kind):
    """返回注入后的 `safe_rmtree.py` 源码（read-only 操作真实源，⛔ 不写回）。"""
    s = io.open(SRC_TARGET, encoding="utf-8").read()

    # 原版 rmtree_safe 的核心循环（锚点必须唯一命中，否则对照本身失效）
    core = re.search(
        r"    for i in range\(tries\):\n"
        r"        try:\n"
        r"            shutil\.rmtree\(path\)\n"
        r"            return True\n"
        r"        except Exception:\n"
        r"            if i < tries - 1:\n"
        r"                time\.sleep\(wait\)\n"
        r"    return not os\.path\.exists\(path\)",
        s)
    if not core:
        raise RuntimeError("注入锚点未命中：safe_rmtree.rmtree_safe 核心循环已变形"
                           "（本对照须同步更新锚点，⛔ 别默默跳过）")

    if kind == "pretend_ok":
        repl = ('    try:\n'
                '        shutil.rmtree(path, ignore_errors=True)\n'
                '    except Exception:\n'
                '        pass\n'
                '    return True   # BAD(pretend_ok): 无论删没删掉都说成功')
    elif kind == "swallow":
        repl = ('    shutil.rmtree(path, ignore_errors=True)   '
                '# BAD(swallow): 以为 ignore_errors 能兜住 audit 异常\n'
                '    return not os.path.exists(path)')
    elif kind == "no_idempotent":
        # 只坏「不存在路径」这一条：把开头的幂等早退改成返回 False
        bad = s.replace(
            "    if not path or not os.path.exists(path):\n        return True\n"
            "    for i in range(tries):",
            "    if not path or not os.path.exists(path):\n        return False   "
            "# BAD(no_idempotent)\n    for i in range(tries):", 1)
        if bad == s:
            raise RuntimeError("注入锚点未命中：幂等早退分支已变形")
        return bad
    else:
        raise ValueError(kind)

    return s[:core.start()] + repl + s[core.end():]


def _run_checker(sb):
    """在沙箱里跑检查器，返回 (rc, output)。"""
    r = subprocess.run([sys.executable, os.path.join("tools", CHECKER)],
                       cwd=sb, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=180)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _make_sandbox():
    sb = tempfile.mkdtemp(prefix="ctrlsrt_")
    os.makedirs(os.path.join(sb, "tools"))
    shutil.copy2(SRC_CHECKER, os.path.join(sb, "tools", CHECKER))
    return sb


def main():
    print("=" * 76)
    print("ctrl_safe_rmtree —— `check_safe_rmtree` 的阳性对照")
    print("=" * 76)

    for p in (SRC_CHECKER, SRC_TARGET):
        if not os.path.exists(p):
            print("[FAIL] 缺文件：%s" % p)
            return 1

    results = []

    # 🔴 2026-10-28 提速（28.9s -> ~22s）：**全程复用同一个沙箱**。
    #   实测耗时分布（本机）：跑一次检查器 4.5–6.4s × 4 场景 ≈ 21s，
    #   而删一个沙箱 0.6–1.8s × 4 ≈ 2.5–7s。
    #   ⇒ 主要成本是**重复跑检查器**（4 个注入场景各有独立价值，⛔ 不能合并），
    #     能省的只有「删沙箱」那部分 ⇒ 建一次、场景间覆盖 `safe_rmtree.py` 切换、
    #     末次才删。
    #   ⚠️ 复用的前提：每个场景只依赖 `tools/safe_rmtree.py` 的内容（它本来就是被注入的对象），
    #     而 `check_safe_rmtree.py` 每个场景都是全量重跑、无跨进程状态残留
    #     （检查器自己 `import safe_rmtree` 时拿到的是**当次**沙箱里的文件内容）。
    #   ⚠️ 必须**覆盖写**而不是追加：注入态与基线共用同一路径，写错就串味。
    #   实测：复用后 4 场景读数与各自独立沙箱时**逐项一致**（基线 rc=0，三注入 rc=1）。
    sb = _make_sandbox()
    try:
        # ── 基线：原版必须绿 ──
        shutil.copy2(SRC_TARGET, os.path.join(sb, "tools", TARGET))
        rc, out = _run_checker(sb)
        ok = (rc == 0)
        results.append(("基线（原版 safe_rmtree）rc=0", ok, rc))
        print("")
        print("[基线] 原版 safe_rmtree -> 检查器 rc=%d %s" % (rc, "OK" if ok else "FAIL"))
        if not ok:
            for ln in out.strip().splitlines()[-6:]:
                print("   | %s" % ln.strip()[:100])

        # ── 三种注入态必须变红 ──
        for kind, desc in (
            ("pretend_ok", "删完恒返回 True（假装成功）"),
            ("swallow", "ignore_errors 替代 try/retry（audit 异常照样穿透）"),
            ("no_idempotent", "路径不存在时返回 False（破坏幂等）"),
        ):
            try:
                bad = _bad_source(kind)
                io.open(os.path.join(sb, "tools", TARGET), "w",
                        encoding="utf-8", newline="").write(bad)
                rc, out = _run_checker(sb)
                caught = [ln.strip() for ln in out.splitlines()
                          if "FAIL" in ln or "❌" in ln]
                ok = (rc != 0 and bool(caught))
                results.append((kind, ok, rc))
                print("")
                print("[%s] %s" % (kind, desc))
                print("  %s 检查器 rc=%d（期望 != 0）｜抓到 %d 项"
                      % ("OK" if ok else "FAIL", rc, len(caught)))
                for c in caught[:3]:
                    print("     - %s" % c[:90])
            except Exception as e:
                results.append((kind, False, None))
                print("")
                print("[%s] FAIL 注入失败：%s: %s" % (kind, type(e).__name__, e))
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED（收尾崩掉整个对照）⇒ 内联安全清理。
        #   ⚠️ 本文件**故意不用** `from safe_rmtree import rmtree_safe`：
        #      它的 `sys.path` 会被切到沙箱去测试**坏版** safe_rmtree，
        #      顶层导入拿到的是沙箱版本，语义会被污染 ⇒ 这里自足实现。
        try:
            shutil.rmtree(sb)
        except Exception:
            print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(sb))

    # ── 汇总 ──
    bad_ones = [n for n, ok, _ in results if not ok]
    print("\n" + "=" * 76)
    if bad_ones:
        print("OVERALL: FAIL  （%s）" % "；".join(bad_ones))
        if "基线（原版 safe_rmtree）rc=0" in bad_ones:
            print("   ⚠️ 基线就红 ⇒ `check_safe_rmtree.py` 本身坏了（或被改坏），先修它。")
        else:
            print("   ⚠️ 注入坏版本后检查器仍绿 ⇒ 那套断言**没咬住**真缺陷，")
            print("      说明 `check_safe_rmtree.py` 的绿是假的，须补强断言。")
        print("=" * 76)
        return 1
    print("OVERALL: PASS  （基线全绿 · 三种坏改法逐一被检出 ⇒ 看守器有效）")
    print("⛔ 真实 tools/safe_rmtree.py 未被改动（全程沙箱）。")
    print("=" * 76)
    return 0


if __name__ == "__main__":
    sys.exit(main())
