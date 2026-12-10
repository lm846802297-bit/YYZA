#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照（沙箱）：tools/check_skill_meta.py

判据命中目标：③「L<n> 字段被吞进 description 折叠块: …」（第 89 行正则 ＋ 第 125 行报错）
    —— 注入＝对 `.dsh/skills/u-series-scout/SKILL.md` 做定点替换：
       `description: >-` ⇒ `description: >-` ＋ 换行 ＋ `  trigger: ctrl 沙箱注入`
       （**缩进 2 空格**的 `key: value` 行，紧跟在折叠块开始行之后）
       ⇒ 第 82-90 行 `find_swallowed_fields` 判它在折叠块内（`^\\s+[a-zA-Z_][\\w-]*:\\s*\\S`）
       ⇒ 门禁打印 `      · L3 字段被吞进 description 折叠块: trigger: ctrl 沙箱注入`
          并 rc=1（第 154 行）。
    ⭐ 这正是该门禁的病灶原型（`agent_created: true` 被吞进 `description: >-` 块）。
    🔴 形态必须有**缩进**（实测三种形态，见 `_diag16`）：
       · **非缩进** `trigger: …` ⇒ `get_description` 第 64 行 `break`（遇非缩进行即停）
         ⇒ 先报「`description` 为空」，`find_swallowed_fields` 第 86-87 行同样 `break`
         ⇒ **不报 L## 被吞**（踩过：误判成命中）；
       · **缩进 2 空格** ⇒ 两个函数都收下 ⇒ 报 `L3 …字段被吞…` ✅。
    ⚠️ 该门禁是**结构化报错**门禁：它 `print("⛔ 问题清单：")`＋拆行 `      · L…` 行，
       **不打 `FAIL` 行**（驱动器 `_fail_lines` 只认行首 `FAIL`）⇒ EXPECT 取它实际打印的文本。
    ⛔ 只改沙箱副本；真实 `.dsh/skills/**` 不动。

输入裁剪说明：门禁第 40 行 `SKILL_GLOB = ".dsh/skills/*/SKILL.md"`（第 96 行 glob）＋
    第 38 行 `os.chdir(ROOT)`（ROOT 由 `__file__` 推出 ⇒ 沙箱内即沙箱根）。
    ⚠️ `name ≠ 目录名` 判据（第 116 行）依赖**目录名**；本对照镜像多个 SKILL.md
    并保留 `.dsh/skills/<名>/` 目录层级 ⇒ 基线仍为「✅ 合规: 17 / ❌ 0」（实测）。
    `.dsh/skills` 全树仅 58 文件 / 1.2MB ⇒ **列全**（⛔ 不写死个数）。
