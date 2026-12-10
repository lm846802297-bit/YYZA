# 跨会话交接：spr_png_映射表.csv 缺 spr_yugao_21* 9 行登记

> 来源：本会话（立绘接线审计三件收口轮）发现 · 2026-10-25 02:33
> 归属：并行会话的活（它建了 spr_yugao_21* 资产与三表）· 本会话⛔ 未越界改
> 关联：`.workbuddy/memory/2026-10-25.md` §12

## 问题

`design/art-bible/spr_png_映射表.csv` 缺 `spr_yugao_21*` 共 **9 行**登记（主图 `spr_yugao_21` ＋ 8 差分 `_ne/_sm/_sa/_an/_su/_sh/_fe/_cl`）。

## 实测证据

- `grep spr_yugao_21` 在 `design/art-bible/spr_png_映射表.csv` → **0 命中**（CSV 只有 `spr_yugao_01~05`，无 21 段）。
- `grep spr_yugao_21` 在 `YYZA/game/images_spr_bbox.rpy`（三表，并行会话所建）→ **19 处**（9 张 `spr_yugao_21*~21_cl` 的 image 声明＋三表条目）。

## 风险

`tools/spr_png_import.py` 若以 CSV 为源重建 `image` 声明，这 9 条会因 CSV 无登记而被**静默丢弃**（import 重跑只写 `images_spr_png.rpy` 且不含三表，CSV 才是声明的事实源，缺登记即丢声明）。

## 请执行

给 `design/art-bible/spr_png_映射表.csv` 补 `spr_yugao_21`～`spr_yugao_21_cl` 共 **9 行**登记（主图＋8 差分），与 `spr_yugao_01` 家族同构。

## 备注

- 同批还有一处差异：`spr_yugao_21` 的 `DISP_H` 1004（并行会话）vs 1003（生成器复算 1350×1040/1400≈1002.86→1003，差 1px），已当场以生成器为准 apply 落盘归一，与本缺口无关。
- 三表 338/338/141 已含这 9 张，无需动 rpy。

## ✅ 完成回执（2026-10-25 03:20 · yugao21csv20261025）

**本交接件的缺口已补齐**：`design/art-bible/spr_png_映射表.csv` 补 9 行（265→274 数据行）；记账＝看板 §八百一十五、日志 `.workbuddy/memory/2026-10-25.md` 同名节。

⚠️ **但本件的「风险机制」叙述已被实测推翻**（新立判据 **35sj**，正文 `MEMORY_DETAIL.md` §35sj）：`tools/spr_png_import.py` 只把该 CSV 当**输出**（L296-300 写），`images_spr_png.rpy` 由同一次源目录扫描 `_rewrite_rpy` 生成；全仓**零代码读**这份 CSV ⇒ 补 CSV **不构成对重跑的保护**。后续会话 ⛔ 不要据本件「缺登记＝丢声明」继续推结论。

🔴 **真正的风险在另一处**（本件遗漏）：`美术/透明底人物立绘/夕颜_透明底_成果包/表情差分_新版全身/`（8 张 `NN_中文_去背.png`）**仍在生成器射程内** ⇒ 重跑会把它们写成 `spr_yugao_01_*.png` 覆盖原版（`SKIP_SEG=('备份','质检放大')`／`SKIP_FILES` 挡不住「新版全身」）。详见看板 §八百一十五·四、日志同名节「发现 B」。⛔ 未改生成器（35ba）。

遗留：CSV 工作区纯 CRLF／git 索引纯 LF（**改前即如此**，`idx.replace(b'\r\n',b'\n')==bak.replace(...)` 已证内容无差），`.gitattributes` 不覆盖 `design/art-bible/*.csv` ⇒ 裸 `git diff` 显 275/266，加 `--ignore-cr-at-eol` 只有 9 行新增。
### 第三轮处置（03:35 · yugao21guard20261025）

主人授权后已完成：① `SKIP_SEG` 增 `'新版全身'` ＋ 新增「声明丢失断言」＋ 图片复制延后（`tools/spr_png_import.py`）② 该 CSV 纳入 `check_csv_eol_uniform.py` 的 `TARGETS`（射程 2 份，rc=0）③ 显式路径提交。

🔴 但交接件的风险描述需要更新：**重跑本脚本今日会产 459 行（现存 274）**，其中 185 行来自 `★全部立绘总览_20261023/`（122 个目标名与真实源重名），另有 13 条声明产不出。守卫已把这些变成「显式拒绝」而非静默销毁 —— **真重跑前必须先裁定 `★全部立绘总览` 的归类规则**。

### 第四轮处置（2026-10-25 · 主人 m00450 授权）

- ① `SKIP_SEG` 已加「新版全身」之外，另加**性质判据**：`★` 开头目录整棵免疫（`_skip_reason()`）。
- ② 新增 `KEEP_DECLARATIONS`（13 条）＋ `_read_kept_blocks()/_read_kept_rows()`：
  重跑时白名单条目从「被拒绝」变「被保留」，CSV 行与 rpy 声明块（含 `_SPR_SIZE`）都搬回。
