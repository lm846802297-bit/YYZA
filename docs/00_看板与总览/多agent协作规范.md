# 《有翼之暗》多 agent 协作规范

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`docs/00_看板与总览/文档地图_20260918.md` ｜ `docs/00_看板与总览/开发进度.md` ｜ `脚本/真相圣经/有翼之暗_真相圣经_开发版.md`

> 🔴 **为什么有这份文档**（2026-10-10 建）：
> 本项目**长期多会话 / 多 agent 并行**（实测：本会话一天内就撞了
> **编号 3 次、文件覆盖 1 次、暂存区污染 1 次**），但相关约定**散落在四处**：
> `AGENTS.md`（3 处）· `MEMORY.md`（2 处）· `MEMORY_DETAIL.md`（30+ 处）· `.githooks/pre-commit`（1 处）
> ⇒ **新 agent 无法一次读全**，重复踩坑。本文档把散落约定**集中为单一权威**。
>
> ⚠️ **与记忆的分工**：本文档＝**协作专项**（可操作规范）；
> 具体教训的**判据原文**仍在 `MEMORY_DETAIL.md`（本文档给出指针）。
> ⛔ 冲突时以 `MEMORY_DETAIL.md` 的判据原文为准。

---

## 一、🔴 三条硬禁令（违者会造成他人工作丢失）

### 1. ⛔ 不用 `git add -u` / `git add -A` / `git add .`

**为什么**：会**抓取并行会话的改动**一起提交 ⇒ 把别人未完成的工作带进你的提交。

✅ **正解**：**逐路径精确 add**
```bash
git add "tools/my_script.py" "docs/xx.md"      # ✅ 显式列路径
git add -u                                      # ⛔ 禁止
```

⭐ 出处：`AGENTS.md` §〇·一 铁律④ ／ `MEMORY_DETAIL.md` **A4**

### 2. ⛔ 不覆写共享可写状态（暂存区 / 工作区文件）

**为什么**：**暂存区是多 agent 共享可写状态，不是私人草稿区**。
实测事故：为测钩子用 `git update-index --cacheinfo` 把坏 AGENTS.md 塞进暂存区，
自以为「只动暂存区」安全 —— **判断错误**：工作区后来也被覆盖，
且**并行会话把它提交入库**，最终需另一会话修复。

✅ **正解**：
- 测钩子**只喂 stdin**（`echo ... | .githooks/pre-commit`），⛔ 不碰真实暂存区；
- 改文件前先读、写盘用**三段式**（备份 → 临时文件 → `os.replace`）；
- 写前加 **md5 守卫**（若文件已被他人改动 ⇒ 中止）。

⭐ 出处：`MEMORY_DETAIL.md` §二·40 ／ 本文档 §四

### 3. ⛔ 不做「未被批准的顺带操作」

**为什么**：**「看起来是好事」最容易绕过审批**。
实测：主人批准 5 项，我做完后「顺带」清理备份，删 361 个 `.bak_*`，
其中 **52 个被 git 跟踪** ⇒ 显示为删除 ⇒ 必须完整回滚。

✅ **正解**：**授权范围以「主人批准的清单」为准，⛔ 不以「我发现的问题」为准**。
发现范围外问题 ⇒ ✅ **报告**，⛔ **不动手**。

⭐ 出处：`MEMORY_DETAIL.md` **35ba**

---

## 二、🔴 判「是不是并行会话造成的」——唯一硬证据＝md5 / mtime

**⛔ 常见误判**：「连跑两次结果不同 ⇒ 不稳定」——
**两次都可能复制到了同一个旧中间态**，这不是证据。

✅ **唯一硬证据**：**md5 或 mtime 对照**。

| 场景 | 判据 |
| --- | --- |
| 文件内容对不对 | 比对 **md5**（不是看大小/时间） |
| 是不是并行会话改的 | 看 **mtime** + 内容双看（⛔ 只看 mtime） |
| 漂移是谁造成的 | **先分清**再动手（实测：圣经行数漂移 12979→12980 是并行会话所为，⛔ 不代改） |
| 探针/工具是否真跑了 | 结果文件 **mtime 本次**（⛔ 别只看内容——内容可能是旧的） |

⭐ 出处：`MEMORY.md` **17d** / **35b** ／ `MEMORY_DETAIL.md` **#49**、**#62**

### 并行会话「收手」判据

```
newest_age = min(所有非 _lead_ 的 .rpy/.rpyc 的 mtime 年龄)
newest_age > 60s  且  churn = 0   ⇒  可判对方收手
```
⚠️ **两条都要有，缺一不可**（只看 churn 会把正在写但还没写完的算成"没动"）。

⭐ 出处：`MEMORY_DETAIL.md` **#49**（覆盖 #47 条末尾那条）

---

## 三、🔴 共享资源：编号 / 章节号（最容易撞）

**编号是共享资源**，并行会话各自追加 ⇒ 靠人 grep 极易撞（本会话撞 3 次）。

### 3.1 记忆编号（`35xx`）

| 坑 | 正解 |
| --- | --- |
| ⛔ 用纯 `sorted()` 取"末 N 个" | `sorted(s, key=lambda x:(len(x[2:]), x[2:]))`（`35z` 会被纯 sorted 排到 `35aa` **后**） |
| ⛔ **用编号判重**（编号会被占用） | ✅ **用内容特征判重**（如 `if "skill 要不要优化" in m`） |
| 撞号了怎么办 | 保留先写入者，后来者改号；⛔ 不删（内容可能不同） |

✅ **自动化**：`python tools/check_memory_ids.py`（已进门禁，抓真重复）

⭐ 出处：`MEMORY_DETAIL.md` **35ba** ／ `AGENTS.md` §〇·二 第 4 条

