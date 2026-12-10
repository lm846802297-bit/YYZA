# 方案 · 客户端九席专家团 → DSH Agent Teams 配置映射

> 对象：把已导入客户端的「有翼之暗游戏开发团」（10 位专家 + 5 阶段）映射到
> `@deepseek-ai/dsh-experimental-agent-team-profile` 的运行时编排形态。
> 起草 2026-10-25。本方案**只出配置与判据，不代人执行**。

## 〇、一句话结论

**能映射，但不是「一对一翻译」，是「两种组织哲学的重写」。**

- 客户端专家团＝**固定编制**（角色、阶段、工作流都写死在 JSON 里，每次运行照谱走）
- Agent Teams＝**运行时组队**（团长按任务现场 spawn 人，靠名字＋描述＋任务派活）

⇒ 九席里**该常驻的变成常驻 teammate**，**该按需的变成临时 spawn**，
**阶段流程改由任务板的 `blocked_by` 依赖链来表达**。这是本方案的核心手法。

## 一、三条硬约束（先看这个，否则配置一定填不进去）

以下全部取自实装的 `lib/index.js` 源码，不是推测：

| # | 约束 | 源码证据 | 对九席的影响 |
|---|---|---|---|
| 1 | **teammate 名只能小写 kebab-case，≤64 字符，且不能叫 `lead`** | `MEMBER_NAME = /^[a-z0-9]+(?:-[a-z0-9]+)*$/u`；`value.length > 64`；`value === "lead"` 均报 `TEAM_INVALID_MEMBER_NAME` | 中文席名不能直接当 name ⇒ **必须给每个席取英文 slug** |
| 2 | **`maxMembers` 只数 teammate，团长不占名额** | 名册 `state.members` 初始为 `[]`；`buildTeamProjection` 单独把 lead 拼在首位；限额判断是 `state.members.length >= maxMembers` | 九席＝9 个 teammate，**`maxMembers` 至少要 9**。插件默认给的是 8 ⇒ **必须改配置** |
| 3 | **名字永久占用，失败的成员也占** | `teammate name "..." was already used in this Team`（`TEAM_MEMBER_NAME_TAKEN`）；README：`即使创建失败的 teammate 也保留其名字` | 名字取错或建失败 ⇒ 那个名字**这辈子不能用**，必须换名 |

## 二、配额与配置改动（必须改，否则第九席建不出来）

现状：`cordis.patch.yml` 写死 `maxMembers: 8`。

```yaml
# 现状（插件包内 cordis.patch.yml 第 20 行）
- id: agent-team
  config:
    maxMembers: 8     # ← 只够 8 个 teammate，九席差 1 个
```

**改法**：不要改 `node_modules` 里的包（升级即失效），在**用户 patch** 里覆盖：

```yaml
# 用户 patch（覆盖插件默认值）
- id: agent-team
  config:
    maxMembers: 10      # 九席 9 + 1 个余量（改名/重试要用）
    maxTasks: 256
    maxMessageBytes: 65536
    disposalTimeoutMs: 5000
```

⚠️ 另需确认 `tool-agent-team` 的 `interrupt` 开关（默认 `true`）。**建议保持开启** ——
九席里质检席有可能跑很久，团长需要 `interrupt_agent` 能叫停。

## 三、九席 → teammate 映射表

`name` 列**必须严格照抄**（小写 kebab-case）；`context` 列含义见 §四。

| 席位 | teammate name | context | 常驻/按需 | 职责（写进 description，≤短句） |
|---|---|---|---|---|
| 项目主理人（团长） | — | — | **Lead 本身** | ⚠️ 不 spawn，它就是会话 |
| 叙事改编 | `narrative` | `fork` | 常驻 | 剧本与真相圣经一致性改编，判断伏笔/时间线/物证/动机是否被破坏 |
| 系统玩法 | `gameplay` | `fresh` | 按需 | 玩法机制闭环与平衡，与线索/推理/层门控的冲突判断 |
| RenPy工程 | `renpy` | `fresh` | 常驻 | 引擎层可行性与存档跳转影响，一切结论以 lint 报告为准 |
| 美术视觉 | `art` | `fresh` | 按需 | CG/BG/立绘/UI 方案与验收，构图与上屏可读性 |
| 音频演出 | `audio` | `fresh` | 按需 | 配乐音效配音与演出节奏，逐句对齐与切换点 |
| 玩家体验 | `player` | `fresh` | 常驻 | 首次通关视角的可读性、挫败点、玩家面四不 |
| 质检审计 | `qa` | `fresh` | 常驻 | 回归读数真实性、证据链、失败归属 |
| 合规宪法 | `compliance` | `fork` | **常驻（不可省）** | 宪法红线与现象层守门，有一票否决权 |
| 发行运营 | `release` | `fresh` | 按需 | 版本节奏、更新说明不剧透、素材就绪度 |