- 验收：三对照全绿（0 丢失 / 幂等字节一致 / 非白名单仍拒绝）。
- ⚠️ 仍**不建议**无条件重跑：会新增 43 条重名 CSV 行、复制 307 张图、部分尺寸 1400→1536。
  详见 `.workbuddy/memory/MEMORY_DETAIL.md` §35sv「已知遗留」。

### 第五轮处置（同名去重 · 主人 m00563「按你建议」）

- 映射表同名多写（43 处）已由 `_dedupe_rows()` 按「取最后一次」合并；沙箱逐字节验收＝ **CSV 22524 B 完全一致**（重跑＝no-op）。
- rpy 剩余差异只剩三类：表头计数 / 13 条 KEEP 声明移位 / `_SPR_SIZE` 1400→1536（源件更高分辨率）——后者＝换不换美术版本的产品决策，未动。
- 下一步：①换版试点（逐角色，先 1–2 个）②`★全部立绘总览_20261023` 141 张独有逐角色定映射（含夕颜第三版 17.6–21.1）。

### 第六轮处置（2026-10-25 下午 · 判据 35ti）
- 主人 m00778「36 张都加」→ 落点核对**前提被推翻**：36/36 目标名已存在、33/36 源件比在库更旧（10-24 重出批次）⇒ m00818 选 A 撤销入册。
- **零图/零 rpy/零 CSV 改动**（`add36.py` 全程干跑）；清单 A 段改判「不采用（旧版）」。
- 判据 35ti 入册；看板 §844；提交 `c78cb549`。
- 下一步（未授权）：① 若美术再出重出批次，跑「同名 ＋ mtime」两问再判 ② `spr_yugao_21*` 退役后 CSV 9 行与 `KEEP_DECLARATIONS` 9 名待清理（等并行会话收口）。

### 第七轮处置（yugao21retire20261025 · 10:01）

主人 m00899 授权三项全部完成：① CSV 9 行 ＋ `KEEP_DECLARATIONS` 9 名清零（CSV 275→266 行、KEEP 13→4）；
② 3 张展示拼贴移入 `美术/_索引图/`（原目录 269→266，与 `_清单.md` 口径一致）；③ 新增
`tools/_template_asset_migrate.py`（`--selftest` 4/4）。⇒ **本交接件的原始目标（spr_yugao_21 CSV 登记）已于第一轮完成，
本轮把它的全部下游残渣清完**，本件可以就此收口；后续同类任务请以 `tools/_template_asset_migrate.py` 为起点。

### 第八轮处置（10-25 · 判据 35tp）
1. 4 个高危备份目录已整目录归档 `美术/_旧版归档/20261025_白底批次/`（63 文件 76.0 MB），
   逐张判定表在 `design/art-bible/备份目录逐张判定表_20261025.md`；`check_art_backup_dirs.py` 已升 gate（rc=0）。
2. `spr_makkato_01_fe/_ti` 的「源件丢失」是误判：源件是 `本轮成果-麦卡托-香月/表情差分_麦卡托鲇/09_疲惫_去背.png`／
   `10_惊恐_去背.png`（md5 全等），已在 `EMO_CODE['麦卡托鲇']` 补 `疲惫/惊恐` 两码 ⇒ `KEEP_DECLARATIONS` 已**清零**。
3. 遗留：这两张源件是 1024×**1392**，生产 `_SPR_SIZE` 写的是 1400；归正要连带重生成三表，留给下一次三表重生成。

### 第九轮处置（判据 35tu · 工具显式化）

`tools/_append_doc_section.py` 加 `--title` / `--num`（⛔ 不再把源文首个 `##` 当章标题改号，旧行为兼容）；
`tools/trash_retire.py` 加 `--root`（`美术/_旧版归档/` 复用 14 天口径，README 永不退役，守卫拒仓库根）。
麦卡托两张 `_SPR_SIZE` 1400→1392 的归正**按裁定缓做**：需连带重生成三表，与并行会话在途区域重叠。

### 第十一轮处置（判据 35tx · 缺依赖判 ENV ＋ 归档过期提醒 ＋ 麦卡托只读预览）
1. `check_gate_controls.py` ⑤ 段把「对照件 import numpy/cv2 失败」判 ENV（🟡）而非 FAIL，与 `run_checks` 的 `env_rc`（35st）统一口径。
2. 新增 `tools/check_archive_expiry.py`（screen）＝归档区过期提醒器，`--selftest` 4/4，`--days 0` 阳性对照点名 76.0 MB／63 文件。
3. 麦卡托 `_SPR_SIZE` 1400→1392 **只做了只读预览**（⛔ 未落盘）：只动 2 行，三表与 DISP_H 全不变。

### 第十二轮处置（判据 35ua · 10-25 23:1x）

