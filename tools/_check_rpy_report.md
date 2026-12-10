# check_rpy 报告（自动生成）
> 目标：`YYZA/game`
> 口径：静态启发式（见 tools/check_rpy.py 顶部边界说明）

| 级别 | 数 |
|---|---|
| 🔴 FATAL | 0 |
| 🟠 WARN | 17 |
| 🟡 INFO | 5 |

## 🔴 致命（阻断提交）（0）
- 无

## 🟠 警告（17）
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
- **[C-05]** `YYZA/game/data/solution_proofs.rpy`:171 出现 x/y 形式分母：symbols={"S": "苍鸦＝死神、重解有马案", "C": "S 只处理 1/11 案（覆盖率）"},
- **[C-05]** `YYZA/game/data/unit_combinations.rpy`:128 出现 x/y 形式分母：hits.append("【共犯穷举·结构知识】二人组: %d/45 满覆盖; 三人组: %d/120 满覆盖 (rob

## 🟡 提示（5）
- **[C-02]** 同一 ID 在多个 passage 被写入：H30 → ['d1s06_case', 'd3_micro_expression_test']
- **[C-02]** 同一 ID 在多个 passage 被写入：R22 → ['_search_probe_label', 'ch10_l4_rest_a']
- **[C-02]** 同一 ID 在多个 passage 被写入：R23 → ['_search_probe_label', 'ch3_final_scene']
- **[C-04]** 未见 record_blank() 调用，跳过强度检查
- **[C-06]** `YYZA/game/_search_probe.rpy`:282 has() 引用了未定义的 flag：V20（探针设计内·验证 C-06 行为）
