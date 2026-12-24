# 会话交接 · 有翼之暗开发项目（副本）／场景重看进度门控（QA254）

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`。

## 一句话状态（2026-12-25 · QA254）

修复手帐「场景重看」提前揭示：旋钮只列当前已达到日 × 地图可见地点 × 已出场角色；`scene_index_match` 拒未来日且未解锁条目继续匹配；地图「重看此处」按当前进度显隐并只在可重看时预选。已补 `tests_yyza.rpy` 定向用例；本机 `renpy.exe` 启动崩溃 `3221225477` 仍在，新增用例待可用环境实跑。

## 当前状态与基线

- 上一轮 QA253 已推送：`main f406cec5`／`public-full 68a77633`。
- 本轮改 `YYZA/game/data/scene_index.rpy`、`YYZA/game/tests_yyza.rpy`、`tools/flow_coverage_allowlist.json`（同步 scene_index 动态调用行号 :295-309／:302／:309，保持混合行尾 114 CRLF／70 LF）。
- 验证：定向检查 7 个 PASS（flow_coverage／estate_map／scene_semantics／ai_player_text／player_text_render／ai_slop_style／my_text_style）；纯 Python 断言逐日 1–7 选项与匹配门控通过；全量 closeout 见当天日志。
- 已知基线：本机 `renpy.exe` 启动/lint 崩溃 `3221225477`（既存环境问题）；`check_deps.py` 仍为唯一筛查器候选（可选包全环境缺失，未擅自装库）。

## 下一步（未获授权前⛔ 不动手）

1. **可用 Ren'Py 环境**：实跑 `python tools/run_yyza_tests.py yyza_smoke --timeout 120` 验证新增 `scene_replay_knobs_follow_current_day` 用例（本机崩溃未执行）。
2. **`check_deps.py`**：若要让 closeout 零 REVIEW，需主人批准安装缺失可选包（仅影响部分工具，非游戏运行）。
3. **`.trash/_retire_qa88_20261219`**：3.45GB 可逆暂存，按 60 天窗口保留，到期前不动。