**常驻 5 席**：`narrative` / `renpy` / `player` / `qa` / `compliance`
**按需 4 席**：`gameplay` / `art` / `audio` / `release`

⭐ **为什么合规宪法必须常驻**：它是唯一一票否决席（客户端配置里也是这么定的）。
如果按需才拉，等于「要它否决时才请它来」，否决权形同虚设。

## 四、`fresh` vs `fork` 怎么选（这一步最容易错）

源码事实：
- `fresh`：`starts without Lead history`（不继承团长对话）
- `fork`：`inherits completed Lead turns`（继承团长已完成的轮次）
- 默认值 `fresh`

**判断规则（本方案采用）**：

| 条件 | 选 | 理由 |
|---|---|---|
| 该席的判断**依赖团长已谈过的项目上下文**（真相圣经、宪法条款、先前裁定） | `fork` | 否则它得靠 prompt 重述一遍，且容易理解偏差 |
| 该席工作是**独立的客观核验**（跑 lint、跑门禁、看图） | `fresh` | 不受团长先入之见污染，**这正是它的价值** |

⇒ 所以：`narrative` 与 `compliance` 选 `fork`（要继承上下文才判得准）；
`qa` 选 `fresh`（审计最怕被主理人的假设带偏）；
其余按上表。

⚠️ **fork 的代价**：继承团长历史 = 吃掉与团长同等量级的 token。
所以**不要全席 fork**，只在「判据依赖上下文」的两席上用。

## 五、五阶段 → 任务板依赖链（核心手法）

客户端用 `orchestration.stages` 写死五步。Agent Teams **没有阶段概念**，
等价表达是**任务板 + `blocked_by` 依赖**。

`team_task_create` 的 `blocked_by` 语义（源码）：`Task ids that must complete first`，
且 `Readiness never starts an owner`（任务就绪**不会**自动叫人，得团长 `send_message` 唤醒）。

### 建板序列（团长按此顺序调用）

```text
T1  定题与配席            owner: lead            blocked_by: —
T2  分席取证              owner: qa              blocked_by: T1
T3  冲突裁定              owner: lead            blocked_by: T2
T4  宪法复核              owner: compliance      blocked_by: T3
T5  终审交付              owner: lead            blocked_by: T4
```

⚠️ **T4 排在 T3 之后是有意的**：先按「品质 > 体验 > 内容 > 工期」裁完，
再让宪法席做**一票否决**的复核。若把 T4 前置，否决会发生在方案定型前，
容易变成「先否掉一切」而不是「裁完再核」。这一点与原客户端的阶段顺序一致。

### 每步的实际工具调用

**T1（团长自己做，不 spawn）**
```
team_task_create(subject="定题与配席", description="<范围/验收/席位/阻塞条件>")
```

**T2（分席取证）**
```
spawn_teammate(name="narrative", description="叙事改编", prompt="<完整任务>", context="fork")
spawn_teammate(name="qa",        description="质检审计", prompt="<完整任务>", context="fresh")
team_task_update(task_id="T2", expected_revision=<当前>, action="claim")
# 各席干完后由团长或本人 complete
```

**T3（冲突裁定，团长）**
```
list_agents()        # 先看谁 inactive
send_message(target="<某席>", message="<要它补的判据>")   # 唤醒 inactive
wait_agent()         # 等变化，超时后重新 list
team_task_update(task_id="T3", expected_revision=..., action="complete")
```

**T4（宪法复核）**
```
send_message(target="compliance", message="<待核内容 + 要求逐条给条款号>")
wait_agent()
```

**T5（终审，团长）**
```
team_task_list()     # 核对六项齐不齐
team_task_update(task_id="T5", action="complete")
```

## 六、九席判据怎么搬进 prompt（不能照抄 JSON）

客户端的 `instructions` / `visibleRules` 是**配置字段**；Agent Teams 里
**没有「角色卡」这个概念**，判据只能写进 `spawn_teammate` 的 `prompt`。

