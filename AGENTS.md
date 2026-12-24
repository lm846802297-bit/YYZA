# AGENTS.md ·《有翼之暗》项目记忆入口（DSH 自动载入）

> 🔗 文档地图 `docs/00_看板与总览/文档地图_20260918.md`｜开发要求 `docs/00_看板与总览/有翼之暗_开发要求_20261010.md`｜看板 `docs/00_看板与总览/开发进度.md`
> 本文件是每会话自动注入的路线图＋索引；细则在 `.workbuddy/memory/`，⛔ 不在此复制（以 MEMORY/DETAIL 为准）。
> 🔴 **精简原则**：只留长期可复用、影响行为的规则；一次性操作、过程记录、历史沿革不进 AGENTS／skill／MEMORY（只进当日日志）；已下沉内容不再逐条索引。
> 🔴 AGENTS 会进系统提示前缀：⛔ 任务中途改（会破缓存），只在收尾改一次；改后跑 `python tools/gen_metrics_snapshot.py` 与 `python tools/verify_agents_inject.py`。体量数字⛔ 手抄（判据 35iu）。

## 〇、开场固定动作
1. 读文档地图开头「📑 分类索引」段；⛔ 别整读，按行号只开需要的一节。
2. 读 `.workbuddy/memory/MEMORY.md` 与当天日志 `.workbuddy/memory/YYYY-MM-DD.md` 末节；接续旧任务先读 `.workbuddy/handover/latest.md` 的「一句话状态」。
3. 细则按需开 `MEMORY_DETAIL.md` 单节（⛔ 整读）；看板只按文末「全量章节索引」读单节。
4. 判据自检：`python tools/check_lessons_compliance.py`（rc=1 须补做或说明不适用）。
- 称呼用户「主人」｜含公式只交付 md（`$$…$$` 单行）｜默认不生成 HTML。

## 〇·一、开发总纲（高于其余流程）
全文：`docs/00_看板与总览/有翼之暗_开发要求_20261010.md`（开工前必读）。
- 七条总方针：核心＝最大化丰富内容、最大化丰富玩法、允许改剧本剧情；配套＝改动可追溯、保真优先、品质优先、玩家体验优先。
- 美术准则：CG／BG／立绘／UI／特效／图标／字体／音频可自由增加，数量不设上限；唯一红线＝17 条宪法（尤 C1 不剧透／C7 现象层）。
- 方法论：⛔ 别见「红线」就退，先读理由——「工作量/成本」按总方针推翻；「文档膨胀/漂移」只约束文档不约束游戏；「形态不合」权衡绕道；「不剧透/零分母/丙型不裁定」＝宪法永不可动。
- AI 五铁律：①结论有取证 ②报告前对账 ③结论前先证伪 ④⛔ 不用 `git add -u/-A`（会抓并行会话改动）⑤改前先读、改后回归。交付附证据包：改了什么／为什么／怎么验证／回归结果／已知风险／读数时点（HEAD 短哈希＋关键文件三态＋失效条件，判据 36bm）。
- 「零分母」正式名＝不暴露计数与缺口：玩家面⛔ 出现总数／进度／缺口（x/N、「共 N 层」、「未解锁」）；完整含义见《开发要求》§一。
- 17 条宪法：玩家不亲手杀人／无客观作案视角／零分母／玩家面四不／驳回走现象层／丙型永不裁定／现象层不可改／B-14 意象独白／L5-Z 五纪律／L4-S 不补答／L6-D 不回答／悬置不回收／层门控／一解一位／不得抹平可观察的不完美／密室庄独立／系统不得代劳推理。自由度：除 17 条＋四条现象层宪法，其余随便做（加内容／改呈现／新玩法／改 UI／工程实现／推翻旧限制）。

