## 14. 收尾四道「静默失败」防线（《鸦》DLC 第十五章实证 2026-10-15）

四件事都会**安静地**给出「看起来没问题」的假象，各配一条硬判据：

1. **UTF-8 坏字（U+FFFD）**：写长段中文时偶发一个字坏掉，正文照样能 lint 过、门禁也绿，但玩家面出现「□」。
   ⇒ 判据：**每写完/每修完 `.rpy` 与中文 `.md`，扫一次 U+FFFD 计数**。PowerShell 一行：
   `[regex]::Matches([IO.File]::ReadAllText($p),[char]0xFFFD).Count`（Python：`text.count("\ufffd")`）。
   ⚠️ 同一次出现两次（第十四章、第十五章各一次）⇒ 这是本 skill 的固定动作，不是偶发。
   ⚠️ **⛔ 别把 U+FFFD 本体写进文档**：追述「当时有个坏字」也要用**占位符**（`` `〔坏字〕` ``），
   本轮一次记账里看板与 `MEMORY_DETAIL.md` 各中一次（**连写这条判据时又中一次**）⇒
   写完**按字节数复核**：`io.open(p,"rb").read().count(b"\xef\xbf\xbd") == 0`（Python 计数，⛔ 不用 PS 的 `Get-Content`）。
   🔴 **机械规则（2026-10-18 二次踩坑后升级）**：凡用 apply 脚本经 `wb_io.write_checked` 写过 `MEMORY_DETAIL.md`／看板，**该脚本末尾必须紧跟** `python tools/gen_memory_index.py`／`gen_kanban_index.py`（或 `check_gen_drift.py --fix`）—— ⛔ 别指望收尾时想起来：本条已因此红过 **2 次**（35mz 批、artreg 批），两次红灯都落在收尾回归的 `check_gen_drift.py` 上。
   ⚠️ **门禁里最像「我改坏了」的四类红灯，先看它是不是记忆索引漂移**：`check_gen_drift`（生成物未随源重跑，
   典型：往 `MEMORY_DETAIL.md` 加节后 AUTO-INDEX 节数还是旧的）／`_verify_progress_doc`（圣经或看板行数基线）／
   `check_kanban_index`（索引过期）／`check_memory_ids`（编号查重）。治法＝**跑对应 `--fix`／`--write` 重跑生成器**，
   ⛔ 别去改源来迁就产物，也别判成回归。判据：**源是我方改的、红线在生成物上** ⇒ 重跑生成器；两边都红才对源代码下手。
2. **判据④换措辞时会掉进同根词**：把「也就是说」改成「本就是」**照样判红**（`COLLOQ` 正则含「就是」，「本就是」含它）。
   ⇒ 判据：**改判据④时换全新词族**（「换句话说」／「这么说」类），⛔ 别用原词的加字/减字变体；改完必须复跑该检查器。
3. **图位只登记真正用过的**：照章节「建议画面清单」批量往 `images.rpy` 塞名字，会留下一堆脚本里从没 `scene`／`show` 过的登记项（图位表虚胖、后续审计噪声）。
   ⇒ 判据：**先写完脚本 → grep 出本章实际引用的图名 → 只登记这些**；已登记但本章没用到的（如 `cg_nohu_doll_candle`）⛔ 不计入本批新增。
4. **`renpy lint` 必须看到自己落盘的 report 行**：PowerShell 里 `Start-Process -RedirectStandardOutput` 跑 lint 会**报 `NO_PROXY` 字典键冲突、rc 为空、输出文件 0 字节**——即「命令跑了但什么都没产出」。
   ⇒ 判据：**只用 `& renpy.exe "<项目目录>" lint` 直接管道**（判 PASS 必须看到 `lint report, generated at:` 那一行）；输出文件 0 字节 = 没跑成，⛔ 不算通过。

**附一条并行协作判据**：全量回归的**红灯归属必须当场复跑**再判断——第十四章那次读到的 `FAIL 1＋REVIEW 1`（`tools/ctrl_eol_corruption.py:40`、`tools/check_vfx_wiring.py`）到第十五章时已被并行会话修掉，全量变为 `PASS 94／REVIEW 5／FAIL 0`。⇒ **隔夜的门禁读数不可信**，⛔ 别拿上一批的失败清单当本批缺陷清单；未跟踪（`git status` 呈 `??`）的并行会话产物按 35fv/35ik ⛔ 不动、不代提交。

**⭐ 第 6 道防线（**插入块级语句**的时序耦合 · 2026-10-20 双 bug 实证）：插 `scene`／`pause`／`unlock` 前，必须先看插入点**前后 3–5 行的 scene/vfx/movie 相对关系**，不能只看「插入点这一行语义对不对」。**

