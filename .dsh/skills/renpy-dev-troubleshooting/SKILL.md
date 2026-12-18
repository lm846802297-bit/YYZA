---
name: renpy-dev-troubleshooting
description: "诊断《有翼之暗》的已知 Ren’Py 运行症状，例如启动崩溃、lint 错误、screen 渲染、转场、存档或探针失败。按症状查对应验证方法。"
agent_created: true
---

# Ren'Py 8.5 开发排障手册

面向「自建 gui.rpy + 中文 Ren'Py 项目」的实战排障。所有结论均在本机 Ren'Py **8.5.3.26051504** 实测。

环境：SDK 在 `C:\Renpy\renpy-8.5.3-sdk`，引擎入口 `renpy.exe`，本项目脚本根为 `YYZA/game`。

---

先按症状确定验证入口。运行命令和日志判据见 §1，已知引擎与 screen 问题见 §2–5。存档、探针、转场等案例见 [排障细节与决策树](references/排障细节与决策树.md)。

## 1. 验证命令：先搞清楚每个命令能查什么（最重要）

| 命令 | 作用 | 能查出 | 查不出 |
|---|---|---|---|
| `renpy.exe <basedir> lint` | 语法+静态检查，**会执行 `define` 语句** | 语法错、`define` 行运行时错、`_gui_images()` 类 post_init 错 | **`init python:` 块内的错误**（不报，仍 exit 0）|
| `renpy.exe <basedir> quit` | **跑完整 init 阶段然后退出**（不弹窗）| init python 块错误、store 初始化异常 | 运行期（label/screen 交互）问题 |
| `renpy.exe <basedir> compile` | 编译并**会真正启动游戏窗口**（会阻塞，别用）| — | — |

> ⚠️ **最大的坑**：`init python:` 块的错误 lint 完全查不出来，exit 0 给人虚假安全感。
> 判断标准：改动落在 `define` 还是 `init python:`——后者**必须**用 `quit` 验。
> 已注册命令只有 5 个：`run` / `lint` / `compile` / `rmpersistent` / `quit`。

