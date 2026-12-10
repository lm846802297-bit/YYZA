#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_branch_common.py —— 分支门禁的**沙箱式阳性对照驱动器**（判据 35dh④／35ek）

⭐ 与既有 `tools/ctrl_branch_*.py`（改**真实** .rpy ＋ try/finally 复原）的分工：
   本驱动器**⛔ 不写任何真实游戏文件** —— 它把「门禁脚本 ＋ 它读取的最小 .rpy 集」
   复制到临时沙箱 `st_ctrl_<项目>_<hash>/<门禁名>/`（🔴 判据 35je：基目录在
   **OS 临时目录**下，⛔ 不在项目内——否则 safe-delete 批量守卫会在收尾
   rmtree 时把对照打死，详见 `ctrl_gate_common.sandbox_base()`），
   **只改副本**，在沙箱里跑门禁，
   断言「基线 rc=0 / 注入后 rc=1 / 预期 FAIL 标题全部出现」，然后删除沙箱。

用法（由各 `ctrl_branch_<名>.py` 调用）：
    run_control(GATE, FILES, INJECTIONS, EXPECT)

INJECTIONS 两种形态（可混用）：
    {"file": "x.rpy", "append": "label …\\n    \"…\"\\n"}      # 文件尾追加
    {"file": "x.rpy", "old": "原文", "new": "新文"}             # 定点替换（须唯一命中）

EXPECT ＝ FAIL 行里必须出现的**标题子串**（⛔ 不按行号判定，判据 35es②）。

