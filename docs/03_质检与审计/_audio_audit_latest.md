# 音频系统审计报告（自动生成）

> 生成时间：2026-10-11 01:42 · 工具：tools/verify_audio.py · 依据：docs/02_系统设计/有翼之暗_音频系统设计_20260914.md

## 结论

| 级别 | 数量 | 处置 |
|---|---|---|
| FATAL | 0 | 上线前必清（资产缺失/通道未注册） |
| WARN | 2 | 不阻断，建议整改 |
| INFO | 17 | 现状说明 |

## FATAL — 必须清理（0）

_无_

## WARN — 规范建议（2）

- `[命名] sfx: 'pfx_book_close.wav' 缺 sfx_/ambience_ 前缀`
- `[命名] sfx: 'thud.wav' 缺 sfx_/ambience_ 前缀`

## INFO — 现状（17）

- `[孤儿] audio/bgm/bgm_awakening.flac 未被任何映射引用`
- `[孤儿] audio/bgm/bgm_meta_space.flac 未被任何映射引用`
- `[孤儿] audio/sfx/clock_tower.wav 未被任何映射引用`
- `[孤儿] audio/sfx/dialogue_door.wav 未被任何映射引用`
- `[孤儿] audio/sfx/pfx_candle_light.wav 未被任何映射引用`
- `[孤儿] audio/sfx/pfx_ink_splash.wav 未被任何映射引用`
- `[孤儿] audio/sfx/pfx_page_flip.wav 未被任何映射引用`
- `[孤儿] audio/sfx/pfx_stamp_drop.wav 未被任何映射引用`
- `[孤儿] audio/sfx/sfx_distortion.ogg 未被任何映射引用`
- `[孤儿] audio/sfx/sfx_glass_shatter.ogg 未被任何映射引用`
- `[孤儿] audio/sfx/sfx_revelation.ogg 未被任何映射引用`
- `[通道] ambience 已在 systems/audio_system.rpy 注册`
- `[通道] ui 已在 systems/audio_system.rpy 注册`
- `[通道] ambience 使用点 4 处（audio_map.rpy:780, audio_map.rpy:789, audio_map.rpy:820, audio_map.rpy:856）`
- `[通道] ui 使用点 1 处（audio_map.rpy:905）`
- `[变体] 'footsteps' 发现 2 个变体（sfx_footsteps_01.mp3…）`
- `[变体] 'paper' 发现 2 个变体（sfx_paper_01.mp3…）`
