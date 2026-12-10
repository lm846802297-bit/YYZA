# 五百零五、P3 收口（6 处）＋ P2-d 过 C17 判不采纳 —— 26 个 `d*` 零消费 id 全量审计（2026-10-14）

> 主人 m11055 逐字点名两项遗留：「**P3 剩余约 29 处零消费 act_record id；P2-d「当日目的叙述行」须先过 C17。**」
> 本节＝全量审计 → 定案 → 落地 → 验证。

## 一、口径修正（★ 审计第一件事就是改口径）

| 项 | 此前记的 | 实测 |
|:--|:--|:--|
| `act_record(` 写入 id | 48 | **144**（漏了密室庄一族） |
| `act_done(` 读取 id | 19 | **20** |
| 零消费 | 33 / 31 | **125** |
| 125 的构成 | — | `manor_L*` **96** ＋ `ep_start_*` **3** ＋ `d*` **26** |

⇒ 主人说的「约 29 处」＝ **26 个 `d*` ＋ 3 个 `ep_start_*`**。

## 二、三条排除规则（不是偷懒，是机制上不可能）

1. **`manor_L*` 96 个 ⛔ 不属 P3 射程（C16 密室庄独立）**——消费通道是**章内局部表**：`_manor_inspected`（`manor.rpy:154 default` ＋ 33 处 append）→ `ch3_no_answer` 内 `_manor_seen = len(_manor_inspected)`（`:3087`）驱动**三档差分叙述**；`_manor_counter`（`:213-218`）管章内支线重进次数。代码注释明写「⭐ C16 合规：密室庄独立，风格只在本章内消费，⛔ 不回流主线」。⇒ 接出去反而破坏密室庄独立性。
2. **`ep_start_*` 3 个**（`epilogue.rpy:779/:785/:791`）只设局部变量 `_confront_pick1` ⇒ 无法跨场景。
3. **`d8_steal_a_glance`** → `jump n4_killed_outro`（`full_restart` 收尾）⇒ 永不到收据屏（既有反例断言）。

## 三、26 个 `d*` 的四条排除

- **已有 `store.*` 旁路消费（9 个）**：`d1_ask_where_first`(→`walked_with_kisarazu`×4)／`d1_thank_maid`／`d1_wave_to_tsujimura`(→`greeted_tsujimura`)／`d2_ask_maid_dinner`／`d2_say_helping`(→`talked_to_yugao`×4)／`d2_watch_maid_back`／`d2_wave_to_twins`(→`waved_at_twins`)／`d3_soften_for_sugihiko`(→`softened_for_sugihiko`×3)／`d5_visit_lakeboat`（`jump ch2_lake_scene`＝局内转场）。
- **局部变量已局内消费**：`d3_open_curtain`／`d3_listen_corridor` 写局部 `_e_d3_start`，`d3_amine.rpy:67` 同章消费。
- **⛔ 不接 `d1_*` 7 支**：d1 是**抵达日**，收据屏在 L6 末（第 8 天后）——「抵达时站在谁身后」与「畝傍下午追没追」不在同一叙事重量级。
- **⛔ 不接 `d2_answer_through_door`／`d2_go_upstairs`**：各自 `jump` 到 `d2_dinner`／`d2_portraits`，**后果已在局内**。
- **⛔ 不接 `d3_dismiss_sugihiko`**：姊妹支 `d3_soften_for_sugihiko` 已写 `store.softened_for_sugihiko` 并进收据「你懂得了菅彦这个父亲」——两支不对称，再接会**语义重复**。

## 四、🔴 顺手发现并修复的真缺陷：`d8_pretend_unaware` 死行

`player_behavior.rpy:259` 原写 `if act_done("d8_pretend_unaware"): touched.append("那一刻，你低下了头")`。
实测：`d8_l4_reveal.rpy:312` 该 id 写入后 `jump n4_unresolved_outro`，而 `n4_unresolved_outro` 结尾 `record_ending(4)` → `show_ending(layer=4)` → `renpy.full_restart()`，**永远到不了 `manor.rpy:394 call open_e6_receipt`**。
⇒ 该行**永不显示**，是 P2-a 落地时的疏漏（当时只按「坏结局」排除了 `d8_steal_a_glance`，漏了同族的 `n4_unresolved_outro`）。
⇒ **已删该行**，并把门禁断言从「应登记」改为**反例断言** `act_done("d8_pretend_unaware") not in pb`。

## 五、P3 第二批落地（4 支，全部是「没做」的那一支）

