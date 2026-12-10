# 探针归档（2026-10-06）

这里存放从 `YYZA/game/` 根目录移出的**一次性探针/测试脚本**（共 33 个 `.rpy`，连同 `.rpyc`）。
归档动作是**移动不是删除**，完全可逆。

## 为什么归档

- 这些都是针对某一轮具体问题的**一次性**脚本：真机截图核对（`*_shot*`）、一次性修复/重置（`_fix_*`、`_end_repair`、`_nb_diagnostic_*`）、图解 stub（`_diagram_*`）、以及文档从未引用的临时验证（`_unit_*`、`_co_conspiracy`、`_presence_*` 等）。
- 探针留在 `game/` 内虽不进发布包（`options.rpy` 的 `build.classify` 已排除 `**_probe*`），但：
  1. 污染 `tools/check_rpy.py` 静态基线（大量 FATAL/WARN 是探针测试代码造成的假报警）；
  2. **任何一个探针语法错误都会在 parse 期阻断整个游戏启动**（2026-10-06 `_modal_hide2_probe` 漏 `$` 事故即如此，env 门控救不了 parse 期错误）。
- 移出到 `game/` 目录外后：不参与 Ren'Py 编译、不进静态检查、不进发布包，开发基线恢复干净。

## 安全性

- 归档前用 `tools/_probe_xref.py` 全量核查：94 个探针的 116 个 label、11 个 screen，**无任何正式（非探针）代码 `jump/call/show_screen` 引用**，移走不会产生悬空引用。
- 分类脚本：`tools/_probe_classify.py`（dry-run 可复现分桶）。

## 仍留在 `YYZA/game/` 的探针（未归档）

- **在途（2026-10-06 当天）**：`_modal_hide_probe`、`_modal_hide2_probe`、`_m1_probe`、`_static_bug_scan_probe`、`_site_shot_probe`。
- **文档确认的可重跑回归/试玩入口**：
  - `_mr_probe`（记忆重构引擎，474 断言）；
  - `_search_probe`（d1/d6 搜查阶段，9 块 297 断言）；
  - `_mr_playtest_helper`（M6b 真人 playtest 的 `--warp` 直达入口，见 `docs/_work/M6b真机执行指南_就绪版.md`）；
  - `_voice_probe`（注入式探针共存基础设施）。
- 其余 52 个系统断言/流程探针暂留 game 根，待各工作线确认是否升级为正式回归后再决定归档与否。

## 如何取回重跑

把需要的 `<name>.rpy`（若有同名 `.rpyc` 一并）移回 `YYZA/game/`，按文件头注释里的环境变量门控运行，例如：

```
set RENPY_SKIP_MAIN_MENU=1
set <探针各自的 YYZA_xxx 开关>=1
"C:\Renpy\renpy-8.5.3-sdk\renpy.exe" "<项目>\YYZA" run
```

真机截图探针的标准范式（namemap 重定向 start、`pause(hard=True)`、必须设 `RENPY_SKIP_MAIN_MENU` 等 6 条坑）见保留在 game 根的 `_site_shot_probe.rpy` 头注释。

## 第二轮归档（2026-10-08）

主人授权「探针归档」后执行。本轮**没有无脑全挪**，先做双重核查再定名单：

1. **代码引用（xref v2）**：`tools/_probe_xref_v2_20261008.py` 把 34 个探针导出的 115 个符号
   （`label` / `screen` / `init python` 块内顶层 `def`，三类全收）拿去 `YYZA/game/` 全树反查 →
   **P0 正式代码引用 = 0**、P1 探针互引 = 0。
   ⚠️ v1 那版只查 label/screen 的 `jump/call/show_screen`，**漏了第三类**：探针在
   `init python:` 里 `def` 的函数被正式代码调用也会随移走而断链，v2 已补。
2. **运行依赖（人工硬证据）**：xref 查的是「代码引用」，还有两类依赖必须单独核——
   工具脚本写死路径、以及文档里**可执行**的命令行（⛔ 不是正文叙述过的文件路径）。

