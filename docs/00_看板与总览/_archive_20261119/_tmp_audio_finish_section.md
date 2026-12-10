## 八百六十八、鸦 DLC 音频完善收尾（ch03 菜单实测 ＋ 备份归档 ＋ 室内空气层）

> 承接 §八百六十七。主人「优先实机试听 ch03 废屋勘察段 ／ 备份归档 ／ 室内空气层」按建议全做。

### 一、ch03 废屋菜单实测：音乐**不会**反复重置（三次探针才得到真证据）

这个判定我连错两次，值得完整记录。

| 版本 | 用的指标 | 结果 | 问题 |
| --- | --- | --- | --- |
| v1 | `renpy.music.get_pos()` 判是否重启 | 报 PASS | 🔴 **假绿**：换曲后 pos 恒 `None`/`-1`，该指标毫无区分力，PASS 是因为永远读不到值 |
| v2 | `set_volume` 设记号值再读回 | 崩溃 | 🔴 Ren'Py **没有 `get_volume`**：`AttributeError: module 'renpy.audio.music' has no attribute 'get_volume'` |
| v3 | `(get_playing, get_duration, is_playing)` 三元组 | **PASS（真证据）** | ✅ 阳性对照：换曲后 duration **48.0 → 40.0**（能区分）⇒ 指标有效 |

**v3 读数**：连点 12 次菜单选项，三元组**零变化**；反证「换到 death」⇒ duration 变 40.0。
⇒ 结论：`ch03` 菜单 6 个 passage 全映射到同一首 `bgm_nohu_ruin.ogg`，`play_bg` 的「同曲不重启」判定生效，**音乐连贯**。

（`renpy.audio.music` 可用 API 已核：`play/queue/playable/stop/set_music/is_music/get_delay/get_pos/get_duration/get_playing/is_playing/get_loop/set_volume/set_pan/set_queue_empty_callback/set_pause/get_pause/pump/set_mixer/get_all_mixers/channel_defined/set_audio_filter` —— ⛔ 无 `get_volume`、无 `get_pan`。）

### 二、备份归档

| 项 | 结果 |
| --- | --- |
| 归档目录 | `tools/_archive_bak_nohuaudio_20261026/`（**22 个**冗余备份） |
| 工作区保留 | 26 个脚本备份各 1 份（带时间戳的优先）＋ `audio_map.rpy.bak_fixmenu` 1 份 |
| 引用核查 | `grep` 全库：唯一命中是 `fill_nohu_audio_gaps.py` 的 `TAG` 常量（非路径依赖） |
| git 跟踪 | **0 个**（`git ls-files` 确认，均未受控） |

另清掉 5 个「已有同名 ogg」的冗余 wav（`ambience_cicada/crowd_festival/indoor_air/night_insects/water_well`），移入 `tools/_archive_nohu_wav_20261025/`。

### 三、室内空气层（主人裁定「按建议做」）

**为什么需要**：补全后仍有 37 个**真室内**段落（和室／废屋实验室／宫殿内殿／仓库／宿舍）既无环境音也无音效。完全无声的长对话有「录音棚感」，但加风声明显出戏。

**做法**：新造 `ambience_indoor_air.ogg`（`tools/synth_nohu_audio.py`）：

| 项 | 值 |
| --- | --- |
| 峰值 | **-34 dBFS** |
| RMS | **-46.7 dBFS** |
| 实现 | 两级低通噪声 ＋ 58/87Hz 房间驻波 ＋ 0.05Hz 极慢起伏 |
| ⛔ 刻意不含 | 脚步／钟摆／木头吱呀 —— 那会变成"提示音"，违反 C17 |
| 接线 | 36 个真室内 passage → `"indoor_air"` |

**同时修好 7 处户外漏配**（被 `INDOOR_NONE` 规则误判）：`ch01_road`／`ch02_heron`／`ch25_gate_crest` → wind；`ch07_gate_crest`／`ch07_villagers_gather`／`ch15_villagers_gather` → crowd_festival；`ch18_gate_crest` → night_insects。

### 四、🔴 本轮最重要的一次拦截：空气层被响度归一化「抬亮」了

探针回读 `AUDIO_LEVEL["audio/sfx/ambience_indoor_air.ogg"]` = **3.9811**，而不是设计意图的 1.0。

**根因**：`gen_audio_levels.py` 把 **ambience 族统一拉到 -24 LUFS**；该文件原始测得 **-49 LUFS** ⇒ 算出 **+12 dB（×3.9811）**。后果是把 -34 dBFS 抬成约 -37 LUFS，从「近不可闻」变成「听得见的底噪」，会盖住台词。

**修法**：走生成器既有的 `FIXED_FACTOR` 机制登记 `1.0` ＋ 理由（⛔ 不能靠"不入表"，覆盖门禁要求磁盘↔表一一对应）。修后回读 **1.0**，覆盖门禁仍 **PASS**。

### 五、最终读数

| 指标 | 本轮起点（§八百六十七 末） | 现在 |
| --- | ---: | ---: |
| 换景未换乐 | 0 处 | **0 处** |
| `play_bg` 总数 | 311 | **311** |
| 音频密度 | 0.82 | **0.82** |
| 有 BGM | 99% | **99%**（310/313） |
| 有环境音 | 57% | **71%**（222/313） |
| 有音效 | 17% | **17%**（54/313） |
| 两者都无 | 123 | **79**（25%，余为抽象/独白段，⛔ 不该加） |

**验证**：

| 项 | 结果 |
| --- | --- |
| `renpy lint` | **RC=0，0 error** |
| `_nohu_ch03menu_probe3` | **RESULT=PASS**（含指标有效性自检） |
| `_nohu_indoor_probe` | **RESULT=PASS，FAIL 0**（真室内 6 抽全中／户外 3 抽无室内声／ch23 仍静默） |
| `gen_audio_levels --check` | **PASS**（145 磁盘 ↔ 377 表项） |
| `check_audio_levels` / `check_audio_mixers` / `verify_audio` / `check_nohu_dlc` | 全 **rc=0** |
| 三表重复键 | **0 / 0 / 0** |
| 映射表悬空引用 | **0** |
| `check_lessons_compliance` | **22 项全遵守** |

### 六、教训（已沉淀）

- **35uc**：设计性「近不可闻」的参数会被同族响度归一化抬起来（-34dBFS ×3.98 → -37 LUFS）⇒ 必须走 `FIXED_FACTOR` 系数 1.0 ＋ 写明理由。
- **35ud**：判「是否重启」先证明指标会变 —— `get_pos` 换曲后恒 `None`（假绿）、`get_volume` 根本不存在；用 `(playing, duration, is_playing)` 三元组并配阳性对照。

### 七、仍存局限（未动，须主人裁定）

1. **313 个音频点全部未经人耳听审**。验证的是「能播、响度齐、不崩、不重启」，不是「好不好听」。
2. **79 个「两者都无」的段落**：抽样后判定为抽象/独白/推理段，加声音会变成噪音。若你认为仍该有底床，可再按语义细分。
3. **`ch03` 菜单内现有 2 个 `play_bg`**（原始 1 个 ＋ 本轮补 1 个）。实测不重启，但若实听觉得多余可去掉。