**写法（每条 prompt 的固定骨架）**：

```text
你是「<中文席名>」，本项目的<专业面>负责人。

## 你的判据（必须逐条遵守）
- <从客户端 instructions 提炼的 3-5 条硬判据>

## 你的交付物
<outputFormat 原文>

## 边界
- 只说本专业面内的话，不越界评其它面。
- 没有独立判据就明说「本席弃权」，不要凑同意。
- 结论必须带文件:行号或命令+实际输出。

## 本次任务
<具体要做的事>
```

⚠️ **三个不要**：
1. **不要**把整份客户端 JSON 塞进 prompt（浪费 token 且它读不懂 `orchestration` 字段）；
2. **不要**在 prompt 里重复 `teamPolicy` 已经说过的协作规则（源码里每个成员都自动收到
   `Agent Teams is available in this session ...` 那段）；
3. **不要**指望 teammate 自己去读 `docs/` 里的九席卡 —— `fresh` 成员不继承上下文，
   要它读什么，**在 prompt 里写明路径**。

### 判据浓缩示例（合规宪法席）

```text
你是「合规宪法」，本项目的宪法与现象层守门人，对宪法议题有一票否决权。

## 你的判据
- 射程只限宪法红线与现象层；其余一切自由，不得以「不合规范」为由否决。
- 现象层五项不可改：谁死了、顺序、物证、比拟对应、到场者身份。
- 不暴露计数与缺口：玩家面不得出现总数、进度、缺口、未解锁类表达。
- 丙型永不裁定；驳回走现象层；该不补答的不补答，悬置不回收。
- 否决必须指明具体条款与原文位置；说不出条款不得否决。
- 不得以工作量、成本、工期为由放行违宪改动。

## 你的交付物
宪法核验表：条款／原文位置／命中或未命中／理由／处置（放行、必须改、否决）。

## 边界
- 只判合宪性，不评价品质与体验；不代替主人做设定裁定。
- 没有独立判据就弃权，不凑同意。
```

（其余八席照同一骨架填，判据源文件：`docs/02_系统设计/方案_客户端专家团九席_20261025.md` §三～§四）

## 七、写盘冲突：本方案最需要警惕的地方

⚠️ **这是我认为您这个项目用 Agent Teams 最大的风险，不是配置问题。**

源码原文（每个成员都会收到这段）：

> `The Team Lead and all teammates share the same working directory and filesystem. Edits are immediately visible to every member. Split write work into disjoint scopes, record expected write scopes on shared tasks, and use task dependencies when work must be ordered. Write-scope overlap is advisory, not a lock.`

以及：

> `Bash, formatters, code generators, and scripts are not fully protected by the filesystem version guard`

翻译成人话：
- **所有人共用一个目录，无隔离、无锁**
- `write_scopes` **只是警告，不阻止**
- **Bash / 生成器 / 脚本完全不受文件版本保护**

### 对您这个项目的具体风险

您的记忆里明确记着：*多批并行会话同时开发同一项目，工作区与暂存区常被他会话占用*。
现在如果再叠 5～9 个 teammate 同时改文件：

| 高危场景 | 后果 |
|---|---|
| 两个席同时改 `manor.rpy` | `read/edit/write` 有 `FS_STALE_VERSION` 保护会报错重试；但**Bash 脚本改文件完全没有保护** ⇒ 静默覆盖 |
| 某席跑 `gen_*.py` 生成器 | 生成器会重写 `docs/`、`MEMORY_DETAIL.md` 等公共产物，**极易与并行会话互相踩** |
| 某席跑 `run_checks.py` | 只读为主，但 `check_gen_drift` 会**重跑生成器**再还原 ⇒ 有瞬时写盘 |
| 两个席同时 `git add` | 暂存区串味，正是您反复叮嘱的禁区 |

### 本方案给的防线（三条，必须写进 prompt）

1. **写盘白名单制**：每个任务用 `write_scopes` 显式声明允许改的路径前缀，
   prompt 里同时写死「**只准改 `<scope>` 内的文件，越界先问团长**」。
   ⚠️ `write_scopes` 是**咨询性**的，所以**真正的约束必须写在 prompt 里**。
2. **同一时刻只允许一个「写盘席」在跑**：读盘/审计/评审可以并行，
   **改文件的席串行**。用任务 `blocked_by` 强制排序。
