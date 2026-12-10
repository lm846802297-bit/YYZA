# Skill 导入 Box-Agent 记录 · 20261025

> 任务：把本机各 agent（DSH 项目级 / DSH 用户级 / WorkBuddy）的 skill 导入当前 Box-Agent（小浣熊）。
> 落点：`C:\Users\84680\.box-agent\skills\`（Box-Agent 唯一扫描的 user skill 目录）
> 结论：**61 个 skill 已接入并全部可被识别**；另有 12 个原本已存在。当前该目录共 **73 个 user skill**（61 junction ＋ 12 真实目录），`list_skills` 可见总数 **86**（73 user ＋ 13 内置）。

---

## 一、为什么用目录联接（junction）而不是复制

Box-Agent 的 user skill 根目录固定为 `~/.box-agent/skills`，只扫描此目录（内置另在 `Program Files\raccoon-ai\...\box_agent\skills`）。

方案对比（实测）：

| 方案 | 结果 | 问题 |
| --- | --- | --- |
| **拷贝** | 可用 | 同一 skill 在 DSH / WorkBuddy / Box-Agent 三处各一份，**修改必然漂移**。项目侧 skill 仍在高频迭代（`game-bug-hunt` 等当日 06:53 还在改） |
| **Junction（采用）** | 可用，已实测 | 单点维护：原库改，三个 agent 同时生效 |

**实测证据**：建 Junction 后 `list_skills` 立即返回该 skill，`available: true`、`source: user`、`path` 指向 `~/.box-agent/skills\<name>\SKILL.md`；`get_skill` 能正常读出正文（如 `e1-outro-expander`、`grill`、`research-model-routing`、`smartlib-citation-checker` 均实测通过）。

> ⚠️ 副作用（需知）：**改 skill 会同时影响所有 agent**，这是刻意的单点维护，不是缺陷。若要给 Box-Agent 单独改一份，须先取消链接再拷贝，见 §五。

---

## 二、接入清单（61 项）

### A. 项目内 `.dsh\skills`（12 项 · 《有翼之暗》专用）

`e1-outro-expander`｜`game-bug-hunt`｜`game-dev-expert-team`｜`reachability-audit`｜`renpy-dev-troubleshooting`｜`renpy-multi-system-vn-workflow`｜`session-handover`｜`skill-maintenance-audit`｜`sprite-alpha-repair`｜`u-series-scout`｜`watermark-remover`｜`windows-recycle-delete`

### B. 用户级 `~\.dsh\skills`（5 项）

`academic-search-assistant`｜`architect`｜`external-network-proxy`｜`grill`｜`ui-replica`

### C. 用户级 `~\.workbuddy\skills`（44 项）

科研线：`research-model-routing`｜`arxiv-pheno-scout`｜`academic-research-latex-helper`｜`academic-research-hub__skillhub`｜`arxiv__skillhub`｜`einstein-perspective__skillhub`｜`lmu-ltau-phenomenology`｜`sbi-normalizing-flows`｜`ml-coverage-calibration`｜`physics-verification-protocol`｜`physics-aware-plotting`｜`smartlib-citation-checker`｜`perplexity-research-bridge`｜`perplexity-workflow-optimization`｜`sympy-helper`｜`local-mma`｜`matplotlib-chinese-font`｜`pytorch`｜`dl-debugging`｜`jupyter-helper`

写作／美术／游戏线：`cn-novel-craft`｜`novel-deconstruction-pro`｜`novel-writing-agent`｜`story-engine-for-creator`｜`txt-novel-to-md`｜`avg-artbook-pdf-pipeline`｜`ai-portrait-ethnicity-fix`｜`vn-sprite-tone-repair`｜`agnes-ai-multimodal`｜`fbs-bookwriter`｜`chat-record-analysis`

工程／工具线：`dev-expert__skillhub`｜`pandoc-usage`｜`md-to-pdf`｜`md-math-render-fix`｜`base64-md-encapsulate`｜`pget-parallel-download`｜`web-access`｜`data-visualization-2`｜`find-skills__skillhub`｜`self-improving-agent`｜`delivery-no-pseudoblock`｜`scene-mode-guard`｜`workbuddy-guide`

### D. 同名去重（WorkBuddy 侧跳过 10 项）

WorkBuddy 库 54 个有效 skill 中接入了 44 个，跳过 10 个重复项：

- **9 个项目同名**（`reachability-audit`、`renpy-dev-troubleshooting`、`renpy-multi-system-vn-workflow`、`session-handover`、`sprite-alpha-repair`、`u-series-scout`、`watermark-remover`、`windows-recycle-delete`、`e1-outro-expander`）——已实测**项目版更新更全**：

| skill | 项目版 | WorkBuddy 版 |
| --- | ---: | ---: |
| `renpy-dev-troubleshooting` | 97,357 B | 47,949 B |
| `reachability-audit` | 72,846 B | 9,197 B |
| `renpy-multi-system-vn-workflow` | 60,178 B | 17,429 B |
| `session-handover` | 23,766 B | 3,966 B |
| `watermark-remover` | 17,385 B | 12,829 B |
| `windows-recycle-delete` | 18,000 B | 5,877 B |
| `sprite-alpha-repair` | 50,821 B | 50,822 B（仅差 1 字节） |
| `e1-outro-expander` / `u-series-scout` | md5 相同 | md5 相同 |

- **1 个跨库重复**：`academic-search-assistant` 在 `~/.dsh` 与 WorkBuddy 各一份且 md5 相同 ⇒ 指 `~/.dsh` 那份。

另有两个「裸目录」不能接入（无 `SKILL.md`，不是完整 skill）：WorkBuddy 的 `academic-research-hub`（只有 `references/`+`scripts/` 残骸，实际有效的是 `academic-research-hub__skillhub`）、`~/.dsh` 的 `multi-model-routing`（只有 `lib/`+`routing.json`，无 `SKILL.md`）。

---

## 三、顺带修好的 4 个真缺陷（YAML frontmatter 损坏）

接入前的全库体检发现 4 个 skill 的 frontmatter **无法解析**，Box-Agent 会标 `broken: true` / `missing required fields`，等于导入也白导。均已修复并留 `.bak_yamlfix_20261025`：

| skill | 缺陷 | 修法 |
| --- | --- | --- |
| `research-model-routing` | `description` 未加引号，正文含 `Triggers: …` 冒号 ⇒ `mapping values are not allowed` | 整值加双引号 |
| `smartlib-citation-checker` | 同上；且 `Production URL: …` 是被误缩进进 description 块的野行 | 加引号 ＋ 该行提升为独立字段 `production_url:` |
| `novel-deconstruction-pro` | 只有 `description_zh`/`description_en`，**无 `description`** ⇒ missing required fields | 用 `description_zh` 内容补 `description: >-` |
| `novel-writing-agent` | 同上（`description_zh` 为单行带引号） | 同上 |

修复后全库复验：**73 个 SKILL.md 全部 YAML 可解析、name+description 齐全，0 失败**。行尾保持原样（3 个 CRLF、1 个 LF 均未改变）。

---

## 四、已知限制（⛔ 不是故障，别误判）

1. **`get_skill` 偶发 `Skill validation did not finish; retry later.`**
   实测是**运行时全局校验的并发/超时**，与本次导入无关：连一个 3 行最小探针 skill 也报同样错误，而同一批里 `working-principle`／`demo-evaluator-2`／`code-review` 正常返回。**重试即成功**（`e1-outro-expander`、`grill`、`research-model-routing`、`smartlib-citation-checker` 均重试后读取成功）。⇒ 遇到时**换个时间点重试**，不要据此判定 skill 损坏。

2. **部分 skill 写的是 DSH / WorkBuddy 的专有工具名**
   本 agent 没有 `ops_bash`／`ops_grep`／`present_files`／`TaskList`／`AskUserQuestion` 等同名工具。实测依赖情况：
   - `wb_io`：**可用** —— 它是本仓 `tools/wb_io.py`（Python 模块，已实测 `import wb_io` 成功、`write_checked` 存在）。涉及 `game-bug-hunt`／`game-dev-expert-team`／`renpy-multi-system-vn-workflow`／`session-handover`／`skill-maintenance-audit`。
   - `ops_grep`／`ops_bash`／`present_files`／`TaskList`：本 agent **无同名工具**，涉及 `reachability-audit`／`external-network-proxy`／`base64-md-encapsulate`／`delivery-no-pseudoblock`／`session-handover`。⇒ 使用时按语义换成本 agent 的 `grep`／`bash`／`publish_artifact`／`todo_write` 即可，方法论本身有效。

3. **触发词可能与本 agent 内置 skill 竞争**
   新导入的 `canvas-design`／`data-visualization`／`pytorch` 等与内置同名同域，`list_skills` 会各返回一条，按 `source` 区分（`builtin` vs `user`）。

4. **`workbuddy-guide` / `scene-mode-guard` 是 WorkBuddy 客户端专属**
   `scene-mode-guard` 明确要求用户手动点客户端顶部按钮切换模式，在本 agent 无对应界面，实际只有「判定+提醒」部分可用。

---

## 五、回滚（取消某个导入）

单个取消（把 junction 拿掉即可，原库文件不受影响）：

```powershell
# 只删链接本身，⛔ 绝不能用 Remove-Item -Recurse（会删到原库内容）
cmd /c rmdir "C:\Users\84680\.box-agent\skills\<skill名>"
```

要「给 Box-Agent 单独改一份」而不是共享：先 `rmdir` 取消链接，再从原库复制过来，然后只改副本。

恢复被修的 4 个 YAML：`Copy-Item "<skill>\SKILL.md.bak_yamlfix_20261025" "<skill>\SKILL.md" -Force`。

---

## 六、验证读数

| 检查项 | 命令／手段 | 结果 |
| --- | --- | --- |
| 目录链接类型 | PowerShell `Group-Object LinkType` | Junction **61** ＋ 真实目录 **12**，共 73 |
| 全部可由 Box-Agent 识别 | `list_skills`（全量翻页） | 总计 **86**（73 user ＋ 13 内置），无 `broken` 项 |
| YAML 合规 | 自写解析脚本扫全部 `SKILL.md` | **73/73 通过** |
| 抽样 `get_skill` | 逐个实测 | `e1-outro-expander`／`grill`／`research-model-routing`／`smartlib-citation-checker`／`working-principle`／`demo-evaluator-2`／`code-review` 全部读到正文 |
| 项目门禁未受影响 | `python tools/check_skill_meta.py` | DSH 项目级 **12/12 合规**，rc=0 |
| `wb_io` 依赖 | `python -c "import wb_io"` | OK，`write_checked` 存在 |
| 项目全量回归 | `python tools/run_checks.py --quiet` | ⚠️ 有 17 项 FAIL，但**与本轮改动无关**：均为并行会话在改 `YYZA/`、`script/`、`tools/` 遗留的既有红灯（`check_ending_variant_marks`、`check_gate_controls`、`check_write_guard`、`check_audio_levels` 等）；本轮未触碰这些路径，仅新增 1 个 docs 文件。详见 §七。 |

---

## 七、与项目回归红灯的关系（⛔ 别归因错）

`run_checks.py` 本轮报 17 项 FAIL，**没有一项由本次 skill 导入引起**，取证：

1. 本轮在项目内只写了 **1 个文件**：`docs/03_质检与审计/skill导入box-agent_20261025.md`（新建，未被任何 checker 登记）。
2. 全部 skill 相关改动都在项目**之外**（`C:\Users\84680\.box-agent\skills\` 与 `~/.workbuddy/skills`、`~/.dsh/skills`），项目内 `.dsh/skills/` **文件内容一字未改**。
3. 反证读数：`python tools/check_skill_meta.py` → **12/12 合规、rc=0**，即「skill 元数据」这条链是绿的。
4. 失败项集中在 `YYZA/game/*`、`script/d7_branch_cost.rpy`、`tools/check_write_guard.py` 等——这些路径 `git status` 显示均带有**并行会话的在途改动**（`M`/`R` 状态），属其它会话的施工面。
5. 部分 FAIL 是 `PermissionError: CHAT_REFERENCE_PROTECTED`（不同进程同时扫同一批文件被保护机制拦），非内容违规。

> ⇒ 结论：本项目当前处于**多会话并行施工态**，全量回归红灯由在途改动造成。本次交付的验证以「skill 层读数」为准（§六前 5 行）。

---

## 八、保持同步的注意点

- 本项目 `.dsh/skills` 的 skill 被并行会话持续修改，**junction 会自动跟随**，无需重做导入。
- 新增一个项目 skill 时，如需给 Box-Agent 用，再补一条 junction 即可（不必复制）。
- 新增 WorkBuddy skill 同理指向 `~/.workbuddy/skills/<name>`。
