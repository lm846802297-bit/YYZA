---
name: skill-maintenance-audit
description: "维护《有翼之暗》的 Skill 入口、触发边界和参考文件，或在并行改动后复核 Git 归属时使用。"
agent_created: true
---

# Skill 体检与维护审计（Skill Maintenance Audit）

> 用途：**当「skill 本身」成为被审对象时**，按本清单走，⛔ 别再从 `.workbuddy/memory/` 日志里临时拼方法。
> 判据出处：`MEMORY_DETAIL.md` §35lo／§35lp（含延伸）／§35lg 追加段／§35az／§附录·AGENTS 收尾动作细则。
> 本 skill 由 2026-10-17 主人 m00032「按你建议做」授权新建；判据均来自 2026-10-16～10-17 三连实证。

## 一、什么时候用本 skill（判据 35az 第四条触发）

主人 m15128「以后自己优化 skill」之后，**常规增补**可自行判断直接执行；但下列动作**仍须先问**（35az 例外）：
① **新建 skill** ② 改动涉及 `description`（影响 DSH catalog 匹配）③ 删既有内容。
本 skill 主要服务：**主人点名「体检／审计／瘦身／有没有必要存在／撞不撞车」这类**——即「skill 自身」是审对象。

## 二、验证对（每次改完必跑，报读数必须 7/7→N/N）

| 验证 | 命令 | 判定 |
|---|---|---|
| 元数据合规（四段：frontmatter／name+description／description 非空／字段不吞） | `python tools/check_skill_meta.py` | 退出码 0，报 N/N 合规 |
| DSH 加载器规则复刻（目录束／kebab-case name／description 非空／yaml+js-yaml 双解析器一致） | `node tools/_verify_dsh_skills.cjs` | 退出码 0，报 N/N 通过 |
| 控制符体检（⛔ TAB／LF／CR 之外的非法字符） | 既有筛查器 | 0 命中 |
| 门禁回归 | `python tools/run_checks.py --gate-only --quiet` | rc=0 |

⚠️ 两器都**不硬编码数量**（按 `.dsh/skills/*/SKILL.md` 实扫），所以新增 skill 后读数自然从 7/7 变 8/8，⛔ 别当异常。

## 三、判据 35lo —— 审自指型文档的第一项

**拿它自己的禁令清单反查它自己。** 实证：`game-bug-hunt` 自审 6 条 bug 里 2 条正是「规则写了、自己违反」：
§四「六条硬要求」实为 15 条（自犯 §九·12 所禁的「正文快照数字」）／§一「手工抽查」与 §八·6「现跑 `--all`、
⛔ 别手工抽查」文件内双事实源。
**通用做法**：先摘出该 skill 自己列的禁令/硬要求/度量铁律，逐条对它的正文与代码块执行一次。
**配套**：`checkers.json` 的 `kind` 决定默认回归射程 ⇒ **「没看见红」≠「绿」**，报绿须同时报档位射程。

## 四、判据 35lp —— 指针级幽灵三查（写指针前必逐处 grep）

幽灵引用分**三类**，缺一类就会漏：
1. **文件级**：指针指向的文件不存在；
2. **路径级**：路径半段、目录前缀缺失（如 `testimony_*.rpy` 实存于 `YYZA/game/`）；
3. 🔴 **指针级**：**文件存在、节存在，但「决定性实验／判据本体」不在那节**——只有结论。
   实证：`reachability-audit §4.15` 只有结论，决定性实验在 `MEMORY_DETAIL.md:9251`（35ih 其四）。

**红线句**：**去重＝换落点，不是删字**；写指针前必须逐处 grep 验证目标**真在里面**，⛔ 凭印象。
**审计工具**：现役器 `tools/check_ghost_refs.py`（默认只扫 `AGENTS.md`／`MEMORY.md`；`--all` 才纳入 `MEMORY_DETAIL.md`＋`os.walk("docs")` 全部 .md；`--list` 只列被引用的器名）。
    ⚠️ 2026-10-16 的 `tools/_tmp_skillref_audit_20261016.py` 是临时脚本**已删**——⛔ 别再把它当指针引用（本文件已按 35lp 修正）。
    ✅ 思路：只读＋阳性对照（已知存在两个要命中、已知不存在一个要排除）。

## 五、撞车审计三档（35lp 延伸 · 邻接 skill 触发词）

三档逐层收：
1. **逐字相同短语**（如两 skill 都写 `renpy lint`／`renpy quit`）；
2. **共享 ≥5 字符串片段**；
3. **边界声明在场**（每个 skill 是否声明「什么情况不该走我」）。

