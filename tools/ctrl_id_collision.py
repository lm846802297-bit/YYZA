#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：编号撞名检查器 check_id_collision.py（判据 35dh④：每条判据都要阳性对照）。

门禁机制（见 tools/check_id_collision.py）：
    IC-1 同文件「补零／不补零」同号并存 ⇒ 提示级
    IC-2 同文件同一 ID 被定义为两个不同含义（如 `"H01": dict(` 出现 2 次）⇒ 硬错、rc=1
    IC-3 跨文件（clues.rpy ↔ solution_proofs.rpy）H 号撞名 ⇒ 提示级、rc=2
    IC-5 store 槽位冲突：default/define 数据变量 ↔ def 函数同名 ⇒ 硬错、rc=1
        （2026-10-17 补：开局 default 无条件覆盖同名函数，SDK ast.py:2589；
         实测 P0＝nohu_place 双定义 ⇒ DLC 地图屏 TypeError）
    rc：0 通过 / 1 有硬错 / 2 仅提示

镜像输入的最小集＝真正被读的两个注册表（`_all_rpy()` 只 walk `YYZA/game`，
`check_ic3` 另读这两个文件）。⚠️ 实测：真实仓库整体的 IC-1 有 1 处提示（rc=2），
而在只镜像这两个文件的沙箱里 IC-1/IC-3 均为 0 ⇒ 基线 rc=0，可干净对照。

本对照注入：
    ① 在 clues.rpy 里把 `"H01": dict(` 这一条**原样再写一遍**
       ⇒ IC-2「同一 ID 定义 2 次」⇒ 硬错、rc 由 0 变 1。
    ②（2026-10-17 补 IC-5）在同一文件尾追加「`def zzz_ic5_collide()` ＋
       `default zzz_ic5_collide = 1`」双定义 ⇒ IC-5 硬错。两类注入一次同跑，
       Δrc 仍为 +1（0→1），EXPECT 同时断言 IC-2 与 IC-5 两个红灯标题。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
if __name__ == "__main__":
    sys.exit(run_control(
        gate="check_id_collision.py",
        files=[
            "YYZA/game/data/clues.rpy",
            "YYZA/game/data/solution_proofs.rpy",
        ],
        injections=[{
            "rel": "YYZA/game/data/clues.rpy",
            "old": '"H01": dict(',
            "new": '"H01": dict(\n    "H01": dict(',
        }, {
            "rel": "YYZA/game/data/clues.rpy",
            "append": (
                "\n"
                "init python:\n"
                "    def zzz_ic5_collide():\n"
                "        return 1\n"
                "default zzz_ic5_collide = 1\n"
                "\n"
                '    "P-P5（P5-b）": dict(),\n'
                '    "P-P5（P5-b）": dict(),\n'
            ),
        }],
        # ⚠️ 2026-10-12 修：门禁的分节标题实际是「IC-2/IC-4 同一 ID 重复定义」
        #    （原写「IC-2 同一 ID 重复定义」⇒ 子串判定未命中，rc 已对但对照判负）
        expect=[
            "IC-2/IC-4 同一 ID 重复定义", "被**定义 2 次**",
            "P-P5（P5-b）",
            "IC-5 store 槽位冲突", "zzz_ic5_collide",
            "存在硬错（IC-2/IC-5）",
        ],
        note="编号撞名门禁：H01 定义写两遍（IC-2）＋全角卡号重复（QA216）＋ def/default 同名双定义（IC-5）⇒ 硬错应红灯",

    base_rc=None, mut_rc=1, base_allow_fail=True,))