| id | 姊妹支（已消费） | 收据行 |
|:--|:--|:--|
| `d8_press_motive`（`d8_l4_reveal.rpy:1066` → `jump ch10_l4_motive` ✅） | `d8_stop_asking`（P2-a 收据） | 「那个动机，你追问到了底」 |
| `d3_watch_yamabe_off`（`d3_amine.rpy:826`，最纯·连 style_note 都没有） | `d3_watch_yamabe`（p2 门控 P2-b） | 「山部那串时辰，你没有留那个心」 |
| `d4_listen_about_book`（`d4_sizuma.rpy:608`） | `d4_ask_about_book`（p2 门控 P1-b） | 「那本书的来路，你没有先问」 |
| `d3_let_her_talk`（`d3_amine.rpy:276`） | `d3_ask_about_fable`（收据 P3-1＋p2 P3-2） | 「夕颜讲的那个寓言，你没有追问下去」 |

选点判据三条：① 姊妹支已成对且已消费 ② **反向走 label 图**确认可达收据屏 ③ 旁路确为空。
⇒ **P3 合计 6 处**，触及 §五「≤6 处上限」⇒ **收口**。

## 六、P2-d 过 C17：⛔ 前瞻式「当日目的叙述行」不采纳

- **C17 条文**（`docs/00_看板与总览/有翼之暗_开发要求_20261010.md:483`，列在「🔴 不可动＝仅限本表 17 条」内）：**「系统不得代劳推理｜系统可以帮（提示／梳理／确认），但必须玩家主动请求——⛔ 不可自动推理」**。
- **现有形态已合规**：`chapter_reflect` 是章末 menu，prompt「（…让你印象最深的，是哪一个？）」，选项＝本章已收集线索的现象（运行时按 `has(cid)` 过滤，Bug#51），追记只写「（你留意了 X）」（零归因）⇒ **回顾式**，安全。
- **⛔ 前瞻式问句「这一天，你想先弄清楚什么？」＝系统在替玩家设定当日调查目标**——即便由玩家从选项中挑，**选项集本身由系统给出** ⇒ 仍属「代劳推理」灰区，而 C17 是宪法级 ⇒ 不冒。
- 本规格自带的预警早已写明（裁定文档 `:141`「⚠️ 前瞻式问句若写歪＝系统指路 ⇒ 撞 C17」、`:148`「目的必须由玩家自己选，而不是系统指派」）。
- **✅ P2-d 收口＝补 d4 章**（`chapter_reflect.rpy` 新增 `"d4"` 键＋`d4_sizuma.rpy:1160 $ chapter_reflect("d4")`）。
- ⚠️ 实操理由：`tools/check_ai_slop_style.py:132-135` 有 chapter_reflect 豁免串（「同形 6 处：第 26／38／49／58／70 行 ＋ 2026-10-13 补的 d4 章」），改 prompt 须同步豁免 ⇒ 不改更稳。

## 七、验证（证据包）

| 项 | 读数 |
|:--|:--|
| `tools/check_action_system.py` | **PASS=55 FAIL=0**（核 29→42 项；新增 4 条断言＋第 2 条反例断言） |
| `renpy.exe YYZA lint` | 无 error 段（8,793 dialogue blocks／190 menus／1,648 images／210 screens） |
| `tools/run_checks.py` | 见本节末 |

## 八、文档同步

- `docs/02_系统设计/剧本杀借鉴_可落地规格_说与不说_20261012.md`：**v2.3 → v2.4**；§五 落地进度行、新增 **§5.2 C17 裁定**、§六·六 新增 **②·b P3 第二批落地**表＋③ 全量审计（改「48 个 id」为「144 个」并订正「两条平行账」的错误说法）、⑦ 仍待排收口、版本行。
- `docs/02_系统设计/剧本杀推理本恐怖本_借鉴设计_裁定_20261012.md`：**v2.2 → v2.4**；§一.4 裁定建议末加「2026-10-14 最终裁定」块、§六 摘要表补 P3-3~6 ＋ `~~P2-a 补~~` 撤销行、纪律新增 ⑤⑥、版本行。
- ⛔ 未动任何 `.rpy` 结构／路由／取数来源，只加 4 行收据文案＋删 1 行死行。

## 九、已知风险

1. `player_behavior.rpy` 由 470 行 → 480 行（+4 收据行 −1 死行 ＋ 注释），`tools/_verify_progress_doc.py` 的 R 挂点不涉及该文件 ⇒ 无漂移风险，但全量回归须复核。
2. 4 条新收据行与既有 6 条同族（`act_done(...)` → `touched.append(...)`），无新增数据结构 ⇒ 零新增编号、零新增点位、零自拟台词。
3. ⚠️ 遗留小坑（本轮未动）：`action_system.rpy:108` `trust_choice(...) if _delta > 0 else None` ⇒ **负 delta 静默丢弃**。