- 麦卡托 `_SPR_SIZE["spr_makkato_01_ti"/"_fe"]`：1400 → 1392（实测 1024×1392）⇒ 三表零变化（幂等）。
- 对照件失真两类已修：锚点 `newline=""` 口径／三表拆分后镜像清单与注入点同步。
- `check_archive_expiry.py` 保持 screen，升 gate 前置条件见看板 §879。

### 第十三轮处置（判据 35ub · 章号顺序）

看板 §875／§874 倒置属并行会话追加顺序，**未换序**（换序会让两张索引表全错，实测 0→12 错，已回滚）。
改法是给 `tools/check_kanban_index.py` 加 WARN 级章号单调检查（滤 `n<=20` 的章内小节后：开发进度 21 处／
历史归档 7 处／待办清单 0 处）；`game-bug-hunt` skill §二·补 补第 21 条「对照件失真两族」。

### 第十三轮处置（35vh·补 · 2026-10-27 01:59）
- `_append_doc_section.py` 落盘前把无号 `## ` 自动降 `###`（根治 gen_kanban_index rc=3 ⇒ 假崩溃）；自测 7/7。
- 新建 `tools/archive_baks.py`（干跑默认／`--apply`／`--days 7`／`--keep 3`），首跑归档 11 个 → `tools/_archive_bak_20261027`。
- `tools/check_archive_expiry.py` 射程扩到 `tools/_archive_bak_*`；点名 `_archive_products_20261015b`（25.4 天）。

### 第十四轮处置（2026-10-27 · 判据 35ub ②）

- 章序乱序门禁升级：`tools/check_kanban_index.py` 新增「历史乱序基线」`tools/kanban_order_baseline.json`（开发进度 27 处 / 历史归档 7 处），基线内 ⚠️ 豁免、**新增 ⛔ 计 FAIL**；`--update-baseline` 清账。
- 退役 `tools/_archive_products_20261015b`（`trash_retire.py --root`：2 项 / 1.58 MB，龄 42.3 与 25.4 天）。
- `AGENTS.md` 收尾第 3 条改「两条命令」（`tools/archive_baks.py` 干跑→`--apply` ＋ `tools/check_archive_expiry.py`）。
- ⚠️ 遗留：基线取自工作区，若某处乱序是并行会话「已产生但未提交」，会被冻结成历史；清账时先等对方提交、再从 `git show HEAD:` 生成。

### 第十五轮处置（补记 · 原提交 `2ab457e1` 未回写回执）
- `gen_kanban_index.py` 加**索引自证**（行号可达／只增不减／幂等，不合 `return 3`）＋「落点自动判据」（判据 35ub·补5／补3）。
- 该轮留了三条待办：① 临时自测提升成常驻对照 ② `check_kanban_index.py` 加「行数只增不减」 ③ 两条长期红（丙型 A-X 卡 `R16`、`manor.rpy 3466→3506`）等并行会话收口。

### 第十六轮处置（2026-10-27 · 判据 35uh —— 待办 ①②完成，③仍等并行会话）
- **②行数下限基线落地**：新增 `tools/kanban_index_rows.json`（`{"开发进度":1059,"待办清单":60,"历史归档":228}`，**取 `git show HEAD:` 快照**；工作区 1063 ⇒ 下限 1059）；`check_kanban_index.py` 新段 `✅ … 索引行数下限通过：1063 ≥ 1059（只增不减）`；`--update-baseline` 同时刷新两份基线，乱序基线重写**零 diff**（幂等）。
- **①生成器常驻对照**：新增 `tools/ctrl_gen_kanban_index.py`（甲＝沙箱注入伪造索引行 ⇒ rc 0→3；乙＝`self_check_lines()` 三类反例；丙＝`_append_doc_section.py` 落点自动判据，补上原本只活在临时脚本里的覆盖）；`tools/gen_kanban_index.py` **首次登记**进 `checkers.json`（kind=gate、ok_rc=[0]），元门禁 `--static`／串行全量 **PASS=36 FAIL=0（gate 112／covered 112）**。
- 顺带修：`ctrl_gate_controls.py` 的 `MIRROR` 加 `gen_*.py`（否则新登记的生成器在沙箱里读不到 ⇒ ⑦ 判「不可红」⇒ 对照基线假红）；`ctrl_gen_kanban_index.py` 的子进程补 `PYTHONIOENCODING`（`check_encoding_guard` 核 D）。
- ⚠️ 并行期噪声：并行模式跑元门禁会出现 11 个 ctl 假红（沙箱争用，判据 35tw），`--jobs 1` 串行即全绿；`check_write_guard.py` 唯一新增红是**并行会话未跟踪的** `gen_cg_fit_frames.py`（不是本轮）。
- ✅ 临时脚本 `.workbuddy/_tmp_cg/test_selfcheck_35ub.py` **已退役**（主人 2026-10-27 同意）；记忆余量下沉过一次（35wk 长行 → 指针，MEMORY 8,882 字符）。