"""
import glob
import io
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control, sandbox_base  # noqa: E402
# 🔴 35hk（2026-10-14）：本器 print 含 ✅/🔴/⚠ 等**非 GBK** 字符 —— 管道下（本机 cp936）
#    会 UnicodeEncodeError 自崩，且只在错误／重试路径触发 ⇒ 真因被藏掉。自带护栏，
#    ⛔ 别指望调用方设 PYTHONIOENCODING（父进程 encoding= 只管父端解码）。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

GATE = "check_skill_meta.py"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _preclean():
    """先清残留沙箱（⛔ 不改驱动器；仅防上次中断残留导致 WinError 32）。

    ⚠️ 本机实测：`shutil.rmtree(ignore_errors=True)` 偶发**静默失败**，残留目录会让
    下一次 `copy2` 抛 `PermissionError: [WinError 32]`（该文件正被另一进程使用）。
    🔴 判据 35je（2026-10-15）：沙箱在 OS 临时目录下（safe-delete 批量守卫白名单），
       ⛔ 不在项目内 —— 项目内 rmtree 会被护栏按「本工具调用删除数 ≥50」拦成 SystemExit(1)。
    """
    p = os.path.join(sandbox_base(ROOT), GATE.replace(".py", ""))
    for _ in range(5):
        shutil.rmtree(p, ignore_errors=True)
        if not os.path.exists(p):
            return True
        time.sleep(0.4)
    print("\U0001f534 残留沙箱无法清理：%s" % p)
    return False


# 列全 `.dsh/skills/**`（实测 58 文件 / 1.2MB）——⛔ 不写死个数，避免新增 skill 后对照失真。
# 🔴 必须用**相对路径**：驱动器 `ctrl_gate_common.py:137` 是 `os.path.join(ROOT, rel)`，
#    绝对路径会**丢弃 ROOT** ⇒ src == dst ⇒ `copy2` 抛 PermissionError(32)（实测 2026-10-11）。
FILES = []
for _r, _sub, _fs in os.walk(os.path.join(ROOT, ".dsh", "skills")):
    _sub[:] = [x for x in _sub if x not in (".git", "__pycache__", "state", ".trash")]
    for _f in _fs:
        if _f.endswith((".bak", ".bak_1")) or ".bak_" in _f:
            continue
        FILES.append(os.path.relpath(os.path.join(_r, _f), ROOT))
FILES = sorted(FILES)

# 🔴 2026-10-15 修（判据 35ki 第三次实证）：原 TARGET 写死 `.dsh/skills/u-series-scout/SKILL.md`
#    ——该 skill 被并行会话退役后，阳性对照打在**不存在的文件**上，`run_control` 报
#    「注入目标不在沙箱」rc=1 ⇒ 门禁 `check_gate_controls.py` 恒红，且**不是**检查器退化。
#    ⚠️ 教训同族：阳性对照的靶点必须是**现存活靶**。⇒ 改为**运行时现取**：
#    挑任一仍存在、description 用 `>-` 折叠块的 SKILL.md；一个都没有才退回旧常量（保可读性）。
def _pick_target():
    cands, any_skill = [], []
    d = os.path.join(ROOT, ".dsh", "skills")
    if os.path.isdir(d):
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name, "SKILL.md")
            if not os.path.isfile(p):
                continue
            rel = os.path.join(".dsh", "skills", name, "SKILL.md")
            any_skill.append(rel)
            try:
                head = io.open(p, "r", encoding="utf-8", errors="replace").read(4000)
            except OSError:
                continue
            if "\ndescription: >-" in ("\n" + head):
                cands.append(rel)
    # ⚠️ 2026-12-10：现役 skill 的 description 已全部改为**单行引号式**（实测 12/12），
    #    旧版只找折叠块 ⇒ 退回 u-series-scout（它也不再是折叠块）⇒ 注入锚点 0 次。
    #    改为：有折叠块用折叠块；没有就用任一 skill，由 _build_injection 现场展开成折叠块。
    return cands[0] if cands else (any_skill[0] if any_skill else
                                   os.path.join(".dsh", "skills", "u-series-scout", "SKILL.md"))


TARGET = _pick_target()
INJECTED = "trigger: ctrl 沙箱注入"


def _build_injection():
    """把目标 description 变成「折叠块 ＋ 被吞字段」的注入。

    2026-12-10：单行引号式是现役主流，直接在下一行插缩进行不构成折叠块
    （find_swallowed_fields 只认 `description: [>|]` 开头）⇒ 必须先展开，
    否则门禁根本看不见（对照假绿）。两种形态都支持，且找不到 description 就硬失败。
    """
    txt = io.open(os.path.join(ROOT, TARGET), "r", encoding="utf-8",
                  errors="replace").read()
    m = re.search(r"^description:\s*(?:>-|>|\||\|-)\s*$", txt, re.M)
    if m:
        return {"rel": TARGET, "old": m.group(0),
                "new": m.group(0) + "\n  " + INJECTED}
    m = re.search(r"^description:\s*(.+)$", txt, re.M)
    if not m:
        raise SystemExit("CTRL 目标缺 description：%s" % TARGET)
    desc = m.group(1).strip()
    if len(desc) >= 2 and desc[0] == desc[-1] and desc[0] in "\"'":
        desc = desc[1:-1]
    return {"rel": TARGET, "old": m.group(0),
            "new": "description: >-\n  " + desc + "\n  " + INJECTED}


INJECTIONS = [_build_injection()]

# ⚠️ 2026-10-12 m06545 实测订正：门禁打印的是 `L{行号} 字段被吞进 …` ——
#    `L` 后面是**行号**而非层级，写死「L3」会随文件内容漂移 ⇒ 期望值去掉 L 前缀。
EXPECT = ["字段被吞进 description 折叠块: " + INJECTED]

if __name__ == "__main__":
    for _attempt in range(1, 5):
        if not _preclean():
            sys.exit(1)
        try:
            _rc = run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                              expect=EXPECT, mut_rc=1,
                              note="在 description 折叠块内插入缩进字段行（键被吞）")
            break
        except (PermissionError, FileNotFoundError, OSError) as _e:
            if _attempt >= 4:
                raise
            print("\u26a0\ufe0f  第 %d 次运行遇文件锁：%s ⇒ 清沙箱后重试" % (_attempt, _e))
            time.sleep(0.6 * _attempt)
    else:
        _rc = 1
    sys.exit(_rc)
