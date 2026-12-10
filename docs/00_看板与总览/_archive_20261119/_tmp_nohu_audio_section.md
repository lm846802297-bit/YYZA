## 八百五十六、《鸦》DLC 全篇音频系统建设（BGM／SFX／环境音 · 主人 m「全做，追求最高完整度」）

> 立项：主人 2026-10-25「鸦dlc要增加bgm和音效吗」→ 体检发现**音频面近乎空白** → 主人「全做，追求最高的完整度，可以新增音效和bgm，可以合成可以上网下载」。
> 蓝图：`docs/05_音频/鸦DLC_配乐蓝图_20261025.md`（逐章逐段配乐表，142 条 passage）
> 生成器：`tools/synth_nohu_audio.py`（程序化合成）｜`tools/apply_nohu_audio_cues.py`（埋点）｜`tools/measure_nohu_loudness.py`（响度测量）｜`tools/run_nohu_audio_probe.py`（真机验证驱动）

### 一、改造前实测缺口（取证）

| 项 | 改造前 | 改造后 |
| --- | ---: | ---: |
| `nohu_ch*.rpy` 内 `play_bg` 调用 | **5 处** | **139 处** |
| `MUSIC` 表 `nohu_` 前缀键 | **5 条** | **142 条** |
| `AMBIENCE_CALLS` 表 `nohu` 条目 | **0 条** | **44 条**（含 1 条显式 None） |
| `SFX_CALLS` 表 `nohu` 条目 | **0 条** | **17 条** |
| `CHAPTER_START_PASSES` 内 `nohu` | **0 条** | **26 条** |
| 鸦侧 `scene` 指令 | 374 条 / 61 个背景 | 不变（未动演出） |

🔴 **最严重的一处事故**：`play_bg` 语义＝「表外 passage 静默保持上一曲」⇒ 从 ch01 进村的 `nohu_village`（`bgm_gentle_morning`，晨光田园）起，到 ch26 终局前，玩家耳朵里始终是同一首晨光曲——**包括 ch23 樱花掐死啄雅的整段**（`nohu_ch23.rpy` 原作 L8153–L8183）。本轮已修复。

### 二、新增资产（40 个 · 全部自产零版权）

**为什么自作曲而不全下载**：项目既有 42 首 BGM 全是西洋哥特/华尔兹/圣咏（`bgm_hall_gothic`／`bgm_valse_gymnopedie`／`bgm_schubert_tod`），而鸦是日式村落·祭仪·湿气·人偶 ⇒ 直接复用会**让鸦听起来像有翼之暗主线**。故用 `tools/synth_nohu_audio.py` 以日本传统音阶（都节／平调子／琉球）程序化合成。

| 类 | 数量 | 落点 | 体积 |
| --- | ---: | --- | ---: |
| BGM | 29 | `YYZA/game/audio/bgm/bgm_nohu_*.ogg` | 9.4 MB |
| SFX | 7 | `YYZA/game/audio/sfx/sfx_{crow_cry,taiko_hit,hyoshigi,shoji_slide,snow_step,doll_creak,cicada}.wav` | 0.7 MB |
| 环境音 | 4 | `YYZA/game/audio/sfx/ambience_{cicada,night_insects,crowd_festival,water_well}.ogg` | 2.3 MB |

💾 **体积治理**：首版 40 个文件全为 WAV 共 **146 MB** ⇒ 转 Vorbis q5/q4 后 **13 MB**（同项目 589 个 ogg 惯例）；WAV 母版归档 `tools/_archive_nohu_wav_20261025/`（33 个，⛔ 未删，留作再编码源）。

### 三、🔴 频谱体检与母带修复（本轮最重要的一次自我纠错）

首版合成后做频谱分析（rfft 分频带能量占比），发现两类硬伤：

