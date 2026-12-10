# 临时件误删事故 · 清单与影响评估（2026-10-14）

> **事故命令**（本会话 EVA 执行，18:4x）：
> `Get-ChildItem "$env:TEMP\yyza_*" | Remove-Item -Force`
> **性质**：`Remove-Item` **不走回收站** ⇒ 永久删除；射程＝`%TEMP%` 根下所有 `yyza_` 前缀项。
> **本清单来源**：会话转录里的删除回显（`Remove-Item` 无清单产出）。**逐条转录**，按回显的字母序排列。
> ⚠️ 若需绝对完备，请以 DSH 会话转录中那条命令的完整输出为准。

## 一、未删（非交互模式下 `Remove-Item` 拒绝递归的 7 个同名目录）

```
yyza_ctrl_logs        12 文件 / 0 MB   （最新 2026-10-12）
yyza_ctrl_probe        8 文件 / 0 MB   （最新 2026-10-12）
yyza_probe            36 文件 / 3.1 MB （最新 2026-10-12）
yyza_sealed_backup     2 文件 / 0 MB   （最新 2026-10-02）★ 被 开发进度.md:6509 引用
yyza_verify_old        0 文件 / 0 MB
yyza_verify_trash      0 文件 / 0 MB
yyza_vproj           577 文件 / 8.4 MB （最新 2026-10-08，Ren'Py 项目副本）
```

## 二、被永久删除（字母序转录）

### 1) 看板 / 日志 / 文档草稿（22）

```
yyza_board_316.md              yyza_daily_339.md
yyza_board_339.md              yyza_daily_340.md
yyza_board_340.md              yyza_daily_343.md
yyza_board_343.md              yyza_daily_log.md
yyza_board_346.md              yyza_kanban_sec.md
yyza_board_349.md              yyza_my_detail.txt
yyza_board_350.md              yyza_chk.txt
yyza_board_351.md
yyza_board_352.md
yyza_board_353.md
yyza_board_355.md
yyza_board_357.md
yyza_board_358.md
yyza_board_360.md
yyza_board_ui03.md
```

### 2) 记忆 / 看板落盘脚本（44）

```
yyza_append_daily.py           yyza_sync_351.py
yyza_append_daily339.py        yyza_sync_352.py
yyza_daily_349.py              yyza_sync_353.py
yyza_mem_339.py                yyza_sync_355.py
yyza_mem_339b.py               yyza_sync_356.py
yyza_mem_348b.py               yyza_sync_357.py
yyza_mem_35af.py               yyza_sync_358.py
yyza_mem_35aj_ak.py            yyza_sync_359.py
yyza_mem_a.py                  yyza_sync_361.py
yyza_mem_b.py                  yyza_sync_362.py
yyza_mem_c.py                  yyza_sync_364.py
yyza_mem_e.py                  yyza_sync_manor_lines.py
yyza_mem_f.py                  yyza_sync_overview.py
yyza_mem_errors.py             yyza_sync_r24_line.py
yyza_mem_index.py              yyza_update_handover.py
yyza_mem_kanban.py             yyza_update_memory.py
yyza_mem_pipe.py               yyza_sink_detail.py
yyza_mem_quote.py              yyza_slim_agents.py
yyza_mem_ui03.py               yyza_mount_fs.py
yyza_sync_340.py               yyza_mount_pr.py
yyza_sync_343.py
yyza_sync_348.py
yyza_sync_350.py
yyza_sync_350b.py
```

### 3) 审计 / 排查 / 验证脚本（114）