### 3.2 看板章节号

追加看板章节前**必须先扫已有 `§三百X` 取最大号**——
实测：我用了 `§三百二十`，而并行会话**已占用该号** ⇒ 实际应为 `§三百二十二`。

⭐ 出处：`MEMORY.md` **35f**

---

## 四、🔴 改文件的标准动作（防覆盖 + 防行尾损坏）

### 4.1 写盘三段式

```
① 备份：<file>.bak_<日期>_<用途>
② 写临时文件：<file>.tmp_<用途>
③ os.replace(tmp, file)      # 原子替换
```
✅ **写前守卫**：先算 `md5`，落盘前再算一次 ⇒ 不等则**中止**（说明被并行改过）。

### 4.2 行尾（本项目最易踩的坑之一）

| 规则 | 说明 |
| --- | --- |
| ✅ **按原行尾回写** | `newline=""` ＋ 探测 |
| 🔴 **「原」＝ git HEAD 基准** | ⛔ **不是「我读到的工作区状态」**（工作区可能已被他人偏离） |
| ⛔ 禁 PowerShell 改中文 .md | 用 Python |
| ⚠️ 验行尾须用 `chr(13)+chr(10)` 计数 | ⛔ 别写 `count(b"CRLF")`（字面串，**恒为 0**） |
| ⚠️ 判行尾类型 | `crlf==0`⇒纯LF；`crlf==lf`⇒纯CRLF；**其他⇒混合（需注意）** |

⭐ 出处：`MEMORY_DETAIL.md` **35h** / **35ay** / 本文档 §五

### 4.3 批量改文件的额外要求

```bash
# ① 语法基线（改前全部可编译）
# ② 内容等价性断言：用 Counter 差（⛔ 不用集合差 —— 会漏掉重复行）
# ③ 改后语法回归 + 编码回归
# ④ diff 复核：git diff --numstat ⇒ 确认「只增不删」
```

⭐ 实例：批量补 `reconfigure`（94 文件）——小样验证抓出 2 个真问题、
断言自身有 bug 导致 94/94 误拦。**教训：断言本身也要验证。**

---

## 五、🔴 提交前的检查清单

```bash
# ① 一键回归（门禁必须全绿）——🔴 2026-10-26 起**分三档，⛔ 日常别全量**（判据 29ey·补8）
#    ⚠️ 前提：python 须装了 requirements.txt 依赖（python tools/check_deps.py 自检；缺 Pillow ⇒ check_bg_layout rc=3「环境不满足」）
#
#    档位选法（按「这次改了什么」选，不是按心情）：
#    · 改 1–3 个文件、只想知道自己有没有搞坏 ⇒ 定向：--only <file|用途片段,...>
#         python tools/run_checks.py --only estate_map,nohu_dlc          # 1–2s
#    · 提交前（大部分任务）⇒ 门禁档：
#         python tools/run_checks.py --gate-only                          # ≈6s，107 门禁
#    · 收尾/交付前（§〇·二 固定动作）⇒ 默认档：
#         python tools/run_checks.py                                      # ≈7s（不含收尾档）
#    · 全量收尾（改了 tools/、checkers.json、公共 system、或要出交付报告）：
#         python tools/run_checks.py --closeout                           # 159 器含收尾档
#    · 真机探针/资产类（1～3 分钟级）只在明确需要时：
#         python tools/run_checks.py --slow
#
#    🔴 口径：`tier=closeout`／`tier=slow` 的条目**默认不跑**（元判据/真机探针/资产/环境探测）；
#       ⛔ 但「用降频代替修器」不允许（35ss）——慢器仍要修，档位只解决「何时必须知道」。
#    🔴 比较提速看 serial_sum（逐器耗时求和，抗并行抢机），⛔ 别拿两次墙钟下结论。
python tools/run_checks.py

# ② 记忆编号查重（防撞号）
python tools/check_memory_ids.py

# ③ 检查器自测（确保检查器真能抓错，而非只显示 OK）
python tools/selftest_checkers.py

# ④ 精确 add（逐路径，⛔ 不用 -u/-A）
git add <显式路径...>

# ⑤ 提交前核对暂存区（确认无误带他人文件）
git diff --cached --numstat     # 新增行数异常的文件要查

# ⑥ 共享文件：看清**全部 hunk**（路径隔离 ≠ hunk 隔离，判据 35ik）
git diff -- <共享文件>          # MEMORY/DETAIL/看板/共写 skill：逐 hunk 分辨哪些不是自己的
```


