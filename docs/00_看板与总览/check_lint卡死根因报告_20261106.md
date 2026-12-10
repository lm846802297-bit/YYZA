# check_lint 卡死根因报告

> ## ✅ 已落地（2026-11-18 核实）：	ools/check_lint.py:450 已注入 SDL_VIDEODRIVER=offscreen，lint 卡死修复生效。

> 日期：2026-11-06 ｜ 任务：排查 `check_lint` 卡死 ｜ 状态：**根因已锁定并反证实锤**

## 一句话根因

`check_lint` 卡死**不是 lint 慢、也不是并行争抢**，而是：Ren'Py 的 `lint` 命令被强制走
`SDL_VIDEODRIVER=dummy`（无显示环境），在此驱动下硬件渲染器 gl2/angle2/gles2 全部失败、
回退到软件渲染器 `sw` 后，`SWDraw.init` → `pygame.display.set_mode(...)` **陷入 CPU 自旋死循环**。

## 一、check_lint.py 的调用方式与超时设置（取证）

`tools/check_lint.py`：

- **L78** `TIMEOUT = 600`（包装器自身给 lint 进程 600s）
- **L375-379** 调用方式：
  ```python
  r = subprocess.run([renpy, os.path.abspath(PROJ), "lint"],
                     capture_output=True, timeout=TIMEOUT)
  ```
  即 `renpy.exe <YYZA绝对路径> lint`；**`capture_output=True` 把 stdout/stderr 全缓冲到进程退出才返回**
  ⇒ 超时被杀时拿不到任何输出，表现为"报告空"。
- 退出码 `3` = 环境缺失 / **超时**。

> 本轮排查用**流式重定向**（`Popen` + 文件重定向 + 周期采样）绕开 `capture_output` 缓冲，
> 才第一次在进程未退出时实时看到报告头。

## 二、lint 启动阶段逐段定位（YYZA/log.txt 取证）

lint 每次运行都写 `YYZA/log.txt`，记录引擎启动各阶段耗时。卡死现场（00:28:41 / 01:05:50 两次一致）：

| lint 启动阶段 | 耗时 | 状态 |
|---|---|---|
| Early init / Loading script / init code / ATL / screen analysis | 605ms / 519ms / 5ms … | ✅ 全部完成 |
| **lint report 头生成** | `generated at: 00:28:41` | ✅ 已打印 |
| 渲染器初始化 gl2 / angle2 / gles2 | `video driver (dummy)` → 无 OpenGL 三连失败 | ⚠️ 报错但继续 |
| **`Initializing sw renderer:`** | **之后 log.txt 永久冻结** | 🔴 **卡死在此** |

- `log.txt` 在 `Initializing sw renderer:` 行后**冻结 411s+ 无新行**（探针实测）。
- **CPU 自旋实锤**：lint 进程实际运行 188s / 291s 时，累计 CPU 时间已达 **184.9s / 285.7s ≈ 98% 占用**
  ⇒ 不是挂起等待（I/O/锁），是**真在烧 CPU 的死循环**。
- `stdout`（流式）全程只有 78 字节 = 一行报告头，无任何进度。

## 三、引擎侧源码链路（为何 lint 会初始化渲染器 + 卡在哪一行）

1. **lint 命令为何设 dummy 驱动** — `renpy/arguments.py`：
   - `register_command("lint", renpy.lint.lint)` **未传 `uses_display`**（默认 False）；
   - `post_init()` 中：`if not display[command]: os.environ.setdefault("SDL_VIDEODRIVER", "dummy")`
     ⇒ lint 强制 `SDL_VIDEODRIVER=dummy`（这就是 log 里 `video driver (dummy)` 的来源）。
2. **渲染器顺序** — `renpy/display/core.py` `get_draw_constructors()`（L1094）：
   Windows 上 `renderers = ["gl2", "angle2", "gles2"] + ["sw"]`；
   `dummy` 驱动无 OpenGL ⇒ 前三个硬件渲染器 `init` 全部 `False` ⇒ 落到 `sw`。
3. **卡死的那一行** — `renpy/display/swdraw.py` `SWDraw.init`（L685 起），其中：
   ```python
   self.screen = pygame.display.set_mode((scaled_width, scaled_height), 0, 32)
   ```
   在 `dummy` 驱动下这一步**不返回、CPU 自旋**。

## 四、反证实验（一击锁定根因）

改 `SDL_VIDEODRIVER` 三向对照（同一台机、同一刻、同一工程）：

| 视频驱动 | 结果 | stdout | Statistics |
|---|---|---|---|
| `dummy`（lint 默认强制） | **卡死 >420s，被 kill** | 停在报告头 78B | ❌ 无 |
| `windib`（Windows 真驱动） | **卡死 >240s，被 kill** | 停在报告头 78B | ❌ 无 |
| **`offscreen`** | **10s 跑完 rc=0** | 完整报告 | ✅ **有** |

