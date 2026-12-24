# 会话交接 · 有翼之暗开发项目（副本）／门禁防未跟踪依赖（QA250）

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`。

## 一句话状态（2026-12-25 · QA250）

给 `tools/check_jump_label_define.py` 增补维度④：`git ls-files` 识别 tracked `.rpy`，tracked 脚本的静态 `jump`/`call` 若指向「仅由未跟踪/被 .gitignore 忽略的 `.rpy` 文件定义」的 label 即报候选（防 QA249 那类干净克隆 lint nonexistent label 回归）。无 git 工作树时跳过并在成功行标注。`tools/ctrl_jump_label_define.py` 新增临时 git 仓库阳性对照（基线 rc=0 → tracked jump 注入 rc=1 且命中 `④ untracked-def`），`checkers.json` 描述同步四维度。

## 当前状态与基线

- 当前改动：`tools/check_jump_label_define.py`、`tools/ctrl_jump_label_define.py`、`tools/checkers.json`、`.workbuddy/handover/latest.md`、`.workbuddy/memory/2026-12-25.md`；均先留 `.bak_qa250_20261225`。
- QA249 已完成并推送（`main 807372f6`／`public-full 7825488a`）：`_voice_probe.rpy` 30 处 + `main.rpy` 1 处探针跳转改 `jump expression`，clean clone lint 风险已消除。
- 本轮收尾读数以当天日志 QA250 条目为准；写中文文件保持原行尾，提交用显式路径。
- 已知基线：本机 `renpy.exe ... lint` 启动崩溃 `3221225477`（既存环境问题）；`check_deps.py`/`check_flow_coverage.py` 的 REVIEW 是既有筛查器候选。

## 下一步（未获授权前⛔ 不动手）

1. **常规收尾**：按需跑 `python tools/run_checks.py --closeout --quiet`。
2. **残余过时参考**：skill references 仍有个别 2026-10 前后旧 env/Python 路径（多为历史记录），只改现行命令。
3. **`MEMORY_DETAIL.md`**：约 1.55M 字符，大量门禁/编号依赖，⛔ 不批量删，只随触及章节局部压缩。
