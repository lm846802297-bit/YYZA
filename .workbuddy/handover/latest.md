# 会话交接 · 有翼之暗开发项目（副本）／矩阵家族角色名门控（QA276）

> ## ✅ 已落地（2026-12-26 · QA276）
> 本页交接的 QA276 问题已修复并推送：三张矩阵屏、手帐在场者总表与 AI 矩阵上下文统一按角色揭示进度门控，8 号显示名「日纱」并清洗「日纱位」，归因矩阵只列可见边端点。以下「下一步」是后续候选，不是本轮未完成项。

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`。

## 一句话状态（2026-12-26 · QA276）

矩阵家族三张屏（共犯可行性／共犯反查／归因矩阵）、手帐「在场者总表」与 AI 共犯矩阵上下文原本无条件显示全部 12 名角色，首日即露出未登场人物（麦卡托／夕颜／雾绘／日纱位／菅彦／御诸／椎月／宫古／欣子等）；归因矩阵还为无可见边的 5／10 号渲染「未登记」占位列。现已统一走 `YYZA/game/data/matrix_cast_gate.rpy`：按剧情首次公开日门控角色名与配对（香月／木更津／多侍摩 day0；麦卡托／夕颜／雾绘／日纱／菅彦 day1；御诸 day2；椎月／宫古 day3；欣子用 `has("U95")` 或 `has("R30")` 判定），8 号显示名改「日纱」并清洗「日纱位」。

## 当前状态与基线

- QA276 实现提交已推送：`main b2174ad5`／`public-full 03cee546`（`origin/public-full` 同为此哈希；本机代理未监听，推送用 `-c http.proxy= -c https.proxy=` 直连成功）。
- 本轮新增 `YYZA/game/data/matrix_cast_gate.rpy`（79 行），改 11 个文件：`YYZA/game/data/{unit_2d_matrices,co_conspiracy,attribution_dlc,attribution_matrix,presence_matrix}.rpy`、`YYZA/game/screens/{unit_2d_matrices_player,co_conspiracy_player,attribution_matrix_player}.rpy`、`YYZA/game/systems/notebook.rpy`、`YYZA/game/tests_yyza.rpy`、`tools/gen_unit_2d_matrices.py`，纯 LF 无 BOM；保留 13 份 `.bak_qa276_20261226` 备份（代码 10＋生成器 1＋日志／交接 2）。
- 基线：`yyza_smoke` 48 passed／3 failed（`matrix_cast_is_revealed` 未定义＋兄弟矩阵屏仍显禁名角色）；修复后 `yyza_smoke` 52 passed／333 assertions PASSED（27.0s）；`yyza_knowledge_context` 10 passed／69 assertions PASSED（2.15s）；`check_lint.py` PASS、`check_gen_drift.py` 0 漂移、其余静态检查全过；`run_checks.py --closeout --quiet --summary-json` → 重写交接后复跑 PASS 258／REVIEW 1（既有 `check_deps.py` 可选包缺失，不装）／ENV 0／FAIL 0（169.9s）；`check_doc_status.py` 0 候选。
- 收尾文档与本交接随后推送；`%TEMP%\qa276_*.py`、`%TEMP%\qa276_*.log` 与 `%TEMP%\yyza_qa276_pub` 临时 worktree 已清理，本轮漂移复核产生的 7 个 `unit_2d_matrices.rpy.bak_genu2d_20261226_20*` 中间备份已删。

## 下一步（未获授权前⛔ 不动手）

1. 手帐关联编辑器：「清空」一键清空全部持久关联、点击已有行立即删除单条，均无二次确认；如主人同意可加行内确认。
2. `unit_combinations_player.rpy`（共犯穷举，仅二周目出现，数据仍用「日纱位」）与 `presence_day_cells()` 原始数据未门控（玩家展示面与可见函数已门控），是否统一「日纱」术语或扩大门控需主人裁定。
3. `multi_perspective.rpy` 属仅被 `systems/test_harness.rpy` 展示入口引用的旧原型（含不实 `current_week` 属性与示例占位文本），清理或接线需单列裁定。
4. `check_deps.py`：若要零 REVIEW 需主人批准安装缺失可选包（非游戏运行必需）。
5. `.trash/_retire_qa88_20261219`：3.45GB 可逆暂存，60 天窗口内保留；`archive_baks.py` 软提醒 `.bak*` 可归档（含并行会话备份，未 `--apply`）。
6. AI 共犯矩阵上下文只列配对不标案件名（`unit2d_kg_context` 输出无单元标签），是否补标签需主人裁定；可继续只读巡检其他玩家面屏幕的禁用按钮／陈旧选中／死状态。
