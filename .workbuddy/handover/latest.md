# 会话交接 · 有翼之暗开发项目（副本）／共犯可行性矩阵单元页签门控（QA275）

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`。

## 一句话状态（2026-12-26 · QA275）

「共犯可行性」矩阵的单元选择器原本写死 7 个页签并显示 `UNIT2D_UNIT_NAMES` 全名，未揭示单元只变暗、仍可点，首日玩家即可看到「畝傍／多侍摩开棺／麦卡托·菅彦·雾绘」等后续案件名（C1 剧透）。现已改为只列已揭示单元、未揭示组不露名也不占位，并防止 store 残留选中项落在未揭示组。

## 当前状态与基线

- QA275 实现提交已推送：`main 20d17abd`／`public-full 1d67aaf8`（`origin/public-full` 同为此哈希；本机 127.0.0.1:10090 代理未监听，推送用 `-c http.proxy= -c https.proxy=` 直连成功）。
- 本轮改 `YYZA/game/screens/unit_2d_matrices_player.rpy`（329→349 行，新增 `unit2d_player_tab_units`／`unit2d_player_default_unit`，屏内派生 `$ _tab_units`）、`YYZA/game/tests_yyza.rpy`（1638→1720 行），纯 LF 无 BOM；保留 4 份 `.bak_qa275_20261226` 备份（含日志／交接）。
- 基线：`yyza_smoke` 46 passed／1 failed（旧屏无 `_tab_units`）；修复后 `yyza_smoke` 48 passed／288 assertions PASSED（26.9s）；`check_state_deadwrite.py` 0 候选（曾因把 `_tab_units` 写成 `default` 误报，改派生局部后 PASS）；其余静态检查全过；`run_checks.py --closeout --quiet --summary-json` → PASS 258／REVIEW 1（既有 `check_deps.py` 可选包缺失，不装）／ENV 0／FAIL 0（194.7s）。
- 收尾文档与本交接随后推送；`%TEMP%\qa275_*.py`、`%TEMP%\qa275_*.log` 与 `%TEMP%\yyza_qa275_pub` 临时 worktree 已清理。

## 下一步（未获授权前⛔ 不动手）

1. 矩阵家族角色名门控待主人裁定：`unit_2d_matrices_player.rpy` 行列头与 unit1 已揭示格标签（麦卡托×夕颜、多侍摩×椎月、日纱位×欣子等）首日即见全部 12 人；`co_conspiracy_player.rpy` 反查筛选行与 `attribution_matrix_player.rpy` 同型；QA265 只遮格子未门控角色名，本轮未改。
2. 手帐关联编辑器：「清空」一键清空全部持久关联、点击已有行立即删除单条，均无二次确认；如主人同意可加行内确认。
3. `multi_perspective.rpy` 属仅被 `systems/test_harness.rpy` 展示入口引用的旧原型（含不实 `current_week` 属性与示例占位文本），清理或接线需单列裁定。
4. `check_deps.py`：若要零 REVIEW 需主人批准安装缺失可选包（非游戏运行必需）。
5. `.trash/_retire_qa88_20261219`：3.45GB 可逆暂存，60 天窗口内保留；`archive_baks.py` 软提醒 `.bak*` 可归档（含并行会话备份，未 `--apply`）。
6. AI 共犯矩阵上下文只列配对不标案件名（`unit2d_kg_context` 输出无单元标签），是否补标签需主人裁定；可继续只读巡检其他玩家面屏幕的禁用按钮／陈旧选中／死状态。