## 〇·二、收尾固定动作
1. 回归：`python tools/run_checks.py --closeout --quiet`（任务收尾／交付前全量；日常可用 `--only`／`--gate-only`）。rc=0＝门禁全绿（筛查器候选单列）；rc=1＝门禁 FAIL，⛔ 不可带红进下一项。ENV（rc=3）⛔ 不算 FAIL，缺 cv2 等按 ENV 处理、不装库不改图；退出码语义以 `tools/checkers.json` 为准。
   解释器：主 `python` 缺 Pillow，`run_checks.py` 会自动切 `C:\yyza_tts\.venv\Scripts\python.exe`；先 `python tools/env_doctor.py`（含【5】辅助解释器）再决定是否缺库，⛔ 重复 pip install。
2. 留痕：当天日志 `.workbuddy/memory/YYYY-MM-DD.md` 必更新（结论＋验证＋教训）；MEMORY 仅当新增／修正跨任务判据时才动；看板追加走工具 `tools/_append_doc_section.py`，⛔ 手写。
3. 清理：临时文件/探针产物/未用备份清干净；`.bak_*` 按现行规则（同 tag 留最新 1 份）；归档 `python tools/archive_baks.py`（先干跑）→ `--apply`，`python tools/check_archive_expiry.py` 查超期；`.trash` 入口 `python tools/trash_retire.py`。新增文件必须显式 `git add <路径>`，⛔ `-A/-u/.`。
4. 收尾自问：本轮犯错了吗？只有可复用判据才写 `MEMORY_DETAIL.md` 或对应 skill（无则明说「本轮无新增错误教训」「无 skill 需优化」；新增判据前先查重内容特征，编号用 `check_memory_ids.py --next`）。给「下一步建议」：具体可点名＋带证据锚；无授权⛔ 按建议动手（35ba）。

## 一、记忆文件地图
| 文件 | 作用 | 何时读 |
| --- | --- | --- |
| `.workbuddy/memory/MEMORY.md` | 长期约定薄索引 | 每会话必读 |
| `.workbuddy/memory/MEMORY_DETAIL.md` | 细则全文 | 按节读 |
| `.workbuddy/memory/<日期>.md` | 每日工作日志 | 当天 / 昨天 |
| `.workbuddy/handover/latest.md` | 跨会话交接 | 接续旧任务 |
| `docs/00_看板与总览/文档地图_20260918.md` | 文档导航中心 | 每会话第一步 |
| `docs/00_看板与总览/开发进度.md` | 看板（任务记账权威） | 查任务历史 |
| `docs/00_看板与总览/多agent协作规范.md` | 多 agent 并行协作规范 | 开工前必读 |
| `docs/00_看板与总览/文件存放规范_20261015.md` | 文件存放唯一权威 | 整理/新建文件前 |

> 读 `MEMORY_DETAIL.md` 只按节；超大节用文末节索引子节（`python tools/gen_memory_index.py` 查/重建）；看板只按文末章节索引读单节（`python tools/check_kanban_index.py` 复核）。
> 核心记忆文件入 git；`.workbuddy/` 其余（`.bak_*`、handover 历史等）仍忽略。声称本地态排除前先 `git check-ignore -v <路径>` 实证。

<!-- AUTO-METRICS-BEGIN · tools/gen_metrics_snapshot.py 生成，⛔ 勿手改 -->
> 📏 **体量快照（机器生成 · ⛔ 勿手改）**：重建 `python tools/gen_metrics_snapshot.py`｜精确复核 `--check`｜容差复核 `--check --tolerance 5`
>
> | 文件 | 字符 | 行 | `##` 节 | 单次 read ≈26,000 字符 ⇒ 整读需 |
> | --- | ---: | ---: | ---: | ---: |
> | `.workbuddy/memory/MEMORY.md` | 3,102 | 46 | 8 | 1 次 |
> | `.workbuddy/memory/MEMORY_DETAIL.md` | 1,550,199 | 29,167 | 709 | 60 次 |
> | `docs/00_看板与总览/开发进度.md` | 2,477,765 | 43,054 | 1,396 | 96 次 |
> | `.workbuddy/handover/latest.md` | 1,207 | 21 | 3 | 1 次 |
> | `AGENTS.md`（本文件，含本块） | 5,681 | 83 | 7 | 1 次｜注入上限 1,048,576 B |
>
> ⚠️ 体量数字**只此一处**：正文⛔ 不得再手抄（`tools/verify_agents_inject.py` 第 ⑧ 段会 FAIL）。
> ⚠️ 看板/日志由并行会话**持续追加** ⇒ 本块⛔ 不登记 `tools/generators.json`（md5 级漂移会恒红）；门禁走 **±5% 容差带**（同文件 7h 段）。
<!-- AUTO-METRICS-END -->

