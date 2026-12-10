# 服装差分接线审计与补接屏（2026-10-24 收官）

## 触发
主人问「服装差分的人物立绘接线了吗」→ 全量对账发现「图在位 ≠ 已接线」缺口 → 主人批准执行单并逐批拍板落码。

## 对账结论
- 范围：主线 17 张（`images/spr/cl/`，命名 `spr_<角色>_cl_<服装>`）＋鸦 DLC 6 张（`images_nohu_spr.rpy` 动态注册）；图片/declare 层 23/23 全在位，show 层开账时仅 10/23。
- 11 张真缺口 ＋ 2 张冗余（亩傍白衬衣＝基准即此造型、香月红夹克常态＝01 同图，判据 35lf①）。

## 落码（4 张接屏，4 个 .rpy，lint 全零 error）
1. `spr_shizuma_cl_travel` 静马厚外套 → `d3_amine.rpy:144`（换差分；旁白「裹着厚厚的外套」逐字吻合）
2. `spr_sugihiko_cl_lantern` 菅彦油灯 → `d1_arrival.rpy:844`（换差分；旁白「唯有仰仗菅彦手中的油灯」）
3. `spr_nohu_matsumushi_final` 松虫终局态 → `nohu_ending_main.rpy:761`（换 live→final，贴合 :750 旁白「抱着那只白兔」；DLC 核心角色）
4. `spr_tashima_cl_military` 多侍摩军装 → `d2_encounter.rpy:357`（哈尔滨 1918 回忆段单发闪现＋pause 0.5，对齐 d5_makkato:140-142 闪现族先例；**多侍摩立绘家族全库首次上屏**）

## 裁定不接（6 张，各带证据链）
伊都睡袍（d1:533 无头尸矛盾）／静马浴巾（d4:165 CG 承载）／山部斗笠（室内戴笠穿帮；记忆 10-23:836 同结论）／堀井雨衣（主线无雨中场景，d1_agency_rain:7 第一日无雨）／松虫和服版（nohu_ch24:504 已 deliberately 排除）／有马正装（生前零活体出场、晚宴系死后推理段，README 场景依据系臆想）。

## 设计内闲置（1 张）
`spr_tashima_cl_sickbed` 病榻服——多侍摩死者形态段全走 CG/旁白，declare 保留勿再扫勿再报缺口。

## 验证与红灯归属
- 4 处 .rpy 全过 Ren'Py lint 零 error ＋ grep 磁盘确认；备份 ×4（`.bak_20261024_clothdiff`）。
- 一键回归历轮 FAIL（check_gate_controls → check_gen_drift/_verify_progress_doc/check_claim_vs_git-MemoryError）逐轮甄别：输入域均与 `game/script/*.rpy` 零交集，对应文件均在并行会话 dirty 清单 → **归属并行会话基线漂移，不代改**。

## 权威记账
执行单《服装差分补接屏执行单_20261024.md》（§一~§九，每张裁定带证据链）；记忆条目 yyza-clothing-diff-wiring-audit。