同一批接线里连踩两次，都是「插入点语义完全正确、时序却错」：

- **bug①（vfx 被清层）**：`d5_makkato.rpy` 原为
  `scene bg_lake` → `$ vfx_fog_on(alpha=0.18)`。
  为插一张 CG，在两者**中间**加了 `scene cg_xxx` / `unlock` / `pause` / `scene bg_lake`（归还）——
  于是**原来的 `vfx_fog_on` 紧邻了下一个 `scene`** ⇒ 雾被清层、**从未显示**（玩家看不到任何异常，lint 也全绿）。
  ✅ 抓出来的器：`tools/check_vfx_wiring.py` 报 `REAL d5_makkato.rpy: on@510 on→scene`（汇总 `REAL=1`）。
  ✅ 修法：**把 vfx 挂点后移**到 CG 归还背景之后（挂点仍唯一、语义不变），复跑 `REAL=0`。
- **bug②（平白多一次换景）**：`d7_church.rpy` 某处原文**本无 `scene`**（背景延续上一段 `bg_chapel_day`），
  我插入时凭「这里应该有教堂图」加了 `scene bg_chapel_candle_3d` ⇒ 演出节奏被打断一次。
  ✅ 判据：**插入前先 grep 该 label 内上一个 `scene`**；本处无 scene ⇒ 插完必须**还原成同一张背景**，⛔ 不得引入新图。

**固定动作（插块级语句的三步自检，⛔ 别靠记性）**：
1. **看前 5 行 / 后 5 行**有没有 `scene` / `vfx_*_on|off` / `movie_cutscene` / `pause`；把相对顺序画出来再动手。
2. 插入后**必跑** `python tools/check_vfx_wiring.py`（本仓少有的能抓「顺序耦合」的器），确认 `REAL=0`。
3. 若原文该位置**本来没有 scene**，插入后必须用 `scene <同一张原背景>` 归还，⛔ 顺手换成另一张图。

⚠️ 这类 bug 的可怕之处：**lint 全绿、`check_image_defined` 零候选、图确实能显示**——只有 `check_vfx_wiring` 与「人眼按时序读一遍」抓得到。
⇒ 凡是「在已有演出段中间插东西」（插 CG／插 pause／插音效），都按本节走一遍。

**⭐ 第 5 道「静默失败」防线（村侧子地图 v2 内核实证 2026-10-15）：改 `data/` 里的表结构时，屏面/函数可能零改动却已行为改变。**本例把 `NOHU_SIDE_NODES` 每节点的 `clue` 键删掉、发放口径移到新表 `NOHU_SIDE_CHAPTERS`——
`YYZA/game/screens/nohu_side_screen.rpy` **一行没动**却是正确的（其 `look` 判定 `not nohu_side_clue_taken_here()`
由函数内部消化）。⇒ 判据：**「数据表迁位」类改动，验收读数是函数输出，不是 diff 行数**；
✅ 改完必须回答一句「屏面/调用方为什么不需要跟着改」，答不出就还有暗耦合没找出来。
（附带一条同源判据：删旧键必须**同批**把对应关系迁进新表——否则「两处各写一遍」早晚漂移成改一处漏一处。）

**⭐ 第 6 道「静默失败」防线（RenPy 引擎逆向批实证 2026-10-25）：`.gitignore` 的**文件名前缀**规则会吃掉《文件存放规范》白名单里的类型词 ⇒ 新建文件后立刻 `git status --porcelain -uall -- <路径>` 实证，⛔ 别只看落盘成功。**
- `.gitignore:99` `分析报告_*.md` **没有前导 `/`** ⇒ 对任意目录生效，正好撞上规范白名单里的「分析报告」一项：我按规范起名的 `分析报告_RenPy引擎能力逆向_20261025.md` 在 `git status` 里**连 `??` 都不出现**（安静不入库），改名 `说明_…` 后 `check-ignore` rc=1 才可入 git。
- `.gitignore:74` `YYZA/game/**/*_probe.rpy` 同理 ⇒ **探针建得出来但进不了库**；`_voice_probe.rpy` 在 status 里显示 ` M` **只因它早于该规则、已被 tracked** ⇒ **「能改」≠「能建」**，⛔ 拿「某某探针已在库里」推断新探针也会入库。
- 判据：`git status -uall -- <路径>` **空输出＝被忽略**；`git check-ignore -v` 的唯一用途＝问「命中的是哪一行规则」（同族 **35hv**／**35ox**：`-v` 的 rc 只表示有模式在文本上命中，否定规则也算命中，⛔ 不能当「被忽略」判据）。被忽略而必须入库 ⇒ **换白名单里的另一个类型词**（说明／报告／清单），⛔ 擅自改 `.gitignore` 前先问主人。
- 探针／脚本被忽略时：**判定读数必须原样抄进交付文档正文**——它们是本地态，跨会话／跨机不复现，只写「见探针输出」等于没取证。