`offscreen` 驱动下 lint **10 秒**打出完整 Statistics：

```
The game contains 15,640 dialogue blocks, containing 16,093 words and 386,777 characters
The game contains 282 menus, 1,374 images, and 246 screens.
```

> **结论**：lint 的脚本分析本身**极快（10s）**，卡死**只在**显示初始化阶段的 `dummy` 驱动上。
> 换 `offscreen` 绕开 sw 渲染器即可跑通 ⇒ 反证 `SWDraw.init` 在 `dummy` 下自旋就是根因。

## 五、排除项（已逐一证伪）

| 假设 | 结论 |
|---|---|
| lint 慢 / 脚本规模大 | ❌ offscreen 下 10s 跑完，分析极快 |
| 并行会话争抢 GPU/锁 | ❌ 空窗（renpy=0）下单独跑仍卡死；且 offscreen 同样条件 10s 通过 |
| `--safe-mode` 可解 | ❌ `safe_mode` 强制 `renderers=["sw"]`，正是卡死处 |
| 风格错误导致 lint 挂死 | ❌ 卡在渲染器 init，早于任何脚本判定；offscreen 下脚本全分析通过 |
| 我本批改动引入 | ❌ 本批仅改 4 个 .md（不被 renpy 编译），与渲染器无关 |
| `capture_output` 导致卡死 | ❌ 它只影响"超时时能否看到输出"，非卡死原因（流式重定向同样卡死） |

## 六、根因定性与修复方向（⚠️ 未落地，仅方向）

**定性**：`check_lint` 卡死 = **Ren'Py 8.5.3 引擎在 `SDL_VIDEODRIVER=dummy` 下 sw 渲染器 `set_mode` 自旋**，
属**引擎/环境层面**，非工程 .rpy 缺陷。

**修复方向（供主人裁定，本轮未改）**：
1. **首选**：让 lint 走 `offscreen` 驱动 —— 在 `check_lint.py` 启动 lint 前注入
   `env["SDL_VIDEODRIVER"]="offscreen"`（并 `SDL_AUDIODRIVER="dummy"`），10s 即过。
   风险：需验证 `offscreen` 下 lint 判定与 `dummy` 下**语义等价**（报告内容一致）。
2. 备选：给包装器加 `--static` 静态档（不拉真渲染器），但会失去引擎真实加载验证。
3. 兜底：把 `check_lint` TIMEOUT 语义固化为"环境受限"（判据 35st），与真缺陷分开计数。

> 红线：改 `tools/check_lint.py` / 任何 `tools/` 均须先获主人明示授权；本任务为**只读排查**，
> 仅产出本报告与临时探针（`tools/_lint_stall_probe.py`、`_lint_refute_probe.py`，gitignored 不进提交）。

## 七、offscreen 语义等价验证（为改 check_lint.py 铺路 · 已实测）

> 目的：第六节「修复方向①注入 offscreen」落笔前，先验证 offscreen 下的 lint 判定
> 是否与「真判定」语义等价、能否稳定复现。**改 `check_lint.py` 本轮未动。**

### 7.1 可复现性 ✅ 已证（三臂 md5 全等）

同一台机、同一刻跑 3 份独立 offscreen 报告（A=第四节反证留存、B/C=本轮新跑，C 额外加 `--error-code`）：

| 报告 | 字节 | 行数 | 去时间戳 md5 | rc |
|---|---|---|---|---|
| A 留存 offscreen | 2787 | 59 | `9f3c0e38…` | 0 |
| B 新跑 offscreen | 2787 | 59 | `9f3c0e38…` | 0 |
| C 新跑 --error-code | 2787 | 59 | `9f3c0e38…` | 0 |

- 唯一差异 = `generated at:` 时间戳行；剔除后**净差异 0 行、md5 三臂全等**。
- **Statistics 三臂完全一致**：`15,640 dialogue blocks / 16,093 words / 386,777 chars`、
  `282 menus, 1,374 images, 246 screens`。
- stderr 三份均空。⇒ offscreen 下 lint 判定**稳定可复现**，非 flaky。

### 7.2 真 lint 静态判定是干净的 ✅

`renpy/lint.py` 源码证实：所有判定检查（`check_styles`/`image_manipulators`/`unreachables`/
`orphan_tl`/`python_warnings`，**L1255-1271**）都在 `print("Statistics:")`（**L1303**）**之前**
跑完；`problem_listing` 仅在 problems 非空时才打印。本报告这些 problem 段**全部为空**
⇒ **真判定 = 0 硬错 / 0 警告**（静态分析完整通过）。

### 7.3 解析器坑 ⚠️ offscreen 环境噪声会被误判成硬错（关键产出）

