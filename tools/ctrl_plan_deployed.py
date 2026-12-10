#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照（沙箱）：tools/check_plan_deployed.py

判据命中目标：⑤「观察型 134 处接入」（`ck("观察型", "134 处接入", n_obs >= 134)`）
    —— 注入＝**删除** `d1_arrival.rpy` 里那 9 行被记账的
        `# [行动后果扩展 · 2026-10-10] 观察型选择＝行动（记录文案＝选项原文）`
        （该注释行在 d1_arrival.rpy 实测恰 **9 处**，全文同形 ⇒ 驱动器需 `count=9`）
       ⇒ 第 147 行窗口判定 `"行动后果扩展" in "\n".join(lines[i-2:i+1])` 全部失配
          ⇒ n_obs 由 **138** 掉到 **133** ⇒ 门禁打印 `🔴 观察型 129 处`。
    ⭐ 该门禁**按文本键记账**（计数式）⇒ 删被记账的注释键即命中，⛔ 不删 act_record 调用本身
      （保留调用＝仅少 9 处计数，文件仍语法完整）。
    ⛔ 该门禁用 `print("🔴"…)` 而**非** `FAIL` 行（驱动器 `_fail_lines` 只认 `FAIL`）
      ⇒ ①`mut_rc=None`（只按文本判定）②EXPECT 直接取它打印的 🔴 文本。
    ⛔ 只改沙箱副本；真实工程文件不动。

输入裁剪说明（本门禁跨文件最多，逐条对应其 `rd()` 调用行）：
    · script/d1_arrival.rpy（第 63/141 行）… script/manor.rpy（第 139/155 行）等 8 个剧本
    · systems/action_system.rpy（第 31 行）／systems/flags.rpy（第 32/212 行）
    · data/ending_variants.rpy（第 90 行）／script/epilogue.rpy（第 91 行）
    · images_cg.rpy（第 120 行）／systems/gallery.rpy（第 121 行）
    · systems/notebook_3d.rpy（第 178/213 行）／systems/notebook.rpy（第 214 行）
    · screens/action_review.rpy（第 167/181 行）
    · 第 122 行额外 `os.path.exists(YYZA/game/images/cg/cg_p18_spectator.jpg)`（只判存在）
    · 第 195 行 `os.walk(ROOT/脚本)`（找「结局矩阵」文件名，只 walk 目录名＋读该 .md）
    · 第 237 行读 `tools/checkers.json`
    ⚠️ 脚本/分支图 的 JSON **不在**本门禁读取范围（那是 check_rpy 的 C-08）⇒ 不镜像。
"""
import glob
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

GATE = "check_plan_deployed.py"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

D1 = os.path.join("YYZA", "game", "script", "d1_arrival.rpy")
DEL_LINE = "            # [行动后果扩展 · 2026-10-10] 观察型选择＝行动（记录文案＝选项原文）"

# 🔴 必须先镜像 YYZA/game 下**全部 .rpy**：门禁 `check_plan_deployed.py:42-52` 用
#    `os.walk(G)` 全库搜 `def <fn>(`（16 个函数，含 record_l5_variant）⇒ 只镜像点名文件会
#    让基线变红（实测 rc=1「🔴 **未定义**」）。`.rpy` 共 304 个 / 5.3MB，⛔ 不含图片音频。
FILES = sorted(
    os.path.relpath(p, ROOT)
    for p in glob.glob(os.path.join(ROOT, "YYZA", "game", "**", "*.rpy"), recursive=True)
)
# 门禁 :122 判该 jpg **文件在盘**（唯一需要镜制的非 rpy 资产）
FILES.append(os.path.join("YYZA", "game", "images", "cg", "cg_p18_spectator.jpg"))
FILES.append(os.path.join("脚本", "结局矩阵", "有翼之暗_结局矩阵.md"))
FILES.append(os.path.join("tools", "checkers.json"))

INJECTIONS = [{"rel": D1, "old": DEL_LINE + "\n", "new": "", "count": 9}]

# 🔴 判据 35lu·补2（2026-11-03）：读数**不得写死**在 ctrl 里。门禁 :165 打印
#    `✅ 观察型 %d 处`（基线实测 147，阈值地板 142），删掉被记账的 9 行注释键后
#    n_obs = 基线 − 9 ⇒ 掉到地板下 ⇒ 门禁改打 🔴。故 expect 由登记表里的**基线读数**
#    现算：`基线 − 9`。基线一旦被并行会话再动，只改 `ctrl_gate_common.NEEDLES` 一处。
def _baseline_obs():
    from ctrl_gate_common import needle
    # 登记 key = plan_deployed.obs，值为门禁基线打印的「✅ 观察型 N 处」整行
    m = re.search(r"观察型 (\d+) 处", needle("plan_deployed.obs"))
    if not m:
        raise KeyError("plan_deployed.obs 读数形态变了，无法抽出计数")
    return int(m.group(1))


N_OBS_BASE = _baseline_obs()
N_OBS_AFTER = N_OBS_BASE - 9
EXPECT = ["🔴 观察型 %d 处" % N_OBS_AFTER]

def _preclean():
    """清残留沙箱（防上次中断残留／映射未释放导致 `copy2` 抛 WinError 32）。"""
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


if __name__ == "__main__":
    for _attempt in range(1, 5):
        if not _preclean():
            sys.exit(1)
        try:
            _rc = run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                              expect=EXPECT, mut_rc=None,
                              note="删除被记账的「行动后果扩展」注释键 9 处（观察型 %d→%d）" % (N_OBS_BASE, N_OBS_AFTER))
            break
        except (PermissionError, FileNotFoundError, OSError) as _e:
            if _attempt >= 4:
                raise
            print("\u26a0\ufe0f  第 %d 次运行遇文件锁：%s ⇒ 清沙箱后重试" % (_attempt, _e))
            time.sleep(0.6 * _attempt)
    else:
        _rc = 1
    sys.exit(_rc)
