# 会话交接 · 有翼之暗开发项目（副本）／数据驱动回放 label 豁免补登（QA252）

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`。

## 一句话状态（2026-12-25 · QA252）

补登 `tools/flow_coverage_allowlist.json`：SCENE_INDEX 新增的 5 个数据驱动回放 label（`scene_replay_d2_portraits`／`d3_amine_case`／`d6_hisae_room`／`d4_morning`／`d5_arrive`）已按既有 d1/d7 口径登记，原 d1/d7 行号证据同步校正到当前 `scene_index.rpy`；`check_flow_coverage.py` 由「未登记 5／rc=1」转为「未登记 0／rc=0」，豁免失效 0。

## 当前状态与基线

- 本轮改动：仅 `tools/flow_coverage_allowlist.json`（新增 5 条、同步 2 条 ref 行号，保持原混合行尾）；未改游戏代码。
- 验证：`check_flow_coverage.py` rc=0（FC-1a 35／未登记 0／豁免失效 0）；`run_checks.py --only flow_coverage --quiet` PASS 1；全量 `--closeout --quiet` rc=0、仅剩 `check_deps.py` 1 个既有筛查器候选（`check_flow_coverage.py` 已转 PASS）。
- 上一轮 QA251 已完成并推送（`main ab356de0`／`public-full fdf92c73`）；本轮收尾提交后以最新 HEAD 为准。
- 已知基线：本机 `renpy.exe ... lint` 启动崩溃 `3221225477`（既存环境问题）；`check_deps.py` 的 REVIEW 为真实缺可选包，未擅自装库。

## 下一步（未获授权前⛔ 不动手）

1. **常规收尾**：按需跑 `python tools/run_checks.py --closeout --quiet`。
2. **`check_deps.py`**：若要让 closeout 零 REVIEW，需主人批准安装缺失可选包（仅影响部分工具，非游戏运行）。
3. **`.trash/`／旧备份**：`trash_retire.py` 与 `archive_baks.py` 均先干跑，确认无并行在途文件再决定是否清理。
