---
name: renpy-multi-system-vn-workflow
description: "在《有翼之暗》或《鸦》DLC 新写章节、修改多系统流程或准备 Ren’Py 改动收尾时使用。核对章节门禁、写入规则和存档兼容。"
agent_created: true
---

# Ren'Py 视觉小说项目全流程实战（本仓《有翼之暗》／《鸦》DLC）

本项目的 Ren’Py 根为 YYZA/game。设计和验证以根目录 AGENTS.md、开发要求与当前 checkout 为准。

| 需要 | 入口 |
| --- | --- |
| 刚改章节或系统 | §8b、§9、§10，以及下列对应的章节参考 |
| 旧设计方案的系统契约 | [旧项目的多系统架构](references/yyza-ai版-多系统架构.md) |
| 章节落盘、剧本资源、立绘或发行前的补充验证 | [§15–27](references/章节生产与美术流程_15-27.md) |

## 8b. 硬约束回归防线（本仓口径 · 2026-10-15 实测 · 2026-10-17 复核）

| 约束 | 本仓实况（实测） | 本仓正确防线 |
|---|---|---|
| 不改 `chapter_01.rpy` | ⛔ **本仓无此文件**（全仓零命中，仅 yyza-ai版有）⇒ 该行**不适用** | 剧本免污染改由 §13 的「先自检再门禁」＋ `check_my_text_style.py` 原引豁免承担 |
| 不改 `config.keymap` | ⚠️ **本仓已增量改过**：`YYZA/game/screens.rpy:839-848`（`toggle_skip=[]`、`screenshot=["K_F12"]`、`toggle_fullscreen=["K_f","K_F11"]`、`skip.append("K_LCTRL"/"K_RCTRL")`） | ⛔ 口径改为「**禁整段替换，只许增量改**」——`config.keymap` 是 Ren'Py 内建绑定的底表，整体覆盖会丢键盘导航 |
| 不加 `__init__.py` | ✅ 成立：`YYZA/` 下零命中 | `find YYZA -name "__init__.py"` 无输出 |
| pytest 门 | ⚠️ 用例在 **`tools/test_*.py`**（`test_attribution_player_logic` / `test_check_glyph_surfaces` / `test_describe_panel` / `test_wb_io`），`YYZA/tests/` 只有截图产物 `results/` | `python -m pytest tools/ -q --tb=short`（⛔ 别跑 `game/game/tests/`） |
| 一键回归 | 本仓有登记表驱动的总门 | `python tools/run_checks.py --quiet`（退出码语义见 `AGENTS.md` §〇·二） |

---

## 9. 双验证门（每次提交前跑）

> ⚠️ **路径按项目二选一**（见开头射程表）：yyza-ai版用下面的原样；**本仓把项目根换成 `YYZA/game`**。

```bash
# 1. pytest
cd <project-root>
python -m pytest game/game/tests/ -q --tb=short      # 本仓：python -m pytest tools/ -q --tb=short

# 期望：全绿，无 regression

# 2. Ren'Py lint
cd <project-root>/game
C:/Renpy/renpy-8.5.3-sdk/renpy.exe . lint           # 本仓：renpy.exe "YYZA/game" lint
```

**本仓实测的 lint 正确姿势（2026-10-15 亲测）**：
- SDK 实际路径大小写是 **`C:\RenPy\renpy-8.5.3-sdk\renpy.exe`**（Windows 大小写不敏感，`C:/Renpy/...` 也能跑，但以 `tools/env_doctor.py` 【2】段输出的命令为准）。
- 两种写法**都 rc=0 且落盘 report 行**：`renpy.exe "YYZA/game" lint` 与 `renpy.exe --lint "YYZA/game"`。
- ✅ **判 PASS 的唯一凭据**：输出里出现 `Ren'Py 8.5.3.26051504 lint report, generated at: …`。
  ⛔ 目录**必须放在命令名后**；⛔ 别用 `python renpy.py`（SDK 拒绝系统 Python，只认 `renpy.exe`）。

**lint 的盲区**：`init python:` 块内的错误 lint 完全不报。若改动落在 `init python:` 里，必须用 `quit` 补充验证：

```bash
cd <project-root>/game                                   # 本仓：cd YYZA/game
rm -f traceback.txt
C:/Renpy/renpy-8.5.3-sdk/renpy.exe . quit                # 本仓：renpy.exe . quit（cwd 已在 YYZA/game）
[ -f traceback.txt ] && head -30 traceback.txt || echo "init clean"
```

---

## 10. 项目定位硬性规则（跨项目）

**本项目是纯游戏项目，与主人的研究方向无关。** 2026-09-13 明确指示"这个是做游戏，跟我的研究没关系，不要挂钩"。

- 不提议把本项目作为研究载体/教学案例/参数空间演示
- 不提议与主人的唯象物理 / EFT / normalizing flows 等研究方向交叉
- 后续规划只考虑游戏本身（游戏设计 / 工程质量 / 玩家体验 / 发布）

---

## 12–13. 台词回改与章节生产

改台词、写新章或排查新章门禁顺序时，查 [章节生产 §12–13](references/chapter-production.md)。

## 13b. 无障碍

新增或改写 screen 的 self-voicing 与 alt 文本时，查 [无障碍检查](references/screen-accessibility.md)。

## 14. 章节收尾验证

核对坏字、台词、图片挂点和静默失败时，查 [章节回归](references/chapter-regressions.md)。

## 14b. 发布构建

准备 Steam 或 itch 构建、校验跨版本存档兼容时，查 [发行构建](references/release-build.md)。
