# tools/_rollback_bak_20261021 —— 回滚源专用小目录（规范 §六.6）

## 这是哪次手术前的样子

`tools/_archive_bak_20261021/` 是 2026-10-21 那轮「全仓 `.bak` 归档」
（一次性脚本 `tools/_bak_archive_20261021.py`，本体已随该归档区一起退役）
搬走的一批历史备份。2026-11-06 退役该归档区时，逐件比对后确认：
**下列 90 件的内容在 git 对象库（含不可达对象）与整个工作区里都没有第二份**
（活文件同字节的 `dup` 与「git 史里能按 blob 取回」的 163 件已确认可弃，
只把这 90 件留在这里）。

## 退役后复验（2026-11-06，取证脚本 `tools/_post_retire_uniq_20261106.py`）

| 来源 | 件数 | 结论 |
| --- | ---: | --- |
| git 对象库里有同内容 blob（`git cat-file --batch-all-objects`） | 0 | 取不回 |
| 工作区别处有同内容文件（已排除 `.trash/`、`tools/_archive_*`、`tools/_rollback_*`） | 1 | 仅 `YYZA/game/data/w_series.rpy.bak_20261010_w2fix`，且副本只在 `outputs/_rt_audio_mixers/` 与 `tests/_storage_shot_fixed/` 两个**易失沙箱**里 |
| ⛔ 全仓唯一（真的只剩这一份） | 89 | 本目录是最后一份 |

退役前的可逆备份仍在 `.trash/_retire_20261106_archive_bak_20261021/`
（整目录 254 件／20.7 MB，按判据 35tu·补 走 60 天可逆窗口），但那是**本地态**
（`.gitignore` 排除）⇒ 跨机器不可得 ⇒ 本目录才有入库价值。

## 怎么回滚

本目录**保留原始相对路径**（相对 `tools/_archive_bak_20261021/`）。
要还原某一件，把 `tools/_rollback_bak_20261021/<相对路径>` 拷回
原路径即可（内容逐字节一致，拷回后用 `git hash-object` 与下表 `git_blob` 列核对）；
若目标原路径已有更新版本，先把当前版本另存，再覆盖。

## 原快照路径与仓库现路径

- 原快照根：`tools/_archive_bak_20261021/`（2026-11-06 已退役删除）
- 本目录根：`tools/_rollback_bak_20261021/`
- 「仓库现路径」＝清单 `live_path` 列（去掉 `.bak`／`.bak_<tag>` 后缀后的原路径）
  —— 少数件的该路径**已不存在**（原件本身已被删／被改名），这类只作历史留档。

## 快照版 md5（回滚用）

完整机器可读清单见同目录 `_manifest_rollback.tsv`（`md5`／`git_blob`／`size` 三列可交叉核对）。
批次原始盘点表见 `_manifest_batch_20261021.tsv`（含每个件的原路径／类型／mtime）。

