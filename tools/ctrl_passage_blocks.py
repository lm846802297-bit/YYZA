#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照（沙箱）：tools/check_passage_blocks.py

判据命中目标：① 末尾第 120 行「`[PASSAGE] <name>` **无同名 label**（亦无 pending_ 前缀版）」
    —— 注入＝在已镜像的 .rpy 尾部**追加**一个全新名字的 PASSAGE 注释块，
       全库无同名 label、亦无 `pending_<name>` ⇒ 必中该条。
    ⛔ 不触碰既有文件：驱动器只改 OS 临时目录下 `st_ctrl_<项目>_<hash>/check_passage_blocks/` 沙箱副本（判据 35je）。

输入裁剪说明：门禁自身 `os.walk(YYZA/game)`；⛔ 不复制整个 YYZA（含 1.3GB 图片/音频），
    只镜像 `YYZA/game` 下的 `.rpy`（实测约 5.3MB / 304 个）——门禁只读 `.rpy`
    （第 51/109/136 行均筛 `endswith(".rpy")` 且跳过 `_` 前缀）。
"""
import glob
import os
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

GATE = "check_passage_blocks.py"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ⛔ 不复制整个 YYZA：只列 .rpy（门禁只读 .rpy）
# 🔴 2026-10-11 实测教训：rel 必须用**反斜杠**——驱动器 `ctrl_gate_common.py:137`
#    `os.path.join(ROOT, rel)` 若 rel 含正斜杠，Windows 上会得到 `\\?\C:\...\a/b` 形式的
#    混合路径，`shutil.copy2` 对**特定文件**（实测 `YYZA/game/_denom_probe.rpy`、
#    `.dsh/skills/ai-portrait-ethnicity-fix/SKILL.md`）**稳定**抛 PermissionError(32)。
FILES = sorted(
    os.path.relpath(p, ROOT)
    for p in glob.glob(os.path.join(ROOT, "YYZA", "game", "**", "*.rpy"), recursive=True)
    if not os.path.basename(p).startswith("_")
)

TARGET = os.path.join("YYZA", "game", "script", "d0_detective.rpy")   # 已存在 input；⛔ 不改真实文件
BLOCK_NAME = "ctrl_probe_passage_zz"           # 全库唯一（期望「无同名 label」）

INJECTIONS = [{
    "rel": TARGET,
    "append": "\n# [PASSAGE] %s\n# 沙箱注入：本块无同名 label（亦无 pending_ 前缀版）\n"
              % BLOCK_NAME,
}]

EXPECT = ["`[PASSAGE] %s` **无同名 label**" % BLOCK_NAME]

def _preclean():
    """清残留沙箱（防上次中断残留导致 `copy2` 抛 WinError 32）。"""
    # 🔴 判据 35je（2026-10-15）：沙箱在 OS 临时目录下（safe-delete 批量守卫白名单），
    #    ⛔ 不在项目内 —— 项目内 rmtree 会被护栏按「本工具调用删除数 ≥50」拦成 SystemExit(1)。
    p = os.path.join(sandbox_base(ROOT), GATE.replace(".py", ""))
    for _ in range(5):
        shutil.rmtree(p, ignore_errors=True)
        if not os.path.exists(p):
            return True
        time.sleep(0.4)
    print("\U0001f534 残留沙箱无法清理：%s" % p)
    return False


# ── 抗瞬时文件锁 ──────────────────────────────────────────────────────────────
# ⚠️ 本机实测（Python 3.14 / Windows）：驱动器镜像输入时 `shutil.copy2`（`_winapi.CopyFile2`）
#    会**偶发** `PermissionError: [WinError 32] 另一个程序正在使用此文件`——独立复刻同一批
#    复制时 3/3 轮全成功 ⇒ 属**瞬时**锁（杀软/搜索索引瞬时持句柄），⛔ 不是永久占用。
#    ⇒ 前置清残留沙箱 ＋ 指数退避重试；仍失败则如实报错（⛔ 不改驱动器）。
MAX_TRIES = 5


def main():
    for attempt in range(1, MAX_TRIES + 1):
        if attempt > 1:
            time.sleep(min(1.0 * (2 ** (attempt - 2)), 8.0))
        if not _preclean():
            return 1
        try:
            return run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                               expect=EXPECT, note="追加无同名 label 的 PASSAGE 块")
        except Exception as e:
            # 定位到底是哪个输入文件复制失败（逐文件复刻驱动器 :134-150 的镜像循环）
            print("\U0001f50d 逐文件定位（%s）：" % type(e).__name__)
            sb = os.path.join(sandbox_base(ROOT), GATE.replace(".py", ""))
            bad = []
            for rel in FILES:
                src = os.path.join(ROOT, rel)
                dst = os.path.join(sb, rel)
                try:
                    d = os.path.dirname(dst)
                    if d and not os.path.isdir(d):
                        os.makedirs(d)
                    shutil.copy2(src, dst)
                except Exception as e2:
                    bad.append((rel, type(e2).__name__, getattr(e2, "winerror", "?")))
                    if len(bad) >= 3:
                        break
            if bad:
                print("   \U0001f534 复刻时仍失败 %d 个（首个：%s）" % (len(bad), bad[0][0]))
            else:
                print("   （逐文件复制全部成功 ⇒ 确证是**瞬时**锁）")
            shutil.rmtree(sb, ignore_errors=True)
            if attempt >= MAX_TRIES:
                raise
            print("\u26a0\ufe0f  第 %d/%d 次运行遇瞬时文件锁：%s ⇒ 清沙箱后重试"
                  % (attempt, MAX_TRIES, e))
    return 1


if __name__ == "__main__":
    sys.exit(main())
