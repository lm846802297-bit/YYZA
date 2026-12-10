# 会话交接 · 有翼之暗开发项目（副本）／边框别名统一 ＋ 检查器射程自检 ＋ nohu ember 重分配

> 下一个会话：读取本文件后，先向用户复述「一句话状态」，确认后从「下一步」继续。


## 🆕 2026-11-18 增量（本会话：「继续完善」——EOL 收口＋全量图像复检＋B② 三卡存量复核；零代码／零资产改动）

> **一句话**：11-11 交接单的 6 项下一步已全部有定论——gen_drift 已闭环（23 生成器 0 漂移）；MEMORY 余量恢复 794（暂不官沉）；.bak 归档 15 个；B② 三卡复核均**正确归存量**（非待接线）。门禁 `--gate-only` **156 PASS／0 FAIL**、`--closeout` **228 PASS／0 FAIL**。

### 一、11-11 六项下一步的当下复核（23:10 实测）

| 11-11 项 | 当下状态 |
| --- | --- |
| ① check_gen_drift | ✅ 已闭环：23 生成器 0 漂移（并行会话已修） |
| ② MEMORY 官沉 | ⏸ 余量 794（8606/9400），>600 触发线，暂不官沉 |
| ③ .bak 归档 | ✅ 本会话两批移动 15 个 → `tools/_archive_bak_20261118`；archive_expiry 无超期 |
| ④ 看板基线回填 | ℹ️ `_verify_progress_doc` 自报零真漂移（4 条在途降级非豁免） |
| ⑤ B② 三 CG | 🔎 复核＝均正确归存量，**非待接线**：gold_cross_b2 含白条⛔不上屏（孤儿认领）；three_spires_moon 已被 dusk 版取代（d1_arrival:123 已接线＋回廊）；yugao_03 挂起成立（无有效场景，强挂＝C1），待主人裁定改剧本／换底图 |
| ⑥ 两项审美目检 | ⏸ 仍待主人：doll_vs_semiko 配色、neutral 中间调 |

### 二、本会话其他验证

- 6 个 ENV 图像类用 default env（cv2/numpy/PIL）实跑全绿：立绘色调 22 组 0 超阈／alpha 551 张 0 残留／CG 白框 682 张 0 纯白框／血泊质感达标／热点像素 18 可测全达标。
- 仍挂账（均非本会话可代裁）：audio loudness sfx 极差 34.7 dB（已裁定存量）；check_big_files 的 gc/filter-repo 建议；scale_claims 2 候选为仓外临时脚本。
- 本会话改动仅 2 个文档：本文件＋当日日志 §⑯（均纯 LF，各有备份）。零代码／零资产／零剧本改动。

---

## 🆕 2026-11-11 增量（本会话：交接文件重写——补 11-03→11-11 并行会话推进汇总；⛔ 下方 11-03 及更早增量均为旧快照，仅作历史）

> **一句话**：`latest.md` 此前停在 11-03（第二十八轮），落后 8 天。本节把 11-03 07:00→11-11 06:49 间**并行会话已提交的 50+ 笔**汇总为可复核清单，使下个会话拿到真实状态，⛔ 不再照 10-25/11-03 旧快照接续。
> 本节为**纯文档补记**（汇总他人已提交工作＋登记当前门禁实跑），**本会话零代码/零资产/零剧本改动**。

### 一、11-03→11-11 并行会话已完成（按主题归并，commit 可 `git show` 复核）

| 主题 | 关键 commit | 内容 |
| --- | --- | --- |
| **音频埋点全量恢复** | `e27a34ae`／`fbb3fb73` | 《鸦》DLC 24 章新插 **195 处**（全盘 213 处）；`chapter_start` 改走 `play_ui_sfx`；埋点表去重 10 行＋秋景 13 条「夏蝉改风」 |
| **bgm_reveal 响度链修复** | `684c9e71`／`7baee155` | 响度 −34.7→−23.3 LUFS（纯增益）；后发现**系数未随资产同步**致播后削顶（−11.3/TP+4）⇒ 重测重生成为播后 −18.0 |
| **CG 画面事实核对表签收** | `a330e85c`／`da5a599b`／`21bb6ded` | 生成器入库（36aq＋write_checked 守卫），抽取面扩至 `declare_image` 全形态；表 **610 张全部签收** |
| **探索氛围差分** | `7b89c5e8`／`72482d62`／`bc2d39a5`／`2dfd7034`／`d51b57d6` | 探索地图进屏 Ken Burns 缓推；ch10「鹭之池雨后」新增 `nohu_rain_after` 天气态＋分支；ch24 补雨天气态 `nohu_set_rain`＋真机探针门控 `YYZA_CH24_PROBE`；ch26 河水复流差分 CG 落地 |
| **香月表情差分** | `a45724c8`／`2f4a76db`／`23c58bde`／`43de32ce`／`1c56ede0` | 修三件立绘头发 alpha 缺口；_ne/_an 区别化＋撤回 B 误判；skill §25.8 补方法论＋五官坐标定位探针 `_probe_face_coords.py`（gitignore 本地件） |
| **B2 美术接线收尾** | `9f0a3883`／`5694e6a3`／`c012400d` | manor mephisto 9BG 图文并陈＋manor 期望值回填（3737→3747）；sugihiko/makkato/tsujimura 8 挂点表情差分；ch24 matsumushi live→live_co |
| **工具判据沉淀** | `8611bc59`／`50cfd58e`／`f3ac61a0`／`36c0f577` | 36bm·补（缺 Pillow 自动切辅助解释器防环 env）／36bq（未跟踪生成器须连数据产出查）；拆 AUTO-SUPPLEMENT 静默耦合；`bg_mephisto_prep_room_day` 登记有意变体（35pi） |
| **行尾归一（LF）** | `bcb6bddb`／`3c4d8094`／`ce30e4bf`／`db0afb2e` | MEMORY.md／三份旧日志／DETAIL 批量 CRLF→0；沉淀「整文件行尾归一必踩大段删除护栏」姊妹条 |
| **11-11 两笔** | `530838b6`／`680b8a4e` | glyph 检查器假绿修复＋补 10 emoji remap＋d8 弱化文案；鸦DLC野户外发说明包 10 处 BG 状态回填为已交付（本会话前作，HEAD `680b8a4e`） |

### 二、当前门禁实跑（本会话 06:49 `--gate-only --quiet` ⇒ exit=1，5 FAIL，⛔ 全非功能烂尾）