3. **禁止 teammate 碰 git**：`git add/commit/push` 一律由团长（会话本身）做，
   prompt 里明确「不许运行任何 git 写命令」。

## 八、`sub_agent` 与 `spawn_teammate` 的关系（别混用）

插件 patch 已禁用四个旧工具，但**本会话里仍在用的是 `sub_agent`**（一次性委派）。
两者差异：

| | `sub_agent`（现在能用） | `spawn_teammate`（插件启用后可用） |
|---|---|---|
生命周期 | 一次性，返回结果即结束 | **持久**，可反复 `send_message` 唤醒 |
上下文 | 独立，父看不到中间过程 | 有 roster，`fork` 可继承团长历史 |
协作 | 无成员间通信 | 成员之间可互发消息、共享任务板 |
适用 | 单次取证、单点任务 | 多轮迭代、需要反复追问的评审 |

⇒ **九席这种「反复追问、互相裁定」的形态，确实更适合 Agent Teams**；
但**单次任务（如「跑一遍门禁给我读数」）用 `sub_agent` 更省**。

## 九、落地步骤（四步，前两步零风险）

| 步 | 动作 | 风险 |
|---|---|---|
1 | 用**隔离 profile** 验证插件能起（`dsh plugin --profile headless add ...`，空目录跑一次双 teammate 任务） | 无（不碰项目） |
2 | 在用户 patch 里把 `maxMembers` 改到 10 | 低（改配置，可回退） |
3 | 在**只读任务**上试九席（如「审这一章玩家面是否剧透」，全席只读不写） | 低 |
4 | 逐步放开写盘席（先只给 `renpy` 一个写盘权限，跑通再加） | 中（有覆盖风险，见 §七） |

## 十、如实标注：我没验证到的部分

1. **本会话里 `spawn_teammate` 等九个工具尚未可用** —— 我用 `tool_search` 查了
   `spawn_teammate` / `team_task` / `list_agents` / `teammate` 四组词，**零命中**。
   插件装在 `desktop` profile 且已启用，但**当前会话没走该 profile**。
   ⇒ 本方案是**照源码写成的配置映射**，**未经真机跑通**。要跑通需换 profile 起会话。
2. **teammate 能否指定不同模型：未确认**。`spawn_teammate` 的参数只有
   `name` / `description` / `prompt` / `context` 四个，**没有 model 字段**；
   模型来自 `freshProvider` / `forkProvider` 的 provider 配置。
   ⇒ 想让「质检席用便宜模型、宪法席用强模型」目前**做不到按成员指定**。
3. **`interrupt` 开关的实际效果未实测**（默认 `true`，我按源码推断行为）。
4. **任务板 `claim` 与 `reassign` 的权限细节**：源码显示「只有 Lead 可 reassign 与 interrupt」，
   但**任何成员都可 claim 未锁定任务** —— 可能出现两席抢同一任务，靠 CAS 版本号兜底。

## 十一、与另两套的关系（一句话分清）

| 体系 | 形态 | 现在状态 |
|---|---|---|
客户端专家团 | JSON 固定编制，界面导入 | ✅ 已可用（`custom-team-cbca4b61`） |
DSH Agent Teams（本方案） | 运行时组队，模型自己拉人 | ⚠️ 已装未生效（需换 profile） |
项目内 `.dsh/skills/game-dev-expert-team/` | SKILL.md 文档，靠触发词唤醒 | ✅ 已可用（判据同源） |

---

## 取证与复现

- 插件源码：`C:\Users\84680\.dsh\profiles\desktop\node_modules\@deepseek-ai\dsh-experimental-agent-team\lib\index.js`
  （`MEMBER_NAME`、`maxMembers`、`DEFAULT_MAX_MEMBERS = 16`、`TEAM_MEMBER_LIMIT`）
- 工具 schema：`...\dsh-experimental-tool-agent-team\lib\index.js`
  （九个工具的 `parameters` 与 `teamPolicy` 全文）
- 默认配置：`...\dsh-experimental-agent-team-profile\cordis.patch.yml`（32 行，`maxMembers: 8`）
- 已启用状态：`C:\Users\84680\.dsh\profiles\desktop\package.json` → `dsh.profile.bundles` 第 4 项
- 版本：本机 `0.2.1-rc.2`｜npm `latest=0.1.5-alpha.2`、`next=0.2.1-rc.3`