> 🔴 **捕获 `lint` 输出本身也有坑（2026-10-12 实测）**：PowerShell 里 `& renpy.exe <proj> lint *> 文件`
> 和 `$out = & renpy.exe <proj> lint 2>&1` **两种写法都得到 0 字节**，而 `$LASTEXITCODE` 仍为 **0**
> ⇒ 极易被误判成「lint PASS」（lint 有错本来就 exit 0）。✅ 用本项目包装器
> `python tools/check_lint.py`（内部 `subprocess.run(..., capture_output=True)`，给出硬错/警告条数＋统计行；
> rc 语义 0=PASS/1=硬错/2=仅警告/3=环境缺失）。⛔ 别用 `Get-Content`/`Select-String` 直接读 `renpy.exe` 的输出。
> 🔴 **真机探针取证：用「纯状态」法，⛔ 别在 modal 屏后 `renpy.pause`（2026-10-12 实测）**：探针在
> `renpy.show_screen("<modal 屏>")` 之后调 `renpy.pause(0.4)` ⇒ **死循环**（CPU 稳定 **1 秒/秒**烧满一核、
> 进程 `Responding=True`、无 traceback、无截图、结果文件不生成，只能靠超时杀）——该形态＝`modal True` 屏
> ＋顶层 `timer`。✅ 正解＝**不做任何交互**，直接读状态：`renpy.get_screen(name)`（在不在屏上）＋
> `renpy.exports.scene_lists().get_zorder_list(layer)`（层序＝显示用 zorder）；探针自己 `renpy.quit()` 退出、秒级完成。
> ⚠️ 断言「显式 `_zorder=250` 覆盖屏体声明」**只能读场景表**——`renpy.get_screen(x).zorder` 是**屏体声明值**
> （`renpy/display/screen.py:479`），显示值在 `renpy/display/scenelists.py:937 get_zorder_list()`。
> ⚠️ 探针结果**逐条 `flush`** 写盘（挂起/被强杀不丢已完成证据），另写一份进度文件 ⇒ 挂起时能定位到语句。
> ⚠️ `game/log.txt` 会被**任何** Ren'Py 实例（游戏/lint）覆写 ⇒ ⛔ 别用它的 mtime 判「是否有并行实例在跑」。
> 🔴 **可达性探针：必须给「阻塞屏」写自动推进夹具，否则把屏等待误判成 label 缺失**（2026-11-23 实测 `rt_d0`／`rt_d3`／`rt_d5`）：
> 症状＝执行序列停在某个 label、`errors.txt` 为空、无 traceback，看起来像「下一段 label 不存在」；实际是下一句进了交互屏。
> 四类夹具（全部在探针 `init 999` 里用**同名 screen 覆盖**，只作用于沙箱副本）：
> 1. `call screen` 全屏按钮（如 `evidence_rotate_view`）⇒ `screen ...: timer 0.2 action Return()`；
> 2. `show_screen` 的 `modal True`（如 `interrogation_screen`）⇒ `timer 0.2 action Hide("...")`（`Return()` 在 show 语境无调用方接收）；
> 3. `start_investigation_phase → call screen investigation_map(day)` ⇒ `timer 0.2 action Return()`；⚠️ 不接管时 `active=True`，段尾会 `jump search_hub` 而不是走主线；
> 4. `call screen ai_character_select()` ⇒ `timer 0.2 action Return(None)`。
> 🔴 **`chapter_reflect`／`start_investigation_phase` 在 auto-choice 下会卡**：`chapter_reflect` 的 menu 首项是 `prompt`（值 None），`choice` 屏自动点首项 ⇒ `while True` 永远拿 None。正解＝探针置 `config.skipping = "fast"`，并在 `config.start_interact_callbacks` 里**每轮**重设（只 init 一次会被引擎清掉）；这两个函数都有 `if config.skipping: return` 短路。
> ⚠️ 同批探针的 `say` timer 要**对齐**（`rt_d3` 曾 0.5s、`rt_d0`/`d5` 0.02s）：0.5s × 数百行会把 600s 超时吃满，同样表现成「停在最后一个 label」。
> ✅ 判据：序列停在 label → 先看该 label 的**下一句**有没有 `call screen`／`show screen`／`call`／`chapter_reflect`，再判「label 缺失」；三件套取证＝执行序列末段＋`errors.txt` 空＋该屏是否在 `renpy.get_screen()` 里。
> ✅ **现成实现（2026-11-23 抽取）**：`tests/_probe_helpers.py::probe_fixture_rpy()` 已封装上述四屏＋可选 say/choice＋可选 fast-skip＋旧 `investigation`。用法 `f.write(probe_fixture_rpy() + "\n" + PROBE)`；路线探针（走 `chapter_reflect`）传 `force_skip=True`，需旧调查屏传 `include_legacy_investigation=True`，需自动推进对白传 `include_say_choice=True`。🔴 视觉/截图探针必须保持默认（`include_say_choice=False`），否则 `choice` 屏秒关、截图全废；默认档只挂四阻塞屏，对不触发它们的探针＝零行为变更。⚠️ 视觉探针也不要与其他 Ren'Py 探针并发（抢渲染会造成 `choice` 行带／色盲 ON-OFF 假告警）；单独复跑即回到基线。


**`quit` 验证 + 落盘 traceback 的标准流程**：

```bash
cd <project>/game
rm -f traceback.txt
"C:/Renpy/renpy-8.5.3-sdk/renpy.exe" . quit
if [ -f traceback.txt ]; then head -30 traceback.txt; else echo "init clean"; fi
```

**升级版：断言脚本**（改动面大时用，能验「变量真的被赋值」而不只是「没崩」）：

在 `game/` 下临时建 `zz_gui_check.rpy`：

```renpy
init 1000 python:
    _req = ["text_size", "button_width", "button_borders", "choice_button_width",
            "textbox_height", "nvl_height", "bar_size", "idle_small_color",
            "frame_borders", "history_height", "unscrollable"]
    _miss = [k for k in _req if not hasattr(gui, k)]
    if _miss:
        raise Exception("GUI CHECK FAILED: %r" % (_miss,))
    print(">>> GUI CHECK OK: %d vars; text_size=%r choice_button_width=%r"
          % (len(_req), gui.text_size, gui.choice_button_width))
```

再 `quit` 跑一遍，在 `log.txt` 里 grep `>>>` 看结果。**验完删除该文件**（含 `.rpyc`）。