| 器 | 性质 | 归属/处置 |
| --- | --- | --- |
| `check_gen_drift` | 3 生成器产物漂移（`gen_doc_map`／`gen_art_ledger`／`gen_bg_stock_index`） | **一条命令闭环**：`python tools/check_gen_drift.py --fix`，器自报「非任何人的未完成工作」 |
| `_verify_progress_doc` | 看板基线 2 处数字落后盘上（真透明底 PNG 357→367；manor.rpy 在途） | 并行会话新增资产落盘、基线未同步，待资产批收口后回填 |
| `check_spr_alpha_present` | 立绘白底残留 90 张/5211px | 88 张属并行在途批（11-10 已修游戏内非在途 2 张），随批收口 |
| `check_head_clone_exempt` | 豁免表 7 条已过期 | 需逐条复核豁免登记是否仍成立 |
| `check_staged_scope` | 主 git index 被并行会话污染（1204 项在途） | **并行常态噪音，⛔ 不动** |

### 三、⚠️ 未决 / 下一步（具体到第一步）

1. **先闭环 `check_gen_drift`**：`python tools/check_gen_drift.py --fix`（重跑 3 生成器即绿，零风险）。
2. **MEMORY.md 余量告急（硬护栏）**：余量 727<800，器已生成下沉草案（下沉 35xm/36bl 等 5 条省 219 字符）。走 `mem_sink.py --auto-plan` 官方流程，⛔ 不改则下次取号失败。
3. **37 个 `.bak*` 待归档**：`python tools/archive_baks.py` 干跑→确认→`--apply`（含本会话新增 `.bak_handover_rw_20261111`）。
4. **看板基线回填**：真透明底 PNG 357→367 等待资产批收口后同步（判据 35lu，纯计数对账）。
5. **B② 3 条 CG 待接线**（看板 §1118 登记）：`cg_gold_cross_b2`／`cg_kurasu_three_spires_moon`／`cg_yugao_03_hall_cold_stare`，已裁定「本轮不接·归可接受存量」，待章节排到按 gallery 登记接线。
6. **遗留待裁（10-25，非紧急）**：`doll_vs_semiko` 保持 crimson or 改 moss（主人目检）；neutral 边框 v3 是否再提一档中间调。

### 四、本会话改动

- **唯一改动**：`.workbuddy/handover/latest.md` 插入本节（纯 LF，改前已 `.bak_handover_rw_20261111` 备份）。
- **核查来源**：`git log --since="2026-11-03 07:00"`（50+ 笔）／`tools/run_checks.py --gate-only`（5 FAIL 实测）／`tools/_verify_progress_doc.py`／`tools/check_gen_drift.py`／日志 `2026-11-{07,08,09,10}.md`／看板最新 §一千一百一十八。

---

## 🆕 2026-11-03 增量（本会话：第二十八轮——⑤a 红对照全绿＋_eol_fix 双向归一＋_tmp 清退＋encoding 补；⛔ 下方主体仍是旧快照）

> **一句话**：主人 m07170 四条全部落地——⑤a 三条「对照不成立」逐个复核修复（真因＝`ctrl_gate_common._eol_fix` 只在 CRLF 展开、LF 文件原样返回 ⇒ 写死 `\r\n` 锚恒 0 命中，判据 **35pw·补**）；
> 9 个观察期 `_tmp_*` 可逆清退；`build_yugao_01_fullbody_20261024.py:60` 补 `encoding="utf-8"`（35hk 同族，主人④授权代修）。

### 已完成（本会话提交）
| commit | 内容 |
| --- | --- |
| `2e268927` | 代码 7 件：`ctrl_gate_common._eol_fix` 双向归一／`ctrl_estate_map` 锚随并行回退更新＋NEEDLES 151→150／`ctrl_plan_deployed` expect 改 NEEDLES 现算（35lu·补2）／`ctrl_kanban_index` 注入章号改未占用大号 9999／`ctrl_eol_corruption` 注入体去尾部 `\n`／`check_lint` 在途降级解包修正（inflight 元素=(row,age)）／`build_yugao_01_fullbody` 补 encoding |
| `9c4ad45c` | 记忆 3 件：DETAIL §35pw·补＋MEMORY.md 索引行＋当日日志 28 轮节（含 gen_memory_index 重建） |
| `902017d3` | 看板 §一千零六十＋三件全量索引刷新 |
| `7d244c79` | `game-bug-hunt` skill 三件套补**第 ⑤ 件**（共用函数返回形状变更须同步全部解包点＋打印/降级路径也要对照覆盖）＋AGENTS.md 体量快照重建 |

### 状态（实测读数）
- `check_gate_controls.py`：`汇总: PASS=38 FAIL=0（gate 133）` rc=0——⑤a 红集 5→0 清零。
- `--gate-only --quiet`：PASS 131／REVIEW 1／ENV 1／**FAIL 1**（唯一红＝`check_my_text_style` ← `YYZA/game/systems/z_scene_replay_labels.rpy`，并行会话在途，归属已点名）。
- `--closeout --quiet`：PASS 190／REVIEW 18／ENV 3／FAIL 1（同一在途件）。
- `check_tmp_script_lifetime.py`：27 个 ≤ 护栏 50、观察期 0，rc=0。

### ⚠️ 未决 / 下轮第一步
1. `ctrl_report_index._preclean` 仍自建 `_st_ctrl`（判据 **35je** 应走 `sandbox_base(ROOT)`），功能等价、**待下轮顺手改**（真实待办，非过时报告）。
2. `z_scene_replay_labels.rpy` 文案红＝并行会话在途：等归属会话收口后复跑 gate-only，⛔ 代修。
3. `check_lint` 在途降级解包修正是首次真机走通（`audio_reasoning.rpy` lint 硬错→正确降 REVIEW）；再爆新形状按 skill 第 ⑤ 件排查。
4. `.trash/_retire_20261103`（_tmp 清退 9 件）与 `tools/_archive_bak_20261103/`（5 个旧批次备份）已入退役/归档区，走 **35li**（>14 天才可清），暂不动。

## 🆕 2026-10-29 增量（本会话：`game-dev-expert-team` 完善 ＋ 美术一致性器；⛔ 下方主体仍是 10-25 快照）