🔴 **2026-10-18 补（判据 `35ms` 附带 · 新增器收尾）：** **新增文件也必须 `git add`** —— 清单 ④ 只说「改了的路径」不够：
新登记进 `tools/checkers.json` 的检查器／阳性对照件若漏 add ⇒ `python tools/check_registry_tracked.py` 报
「登记但 git 未跟踪」（screen，rc=1；⛔ 不拦门禁但属真实缺口）——**新件不进扫描面、检查器形同虚设**。
· 实测：本次新增 `tools/check_wb_io_rollback.py` ＋ `tools/ctrl_wb_io_rollback.py` 后 `UNTRACKED=2`，
补 `git add <这两个显式路径>` ⇒ **UNTRACKED=0**（⛔ 全程未用 `-A/-u`）。
⇒ 收尾顺序补一条：**跑完回归 → `git add` 本任务「新增＋修改」的全部显式路径 → 再 `git diff --cached --numstat` 核对**。
🔴 **2026-10-14 补（判据 `35ik`）：路径隔离 ≠ hunk 隔离** —— `git commit -- <paths>` 只保证**不扫别的文件**，
⛔ **不保证不含别人在同一文件里的 hunk**：共享文件（`MEMORY.md`／`MEMORY_DETAIL.md`／看板／多 agent 共写的 skill）
里并行会话的**在途改动会随你一并入库，且署名落在你身上**。
· **实证**：`git show --numstat 94ce762a -- .workbuddy/memory/MEMORY.md` ⇒ **26 插入／321 删除**，
我那次只为加一行索引，另 321 行删除是并行会话把 `MEMORY.md` 从 337 行**塌缩成 41 行**的在途改动
（该事故已由当事人记成判据 `35ij`）。
⇒ ① 提交共享文件前**必看** `git diff -- <该文件>` 并在**提交信息里披露**携带了什么；
② 携带的是**破坏性**改动（删除／塌缩／改语义）⇒ **停手**：先与写方对账，或走 hunk 级提交
（`git diff -- <path>` 过滤出自己那段 → `git apply --cached`）；③ **自己的判据行尽早提交**——
同一文件里**谁最后提交，谁承担全部在途内容的署名**。
· ⚠️ **该治法本身有陷阱（2026-10-15 补 · 判据 `35kc`）**：`git commit -- <paths>` 会**绕过暂存区**，直接提交这些路径的**工作区**版本 ⇒ 它与 `35ik` 的射程**不可叠加**（躲开了别人的**文件**，却丢掉了自己文件的 **index 粒度**）。需要「既排除别人的文件、又在共享文件内按 hunk 取舍」⇒ 用下方 `35kc` 的两法合一。

🔴 **2026-10-15 补（判据 `35jz`）：`git add <我的路径>` ≠ 只提交我的路径** —— 索引（index）本身是**共享**的：
别的 agent 早已 `git add` 进同一暂存区的条目（往往是**另一个文件**），会**跟着你这条 `add` 一起被提交**。
· **实证**：按铁律只 `git add tools/check_my_text_style.py` 后 `git commit -F`，`git show --name-status` 出现**两条**：
`M tools/check_my_text_style.py` ＋ `D docs/_tmp_stale_test.md`（并行会话删掉的临时件，早已暂存）。
· **与 `35ik` 的区别**：`35ik` 是夹带在**同一文件内**的 hunk（`git diff -- <该文件>` 能看见）；
`35jz` 是夹带在**别的文件**上 —— **只有 `git show --name-status HEAD` 看得见**，看任何单文件 diff 都会漏。
⇒ **提交后固定动作**：`git show --name-status HEAD` **逐件核对**，不是只看 `--stat` 的数字。
· **治法（顺序固定，⛔ 不可省步）**：① `git show --name-status HEAD` 逐件核对 ② `git reset --soft HEAD^`
③ `git reset -q HEAD <他人路径>` 把不属于你的条目退回未暂存 ④ 重新 `git commit -F <文件>`。
🔴 **⛔ 绝不用 `git reset --hard` / `git checkout -- <path>`** —— 那会**抹掉并行会话在途的工作区改动**（不可逆）。
· 附带：`git reset -q HEAD <path>` 之后该文件回到 ` M` 未暂存态，**内容一字未动** ⇒ 对别人无损。

🔴 **2026-10-15 补（判据 `35kc`）：`git commit -- <路径>`（带 pathspec）会「绕过暂存区」** ——
该形态的语义是「**忽略 index，把 `<路径>` 的当前工作区内容当作本次提交**」（≈ `--only` ＋ 工作区快照）。
· **受控复现**（`/tmp/gittest`，base 里 `f.txt=A`；工作区改成 `A` ＋ `MINE`；
  `sha=$(git hash-object -w --stdin <<< 'A')` ＋ `git update-index --cacheinfo 100644,$sha,f.txt`
  ⇒ `git show :f.txt` = `A`，index 正确）：
  · 带 pathspec `git commit -qm x -- f.txt` ⇒ `git show HEAD:f.txt` = **`A` ＋ `MINE`**（**工作区版**！）
  · 不带 pathspec `git commit -qm x` ⇒ index 与 HEAD 相同 ⇒ git **直接拒绝提交**（index 被尊重）
  ⇒ 差异点**就是 pathspec 形式**。
· **本轮实证**：为避开并行会话在 `.workbuddy/memory/` 的在途内容，我用 `git hash-object -w` ＋
  `git update-index --cacheinfo` 把「只含我的段落」版本写进 index（`git diff --cached` 与
  `git show :<path>` 均已确认），却因提交命令带了 pathspec ⇒ **并行会话的 2 节 DETAIL ＋ 1 节日志被一并签入**
  （提交 `f42ccdc5`）。因对方随后在其上提交 `8e902084`，⛔ **未回溯改写历史**（会毁掉对方提交链），
  只沉淀本条 ＋ 在记忆 `35kc` 节留痕。
· **正解（两法合一，顺序固定）**：① 先把 index 弄成**恰好**你想要的
  （`git update-index --cacheinfo` 精确暂存，或 `git reset -q HEAD <他人路径>` 退掉别人的条目）；
  ② `git commit -F <文件>` **⛔ 不带 pathspec**；③ `git show --name-status HEAD` **逐件核对**（`35jz` 的固定动作）。
· ⚠️ **`git diff --cached`／`git status` 都看不见这个坑** —— 它们只看 index／工作区，
  而 pathspec 提交**只看工作区** ⇒ 唯一可靠的复核是**提交后 `git show HEAD:<路径>`**。

