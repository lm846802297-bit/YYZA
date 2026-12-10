# 音频资产诊断报告（自动生成）

> 生成时间：2026-11-18 20:28 · 工具：tools/audio_diagnostics.py v2.0（ffmpeg 全库）
> 报告路径：`docs/03_质检与审计/_audio_diagnostics_latest.md` · 门禁：`--loudness-gate`

## 一、wav 明细（v1.0 口径 · 近似 LUFS ±2 LU）

| 类别 | 文件 | 用途 | 时长 | 峰值 dBFS | RMS dBFS | 近似 LUFS | 首尾接缝 dBFS |
|---|---|---|---|---|---|---|---|
| UI 音 | `sfx_click.wav` | 按钮点击 | 0.09s | -2.9 | -15.0 | -15.4 | -22.4 / -22.4 |
| UI 音 | `sfx_hover.wav` | 菜单悬停 | 0.05s | -7.4 | -18.7 | -18.6 | -28.7 / -28.7 |
| UI 音 | `sfx_chapter_start.wav` | 章节开始提示 | 1.00s | -3.1 | -15.4 | -16.2 | -13.8 / -17.7 |
| UI 音 | `sfx_ending_reveal.wav` | 结局揭示 | 2.20s | -2.2 | -13.7 | -15.2 | -8.2 / -32.4 |
| 剧情 SFX | `sfx_slash.wav` | 斩撃 | 0.50s | -2.3 | -16.3 | -17.6 | -16.3 / -16.3 |
| 剧情 SFX | `sfx_blood.wav` | 血液 | 0.55s | -2.2 | -13.6 | -20.9 | -13.2 / -14.9 |
| 剧情 SFX | `sfx_blood_drop.wav` | 血滴 | 0.35s | -2.4 | -19.2 | -19.6 | -20.7 / -20.7 |
| 剧情 SFX | `sfx_blood_splash.wav` | 血溅 | 0.60s | -2.2 | -20.1 | -22.5 | -19.3 / -25.8 |
| 剧情 SFX | `sfx_chain.wav` | 铁链 | 1.00s | -3.6 | -18.7 | -19.5 | -18.3 / -19.1 |
| 剧情 SFX | `sfx_candle.wav` | 蜡烛火苗 | 2.20s | -8.4 | -25.8 | -27.4 | -24.9 / -27.5 |
| 剧情 SFX | `sfx_lock.wav` | 上锁 | 0.20s | -3.6 | -16.7 | -16.6 | -20.7 / -20.7 |
| 剧情 SFX | `sfx_footsteps_stone.wav` | 石阶脚步 | 0.28s | -2.3 | -19.8 | -24.1 | -22.3 / -22.3 |
| 剧情 SFX | `sfx_doorbell.wav` | 门铃 | 1.10s | -2.2 | -14.4 | -15.4 | -14.7 / -20.6 |
| 环境层 | `ambience_wind.wav` | 风（30s 循环） | 30.00s | -11.3 | -27.2 | -29.5 | -38.5 / -36.2 |
| 环境层 | `ambience_rain.wav` | 雨（30s 循环） | 30.00s | -16.6 | -29.0 | -30.0 | -39.0 / -39.1 |
| 环境层 | `ambience_heartbeat.wav` | 心跳（4s 循环） | 5.00s | -3.4 | -18.3 | -24.0 | -120.0 / -120.0 |
| 环境层 | `ambience_footsteps.wav` | 脚步（24s 稀疏） | 24.00s | -2.2 | -25.6 | -25.0 | -47.4 / -120.0 |

## 二、全库响度（ffmpeg EBU R128 · 真峰值）

- 扫描根：`YYZA/game/audio` · 音频 **760** 个 · 可测 **751** ／ 不可测 **9**
- 全库集成响度：min **-45.8** ／ 中位 **-18.1** ／ max **-10.3** LUFS（极差 35.5 dB）
- 真峰值 >0 dBTP：**138** 个（本轮只报不改）

| 族 | 文件数 | 可测 | min LUFS | 中位 | max LUFS | 极差 dB | 阈值 dB | 判定 | 真峰值>0 |
|---|---|---|---|---|---|---|---|---|---|
| voice | 613 | 611 | -23.2 | -18.1 | -15.3 | 7.9 | 12.0 | OK | 122 |
| bgm | 71 | 71 | -28.2 | -17.9 | -10.3 | 17.9 | 12.0 | 🔴 超阈值 +5.9 dB | 7 |
| sfx | 61 | 55 | -45.8 | -19.8 | -11.1 | 34.7 | 30.0 | 🔴 超阈值 +4.7 dB | 9 |
| ambience | 12 | 12 | -27.2 | -23.3 | -13.9 | 13.3 | 30.0 | OK | 0 |
| other | 3 | 2 | -15.2 | -14.3 | -13.4 | 1.8 | 30.0 | OK | 0 |

> 极差 ＝ 族内「最响 - 最轻」，阈值见 `tools/audio_diagnostics.py` 的 `DEFAULT_SPREAD_DB`（可用 `--spread-threshold` 覆盖）。voice 12 dB／bgm 12 dB／sfx·ambience·other 30 dB。
> ⚠️ bgm／sfx／ambience 当前超阈值属**已知项**（本轮不重修音频 ⇒ 登记为「已知红/候选」，判据 35km：存量恒红不挂 gate、降 screen 交人工）；逐文件读数见 §2.3。

### 2.1 不可测文件（9，时长过短或近静音）


- `sfx/sfx_blood_drop.wav` —— 响度低于 -69 LUFS（近静音/过短）
- `sfx/sfx_click.wav` —— 响度低于 -69 LUFS（近静音/过短）
- `sfx/sfx_footsteps_stone.wav` —— 响度低于 -69 LUFS（近静音/过短）
- `sfx/sfx_hover.wav` —— 响度低于 -69 LUFS（近静音/过短）
- `sfx/sfx_lock.wav` —— 响度低于 -69 LUFS（近静音/过短）
- `sfx/sfx_snow_step.wav` —— 响度低于 -69 LUFS（近静音/过短）
- `sfx/thud.wav` —— 响度低于 -69 LUFS（近静音/过短）
- `voice/makkato/makkato_379.ogg` —— 响度低于 -69 LUFS（近静音/过短）
- `voice/makkato/makkato_557.ogg` —— 响度低于 -69 LUFS（近静音/过短）

### 2.2 真峰值 >0 dBTP（138 个，越满刻度＝真实削波风险）


- `sfx/pfx_ink_splash.wav` —— +3.0 dBTP
- `bgm/bgm_twins_creepy.mp3` —— +1.3 dBTP
- `sfx/sfx_water.ogg` —— +1.2 dBTP
- `voice/makkato/makkato_278.ogg` —— +0.9 dBTP
- `bgm/bgm_dark_branch.mp3` —— +0.7 dBTP
- `voice/makkato/makkato_091.ogg` —— +0.7 dBTP
- `voice/makkato/makkato_084.ogg` —— +0.6 dBTP
- `voice/makkato/makkato_094.ogg` —— +0.6 dBTP
- `voice/makkato/makkato_123.ogg` —— +0.6 dBTP
- `voice/makkato/makkato_314.ogg` —— +0.6 dBTP
- `voice/makkato/makkato_342.ogg` —— +0.6 dBTP
- `bgm/bgm_hall_gothic.mp3` —— +0.5 dBTP
- `bgm/bgm_schubert_tod.ogg` —— +0.5 dBTP
- `voice/makkato/makkato_090.ogg` —— +0.5 dBTP
- `voice/makkato/makkato_137.ogg` —— +0.5 dBTP
- `voice/makkato/makkato_152.ogg` —— +0.5 dBTP
- `voice/makkato/makkato_154.ogg` —— +0.5 dBTP
- `voice/makkato/makkato_172.ogg` —— +0.5 dBTP
- `voice/makkato/makkato_345.ogg` —— +0.5 dBTP
- `voice/makkato/makkato_406.ogg` —— +0.5 dBTP
- `voice/makkato/makkato_582.ogg` —— +0.5 dBTP
- `bgm/bgm_dawn.mp3` —— +0.4 dBTP
- `bgm/bgm_nohu_dread.ogg` —— +0.4 dBTP
- `sfx/pfx_candle_light.wav` —— +0.4 dBTP
- `sfx/pfx_page_flip.wav` —— +0.4 dBTP
- `sfx/pfx_stamp_drop.wav` —— +0.4 dBTP
- `voice/makkato/makkato_030.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_043.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_075.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_078.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_098.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_116.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_153.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_169.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_180.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_300.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_303.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_330.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_356.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_420.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_433.ogg` —— +0.4 dBTP
- `voice/makkato/makkato_463.ogg` —— +0.4 dBTP
- `bgm/bgm_nohu_kagura.ogg` —— +0.3 dBTP
- `sfx/sfx_shoji_slide.wav` —— +0.3 dBTP
- `sfx/sfx_whisper.mp3` —— +0.3 dBTP
- `voice/makkato/makkato_034.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_047.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_070.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_076.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_081.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_113.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_118.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_133.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_139.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_162.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_232.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_233.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_245.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_302.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_305.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_350.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_361.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_363.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_374.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_400.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_401.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_403.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_436.ogg` —— +0.3 dBTP
- `voice/makkato/makkato_491.ogg` —— +0.3 dBTP
- `sfx/sfx_musicbox_lullaby.mp3` —— +0.2 dBTP
- `voice/makkato/makkato_079.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_082.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_093.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_103.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_110.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_117.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_120.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_124.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_145.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_146.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_156.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_161.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_174.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_209.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_231.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_240.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_252.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_313.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_318.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_333.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_340.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_343.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_347.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_366.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_396.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_414.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_447.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_458.ogg` —— +0.2 dBTP
- `voice/makkato/makkato_471.ogg` —— +0.2 dBTP
- `sfx/sfx_glass_break.wav` —— +0.1 dBTP
- `voice/makkato/makkato_017.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_038.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_040.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_044.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_051.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_068.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_069.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_083.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_086.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_088.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_092.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_096.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_097.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_111.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_126.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_130.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_142.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_155.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_163.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_165.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_168.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_170.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_175.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_177.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_281.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_299.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_301.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_309.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_349.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_352.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_369.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_382.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_410.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_417.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_424.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_427.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_461.ogg` —— +0.1 dBTP
- `voice/makkato/makkato_605.ogg` —— +0.1 dBTP

### 2.3 逐文件明细（全库 760 个）