- **第 7 道 · 阳性对照的注入泄漏**（2026-10-25 事故，判据 35uq）：`ctrl_*.py` 往**真实仓库文件**注入违规再还原时，⛔ 只靠 `try/finally` —— `tools/run_checks.py:87` 用 `subprocess.run(..., timeout=TIMEOUT)`，超时就把子进程 kill，`finally` 根本来不及跑，注入**永久留在剧本里**；更毒的是下次跑对照在**已被污染的新基线**上再注入 ⇒ 永不自愈（实证：9 文件 22 条红灯全被误读成「剧本缺收束件」）。⇒ 铁律：**改真实文件前先把原字节副本＋md5 落盘成 journal，自愈放在下一次运行的开头**（SIGKILL 拦不住），还原后逐文件 md5 比对。诊断口令：红灯先问「基线干净吗」——mtime 聚类＋`git diff --ignore-cr-at-eol` 归零＋备份字节比对。
- **第 8 道 · 门禁的「扫描面」会静默空转，且与阳性对照互相掩护**（2026-10-25 事故，判据 35ur）：从**被测文档自己的表**里反解扫描面（`check_branches_reread.py` 正则解析 §6.2 的 markdown 表格）时，表一加列 ⇒ 正则 0 命中 ⇒ `POINTS` 为空 ⇒ 打印「0 个分支点 ✅」**退出码 0**；而对侧的 `ctrl_*.py` 的 `EXPECT` 还写着旧文案 ⇒ 永不命中 ⇒ 报 `2/2 不符`。两者一绿一红，看起来「门禁没问题、对照写错了」，实际是**同一个根因的两张脸**。⇒ 铁律：**①任何从外部文档/表派生扫描面的检查器必须有下限断言**（`count >= N`，或「源存在但解析 0 条 ⇒ FAIL」），⛔ 禁止「0 命中 ⇒ ✅」；②阳性对照要断言**两件事**：扫描面非空 ＋ 注入命中，只断言最终文案的对照会在门禁空转时掩护它。诊断口令：**同一功能「门禁全绿＋对照全红」⇒ 先怀疑扫描面派生失败**，不是先怀疑对照。
- **第 9 道 · 并行期「基线脏」必须有三态，⛔ 不是硬红也不是白名单**（2026-10-26 主人点名第 ② 项，判据 35vd／35ve）：读真实仓库算基线的对照（`ctrl_doc_vs_impl.py` 这类）在多会话并行时天天红 ⇒ **红久了就训练所有人忽略它，比不跑更坏**。⇒ 做法两层：①对照件侧 `run_control(…, skip_on_dirty_base=True)` —— 基线脏时**不 return 1**，置 `base_dirty` 继续跑注入，注入仍全中 ⇒ `return 2`（任一未中仍 `return 1`，⛔ rc=2 洗不白）；②调用侧（元门禁 ⑤）加 `is_skipped_dirty(rc, out) = rc==2 and "SKIPPED" in out` ⇒ 记 `skipped_dirty`／🟡 不计 FAIL／**不重试**。**宽容态必须自带识别器自证**（正例 `(2,"…SKIPPED…") is True` ＋ 三反例 `(1,…)`／`(2,"对照成立")`／`(0,"SKIPPED")` 全 False），否则某次重构后会悄悄变成「一律放过」。改造两侧时**先写三路径单测**（脏＋抓得到／脏＋抓不到／脏＋未开开关）再跑全量——全量一次 30s，不然调三次就一小时。
- **第 8 道 · 重跑生成器本身就是破坏操作**（2026-10-27，判据 35wh）：`tools/gen_*.py` 的模板与产物一旦不同源，「重跑一次」就会把人手补的行吞掉或直接 `KeyError`（实例：`gen_unit_2d_matrices.py` 模板写 `c['unit']` 而 `'unit'` 是 tuple 首位 ⇒ 重跑必崩；`default revealed_units = []` 只在产物尾部手写 ⇒ 重跑即从武器库少一行揭示位）。⇒ 铁律：① **产物里手写的行必须搬进模板**，再重跑并比 `md5`（零漂移才算修好）；② 每个生成器都要登记 `tools/generators.json`（`check_gen_drift` 逐条「重跑→比字节」；本批 22→30 条），⛔ 没登记的生成器＝门禁看不见的定时炸弹；③ 顺手修「模板/产物不同源」时，报错信息（`KeyError: 'unit'`）比读模板更快定位，⛔ 别先怀疑数据。