🔴 **2026-10-21 补（判据 `35pa`／`35mi`）：新写对照件的「登记规约」—— 全库扫描型门禁必须配「差分式」或「动态全库枚举」**
起因：`ctrl_python_undefined.py` **长期假红**，门禁本身没写错，是**对照跑在一个「缺了半张地图」的沙箱里**：
门禁 `os.walk(GAME)` 全库扫描（先收集全库定义集，再判「引用未定义」），而对照 `FILES` 只镜像 **2** 个文件
⇒ 沙箱里「已定义 store 名」从 4773 塌到 285 ⇒ 冒出 11 个假候选 ⇒ **基线 rc≠0**
⇒ 驱动器在「基线不干净」处提前 `return` ⇒ 对照**从未真正执行**（注入段、md5 断言全都走不到）。
这类失效**完全静默**：门禁是好的，对照是哑的。
· **规约（登记前逐条对）**：新写 `ctrl_*.py` 时，若被测门禁含 `os.walk(` 且会**收集全库定义集**（`collect_defined()` 一类），
  对照**必须**满足下列之一 ——
  ① `FILES` **动态枚举全库**（`_all_rpy()` 一类，⛔ 不写字面量小列表）；
  ② 显式声明 `base_rc=None`（**差分式**。判据 `35mi`：判「基线 → 注入后的 Δ」，基线脏**不算失败**
     ⇒ 定义基数塌陷只让基线变脏、不会让对照误判，是本类风险的天然免疫）。
  二者皆无 ⇒ 视为**风险组合**，⛔ 不得登记进 `checkers.json`。
· **机器化（不靠人记）**：`tools/check_ctrl_mirror_fit.py`（**2026-10-21 由 `screen` 升为 `gate`**，主人 m00337 批）按三因子扫全库 ——
  **0**=无疑似（绿）／**1**=有疑似组合**或镜像面无法解析**（升 gate 后二者**一律判红** ——
  ⛔ 别把「不知道」读成「没问题」，判据 `35pd`）／**2**=**射程自检失败**（ctrl 或 `os.walk` 门禁数塌到下限以下
  ⇒ 本器不可信，判据 `35ny`：⛔ `rc=0` ≠ 射程里还有东西）。
  配套阳性对照 `tools/ctrl_ctrl_mirror_fit.py` **6/6**（基线绿／造错配红并点名／加 `base_rc=None` 转绿／
  改 `_all_rpy()` 转绿／**镜像面无法解析返 1**／射程塌陷返 **2** 而不是假绿）。
· **登记时必做**：`python tools/check_ctrl_mirror_fit.py` 必须 **rc=0**；若得 rc=1，先按上面 ①/② 改**对照**，
  ⛔ 别去提高阈值、也别把它拖进 `legacy` 了事（判据 `35pa`：长期假红会遮蔽后面的多个坑）。
· **升 gate 的依据（2026-10-21）**：实测 **24 对**配对全绿、**UNKNOWN 计 0**（此前估「14 对读不出 FILES」
  属**口径混淆** —— 那是「镜像面无法解析」的 6 个，而它们所属门禁不收集定义集 ⇒ 已判 OK）⇒ 门禁化零误红。

⭐ **钩子会自动做**：暂存区含 `AGENTS.md`/`MEMORY.md` ⇒ 跑注入链校验；
含代码改动却无记忆改动 ⇒ **提示**（不阻断）。

### 5.1 🔴 HEAD 竞态：提交失败两次即停 ＋ 提交前 `git log -1` 复查（2026-10-25）

**为什么单列**：并行会话在**你重建 index 与 `git commit` 之间**推进 HEAD 时，git 会拒绝：

```
fatal: cannot lock ref 'HEAD': is at 99e52344... but expected 727b83b3...
```

**实测代价**（2026-10-25 夕颜批次）：一次提交窗口内并行会话连推 **4 笔**
（`94b1d6ca`→`b1d63676`→`727b83b3`→`99e52344`→`9bd2a83e`），每次 `read-tree` 重建临时 index 后
HEAD 又被推进 ⇒ 连试 **3 次**全失败。反复重算 index 是**纯浪费**：游戏文件已落盘即已生效，
提交只影响版本记录（判据 35sr）。

✅ **约定协议（提交前 · 失败即让路）**

```bash
# ① 提交前复查 HEAD —— 与我建 index 时的 BASE 是否同一笔
git log -1 --format='%H %ci %s'
[ "$(git rev-parse HEAD)" = "$BASE" ] || echo "HEAD 已变 ⇒ 重建 index 再试一次"

# ② 只重试一次：仍失败就停手让路
#    第 2 次失败 ⇒ ⛔ 不再重算 index，改动留工作区 ＋ 写交接
```

- **重试上限＝1 次**（合计 2 次尝试）。第 2 次失败后 ⛔ 不再循环。
- **让路＝写交接**，不是放弃：在 `.workbuddy/handover/latest.md` 写明
  「改动完好留在工作区 ＋ 显式路径清单 ＋ 已重试次数」，下一会话在安静窗口提交。
- **⛔ 不要为了「必须提交成功」反复重算 index** —— HEAD 可能在你一次重算期间变 2–5 次。
- **判据补充**：`git diff HEAD --numstat -- <路径>` 是验证「本批是否已闭环」的最快手段 ——
  输出为空即该路径已与 HEAD 逐字相同（不必看 `git status` 的 `MM`，那可能只是暂存区陈旧）。

✅ **隔离提交（主 index 被并行会话占满时的正解）**

```bash
export GIT_INDEX_FILE=.git/_tmp_<批次>.index
git read-tree $BASE                       # ⛔ 必须指向你复查过的那笔
git add -- <显式路径...>                   # ⛔ 不用 -A/-u/.
git commit -F <msg>                       # ⛔ 不带 pathspec（35kc）
git show --name-status HEAD               # 逐件核对，防 35jz 夹带
```

