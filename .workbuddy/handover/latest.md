# 会话交接 · 有翼之暗开发项目（副本）／重审按钮禁用态（QA281）

> ## ✅ 已落地（2026-12-27 · QA281）
> 本页交接的 QA281 问题已修复并推送：重审面板未排齐全部碎片或未指认击穿点时「提交重审」按钮禁用，空态「清空」按钮禁用，并分色显示不可用态。以下「下一步」是后续候选，不是本轮未完成项。

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`。

## 一句话状态（2026-12-27 · QA281）

`screens/retrial_ui.rpy` 的 `retrial_panel` 原先把 `_can_submit` 只用于底色／文字色，按钮仍 sensitive，靠 `action (Function(rt_submit_ui) if _can_submit else NullAction())` 兜底，灰底时仍可悬停／聚焦／点击；空态点「清空」也是无意义空操作。现给「提交重审」加 `sensitive _can_submit` 并改为无条件 `action Function(rt_submit_ui)`，给「清空」加 `sensitive bool(_seq) or (_pick is not None) or (_res is not None)`，并按可用性分色。新增 `retrial_submit_requires_full_sequence_and_pick` 静态＋UI 回归（空态／排齐未指认／排齐且指认／清空次序四态 scope 校验）。

## 当前状态与基线

- QA281 实现提交已推送：`main 4ba15b41`／`public-full 1f584ac9`（文档提交随后同步 origin/public-full）。
- 本轮改 2 个文件：`YYZA/game/screens/retrial_ui.rpy`（438 行）、`YYZA/game/tests_yyza.rpy`（2059 行，新增 `retrial_submit_requires_full_sequence_and_pick` 与宿主 `yyza_test_retrial_partial_view`）；纯 LF 无 BOM；保留 3 份 `.bak_qa281_20261227` 备份（屏幕／测试／交接；当天日志为新建无需备份）。
- 验证：`yyza_smoke` 57 passed／379 assertions PASSED（原 56／371）；`check_lint.py` PASS、`check_python_undefined.py`／`check_call_screen_exit.py`／`check_state_deadwrite.py` 均 0 候选、`check_lessons_compliance.py` 23 项全遵守；`run_checks.py --closeout --quiet --summary-json` → PASS 258／REVIEW 1（既有 `check_deps.py` 可选包缺失，不装）／ENV 0／FAIL 0（175.9s）。
- 临时文件与临时 worktree 已清理（`%TEMP%\qa281_*`、`%TEMP%\yyza_qa281_pub`），本轮生成的带时间戳 `AGENTS.md` 备份已删除。

## 下一步（未获授权前⛔ 不动手）

1. `memory_reconstruction_ui.rpy` 与 `retrial_ui.rpy` 的次序调序箭头 `↑`／`↓` 在首／尾仍可点击（`mr_move_line`／`rt_move_line` 越界静默返回），可考虑按 `_i > 0`／`_i < len(_seq) - 1` 加 `sensitive`；列为 QA282 候选，先核验是否属玩家可见空操作缺陷。
2. `presence_day_cells()` 原始数据未门控（`presence_actionable`／`presence_absent` 已门控、当前玩家面只经它们），是否把门控下沉到原始函数需主人裁定。
3. `multi_perspective.rpy` 属仅被 `systems/test_harness.rpy` 展示入口引用的旧原型（含不实 `current_week` 属性与示例占位文本），清理或接线需单列裁定。
4. `check_deps.py`：若要零 REVIEW 需主人批准安装缺失可选包（非游戏运行必需）。
5. `.trash/_retire_qa88_20261219`：3.45GB 可逆暂存，60 天窗口内保留；`archive_baks.py` 软提醒 220 个 `.bak*` 可归档（含并行会话备份，未 `--apply`）。
6. AI 共犯矩阵上下文只列配对不标案件名（`unit2d_kg_context` 输出无单元标签），是否补标签需主人裁定；可继续只读巡检其他玩家面屏幕的禁用按钮／陈旧选中／死状态。