```
yyza_ann_coverage.py           yyza_fix_num2.py
yyza_aprime_final.py           yyza_fix_pos.py
yyza_audit_compliance.py       yyza_fix_ptr.py
yyza_audit_gaps.py             yyza_fix_r08b.py
yyza_audit_learning.py         yyza_fix_sealed.py
yyza_banner.py                 yyza_fix_stale_warning.py
yyza_banner2.py                yyza_flowcheck.py
yyza_banner3.py                yyza_h57.py
yyza_check8.py                 yyza_hc_scan.py
yyza_checknum.py               yyza_ho_ui03.py
yyza_check_slotnames.py        yyza_impl_c.py
yyza_classify_text.py          yyza_impl_c2.py
yyza_close_buground.py         yyza_impl_c3.py
yyza_commit.py                 yyza_impl_c4.py
yyza_diag.py                   yyza_invest10.py
yyza_diag_defer.py             yyza_judge8.py
yyza_diff.py                   yyza_judge10.py
yyza_error_inventory.py        yyza_log_357.py
yyza_ext_doc.py                yyza_log_363.py
yyza_falsify_orphan.py         yyza_log_correct.py
yyza_falsify_remind.py         yyza_log_r.py
yyza_falsify_remind2.py        yyza_log_r08.py
yyza_falsify_term_audit.py     yyza_log_ui03.py
yyza_falsify_titles.py         yyza_narrow.py
yyza_find_over.py              yyza_newinteract.py
yyza_find_str.py               yyza_orphan_hookup.py
yyza_fix34.py                  yyza_point1.py
yyza_fix35y.py                 yyza_pos3.py
yyza_fix_35az.py               yyza_pos35y.py
yyza_fix_35ca.py               yyza_pos_doc.py
yyza_fix_cj.py                 yyza_pos_final.py
yyza_fix_cj2.py                yyza_pos_test.py
yyza_fix_doc_tool.py           yyza_preview.py
yyza_fix_dup.py                yyza_probe_c.py
yyza_fix_fence.py              yyza_probe_c2.py
yyza_fix_handover.py           yyza_r08_audit.py
yyza_fix_hist.py               yyza_r08_bible.py
yyza_fix_kanban_num.py         yyza_r08_c1.py
yyza_r08_deep.py               yyza_r08_new.py
yyza_r08_final.py              yyza_r08_note.py
yyza_r08_hotspot.py            yyza_r08_paths.py
yyza_r08_inv.py                yyza_r08_render.py
yyza_r08_merge.py              yyza_r08_render2.py
yyza_r08_site2.py              yyza_verify_cabinet.py
yyza_r08_sites.py              yyza_verify_docs.py
yyza_r_scan.py                 yyza_verify_reach8.py
yyza_r_scan2.py                yyza_verify_reads.py
yyza_reach14.py                yyza_week2.py
yyza_reg_lc.py                 yyza_zerodenom_v2.py
yyza_reg_tool.py
yyza_renumber.py
yyza_retag_sealed.py
yyza_revert_theme.py
yyza_revive_cabinet.py
yyza_revive_cabinet2.py
yyza_rpy_cap.py
yyza_rpy_dump.py
yyza_rpy_main.py
yyza_rpy_rep.py
yyza_rpy_warn.py
yyza_scan_addclue.py
yyza_scan_playersurface.py
yyza_scan_stale.py
yyza_scan_text_drift.py
yyza_scan_zerodenom.py
yyza_shadow.py
yyza_shot.py
yyza_survey_sources.py
yyza_targeted_sources.py
yyza_title_authority.py
yyza_title_layer.py
```

### 4) 截图（PNG · 5）★ 证据类

```
yyza_shadow_d0_242.png
yyza_shot_game_script_d0_detective_rpy_242.png
yyza_shot_game_script_d3_amine_rpy_1090.png
yyza_shot_game_script_d7_church_rpy_682.png
yyza_warp_d0_242.png
```

### 5) 运行 / lint 日志（23）★ 证据类

```
yyza_lint_full.txt                       yyza_shotrun_game_script_d0_detective_rpy_242.txt
yyza_shadow_lint.txt                     yyza_shotrun_game_script_d3_amine_rpy_1090.txt
yyza_shadow_lint2.txt                    yyza_shotrun_game_script_d7_church_rpy_682.txt
yyza_shadow_lint3.txt                    yyza_srun_game_script_d0_detective_rpy_1.txt
yyza_shadow_lint4.txt                    yyza_srun_game_script_d0_detective_rpy_242.txt
yyza_log_game_script_d0_detective_rpy_1.txt    yyza_srun_game_script_d3_amine_rpy_1090.txt
yyza_log_game_script_d0_detective_rpy_242.txt  yyza_srun_game_script_d7_church_rpy_682.txt
yyza_log_game_script_d3_amine_rpy_1090.txt     yyza_warp_game_script_d0_detective_rpy_242.txt
yyza_log_game_script_d7_church_rpy_682.txt     yyza_warp_game_script_d3_amine_rpy_1090.txt
yyza_run_game_script_d0_detective_rpy_1.txt    yyza_warp_game_script_d7_church_rpy_682.txt
yyza_run_game_script_d0_detective_rpy_242.txt
yyza_run_game_script_d3_amine_rpy_1090.txt
yyza_run_game_script_d7_church_rpy_682.txt
```