⚠️ **主 index 可能是「过期快照」**（2026-10-25 实测）：暂存区堆 501 项，其中
`tools/checkers.json` 的暂存版本**比 HEAD 还旧**（删掉了 HEAD 已有的 `check_audio_levels` 条目）。
⇒ ⛔ 绝不能用主 index 直接 `git commit`，否则会把别人退回的旧版本签进历史。

### 5.1.1 🔴 提交后必查：主 index 可能把你的新文件标成「待删除」（2026-10-25 实测）

**这是 §5.1 迁移提交法留下的一枚延时雷，比提交失败更危险** —— 提交本身成功，事后才炸。

**机理**：用 `GIT_INDEX_FILE` 临时索引提交时，**主 index 完全没被更新**。
若主 index 是早于你新文件建立的「过期快照」，它里面**没有**你的新文件 ⇒
相对 HEAD 就成了「**HEAD 有、index 无**」＝ **staged 删除**。

**实测**：`26aa8343` 提交了 3 个新文件后：

```bash
git status --porcelain -- tools/_headcheck_20261025/
# D  tools/_headcheck_20261025/README.md      ← ⚠️ 但其实磁盘上文件好端端在
# D  tools/_headcheck_20261025/measure.py
# D  tools/_headcheck_20261025/measure.json
# ?? tools/_headcheck_20261025/                 ← 同一目录又显示未跟踪
```

磁盘文件在、HEAD 里也在（md5 逐件 SAME），却显示 `D`。
**危害**：并行会话此刻若 `git commit`（用它自己的临时 index 则无害；**用它提交主 index 就会连这 3 个 `D` 一起提交**）⇒
**你的新文件被从 HEAD 删掉**，而对方完全不知情（他看的是自己的路径清单）。

✅ **提交后固定动作（§5.1 的隔离提交后必做）**

```bash
# ① 我的新文件是否被主 index 标成 staged 删除
git diff --cached --name-status -- <我的新路径...>

# ② 若有 D ⇒ 定向撤销（⛔ 不碰他人条目，别用 reset 不带路径）
git reset -q HEAD -- <我的新路径...>

# ③ 复核：index blob 必须与 HEAD blob 相同
git rev-parse HEAD:<路径>  :<路径>        # 两串应一致
```

**判据**：**`D` ≠ 文件没了**。见到 `D` 先 `ls` ＋ `git show HEAD:<路径> | md5sum` 对照磁盘，
⛔ 不要因为「显示删除」就去恢复文件（会覆盖别人刚写的内容）。

**同族**：35jz（夹带在别的文件上，只有 `git show --name-status` 看得见）／
35sn（pathspec 提交绕过 index）／§5.1（主 index 过期快照）。

### 5.2 🔴 共享文件内「只取本批 hunk」的可验证做法（2026-10-25）

共享文件（`checkers.json`／`MEMORY*.md`／看板）里，工作区常同时含**并行会话的在途改动**。
本轮 `checkers.json` 工作区有 **8 条新增 ＋ 3 处改动**，只有 **1 处**属于本批 ⇒ 整文件 add 会卷走他人在途内容。

✅ **做法：按语义单元拼接，再用「结构相等」自证只差这一处**

```python
head = subprocess.run(['git','show','HEAD:tools/checkers.json'], capture_output=True).stdout.decode('utf-8')
H = {e['file']: e for e in json.loads(head)['checkers']}
W = {e['file']: e for e in json.loads(io.open('tools/checkers.json', encoding='utf-8').read())['checkers']}
nh, nw = H['check_bg_visibility.py']['note'], W['check_bg_visibility.py']['note']
assert nw.startswith(nh) and head.count(nh) == 1      # 只允许「尾部追加」形态
new = head.replace(nh, nw, 1)
json.loads(new)                                        # ① 语法自检
assert new.count(nw) == 1                              # ② 目标串唯一
# ③ 结构自证：除目标键外，其余所有条目与 HEAD 逐字相同
Hf = {e['file']: e for e in json.loads(new)['checkers']}
assert [k for k in Hf if Hf[k] != H.get(k)] == ['check_bg_visibility.py']
```

然后 `git hash-object -w` ＋ `git update-index --cacheinfo` 把这个 blob 放进**临时 index**，
`git diff --cached --numstat` 复核（本轮应得 `1+/1-`，而不是整文件的 `99+/3-`）。

⭐ **核心判据**：**「只取我这一段」必须能被机器证明** ——
「我看了 diff、觉得只有我的」不够；要给出 `除目标键外全部相等` 的断言。
⛔ 不要用 `git apply --cached` 拆 hunk 当唯一手段：diff 里对方行与你行常在同一 hunk，
拆不准就会漏/多（本轮改走「按语义单元重建」更快也更可验）。

🔴🔴 **`git update-index --cacheinfo` 之后 ⛔ 不要再用 `git commit -- <path>` 收口**（2026-10-29 实测踩到）：
`git commit <pathspec>` 的语义是「**用工作区该路径的内容**提交」，会**直接绕过索引** ⇒
你刚用 `--cacheinfo` 精心挑好的过滤版 blob 被工作区版（含对方在途改动）顶掉，
等于白挑一场。✅ 正解：**`git commit -F <msg文件>`（不带任何路径参数）**，
靠「索引里只有我要的」来界定提交面 —— 提交前先 `git diff --cached --name-only` 确认索引**只有**本批文件。

**对方新增是「整块新条目」时的等做法**（同上 2026-10-29）：若对方在数组尾部**新增了一整个对象**
（如 `checkers.json` 末尾新增 `check_punct_coverage.py` 条目），可**整块剥掉**再提交，判据等价于上面的「结构相等」：
① 剥完 `assert "<对方标识>" not in new`（如 `assert "check_punct_coverage" not in out`）；
② `json.loads(new)` 语法自检；③ `git diff --cached --numstat` 读数应只等于**我方**改动行数。
提交后 `git status` 该文件仍应为 ` M`＝对方的条目**仍在工作区、未被劫走**（这是收尾必须核对的一条）。

