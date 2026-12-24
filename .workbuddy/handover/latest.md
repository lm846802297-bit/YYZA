# 会话交接 · 有翼之暗开发项目（副本）／项目指令·技能·记忆精简（QA248）

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`；历史交接过程已下沉到各日日志，不在此堆叠。

## 一句话状态（2026-12-25 · QA248）

本轮做「减法」：`AGENTS.md` 由 210 行/16,470 字符压到 83 行/约 5.7K 字符，只保留每会话必用的路线图、总纲、收尾动作、权威源、红线与入口；`MEMORY.md` 由 8,532 字符/245 行压到 3,102 字符/46 行；清掉 `watermark-remover`、`sprite-alpha-repair`、`renpy-multi-system-vn-workflow` 中的失效 WorkBuddy env 旧路径，`skill-maintenance-audit` 的退役沿革长表压成 3 行；本交接页由 25K/482 行旧快照重写为当前薄交接。

## 当前状态与基线

- 上一笔代码/资产修复：QA243–QA247（音频 river/riverbed 键统一为 stream、`run_nohu_audio_probe.py` 隔离夹具修复）已提交并推送 `public-full`；提交号见 `git log`。
- 本轮改动文件：`.workbuddy/memory/MEMORY.md`、`AGENTS.md`、`.workbuddy/handover/latest.md`、`.workbuddy/memory/2026-12-25.md`、`.dsh/skills/watermark-remover/SKILL.md`、`.dsh/skills/skill-maintenance-audit/SKILL.md`、`.dsh/skills/sprite-alpha-repair/references/踩坑与验收闸门.md`、`.dsh/skills/renpy-multi-system-vn-workflow/references/章节生产与美术流程_15-27.md`。本轮收尾回归以当天日志 QA248 条目为准。
- 写入纪律仍生效：中文 .md 用 `wb_io.write_checked` 保持原行尾；`AGENTS.md` 只在收尾改一次，改后跑 `python tools/gen_metrics_snapshot.py` 与 `python tools/verify_agents_inject.py`；提交用显式路径，⛔ 不用 `git add -A/-u/.`。

## 下一步（已留证据锚，未获授权前⛔ 不动手）

1. **`_voice_probe.rpy` 探针悬空跳转（建议先审）**：该文件有 32 个 `jump`，其中 30 个目标 label 只存在于被 `.gitignore` 忽略的本地探针文件，另有 1 个 `_vmap_probe_label` 无定义；`_nohu_audio_probe.rpy` 被忽略但仍被挂载且 manifest 标 `retired_inplace`。干净克隆可能 lint 报未知 label——建议单列审计，再决定迁入/退役/条件挂载。
2. **残余过时参考与巨型 DETAIL**：`.dsh/skills/reachability-audit/references/`、`windows-recycle-delete/references/`、`session-handover/references/crash-recovery.md` 仍见 2026-10 前后的旧 env/Python 路径（部分是历史记录，非现行命令）；`MEMORY_DETAIL.md` 约 1.55M 字符，大量门禁/编号依赖它，⛔ 不批量删，建议只随触及节做局部压缩。
3. **常规维护**：`python tools/run_checks.py --closeout --quiet` 为收尾全量入口；若 `check_deps.py` 等既有 REVIEW 属存量，按登记表 `review_rc` 复核，不当作新 FAIL。
