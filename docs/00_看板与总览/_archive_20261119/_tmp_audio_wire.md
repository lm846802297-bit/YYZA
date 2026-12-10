## <auto>、听觉推理补接线（#6 假绿机制复活 · 纯演出不投手帐）

**改动文件**：`YYZA/game/systems/audio_reasoning.rpy`（单文件，实测增量 +166/−46；`d7_church.rpy` 零改动）。

### 改了什么
- `AudioReasoningScene.__init__`：加顺走时钟字段（`current_cue`／`is_paused`／`marking`／`mark_cue_id`／`sel_room`／`sel_time`／`time_ticks`）。标记状态**存对象上**，不存屏内 `default`。
- `get_cues_at_time`：段边界向前含 3 秒宽限（标记窗口）。
- `mark_cue`：🔴 **去掉 `add_clue`，改纯演出**（主人裁定甲）——答对只推进叙事，H10–H13 手帐全靠各自主线来源，audio 不设第二通道（避 C-10/C-3 高危面 + 双来源混乱），`check()` 仍返回布尔。
- `init python` 新增 6 个模块函数：`_audio_seconds_to_clock`／`_audio_advance_clock`／`_audio_begin_mark`／`_audio_pick_room`／`_audio_pick_time`／`_audio_confirm_mark`／`hide_audio_reasoning`。
- 屏 `audio_reasoning_screen`：顺走时钟 timer（1s repeat）、离散刻度时间条、房间可点热点、三按钮改造（⏸ 暂停=我要标记／✔ 确认标记／结束回溯→安全回收）、ESC→`hide_audio_reasoning`。刻度集 `[5,10,…,90]` 含全部 `correct_time`（10/25/45/60）⇒ 严格相等判定有解。

### 本轮纠错（三条，均已实测取证后公开撤回原结论）
1. **"H10 永久锁死"论被推翻**：H10 由 `d4_sizuma.rpy:1039` 开棺演出主线保证、R06（`clues.rpy:135` `prerequisite_h=["H05","H10"]`）不会因 audio 答错锁死。四条奖励 H10/H11/H13 各有 d4:1039／d5:677／d7:1244 主线来源、H12 有勘验屏 `hs_h12`（`investigation_sites.rpy:174`）并行来源 ⇒ **无一条是唯一来源**，兜底挂点（原计划改 `d7_church.rpy:629`）撤销。
2. **屏内 `default` + `global` 静默失效**：`Function(action)` 拿不到屏局部变量 ⇒ 标记三步发不出（skill §14 静默失败族）。改存 `current_audio_scene` 对象字段。
3. **`_audio_advance_clock` 段边界自相矛盾**：原写法下段只走 1 tick 即 `+2` 越界清 `current_cue`、之后 `later` 只找严格大于的段 ⇒ **卡死不走表**。重写为「时间只逐秒前进；`current_cue` 非空时越过段窗+宽限才清；空时若落在某段窗内则接管」+ duration 封顶收尾。

### 怎么验证（skill §9 双验证门 + 阳性对照）
- `renpy.exe "YYZA/game" lint` rc=0（`lint report, generated at:` 出现）；`renpy.exe "YYZA/game" quit` init python 无 traceback（改动全在 `init python`，lint 盲区已补验）。
- Python 复刻盘上真实 `check()`／刻度／段窗逻辑跑阳性对照：c1 对 True／错房 False／错刻度 False／c4 对 True；段标记窗 c10=t10–15、c25=25–30、c45=45–50、c60=60–65；时钟封顶 90 不越界、播放中无停滞、播完 `is_playing=False`。
- 行尾：`edit_file` 三次把 LF 漂成 CRLF（判据 35ug 坑），逐次无损归一回 LF；`crlf 0／lf 422`、U+FFFD 0。

### 回归读数
- `check_gen_drift`：无漂移 19／有漂移 0／崩溃 0 ✅。
- `run_checks --gate-only` 2 处红灯 + 1 处 rc=3 **均非本轮引入**（35lt/35st 归属）：`check_my_text_style` FAIL 归 `z_scene_replay_labels.rpy`（14.4h 前改、非本轮）；`check_gen_drift`「产物在途」归 `MEMORY_DETAIL.md` 并行在途；`check_spr_tone_consistency` rc=3 缺 cv2/numpy/Pillow 属 ENV 不计 FAIL。**我的 `audio_reasoning.rpy` 不在任何违规名单**（grep 核过 text_style 归属只指 z_scene）。

### 已知风险
- 未跑真机探针（需 Ren'Py SDK 真机加载器），工程验证到 lint + init python + 逻辑复刻层；段窗时序在真机的 timer 驱动节奏未实测。
- 旧 `.bak_#6audio` 备份保留（含原始 302 行 LF 版），回滚可用。

### 下一步建议
- 真机探针验证三步标记 + overlay 回收（`start_audio_reasoning`→屏显→`hide_audio_reasoning`→屏隐 + `current_audio_scene is None`），复用 splashscreen 门控范式（skill §16 第 8 条 / §22）。
- #3 结案后果（P2，须先做 C-10 角色在世核对）；#5 两视图（P3，最轻可单席）。