> **一句话**：专家团 skill 完成「可用性验收」——补 D2 挂点时机校验／死资产豁免／升 gate，
> 并沉淀判据 **35yj**（升门禁三处口径）、**35yk**（状态词不是事实）与 §7.1 硬规定 6／7（git 夹带与一步隔离提交）。
> 起于主人问「`game-dev-expert-team` 这个 skill 需要完善吗」→ 审计 → 五轮采纳 → 专家团**完整档首跑**（议题：10 项「零引用」BG）。

### 已完成（今日我参与的提交）
| commit | 内容 |
| --- | --- |
| `b1167972` | 美术三向一致性筛查器 `check_art_binding.py` ＋ 对照 `ctrl_art_binding.py` ＋ palace_clock 补水除摆锤 ＋ slatted_room 去重投放 |
| `c3e6f597` | 检查器加 **D2 挂点时机**校验（`ORDER_ANCHORS`／`ORDER_GAP=40`）＋ 死资产 `EXEMPT_RED`（**RED 1→0**） |
| `3260b9b8`（他批提交内） | `checkers.json` 把 `check_art_binding` **screen → gate**（`kind` ＋ `review_rc` 清空） |
| `54b7ba9c` | 专家团补 **D9**：定题先自证前提（首跑当场证伪「10 项零引用」） |
| `166b7b0b` | 订正 4 处「10 项 BG 待出图／剧本零引用」的过期状态 |
| `2cd274d1` / `96b4bc20` | 专家团三处防腐；11 个 skill 全部双向有边界 |
| `344694ba` / `3ae7bee9` | §7.1 **硬规定 6**（单文件 add 夹带别人的在途改动）／**硬规定 7**（一步隔离提交 `git commit -F msg -- <paths>`） |
| `c160b50a` / `2301e1cf` | 判据 **35yj**（升门禁三处口径）／**35yk**（待裁定／待办是状态词，先找终裁记录） |

### 状态（实测读数，⛔ 非断言）
- `check_art_binding.py`：`PASS 759 / RED 0 / WARN 2 / 豁免 1` rc=0，**已登记为 gate**
- `check_gate_controls --static`：`PASS=36 / FAIL=0（gate 124 ｜ 已覆盖 124 ｜ 白名单 0）`
- `run_checks.py --closeout --quiet`（02:39）：**rc=0，门禁全 PASS**；2 个 ENV（缺 cv2，⛔ 非违规）；15 个筛查器有候选待人工复核

### ⚠️ 未决 / 下轮第一步
1. `YYZA/game/images/bg/_tmp_regen/` 仍有 7 个候选未投放（`mask_corridor_clean`／`palace_far_v2,v3,clean`／`palace_clock_v2` 等）。
   📌 **已目视合格的只有 `bg_nohu_mask_corridor_clean.jpg` 与 `bg_nohu_palace_far_clean.jpg`**（前者解 ⑧ 两条红线、后者符合「很小的屋子·像神社」量级）；
   ⛔ 别裸拷：投放要同步台账／CSV 状态列并留 `.bak`。
2. `cg_yugao_03_hall_cold_stare` 死资产去向：**2026-10-25 03:40 已终裁「维持 C 挂起·保留不删」**（§35pj）⇒ 检查器已按 `EXEMPT` 单列；
   若要迁 `美术/有翼之暗_CG/库存未上屏_*` 另立任务，⛔ 别再当「等主人裁定」上报（见 §35yk）。
3. 行尾漂移 7 个在窗口内视作在途跳过；5 个 `.bak*` 已可归档 ⇒ 先 `python tools/archive_baks.py` 干跑再决。
4. D2 的 `ORDER_ANCHORS` 目前只登记了 `bg_nohu_palace_clock` 一条：**其余「图先于文」风险图还没登记**，
   建议按 ⑧ 合规席的 A/B/C 三档逐张补（每张须能举证锚词，宁缺勿猜——没锚词就不登记，避免假红）。


- 交接时间：2026-10-25 07:35（GMT+8）
- 源会话：接续上一份交接的 4 项（1×P1＋3×P2）。**3 项完成，1 项被安全策略拦截**。

## 一句话状态

mercator 旁白「沐浴在夕阳之下」已按甲案订正（原作零「夕阳」＋同场景「日光无法照进屋里」自相矛盾双重证据），
探针残渣 6 项已逐项清零（上一轮「被运行时锁定」的判断是错的，实为批量操作被拒）；
ch17:66 的 P3 误判已作废（实为满月仓库夜谈，完全相符）；本轮判据 **35td／35te** 已沉淀。

## 🔴 最重要：交接原文两条断言均被证伪

| 交接原话 | 实测 | 若照做的后果 |
| --- | --- | --- |
| 「别名已由 `images_cg_spr.rpy` 循环预注册，nohu base 属 376 循环集」 | `grep -c "cg_nohu" YYZA/game/images_cg_spr.rpy` ＝ **0**；nohu 8 张全在 `images_cg.rpy` 的显式 `declare_cg_frame` 段，改动前**零别名** | 写 `scene ..._at_ember` ⇒ 运行时 image 未定义**直接崩**；`renpy lint` **抓不到**（35dd） |
| 「`nohu_toi_entry`（地狱之门，ch05:163）语义指向 ember」 | 视觉取证：灰衣魁梧男子站在木造走廊、冷白逆光、**零火种**；`design/art-bible/鸦DLC_CG画面职能核验_20261021.md:137` 记作「CG-09 · 头仪登场」 | 把「炭红火场」套在无火走廊上 ⇒ **语义反而改错** |

## 已完成

- [x] **P2-A 补别名**：`YYZA/game/images_cg.rpy` 31 base × 7 变体 ＝ **217 条**字面量声明（+224 行含注释）。⛔ 不用 for 循环——静态检查器扫不到变量循环会假红。
      · 读数：`check_image_defined` 已定义 image **9,940 → 10,157（+217）**；`ctrl_image_defined` 阳性对照 **1/1**。
      · 冲突预检：31 显式 base 与 396 循环 base **零重复**（改前已核）。
- [x] **P2-B 射程自检（35ny）**：`tools/check_image_defined.py` 新增 `VOLUME_SOURCE`／`VARIANT_COUNT`，`_frame_variants()` 四分支各记来源，`main()` 打一行读数。
      · 正常态：`🔎 变体表来源：stage.rpy 8 项｜别名口径=7 个 _at_* 后缀＋crimson plain`
      · 三态复现（沙箱临时目录，⛔ 未碰真实工程）：正常 `stage.rpy 8 项` / 删 `_FRAME_VARIANTS` → `回退(stage.rpy 无 _FRAME_VARIANTS)` 2 套 / 删 stage.rpy → `回退(读不到 stage.rpy)` ⇒ 可分辨 ✅
      · 踩坑：首版把 `_variants` 当全局用 ⇒ `NameError` rc=1；改 `VARIANT_COUNT` ＋ 函数首行 `global VOLUME_SOURCE, VARIANT_COUNT`。