- **第 10 道 · 临时脚本/输出⛔ 别用 bash 重定向写进 cwd——会在仓库根生成「字面名目录」**（2026-11-13 清根目录卫生债实证）：多会话图省事用 bash 重定向落临时件，结果在**仓库根**（cwd）堆出 `289 个 .t_*.txt` ＋ `13 个 .git_commit_msg_*.txt`，还生出 **3 个「字面名目录」**：`$TEMP/`（bash 单引号 `>'$TEMP'/…` 未展开变量 ⇒ 真建了个叫 `$TEMP` 的目录）、`$BOX_AGENT_SCRATCH_DIR/`（同理）、`%s`（某脚本 `%`-格式化拼路径，`%s` 没被替换就当文件名写了）。`tools/` 源码里 grep 不到任何固定写这些字面名的脚本 ⇒ **不是固定脚本 bug，是即席命令写错引号/格式化**。⇒ 铁律：
  - **临时脚本正文用 `write_file` / scratch 区，⛔ 别 `cat > '脚本.py' <<EOF`、⛔ 别 `>'$VAR'/x.py` 重定向**（PowerShell 还不支持 heredoc，见 §13·3；引号包住的 `$VAR` 不会展开）。
  - **拼路径用 `.format()`／f-string，⛔ 别手写 `"...%s..." % ...` 后又忘了替换** ⇒ 否则 `%s` 落地成文件/目录名。
  - **清这类件先干跑清点**：`git status -uall` 看未跟踪临时件、`archive_baks.py`（默认干跑）看超龄 `.bak`；确认「零 git 跟踪」再动手（`git ls-files <目标> | wc -l` 应为 0）。
  - ⛔ **被运行时 `CHAT_REFERENCE_PROTECTED` 保护（被本/历史会话引用过）的一次性件，⛔ 不换手段绕删**——那是对的防误删；`$BOX_AGENT_SCRATCH_DIR/` 本就是**运行时保留区**，交给会话自动清理，别手删。只清「可动的」：超龄 `.bak`（`archive_baks.py --apply`，**移动非删除**）＋ 独立无引用的字面名产物（如 `%s`）。
  - 归档后必跑 `python tools/check_archive_expiry.py`——确认归档区没堆成第二个 `.trash`（阈值 14 天，射程含 `_archive_bak_*`／`_archive_products_*`）。

**⭐ 第 11 道「静默失败」防线（persistent 合并批实证 2026-11-14）：动 persistent 层后，⛔ 只跑 lint 不算验完——Ren'Py 官方明说不保证旧存档兼容，旧档实测是每次必做项，不是可选步骤。**
- **为什么 lint 过了还不够**：Ren'Py 存档是 pickle 快照＋persistent 是独立 pickle 文件；`init python` 里加了新字段/改了类型/注册了新合并函数，lint 完全看不见（它只查语法与 screen 引用）。改完存档层不测旧档 ⇒ 玩家面「旧档读进来字段为 None／旧值覆盖新值／集合丢记录」——lint 全绿但游戏已坏。
- **实测什么**：① 启动不崩（`renpy.exe . quit` 看 `traceback.txt` 不存在）；② 旧档能读（用真实 `saves/` 下 `.save` 文件或 `renpy.load_persistent` 触发合并路径）；③ 合并语义正确（新旧值按预期规则合成，非简单覆盖）。
- **零污染做法**：⛔ **不要启动 Ren'Py 跑真机探针**——退出时必写 persistent（本仓已两次污染教训）。用干净子进程 `exec` SDK 的 `renpy/persistent.py` 的 `register_persistent`/`merge`/`default_merge`/`registry`/`safe_deepcopy`/`backup` 这几段真源码，手工构造 `FakeP`（有 `_changed` 字典）跑两方向（new较新/old较新）合并断言。
- **对照组不可省**：必验证一个「未注册字段」走 `default_merge`（取更晚）确实丢记录，证明改动是有效的（否则全是恒真断言）。
- **改前防污染**：动 persistent 层前必 `md5sum YYZA/game/saves/persistent`＋`cp -p` 备份到 `$TEMP`；改完实测前后 md5 比对确认未污染真实存档。
- **常见缺陷**：① 合并函数签名写成两参（官方 `merge_func(old, new, pval)` 三参）⇒ 调用时 TypeError；② 列表去重用 `set(new)` ⇒ 元素是 dict 时 `unhashable` 崩溃（改用 `in` 线性查，走 `__eq__`）。

---
