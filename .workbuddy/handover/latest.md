# 会话交接 · 有翼之暗开发项目（副本）／skill 旧环境路径清理（QA251）

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`。

## 一句话状态（2026-12-25 · QA251）

清理项目 skill references 中残留的旧环境/旧路径：`game-bug-hunt/references/分诊与三件套.md` 的 `envs/default` 改走 `env_doctor.py`【5】，并给 cv2 安装步骤补「须主人批准」；`reachability-audit/references/回归保护与项目落地.md` 去掉失效 `~/.workbuddy/...` 现役命令路径；`renpy-multi-system-vn-workflow/references/章节生产与美术流程_15-27.md` 转码改用已验证存在的 vendor ffmpeg（保持原 CRLF 683 行）。另将 `.dsh/skills/renpy-multi-system-vn-workflow/.tmp_13b.md`／`.tmp_14b.md`（与正式 references 字节等价的旧草稿）移入 `.trash/` 可逆退役区。

## 当前状态与基线

- 本轮改动：上述 3 个 tracked reference 文件；移交 2 个 ignored `.tmp` 草稿到 `.trash/`（保留可逆）；交接与日志 qa251 备份。
- QA250 已完成并推送（`main 48aea49c`／`public-full dd93e884`）：`check_jump_label_define.py` 增维度④防 tracked 脚本依赖仅未跟踪文件 label，对照与登记表同步。
- 本轮收尾读数以当天日志 QA251 条目为准；写中文文件保持原行尾（CRLF 文件须传 `\r\n`），提交用显式路径。
- 已知基线：本机 `renpy.exe ... lint` 启动崩溃 `3221225477`（既存环境问题）；`check_deps.py`/`check_flow_coverage.py` 的 REVIEW 是既有筛查器候选。

## 下一步（未获授权前⛔ 不动手）

1. **常规收尾**：按需跑 `python tools/run_checks.py --closeout --quiet`。
2. **`.trash/` 退役区**：`python tools/trash_retire.py` 干跑查看超期项；本轮移入的是 2026-11-15 旧草稿，留待 14 天后或主人确认再清。
3. **`MEMORY_DETAIL.md`**：约 1.55M 字符，大量门禁/编号依赖，⛔ 不批量删，只随触及章节局部压缩。
