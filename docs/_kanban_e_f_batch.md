## <auto>、E 批麦卡托语音补完＋F 批密室庄沉默档（本会话）

### 一、E 批：麦卡托 40 句无配音台词补 voice 挂点 + CSV + 重录

**依据**：§16 第 6 条语音顺序红线（文本过器 → 同步 CSV → 删 wav → 合成 → 转码）＋ 主人裁定「按你建议做」（给无配音台词补挂点并重录）。

**改动文件**：
- `YYZA/game/script/manor.rpy`：补 40 处 `$ renpy.music.play("audio/voice/makkato/makkato_NNN.ogg", channel="voice", loop=False)` 挂点；行数 3783→3823（+40）。4 句复用已有 out_name（223/196/301/498），36 句分配新号 576–611。
- `C:\yyza_tts\scripts\makkato_all_lines.csv`：追加 36 条（out_name=makkato_576..611，编号连续，CRLF），CSV 总行数 611。
- `outputs/audio/voice_makkato/full/makkato_576..611.wav`：36 个 wav 合成成功（0 失败，`failed.txt` 无记录）。
- `YYZA/game/audio/voice/makkato/makkato_576..611.ogg`：36 个 ogg 转码入游戏目录，规格 `vorbis, 22050 Hz, mono`——与既有旧 ogg（183/300/508）完全一致。

**验证**：
- 文本过器 `check_my_text_style.py` PASS=18/FAIL=0；`check_ai_slop_style.py` 零命中；`check_zero_denominator.py` rc=0。
- `renpy.exe lint` rc=0 + 有 `lint report, generated at:` 行。
- 合成产物 mtime：wav 最晚 02:14:04 / ogg 最早 02:14:58，全部晚于合成起点 01:56。
- manor 无配音句清零（voice 挂点总数 387，含 E 批新加 36 + F 批 0）。

### 二、F 批：choice1/choice2 加沉默第三档（主人 opt_A）

**依据**：主人 opt_A「choice2 沉默档复用挣扎终局文案 + 加极简沉默旁白」。

**改动**：
- choice1（L~1700 附近）沉默档 → 一句极简旁白 → `_manor_path = "agree"`（沿用默认）→ `jump ch3_secret_manor_queen`
- choice2（L~3248）沉默档 → 一句极简旁白 → `_manor_seal_choice = "struggle"` → `jump ch3_secret_manor_end_struggle`（复用挣扎终局）
- 两档 ⛔ 零记账键（不进手帐、不调风格标记）⇒ `check_plan_deployed` 地板与对照期望不动；C16 密室庄独立不回流主线；C17 不点破真相；C3 零分母（沉默不提示「还差什么」）。

**验证**：
- `check_my_text_style.py` PASS（新增旁白零违规）；`check_ai_slop_style.py` 零命中；`check_zero_denominator.py` rc=0；`renpy lint` rc=0。
- manor 行数 3823→3836（+13：choice1 +1 voice +4 结构行 / choice2 +1 voice +4 结构行 + 空行；具体 +13 行为结构行总和）。
- `_verify_progress_doc.py` manor 基线已回填 3823→3836（§16·1，判据 35lu，带日期沿革注）。

### 三、回归读数（收尾时点）

`tools/run_checks.py --quiet --gate-only` = **6 个门禁 FAIL**，全部归并行会话在途：
- `check_branches_reread.py`（n3_branch_errand，16.5h 前改过）
- `check_spr_alpha_present.py`（透明底泛洪）
- `check_head_clone_exempt.py`（豁免表过期）
- `check_staged_scope.py`（并行会话暂存项）
- `_verify_progress_doc.py` 4 处漂移（d1_arrival 1230→1240、BG 155→156、d5_makkato R17 行号漂移）

**归属判据**：本批实际改动仅 `manor.rpy`（+13 F批）+ `_verify_progress_doc.py`（基线回填），全部独立门禁绿。其余红灯文件 `git diff --numstat HEAD` 显示为 0（非本批改动）⇒ 按 35fv/35ik 归并行会话，不代改、不代提交。

### 四、遗留待办

- **鸦DLC剩余章**：扫剩余 21 章找独立结局缝（`reachability-audit` 归口）——下一项。
- **提交**：manor.rpy（E 批挂点 + F 批沉默档）+ `_verify_progress_doc.py`（基线回填）+ 36 个 ogg（新增 audio/voice/makkato/makkato_576..611.ogg）显式路径提交，CSV 在 `C:\yyza_tts\` 不在 git 仓不入。
- **备份清理**：`manor.rpy.bak_evoice`／`CSV.bak_evoice`（事故救生索，7 天后清）。