⇒ 34 个里**保留 5 个在 `YYZA/game/`**、归档 29 个（29 `.rpy` + 30 `.rpyc` + 4 `.bak_`，共 63 文件）。

### 保留在 game/ 的 5 个（⛔ 别再归档）

| 探针 | 为什么不能挪 |
|---|---|
| `_u_reach_probe` | **守跑器 `_run_probe_guard_20261007.py:41` 的 `auto_warp` 默认目标**；`_inject_cgcheck_20261007`／`_enable_developer_20261007`／`_apply_amb_sniff_probe_20261008` 三脚本写死路径。2026-10-08 实测：挪走即默认通道直接 exit 2。已同步加进 `tools/_probe_classify.py` 的 `KEEP_REGRESSION`。 |
| `_mr_playtest_helper` | `docs/_work/M6b真机执行指南_就绪版.md:66` 是一条**可跑的 warp 命令**。 |
| `_mr_probe` | 记忆重构引擎 474 断言回归（`_probe_classify` KEEP_REGRESSION）。 |
| `_search_probe` | d1/d6 搜查 297 断言回归；`tools/_p7_probe.py` 直接往它里面写块（`KEEP_REGRESSION`）。 |
| `_voice_probe` | 注入式探针共存基础设施（`tools/_probe_voice.py` 靠 `tools/_voice_probe.flag` 门控，`KEEP_REGRESSION`）。 |

### 归档后验证

- lint：`tools/_lint_after_archive_20261008.txt` —— `lint report` 在行、0 error，
  对话块 7,445／图片 1,634／屏 194 与归档前一致（证明探针移出没吃掉任何正式资产）。
- 守跑器**默认通道**（`python tools/_run_probe_guard_20261007.py` 不给参数，自动 grep
  `^label _u_reach_probe` 取 215 行）→ 3.2s / exit 0 / **`✅ PASS：U120–U135 共 16 条全部可达`**。
- 复核：`game/` 根下划线 `.rpy` 恰剩 5 个、`.rpyc` 恰剩 5 个，真实漏网 0、归档目录混入正式代码 0。

### 本轮归档脚本

- `tools/_archive_probes_20261008.py`（dry-run / `--apply`，`os.replace` 移动非删除，可逆）
- `tools/_probe_xref_v2_20261008.py`（符号级引用核查，可保留复用）
- `tools/_probe_docdep_20261008.py`（文档可执行引用探测，⚠️ 上下文窗会吃到邻近文件名，**结论别单信它**）

## 第三轮归档（2026-11-18）

按主人裁定，迁出 2 个已在 `tools/probe_manifest.json` 判死的探针（`.rpy` + 同名 `.rpyc` 共 4 文件）：

| 探针 | 判定 | 理由 |
|---|---|---|
| `_tmp_3dstage_probe.rpy` | retired_zero | 22 行纯结论注释、零运行定义（3D Stage 在 8.5.3 源码级确认可用、无需真机） |
| `_ending_reach_probe.rpy` | onetime | 12 结局一次性审计件；无正式代码引用（`_nohu_ending_probe.rpy:10` 仅注释「同范式」） |

- 引用核查：`YYZA/game/*.rpy` 全树反查 `_erp_`／`_ending_reach`／`_ct_tagprobe`／`_tmp_3dstage` ⇒ 除自身外**零运行引用**。
- ⚠️ `tools/_ending_reach_probe.rpy`（8,626 B，2026-11-12 12:34）是 runner `run_ending_reach_probe.py` 的探针源，与本归档副本（7,086 B，13:04 版本）**不是同一版**；runner 不受本次归档影响。
- 登记表同步：`probe_manifest.json` 78→76 条（active 45／retired_inplace 20／retired_zero 8／protected 1／onetime 2）。
- 复核：`check_probe_manifest` ⇒ game 76／登记 76／未登记 0。