**订正手段**：让触发词簇（语义所有者保留）+ 补边界声明；⛔ 让出关键词后要在自己 description 里补边界条款。
🔴 **度量口径自伤（实证）**：加完边界条款后逐字撞车反而 0→3——**边界条款本身会引用邻接 skill 关键词**，
**必须排除在撞车度量之外**（切掉「触发词边界」之后的部分再量）。改前 0，改后仍须复量。

## 六、判据 35lg —— 文档下沉三查（把内容搬进 references 时）

下沉/搬家**三条都出在「搬」的形态，不在内容**：
1. **停靠点**：⛔ 误用「下一节」——会「连坐」把下一节一起搬走（实证 §11 连坐未搬走）；要写清「到本节止」。
2. **双分隔线**：段尾原 `---` 再追加 `---` ⇒ 两连；搬出时把尾部 `---` 一并搬走。
3. **验收断言与模板自洽**：验收脚本别把模板里没有的东西设 `must_not_contain`、别把存档节**正文首行**当节边界；
   假红会掩盖真红。另：验收脚本停靠标记若已在目标文件里改名，也属假红。
**工具坑**：`tools/wb_io.py:167` 成功打印含 `✅`(U+2705)，本机 stdout＝GBK ⇒ `UnicodeEncodeError`，
且在写盘之后 ⇒ 多文件补丁**只写第 1 个就中断**。正解＝脚本首行
`sys.stdout.reconfigure(encoding="utf-8", errors="replace")`；重跑前加**幂等守卫**。
**计数口径**：`write_checked(expect_delta=…)` 必须用 `wb_io.counts()` 同口径，⛔ 别用 `text.count("\n")`。

**第四查：`MEMORY.md` 索引行的「下沉」＝这条正文在 DETAIL 真的存在**（2026-10-28 立 · 判据 35vy 收尾实证）。
索引行下沉的判据不是「这行够长」，而是**这一号的正文已在 DETAIL 有段落**：
按行首前缀挑候选后，⛔ 别凭印象，逐条 `grep` DETAIL 取证；命中 0 ⇒ **下沉＝丢信息**，一律跳过
（实证：`- 35tw·推论4｜` DETAIL 命中 **0**，差点被当长行搬走）。同一号有多个「·补」段时，DETAIL 有 `35li·补1`
不代表有 `35li`，**按最具体的串去 grep**。
**余量口径**：写入规范要求余量 ≥600 才停手 —— 不是「>0 就行」。实测一次下沉 5 行后余量仍可能 523，
要再补一刀（第二次挑 1~2 条）才回到 613；⛔ 别把「刚好没超上限」当达标。
**写法**：一次一个临时 py 脚本（`io.open(P,"wb")`→`shutil.copy2` 备份→`os.replace`），脚本内先断言
「命中条数＝期望条数」，不等就 **拒绝改**（防并行会话刚删/刚加导致误删），写完再断言新行在、旧行不在。

## 七、改 skill 红线（35az）