---

## 六、⚠️ 已知的「并行冲突」实录（供后人对照）

| 日期 | 现象 | 处置 |
| --- | --- | --- |
| 2026-10-10 | 用 `git update-index --cacheinfo` 测钩子 ⇒ **工作区被覆盖**，且并行会话提交了坏版本 | 由另一会话修复，三方 md5 恢复 |
| 2026-10-10 | 记忆编号撞 3 次（`35ad`/`35ay`/`35ba`） | 改号 + 建 `check_memory_ids.py` 自动化 |
| 2026-10-07 | 看板章节号 `§三百二十` 被并行会话占用 | 改为 `§三百二十二` |
| 2026-10-07 | 圣经行数漂移 12979→12980，**是并行会话所为** | ⛔ **不代改**，先分清再动手 |
| 2026-10-08 | 探针 copytree 抓到并行会话的中间态 ⇒ 报「工程起不来」 | 用 md5/mtime 证伪，订正结论 |
| 2026-10-10 | 我的批量脚本沿用工作区行尾（已偏离 HEAD）⇒ 3 文件行尾变 CRLF | 以 HEAD 基准恢复 |
| 2026-10-14 | 我的路径级提交 `94ce762a` 把并行会话在 `MEMORY.md` 的**塌缩**（337→41 行、191 条索引消失）一并入库，署名落我 | 当事人记为 `35ij` 并恢复；新增判据 `35ik`（提交前逐 hunk 核对＋披露） |
| 2026-10-15 | 只 `git add` 我改的**一个** `.py`，提交却含**两个**文件（别人的 `D docs/_tmp_stale_test.md` 早已在同一索引） | 第一次提交 `4b34fec2` 软退 ＋ `git reset -q HEAD <他人路径>`，重提 `bb23c751`（1 file）⇒ 新增判据 `35jz`；⛔ 全程未用 `--hard` |
| 2026-10-15 | 精确暂存（`update-index --cacheinfo`）后，提交命令带了 pathspec ⇒ **绕过 index**，把并行会话在途的 2 节 DETAIL ＋ 1 节日志一并签入（`f42ccdc5`） | 因对方已在其上提交 `8e902084`，⛔ 不改写历史；沉淀判据 `35kc`，此后改为「精确 index ＋ **不带 pathspec** ＋ 提交后 `git show HEAD:<路径>` 复核」 |

---

## 七、🔴 文件级「改动声明」与高频碰撞区（2026-10-13 补）

> 前面六节解决的是**事后**问题（怎么判断被谁改了、怎么防撞号）。
> 本节补**事前**的那一半：**让"我正在改什么"变得可见**，以及**哪些文件是必争之地**。

### 7.1 为什么需要（2026-10-13 三个实证）

| 案例 | 现象 | 根因 |
| --- | --- | --- |
| 登记表被写坏 | 本会话登记新门禁时按「顶层即 list」写回 `checkers.json` ⇒ 顶层变 list、**四个元字段全丢** | 该文件是**高频共享**且**结构非直觉**（顶层是 dict，条目在 `checkers` 键下） |
| 游戏文件二次改动 | 本会话 06:16 改 `notebook.rpy:991`，06:21 被并行会话再改该文件 ⇒ 靠**事后复验**才保住改动 | 改共享 `.rpy` 时不知道对方也在改 |
| 门禁读到半成品 | `run_checks` 期间 `check_my_text_style.py` 被并行会话改写（维度 10→11）⇒ 读到一半的脚本 ⇒ 假红 | 对方的"正在改"对自己**不可见** |

### 7.2 轻量「改动声明」（开工写 / 收工删）

在 `.workbuddy/locks/<会话标识>.md` 写一份声明，**开工建、收工删**：

```markdown
# 会话 <标识> · 正在改动
- 开始：2026-10-13 03:40
- 范围：tools/checkers.json ｜ tools/check_modal_screen_return.py ｜ YYZA/game/systems/notebook.rpy
- 预计：短（<10 分钟）
```

⛔ 它**不是锁**（不阻塞任何人，也不应被代码依赖），只是一句"我在这里"的**可见性**。

**配套工具 `tools/who_edits.py`**（开工前扫一眼）：

```bash
python tools/who_edits.py                     # 列出当前所有改动声明
python tools/who_edits.py tools/checkers.json # 我要改这个 ⇒ 有没有人正在动
```

- 退出码：**0**=无冲突 ／ **1**=**有冲突**（指名是哪个会话）／ **2**=机制未启用或**未解析到声明**
- 🔴 **rc=2 是防假绿**：目录在却解析不出声明时，明确说"未解析到"⇒ ⛔ **绝不假报"没人占用"**
  （否则比没有这个工具更危险——会让人放心地去撞车）。
- 支持**目录级**判断：声明 `script/manor.rpy`、你问 `script/` ⇒ 判冲突。
- ⛔ 它是**手动调用的辅助工具**，不是检查器 ⇒ **不登记** `checkers.json`（不参与 `run_checks` 回归）。
⭐ 用法＝**开工前扫一眼 `ls .workbuddy/locks/`**，与第二节的 mtime 判据互补：
mtime 告诉你"对方刚动过"，声明告诉你"对方打算动什么"。

### 7.3 高频碰撞区清单（改这些前必做）