| 问题 | 实测 | 修法 |
| --- | --- | --- |
| **次低频堆积** | `death`／`shrine_far`／`ruin`／`confront_low` 的 <80Hz 占 **29~44%**，重心仅 298–374 Hz ⇒ 笔记本扬声器上「只听得到嗡嗡」 | 加 `master()`：IIR 二阶 Butterworth 高通 70Hz ＋ 按曲目做 200–250Hz 搁架衰减（`LOW_CUT` 表 12 条） |
| **中频缺失** | `funeral_rain` mid 仅 **3.7%**、`night_creep` **4.8%**（全是雨的 air 45%＋sub） | 补筝的中频旋律层；雨/虫噪声层降增益 |

⚠️ **踩坑记录（判据级）**：首版 `_hp_fast()` 用**频域**实现（rfft→乘幅频→irfft），实测**反而把 <80Hz 占比从 30% 抬到 70~90%**——零相位滤波去掉了相位关系，irfft 后低频重新堆积，且随后 peak 归一把它整体抬起来。⇒ 必须用**真 IIR**（有相位、有真实衰减斜率）。此坑已写进生成器 docstring。

修复后复测：`village_calm` mid 26.4%→**59.6%**、`shrine_far` <250Hz 62%→**44%**、`ruin` <250Hz 88%→**53%**、`funeral_rain` mid 3.7%→**18.6%**。

### 四、宪法红线在音频侧的落地

| 条 | 落地做法 | 取证 |
| --- | --- | --- |
| **C1** 玩家不亲手杀人 | ch23 E 掐杀段 `nohu_ch23_strangle` **MUSIC=None ＋ AMBIENCE=None**（完全静默）；⛔ 无任何交互反馈音 | 真机探针 `PASS(stop) nohu_ch23_strangle 期望静默 → 实际无在播` |
| **C8** 意象独白 | 鸦鸣 `sfx_crow_cry` **只作氛围**，⛔ 不作线索提示；`nohu_ch21_crows` 因原作该处乌鸦仅回忆、无独立场景而**注销死键** | `MUSIC`/`SFX_CALLS` 双向无残留 |
| **C17** 系统不得代劳推理 | 所有音效只描述已发生的现象，⛔ 不用「听到一声就该去看某处」的提示型音效 | 设计文档 §五 三条纪律 |

⭐ **C1 的静默理由写进代码注释**：音乐会把暴力审美化，本项目死亡演出法一贯走静（对照 `n1_wrong`／`accept_ending` 均为 None）。

### 五、真机验证（lint 看不见的部分）

⚠️ **本轮踩的第二个坑**：`renpy lint` 只做静态解析、**不执行** `play_bg()` 函数体 ⇒ 表里写了什么、文件在不在、run 起来会不会静默跳过，lint 一律看不见。故写 `_nohu_audio_probe.rpy` 实跑并回读 `renpy.music.get_playing()`。

跑通探针还需两个前提（否则 rc=0 且**零产物**，2026-10-25 实测）：
1. 必须设 `RENPY_SKIP_MAIN_MENU=1`，否则引擎停在主菜单、`start` 根本不执行；
2. 环境变量须经 `subprocess` 的 `env=` 精确传入（bash `export` 对 renpy.exe 不生效）；最终改用 `--warp game/_nohu_audio_probe.rpy:138` 直达。

**探针结果（RESULT=PASS）**：

| 项 | 读数 |
| --- | --- |
| MUSIC 逐段 | **PASS 140 ｜ 静默 PASS 2 ｜ FAIL 0** |
| AMBIENCE_CALLS | **PASS 44 ｜ FAIL 0** |
| SFX_CALLS 文件可加载 | **PASS 17 ｜ FAIL 0** |
| 关键段抽样对账 | 12 条全部「期望＝实际」（含 `nohu_ch23_strangle` 期望 None 实际 None） |

产物：`outputs/_nohu_audio_probe_result_20261025.txt`（14,804 字节）

### 六、响度统一