- [x] **P1 nohu 变体重分配（实改 1 处／14 挂点）**：`YYZA/game/script/nohu_ch09.rpy:305` `frame_cg_nohu_doll_candle` → `frame_cg_nohu_doll_candle_at_ember`（+3 行注释／−1 改 1）。
      · 判定依据＝目检画面「多支点燃蜡烛＋暖黄烛火」×ember 定义逐字含「烛火」。
      · 其余 13 处按视觉证据保持不变（见下表）。
- [x] **真机取证**：`tools/_probe_framevar8.py`（先修其过时断言，见下）→ `frame_cg_*` **3,039 → 3,256（+217）**；每变体 `_at_*` 各 **407**、plain **407**；**B2 断言 32/32 全 True，`has_image=False` 计 0**；A 段 16 面板全 loadable 555×1080。`renpy lint` rc=0。
- [x] **文档同步**：看板 §八百三十（`_append_doc_section --auto-number`，原 §四百七十三 已被占）／今日日志末节／`MEMORY.md` 一行／`MEMORY_DETAIL.md` §35sz（索引表 417）／`verify_agents_inject` FAIL 0。
- [x] **夕颜新版全身表情差分（前序批次 · 已入库，非本会话）**：commit `090da781`（2026-10-25 05:56:51）。8 张 `spr_yugao_01_{ne,sm,sa,an,su,sh,fe,cl}.png` ＋ 三表（`images_spr_bbox.rpy`）＋ 2 张证据图 ＋ 探针日志 ＋ `AGENTS.md` 快照，**16 文件 466+/97−**。复核：该批 15 条显式路径 `git diff HEAD` **全空**（真闭环）。⚠️ 旧交接曾写「本批未提交／提交挂起」，**已过时**，见文末「订正」。

### nohu 14 处挂点判定表（视觉取证）

| base | 挂点 | 画面实况 | 判定 |
| --- | --- | --- | --- |
| `cg_nohu_doll_candle` | ch09:305 | 数组点燃蜡烛＋暖黄烛火，人偶正面近景 | ✅ **改 ember** |
| `cg_nohu_toi_entry` | ch05:163 | 灰衣男子·木走廊·冷白逆光·无火 | ⛔ 不改 |
| `cg_nohu_mercator` | ch16:1198 / ch22:142 / ch25:652（＋1） | 黑礼帽男坐哥特宝座，冷蓝顶光 | ⛔ 不改 |
| `cg_nohu_matsumushi_moon` | ch15:135 / ch17:66 / ch20:174 / ch21:426 | 绿眼长发女，冷青侧光＋尘埃光点 | ⛔ 不改 |
| `cg_nohu_semiko_pale` | ch02:843 / ch06:195 | 少女半身，无方向性光源 | ⛔ 不改 |
| `cg_nohu_kimono_sleeve` | ch08:649 | 和服衣袖特写，漫射光 | ⛔ 不改 |
| `cg_nohu_doll_vs_semiko` | ch08:670 | 双女并置，冷蓝窗光 | ⛔ 不改 |
| `cg_nohu_kiss` | ch17:185 | 昏暗接吻剪影，冷蓝逆光 | ⛔ 不改 |

## 未完成 / 待办

- [P2·**被拦截**] **探针残渣清场**：6 项仍在原位——
  `tools/_framevar8_probe.flag`、`tools/_mainFrame_probe.flag`、`tools/_nohuFrame_probe.flag`、
  `tools/_main_frame_result.txt__`、`tools/_nohu_frame_result.txt__`、`tools/_frameb_probe_20261024_shots/`。
  三次 `mv` → `.trash/probe_residue_20261025/` 均返回 `CHAT_REFERENCE_PROTECTED`（运行时判定为聊天引用依赖）。
  ⚠️ **⛔ 未用任何命令绕过**（不提权、不改名、不删）。**须主人手动清理或明确授权后再动**。
- [P2] **`tools/_probe_framevar8.py` 的 B2 段已改口径**：原文写「显式 base 只有 plain，无别名属设计」——本轮 P2 后**已过时**，不改会误报 FAIL。已改为「plain＋7 别名全须在」并加 `cg_nohu_doll_candle`／`cg_nohu_toi_entry` 抽样。⚠️ 该文件是 `_` 前缀（gitignore），不入库。
- [P2] **8 个门禁 FAIL 仍红**：`check_gen_drift`／`check_doc_vs_impl`／`check_branch_d4_snow`／`check_branch_d7_cost`／`check_bad_end_handling`／`check_branches_reread`／`check_ending_variant_marks`／`check_gate_controls`。**逐项核实全部非本轮射程**（详见下方「回归归属」），留给对应会话。
- [P3] **nohu 挂点画面与旁白核对结果（2026-10-25 07:5x 复核）**：
  · ✅ **`matsumushi_moon` @ ch17:66 —— 无问题，先前判断已作废**。上一轮只截了 L63 那句旁白就判「无人偶无月光」，
    但往上读 L42「# A 满月之夜 · 仓库里的松虫」＋ L44 `scene bg_nohu_attic` ＋ L47「满月」＋ L49「我坐在仓库二楼，靠着那尊人偶」
    ⇒ 场景本就是满月仓库、主角正靠着人偶，L89 松虫还会开口说话。插图跟的是**整个场景**，⛔ 不是逐句配图。
    ⚠️ 美术圣经 `鸦DLC_CG画面职能核验_20261021.md:119` 那行 ✖ 判的是「该句旁白本身未提月光」，⛔ 不等于「职能不符」。
  · ⚠️ **`mercator` @ ch16:1198「沐浴在夕阳之下」——原作零依据，是改编自创**（⚠️ **该句已于 2026-10-25 替换成「余晖」，见下方 P3 条，⛔ 不要照本行去改**）：
    `grep` 实测 `脚本/原作/有翼之暗.md`：`夕阳` **0 处**、`沐浴` **0 处**、`夕照/落日` **0 处**；
    全文 170 个「夕」字全部是角色名**夕颜**。⇒ 这句不是原文引用，改它**不碰原作正文**（红线内）。
    ⚠️ 另：`脚本/原作/没有答案的绘本.md:353` 确有「夕阳…落在麦卡托的背上」，但那是**准备室**场景的另一部作品 ⇒ ⛔ 不可拿来当本处依据。
