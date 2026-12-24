# 会话交接 · 有翼之暗开发项目（副本）／档案库检索历史修正（QA255）

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`。

## 一句话状态（2026-12-25 · QA255）

修复档案库检索历史记录错误：`archive_log_search()` 原用 `getattr(store, 'current_day', 1)`／`getattr(store, 'current_layer', 1)` 取值——前者不是 store 变量、后者在 store 里是函数对象，历史项会写成固定 day=1 与函数对象 layer。改走 `estate_current_day()` 与 `current_layer()` 并落为 int；`yyza_smoke` 新增 `archive_search_history_records_current_day_and_layer`，隔离 Ren'Py 单用例 3 断言 PASS。

## 当前状态与基线

- 上一轮 QA254 已推送：`main b51c90cf`／`public-full a1476bdb`。
- 本轮改 `YYZA/game/systems/archive_library.rpy`（459→472 行）、`YYZA/game/tests_yyza.rpy`（909→924 行），纯 LF 无 BOM。
- 验证：`run_checks.py --gate-only --quiet` PASS 172／FAIL 0（63.1s）；隔离 Ren'Py 注入单套件 `qa255_archive_history` 1 testcase／3 assertions PASSED（编译与首启各遇一次 3221225477，重试通过；隔离副本自动清理）；全量 closeout 见当天日志。
- 已知基线：本机 `renpy.exe` 首启偶发崩溃 `3221225477`，隔离 runner 重试后可跑；完整 `yyza_smoke` 尚未重跑。`check_deps.py` 仍为既有筛查器候选（不装包）。

## 下一步（未获授权前⛔ 不动手）

1. 可用环境重跑 `python tools/run_yyza_tests.py yyza_smoke --timeout 120`，覆盖 QA254／QA255 新增用例。
2. `check_deps.py`：若要零 REVIEW 需主人批准安装缺失可选包（非游戏运行必需）。
3. `.trash/_retire_qa88_20261219`：3.45GB 可逆暂存，60 天窗口内保留。