- 改前 `.bak`；**纯增补优先**；改完**必 diff 复核**（确认只增不删）；
- 改 `description` 后必须确认 DSH catalog 能刷新（否则加载器拿不到新触发词）；
- ⛔ 删既有内容（除非主人裁定退役，见 §八）；
- 新建 skill／改 description／删内容 ＝ 仍须先问（m15128 例外）；常规增补 ＝ 自行判断直接执行。
- 落点 ⛔ 只此一处：`.dsh/skills/<名字>/SKILL.md`（项目级）；⛔ 不是 `.workbuddy/`、⛔ 不是用户级 `C:\Users\84680\.workbuddy\skills`。
- 🔴 **含反引号的中文内容 ⛔ 经 bash 命令行／heredoc 写**（2026-10-20 连撞两次 · 第 18 个自犯错）：
  bash 里反引号＝**命令替换**，`\`expect_delta\`、`\`_is_ignored_oneshot\` 会被 shell 吞掉，
  **静默写成空**（skill §十六首版 `expect_delta` 变空、日志 P2 的 `_` 前缀也被吃）。正解＝
  把内容放进**脚本文件**（.py）再 `python <脚本>` 写；写完必须 grep 锚点（`expect_delta`／`_is_ignored_oneshot`）
  确认没被吃。同族 35kl（成功却长得像崩了）／35oe（临时文件＝新内容）。

## 八、本仓 skill 现状（⛔ 别把退役的当可用能力引用）

> ⚠️ **本节是活清单，不是历史快照**——2026-10-25 主人指出本节曾停在 10-17 的「8 个」，实际已 12 个。
> 🔴 **维护规则**：新增/退役 skill **必须同批更新本节**；本节的数字**只写「当前实况」**，
> 历史演进另记下面「沿革」一格，⛔ 别把沿革混进「现役」列表。
> 复核命令（⛔ 别手数）：`ls .dsh/skills | wc -l`

- **现役 12 个**（2026-10-25 核，实跑 `ls .dsh/skills` 得 12）：
  `e1-outro-expander`／`game-bug-hunt`／**`game-dev-expert-team`**／`reachability-audit`／
  `renpy-dev-troubleshooting`／`renpy-multi-system-vn-workflow`／`session-handover`／
  `skill-maintenance-audit`（本 skill）／`sprite-alpha-repair`／`u-series-scout`／
  `watermark-remover`／`windows-recycle-delete`
- **`game-dev-expert-team`＝组织形态**（2026-10-25 主人命新建）：1 主理人 ＋ 9 专家，
  只管「多角色协同／冲突裁定／证据包」，⛔ 不抢上面各领域 skill 的所有权（边界见其 §十）。
- **沿革**（⛔ 不是现役清单，仅供追溯）：2026-10-17 时点为 8 个 → 2026-10-25 主人命「把 WorkBuddy 侧
  本项目 skill 移植到 DSH」，3 个**复役**（`sprite-alpha-repair`／`u-series-scout`／`e1-outro-expander`）
  ⇒ 8 ＋ 3 ＝ 11 → 再加 `game-dev-expert-team` ＝ **12**。
- **2026-10-15 主人裁定退役 11 个**（`scene-mode-guard`／`txt-novel-to-md`／`cn-novel-craft`／
  `novel-deconstruction-pro`／`ai-portrait-ethnicity-fix`／`avg-artbook-pdf-pipeline`／
  `vn-sprite-tone-repair`／`story-engine-for-creator` 等）＋更早 `novel-writing-agent`：
  **目录已物理清理**，SKILL.md 与附带的 scripts/references 永久留在 git 史中；⛔ 别引用（判据 35kr）。
  ⚠️ 其中 `sprite-alpha-repair`／`u-series-scout`／`e1-outro-expander` **已复役**（见上「沿革」），
  ⛔ 别再按本段把它们当退役项排除。


## 九、分工：判据该进 MEMORY 还是 skill？

判据 35aw：**跨任务判据 ⇒ `MEMORY.md`／`MEMORY_DETAIL.md`**；**某类任务步骤 ⇒ 对应 skill 清单**。
本 skill 只收「skill 维护」这类任务的步骤与自检；⛔ 不在此重述 MEMORY 的判据正文（复制即漂移）。

- **35ls「先匹配再新建」**（2026-10-17 主人裁定，细则见 `MEMORY_DETAIL.md` §35ls）：任务收尾自问「本轮经验值得做成 skill 吗」——
  值得 ⇒ 先找现有 skill，**有匹配就完善它（⛔ 不新建）**，确无匹配才新建；新建／改 description／删内容仍须先问主人（35az 例外）。
  ⇒ 本 skill 正是「skill 维护」这类任务的匹配落点；判定「要不要新 skill」先回 §九 的分工线，⛔ 别默认「新经验＝新 skill」。

---

> ## 📑 下沉指针表（2026-11-14 深度瘦身 · 读不到的节在这里）
>
> 本文件只留**体检清单主干**（一~九：何时用/验证对/35lo自指/35lp幽灵/撞车三档/35lg下沉三查/35az红线/本仓现状/35aw分工）。
> 十及之后的**并行 git 归属与各判据细则**已逐字下沉到 `references/git归属与判据细则.md`，**编号未变**。
>
> | 节 | 主题 | 位置 |
> | --- | --- | --- |
> | 十 | 并行会话改 skill 后复核 git 归属（35lt） | `references/git归属与判据细则.md` |
> | 十一 | 折叠行是索引层暗区（35nv） | 同上 |
> | 十二 | 提加检查前先 grep 同义判定（35nz） | 同上 |
> | 十三 | 临时文件＝新内容（35oe） | 同上 |
> | 十四 | screen 也要独立白盒对照（35ny） | 同上 |
> | 十五 | 清单校验方向：锚点反向查 | 同上 |
> | 十六 | 什么才算真守卫（35kl） | 同上 |
> | 十七 | 提交≠落库：共享登记表与行尾（35tt） | 同上 |
> | 十八 | 派子代理前任务前提先取证（35yi） | 同上 |
> | 十九 | 待裁定也是状态词（35yk） | 同上 |
>
> **一~九 仍在上方本文件内**（体检清单主干，单次 get_skill 可读全）。