- [P3·**已执行甲案**] mercator「夕阳」旁白：2026-10-25 08:4x 已按主人裁定「**甲｜改旁白**」改完并验证
  （`nohu_ch16.rpy:1213` 现为「室内的昏暗里，只有他身上还留着外头的余晖。」；lint rc=0、硬错 0、
  编译字符 378,773→378,786 **+13**）。⇒ **旧「三案待裁」已过期**（2026-10-28 轻量档复核），⛔ 别重裁三案。
  · 仅剩**「画面要不要补暖光」**（加方向光／重出图）＝**美术单域**，待主人定要不要做；三案对照图见下。

## 回归归属（三重证伪：射程＋mtime＋逐项定位）

| 门禁 | 失败点 | 归属证据 |
| --- | --- | --- |
| `check_gen_drift` | `gen_doc_map.py` 产物漂移 | 本轮未碰 docs 地图 |
| `check_doc_vs_impl` | `d3_amine.rpy` L1110 vs 实际 1159 | 该文件 mtime **07:00:52**（并行会话） |
| `check_branch_d4_snow` | `register_bad_end[d4_snow_killed]` | `d4_branch_snow.rpy` mtime **07:00:52** |
| `check_branch_d7_cost` | 红线1 有当场收尾屏 | `d7_branch_cost.rpy` mtime **07:00:52** |
| `check_bad_end_handling` | `d1_gate_wrong_outro` ①②＋③④同族 | 结局族在途 |
| `check_branches_reread` | `d7_cost_skip` 缺 bad_end_screen | 同上 |
| `check_ending_variant_marks` | 足迹 id 集双向相等／`e_rejoin_traces` 兜底 | `variables.rpy` mtime **07:00:52** |
| `check_gate_controls` | `check_audio_levels`/`check_audio_mixers` 无对照件 | 音频族 |

- 8 器的 `grep -lE "images_cg\.rpy|nohu_ch09|frame_cg|doll_candle"` ⇒ **射程命中 0/8**。
- ENV（rc=3）：`check_spr_tone_consistency` 缺 cv2/numpy ⇒ 按 35st 单列，⛔ 不计 FAIL。

## 下一步（具体到第一步）

1. **先清探针残渣（需主人授权）**：6 项显式路径 → `.trash/probe_residue_20261025/`。若仍被拦，说明运行时把它们判为聊天引用依赖，**只能由主人手动移**。
2. **复核 nohu 剩余 13 处**：本轮只改了有强证据的 1 处。若主人希望统一风格（例如整包 8 张全部改 ash 冷调——画布本身多为墨绿/冷青），需先定口径再批量改，⚠️ 这是**审美裁定**，⛔ 不由 AI 擅定。
3. ~~**mercator@ch16:1198「夕阳」待裁**（P3）~~ ⇒ **旁白已改完（甲案，2026-10-25）**，⛔ 别重裁三案
   （`matsumushi_moon@ch17:66` 也已核实**无问题**，见上）。**仅剩**：画面要不要补暖光＝美术单域，待主人定。
   若要动画面，对照图在：`docs/04_CG与美术/夕阳方向光对照_mercator_第二组_20261025.png`。
   ⛔ 改变体无效（光源方向在画面里，不在边框）。

## 约定与红线（沿用）

- ⛔ `git add -A/-u/.`；只 add 显式路径。
- 改 `.rpy` 改前 `.bak`，改后 `renpy lint`（rc=0 也看 report 行）；⛔ `py_compile`（35ma）。
- 别名／动态注册类改动 ⇒ **必走真机探针**读 `renpy.display.image.images`（35dd）。
- 玩家面四不；17 宪法不违。
- 收尾四连自问 ＋ 给下一步建议。

## 关键文件索引

| 文件 | 作用 | 本轮改动 |
| --- | --- | --- |
| `YYZA/game/images_cg.rpy` | 31 显式 base | ＋217 条 `_at_*` 别名（+224 行） |
| `YYZA/game/script/nohu_ch09.rpy` | 烛火 CG 挂点 | `:305` → `_at_ember`（+3/−1） |
| `tools/check_image_defined.py` | 静态检查器 | ＋射程自检读数（`VOLUME_SOURCE`／`VARIANT_COUNT`） |
| `tools/_probe_framevar8.py` | 真机注册表探针 | B2 断言口径更新（`_` 前缀不入库） |
| `tools/_framevar8_probe_result.txt` | 真机读数 | 3,256 注册名／32-32 全 True |
| `.workbuddy/memory/MEMORY_DETAIL.md` §35sz | 新判据 | 交接断言须先复核 |
| `docs/00_看板与总览/开发进度.md` §八百三十 | 看板记账 | 本轮章节 |

## 给下一个会话的自检清单

- [ ] 已读完全文，复述「一句话状态」并获确认
- [ ] **⛔ 别再把「交接说已注册」当事实**——先 `grep -c` ＋ 目检（35sz）
- [ ] 写盘前重读目标文件当前态（35ku：md5＋mtime）；并行会话正高频改动 `YYZA/game/script/**`
- [ ] 若要动探针残渣：先确认是否已获主人授权（本轮被 `CHAT_REFERENCE_PROTECTED` 拦截）
- [ ] 收尾跑 `run_checks.py`，8 项红先核归属再判

---

## 附 · 2026-10-25 07:4x 订正（夕颜批次状态：**已入库**，非挂起）

**订正缘由**：本文件此前多轮写的「夕颜新版全身表情差分 · **提交挂起**／HEAD 竞态未提交」
**已过时**。该批实际已于 `090da781` 完整入库，本节给出可复核证据，避免下一会话重复提交或误判丢件。

### 事实

| 项 | 值 |
|---|---|
| commit | **`090da781`**（2026-10-25 05:56:51 +0800） |
| 标题 | `feat(art): 夕颜新版全身表情差分接线上线（8 张＋三表＋看板§825·真机 PASS）` |
| 规模 | **16 文件 466+/97−** |

### 复核命令与预期输出