| 文件／区域 | 为什么危险 | 改前必做 |
| --- | --- | --- |
| `tools/checkers.json` | 顶层是 **dict**（`_README`/`_why`/`_fields`/`_rules`/`checkers`），条目在 `checkers` 键下；⛔ 不是 list | 先 `json.load` **确认顶层类型**；写回**保原顶层结构**；改后必跑 `selftest_checkers.py` |
| `.workbuddy/memory/MEMORY.md` / `MEMORY_DETAIL.md` | 会被他人**瘦身/重写**（实测 22195→13290 字符、格式被改） | 有体积护栏（26000）；改后跑 `check_lessons_compliance.py` ＋ `gen_memory_index.py` |
| `docs/00_看板与总览/开发进度.md` | 章节号会被占用 | 一律用 `_append_doc_section.py --auto-number` 避让 |
| 剧本 `YYZA/game/script/*.rpy` | 文案被多方改（manor / d1_branch_arrive / notebook…） | 1:1 行替换保零位移；**改后隔一段时间复验**是否被覆盖 |
| `tools/check_*.py`（门禁本体） | 会被他人加维度/改判据 ⇒ 跑回归时可能读到半成品 | 单独跑该门禁确认；批量红先证「是不是它在被改」 |

### 7.4 改共享文件后的自检（⛔ 不只跑 `run_checks`）

```
1. python tools/selftest_checkers.py     ← 本轮靠它才发现 checkers.json 结构损坏
2. python tools/check_lessons_compliance.py
3. python tools/run_checks.py --gate-only
4. 隔 5–10 分钟复验：grep / md5 确认自己的改动还在（⛔ 别以为改完就一劳永逸）
```

### 7.5 🔴 大改动**必须**挂占用声明（2026-10-29 补 · 主人指示）

> §7.2 的机制 2026-10-13 就建好了，但 **16 天一次都没被用过**——
> `locks/` 里只有 `README.md` 与 `_TEMPLATE.md`，`who_edits.py` 恒 `rc=2`（未解析到声明）。
>
> **实证代价**（2026-10-29）：`d1b_ch3.rpy` **1292 增 / 1284 删**未提交、挂 **128 分钟**；
> 我一轮内在 3 个不同环节想动它都被挡回，而 `.workbuddy/locks/` 里**没有任何声明**
> 说明是谁在改 ⇒ 只能靠 `git status` 逐个猜 mtime。

#### 什么时候**必须**挂（双阈值，同时满足）

| 条件 | 阈值 | 理由 |
| --- | --- | --- |
| 未提交改动量（增+删） | **≥ 300 行** | 小改（<300）不报，避免日常噪声 |
| mtime 距今 | **≥ 60 分钟** | 刚写的不报；挂一小时说明是个**持续性**任务 |

⛔ 两条**同时**满足才要求声明。单独满足任一条不报。

#### 机检

```bash
python tools/check_inflight_declaration.py          # rc=1 ⇒ 有点名的未声明文件
python tools/check_inflight_declaration.py --min-lines 300 --min-minutes 60
```

退出码：**0** 全已声明／无候选 ｜ **1** 有未声明的大改动（点名「哪个文件、多少行、多久」）
｜ **2** 机制未启用（缺 `locks/` 或 `who_edits.py`，⛔ 不冒充通过）｜ **3** 不在 git 仓库。

#### 🔴 读 `who_edits.py` 退出码的坑（本轮实证）

`who_edits.py <文件>` 的语义**不是**「0=成功」：

| rc | 含义 |
| ---: | --- |
| **0** | **无冲突** ⇒ 没人声明占这个文件 |
| **1** | **有冲突** ⇒ 已被别人声明占着 |
| **2** | 机制未启用／未解析到声明 |

⚠️ 我第一版机检器按「0=已声明」写，把 rc=1（已声明）读成了「未声明」——
**两个语义正好相反**，且只有在挂真声明做对照时才会暴露。
⇒ **凡调用 `who_edits.py` 的脚本，必须按上表读，并在做对照时覆盖「已声明」与「未声明」两态。**

#### 与 7.4 的分工

- **7.4** 管「我改完了，怎么确认没被覆盖」（事后）
- **7.5** 管「我还在改，怎么让别人知道」（事中）

⭐ **一句话**：机制存在 ≠ 机制在用。**没被用过 16 天的机制，等于没有机制。**

#### 7.6 🔴 开工前先验「这项是不是已经被别的会话做掉了」（2026-10-29 补）

> **实证代价**：主人把三条建议原样贴回（＝全部授权），我准备「给 `cg_gate` 出新锁具特写」＋
> 「扩看板中文编号上限」两项——动手前 grep 现状才发现 **两项都已被并行会话做完**：
> `YYZA/game/images/cg/cg_gate_lock_closeup.jpg`（11:39 落盘）＋`YYZA/game/images_cg.rpy:530` 声明＋
> `amb_gate_lock` 的 `closeup` 接线＋`YYZA/game/data/scene_semantics.rpy` 登记；
> 以及 `tools/_append_doc_section.py` 的 `int_to_cn`／`cn_to_int` 已由 1–999 扩到 **1–9999**（补千位分支）。
> 若没先看一眼，会白烧一整套生图＋工具回归，还会和别人的改动挤在同一个文件上。

**三步，都在动手前做**：

1. `grep` 目标产物的**唯一名字**（资产名／函数名／判据号）——它已出现在别人的新文件或新行里 ⇒ 已被做掉。
2. `git log --oneline -S "<名字>" --max-count=5`——看是否已有提交在动它。
3. 已做掉 ⇒ **⛔ 不复刻、⛔ 不顺手改进**；改为**核验它的质量**，并在报告里点名「已由并行会话完成 ＋ 我核过什么」。

⚠️ 与 §5.1「提交前 `git log -1` 复查」分工：那条管**提交时**的 HEAD 竞态，本条射程是**开工时**的重复做功。