退出码：0＝对照成立（注入被抓住且基线干净）｜1＝抓不到／基线不干净／沙箱自检失败
"""
import io
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import sandbox_base  # noqa: E402
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 🔴 判据 35je（2026-10-15）：沙箱必须在 OS 临时目录下（safe-delete 批量守卫白名单），
#    ⛔ 不在项目内 —— 项目内 rmtree 会被护栏按「本工具调用删除数 ≥50」拦成 SystemExit(1)。
SBASE = sandbox_base(ROOT)
PY = sys.executable


def _rd(p):
    return io.open(p, encoding="utf-8", newline="").read()


def _wr(p, s):
    io.open(p, "w", encoding="utf-8", newline="").write(s)


def _md5_file(p):
    """文件字节级 md5；不存在返回 None。用于证明「真实工程文件未被触碰」。"""
    import hashlib
    if not os.path.exists(p):
        return None
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def _md5_snapshot(rels):
    """对仓库内相对路径列表取 md5 快照（rel -> md5|None）。"""
    return {r: _md5_file(os.path.join(ROOT, r)) for r in rels}


def _md5_verify(snapshot, tag=""):
    """比对快照，返回变化列表；并打印证据。空列表＝真实文件零改动。"""
    changed = []
    for rel, before in snapshot.items():
        now = _md5_file(os.path.join(ROOT, rel))
        if now != before:
            changed.append((rel, before, now))
    if changed:
        print("\U0001f534 真实工程文件被改动（%s）—— 驱动器承诺「绝不写真实文件」被破坏：" % (tag or "对照"))
        for rel, b, a in changed:
            print("   %s  期望 md5=%s  实得 md5=%s" % (rel, b, a))
    else:
        print("\u2705 真实工程文件零改动（%d 个镜像输入 md5 一致）%s"
              % (len(snapshot), ("（%s）" % tag) if tag else ""))
    return changed


def _file_eol(s):
    """文件主行尾：CRLF 或 LF。用于把注入文本的行尾对齐到目标文件。

    ⚠️ 为什么需要它（2026-10-21 实测）：注入内容里的 "\n" 是**字面 LF**，若目标文件是
    CRLF，直接写回会得到 **MIXED** 行尾——文件内容没坏、门禁照样红，但会给该 .rpy 留下
    混合行尾（后续 diff / 工具都会困惑）。在驱动器里统一转换 = 一处覆盖本族全部注入项。
    """
    crlf = s.count("\r\n")
    lf = s.count("\n") - crlf
    return "\r\n" if crlf > lf else "\n"


def _eol_fix(text, eol):
    """把 text 里的裸 LF 统一成 eol（先归一到 LF 再展开，避免 CRLF 被二次转义）。"""
    if eol == "\n" or not isinstance(text, str):
        return text
    return text.replace("\r\n", "\n").replace("\n", eol)


def _run(sb, gate):
    r = subprocess.run([PY, os.path.join(sb, "tools", gate)], cwd=sb,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return (r.stdout or ""), r.returncode


def run_control(gate, files, injections, expect):
    sb = os.path.join(SBASE, gate.replace(".py", ""))
    shutil.rmtree(sb, ignore_errors=True)
    os.makedirs(os.path.join(sb, "tools"))
    os.makedirs(os.path.join(sb, "YYZA", "game", "script"))

    src_gate = os.path.join(ROOT, "tools", gate)
    if not os.path.exists(src_gate):
        print("\U0001f534 门禁不存在：%s" % gate)
        return 1
    shutil.copy2(src_gate, os.path.join(sb, "tools", gate))

    # 🔴 真实文件零改动快照（声明式校验 —— ⛔ 光声明「未触碰」不算，必须可证）
    _REAL_MD5 = _md5_snapshot(files)

    # ── ⓪ 沙箱自检：复制件字节数 == 源文件 ──
    for rel in files:
        src = os.path.join(ROOT, "YYZA", "game", "script", rel)
        dst = os.path.join(sb, "YYZA", "game", "script", rel)
        shutil.copy2(src, dst)
        if os.path.getsize(src) != os.path.getsize(dst):
            print("\U0001f534 沙箱复制字节数不一致：%s" % rel)
            shutil.rmtree(sb, ignore_errors=True)
            return 1

    print("=" * 92)
    print("阳性对照（沙箱）：%s ｜ 复制 %d 个 .rpy ｜ ⛔ 未触碰真实游戏文件"
          % (gate, len(files)))
    print("=" * 92)

    base_out, base_rc = _run(sb, gate)
    base_fail = [l for l in base_out.split("\n") if l.startswith("FAIL")]
    if base_rc != 0 or base_fail:
        print("\U0001f534 基线不干净：rc=%d FAIL=%d" % (base_rc, len(base_fail)))
        for l in base_fail[:4]:
            print("   %s" % l.strip()[:110])
        shutil.rmtree(sb, ignore_errors=True)
        return 1
    print("\u24d0 基线（沙箱·未注入）：rc=0 FAIL=0 \u2705")

    # ── ① 注入副本 ──
    print("\u2460 注入 %d 处（仅改沙箱副本）：" % len(injections))
    for inj in injections:
        p = os.path.join(sb, "YYZA", "game", "script", inj["file"])
        cur = _rd(p)
        if "append" in inj:
            add = _eol_fix(inj["append"], _file_eol(cur))
            tail = _file_eol(cur)
            if not cur.endswith(tail):
                cur += tail
            _wr(p, cur + add)
            print("   + %s（文件尾追加 %d 行）" % (inj["file"], add.count("\n")))
        else:
            old, new = inj["old"], inj["new"]
            n = cur.count(old)
            if n != 1:
                print("\U0001f534 锚点在沙箱副本中命中 %d 次（须 1）：%s" % (n, inj["file"]))
                shutil.rmtree(sb, ignore_errors=True)
                return 1
            _wr(p, cur.replace(old, _eol_fix(new, _file_eol(cur)), 1))
            print("   ~ %s（定点替换 1 处）" % inj["file"])

    # ── ② 跑门禁 ──
    out, rc = _run(sb, gate)
    fail_lines = [l for l in out.split("\n") if l.startswith("FAIL")]
    print("\u2461 注入后运行：rc=%d ｜ FAIL=%d" % (rc, len(fail_lines)))
    for l in fail_lines[:6]:
        print("     %s" % l.strip()[:110])

    # ── ③ 判定命中（按标题文本，⛔ 不按行号）──
    missed = []
    for e in expect:
        hit = any(e in l for l in fail_lines)
        print("   %s 命中「%s」" % ("\u2705" if hit else "\U0001f534", e))
        if not hit:
            missed.append(e)

    _real_changed = _md5_verify(_REAL_MD5, gate)
    if _real_changed:
        shutil.rmtree(sb, ignore_errors=True)
        return 1
    shutil.rmtree(sb, ignore_errors=True)
    if rc != 1 or missed:
        print("\U0001f534 对照不成立：rc=%d ｜ 未命中 %s" % (rc, missed))
        return 1
    print("\u2705 对照成立：%d/%d 命中 ｜ 沙箱已清理" % (len(expect), len(expect)))
    return 0
