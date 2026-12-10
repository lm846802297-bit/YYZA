#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：verify_agents_inject.py（AGENTS.md 注入面自检）

沙箱需求：门禁 `os.chdir(ROOT)` 后只读 `AGENTS.md` 与它反引号里引用的路径。
  真实仓库里这些引用零缺失 ⇒ 镜像「AGENTS.md ＋ 全部被引用的相对路径」即可得到干净基线。
  ⚠️ `AGENTS.md` 里另有 3 条**绝对路径**引用（Ren'Py SDK／用户级 skills／TTS）
     ——它们指向本机真实路径，沙箱里照样存在，且**不能列进 `files`**
     （`os.path.join(sandbox, 绝对路径)` 就是该绝对路径本身 ⇒ copy2 会 SameFileError）。
  ⚠️ 目录型引用（`脚本/剧本/`、`脚本/角色设定/`、`design/art-bible/`）靠**镜像其内部一个文件**隐式建目录。

🔴 **镜像清单必须与 AGENTS.md 的引用集合同步**（2026-10-14 实证 · 判据 35hk 续）：
   门禁 ③ 段会抽 AGENTS.md 反引号里的**所有**候选并逐个 `os.path.exists`
   ⇒ AGENTS.md 每新增一条引用，若它**不在本 FILES 里**，沙箱就没有该文件 ⇒
   基线即报「引用路径不存在」⇒ ⑤ 判「基线不干净」＝**假红**。
   实证：判据 35hx 那行新引用裸名 `env_doctor.py`（由 `_find_bare` 解析到
   `tools/env_doctor.py`）与 `tools/wm_remove.py` ⇒ 二者均不在原清单 ⇒
   `check_gate_controls.py` ⑤ 由 PASS=20 变 PASS=19 FAIL=1。已补入 FILES。
   ⭐ 判据：**改 AGENTS.md 增引用时，同步给本文件 FILES 补件**；
   复核命令＝`python tools/ctrl_verify_agents_inject.py`（rc 须 0）＋
   `python tools/check_gate_controls.py`（⑤ 须 PASS）。

注入：把 `AGENTS.md` 中唯一一处 `` `tools/gen_doc_map.py` `` 改成
      `` `tools/gen_doc_map_ctrl_missing.py` ``（磁盘上不存在）。
期望：第 ③ 段「反引号引用路径核查」必须报出该路径不存在。

⛔ 本文件只在 `_st_ctrl/` 沙箱里操作副本，不触碰真实 `AGENTS.md`。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
GATE = "verify_agents_inject.py"

FILES = [
    "AGENTS.md",
    # ④ 锚点 / ⑦ 记忆一致性
    ".workbuddy/memory/MEMORY.md",
    ".workbuddy/memory/MEMORY_DETAIL.md",
    ".workbuddy/handover/latest.md",
    # 判据 35gl 症状 D（2026-10-16）：AGENTS.md §二 原作正文行改引
    # `.workbuddy/memory/2026-10-10.md`（原先引 `handover/latest.md:120` 正文行号，
    # 该行号早已失效）⇒ 沙箱须镜像它，否则 ③ 段「引用路径不存在」＝基线假红（同 35hk 教训）
    ".workbuddy/memory/2026-10-10.md",
    # ⑤ 数字对账
    "docs/00_看板与总览/文档地图_20260918.md",
    "docs/00_看板与总览/开发进度.md",
    "docs/00_看板与总览/多agent协作规范.md",
    "docs/00_看板与总览/文件存放规范_20261015.md",
    "docs/00_看板与总览/有翼之暗_开发要求_20261010.md",
    "脚本/原作/有翼之暗.md",
    "脚本/真相圣经/有翼之暗_真相圣经_开发版.md",
    "YYZA/game/data/clues.rpy",
    "YYZA/game/data/solution_cards.rpy",
    # 工具引用（AGENTS.md 反引号中出现）
    "tools/_verify_progress_doc.py",
    "tools/_append_doc_section.py",
    "tools/gen_doc_map.py",
    "tools/gen_kanban_index.py",
    "tools/gen_solution_cards_rpy.py",
    "tools/gen_memory_index.py",
    "tools/run_checks.py",
    "tools/env_doctor.py",
    "tools/wm_remove.py",
    "tools/checkers.json",
    # 体量快照块（判据 35iu）在 AGENTS.md 里反引号引用的路径 ⇒ 沙箱须齐备，
    # 否则 ③ 段「引用路径不存在」＝基线假红（同 35hk 教训）
    "tools/gen_metrics_snapshot.py",
    "tools/check_gen_drift.py",
    "tools/generators.json",
    "tools/wb_io.py",
    # 依赖清单（2026-10-22 批 CF）：AGENTS.md 收尾第 1 条新增「解释器前提」时反引号引了
    # `requirements.txt` ⇒ 不镜像它，③ 段「引用路径不存在: requirements.txt」即基线假红
    # （本文件 docstring 第 12–19 行早写了这条铁律：改 AGENTS.md 增引用 ⇒ 同步补 FILES）。
    "requirements.txt",
    # 目录占位（AGENTS.md 以「目录」形式引用它们）
    "脚本/剧本/拆分全景表_ch01.md",
    "脚本/角色设定/有翼之暗_角色设定集.md",
    "design/art-bible/_废弃文档索引.md",
]

INJECTIONS = [{
    "rel": "AGENTS.md",
    "old": "`tools/gen_doc_map.py`",
    "new": "`tools/gen_doc_map_ctrl_missing.py`",
}]

EXPECT = [
    "[FAIL] 引用路径不存在: tools/gen_doc_map_ctrl_missing.py",  # 违规行本体
    "结论：FAIL 1",                                              # 只有这一条 FAIL
]

if __name__ == "__main__":
    sys.exit(run_control(gate=GATE, files=FILES, injections=INJECTIONS,
                         expect=EXPECT, base_rc=0, mut_rc=1,
                         note="AGENTS.md 反引号引用改成不存在的路径"))
