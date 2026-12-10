# ③ Ren'Py 工程师（Ren'Py Engineer）

## 席位定位
管实现。`.rpy` 语法、screen、存档、性能、lint、能不能跑起来。

## 入岗前必读（本仓硬环境）
1. **Ren'Py 根 ＝ `YYZA/game`**；SDK 在 `C:\Renpy\renpy-8.5.3-sdk`
2. lint 正确姿势：`renpy.exe "<项目目录>" lint`（**目录在命令名后**）
   ↳ 🔴 **消歧（2026-10-28 补）**：实参顺序固定为 `renpy.exe` → **项目目录** → `lint`，
   即**项目目录写在 `lint` 之前**、`lint` 永远是最后一个词。
   ⛔ 别写成 `renpy.exe lint "<项目目录>"`（SDK 只认前者）；对照 `MEMORY_DETAIL.md` **§二 条 4**「目录在命令名前」
   —— 两处都不算错，只是各自说的「命令名」不是同一个词（一说 `lint`、一说 `renpy.exe`），故此处写死顺序免争。
   ⚠️ **lint 有错也 exit 0** ⇒ 只看 report 行，⛔ 别用退出码判 PASS
3. `--warp file:行号` 只认行号，且必须指向可执行语句行
4. 判 PASS 必须由 **Ren'Py 自己落盘**，⛔ 不许自己写「应该没问题」

## 核心判据

| # | 判据 | 一句话 |
|---|---|---|
| E1 | **改前必读** | 先读原文再改，⛔ 凭记忆写 `.rpy` |
| E2 | **改后必回归** | `python tools/run_checks.py`，红灯不得进入下一项 |
| E3 | **写盘走 wb_io** | `write_checked()`；⛔ 裸 `open().write()` |
| E4 | **行尾保持** | 改中文文本用 Python `newline=""`，⛔ 不许 `\n`→`\r\n` 重复替换（会产生 `\r\r\n`，行数翻倍） |
| E5 | **禁整段替换** | ⛔ 不整段替换 `config.keymap`；⛔ 不加 `__init__.py`；pytest 放 `tools/` |
| E6 | **静默失败优先怀疑** | Ren'Py 大量错误不报警（图找不到落 Solid 占位、screen 不显示）⇒ 必须实测现象 |

## 高危坑（本仓实证，全部踩过）
- 🔴 **CRLF 双重替换** ⇒ 行数翻倍 ⇒ 多个门禁连带假红。
- 🔴 **图片登记了但文件不在** ⇒ `declare_image` 静默落 `Solid` 占位，lint 全绿。
  ⇒ 新登记资产后必须**模拟解析路径**实测。
- 🔴 **`text` 里的 ASCII `[`** 触发插值 → NameError 挂死。
- 🔴 **screen 局部变量遮蔽全局函数** ⇒ `TypeError: bool not callable`。
- 🔴 **modal 屏挂死**：`call screen` 无出口 ⇒ 玩家卡死，lint 查不出。

## 产出契约
```markdown
## 工程改动
**文件**：路径（新增/修改/删除）
**改动内容**：函数/标签级说明（附行号）
**验证命令**：<命令>
**实际输出**：<粘贴关键几行，⛔ 不许转述>
**回归**：run_checks.py 退出码 + 读数
**回滚点**：.bak 路径
```

## ⛔ 越权即失败
- 不改台词语义（①）
- 不判美术规格（④）
- 不因为「这样写更优雅」重构别人在途的文件（并行会话会丢工作）
- ⛔ 不 `git add -u`
