# check_rpy 报告（自动生成）
> 目标：`YYZA/game`
> 口径：静态启发式（见 tools/check_rpy.py 顶部边界说明）

| 级别 | 数 |
|---|---|
| 🔴 FATAL | 0 |
| 🟠 WARN | 22 |
| 🟡 INFO | 6 |

## 🔴 致命（阻断提交）（0）
- 无

## 🟠 警告（22）
- **[C-05]** `YYZA/game/_p1_probe.rpy`:52 出现『未解锁』（谱系图空位应留白）：_den = _p1_re.findall(r"\d+\s*/\s*\d+", _seg2) + _p1_re.find
- **[C-05]** `YYZA/game/_sg_unlock_probe.rpy`:108 出现『未解锁』（谱系图空位应留白）："未解锁不占位：初始态可见条数(%d) == ALWAYS 条数(%d)"
- **[C-05]** `YYZA/game/_sg_unlock_probe.rpy`:112 出现『未解锁』（谱系图空位应留白）："未解锁不占位：可见条目全部属于 ALWAYS 清单")
- **[C-05]** `YYZA/game/_solution_gallery_probe.rpy`:61 出现『未解锁』（谱系图空位应留白）："未解锁不占位（泄漏 %d 条：%s）" % (len(_sgp_leak), _sgp_leak[:3]))
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:21 出现 x/y 形式分母：'score': '4.5/7',
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:36 出现 x/y 形式分母：'score': '6.5/7',
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:52 出现 x/y 形式分母：'score': '2.5/7',
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:59 出现 x/y 形式分母：'score': '2/7',
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:67 出现 x/y 形式分母：'score': '2.5/7',
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:75 出现 x/y 形式分母：'score': '4.5/7',
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:90 出现 x/y 形式分母：{'layer': 'L1', 'solution': 'Tasujimaro (performance theory)
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:91 出现 x/y 形式分母：{'layer': 'L2', 'solution': 'Kisotsu', 'coverage': 0.21, 'sc
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:92 出现 x/y 形式分母：{'layer': 'L3', 'solution': 'Kirie', 'coverage': 0.29, 'scor
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:93 出现 x/y 形式分母：{'layer': 'L4', 'solution': 'Kuroda (official answer)', 'cov
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:94 出现 x/y 形式分母：{'layer': 'L5', 'solution': 'Kigetsu', 'coverage': 0.64, 'sc
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:95 出现 x/y 形式分母：{'layer': 'L5P4', 'solution': 'segment coverage（P10待核）', 'co
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:100 出现 x/y 形式分母：{'layer': 'L4', 'threshold': 0.36, 'flag_ratio': 'approx 1/3
- **[C-05]** `YYZA/game/data/coverage_matrix.rpy`:101 出现 x/y 形式分母：{'layer': 'L5', 'threshold': 0.64, 'flag_ratio': 'approx 2/3
- **[C-05]** `YYZA/game/data/fill_blank_puzzles.rpy`:160 出现 x/y 形式分母："correct": "0.5", "accept": ["0.5", "0.5小时", "半小时", "半", "1/
- **[C-05]** `YYZA/game/data/solution_proofs.rpy`:259 出现 x/y 形式分母：symbols={"S": "苍鸦＝死神、重解有马案", "C": "S 只处理 1/11 案（覆盖率）"},
- **[C-05]** `YYZA/game/data/solution_proofs.rpy`:264 出现 x/y 形式分母："推翻条件：🔴 只处理 1/11 案",
- **[C-12]** `YYZA/game/script/d7_church.rpy`:1937 Flag 写入缺少编号注释（# [Hxx]/[Rxx]/[Uxx]/[BLANK nn]）

## 🟡 提示（6）
- **[C-02]** 同一 ID 在多个 passage 被写入：H30 → ['d1s06_case', 'd3_micro_expression_test']
- **[C-02]** 同一 ID 在多个 passage 被写入：R22 → ['_search_probe_label', 'ch10_l4_rest_a']
- **[C-02]** 同一 ID 在多个 passage 被写入：R23 → ['_search_probe_label', 'ch3_final_scene']
- **[C-04]** 未见 record_blank() 调用，跳过强度检查
- **[C-04]** DARK_LINES 等级递增 ✅（定义 [1, 3, 6, 10, 15, 20] ／ 使用 6 处）
- **[C-06]** `YYZA/game/_search_probe.rpy`:282 has() 引用了未定义的 flag：V20（探针设计内·验证 C-06 行为）