> 🔴 **换后端／换依赖的四条纪律（2026-10-18 实测 · 判据 `35nc`）**：`tools/convert_svg_to_png.py` 的后端
> 从 cairosvg 换成仓库内置静态二进制 `tools/bin/resvg.exe` 时，四条一次全踩——
> ① **优先 vendored 静态二进制**，⛔ 别选要拉原生库（.dll/.so）的 pip 包：本机无 `libcairo-2.dll`，
> cairosvg **import 即崩**（`OSError … error 0x7e`），「装了也用不了」＝无法收敛的依赖。
> ② **两向都要实跑**：`pip install` 成功 ≠ 功能成功——svglib 装上后实跑报
> `RenderPMError: cannot import desired renderPM backend rlPyCairo`；我曾拿安装成功当功能成功，
> 误报「回退已恢复可用」。⇒ 换后端回归＝**成功路径实跑一次 ＋ 失败路径实跑一次**。
> ③ **回退不许拖死主路径**：可选依赖 import 要 `except Exception`（⛔ 非 `except ImportError`）——
> 原生库加载失败抛 **OSError**，`except ImportError` 接不住 ⇒ 整个模块 import 即崩、连主路径拖死。
> ④ **退出码必须反映成败**：该脚本单文件模式原恒 `sys.exit(0)`；批量模式原**恒**打印
> `✓ All conversions complete!` ⇒ 失败也报成功（Same output either way）。现失败即 `rc=1` 并点名文件。
> ⭐ 一般化：**「换后端」的验收不在「新后端能跑通」，在「旧后端坏掉时系统仍然诚实」**。