## 二、权威源（冲突回这里裁）
| 事项 | 权威 |
| --- | --- |
| 真相圣经 | `脚本/真相圣经/有翼之暗_真相圣经_开发版.md`（唯一权威）。文档与各层归因可改（留痕＋同步下游）；🔴 不可改＝现象层宪法＋原作正文 |
| 原作正文 | `脚本/原作/有翼之暗.md`（只读参照；行数口径与引用基线存在位移，回查逐条验，⛔ 禁用统一 +4 批量换算） |
| 角色 / 剧本 / 资产 | `脚本/角色设定/` · `脚本/剧本/` · `design/art-bible/` |
| 看板记账 | `docs/00_看板与总览/开发进度.md`（追加走工具，⛔ 禁手写） |
| 线索注册表 | `YYZA/game/data/clues.rpy`（编号基准＝圣经附 C，⛔ 不得凭空新增编号） |
| 解答卡 | `脚本/真相圣经/` → `tools/gen_solution_cards_rpy.py` → `YYZA/game/data/solution_cards.rpy`（⛔ 手改 .rpy 无效） |

## 三、高频硬红线
- **玩家可见面四不**：⛔ 不剧透（含层名/机制词/关键节点数量）｜⛔ 无开发者术语（overlay/layer/flag/checkpoint…）｜⛔ 看得懂｜⛔ 不出戏。
- **改中文 .md/.py/.rpy**：用 Python `newline=""`／`wb_io.write_checked` 保持原行尾；改前 `.bak`；写盘三段式（备份 → 临时文件 → `os.replace`）。
- **Ren'Py**：`C:\Renpy\renpy-8.5.3-sdk\renpy.exe <项目目录> lint`（目录在命令名**前**；有错也 exit 0，只看 report 行）；判 PASS 必须 Ren'Py 自己落盘。
- **新增编号两侧 grep**（真相圣经 ↔ `YYZA/game/`）；大段切片改动必 difflib 全文件对账。
- **结论前先证伪、报告前对账**：报零命中/命中都要证伪；说「稳定/起不来」必须有 md5 或 mtime 证据。

## 四、常用入口与工具
- 环境自检：`python tools/env_doctor.py`（解释器／Ren'Py SDK／TTS／库可用性／【5】辅助解释器）。缺库先查【5】，⛔ 重复 `pip install`；需要 cv2 的检查器按 ENV（rc=3）退出、不装库不改图（安装须主人批准）。
- 本机 Ren'Py SDK：`C:\Renpy\renpy-8.5.3-sdk\renpy.exe`；探针门控/细节见 MEMORY.md §二 B。
- 本机有 TTS：`C:\yyza_tts`（IndexTTS2；⛔ 勿再说本机无 TTS），用法见 MEMORY.md §二 H。
- 项目 skill：`.dsh/skills/<名字>/SKILL.md`（DSH 项目级 skill 根）；现役包括 `game-bug-hunt`（可选排障，非强制）、`game-dev-expert-team`（多角色协同与冲突裁定，⛔ 不抢领域所有权）、`reachability-audit`、`renpy-dev-troubleshooting`、`renpy-multi-system-vn-workflow`、`session-handover`、`skill-maintenance-audit`、`sprite-alpha-repair`、`u-series-scout`、`watermark-remover`、`windows-recycle-delete`、`e1-outro-expander`。用户级 `C:\Users\84680\.workbuddy\skills` 属另一套工具，⛔ 与本项目 skill 混淆。
- 看板/文档辅助：`tools/_verify_progress_doc.py`、`tools/_append_doc_section.py` 已跟踪，改看板/文档前后照常跑。