| 原快照相对路径 | 仓库现路径 | md5 | 字节 |
| --- | --- | --- | ---: |
| `YYZA/game/_p1_probe.rpy.bak_abc1` | `YYZA/game/_p1_probe.rpy` | `0504645404c2fadb9f2a519de0934e04` | 3116 |
| `YYZA/game/data/dual_opposition_data.rpy.bak_zz2_20261010_170713` | `YYZA/game/data/dual_opposition_data.rpy` | `9a46ca9492142ca8e00a985729ed0048` | 27473 |
| `YYZA/game/data/ending_variants.rpy.bak_20261012_takeover` | `YYZA/game/data/ending_variants.rpy` | `b3c0dbe42c7a54c07e58cfd326c735be` | 22207 |
| `YYZA/game/data/evidence_cards.rpy.bak_a08rotate_20261013` | `YYZA/game/data/evidence_cards.rpy` | `298b3948cf31ccb26aec516077b415e3` | 13881 |
| `YYZA/game/data/investigation_sites.rpy.bak_20261014_h30_pos` | `YYZA/game/data/investigation_sites.rpy` | `ea1b6ebbe980a64abc106946f24f58d0` | 30928 |
| `YYZA/game/data/variables.rpy.bak_abc1` | `YYZA/game/data/variables.rpy` | `ca5c6af98362c791f522af2a6b3eb5f0` | 12109 |
| `YYZA/game/data/w_series.rpy.bak_20261010_w2fix` | `YYZA/game/data/w_series.rpy` | `4b58bbf241139d6c3c6b61e771bd4ec4` | 8791 |
| `YYZA/game/images_cg.rpyc.bak_20261009235612` | `YYZA/game/images_cg.rpyc` | `3aa811b7e72744a2d4fddf1388172beb` | 13068 |
| `YYZA/game/screens/coverage_matrix_player.rpy.bak_doubao` | `YYZA/game/screens/coverage_matrix_player.rpy` | `95739dd6146ab7d9f3993f3940dfb610` | 3520 |
| `YYZA/game/screens/manuscript_rewrite.rpy.bak_sb_20261010_191249` | `YYZA/game/screens/manuscript_rewrite.rpy` | `8bddccc7fb9a1ce482c9630bf3452322` | 4363 |
| `YYZA/game/script/n3_vote.rpy.bak_20261012_takeover` | `YYZA/game/script/n3_vote.rpy` | `83d319c3340e699e4a6d765ff5bd9ab5` | 35428 |
| `YYZA/game/script/week2_cross_contradiction.rpy.bak_doubao2` | `YYZA/game/script/week2_cross_contradiction.rpy` | `a17be6f6943304a6ae9c9eea21e84c6e` | 3020 |
| `YYZA/game/systems/achievement_system.rpy.bak_fs_20261010_095456` | `YYZA/game/systems/achievement_system.rpy` | `a44c6395b182ab22db89770aaa2319d9` | 3519 |
| `YYZA/game/systems/ai_brain/brain_characters.rpy.bak_ai_20261010_190727` | `YYZA/game/systems/ai_brain/brain_characters.rpy` | `cdd75ad37c5585e565ca6f666e61cc65` | 27451 |
| `YYZA/game/systems/ai_brain/brain_knowledge.rpy.bak_ai_20261010_190650` | `YYZA/game/systems/ai_brain/brain_knowledge.rpy` | `169c774bb63e44472f96a876b2edd464` | 100851 |
| `YYZA/game/systems/contradiction_match.rpy.bak_20261011_hasvbox` | `YYZA/game/systems/contradiction_match.rpy` | `affd0830211ff98e7119e30f9f95b595` | 10432 |
| `YYZA/game/systems/dual_version_compare.rpy.bak_20261011_hasvbox` | `YYZA/game/systems/dual_version_compare.rpy` | `5ad0556799ce2f38190237135296629e` | 7906 |
| `YYZA/game/systems/fill_blank_puzzle.rpy.bak_fnret_20261011_210756` | `YYZA/game/systems/fill_blank_puzzle.rpy` | `d797755860fd4c0bc09c84809e9daa04` | 13440 |
| `YYZA/game/systems/flags.rpy.bak_a08rotate_20261013` | `YYZA/game/systems/flags.rpy` | `7f307368510620b4f23f0eff483827c0` | 78885 |
| `YYZA/game/systems/foreshadowing_log.rpy.bak_fin_20261010_181128` | `YYZA/game/systems/foreshadowing_log.rpy` | `f0531e22f13bef50cc409f9aa12a2e62` | 3636 |
| `YYZA/game/systems/identity_deduction.rpy.bak_fnret_20261011_210756` | `YYZA/game/systems/identity_deduction.rpy` | `c197c184d151d447eb4166046beee943` | 9304 |
| `YYZA/game/systems/micro_expression.rpy.bak_fnret_20261011_210756` | `YYZA/game/systems/micro_expression.rpy` | `8e6bab39f01dc0725597edf8b6f0b911` | 9136 |
| `YYZA/game/systems/pattern_theatre.rpy.bak_echo_act1` | `YYZA/game/systems/pattern_theatre.rpy` | `0f839cd833f33269f55059e7bed1b8aa` | 36058 |
| `YYZA/game/systems/permanent_mysteries.rpy.bak_20261011_scrollaff` | `YYZA/game/systems/permanent_mysteries.rpy` | `a2e6ebf0d1d7a2b8962b0d859f407ccc` | 1679 |
| `YYZA/game/systems/route_system.rpy.bak_gap_20261010_233158` | `YYZA/game/systems/route_system.rpy` | `856e5a0eb137f61f4d88a18763ee0447` | 9424 |
| `YYZA/game/systems/step_reasoning_quiz.rpy.bak_20261012_takeover` | `YYZA/game/systems/step_reasoning_quiz.rpy` | `02a3e47f6037f6e680d4fe412e7725e3` | 39860 |
| `YYZA/game/systems/step_reasoning_quiz.rpy.bak_trust` | `YYZA/game/systems/step_reasoning_quiz.rpy` | `c7ef123159c6f521e0c45023e07ffa9a` | 39866 |
| `YYZA/game/systems/timeline_reconstruction.rpy.bak_fnret_20261011_210756` | `YYZA/game/systems/timeline_reconstruction.rpy` | `54b142708c79d9e6d26b28844ed3d20e` | 9293 |
| `YYZA/game/systems/toolbox_menu.rpy.bak_20261012_escesc` | `YYZA/game/systems/toolbox_menu.rpy` | `e8e5dd8a59981e73711ff5bcd67d2673` | 48304 |
| `YYZA/game/systems/toolbox_menu.rpy.bak_20261012_tbzorder` | `YYZA/game/systems/toolbox_menu.rpy` | `2d4141f3e3c7923b49179d9d20d0f166` | 47865 |
| `YYZA/game/systems/turtle_soup.rpy.bak_20261011_scrollaff` | `YYZA/game/systems/turtle_soup.rpy` | `0b25ca8074c4f8546d08b17e7a5abf47` | 21949 |
| `_oneoff/_bak_archive_20261021.py` | `_oneoff/_bak_archive_20261021.py` | `fed3e799458699cbe6c7491d98095a6f` | 11718 |
| `_oneoff/_bak_archive_20261021_verify.py` | `_oneoff/_bak_archive_20261021_verify.py` | `45ea813f5aec623b1d6f019a3819e66d` | 4146 |
| `design/art_backup/makkato_arrive_preclean_20261010/cg_makkato_arrive_01.bak_preclean2.jpg` | `design/art_backup/makkato_arrive_preclean_20261010/cg_makkato_arrive_01` | `13165270b3f09d76712412e97d9a8989` | 592392 |
| `docs/00_看板与总览/待办清单_20260915.md.bak_20261009_merge` | `docs/00_看板与总览/待办清单_20260915.md` | `e09a0a95272b4f9efaacc73d1102d2d0` | 138125 |
| `docs/00_看板与总览/批次4收口与P1裁定建议_20261001.md.bak_20261007_lead_zeroadd` | `docs/00_看板与总览/批次4收口与P1裁定建议_20261001.md` | `f9554ed8a353760a5d91eaceedb5016d` | 32635 |
| `docs/00_看板与总览/有翼之暗_开发要求_20261010.md.bak_v129` | `docs/00_看板与总览/有翼之暗_开发要求_20261010.md` | `3fabc79ba8eb2da3084493ceb6dcd89a` | 102546 |
| `docs/00_看板与总览/零分母术语调查与红线分类表改写建议_20261010.md.bak` | `docs/00_看板与总览/零分母术语调查与红线分类表改写建议_20261010.md` | `ca4b0f9bce43c2b72bb72f27e0e4b7d8` | 9320 |
| `docs/02_系统设计/DLC_多结局分支系统设计_20260921.md.bak_b3f_20261010_183033` | `docs/02_系统设计/DLC_多结局分支系统设计_20260921.md` | `fa7c2120a4b16d51f00b518b38eadabc` | 14303 |
| `docs/02_系统设计/L5重演系统设计方案_20260914.md.bak_b3b_20261010_183114` | `docs/02_系统设计/L5重演系统设计方案_20260914.md` | `80d9a7e884789bd1e80378593882ee72` | 10101 |
| `docs/02_系统设计/P8-P12_并列解答详述_20260925.md.bak_b3b_20261010_183114` | `docs/02_系统设计/P8-P12_并列解答详述_20260925.md` | `4b64a125038196f4869aef68d6801846` | 19638 |
| `docs/02_系统设计/三类AVG玩法借鉴与落地清单_20260918.md.bak_b3b_20261010_183114` | `docs/02_系统设计/三类AVG玩法借鉴与落地清单_20260918.md` | `0fd58222e850c84c01aa08cd094c7ecd` | 45197 |
| `docs/02_系统设计/元层提示UI_你正在被谁嫁祸_设计规格_20261001.md.bak_20261020_mirror_note` | `docs/02_系统设计/元层提示UI_你正在被谁嫁祸_设计规格_20261001.md` | `3ab5e077d4122dccdd5f6bdadb1c5bdd` | 51918 |
| `docs/02_系统设计/剧本杀借鉴_可落地规格_说与不说_20261012.md.bak_35gp_fix_20261013` | `docs/02_系统设计/剧本杀借鉴_可落地规格_说与不说_20261012.md` | `28125dd0287c62971b9a4ff66d2dcf1e` | 42620 |
| `docs/02_系统设计/剧本杀借鉴_可落地规格_说与不说_20261012.md.bak_trustno_20261014` | `docs/02_系统设计/剧本杀借鉴_可落地规格_说与不说_20261012.md` | `d33d287fee487b6223d96f0d79c05520` | 53722 |
| `docs/02_系统设计/剧本杀推理本恐怖本_借鉴设计_裁定_20261012.md.bak_trustno_20261014` | `docs/02_系统设计/剧本杀推理本恐怖本_借鉴设计_裁定_20261012.md` | `0b474a3546ab03264028990ecf45e378` | 57726 |
| `docs/02_系统设计/圣经概念迁移_执笔者改叙述者_方案_20261010.md.bak_b3d_20261010_183247` | `docs/02_系统设计/圣经概念迁移_执笔者改叙述者_方案_20261010.md` | `1126c4510a0f6eb49cca34687ec12272` | 6174 |
| `docs/02_系统设计/推理游戏借鉴机制总报告.md.bak_20261013_receiptnote` | `docs/02_系统设计/推理游戏借鉴机制总报告.md` | `707950f3927d59444c93022411010ccc` | 364465 |
| `docs/02_系统设计/推理游戏借鉴机制总报告.md.bak_20261016_tail` | `docs/02_系统设计/推理游戏借鉴机制总报告.md` | `14f1f6cbbcca017bbf0929cbad33d404` | 365132 |
| `docs/02_系统设计/推理游戏借鉴机制总报告.md.bak_rep_20261010_234302` | `docs/02_系统设计/推理游戏借鉴机制总报告.md` | `7615685e60b7539bb7c544253ab69309` | 352096 |
| `docs/02_系统设计/新交互可行性调查报告_思维内阁复活路径_20261010.md.bak` | `docs/02_系统设计/新交互可行性调查报告_思维内阁复活路径_20261010.md` | `dd998be1c6d95c1694f15cdd31debcd6` | 10600 |
| `docs/02_系统设计/档案页_解答证明内联区_数据与设计准备_20261009.md.bak_20261009_hs` | `docs/02_系统设计/档案页_解答证明内联区_数据与设计准备_20261009.md` | `1009bb900fbe8793345b3389e2a95a5b` | 12217 |
| `docs/02_系统设计/演绎系统设计方案_20260914.md.bak_b3b_20261010_183114` | `docs/02_系统设计/演绎系统设计方案_20260914.md` | `86ef55f0d1a4a2ae905998f5c0536e5f` | 11619 |
| `docs/03_质检与审计/Bug报告_U系列挂载错位_20261006.md.bak_20261006_qa007` | `docs/03_质检与审计/Bug报告_U系列挂载错位_20261006.md` | `ac18959170b59a7e92b14fab6e9652df` | 20078 |
| `docs/03_质检与审计/E系结局统一核对_20260915.md.bak_b3_20261010_182953` | `docs/03_质检与审计/E系结局统一核对_20260915.md` | `ce2cd15497a77608598eff9d37f18ea7` | 11989 |
| `docs/03_质检与审计/U128-U131正文现象层收敛_复核说明_20261007.md.bak_20261007_flip` | `docs/03_质检与审计/U128-U131正文现象层收敛_复核说明_20261007.md` | `bec5687fd125d19d5660b8f87078e08a` | 10427 |
| `docs/03_质检与审计/三点裁定研究报告_20261010.md.bak` | `docs/03_质检与审计/三点裁定研究报告_20261010.md` | `494d03db8bd8a2d749d8ac5cde99a79c` | 10103 |
| `docs/03_质检与审计/五条规则审计报告_20260922.md.bak_35eg` | `docs/03_质检与审计/五条规则审计报告_20260922.md` | `b6c98c5bf5cff06e768f2afa05ee8ae7` | 49186 |
| `docs/03_质检与审计/剧情场景覆盖审计_20260915.md.bak_b3b_20261010_183114` | `docs/03_质检与审计/剧情场景覆盖审计_20260915.md` | `65711ee14332372f5cfe3c56c53d683c` | 12289 |
| `docs/03_质检与审计/四不准则全库扫描报告_20261007.md.bak_b3d_20261010_183247` | `docs/03_质检与审计/四不准则全库扫描报告_20261007.md` | `00a3d90d0d43d78935197017f66ab2e9` | 10172 |
| `docs/03_质检与审计/四文档一致性审计报告_20260911.md.bak_b3_20261010_182953` | `docs/03_质检与审计/四文档一致性审计报告_20260911.md` | `069fe347af0f187088d2caf7dc62d34e` | 28614 |
| `docs/03_质检与审计/终局验收_qa007批次_20261007.md.bak_20261007_flip` | `docs/03_质检与审计/终局验收_qa007批次_20261007.md` | `98513294e3d545562f3391a98de0b9e6` | 20858 |
| `docs/03_质检与审计/阶段8_反推验证报告_20260922.md.bak_b3d_20261010_183247` | `docs/03_质检与审计/阶段8_反推验证报告_20260922.md` | `68e7036f5955863d01a625b3f1aeadc9` | 31754 |
| `docs/03_质检与审计/零分母剩余10处调查报告_20261010.md.bak` | `docs/03_质检与审计/零分母剩余10处调查报告_20261010.md` | `fa43a1959b2a3ea590dbae24931e1935` | 7326 |
| `docs/04_CG与美术/CG缺口与外发说明_总览_20260915.md.bak_20261010_003955_rowfix` | `docs/04_CG与美术/CG缺口与外发说明_总览_20260915.md` | `c1999297fd886ffcf31c4e557d1e918f` | 26174 |
| `generated-images/awakening_bg_20261003/_audio/_iter_bak/bgm_awakening.flac.bak_20261003_eva` | `generated-images/awakening_bg_20261003/_audio/_iter_bak/bgm_awakening.flac` | `ec3934efc4a5a878984d19395abea2a5` | 4149920 |
| `generated-images/awakening_bg_20261003/_audio/_iter_bak/bgm_awakening.ogg.bak_20261003_eva` | `generated-images/awakening_bg_20261003/_audio/_iter_bak/bgm_awakening.ogg` | `b3eaec0d64ccb66d8fa29549fe4292ee` | 484800 |
| `generated-images/awakening_bg_20261003/_audio/_iter_bak/bgm_meta_space.ogg.bak_20261003_eva` | `generated-images/awakening_bg_20261003/_audio/_iter_bak/bgm_meta_space.ogg` | `02d35b29cd0c7d9e3e73af2dce9b6069` | 525494 |
| `generated-images/awakening_bg_20261003/_audio/_iter_bak/sfx_distortion.ogg.bak_20261003_eva` | `generated-images/awakening_bg_20261003/_audio/_iter_bak/sfx_distortion.ogg` | `205573e3e1fcc857949f76364c3aa003` | 18760 |
| `generated-images/awakening_bg_20261003/_audio/_iter_bak/sfx_glass_shatter.ogg.bak_20261003_eva` | `generated-images/awakening_bg_20261003/_audio/_iter_bak/sfx_glass_shatter.ogg` | `8a9f8bbed0bab49cfc590c95984f9008` | 15543 |
| `generated-images/awakening_bg_20261003/_audio/_iter_bak/sfx_revelation.ogg.bak_20261003_eva` | `generated-images/awakening_bg_20261003/_audio/_iter_bak/sfx_revelation.ogg` | `10f9a097fc057c8545e99f144ea89cc7` | 13566 |
| `脚本/世界观/有翼之暗_世界观设定集.md.bak_b3d_20261010_183247` | `脚本/世界观/有翼之暗_世界观设定集.md` | `922d039e7214d7a41bd7ed6c17ce3173` | 85939 |
| `脚本/主线大纲/有翼之暗_主线大纲.md.bak_b3d_20261010_183247` | `脚本/主线大纲/有翼之暗_主线大纲.md` | `64e6c7dd8125a599fd8a4d4bb6e4b578` | 17575 |
| `脚本/伏笔/有翼之暗_伏笔全清单.md.bak_b3e_20261010_183310` | `脚本/伏笔/有翼之暗_伏笔全清单.md` | `97596320c48f481303b3b588e9af9941` | 32678 |
| `脚本/信息投放表/有翼之暗_信息投放表.md.bak_sb_20261010_191733` | `脚本/信息投放表/有翼之暗_信息投放表.md` | `b53e6d78f99eb027fed9e5a3906130ed` | 190683 |
| `脚本/分支图/有翼之暗_状态机设计_阶段5_20260913.md.bak_b3d_20261010_183247` | `脚本/分支图/有翼之暗_状态机设计_阶段5_20260913.md` | `46fcba0b57a3d0b1c8eadfd78965eefa` | 13693 |
| `脚本/剧本/拆分全景表.md.bak_sb_20261010_191733` | `脚本/剧本/拆分全景表.md` | `191eb2615a2af6db70fd32d8168016eb` | 7492 |
| `脚本/剧本/拆分全景表_ch02.md.bak_sb_20261010_191733` | `脚本/剧本/拆分全景表_ch02.md` | `1c312c21587004094dc67c645ed849b7` | 7520 |
| `脚本/嫌疑人矩阵/有翼之暗_嫌疑人矩阵_设计稿.md.bak_uid_20261011_032454` | `脚本/嫌疑人矩阵/有翼之暗_嫌疑人矩阵_设计稿.md` | `6b19e255a80f6f118216f6ea05d9ba03` | 162105 |
| `脚本/真相圣经/动机补给方案_20260910.md.bak_b3_20261010_182645` | `脚本/真相圣经/动机补给方案_20260910.md` | `ba5d0e7f549fe8c5ee1562a4b275a3ad` | 53562 |
| `脚本/真相圣经/有翼之暗_L5推理合理性审查.md.bak_b3_20261010_182645` | `脚本/真相圣经/有翼之暗_L5推理合理性审查.md` | `ba4823c525af2890eb58c8c52c6bc756` | 12525 |
| `脚本/真相圣经/有翼之暗_L6第六层穷举.md.bak_b3_20261010_182645` | `脚本/真相圣经/有翼之暗_L6第六层穷举.md` | `775c0b0e08ca850da83e3fcdb694c296` | 13708 |
| `脚本/真相圣经/有翼之暗_U-2现象与手法层穷举.md.bak_slopfix_20261012` | `脚本/真相圣经/有翼之暗_U-2现象与手法层穷举.md` | `d8085be2834698709d71d508654cd5a0` | 22357 |
| `脚本/真相圣经/有翼之暗_U-3现象与手法层穷举.md.bak_f9fix_20261013` | `脚本/真相圣经/有翼之暗_U-3现象与手法层穷举.md` | `5651c270ca438ca39ad3a06b983f2350` | 17286 |
| `脚本/真相圣经/有翼之暗_伪解答库_A系列.md.bak_20261009_fix` | `脚本/真相圣经/有翼之暗_伪解答库_A系列.md` | `f8efb9073ecc8f332e26ac1f20dbff0f` | 35103 |
| `脚本/真相圣经/有翼之暗_真相圣经_开发版.md.bak_sb2_20261010_191834` | `脚本/真相圣经/有翼之暗_真相圣经_开发版.md` | `70373868b28b0dc39097c185e280c4d1` | 1362630 |
| `脚本/真相圣经/现象层解答穷举_20260910.md.bak_b3_20261010_182645` | `脚本/真相圣经/现象层解答穷举_20260910.md` | `ab033f220db591567ea0010d4af56dc7` | 19247 |
| `脚本/真相圣经/真相圣经_形式化规范.md.bak_fmt` | `脚本/真相圣经/真相圣经_形式化规范.md` | `d02e7d9fa287a6e6ab41666cdc06c98f` | 79823 |
| `脚本/结局矩阵/有翼之暗_结局矩阵.md.bak_35ea` | `脚本/结局矩阵/有翼之暗_结局矩阵.md` | `f84c8357c4d56eef75e8a4e32022e2b8` | 56018 |
| `脚本/角色设定/有翼之暗_角色设定集.md.bak_b3_20261010_182645` | `脚本/角色设定/有翼之暗_角色设定集.md` | `62cd4679c106cb08834a1ca94656a54c` | 122864 |

## 体量

- 件数：90（备份件）＋ 2 个 manifest ＋ 本 README ＝ 93 件
- 备份件合计：10,765,033 字节（10.27 MB）
- 目录合计：11,084,943 字节（10.57 MB）
- ⛔ 超 §六.6「<10 MB 才入库」门槛（按备份件 10.27 MB 计）⇒ 建议按
  2026-10-29 先例（`tools/_rollback_fringefix_src_20261025/`）处理：
  **本地保留、不入库**，并在 `.gitignore` 加**只针对本目录**的规则
  （⛔ 别写成 `tools/_rollback_*/`：那会把小批次也挡在库外）。
  ⚠️ 但本目录是那 89 件的**全仓最后一份**（上表取证）⇒ 若不入库，
  跨机器/新克隆就取不回来 ⇒ **入库与否请主人裁定**（两种都有代价）。