### 6) 壳脚本（2）

```
yyza_shadowrun.sh
yyza_shots.sh
```

## 三、影响评估（取证）

| 判据 | 实测 | 结论 |
| --- | --- | --- |
| 是否有**已提交文档**把这些临时件当证据引用？ | 严格 grep（大小写敏感、排除 `YYZA_` 环境变量名）只命中本会话新写的 `MEMORY_DETAIL.md` 35ii 条目；对 `%TEMP%` 的引用仅 `开发进度.md:6509`／`2026-10-10.md:591`（指向 `%TEMP%\yyza_sealed_backup\`）与 `开发进度.md:6561`／`2026-10-10.md:642`（泛指"临时脚本留 %TEMP%"） | ✅ **没有任何报告因缺证据而失真** |
| 被引用的 `%TEMP%\yyza_sealed_backup\` 是否还在？ | **在**（`clue_visibility.rpy` 2121 B／`cross_line_contradictions.rpy` 1544 B，2026-10-01/02） | ✅ 文档指名的仓库外备份完好 |
| 误删是否越出 `yyza_` 前缀？ | 同批 2026-10-13 日志点名的 `%TEMP%\epub2md.py`／`verify_md.py`／`final_verify.py` **三者全在** | ✅ 射程＝严格 `yyza_` 前缀 |
| 能否从 git 恢复？ | `git rev-list --objects --all | grep -i yyza_` 仅 2 条且均为**仓库内**路径（`tools/_classify_docs_yyza_20260917.py` 等），**不是**被删的临时件 | ❌ 被删件从未进过 git ⇒ 不可从 git 恢复 |
| 仓库内有无副本？ | 抽查 4 个证据类文件名，全库零命中；`tools/probe_evidence/` 仅 1 个 `.bak` | ❌ 无副本 |
| 截图可否重做？ | 源脚本在：`YYZA/game/script/d0_detective.rpy`（243 行）／`d3_amine.rpy`（1544）／`d7_church.rpy`（1914）；被删截图用到的行号 1／242／682／1090 **均在射程内** | ⚠️ **可复现**（`renpy.exe "<目录>" --warp <file>:<行号>` ＋ 截图）——但因游戏代码 10-13/10-14 有改动，像素不会与旧图逐位一致 |
| 是否影响在途工作？ | 删除**无锁错误**（若被进程占用会失败）；7 个残存目录最新 mtime 为 10-08/10-12；并行会话今天的产出全在仓库（docs/tools/memory 均有今日 mtime） | ⚠️ 低风险，但**无法 100% 排除**并行会话今天在 `%TEMP%` 下用过 `yyza_*` 名字（已无从查证） |

## 四、补救建议

1. **无需补证据**：没有任何报告引用被删件 ⇒ 不做"补证"；若将来要展示探针截图证据，**重新跑**而不是找回。
2. **可回收的空间（他人资产，未动）**：`%TEMP%\yyza_vproj`（8.4 MB／577 文件，Ren'Py 项目副本）与 `%TEMP%\yyza_probe`（3.1 MB）已陈旧（10-08/10-12），建议**由主人或原会话**决定是否清（⛔ 本会话不再动任何非本会话文件）。
3. **流程防线**（已落判据 35ii）：删临时件只列**显式路径**；先枚举逐条核对；一律走回收站（`windows-recycle-delete` 的 `scripts/recycle.py`）；删后复核清单。
4. 如主人需要，可把本清单归档进 `tools/_archive_products_<日期>/` 或提交入 git（当前为未跟踪记录文件）。

*本文件由 EVA 于 2026-10-14 生成；清单为回显转录，影响评估各项均附实测命令读数。*