`tools/measure_nohu_loudness.py` 用同一把尺（`ffmpeg ebur128=peak=true`）量 40 个新文件，与 2026-10-25 全库快照拼成 `C:\yyza_vendor\audio_loudness_20261025c.md`，再喂 `gen_audio_levels.py --apply --measure <该文件>`：

- 测得 **720 个文件；入表 720 条**；`bgm_nohu_*` 29 条系数 0.412~0.989（拉到 -18 LUFS）
- 覆盖门禁 `gen_audio_levels.py --check` ⇒ **PASS 覆盖完整（143 个磁盘音频 ↔ 表一一对应）**
- ⚠️ `sfx_snow_step.wav` 只有 0.34s，短于 EBU R128 门限（0.4s）⇒ 集成响度测不出（-70 LUFS），**非音频损坏**（峰值 0.7、能量分布正常）

### 七、回归

| 项 | 读数 |
| --- | --- |
| `renpy.exe YYZA lint` | **rc=0，0 error 0 warning**（dialogue blocks 15,338 不变 ⇒ 零台词改动） |
| `run_checks.py --gate-only` | PASS 87 ｜ REVIEW 2 ｜ ENV 1 ｜ FAIL 11 |
| 基线（改动前同参数） | PASS 87 前后 ｜ FAIL **9** |

🔴 **新增 5 个 FAIL 逐条归属**（按判据 35kb 三重证伪）：

| 器 | 归属 | 证据 |
| --- | --- | --- |
| `check_write_guard.py` | **本轮引入 ⇒ 已修** | 我的 3 个新脚本用裸 `open` 写盘 ⇒ 改走 `wb_io.write_checked`，现 rc=0 |
| `check_encoding_guard.py` | **并行会话** | 报的是 `ctrl_check_voice_peak_budget.py`（mtime 10:17，晚于本轮起始），该器单独跑 PASS |
| `check_gen_drift.py` | **并行会话** | 漂移件＝`gen_memory_index`→MEMORY_DETAIL、`gen_cg_map`→cg 映射表，零 audio 字样 |
| `_verify_progress_doc.py` | **并行会话** | 漂移点全在 `coverage_matrix.rpy`／`fill_blank_puzzles.rpy`／`solution_proofs.rpy` |
| `check_draft_history_marks.py`／`check_my_text_style.py` | **并行会话** | 命中文件＝`d5_makkato.rpy`／`tests_yyza.rpy`／草案 `ch02_v2.md`，均主线文案 |
| （消失 3 个） | 并行会话推进 | `check_branches_reread`／`check_doc_vs_impl`／`check_eol_corruption` |

⇒ **本轮改动引入的门禁红灯：0 个**（唯一 1 个已当场修掉）。

### 八、已知局限（须主人裁定或后续）

1. **`YYZA/_archived_bak/script_bak_20261007_video/` 下有 12 个带 `.rpy` 后缀的旧脚本**，引擎会当第二份脚本载入 → `errors.txt` 报大量 line-id 重复（2026-10-25 07:03 既有，⛔ 非本轮引入）。**未动**（可能属并行会话的在途归档）。建议改为 `.rpy.bak` 后缀或移出 `game/`。
2. **新曲未经人耳听审**：本轮以频谱＋响度＋真机接线三重验证，但「好不好听」需主人实机试听。29 首曲子的音色全部是数学生成（无采样），风格接近但**不等于专业作曲**。
3. **CC0 下载通道已验证可用但未采用**：`opengameart.org` 实测可下载（`dark-shrine-loop`／`hot-springs-town` 等 CC0 日式曲目均 200），本轮因「要与主线 42 首明确区分」而全走自产；若主人想要更专业音色，可后续补入并在片尾登记授权。
4. **`tools/_archive_nohu_wav_20261025/`（33 个 WAV 母版，146 MB）**：留作再编码源，按文件存放规范 >7d 且无引用可归档。