> 🔴 **隔离测试运行器四坑（2026-12-15/16 实测 · F01 门控矩阵落地时连续踩到）**：
> ① **`--keep-temp` 必须写在第一个 testcase 之前**——`run_yyza_tests.py` 的 `testcase` 走 `nargs=REMAINDER`，
>    写在其后的选项会被原样转发给 `renpy.py`，报 `error: unrecognized arguments: --keep-temp` 而整个运行判失败。
>    正解：`python tools\run_yyza_tests.py --keep-temp --inject <file> <suite>`。
> ② **隔离副本首次整编的 `rc=3221225477`（0xC0000005）可能连崩三次**，runner 打印
>    `compile attempt 1/2/3 returned …` 后直接判 `ERROR: Ren'Py compile failed`。同一份代码**紧接着再跑一次即 PASSED**
>    （本轮实测：第 1 次 3 连崩判红，第 2 次 1.9 s 全绿）。⇒ 见到该退出码先**原样重跑一次**，别急着改代码；只有重跑仍崩才按真错排查。
> ③ **新测试文件首跑失败先怀疑夹具、不是先怀疑门控**：把断言里用到的每个中间量（`_qa_*`）在 label 里先算好、
>    用 `assert eval <表达式>` 只读不写，失败时 Ren'Py 会点名到具体行号与表达式，比在 python 块里 `assert` 好定位得多。
> ④ **compile 子进程与 test 子进程共 clone ⇒ 冷启动 persistent 被 compile 副本覆盖**（2026-12-16 实测）：
>    runner 在 `stale` 时先跑 `renpy.exe <clone> compile`；compile 走完 init 后退出时 `persistent.update(True)`，
>    会把它的 persistent 写进**克隆的 `game/saves/`**（Ren'Py 位置② gamedir/saves）。随后 test 进程
>    `main.py:466 persistent.update()` 早于游戏 init 的 `register_persistent` ⇒ 非 SDK 字段走 `default_merge`
>    （按 `_changed` 时间戳较新者胜）→ compile 副本的 `achieved_endings=[]` 覆盖 seed 写下的 `[3]`，
>    冷进程退出又写回 `<save-dir>/persistent` ⇒ 跨进程 persistent 继承「看起来丢了」。
>    已在 runner 修：compile 带 `--savedir <temp_root>/compile-saves`，compile 后删 `clone/game/saves/`。
>    ⚠️ 诊断「内存值 ≠ 文件值」先读 `renpy.persistent.update()/merge()` 与 `savelocation.scan()`，
>    并留意 main.py:466 早于一切游戏 init 代码。
> ⑤ **低分辨率截图要在冷启动 init 期写物理尺寸**（2026-12-17 实测）：窗口/draw 建立后再调
>    `renpy.set_physical_size((1280,720))` 可能受桌面最大窗口尺寸或 draw resize 条件限制，旧探针曾见调用不报错但窗口不变；
>    在注入探针的 `init python` 里预设 `config.physical_width=1280`、`config.physical_height=720`，首帧前
>    `renpy.get_physical_size()` 与 `preferences.physical_size` 即可为 1280×720。截图后同时记录虚拟分辨率，避免把缩放后的画布误当物理分辨率。
> ⑥ **截图包装屏慎用 `use` 嵌带输入框的屏**：`use solution_gallery(...)` 的搜索 `input` 可能经
>    `ScreenVariableInputValue` 取包装屏 scope 并抛 `KeyError: '_sg_query'`；这是 `use` 改了变量解析的探针夹具问题，
>    不代表玩家经 `ShowMenu` 进入也崩。需要输入交互时走真实 `ShowMenu` 入口，或只截图无输入框的模式。
> ⑦ **测试 label 的 `python:` 块不要用裸 `_` 当循环变量**：Ren'Py store 里的 `_` 是翻译函数；`for _ in range(...)`
>    会把它覆盖成 int，后续自动推进到 say/choice 屏时可能在引擎界面代码里报 `NameError`/类型错误，堆栈不指向测试循环。
>    用 `_warm_i`、`_idx` 等具名下划线变量；列表推导式局部作用域相对安全，但 label 级赋值仍要避开 `_`。
> ⑧ **屏体性能微基准不能直接循环 `ScreenDisplayable.update()`**：同一轮交互内 `renpy.display.screen.updated_screens`
>    会合并更新，第二次起 `update()` 立即返回，测到的是微秒级空转。每轮先
>    `renpy.display.screen.updated_screens.discard(sd)` 再 `sd.update()`；直接 `render()` 还可能命中显示树缓存，
>    因此该法只覆盖 screen 语言求值/建显示对象，不等于真实 GPU 帧耗与鼠标事件延迟。需要完整交互口径时仍要跑
>    rpytest `click`/`pause` 或真机探针。
> ⑨ **rpytest 到达 say 行前，label 里的整段 `python:` 已同步执行完**：若在同一 Python 块里先构造“仅念头”状态、
>    再改成“已检验”状态，等 `advance until "文案"` 后再断言实时函数，看到的只会是末态。需要断言中间态时，
>    必须在状态变更前把统计字典、进度行或布尔结果存入 `_qa_*` 变量；断言只读取快照。
> ⑩ **文案检查器扫的是清洗后文本，新增禁词的阳性对照要选清洗器不处理的变体**：若 `hs_player_text()` 已把
>    `咬合` 替换成 `吻合`，再往变异卡塞 `咬合` 只会得到干净文本，无法验证新正则。另一个坑是同一字段命中第一条
>    规则后可能不再报告后续规则，所以“研发口径”和“F03 工艺词”要分卡注入（如 ZZ-X3／ZZ-X4），不能只塞在同一条 rebuttal 里。
> ⑪ **rpytest 注入截图／交互用例的三条时点坑（2026-12-17 实测 · F05 档案屏大字走查）**：
>    ① `game/testcases_inv.rpy` 的 `testsuite global: before testcase` 会把 `_test.timeout` 设回 **5.0**，
>    注入用例要在 testcase 首行 `$ _test.timeout = 40.0`（长截图序列否则会在 click 上假超时）。
>    ② 冷启动首帧 MainMenu 上可能有「阅读前须知」modal；未点「我已了解」就 `ShowMenu(...)`，截图会截到
>    被压暗的旧画面且点击被挡（5s 超时）。先 `if eval not getattr(persistent, "content_warning_ack", False): click "我已了解"`。
>    ③ `ShowMenu(...)` 切菜单带转场：实测 `pause 0.4` 仍可能截到主菜单残影（CG 屏首张），`pause 0.9` 后再
>    `$ renpy.screenshot(path)` 即干净；`renpy.screenshot` 在 rpytest 的 `$` 行可直接调用并落盘。
> ⑫ **窗口物理尺寸会被桌面/纵横比夹回（2026-12-17 实测 · F05 中档走查）**：injected `init python` 里设
>    `config.physical_width=1440, config.physical_height=900`（16:10）后，Ren'Py 会按虚拟 `1920×1080`（16:9）
>    取 **1440×810** 并写进 `preferences.physical_size`；本机桌面 `2560×1080` 上请求 `2560×1440` 会被窗口管理
>    夹回 **1739×978**（默认最大窗口）。⇒ 验证真实物理像素必须读回 `renpy.get_physical_size()` 与 PNG 实际尺寸，
>    ⛔ 别拿 env/config 的请求值当读数；布局在虚拟 1920×1080 坐标求值，换物理尺寸只影响缩放/清晰度，不影响换行，
>    大字号布局走 `preferences.text_size_scale` 即可。
> ⑬ **viewport「底部截图」要确认真的到底**：rpytest `scroll amount 24 pos (...)` 每次位移有限，1.75 档全量结局重读（多层长追问＋20 余条变体）需重复多次才到真底。判据：两组连续 scroll 后 PNG 字节数不再变化，并目检右侧滚动条滑块抵到轨道底（或末行底边贴住视口底）；⛔ 别把中途截图当成「底部无遮挡」结论。另：字号档实际只有五档（0.75／1.0／1.25／1.5／1.75），没有 2.0 档，走查上限用 1.75。
> ⑭ **搜索输入框聚焦时 ⛔ 别用 `K_ESCAPE` 退主菜单**：rpytest 在 `solution_gallery` 搜索模式下截图后按一次 `K_ESCAPE`，输入焦点会先吃掉该键而不触发屏的返回动作，随后的 `assert screen "main_menu"` 失败（不是 UI 缺陷）；退出带输入框的界面改用 `click "× 关闭"`。
> ⑮ **字号下限改动的验收须逐式复算五档**（2026-12-18 实测 · QA54）：候选把 `size int(N * _xs)` 改成 `size max(int(N * _xs), F)` 时，若 `N < F`（如 N=13、F=14），1.00 档也会从 13 抬到 14（+1 虚拟 px）——只测 0.75 与 1.75 会漏掉，且「1.0 及以上不变」会写成假。⇒ 写完候选必须对每个改动表达式在 0.75／1.00／1.25／1.50／1.75 逐式代入复算，再在五档实机走查中核对中档布局；宣称「仅 0.75 变化」前先确认所有修改行 `N >= F`。
> ⑯ **同一表达式有旧上限 cap 时，floor 必须与 cap 同步抬高**（2026-12-18 实测 · QA55）：若原字号形如 `min(13, max(int(N * _s), 10))`，只把内层 floor 改成 14，外层 `min(13, ...)` 仍会把结果压回 13；候选映射必须单独登记 `cap_raised_lines`，并在五档复算中确认高档变化只来自该 cap 修正。临界换行在不同隔离运行中可能因亚像素排版出现单标点/单字换行差异，像素 RMS 只能提示位置，须放大局部目检是否截断、溢出或重叠，不能把低 RMS 差异直接判成布局回归。
> ⑰ **生成数据文件里的运行时 helper 必须同步生成器模板**（2026-12-18 实测 · QA59）：`unit_2d_matrices.rpy` 等文件由 `tools/gen_*.py` 生成；只在产物里新增查询函数，`check_gen_drift.py` 会判漂移，下次重跑生成器也可能吞掉该函数。正确顺序是先改生成器模板，再运行生成器，最后跑定向测试与 `check_gen_drift.py`。生成器在数据目录留下的 `.bak_gen*` 是备份而非源码，按项目归档规则移走，不要混进提交。
> ⑱ **textbutton 整块变成浅色无字块，先查 `hover_foreground`**（2026-12-19 实测 · QA70）：`hover_foreground` 是盖在按钮上的前景 displayable，不是“悬停文字色”；误传颜色字符串会在键盘焦点/hover 时用该色铺满按钮并盖住文字。文字状态色用 `text_hover_color`、`text_insensitive_color`、`text_selected_color`、`text_selected_insensitive_color`；背景组合态用 `insensitive_background`、`selected_background`、`selected_insensitive_background`。注意 `idle_text_color` 不是合法 screen 属性（lint 会报 unknown property），普通 `text_color` 已是 idle 底色。rpytest 直接改变量后重启交互可能把键盘焦点留在顶部按钮，因此该问题只在部分截图出现，不能按“偶发缺字/选中色错误”盲改。

---

## 2–5. 启动与 screen 症状

遇到 gui.rpy 缺失、gui.scale、固定 screen 名称或显示状态问题时，查 [引擎与 screen 排障](references/engine-and-screen-failures.md)。

## 6. 🔴 驱动脚本冒烟：⛔ 别用 --help，只做 py_compile

无 argparse 的 
un_*.py 会把 --help 当普通参数直接执行：轻则启动 Ren'Py 真机（挂 180s），重则 
mtree+copytree 重建沙箱、抹掉沙箱内补丁。
✅ 改完驱动脚本的冒烟＝python -m py_compile <files> ＋ 目标检查器 rc=0；真机跑只在明确要验时执行。
实例：2026-11-18 修 OC-1 六驱动时误跑 
un_nohu_map_shot.py --help，沙箱 _verify_title_colors.py 补丁被重建抹掉 ⇒ 已改源头 YYZA/tools/_verify_title_colors.py（沙箱下次运行自动继承）。