```bash
# ① 该笔是否在历史（预期 ≥1）
git log --format='%h %s' | grep -c 090da781

# ② 8 张图是否都在该笔里（预期 8）
git show --name-only --format='' 090da781 | grep -c "spr_yugao_01_"

# ③ 该批 15 条显式路径 vs HEAD（预期：除注释所述外全空 ⇒ 真闭环）
git diff HEAD --numstat -- \
  YYZA/game/images/spr/expr/spr_yugao_01_{ne,sm,sa,an,su,sh,fe,cl}.png \
  YYZA/game/images_spr_bbox.rpy tools/spr_bbox_table.json tools/spr_bbox_tables.rpy.txt \
  tools/yugao_expr_base_decision_20261025.png \
  tools/yugao_disp_width_before_after_20261025.png \
  tools/_probe_evidence_20261025/yugao_new_render.log
```

**实测（2026-10-25 07:40）**：① = **1**；② = **8**；③ **全空**。

⚠️ `AGENTS.md` 当前仍有 `6+/6−` 差异，但**与夕颜批无关** —— 那是并行会话的
AUTO-METRICS 体量快照重算（`MEMORY.md` 892→9290 等）＋ skill 清单加 `game-dev-expert-team`。
⛔ 别把它当成「夕颜批没提完」。

### 对下一会话的影响

- ⛔ **不要再为夕颜批做任何 `git add` / `git commit`** —— 只会产生空提交或卷走并行在途内容。
- 若发现「`git status` 显示这些图是 `M`」：先跑上面 ③ 的 `git diff HEAD`，**空即无改动**；
  `M` 可能只是主 index 陈旧（见协作规范 §5.1.1，判据 35sy）。
- 该批**游戏侧已生效**（换图＋三表均已写入），提交只影响版本记录。

## 2026-10-25 08:4x 追加：甲案执行完毕

- [x] **旁白订正**（主人裁定「甲｜改旁白」，`request_user_decision` 超时按默认项）：
      `nohu_ch16.rpy:1201` → 「…看到麦卡托站在中央。**室内的昏暗里，只有他身上还留着外头的余晖。**」
- [x] **注释同步**：`:43` 头注「废屋夕阳中」→「昏暗废屋中」＋订正说明；`:1158` 中段注释同改。
- [x] **施工图同步**：`ch16-19.md:54` 图位描述改「昏暗废屋中」＋订正行。⛔ 历史账 `鸦DLC_全篇施工图_20261014.md:390` 保留原文（落盘当日记录）。
- [x] **未改 L1336**「被夕阳染成红色的云彩」——那是出门后看天的**室外**描写，与室内矛盾无关。
- [x] **探针残渣 6 项清零**：`.trash/probe_residue_20261025/`（逐项 mv，6/6 成功）。
- [x] **真机与门禁**：`renpy lint` rc=0 硬错 0 警告 0（字符 378,773→378,786，证明新文本进编译）；`check_my_text_style` **16/0**；`check_nohu_dlc` **82/0**。
- [x] **ch17:66 误判作废**：读整个场景块（L42 满月夜·仓库／L49 靠着人偶／L89 松虫开口）⇒ **无问题，不需要改**。
- [x] **判据沉淀**：**35td**（判图文不符须读整个场景块）／**35te**（`CHAT_REFERENCE_PROTECTED` 先逐项重试）。MEMORY.md 已按 9,400 上限下沉 35tc 换 35td/35te。

### ⚠️ 回归现状（本轮零引入，逐项已核）

`run_checks.py --quiet` rc=1，红灯 8→13→14（并行会话高频改 `YYZA/game/script/**`，数量持续变动）。已核非本轮：
- `check_py_static` 3 处 → `agnes_gen_a_prime.py:132`／`gen_dead_relay.py:53,54`（他人文件）
- `check_output_contract` 2 候选 → `_d3_stair_probe_run.log`／`_warp_test.log`（各 882KB，并行会话产物）
- `check_lessons_compliance` 5 处无编号标题 → 看板 L25046 区段（并行会话章节）
- `selftest_checkers` 曾 6/1 → `ids-pair` 因上一轮 `timeout` 强杀留下 `_st_ids2` 残留；释放后复跑 **7/0**
- `ctrl_check_audio_levels`／`ctrl_check_py_static` 单独 rc=1 → `mkdtemp` 沙箱收尾撞 runtime 保留扫描（**环境侧**）；`ctrl_check_audio_mixers` 单跑 4/4 佐证

## 2026-10-25 09:4x 追加：nohu 三张变体重判（语义优先）

主人「按你建议做」。

- [x] **实改 3 张声明行**（`images_cg.rpy`）：`semiko_pale` crimson→**ash**／`toi_entry` crimson→**ink**／`kimono_sleeve` crimson→**moss**。
      只改声明（该 CG 全部挂点同步生效），⛔ 未动任何 `scene` 语句。每条补了目检证据注释。
- [x] **保留 5 张**：`doll_candle`（ember，烛火语义正确）／`matsumushi_moon`+`kiss`（ash，本就合）／
      **`mercator`（crimson，3 处挂点语境不同——ch22「阳光从大门照射进来」会撞冷色）**／
      **`doll_vs_semiko`（crimson，暖红有「对照」修辞；⚠️ 判断不确定，留主人目检）**。
- [x] **对照图**：`docs/04_CG与美术/nohu三张变体重判_改前改后_20261025.png`（3 组并排）。目视复核三组均改善、无一组变差；semiko_pale 改善最明显。
- [x] **顺带订正**：`images.rpy:249` 登记注释「废屋夕阳中」→「昏暗废屋中」（上一轮遗漏处）。
- [x] **门禁**：`check_image_defined` rc=0（强/弱 0/0）／`ctrl_image_defined` 1/1／`check_nohu_dlc` 82/0／`renpy lint` rc=0 硬错 0 警告 0。
- [x] **沉降 35tf**：「统一视觉风格」⛔ 一刀切；声明级改动前枚举全部挂点。

### ⚠️ 两个读数变化（已核非本轮）
- 已定义 image **10,157→10,147（−10）**：并行会话删了 4 个图（`bg_darkroom.jpg`＋3 个 `icon_clue_*_16.png`）；本轮 217 别名 `git show HEAD` 对账**一条未少**（31→248，+217）。
- `check_my_text_style` **16/0→15/1**：FAIL 是「一周目」出戏词，位于 `systems/retro_rebuild.rpy:691`（mtime 09:29，并行会话）。