报告 L3-47 混入一段 `Full traceback:` — 根因是**并行会话的 gitignored 探针
`game/_probe_twoview.rpy`**（`git check-ignore` rc=0、`git ls-files` rc=1 ⇒ 归并行会话，
**非本批产物**）在 lint 启动期执行 game code 到 `call_screen`，offscreen 下 `set_mode` →
`GL2Draw.init` 抛 `renpy.pygame.error.error: offscreen not available`（**探针运行期崩溃，
非 lint 静态分析产物**）。

喂进 `check_lint.py` 真实解析器实测后果：

```
parse_report(offscreen报告) => errors=3 / warns=41 / stats=3
  errors = ["Full traceback:", "offscreen not available" ×2]   ← 关键词 "error"/"traceback" 误判
  judge_errors: 3 条全部抽不到 .rpy 路径 => 判据 L219「抽不到路径一律进 hard(严方向)」
  => 门禁判 FAIL
```

即：**直接注入 `SDL_VIDEODRIVER=offscreen`，现有解析器会把这条环境噪声当硬错拦红门禁**，
尽管工程真实判定是 0 硬错 0 警告。⇒ 注入必须**同步**处理该噪声。

> ⛔ **已证伪的绕法**：`--filename <file>` **不能**避开此崩溃 —— `lint.py L1106-1108`
> 显示它只做 `sys.stdout = f`（重定向输出），**不阻止** L1115 `execute_default_statement` /
> L1118 `call_in_new_context` 执行 game code。traceback 与输出通道无关，实测证实。

## 八、check_lint.py 注入改法方案（⚠️ 待主人裁定 + 授权，本轮未改）

**改动点 A — 注入 offscreen 驱动**（对应第六节方向①）：
`tools/check_lint.py` L375-379 的 `subprocess.run(...)` 加 `env=`，在继承当前环境基础上
覆盖 `SDL_VIDEODRIVER="offscreen"`（+ 可选 `SDL_AUDIODRIVER="dummy"`）。
收益：10s 级跑完、绕开 sw `set_mode` 自旋。风险见改动点 B。

**改动点 B — 解析器降噪（必须与 A 同步）**：
在 `parse_report` / `judge_errors` 识别并降级 offscreen 特有的**环境崩溃行**——特征为
**无 `.rpy` 路径、且非 `File "x.rpy", line N:` 形态**的 `offscreen not available` / 其 traceback
引导行。区分依据：**真 lint 硬错走 `Errors:` 段且带 `x.rpy:N` 定位**（`_PARSE_ERR_RE` 可抽到路径），
环境噪声两者皆无。降级为「环境受限」类提示（不进 hard、不拦退出码）。

| 方案 | 内容 | 取舍 |
|---|---|---|
| ①注入+降噪（推荐） | 改动点 A + B | 拿到真实判定、10s 过；代价=动判据须配阳性对照 |
| ②仅注入 | 只改 A | 会被自己的噪声拦红 ⇒ ❌ 不可行 |
| ③仅降噪不注入 | 只改 B | 不解决卡死 ⇒ ❌ 不解决根因 |
| ④兜底 | TIMEOUT 语义固化为「环境受限」（判据 35st） | 与真缺陷分开计数，但不修复 |

> 红线：A/B 均属改判据，**须主人明示授权才动 `tools/check_lint.py`**；方案①落地须配
> 阳性对照（注入一段假 `offscreen not available` 证明能被降噪、真 `x.rpy:N` 硬错仍判红）。

## 附二、交接注记：`game/_probe_twoview.rpy` 污染 lint 报告

- `game/_probe_twoview.rpy`（14071B，mtime 11-04 01:06）**归并行会话**（gitignored +
  untracked，非本批产物）。它在 lint 启动期开屏崩溃，会向**任何** offscreen/dummy lint
  报告注入一段 `Full traceback: … offscreen not available`。
- ⛔ **不代动该文件**。在此注记：**lint 报告受其污染**——任何下游解析（含 check_lint）
  读到 `offscreen not available` traceback 时，须先按 §7.3 归因（能否抽到 `.rpy` 路径、
  是否并行探针运行期崩溃），不得当真 lint 硬错。该探针移除后，offscreen 报告应回到纯静态判定。

## 附：临时产物（本轮生成，gitignored）

- `tools/_lint_stall_probe.py`（流式卡死定位探针）／`tools/_lint_stall_probe_result.txt`（411s 冻结证据）
- `tools/_lint_refute_probe.py`（反证探针）／`tools/_lint_offscreen_stdout.txt`（10s 通过证据）
  ／`tools/_lint_windib_stdout.txt`（windib 同样卡死证据）
- `tools/_lint_stdout.txt`（dummy 流式 stdout，78B = 仅报告头）