| 族 | 文件 | 时长 s | 集成 LUFS | 真峰值 dBTP | 备注 |
|---|---|---|---|---|---|
| voice | `voice/makkato/makkato_001.ogg` | 2.48 | -18.6 | -0.6 | - |
| voice | `voice/makkato/makkato_001.wav` | 2.47 | -19.1 | -1.5 | - |
| voice | `voice/makkato/makkato_001_44k.wav` | 2.47 | -19.1 | -1.5 | - |
| voice | `voice/makkato/makkato_002.ogg` | 1.43 | -18.4 | -4.8 | - |
| voice | `voice/makkato/makkato_003.ogg` | 4.32 | -18.5 | -2.3 | - |
| voice | `voice/makkato/makkato_004.ogg` | 5.04 | -17.5 | -1.4 | - |
| voice | `voice/makkato/makkato_005.ogg` | 2.38 | -18.4 | -1.2 | - |
| voice | `voice/makkato/makkato_006.ogg` | 2.52 | -18.8 | -2.2 | - |
| voice | `voice/makkato/makkato_007.ogg` | 0.63 | -18.8 | -8.0 | - |
| voice | `voice/makkato/makkato_008.ogg` | 1.99 | -18.6 | -1.5 | - |
| voice | `voice/makkato/makkato_009.ogg` | 7.29 | -17.7 | -0.6 | - |
| voice | `voice/makkato/makkato_010.ogg` | 2.02 | -19.5 | -3.0 | - |
| voice | `voice/makkato/makkato_011.ogg` | 3.96 | -17.7 | -1.5 | - |
| voice | `voice/makkato/makkato_012.ogg` | 3.18 | -18.9 | -2.3 | - |
| voice | `voice/makkato/makkato_013.ogg` | 6.21 | -18.0 | -1.4 | - |
| voice | `voice/makkato/makkato_014.ogg` | 5.12 | -17.6 | -0.3 | - |
| voice | `voice/makkato/makkato_015.ogg` | 5.96 | -17.6 | -1.0 | - |
| voice | `voice/makkato/makkato_016.ogg` | 3.40 | -19.0 | -2.9 | - |
| voice | `voice/makkato/makkato_017.ogg` | 9.75 | -17.4 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_018.ogg` | 3.42 | -19.6 | -1.6 | - |
| voice | `voice/makkato/makkato_019.ogg` | 2.16 | -17.3 | -3.7 | - |
| voice | `voice/makkato/makkato_020.ogg` | 6.23 | -17.0 | -0.8 | - |
| voice | `voice/makkato/makkato_021.ogg` | 2.10 | -18.0 | -1.7 | - |
| voice | `voice/makkato/makkato_022.ogg` | 2.54 | -19.3 | -0.7 | - |
| voice | `voice/makkato/makkato_023.ogg` | 1.86 | -19.4 | -3.0 | - |
| voice | `voice/makkato/makkato_024.ogg` | 0.60 | -17.4 | -2.7 | - |
| voice | `voice/makkato/makkato_025.ogg` | 0.57 | -17.4 | -5.3 | - |
| voice | `voice/makkato/makkato_026.ogg` | 1.30 | -17.6 | -1.9 | - |
| voice | `voice/makkato/makkato_027.ogg` | 3.52 | -17.7 | -1.7 | - |
| voice | `voice/makkato/makkato_028.ogg` | 3.44 | -18.0 | -1.4 | - |
| voice | `voice/makkato/makkato_029.ogg` | 3.04 | -17.2 | -1.0 | - |
| voice | `voice/makkato/makkato_030.ogg` | 3.85 | -17.9 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_031.ogg` | 1.72 | -17.5 | +0.0 | - |
| voice | `voice/makkato/makkato_032.ogg` | 0.91 | -18.6 | -3.8 | - |
| voice | `voice/makkato/makkato_033.ogg` | 1.30 | -17.7 | -2.2 | - |
| voice | `voice/makkato/makkato_034.ogg` | 13.18 | -17.2 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_035.ogg` | 3.85 | -17.6 | -1.2 | - |
| voice | `voice/makkato/makkato_036.ogg` | 4.92 | -18.2 | -0.6 | - |
| voice | `voice/makkato/makkato_037.ogg` | 2.79 | -19.2 | -1.1 | - |
| voice | `voice/makkato/makkato_038.ogg` | 4.14 | -16.5 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_039.ogg` | 0.96 | -16.5 | -1.0 | - |
| voice | `voice/makkato/makkato_040.ogg` | 4.92 | -18.4 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_041.ogg` | 3.51 | -18.8 | -1.7 | - |
| voice | `voice/makkato/makkato_042.ogg` | 4.98 | -17.6 | -0.1 | - |
| voice | `voice/makkato/makkato_043.ogg` | 6.40 | -16.4 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_044.ogg` | 8.12 | -17.4 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_045.ogg` | 3.98 | -17.2 | -1.2 | - |
| voice | `voice/makkato/makkato_046.ogg` | 8.43 | -16.4 | -0.1 | - |
| voice | `voice/makkato/makkato_047.ogg` | 10.19 | -16.4 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_048.ogg` | 2.57 | -18.2 | -2.5 | - |
| voice | `voice/makkato/makkato_049.ogg` | 5.06 | -18.2 | -2.0 | - |
| voice | `voice/makkato/makkato_050.ogg` | 7.84 | -18.1 | -1.1 | - |
| voice | `voice/makkato/makkato_051.ogg` | 2.40 | -18.5 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_052.ogg` | 7.92 | -16.9 | -0.0 | - |
| voice | `voice/makkato/makkato_053.ogg` | 7.23 | -17.5 | -1.0 | - |
| voice | `voice/makkato/makkato_054.ogg` | 3.78 | -17.8 | -2.1 | - |
| voice | `voice/makkato/makkato_055.ogg` | 1.38 | -17.6 | -0.7 | - |
| voice | `voice/makkato/makkato_056.ogg` | 1.71 | -18.3 | +0.0 | - |
| voice | `voice/makkato/makkato_057.ogg` | 3.12 | -17.0 | -1.8 | - |
| voice | `voice/makkato/makkato_058.ogg` | 2.52 | -18.0 | -0.1 | - |
| voice | `voice/makkato/makkato_059.ogg` | 3.04 | -18.4 | -1.6 | - |
| voice | `voice/makkato/makkato_060.ogg` | 0.55 | -19.0 | -5.0 | - |
| voice | `voice/makkato/makkato_061.ogg` | 3.94 | -18.0 | -1.6 | - |
| voice | `voice/makkato/makkato_062.ogg` | 4.78 | -17.3 | -0.4 | - |
| voice | `voice/makkato/makkato_063.ogg` | 3.65 | -18.3 | -1.7 | - |
| voice | `voice/makkato/makkato_064.ogg` | 0.68 | -20.0 | -7.7 | - |
| voice | `voice/makkato/makkato_065.ogg` | 0.72 | -17.4 | -5.4 | - |
| voice | `voice/makkato/makkato_066.ogg` | 0.65 | -18.4 | -5.8 | - |
| voice | `voice/makkato/makkato_067.ogg` | 1.52 | -18.3 | -1.9 | - |
| voice | `voice/makkato/makkato_068.ogg` | 3.88 | -16.4 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_069.ogg` | 6.56 | -17.2 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_070.ogg` | 4.04 | -17.0 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_071.ogg` | 8.29 | -16.8 | -0.0 | - |
| voice | `voice/makkato/makkato_072.ogg` | 3.52 | -18.7 | -2.2 | - |
| voice | `voice/makkato/makkato_073.ogg` | 2.32 | -18.6 | -2.3 | - |
| voice | `voice/makkato/makkato_074.ogg` | 4.38 | -17.1 | -0.7 | - |
| voice | `voice/makkato/makkato_075.ogg` | 4.54 | -17.1 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_076.ogg` | 8.84 | -17.9 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_077.ogg` | 5.82 | -16.6 | -1.4 | - |
| voice | `voice/makkato/makkato_078.ogg` | 7.26 | -16.5 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_079.ogg` | 6.43 | -16.8 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_080.ogg` | 8.70 | -17.1 | -1.6 | - |
| voice | `voice/makkato/makkato_081.ogg` | 9.11 | -16.4 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_082.ogg` | 6.90 | -17.3 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_083.ogg` | 6.26 | -16.7 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_084.ogg` | 5.12 | -16.7 | +0.6 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_085.ogg` | 7.73 | -16.8 | -0.2 | - |
| voice | `voice/makkato/makkato_086.ogg` | 6.93 | -16.0 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_087.ogg` | 6.06 | -17.2 | -1.4 | - |
| voice | `voice/makkato/makkato_088.ogg` | 11.00 | -17.5 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_089.ogg` | 7.78 | -18.8 | -0.3 | - |
| voice | `voice/makkato/makkato_090.ogg` | 8.48 | -16.8 | +0.5 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_091.ogg` | 10.23 | -17.8 | +0.7 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_092.ogg` | 6.71 | -18.1 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_093.ogg` | 4.12 | -17.2 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_094.ogg` | 5.48 | -16.8 | +0.6 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_095.ogg` | 7.93 | -17.4 | -0.7 | - |
| voice | `voice/makkato/makkato_096.ogg` | 7.53 | -18.3 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_097.ogg` | 9.43 | -17.0 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_098.ogg` | 5.18 | -17.6 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_099.ogg` | 7.34 | -18.3 | -1.6 | - |
| voice | `voice/makkato/makkato_100.ogg` | 6.48 | -18.6 | -2.2 | - |
| voice | `voice/makkato/makkato_101.ogg` | 0.55 | -16.5 | -4.8 | - |
| voice | `voice/makkato/makkato_102.ogg` | 3.74 | -18.9 | -1.0 | - |
| voice | `voice/makkato/makkato_103.ogg` | 8.48 | -17.3 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_104.ogg` | 7.48 | -17.4 | -0.2 | - |
| voice | `voice/makkato/makkato_105.ogg` | 5.06 | -19.6 | -1.0 | - |
| voice | `voice/makkato/makkato_106.ogg` | 7.64 | -17.0 | -1.6 | - |
| voice | `voice/makkato/makkato_107.ogg` | 0.79 | -17.7 | -3.9 | - |
| voice | `voice/makkato/makkato_108.ogg` | 2.68 | -18.5 | -2.9 | - |
| voice | `voice/makkato/makkato_109.ogg` | 3.58 | -17.1 | -2.6 | - |
| voice | `voice/makkato/makkato_110.ogg` | 3.60 | -16.4 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_111.ogg` | 5.42 | -16.7 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_112.ogg` | 7.00 | -17.9 | -1.2 | - |
| voice | `voice/makkato/makkato_113.ogg` | 6.34 | -16.4 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_114.ogg` | 3.58 | -17.8 | -2.5 | - |
| voice | `voice/makkato/makkato_115.ogg` | 4.24 | -16.7 | -1.3 | - |
| voice | `voice/makkato/makkato_116.ogg` | 9.09 | -15.7 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_117.ogg` | 8.53 | -17.2 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_118.ogg` | 5.85 | -17.2 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_119.ogg` | 6.76 | -17.1 | -1.3 | - |
| voice | `voice/makkato/makkato_120.ogg` | 5.56 | -17.4 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_121.ogg` | 10.59 | -17.5 | -1.0 | - |
| voice | `voice/makkato/makkato_122.ogg` | 3.68 | -18.6 | -0.4 | - |
| voice | `voice/makkato/makkato_123.ogg` | 6.57 | -16.7 | +0.6 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_124.ogg` | 8.43 | -16.8 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_125.ogg` | 3.36 | -18.2 | -0.9 | - |
| voice | `voice/makkato/makkato_126.ogg` | 3.54 | -17.8 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_127.ogg` | 6.68 | -17.5 | -2.4 | - |
| voice | `voice/makkato/makkato_128.ogg` | 5.85 | -17.9 | -0.5 | - |
| voice | `voice/makkato/makkato_129.ogg` | 3.16 | -18.2 | -2.0 | - |
| voice | `voice/makkato/makkato_130.ogg` | 6.64 | -16.6 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_131.ogg` | 8.67 | -17.6 | -0.7 | - |
| voice | `voice/makkato/makkato_132.ogg` | 3.18 | -17.2 | -2.9 | - |
| voice | `voice/makkato/makkato_133.ogg` | 5.21 | -17.2 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_134.ogg` | 3.56 | -18.6 | -1.3 | - |
| voice | `voice/makkato/makkato_135.ogg` | 8.67 | -16.5 | -0.7 | - |
| voice | `voice/makkato/makkato_136.ogg` | 6.70 | -17.3 | -0.7 | - |
| voice | `voice/makkato/makkato_137.ogg` | 6.51 | -17.8 | +0.5 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_138.ogg` | 8.12 | -18.1 | -0.0 | - |
| voice | `voice/makkato/makkato_139.ogg` | 8.73 | -16.9 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_140.ogg` | 4.46 | -17.4 | -0.0 | - |
| voice | `voice/makkato/makkato_141.ogg` | 8.75 | -17.0 | +0.0 | - |
| voice | `voice/makkato/makkato_142.ogg` | 5.68 | -17.7 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_143.ogg` | 6.20 | -17.0 | -0.3 | - |
| voice | `voice/makkato/makkato_144.ogg` | 7.06 | -18.2 | -1.2 | - |
| voice | `voice/makkato/makkato_145.ogg` | 5.85 | -17.3 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_146.ogg` | 4.62 | -16.7 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_147.ogg` | 2.04 | -19.3 | -3.3 | - |
| voice | `voice/makkato/makkato_148.ogg` | 6.59 | -17.2 | -0.1 | - |
| voice | `voice/makkato/makkato_149.ogg` | 5.10 | -18.9 | -3.2 | - |
| voice | `voice/makkato/makkato_150.ogg` | 4.28 | -17.7 | -1.0 | - |
| voice | `voice/makkato/makkato_151.ogg` | 10.53 | -16.7 | -0.4 | - |
| voice | `voice/makkato/makkato_152.ogg` | 7.35 | -16.9 | +0.5 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_153.ogg` | 7.17 | -17.5 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_154.ogg` | 10.01 | -16.6 | +0.5 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_155.ogg` | 10.33 | -17.0 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_156.ogg` | 2.46 | -17.8 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_157.ogg` | 9.01 | -17.5 | -0.6 | - |
| voice | `voice/makkato/makkato_158.ogg` | 6.84 | -17.2 | -0.8 | - |
| voice | `voice/makkato/makkato_159.ogg` | 5.06 | -18.2 | -0.3 | - |
| voice | `voice/makkato/makkato_160.ogg` | 4.44 | -16.8 | -0.7 | - |
| voice | `voice/makkato/makkato_161.ogg` | 10.11 | -16.0 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_162.ogg` | 7.50 | -17.8 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_163.ogg` | 7.26 | -17.0 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_164.ogg` | 2.08 | -19.2 | -3.4 | - |
| voice | `voice/makkato/makkato_165.ogg` | 7.89 | -17.2 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_166.ogg` | 9.47 | -16.6 | -1.2 | - |
| voice | `voice/makkato/makkato_167.ogg` | 5.21 | -17.8 | -0.8 | - |
| voice | `voice/makkato/makkato_168.ogg` | 7.26 | -17.5 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_169.ogg` | 9.83 | -16.2 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_170.ogg` | 6.20 | -17.4 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_171.ogg` | 4.56 | -17.9 | -1.8 | - |
| voice | `voice/makkato/makkato_172.ogg` | 7.87 | -15.3 | +0.5 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_173.ogg` | 8.95 | -18.5 | -0.9 | - |
| voice | `voice/makkato/makkato_174.ogg` | 9.61 | -17.3 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_175.ogg` | 6.54 | -17.8 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_176.ogg` | 2.08 | -19.6 | -3.0 | - |
| voice | `voice/makkato/makkato_177.ogg` | 2.54 | -16.8 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_178.ogg` | 0.51 | -18.8 | -3.5 | - |
| voice | `voice/makkato/makkato_179.ogg` | 0.74 | -18.1 | -6.9 | - |
| voice | `voice/makkato/makkato_180.ogg` | 10.25 | -16.3 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_181.ogg` | 1.99 | -17.7 | -4.0 | - |
| voice | `voice/makkato/makkato_182.ogg` | 4.93 | -17.2 | -1.2 | - |
| voice | `voice/makkato/makkato_183.ogg` | 0.63 | -18.4 | -5.3 | - |
| voice | `voice/makkato/makkato_184.ogg` | 0.71 | -18.5 | -2.2 | - |
| voice | `voice/makkato/makkato_185.ogg` | 1.46 | -23.2 | -10.0 | - |
| voice | `voice/makkato/makkato_186.ogg` | 0.86 | -18.5 | -3.4 | - |
| voice | `voice/makkato/makkato_187.ogg` | 2.88 | -18.4 | -2.5 | - |
| voice | `voice/makkato/makkato_188.ogg` | 0.52 | -18.6 | -4.8 | - |
| voice | `voice/makkato/makkato_189.ogg` | 1.04 | -19.0 | -1.8 | - |
| voice | `voice/makkato/makkato_190.ogg` | 0.74 | -18.7 | -3.0 | - |
| voice | `voice/makkato/makkato_191.ogg` | 1.63 | -19.6 | -4.1 | - |
| voice | `voice/makkato/makkato_192.ogg` | 2.66 | -18.2 | -3.0 | - |
| voice | `voice/makkato/makkato_193.ogg` | 0.80 | -18.1 | -2.7 | - |
| voice | `voice/makkato/makkato_194.ogg` | 5.71 | -19.3 | -2.3 | - |
| voice | `voice/makkato/makkato_195.ogg` | 0.82 | -19.2 | -3.6 | - |
| voice | `voice/makkato/makkato_196.ogg` | 1.90 | -16.4 | -1.9 | - |
| voice | `voice/makkato/makkato_197.ogg` | 2.16 | -18.6 | -4.1 | - |
| voice | `voice/makkato/makkato_198.ogg` | 1.71 | -17.4 | -3.4 | - |
| voice | `voice/makkato/makkato_199.ogg` | 4.20 | -18.2 | -1.0 | - |
| voice | `voice/makkato/makkato_200.ogg` | 2.29 | -17.3 | -2.2 | - |
| voice | `voice/makkato/makkato_201.ogg` | 4.56 | -17.9 | -0.8 | - |
| voice | `voice/makkato/makkato_202.ogg` | 2.98 | -19.0 | -2.0 | - |
| voice | `voice/makkato/makkato_203.ogg` | 3.44 | -19.5 | -2.0 | - |
| voice | `voice/makkato/makkato_204.ogg` | 1.66 | -18.1 | -2.5 | - |
| voice | `voice/makkato/makkato_205.ogg` | 1.40 | -18.6 | -2.9 | - |
| voice | `voice/makkato/makkato_206.ogg` | 5.20 | -18.1 | -0.9 | - |
| voice | `voice/makkato/makkato_207.ogg` | 2.46 | -18.9 | -0.9 | - |
| voice | `voice/makkato/makkato_208.ogg` | 1.27 | -18.1 | -2.4 | - |
| voice | `voice/makkato/makkato_209.ogg` | 3.90 | -17.8 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_210.ogg` | 3.88 | -18.1 | -0.1 | - |
| voice | `voice/makkato/makkato_211.ogg` | 4.10 | -18.5 | -0.8 | - |
| voice | `voice/makkato/makkato_212.ogg` | 3.80 | -19.7 | -2.7 | - |
| voice | `voice/makkato/makkato_213.ogg` | 1.96 | -19.6 | -3.8 | - |
| voice | `voice/makkato/makkato_214.ogg` | 1.44 | -18.8 | -1.1 | - |
| voice | `voice/makkato/makkato_215.ogg` | 1.60 | -17.8 | -2.0 | - |
| voice | `voice/makkato/makkato_216.ogg` | 2.52 | -19.4 | -1.7 | - |
| voice | `voice/makkato/makkato_217.ogg` | 2.44 | -19.7 | -3.7 | - |
| voice | `voice/makkato/makkato_218.ogg` | 1.13 | -17.7 | -2.5 | - |
| voice | `voice/makkato/makkato_219.ogg` | 0.72 | -18.7 | -5.7 | - |
| voice | `voice/makkato/makkato_220.ogg` | 3.82 | -17.7 | -1.6 | - |
| voice | `voice/makkato/makkato_221.ogg` | 1.29 | -17.5 | -4.6 | - |
| voice | `voice/makkato/makkato_222.ogg` | 2.32 | -18.1 | -2.0 | - |
| voice | `voice/makkato/makkato_223.ogg` | 5.28 | -18.1 | -1.1 | - |
| voice | `voice/makkato/makkato_224.ogg` | 1.60 | -18.4 | -3.2 | - |
| voice | `voice/makkato/makkato_225.ogg` | 1.01 | -18.0 | -3.3 | - |
| voice | `voice/makkato/makkato_226.ogg` | 1.46 | -18.6 | -1.1 | - |
| voice | `voice/makkato/makkato_227.ogg` | 2.93 | -17.8 | -0.9 | - |
| voice | `voice/makkato/makkato_228.ogg` | 2.93 | -18.1 | -2.3 | - |
| voice | `voice/makkato/makkato_229.ogg` | 0.66 | -18.4 | -6.5 | - |
| voice | `voice/makkato/makkato_230.ogg` | 5.50 | -18.0 | -0.4 | - |
| voice | `voice/makkato/makkato_231.ogg` | 4.92 | -16.4 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_232.ogg` | 6.90 | -16.6 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_233.ogg` | 4.16 | -16.4 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_234.ogg` | 3.82 | -17.4 | -2.1 | - |
| voice | `voice/makkato/makkato_235.ogg` | 3.82 | -18.8 | -1.6 | - |
| voice | `voice/makkato/makkato_236.ogg` | 2.57 | -18.2 | -0.5 | - |
| voice | `voice/makkato/makkato_237.ogg` | 0.68 | -17.6 | -0.9 | - |
| voice | `voice/makkato/makkato_238.ogg` | 0.57 | -19.0 | -5.2 | - |
| voice | `voice/makkato/makkato_239.ogg` | 0.49 | -18.2 | -5.1 | - |
| voice | `voice/makkato/makkato_240.ogg` | 1.57 | -18.3 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_241.ogg` | 4.88 | -18.0 | -3.2 | - |
| voice | `voice/makkato/makkato_242.ogg` | 0.82 | -17.7 | -4.3 | - |
| voice | `voice/makkato/makkato_243.ogg` | 3.10 | -18.1 | -0.6 | - |
| voice | `voice/makkato/makkato_244.ogg` | 2.66 | -18.0 | -2.0 | - |
| voice | `voice/makkato/makkato_245.ogg` | 4.64 | -18.2 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_246.ogg` | 5.71 | -17.9 | -0.9 | - |
| voice | `voice/makkato/makkato_247.ogg` | 3.30 | -17.3 | -1.9 | - |
| voice | `voice/makkato/makkato_248.ogg` | 0.68 | -16.8 | -3.3 | - |
| voice | `voice/makkato/makkato_249.ogg` | 2.80 | -19.1 | -2.0 | - |
| voice | `voice/makkato/makkato_250.ogg` | 0.82 | -18.6 | -3.3 | - |
| voice | `voice/makkato/makkato_251.ogg` | 3.32 | -18.0 | -1.0 | - |
| voice | `voice/makkato/makkato_252.ogg` | 5.98 | -17.1 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_253.ogg` | 4.01 | -18.1 | -2.3 | - |
| voice | `voice/makkato/makkato_254.ogg` | 1.32 | -19.1 | -3.5 | - |
| voice | `voice/makkato/makkato_255.ogg` | 5.21 | -17.0 | -1.9 | - |
| voice | `voice/makkato/makkato_256.ogg` | 1.71 | -18.3 | -0.8 | - |
| voice | `voice/makkato/makkato_257.ogg` | 2.93 | -18.5 | -0.8 | - |
| voice | `voice/makkato/makkato_258.ogg` | 2.72 | -17.8 | -1.5 | - |
| voice | `voice/makkato/makkato_259.ogg` | 4.82 | -17.7 | -0.6 | - |
| voice | `voice/makkato/makkato_260.ogg` | 2.86 | -17.6 | -1.8 | - |
| voice | `voice/makkato/makkato_261.ogg` | 2.79 | -18.1 | -1.4 | - |
| voice | `voice/makkato/makkato_262.ogg` | 1.35 | -17.7 | -4.7 | - |
| voice | `voice/makkato/makkato_263.ogg` | 3.98 | -18.3 | -0.1 | - |
| voice | `voice/makkato/makkato_264.ogg` | 0.82 | -18.1 | -3.8 | - |
| voice | `voice/makkato/makkato_265.ogg` | 1.88 | -18.4 | -3.1 | - |
| voice | `voice/makkato/makkato_266.ogg` | 0.60 | -16.2 | -3.3 | - |
| voice | `voice/makkato/makkato_267.ogg` | 0.99 | -19.4 | -4.8 | - |
| voice | `voice/makkato/makkato_268.ogg` | 3.24 | -17.7 | -0.1 | - |
| voice | `voice/makkato/makkato_269.ogg` | 0.94 | -17.7 | -1.3 | - |
| voice | `voice/makkato/makkato_270.ogg` | 1.58 | -18.9 | -4.7 | - |
| voice | `voice/makkato/makkato_271.ogg` | 4.14 | -19.3 | -3.7 | - |
| voice | `voice/makkato/makkato_272.ogg` | 1.43 | -19.2 | -4.6 | - |
| voice | `voice/makkato/makkato_273.ogg` | 1.49 | -18.0 | -2.2 | - |
| voice | `voice/makkato/makkato_274.ogg` | 3.38 | -18.0 | +0.0 | - |
| voice | `voice/makkato/makkato_275.ogg` | 2.08 | -18.1 | -1.6 | - |
| voice | `voice/makkato/makkato_276.ogg` | 3.84 | -18.0 | -1.1 | - |
| voice | `voice/makkato/makkato_277.ogg` | 4.62 | -16.7 | -0.9 | - |
| voice | `voice/makkato/makkato_278.ogg` | 4.82 | -16.0 | +0.9 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_279.ogg` | 2.51 | -19.9 | -4.3 | - |
| voice | `voice/makkato/makkato_280.ogg` | 3.56 | -18.2 | -0.8 | - |
| voice | `voice/makkato/makkato_281.ogg` | 6.28 | -16.7 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_282.ogg` | 2.74 | -17.8 | -3.2 | - |
| voice | `voice/makkato/makkato_283.ogg` | 3.32 | -18.8 | -2.7 | - |
| voice | `voice/makkato/makkato_284.ogg` | 0.55 | -18.4 | -4.4 | - |
| voice | `voice/makkato/makkato_285.ogg` | 1.80 | -17.5 | -3.1 | - |
| voice | `voice/makkato/makkato_286.ogg` | 1.43 | -19.6 | -2.9 | - |
| voice | `voice/makkato/makkato_287.ogg` | 2.65 | -20.4 | -4.0 | - |
| voice | `voice/makkato/makkato_288.ogg` | 0.66 | -17.3 | -2.7 | - |
| voice | `voice/makkato/makkato_289.ogg` | 1.13 | -18.9 | -3.0 | - |
| voice | `voice/makkato/makkato_290.ogg` | 1.82 | -19.7 | -3.6 | - |
| voice | `voice/makkato/makkato_291.ogg` | 1.88 | -18.7 | -2.4 | - |
| voice | `voice/makkato/makkato_292.ogg` | 4.01 | -18.6 | -2.2 | - |
| voice | `voice/makkato/makkato_293.ogg` | 3.56 | -19.6 | -2.7 | - |
| voice | `voice/makkato/makkato_294.ogg` | 3.29 | -17.7 | -1.1 | - |
| voice | `voice/makkato/makkato_295.ogg` | 2.66 | -20.7 | -3.8 | - |
| voice | `voice/makkato/makkato_296.ogg` | 1.52 | -20.0 | -3.3 | - |
| voice | `voice/makkato/makkato_297.ogg` | 3.01 | -18.3 | -2.2 | - |
| voice | `voice/makkato/makkato_298.ogg` | 8.20 | -16.8 | -0.8 | - |
| voice | `voice/makkato/makkato_299.ogg` | 2.74 | -19.1 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_300.ogg` | 9.28 | -17.4 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_301.ogg` | 2.10 | -17.1 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_302.ogg` | 6.82 | -17.9 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_303.ogg` | 7.93 | -17.1 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_304.ogg` | 6.43 | -17.4 | -0.0 | - |
| voice | `voice/makkato/makkato_305.ogg` | 6.14 | -17.4 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_306.ogg` | 3.20 | -17.2 | -1.5 | - |
| voice | `voice/makkato/makkato_307.ogg` | 3.70 | -17.6 | -1.1 | - |
| voice | `voice/makkato/makkato_308.ogg` | 1.96 | -18.1 | -3.0 | - |
| voice | `voice/makkato/makkato_309.ogg` | 5.84 | -18.9 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_310.ogg` | 7.78 | -17.8 | -1.4 | - |
| voice | `voice/makkato/makkato_311.ogg` | 4.54 | -18.8 | -1.2 | - |
| voice | `voice/makkato/makkato_312.ogg` | 1.18 | -18.7 | -4.8 | - |
| voice | `voice/makkato/makkato_313.ogg` | 8.00 | -18.2 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_314.ogg` | 6.76 | -18.0 | +0.6 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_315.ogg` | 5.34 | -18.4 | -0.8 | - |
| voice | `voice/makkato/makkato_316.ogg` | 3.90 | -18.2 | -1.4 | - |
| voice | `voice/makkato/makkato_317.ogg` | 3.51 | -17.4 | -0.8 | - |
| voice | `voice/makkato/makkato_318.ogg` | 6.42 | -17.9 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_319.ogg` | 4.64 | -17.4 | -1.0 | - |
| voice | `voice/makkato/makkato_320.ogg` | 3.10 | -19.7 | -1.4 | - |
| voice | `voice/makkato/makkato_321.ogg` | 3.30 | -18.3 | -1.4 | - |
| voice | `voice/makkato/makkato_322.ogg` | 5.96 | -19.4 | -2.6 | - |
| voice | `voice/makkato/makkato_323.ogg` | 5.42 | -17.8 | -1.0 | - |
| voice | `voice/makkato/makkato_324.ogg` | 4.64 | -17.5 | -1.3 | - |
| voice | `voice/makkato/makkato_325.ogg` | 5.24 | -16.4 | -0.3 | - |
| voice | `voice/makkato/makkato_326.ogg` | 4.12 | -18.0 | -0.2 | - |
| voice | `voice/makkato/makkato_327.ogg` | 2.72 | -19.2 | -2.3 | - |
| voice | `voice/makkato/makkato_328.ogg` | 0.66 | -17.2 | -5.3 | - |
| voice | `voice/makkato/makkato_329.ogg` | 1.04 | -17.3 | -2.1 | - |
| voice | `voice/makkato/makkato_330.ogg` | 6.20 | -18.1 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_331.ogg` | 3.62 | -17.6 | -2.2 | - |
| voice | `voice/makkato/makkato_332.ogg` | 4.64 | -19.0 | -0.6 | - |
| voice | `voice/makkato/makkato_333.ogg` | 6.64 | -16.6 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_334.ogg` | 7.71 | -18.0 | -1.2 | - |
| voice | `voice/makkato/makkato_335.ogg` | 6.54 | -18.1 | -2.0 | - |
| voice | `voice/makkato/makkato_336.ogg` | 4.42 | -17.9 | -1.1 | - |
| voice | `voice/makkato/makkato_337.ogg` | 7.28 | -17.7 | -1.5 | - |
| voice | `voice/makkato/makkato_338.ogg` | 3.68 | -17.2 | -0.3 | - |
| voice | `voice/makkato/makkato_339.ogg` | 1.85 | -19.5 | -3.5 | - |
| voice | `voice/makkato/makkato_340.ogg` | 5.28 | -17.5 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_341.ogg` | 3.54 | -19.4 | -0.1 | - |
| voice | `voice/makkato/makkato_342.ogg` | 7.21 | -16.3 | +0.6 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_343.ogg` | 3.74 | -17.0 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_344.ogg` | 3.36 | -18.6 | -0.4 | - |
| voice | `voice/makkato/makkato_345.ogg` | 8.03 | -17.8 | +0.5 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_346.ogg` | 9.14 | -19.0 | -0.0 | - |
| voice | `voice/makkato/makkato_347.ogg` | 9.25 | -17.3 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_348.ogg` | 2.72 | -18.2 | -2.1 | - |
| voice | `voice/makkato/makkato_349.ogg` | 2.44 | -20.0 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_350.ogg` | 7.37 | -17.2 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_351.ogg` | 6.35 | -17.9 | -0.8 | - |
| voice | `voice/makkato/makkato_352.ogg` | 5.79 | -17.5 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_353.ogg` | 4.12 | -17.7 | -2.2 | - |
| voice | `voice/makkato/makkato_354.ogg` | 6.48 | -18.4 | -0.5 | - |
| voice | `voice/makkato/makkato_355.ogg` | 6.29 | -16.0 | -0.3 | - |
| voice | `voice/makkato/makkato_356.ogg` | 7.64 | -16.3 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_357.ogg` | 4.54 | -18.0 | -2.0 | - |
| voice | `voice/makkato/makkato_358.ogg` | 1.96 | -19.8 | -1.1 | - |
| voice | `voice/makkato/makkato_359.ogg` | 9.75 | -17.1 | -0.2 | - |
| voice | `voice/makkato/makkato_360.ogg` | 4.16 | -18.6 | -1.1 | - |
| voice | `voice/makkato/makkato_361.ogg` | 7.40 | -17.4 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_362.ogg` | 5.64 | -20.3 | -1.4 | - |
| voice | `voice/makkato/makkato_363.ogg` | 5.38 | -15.8 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_364.ogg` | 4.21 | -18.6 | -2.5 | - |
| voice | `voice/makkato/makkato_365.ogg` | 6.26 | -20.0 | -1.7 | - |
| voice | `voice/makkato/makkato_366.ogg` | 5.26 | -16.7 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_367.ogg` | 9.97 | -19.2 | -1.3 | - |
| voice | `voice/makkato/makkato_368.ogg` | 5.51 | -18.7 | -1.2 | - |
| voice | `voice/makkato/makkato_369.ogg` | 8.65 | -16.9 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_370.ogg` | 4.48 | -19.2 | -2.3 | - |
| voice | `voice/makkato/makkato_371.ogg` | 8.48 | -17.8 | -1.2 | - |
| voice | `voice/makkato/makkato_372.ogg` | 4.32 | -17.9 | -1.5 | - |
| voice | `voice/makkato/makkato_373.ogg` | 5.68 | -17.5 | -1.8 | - |
| voice | `voice/makkato/makkato_374.ogg` | 6.54 | -17.0 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_375.ogg` | 4.74 | -17.9 | -1.6 | - |
| voice | `voice/makkato/makkato_376.ogg` | 3.08 | -19.4 | -3.4 | - |
| voice | `voice/makkato/makkato_377.ogg` | 2.10 | -18.6 | -4.5 | - |
| voice | `voice/makkato/makkato_378.ogg` | 2.43 | -17.6 | -1.5 | - |
| voice | `voice/makkato/makkato_379.ogg` | 0.36 | n/a | -6.1 | 不可测 |
| voice | `voice/makkato/makkato_380.ogg` | 1.24 | -19.4 | -6.2 | - |
| voice | `voice/makkato/makkato_381.ogg` | 2.07 | -17.4 | -2.3 | - |
| voice | `voice/makkato/makkato_382.ogg` | 3.40 | -17.3 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_383.ogg` | 5.42 | -17.8 | -2.0 | - |
| voice | `voice/makkato/makkato_384.ogg` | 4.64 | -19.0 | -1.3 | - |
| voice | `voice/makkato/makkato_385.ogg` | 4.66 | -18.0 | -0.0 | - |
| voice | `voice/makkato/makkato_386.ogg` | 6.62 | -17.6 | -0.1 | - |
| voice | `voice/makkato/makkato_387.ogg` | 7.87 | -16.6 | -0.0 | - |
| voice | `voice/makkato/makkato_388.ogg` | 4.88 | -19.4 | -2.5 | - |
| voice | `voice/makkato/makkato_389.ogg` | 6.21 | -16.7 | -0.4 | - |
| voice | `voice/makkato/makkato_390.ogg` | 2.54 | -17.8 | -0.3 | - |
| voice | `voice/makkato/makkato_391.ogg` | 4.92 | -18.4 | -2.6 | - |
| voice | `voice/makkato/makkato_392.ogg` | 2.24 | -17.8 | -4.0 | - |
| voice | `voice/makkato/makkato_393.ogg` | 5.10 | -18.5 | -1.6 | - |
| voice | `voice/makkato/makkato_394.ogg` | 1.58 | -18.1 | -2.9 | - |
| voice | `voice/makkato/makkato_395.ogg` | 8.71 | -16.5 | -0.3 | - |
| voice | `voice/makkato/makkato_396.ogg` | 4.35 | -15.8 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_397.ogg` | 2.30 | -19.3 | -3.1 | - |
| voice | `voice/makkato/makkato_398.ogg` | 1.46 | -18.5 | -0.7 | - |
| voice | `voice/makkato/makkato_399.ogg` | 3.51 | -17.5 | -1.8 | - |
| voice | `voice/makkato/makkato_400.ogg` | 7.14 | -18.0 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_401.ogg` | 4.10 | -17.4 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_402.ogg` | 2.84 | -19.6 | -2.2 | - |
| voice | `voice/makkato/makkato_403.ogg` | 9.59 | -16.8 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_404.ogg` | 7.15 | -18.0 | -1.5 | - |
| voice | `voice/makkato/makkato_405.ogg` | 8.92 | -17.8 | -0.6 | - |
| voice | `voice/makkato/makkato_406.ogg` | 10.69 | -15.4 | +0.5 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_407.ogg` | 5.71 | -17.3 | -1.4 | - |
| voice | `voice/makkato/makkato_408.ogg` | 8.20 | -17.4 | -0.1 | - |
| voice | `voice/makkato/makkato_409.ogg` | 0.68 | -17.4 | -5.1 | - |
| voice | `voice/makkato/makkato_410.ogg` | 9.39 | -17.8 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_411.ogg` | 4.46 | -17.4 | -1.2 | - |
| voice | `voice/makkato/makkato_412.ogg` | 6.62 | -16.9 | -1.8 | - |
| voice | `voice/makkato/makkato_413.ogg` | 4.21 | -17.6 | -1.2 | - |
| voice | `voice/makkato/makkato_414.ogg` | 8.42 | -16.5 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_415.ogg` | 2.36 | -18.5 | -0.0 | - |
| voice | `voice/makkato/makkato_416.ogg` | 2.32 | -18.9 | -2.6 | - |
| voice | `voice/makkato/makkato_417.ogg` | 6.35 | -18.2 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_418.ogg` | 5.18 | -17.2 | -2.0 | - |
| voice | `voice/makkato/makkato_419.ogg` | 9.29 | -17.5 | -0.4 | - |
| voice | `voice/makkato/makkato_420.ogg` | 4.98 | -18.2 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_421.ogg` | 3.76 | -17.9 | -0.6 | - |
| voice | `voice/makkato/makkato_422.ogg` | 2.02 | -18.0 | -3.2 | - |
| voice | `voice/makkato/makkato_423.ogg` | 5.04 | -17.8 | -0.5 | - |
| voice | `voice/makkato/makkato_424.ogg` | 7.53 | -16.5 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_425.ogg` | 8.85 | -17.6 | +0.0 | - |
| voice | `voice/makkato/makkato_426.ogg` | 1.52 | -17.6 | -2.4 | - |
| voice | `voice/makkato/makkato_427.ogg` | 3.88 | -17.7 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_428.ogg` | 2.68 | -19.2 | -3.6 | - |
| voice | `voice/makkato/makkato_429.ogg` | 2.74 | -18.5 | -1.6 | - |
| voice | `voice/makkato/makkato_430.ogg` | 8.64 | -17.9 | -1.4 | - |
| voice | `voice/makkato/makkato_431.ogg` | 2.98 | -18.2 | -1.8 | - |
| voice | `voice/makkato/makkato_432.ogg` | 4.26 | -16.5 | -0.8 | - |
| voice | `voice/makkato/makkato_433.ogg` | 5.46 | -16.4 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_434.ogg` | 3.78 | -18.9 | -0.7 | - |
| voice | `voice/makkato/makkato_435.ogg` | 1.90 | -18.0 | -2.4 | - |
| voice | `voice/makkato/makkato_436.ogg` | 2.93 | -18.5 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_437.ogg` | 3.48 | -18.1 | -2.0 | - |
| voice | `voice/makkato/makkato_438.ogg` | 8.59 | -18.3 | -0.9 | - |
| voice | `voice/makkato/makkato_439.ogg` | 3.65 | -19.1 | -1.5 | - |
| voice | `voice/makkato/makkato_440.ogg` | 7.85 | -15.4 | -0.2 | - |
| voice | `voice/makkato/makkato_441.ogg` | 3.56 | -19.1 | -3.1 | - |
| voice | `voice/makkato/makkato_442.ogg` | 5.35 | -18.2 | -0.8 | - |
| voice | `voice/makkato/makkato_443.ogg` | 2.15 | -18.8 | -1.1 | - |
| voice | `voice/makkato/makkato_444.ogg` | 1.57 | -18.9 | -1.1 | - |
| voice | `voice/makkato/makkato_445.ogg` | 4.42 | -17.7 | -0.7 | - |
| voice | `voice/makkato/makkato_446.ogg` | 4.62 | -17.5 | -0.6 | - |
| voice | `voice/makkato/makkato_447.ogg` | 1.68 | -17.2 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_448.ogg` | 2.36 | -18.7 | -3.6 | - |
| voice | `voice/makkato/makkato_449.ogg` | 0.43 | -19.3 | -3.5 | - |
| voice | `voice/makkato/makkato_450.ogg` | 2.38 | -19.2 | -2.4 | - |
| voice | `voice/makkato/makkato_451.ogg` | 4.16 | -19.1 | +0.0 | - |
| voice | `voice/makkato/makkato_452.ogg` | 0.57 | -18.1 | -5.8 | - |
| voice | `voice/makkato/makkato_453.ogg` | 1.16 | -18.3 | -4.8 | - |
| voice | `voice/makkato/makkato_454.ogg` | 2.48 | -17.3 | -0.4 | - |
| voice | `voice/makkato/makkato_455.ogg` | 1.74 | -18.0 | -2.1 | - |
| voice | `voice/makkato/makkato_456.ogg` | 0.88 | -18.6 | -2.7 | - |
| voice | `voice/makkato/makkato_457.ogg` | 3.56 | -18.1 | -0.2 | - |
| voice | `voice/makkato/makkato_458.ogg` | 2.52 | -16.5 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_459.ogg` | 5.54 | -17.7 | -1.4 | - |
| voice | `voice/makkato/makkato_460.ogg` | 2.68 | -19.5 | -1.5 | - |
| voice | `voice/makkato/makkato_461.ogg` | 2.43 | -19.1 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_462.ogg` | 4.16 | -18.0 | -0.0 | - |
| voice | `voice/makkato/makkato_463.ogg` | 4.06 | -16.1 | +0.4 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_464.ogg` | 5.60 | -17.7 | -0.8 | - |
| voice | `voice/makkato/makkato_465.ogg` | 2.94 | -18.0 | -1.0 | - |
| voice | `voice/makkato/makkato_466.ogg` | 4.60 | -18.1 | -1.9 | - |
| voice | `voice/makkato/makkato_467.ogg` | 1.88 | -20.6 | -4.8 | - |
| voice | `voice/makkato/makkato_468.ogg` | 3.01 | -18.9 | -1.8 | - |
| voice | `voice/makkato/makkato_469.ogg` | 0.49 | -16.2 | -3.0 | - |
| voice | `voice/makkato/makkato_470.ogg` | 2.35 | -17.9 | -3.3 | - |
| voice | `voice/makkato/makkato_471.ogg` | 2.22 | -17.6 | +0.2 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_472.ogg` | 1.57 | -20.5 | -5.4 | - |
| voice | `voice/makkato/makkato_473.ogg` | 2.32 | -19.8 | -1.9 | - |
| voice | `voice/makkato/makkato_474.ogg` | 6.26 | -17.6 | -0.0 | - |
| voice | `voice/makkato/makkato_475.ogg` | 0.72 | -17.2 | -6.2 | - |
| voice | `voice/makkato/makkato_476.ogg` | 3.62 | -18.8 | -0.2 | - |
| voice | `voice/makkato/makkato_477.ogg` | 1.32 | -21.3 | -7.0 | - |
| voice | `voice/makkato/makkato_478.ogg` | 1.68 | -18.4 | -1.5 | - |
| voice | `voice/makkato/makkato_479.ogg` | 3.48 | -19.0 | -1.3 | - |
| voice | `voice/makkato/makkato_480.ogg` | 3.65 | -19.3 | -2.4 | - |
| voice | `voice/makkato/makkato_481.ogg` | 1.01 | -19.0 | -4.5 | - |
| voice | `voice/makkato/makkato_482.ogg` | 1.79 | -18.0 | -2.2 | - |
| voice | `voice/makkato/makkato_483.ogg` | 2.04 | -19.0 | -2.5 | - |
| voice | `voice/makkato/makkato_484.ogg` | 2.88 | -18.9 | -2.7 | - |
| voice | `voice/makkato/makkato_485.ogg` | 2.86 | -19.1 | -2.9 | - |
| voice | `voice/makkato/makkato_486.ogg` | 2.86 | -18.0 | -1.9 | - |
| voice | `voice/makkato/makkato_487.ogg` | 5.35 | -17.7 | -2.1 | - |
| voice | `voice/makkato/makkato_488.ogg` | 2.46 | -18.9 | -1.9 | - |
| voice | `voice/makkato/makkato_489.ogg` | 3.74 | -18.2 | -1.9 | - |
| voice | `voice/makkato/makkato_490.ogg` | 2.32 | -19.2 | -3.7 | - |
| voice | `voice/makkato/makkato_491.ogg` | 4.44 | -16.9 | +0.3 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_492.ogg` | 3.34 | -18.9 | -1.3 | - |
| voice | `voice/makkato/makkato_493.ogg` | 2.18 | -19.6 | -3.2 | - |
| voice | `voice/makkato/makkato_494.ogg` | 1.80 | -19.3 | -3.9 | - |
| voice | `voice/makkato/makkato_495.ogg` | 1.99 | -20.2 | -5.5 | - |
| voice | `voice/makkato/makkato_496.ogg` | 2.12 | -18.6 | -2.8 | - |
| voice | `voice/makkato/makkato_497.ogg` | 2.08 | -18.0 | -2.5 | - |
| voice | `voice/makkato/makkato_498.ogg` | 3.18 | -17.1 | -1.3 | - |
| voice | `voice/makkato/makkato_499.ogg` | 1.90 | -17.3 | -2.6 | - |
| voice | `voice/makkato/makkato_500.ogg` | 1.40 | -18.6 | -3.1 | - |
| voice | `voice/makkato/makkato_501.ogg` | 4.56 | -18.2 | +0.0 | - |
| voice | `voice/makkato/makkato_502.ogg` | 3.51 | -19.1 | -4.7 | - |
| voice | `voice/makkato/makkato_503.ogg` | 5.70 | -18.0 | -0.1 | - |
| voice | `voice/makkato/makkato_504.ogg` | 2.12 | -18.1 | -3.0 | - |
| voice | `voice/makkato/makkato_505.ogg` | 2.54 | -18.4 | -2.2 | - |
| voice | `voice/makkato/makkato_506.ogg` | 3.16 | -19.1 | -2.0 | - |
| voice | `voice/makkato/makkato_507.ogg` | 4.10 | -19.0 | -2.2 | - |
| voice | `voice/makkato/makkato_508.ogg` | 1.52 | -19.8 | -2.5 | - |
| voice | `voice/makkato/makkato_509.ogg` | 0.52 | -18.3 | -3.3 | - |
| voice | `voice/makkato/makkato_510.ogg` | 2.32 | -19.4 | -2.6 | - |
| voice | `voice/makkato/makkato_511.ogg` | 1.65 | -18.7 | -2.8 | - |
| voice | `voice/makkato/makkato_512.ogg` | 4.06 | -18.7 | -2.6 | - |
| voice | `voice/makkato/makkato_513.ogg` | 2.24 | -19.1 | -1.6 | - |
| voice | `voice/makkato/makkato_514.ogg` | 2.24 | -18.4 | -0.8 | - |
| voice | `voice/makkato/makkato_515.ogg` | 2.21 | -18.8 | -3.1 | - |
| voice | `voice/makkato/makkato_516.ogg` | 2.07 | -18.9 | -2.8 | - |
| voice | `voice/makkato/makkato_517.ogg` | 4.28 | -18.5 | -0.1 | - |
| voice | `voice/makkato/makkato_518.ogg` | 3.10 | -18.5 | -1.0 | - |
| voice | `voice/makkato/makkato_519.ogg` | 0.99 | -18.6 | -3.2 | - |
| voice | `voice/makkato/makkato_520.ogg` | 2.71 | -17.8 | -1.9 | - |
| voice | `voice/makkato/makkato_521.ogg` | 2.35 | -18.1 | -1.2 | - |
| voice | `voice/makkato/makkato_522.ogg` | 1.10 | -17.7 | -3.3 | - |
| voice | `voice/makkato/makkato_523.ogg` | 2.66 | -17.1 | -2.0 | - |
| voice | `voice/makkato/makkato_524.ogg` | 2.94 | -19.2 | -1.1 | - |
| voice | `voice/makkato/makkato_525.ogg` | 4.10 | -18.5 | -1.4 | - |
| voice | `voice/makkato/makkato_526.ogg` | 1.93 | -20.7 | -1.6 | - |
| voice | `voice/makkato/makkato_527.ogg` | 4.24 | -19.0 | -1.5 | - |
| voice | `voice/makkato/makkato_528.ogg` | 1.29 | -19.4 | -5.1 | - |
| voice | `voice/makkato/makkato_529.ogg` | 1.93 | -18.4 | -3.3 | - |
| voice | `voice/makkato/makkato_530.ogg` | 2.71 | -19.4 | -4.0 | - |
| voice | `voice/makkato/makkato_531.ogg` | 3.42 | -18.6 | -3.4 | - |
| voice | `voice/makkato/makkato_532.ogg` | 1.51 | -17.8 | -3.6 | - |
| voice | `voice/makkato/makkato_533.ogg` | 2.29 | -19.9 | -1.7 | - |
| voice | `voice/makkato/makkato_534.ogg` | 3.32 | -18.1 | -2.3 | - |
| voice | `voice/makkato/makkato_535.ogg` | 2.93 | -18.4 | -1.6 | - |
| voice | `voice/makkato/makkato_536.ogg` | 2.93 | -17.5 | -0.9 | - |
| voice | `voice/makkato/makkato_537.ogg` | 3.20 | -18.2 | -0.6 | - |
| voice | `voice/makkato/makkato_538.ogg` | 2.88 | -17.7 | -0.9 | - |
| voice | `voice/makkato/makkato_539.ogg` | 3.10 | -16.8 | -0.6 | - |
| voice | `voice/makkato/makkato_540.ogg` | 2.54 | -18.8 | -0.1 | - |
| voice | `voice/makkato/makkato_541.ogg` | 3.15 | -18.8 | -2.0 | - |
| voice | `voice/makkato/makkato_542.ogg` | 2.66 | -19.8 | -4.3 | - |
| voice | `voice/makkato/makkato_543.ogg` | 1.86 | -18.1 | -3.8 | - |
| voice | `voice/makkato/makkato_544.ogg` | 0.63 | -18.8 | -5.3 | - |
| voice | `voice/makkato/makkato_545.ogg` | 3.30 | -16.8 | -0.6 | - |
| voice | `voice/makkato/makkato_546.ogg` | 2.52 | -18.0 | -1.3 | - |
| voice | `voice/makkato/makkato_547.ogg` | 2.38 | -18.9 | -2.2 | - |
| voice | `voice/makkato/makkato_548.ogg` | 2.44 | -18.8 | -3.8 | - |
| voice | `voice/makkato/makkato_549.ogg` | 1.22 | -19.8 | -3.3 | - |
| voice | `voice/makkato/makkato_550.ogg` | 1.15 | -19.9 | -3.8 | - |
| voice | `voice/makkato/makkato_551.ogg` | 1.99 | -19.0 | -2.7 | - |
| voice | `voice/makkato/makkato_552.ogg` | 2.52 | -18.5 | -2.8 | - |
| voice | `voice/makkato/makkato_553.ogg` | 2.74 | -18.7 | -3.4 | - |
| voice | `voice/makkato/makkato_554.ogg` | 3.51 | -17.2 | +0.0 | - |
| voice | `voice/makkato/makkato_555.ogg` | 1.80 | -18.9 | -4.4 | - |
| voice | `voice/makkato/makkato_556.ogg` | 2.84 | -18.3 | -1.9 | - |
| voice | `voice/makkato/makkato_557.ogg` | 0.02 | n/a | +0.0 | 不可测 |
| voice | `voice/makkato/makkato_558.ogg` | 2.62 | -20.2 | -3.3 | - |
| voice | `voice/makkato/makkato_559.ogg` | 1.82 | -18.5 | -4.2 | - |
| voice | `voice/makkato/makkato_560.ogg` | 2.90 | -18.5 | -4.0 | - |
| voice | `voice/makkato/makkato_561.ogg` | 2.74 | -18.1 | -1.7 | - |
| voice | `voice/makkato/makkato_562.ogg` | 1.44 | -20.7 | -6.2 | - |
| voice | `voice/makkato/makkato_563.ogg` | 2.40 | -18.3 | -4.2 | - |
| voice | `voice/makkato/makkato_564.ogg` | 0.72 | -19.3 | -6.1 | - |
| voice | `voice/makkato/makkato_565.ogg` | 2.24 | -19.4 | -2.7 | - |
| voice | `voice/makkato/makkato_566.ogg` | 1.99 | -19.3 | -1.7 | - |
| voice | `voice/makkato/makkato_567.ogg` | 2.60 | -17.2 | -1.1 | - |
| voice | `voice/makkato/makkato_568.ogg` | 4.08 | -19.0 | -1.8 | - |
| voice | `voice/makkato/makkato_569.ogg` | 3.85 | -17.9 | -1.7 | - |
| voice | `voice/makkato/makkato_570.ogg` | 3.30 | -18.2 | -2.2 | - |
| voice | `voice/makkato/makkato_571.ogg` | 0.99 | -20.4 | -5.0 | - |
| voice | `voice/makkato/makkato_572.ogg` | 1.94 | -18.5 | -2.2 | - |
| voice | `voice/makkato/makkato_573.ogg` | 2.58 | -17.8 | -2.3 | - |
| voice | `voice/makkato/makkato_574.ogg` | 1.88 | -18.1 | -3.4 | - |
| voice | `voice/makkato/makkato_575.ogg` | 2.96 | -19.4 | -2.9 | - |
| voice | `voice/makkato/makkato_576.ogg` | 3.08 | -19.0 | -2.3 | - |
| voice | `voice/makkato/makkato_577.ogg` | 4.40 | -18.2 | -1.6 | - |
| voice | `voice/makkato/makkato_578.ogg` | 1.36 | -20.5 | -6.3 | - |
| voice | `voice/makkato/makkato_579.ogg` | 1.46 | -18.2 | -3.4 | - |
| voice | `voice/makkato/makkato_580.ogg` | 3.42 | -19.5 | -2.9 | - |
| voice | `voice/makkato/makkato_581.ogg` | 2.57 | -18.9 | -3.8 | - |
| voice | `voice/makkato/makkato_582.ogg` | 2.60 | -18.9 | +0.5 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_583.ogg` | 1.02 | -19.0 | -5.6 | - |
| voice | `voice/makkato/makkato_584.ogg` | 2.65 | -19.0 | -2.1 | - |
| voice | `voice/makkato/makkato_585.ogg` | 0.88 | -18.5 | -6.0 | - |
| voice | `voice/makkato/makkato_586.ogg` | 3.42 | -19.3 | -2.7 | - |
| voice | `voice/makkato/makkato_587.ogg` | 1.68 | -18.5 | -4.6 | - |
| voice | `voice/makkato/makkato_588.ogg` | 5.10 | -17.9 | -0.7 | - |
| voice | `voice/makkato/makkato_589.ogg` | 3.72 | -19.2 | -0.8 | - |
| voice | `voice/makkato/makkato_590.ogg` | 2.15 | -19.5 | -3.2 | - |
| voice | `voice/makkato/makkato_591.ogg` | 5.76 | -18.4 | -2.1 | - |
| voice | `voice/makkato/makkato_592.ogg` | 9.09 | -19.3 | -2.6 | - |
| voice | `voice/makkato/makkato_593.ogg` | 4.85 | -18.2 | -0.1 | - |
| voice | `voice/makkato/makkato_594.ogg` | 6.98 | -18.1 | -1.3 | - |
| voice | `voice/makkato/makkato_595.ogg` | 1.08 | -18.7 | -5.7 | - |
| voice | `voice/makkato/makkato_596.ogg` | 5.35 | -18.1 | -0.2 | - |
| voice | `voice/makkato/makkato_597.ogg` | 2.57 | -19.7 | -2.1 | - |
| voice | `voice/makkato/makkato_598.ogg` | 3.62 | -18.4 | -2.8 | - |
| voice | `voice/makkato/makkato_599.ogg` | 7.00 | -18.5 | -1.9 | - |
| voice | `voice/makkato/makkato_600.ogg` | 2.62 | -18.1 | -0.6 | - |
| voice | `voice/makkato/makkato_601.ogg` | 4.88 | -17.9 | -0.8 | - |
| voice | `voice/makkato/makkato_602.ogg` | 3.65 | -19.4 | -4.3 | - |
| voice | `voice/makkato/makkato_603.ogg` | 1.21 | -17.9 | -1.0 | - |
| voice | `voice/makkato/makkato_604.ogg` | 2.90 | -19.0 | -3.2 | - |
| voice | `voice/makkato/makkato_605.ogg` | 3.48 | -17.5 | +0.1 | 真峰值超满刻度 |
| voice | `voice/makkato/makkato_606.ogg` | 3.42 | -18.5 | -2.5 | - |
| voice | `voice/makkato/makkato_607.ogg` | 5.76 | -18.2 | -1.3 | - |
| voice | `voice/makkato/makkato_608.ogg` | 3.24 | -18.6 | -2.0 | - |
| voice | `voice/makkato/makkato_609.ogg` | 4.04 | -18.6 | -0.9 | - |
| voice | `voice/makkato/makkato_610.ogg` | 2.22 | -19.5 | -2.2 | - |
| voice | `voice/makkato/makkato_611.ogg` | 2.74 | -18.2 | -2.4 | - |
| bgm | `bgm/bgm_awakening.flac` | 128.00 | -23.7 | -7.5 | - |
| bgm | `bgm/bgm_cellar.mp3` | 206.00 | -12.2 | -0.3 | - |
| bgm | `bgm/bgm_church.mp3` | 91.04 | -14.5 | -0.1 | - |
| bgm | `bgm/bgm_confront.mp3` | 136.55 | -17.5 | -0.1 | - |
| bgm | `bgm/bgm_dark_abyss.mp3` | 77.52 | -21.3 | -0.9 | - |
| bgm | `bgm/bgm_dark_branch.mp3` | 152.91 | -10.6 | +0.7 | 真峰值超满刻度 |
| bgm | `bgm/bgm_dark_shadows.mp3` | 106.13 | -10.3 | +0.0 | - |
| bgm | `bgm/bgm_dark_waltz.mp3` | 507.50 | -15.2 | -0.4 | - |
| bgm | `bgm/bgm_dawn.mp3` | 135.40 | -15.9 | +0.4 | 真峰值超满刻度 |
| bgm | `bgm/bgm_death_quiet.mp3` | 130.77 | -14.5 | -1.1 | - |
| bgm | `bgm/bgm_deduction.mp3` | 231.20 | -15.9 | -0.1 | - |
| bgm | `bgm/bgm_dual_memory.mp3` | 156.40 | -18.8 | -2.9 | - |
| bgm | `bgm/bgm_dvorak_american.flac` | 250.03 | -22.7 | -4.0 | - |
| bgm | `bgm/bgm_ed.mp3` | 244.06 | -23.2 | -2.8 | - |
| bgm | `bgm/bgm_eerie.mp3` | 206.29 | -22.7 | -0.1 | - |
| bgm | `bgm/bgm_gentle_morning.mp3` | 153.25 | -18.0 | -4.3 | - |
| bgm | `bgm/bgm_hall_gothic.mp3` | 267.69 | -12.7 | +0.5 | 真峰值超满刻度 |
| bgm | `bgm/bgm_hall_gothic_v2.mp3` | 178.25 | -21.8 | -0.1 | - |
| bgm | `bgm/bgm_hub_ambient.mp3` | 86.78 | -25.5 | -7.7 | - |
| bgm | `bgm/bgm_illusion.mp3` | 156.40 | -18.8 | -2.9 | - |
| bgm | `bgm/bgm_journey.mp3` | 489.80 | -13.8 | -0.0 | - |
| bgm | `bgm/bgm_lake.mp3` | 324.85 | -21.4 | -6.0 | - |
| bgm | `bgm/bgm_lament.mp3` | 197.56 | -17.6 | -0.1 | - |
| bgm | `bgm/bgm_meta_space.flac` | 128.00 | -20.9 | -8.0 | - |
| bgm | `bgm/bgm_mystery_escape.mp3` | 862.67 | -20.1 | -0.2 | - |
| bgm | `bgm/bgm_nohu_confront_low.ogg` | 48.00 | -15.2 | -1.0 | - |
| bgm | `bgm/bgm_nohu_crows_swarm.ogg` | 60.00 | -22.9 | -0.4 | - |
| bgm | `bgm/bgm_nohu_death.ogg` | 40.00 | -18.9 | -0.9 | - |
| bgm | `bgm/bgm_nohu_deduction.ogg` | 48.00 | -15.7 | -0.8 | - |
| bgm | `bgm/bgm_nohu_doll.ogg` | 48.00 | -15.8 | -0.9 | - |
| bgm | `bgm/bgm_nohu_dread.ogg` | 48.00 | -17.4 | +0.4 | 真峰值超满刻度 |
| bgm | `bgm/bgm_nohu_fire.ogg` | 56.00 | -18.3 | -1.2 | - |
| bgm | `bgm/bgm_nohu_forest.ogg` | 48.00 | -16.1 | -1.1 | - |
| bgm | `bgm/bgm_nohu_funeral_rain.ogg` | 48.00 | -17.0 | -1.1 | - |
| bgm | `bgm/bgm_nohu_grief.ogg` | 48.00 | -18.0 | -0.9 | - |
| bgm | `bgm/bgm_nohu_kagura.ogg` | 98.54 | -14.6 | +0.3 | 真峰值超满刻度 |
| bgm | `bgm/bgm_nohu_massacre.ogg` | 56.00 | -24.0 | -1.7 | - |
| bgm | `bgm/bgm_nohu_matsuri.ogg` | 48.00 | -21.1 | -0.2 | - |
| bgm | `bgm/bgm_nohu_memory.ogg` | 48.00 | -16.6 | -1.0 | - |
| bgm | `bgm/bgm_nohu_mercator.ogg` | 48.00 | -16.5 | -0.9 | - |
| bgm | `bgm/bgm_nohu_mirror.ogg` | 48.00 | -17.2 | -0.9 | - |
| bgm | `bgm/bgm_nohu_mountain.ogg` | 48.00 | -17.9 | -1.0 | - |
| bgm | `bgm/bgm_nohu_night_creep.ogg` | 48.00 | -17.9 | -0.8 | - |
| bgm | `bgm/bgm_nohu_noh_mask.ogg` | 60.00 | -15.1 | -0.9 | - |
| bgm | `bgm/bgm_nohu_ritual_build.ogg` | 60.00 | -21.8 | -0.5 | - |
| bgm | `bgm/bgm_nohu_ruin.ogg` | 48.00 | -16.3 | -0.9 | - |
| bgm | `bgm/bgm_nohu_sakura.ogg` | 48.00 | -16.0 | -1.0 | - |
| bgm | `bgm/bgm_nohu_shrine_far.ogg` | 48.00 | -17.4 | -1.1 | - |
| bgm | `bgm/bgm_nohu_truth.ogg` | 54.33 | -24.0 | -11.8 | - |
| bgm | `bgm/bgm_nohu_unease.ogg` | 48.00 | -18.1 | -0.9 | - |
| bgm | `bgm/bgm_nohu_village_calm.ogg` | 48.00 | -15.2 | -0.8 | - |
| bgm | `bgm/bgm_nohu_water_still.ogg` | 48.00 | -18.0 | -0.9 | - |
| bgm | `bgm/bgm_nohu_well.ogg` | 48.00 | -21.1 | -0.8 | - |
| bgm | `bgm/bgm_nohu_workshop.ogg` | 48.00 | -15.9 | -0.9 | - |
| bgm | `bgm/bgm_op.mp3` | 182.12 | -17.9 | -0.1 | - |
| bgm | `bgm/bgm_piano_horror.mp3` | 113.00 | -16.8 | -0.1 | - |
| bgm | `bgm/bgm_queen.mp3` | 144.15 | -17.7 | -1.1 | - |
| bgm | `bgm/bgm_return.mp3` | 198.67 | -12.8 | +0.0 | - |
| bgm | `bgm/bgm_reveal.mp3` | 34.03 | -23.3 | -8.0 | - |
| bgm | `bgm/bgm_ritual_drums.mp3` | 150.77 | -24.3 | -5.4 | - |
| bgm | `bgm/bgm_sad_waltz.mp3` | 388.04 | -19.6 | -1.6 | - |
| bgm | `bgm/bgm_schubert_tod.ogg` | 686.89 | -11.0 | +0.5 | 真峰值超满刻度 |
| bgm | `bgm/bgm_secret_manor.mp3` | 147.14 | -27.6 | -13.2 | - |
| bgm | `bgm/bgm_suspense_piano.mp3` | 198.08 | -16.2 | -0.1 | - |
| bgm | `bgm/bgm_testimony.mp3` | 109.27 | -28.2 | -10.3 | - |
| bgm | `bgm/bgm_truth_final.mp3` | 108.49 | -23.2 | -5.7 | - |
| bgm | `bgm/bgm_twins_creepy.mp3` | 68.89 | -14.8 | +1.3 | 真峰值超满刻度 |
| bgm | `bgm/bgm_ultimate_confront.mp3` | 285.67 | -24.0 | +0.0 | - |
| bgm | `bgm/bgm_valse_gymnopedie.mp3` | 191.69 | -18.4 | -0.2 | - |
| bgm | `bgm/bgm_void_mystery.mp3` | 234.92 | -15.8 | -0.1 | - |
| bgm | `bgm/bgm_warm_waltz.mp3` | 350.48 | -19.7 | -2.3 | - |
| sfx | `sfx/pfx_book_close.wav` | 0.60 | -18.4 | -0.6 | - |
| sfx | `sfx/pfx_candle_light.wav` | 2.00 | -14.7 | +0.4 | 真峰值超满刻度 |
| sfx | `sfx/pfx_ink_splash.wav` | 1.50 | -13.6 | +3.0 | 真峰值超满刻度 |
| sfx | `sfx/pfx_page_flip.wav` | 0.80 | -17.9 | +0.4 | 真峰值超满刻度 |
| sfx | `sfx/pfx_stamp_drop.wav` | 1.00 | -18.2 | +0.4 | 真峰值超满刻度 |
| sfx | `sfx/sfx_bell_big.ogg` | 6.49 | -19.2 | -0.3 | - |
| sfx | `sfx/sfx_bell_small.ogg` | 262.66 | -25.3 | -6.9 | - |
| sfx | `sfx/sfx_bird.wav` | 124.53 | -45.8 | -26.5 | - |
| sfx | `sfx/sfx_blood.wav` | 0.55 | -17.1 | -2.2 | - |
| sfx | `sfx/sfx_blood_drop.wav` | 0.35 | n/a | -2.3 | 不可测 |
| sfx | `sfx/sfx_blood_splash.wav` | 0.60 | -20.6 | -1.9 | - |
| sfx | `sfx/sfx_book_flip.ogg` | 3.37 | -33.0 | -14.3 | - |
| sfx | `sfx/sfx_breath_thin.wav` | 12.00 | -37.9 | -25.5 | - |
| sfx | `sfx/sfx_candle.wav` | 2.20 | -24.7 | -8.4 | - |
| sfx | `sfx/sfx_chain.wav` | 1.00 | -15.8 | -3.6 | - |
| sfx | `sfx/sfx_chapter_start.wav` | 1.00 | -13.9 | -3.1 | - |
| sfx | `sfx/sfx_church_bell.mp3` | 3.04 | -19.3 | -7.6 | - |
| sfx | `sfx/sfx_cicada.wav` | 2.40 | -14.7 | -0.9 | - |
| sfx | `sfx/sfx_click.wav` | 0.09 | n/a | -2.8 | 不可测 |
| sfx | `sfx/sfx_clock_tick.mp3` | 2.42 | -20.8 | -6.9 | - |
| sfx | `sfx/sfx_crow_cry.wav` | 1.60 | -17.2 | -0.3 | - |
| sfx | `sfx/sfx_distortion.ogg` | 1.00 | -24.2 | -5.9 | - |
| sfx | `sfx/sfx_doll_creak.wav` | 0.90 | -14.9 | -0.9 | - |
| sfx | `sfx/sfx_door_close.mp3` | 2.40 | -23.8 | -0.1 | - |
| sfx | `sfx/sfx_door_creak.mp3` | 3.27 | -20.6 | -2.7 | - |
| sfx | `sfx/sfx_door_knock.mp3` | 1.15 | -19.0 | -0.1 | - |
| sfx | `sfx/sfx_door_open.mp3` | 3.52 | -16.9 | -0.0 | - |
| sfx | `sfx/sfx_doorbell.wav` | 1.10 | -13.6 | -2.2 | - |
| sfx | `sfx/sfx_ending_reveal.wav` | 2.20 | -13.9 | -2.1 | - |
| sfx | `sfx/sfx_fire.ogg` | 1.71 | -20.9 | -4.7 | - |
| sfx | `sfx/sfx_footsteps.mp3` | 0.50 | -22.5 | -0.1 | - |
| sfx | `sfx/sfx_footsteps_01.mp3` | 0.56 | -26.9 | -0.6 | - |
| sfx | `sfx/sfx_footsteps_02.mp3` | 0.65 | -28.4 | -0.6 | - |
| sfx | `sfx/sfx_footsteps_stone.wav` | 0.28 | n/a | -1.4 | 不可测 |
| sfx | `sfx/sfx_glass_break.wav` | 1.49 | -27.6 | +0.1 | 真峰值超满刻度 |
| sfx | `sfx/sfx_glass_shatter.ogg` | 1.60 | -19.8 | -3.6 | - |
| sfx | `sfx/sfx_heartbeat.mp3` | 3.87 | -22.4 | -7.4 | - |
| sfx | `sfx/sfx_hover.wav` | 0.05 | n/a | -7.4 | 不可测 |
| sfx | `sfx/sfx_hyoshigi.wav` | 0.55 | -24.3 | -1.0 | - |
| sfx | `sfx/sfx_key_turn.mp3` | 2.52 | -25.4 | -0.8 | - |
| sfx | `sfx/sfx_lock.wav` | 0.20 | n/a | -3.6 | 不可测 |
| sfx | `sfx/sfx_lock_ancient.mp3` | 5.21 | -23.9 | -3.5 | - |
| sfx | `sfx/sfx_musicbox_lullaby.mp3` | 7.57 | -11.6 | +0.2 | 真峰值超满刻度 |
| sfx | `sfx/sfx_musicbox_short.mp3` | 5.85 | -11.1 | -0.1 | - |
| sfx | `sfx/sfx_musicbox_toy.mp3` | 16.02 | -14.4 | -0.0 | - |
| sfx | `sfx/sfx_page_turn.mp3` | 0.45 | -29.2 | -2.9 | - |
| sfx | `sfx/sfx_paper.mp3` | 1.02 | -18.2 | -3.1 | - |
| sfx | `sfx/sfx_paper_01.mp3` | 0.93 | -19.3 | -3.3 | - |
| sfx | `sfx/sfx_paper_02.mp3` | 0.65 | -16.8 | -2.2 | - |
| sfx | `sfx/sfx_rain.ogg` | 60.26 | -22.5 | -0.5 | - |
| sfx | `sfx/sfx_revelation.ogg` | 4.00 | -17.2 | -3.9 | - |
| sfx | `sfx/sfx_shoji_slide.wav` | 0.62 | -14.3 | +0.3 | 真峰值超满刻度 |
| sfx | `sfx/sfx_slash.wav` | 0.50 | -14.4 | -0.3 | - |
| sfx | `sfx/sfx_snow_step.wav` | 0.34 | n/a | -0.6 | 不可测 |
| sfx | `sfx/sfx_taiko_hit.wav` | 1.60 | -21.5 | -0.2 | - |
| sfx | `sfx/sfx_thunder.ogg` | 9.05 | -29.3 | -9.0 | - |
| sfx | `sfx/sfx_water.ogg` | 96.29 | -22.3 | +1.2 | 真峰值超满刻度 |
| sfx | `sfx/sfx_water_drop.ogg` | 16.83 | -44.2 | -18.1 | - |
| sfx | `sfx/sfx_whisper.mp3` | 7.78 | -18.0 | +0.3 | 真峰值超满刻度 |
| sfx | `sfx/sfx_wind.ogg` | 60.50 | -24.5 | -8.3 | - |
| sfx | `sfx/sfx_wind_chime.ogg` | 30.14 | -25.3 | -1.2 | - |
| ambience | `sfx/ambience_cicada.ogg` | 60.00 | -19.0 | -2.7 | - |
| ambience | `sfx/ambience_crowd_festival.ogg` | 60.00 | -17.1 | -0.7 | - |
| ambience | `sfx/ambience_fireplace.mp3` | 14.08 | -24.8 | -2.1 | - |
| ambience | `sfx/ambience_footsteps.wav` | 24.00 | -22.7 | -1.6 | - |
| ambience | `sfx/ambience_heartbeat.wav` | 5.00 | -20.5 | -3.4 | - |
| ambience | `sfx/ambience_indoor_air.ogg` | 30.01 | -23.9 | -8.9 | - |
| ambience | `sfx/ambience_night_insects.ogg` | 60.00 | -19.7 | -0.8 | - |
| ambience | `sfx/ambience_rain.mp3` | 335.20 | -24.0 | -1.0 | - |
| ambience | `sfx/ambience_rain.wav` | 30.00 | -27.2 | -16.6 | - |
| ambience | `sfx/ambience_stream.ogg` | 60.00 | -13.9 | -0.3 | - |
| ambience | `sfx/ambience_water_well.ogg` | 60.00 | -25.1 | -1.1 | - |
| ambience | `sfx/ambience_wind.wav` | 30.00 | -27.1 | -11.3 | - |
| other | `sfx/clock_tower.wav` | 5.50 | -15.2 | -0.9 | - |
| other | `sfx/dialogue_door.wav` | 1.59 | -13.4 | -1.4 | - |
| other | `sfx/thud.wav` | 0.38 | n/a | -2.3 | 不可测 |

## 三、WARN（0）

_无_

## 四、INFO（0）

_无_

## 五、试听合辑

- `outputs\音频试听合辑.wav`（46.7s）
- 顺序：1 sfx_click.wav · 按钮点击 → 2 sfx_hover.wav · 菜单悬停 → 3 sfx_chapter_start.wav · 章节开始提示 → 4 sfx_ending_reveal.wav · 结局揭示 → 5 sfx_slash.wav · 斩撃 → 6 sfx_blood.wav · 血液 → 7 sfx_blood_drop.wav · 血滴 → 8 sfx_blood_splash.wav · 血溅 → 9 sfx_chain.wav · 铁链 → 10 sfx_candle.wav · 蜡烛火苗 → 11 sfx_lock.wav · 上锁 → 12 sfx_footsteps_stone.wav · 石阶脚步 → 13 sfx_doorbell.wav · 门铃 → 14 ambience_wind.wav · 风（合辑取前 6s） → 15 ambience_rain.wav · 雨（合辑取前 6s） → 16 ambience_heartbeat.wav · 心跳（4s 循环） → 17 ambience_footsteps.wav · 脚步（合辑取前 6s）