---

## 八、🔴 跨会话改鸦 DLC 的归属与提交（2026-10-16 补）

> 鸦 DLC（原作《鸦》麻耶雄嵩）＝本仓库**第二个长期并行的开发对象**。
> 本节只补「**鸦侧特有的**」协作判例；**第一～七节照旧适用**，⛔ 本节不取代它们。

### 8.1 鸦侧文件树（改前先认清归属）

| 类别 | 路径／判据 | 备注 |
| --- | --- | --- |
| 剧本 | `YYZA/game/script/nohu_ch00-01.rpy` … `nohu_ch26.rpy`（28 个）＋`nohu_ending_main.rpy`／`nohu_side.rpy` | 章段按章单文件，⛔ 不并入主线章段文件 |
| 数据 | `YYZA/game/data/nohu_{cast,chapters,clues,events,places,side,sites}.rpy`（7 个） | 线索袋 `nohu_clues`（N##／NC##） |
| 屏 | `YYZA/game/screens/nohu_{ending,map,scene,side}_screen.rpy`（4 个） | 三探索屏 zorder 240/235，均 modal |
| 系统 | `YYZA/game/systems/nohu_explore.rpy`（1 个） | flag 读写 `nohu_flag`／`nohu_set_flag`（:87-90） |
| 门禁 | `tools/check_nohu_dlc.py` 的 `DLC_FILES` | **新增鸦 `.rpy` 必须登记**，否则 ⑤ 四不／⑧ 引号配对扫不到 |
| 入口接线 | `script/d4_branch_snow.rpy`（`ENTRY_REL`／`ENTRY_LABEL`／`ENTRY_TARGET`，`tools/check_nohu_dlc.py:157-159`） | ⛔ **只此一处**允许 DLC 触碰主线文件 |
| 真相／卡库 | `脚本/真相圣经/鸦_真相圣经_开发版.md`／`鸦_伪解答库.md` | ⛔ 不并入主线圣经（射程＝「每一稿之内」，两稿现象层约束互相污染） |
| 设计文档 | `docs/02_系统设计/鸦DLC_*`（施工图／排期表／村侧精读／探索玩法／接线清单）＋分章草稿子目录 | 美术包在 `docs/06_美术需求/鸦DLC_*` |

⭐ **鸦侧独立袋**（判「会不会影响主线」先看这里）：
线索＝`store.nohu_clues`（⛔ 不经 `add_clue`、⛔ 不写 `store.collected`）；
flag＝`store.nohu_flags`；探索态＝`nohu_chapter`／`nohu_side_at`。
⇒ 与主线 `store.collected`／`has()` **零共享**；反过来，主线函数读鸦袋恒为空（P4 待审项）。

### 8.2 鸦侧提交：显式路径 add ＋ **提交后**复核（判据 35jz 第 4 次命中形态）

**实证（2026-10-16 P1）**：只 `git add` 我改的 2 个路径（`.workbuddy/memory/MEMORY.md`／`MEMORY_DETAIL.md`），
`git show --name-status` 却显示 **8 个文件**——并行会话**已暂存**的 `.dsh/skills/game-bug-hunt/SKILL.md`／
`.gitattributes`／`YYZA/game/script/graduation_intro.rpy`／`YYZA/game/systems/triple_verify.rpy`／
`tools/check_zero_denominator.py`／`tools/checkers.json` 被一并带走。

**治法**（⛔ 绝不用 `--hard`/`checkout --`）：
```
git reset --soft HEAD^                       ← 撤销提交、保留改动
git reset -q HEAD <他人路径…>                 ← 把别人的条目撤出暂存区
git add <我的路径…> && git commit -F -        ← 重提
git show --name-status HEAD                  ← 复核只剩我的文件
```
⚠️ **提交前 `git diff --cached --name-only` 只是快照**：并行会话可能在我 `commit` 的那一瞬间再 `add`
⇒ **提交后 `git show --name-status HEAD` 才是唯一可靠的一步**。

### 8.3 归属判例：我方内容被并行会话提交带走 ⇒ ⛔ 不追讨、不复刻

既定判例（35ik 同族）：ch25 日志节、35jy／35jz 两节、P1 的生成器接线等曾被并行会话一并提交。
**判定式**＝`git log --all -S '<我的内容特征串>'` ⇒ **内容已在 HEAD 即算已交付**
⇒ ⛔ 不重复提交、⛔ 不改写历史（对方已在其上提交时尤甚）。

### 8.4 鸦侧撞号区（三个号段各有各的避让法）

| 号段 | 坑 | 避让 |
| --- | --- | --- |
| 看板章节号 | `--auto-number` 会**顺延**：P1 草稿写「五百七十七」实落「**五百八十三**」（并行会话已占位） | **正文号以追加工具回显为准**，⛔ 别照草稿报号 |
| 记忆编号 `35xx` | 并行会话活跃期**一天可落 4 节**（35kx／35ko／35kp／35kq） | ⛔ 用编号判重 ⇒ 用**内容特征**判重 |
| 解答卡 ID | 鸦用独立 case 域 `C1`（`C1-A1`…） | ⛔ 不复用主线 `U` 域、⛔ 不混 N##／NC## 两袋 |

---

## 九、⭐ 一句话总结

> **在共享仓库里，「我以为只影响自己」的每一次操作，都可能影响他人。**
> ⇒ 四个动作最贵：**精确 add**、**写前 md5 守卫**、**发现范围外问题只报告不动手**、
> **开工前声明"我要改什么"**（第七节）。

---

*本文档由 2026-10-10 基建体检建立（第四轮）。
⚠️ 新增协作约定时，**请同步更新本文档**（⛔ 别只写进日志）。*
