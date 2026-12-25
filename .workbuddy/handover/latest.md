# 会话交接 · 有翼之暗开发项目（副本）／死者接力与共犯矩阵知识门（QA272）

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`。

## 一句话状态（2026-12-26 · QA272）

「死者接力」页签与 AI 接力上下文原来只按前案日过滤，首日便显示「畝傍/静马/多侍摩/最后一人 → 伊都·有马」；已补后案案发现线索门（H08/H09-H41/H10/H13-H15），无行时整枚页签隐藏。`brain_core.ai_gate_inject()` 原来把 `timeline_marks` 的日历日当单元号传给 `unit2d_kg_context()`（第 3 日提前注入静马单元、第 2 日永不注入畝傍单元），已改走 `unit2d_visible_units()`。

## 当前状态与基线

- QA272 实现提交已推送：`main 0dde45b4`／`public-full fe687ed8`（`origin/public-full` 同为此哈希）。
- 本轮改 `YYZA/game/data/dead_relay.rpy`（104→138 行）、`YYZA/game/screens/co_conspiracy_player.rpy`（239→244 行）、`YYZA/game/systems/ai_brain/brain_core.rpy`（1015→1017 行）、`YYZA/game/tests_yyza.rpy`（1516→1570 行），纯 LF 无 BOM；保留 6 份 `.bak_qa272_20261226` 备份（含日志/交接）。
- 回归：`yyza_knowledge_context` 9 passed／57 assertions PASSED（1.99s）；`yyza_smoke` 45 passed／254 assertions PASSED（21.8s）；`gen_dead_relay.py --check` PASS（13 格）；`check_lint.py` PASS；`check_python_undefined.py` 与 `check_call_screen_exit.py` 均 0 候选；`check_lessons_compliance.py` 23 项全遵守；`check_zero_denominator.py --wide` 0 候选；`run_checks.py --closeout --quiet --summary-json` → PASS 258／REVIEW 1（既有 `check_deps.py` 可选包缺失，不装）／ENV 0／FAIL 0（168.1s）。
- 收尾文档与本交接随后推送；`%TEMP%` 的 QA272 探针/脚本/截图与 `tools/_qa272_probe.flag` 已清理。

## 下一步（未获授权前⛔ 不动手）

1. 手帐关联编辑器：「清空」是一键清空全部持久关联，点击已有行也立即删除单条，均无二次确认；如主人同意可加行内确认。
2. `multi_perspective.rpy` 属仅被 `systems/test_harness.rpy` 展示入口引用的旧原型（含不实 `current_week` 属性与示例占位文本），清理或接线需单列裁定。
3. `check_deps.py`：若要零 REVIEW 需主人批准安装缺失可选包（非游戏运行必需）。
4. `.trash/_retire_qa88_20261219`：3.45GB 可逆暂存，60 天窗口内保留；`archive_baks.py` 软提醒 `.bak*` 可归档（含并行会话备份，未 `--apply`）。
5. AI 共犯矩阵上下文只列配对不标案件名（`unit2d_kg_context` 输出无单元标签），是否补标签需主人裁定；可继续只读巡检其他玩家面屏幕的禁用按钮／陈旧选中／死状态。