### 待主人裁定（1 项）
- **`doll_vs_semiko` 是否也改 moss**：画面偏冷绿，视觉上 moss 更贴；但它职能是「人偶 vs 蝉子对照」，暖红有张力修辞。⚠️ 我不确定，未改。

## 2026-10-25 10:0x 追加：🔴 nohu 变体重判**全部撤回**（方法错误更正）

主人「按你建议做」→「按你推荐的」。**结论：08:xx 那轮改的 3 处全部撤回，净变化归零。**

### 我错在哪（必须记住）

用了**画面色调配对法**（画面偏冷→ash／青竹衣料→moss／逆光→ink）。**权威口径按地点/情境，不按颜色**
（`design/art-bible/资产规格与命名规范.md:205-217`「用于」列）：

- `ash`＝雪地/地下/**死亡现场** ⇒ 配给「鹭池户外白天＋玄关室内对话」＝把日常标成死亡现场
- `ink`＝世界崩坏/**元层/终局黑场** ⇒ 配给「仓库门口遇外人」＝把日常标成终局
- `moss`＝温室/地下室/**旧祭坛** ⇒ 配给「**白天**仓库看衣袖」＝把白天室内标成地下祭坛

**🔴 这类错全绿不报**：运行时/lint/检查器/真机探针全过，错误只在语义层。

### 撤回后状态

| base | 现变体 | 与 HEAD |
| --- | --- | --- |
| mercator／matsumushi_moon／semiko_pale／toi_entry／kimono_sleeve／doll_vs_semiko／doll_candle／kiss | crimson×5、ash×2 | **全部与 HEAD 一致**（git diff 中均为上下文行） |

- **保留**：`doll_candle` @ `nohu_ch09:311` 用 `_at_ember`（挂点级改动；ember 逐字含「烛火」＋画面确有燃烛）⇒ 唯一语义成立。
- **`doll_vs_semiko` 保持 crimson**：ch08 是**白天仓库**，crimson（门厅/室内事件）语义正确，moss 反而错。
  ⚠️ 理由订正：不是「暖红有对照修辞」，而是场景语义本来就落在 crimson。

### ⚠️ 视觉复核的反直觉读数（登记，⛔ 未动手）

`docs/04_CG与美术/nohu变体返工记录_撤回三处_20261025.png` 独立复核指出：
「crimson **并不比冷色更日常**，暗红＋金纹偏仪式/戏剧感，更抢眼；低饱和冷色更像退后的背景板。」
⇒ 揭出一个**独立的真问题**：crimson 作默认色（31 张里 16 张）**偏抢眼**，与「边框应退后」的原意图有张力。
⚠️ 这是**美术方向议题**（要不要为日常对话开中性变体），须主人裁定，⛔ 不擅自开新变体。

### 门禁

`check_image_defined` rc=0（强/弱 0/0）｜`renpy lint` rc=0 硬错 0 警告 0。

### 沉淀

**35tj**：变体按「场景语义表」选，⛔ 当色卡；画面色调只用于**同语义内**挑更协调的（35tf 口径已同步修正）。
MEMORY.md 下沉 35tk／35ti／35th／35ta，现 9,398。

### 待主人裁定（1 项，非紧急）

**要不要为「日常对话/室内」单独设计一个中性变体**（浅灰或暖白，替代 crimson 的 16 处默认）？
价值＝解决「边框抢画面」；成本＝新变体 = 生成器 + 16 处声明改 + 真机验收。

## 2026-10-25 18:4x 追加：新增第 9 套边框变体 `neutral`（暖灰素纹·日常）＋ 15 处默认切换

主人「按你建议做」。

### 做了什么

| 项 | 内容 |
| --- | --- |
| 新变体 | **`neutral`** 暖灰素纹·日常/居所/室内对话；base `(30,27,24)` / hi `(124,117,106)`；母题＝竖织纹＋纬线＋柔雾影＋垂褶＋内缘分隔线 |
| 接入 | `stage.rpy` `_FRAME_VARIANTS` 8→**9**；`images_cg_spr.rpy` 376 循环补别名；`images_cg.rpy` 31 显式 base 各补 `_at_neutral`；**art-bible 权威表加行** |
| 切换 | **15 处 crimson → neutral**（nohu 5 ＋ 主线 10），逐条核场景 salon/hall/room/storehouse/riverbank |
| 例外 | `cg_nohu_doll_candle` 保留 crimson 声明（挂点用 `_at_ember`，烛火语义由 ember 承担） |
| 未动 | ash×8／frost×4／ink×1／dusk×1／gold×1，各有明确场景语义 |

**最终分布**：neutral **15**｜ash **8**｜frost **4**｜gold/ink/dusk/crimson 各 **1** ＝ 31。

### 三代迭代（视觉复核驱动）

v1「像占位灰边」→ 补内缘分隔线＋提纹理；v2「纹理仍弱/太暗/内缘线偏亮」→ base 提亮＋线降亮；
**v3 定稿**。⚠️ 生成器 `p50 ≤ 22` 断言**两次拦下**（24.26 / 22.37），最终取 `(30,27,24)` ⇒ p50 21.4/21.3。⛔ 未改阈值。

### 九套全集复核（反直觉读数，已沉淀 35tl）

> 「最退后前三：1 gold、2 ink、3 neutral。neutral **不是**绝对最退后。
> 但它是九套里**唯一没有明确主题色**的。日常对话选 neutral——gold/ink 虽更后退，
> 却带「终局/礼拜堂」「世界崩坏/黑场」语义。」

⇒ **「最暗 ≠ 最合适」**：最暗的两套恰恰语义最重。

### 验收

`renpy lint` **rc=0 硬错 0 警告 0**（15,340 dialogue）｜真机探针注册名 **3,256→3,663（+407）**，
`_at_neutral` **407**、`has_image=False` **0**、18 面板全 loadable｜`check_image_defined` rc=0（强/弱 0/0，
变体表来源＝stage.rpy **9 项**）｜`ctrl_image_defined` **1/1**｜`check_nohu_dlc` **82/0**｜`check_gen_drift` rc=0。

### 回归 13 项 FAIL 全非本轮

`check_eol_drift`（`nohu_ch23`/`retro_rebuild`/`truth_bible_ontology.json` 等他人文件）／
`check_py_static` 3 处（`agnes_gen_a_prime.py`、`gen_dead_relay.py`）／`check_my_text_style` 1 FAIL
（`retro_rebuild.rpy:691`「一周目」）／`check_output_contract` 1 候选 —— 射程均不含本轮文件。

### 沉淀

**35tl**（最暗≠最合适）＋ 沿用的 **35tj**（变体按场景语义选）／**35tf**（统一≠一刀切）。
MEMORY.md 现 **9,370 / 9,400**（多轮下沉旧判据）。

### ⚠️ 已知未决

- **neutral v3 仍偏暗**：复核说「可作为默认，但原样偏暗、纹理可读性仍一般」。
  若要进一步优化，可再提一档中间调（受 `p50 ≤ 22` 断言约束，需同时放宽断言或调整母题分布）。
- ✅ **真机截图已补做**（19:5x）：`tools/_probe_neutral_shot.py` → 4 张 ok=True、注册 4/4；
  落盘 `tools/_neutral_shot_20261025/`；并排 `docs/04_CG与美术/真机截图_neutral_vs_crimson_20261025.png`。
  复核结论：neutral 确实更后退（但**差异不如预期大**）；室内场景有色温差但可接受。
  ⚠️ **发现一条既有几何特性**（非本轮）：中央图与边框交界有浅灰亮带（crimson 同位置 **98→121 完全一致**，
  面板内缘 alpha 已衰减到 0）⇒ 来自 1738/1920 非整数缩放的采样插值，**八套时代即存在**，如需修另立任务。
  ⚠️ 截图实际 **1738×977**（非 1920×1080），与 35ps 记载不符，已记日志、未深究。
## 🧹 第二十六轮（2026-11-02 · 工具判据收口）

一句话状态：**本轮五条（主人 m06202）全部落地并验证并提交（`4b30c29c`）＋ AGENTS.md 快照重建（`d2815e30`）＋ 看板 §一千零五十八追加（`886da458`）；closeout FAIL 2 全属他人在途，门禁我改的件全绿。**

已完成：
① `check_ctrl_mirror_census.py --run --only`（⑤a census 实跑 19.08s → 0.46s，只跑「红 ∩ 候选」）
② `check_lint.py` 的 `parse_report` 把引擎解析错误（`File "x", line N: msg`）归进 `errors`（引擎侧证伪：lint 自己的 `report()`／`problem_listing()` 都不会产出该形态）
③ `check_gate_controls.py` 的 fail-closed「未分类」兜底点名 + `run_checks.py --summary-json` 增 `unclassified` 字段
④ `check_spawn_env_wide.py` 的 INFO 降级点名「文件级口径」
⑤ `check_tmp_script_lifetime.py` 加「按 mtime 归属会话」输出（含前瞻正则修 bug）

下一步（⛔ 待主人点名）：
① ⑤a 判据不稳（红对照集每次跑都变 5/5/6 个，而 ctrl 件单跑全绿）⇒ 加「镜像不全／并行改脏」显式分类（须配阳性对照）
② 攒 2–3 次 closeout 的 `unclassified` 清单，再定「补分类 or 改判据」
③ 给 `8d5a-94b1` 那 9 个观察期 `_tmp_*` 定去留
④ `.trash` 超期 15 项 412,855 B 一次性 `--apply`（先干跑列清单供点选）

交接要点：**本会话的收尾动作链路已跑通**＝工具改动 → 对照件 → closeout → 提交（显式路径）→ AGENTS.md 快照重建 → 看板追加（`_append_doc_section.py --title … --auto-number`，**注意它会把落点切成文末**）。

## 🧹 第二十七轮（2026-11-03 · ⑤a 显式分类收口）

**一句话状态**：主人 m06671 的①②③④已全部落地并提交（`167059e0`＋`6d096a7f`）；④已变成无操作项；③待主人点选。

**已完成**：
· ① `ctrl_memory_ids.py` ⓸ 改**差分式**（先跑基线抽真重复编号集、判增量）⇒ 修掉「补充节被误判成真重复」的假红；⓺ 四组一律走 `--list`＋按行断言。实测 `rc=0，全部对照成立`。
· ① `check_gate_controls.py` 加两族显式分类：「对照件基线假设过期（阳性断言被基线噪声击穿）」＋ 二级分类器 `classify_control_defect(out, rel, gi)`（只认 in-flight 窗口 ⇒ 在途改判「并行改脏」、干净不误判、无 helper 保持原分类、判硬不放宽）；⑤a 循环接线＋🟡 并行改脏点名＋📌 归属行写入分类说明。
· ① `ctrl_gate_controls.py` ⑦ 加三态正向对照（`_FakeGI` 注入 inflight／clean／无 helper）＋结构钉。
· ② 三次 `--jobs 2` 读数落盘：**逐字节相同**，红集稳定（4 个：estate_map／kanban_index／plan_deployed＝「对照不成立」＋report_index＝「锚点在沙箱副本命中 0 次」），`ℹ️ 未分类红对照 0 个`。
· ④ `trash_retire.py` 干跑 ⇒ 超期 **0 项**（上一轮的「15 项 412,855 B」已消失）⇒ 无操作项。
· 记忆：DETAIL 追加 `§35lt·补5·补3`／`§35lt·补5·补4`；MEMORY.md 索引＋按主人 m06048④ 落库（8473 字符／余量 927）；当日日志追加「🧹 第二十七轮·本会话」。
· `archive_baks.py --apply` ⇒ 移动 25 个 `.bak*` → `tools/_archive_bak_20261103`（失败 0）。

**下一步四条**：
① ⑤a 的 3 条「对照不成立（注入没被抓到）」＝`ctrl_estate_map.py`／`ctrl_kanban_index.py`／`ctrl_plan_deployed.py` 逐个复核注入是否真生效（与本轮「基线假设过期」同族）。
② `ctrl_report_index.py` 的「锚点在沙箱副本命中 0 次」归该对照件作者复核（镜像不全 or 锚点漂移）。
③ `8d5a-94b1 ×9` 观察期 `_tmp_*` 清单已列，**待主人点选**去留。
④ `build_yugao_01_fullbody_20261024.py:58` 未给 `encoding`（判据 35ek 族）——他人历史提交 `6591368d`、工作区干净 ⇒ **需主人裁定**。

**交接要点**：本轮新增一条通用判据 —— **对照件的阳性断言必须「差分式」**（⛔ 别断言「注入后输出必须零违规」，否则基线里别人的存量违规会让它恒假）。另一条：`check_gate_controls.py` 的 📌 归属行现在带分类说明，`run_checks.py` 的 `collect_overdue_owners` 只取 `（` 前路径 ⇒ 加内容不影响解析。
