# check_rpy 报告（自动生成）

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`check-report.md` ｜ `check-report-p3.md` ｜ `check-report_20260915b.md`

> 目标：`YYZA/game`
> 口径：静态启发式（见 tools/check_rpy.py 顶部边界说明）

| 级别 | 数 |
|---|---|
| 🔴 FATAL | 0 |
| 🟠 WARN | 8 |
| 🟡 INFO | 3 |

## 🔴 致命（阻断提交）（0）
- 无

## 🟠 警告（8）
- **[C-05]** `YYZA/game/data/variables.rpy`:68 出现 x/y 形式分母：default week_count              = 1       # 周目计数（1/2/3）
- **[C-05]** `YYZA/game/images_spr.rpy`:14 出现 x/y 形式分母：return Transform(img, size=(int(round(h * 1057.0 / 1400.0)),
- **[C-05]** `YYZA/game/screens.rpy`:930 出现 x/y 形式分母：size (520, int(520 * 864 / 1811))
- **[C-10]** `YYZA/game/script/d1b_ch3.rpy`:730 add_clue/add_flag 与触发文本脱节（上方是 jump/scene 等）：hide spr_hiasa
- **[C-10]** `YYZA/game/script/d3_amine.rpy`:822 add_clue/add_flag 与触发文本脱节（上方是 jump/scene 等）：scene bg_hall with dissolve
- **[C-05]** `YYZA/game/systems/mm_cast.rpy`:127 出现『未解锁』（谱系图空位应留白）："""常驻矩阵：未解锁=灰阶剪影；已解锁=彩色压暗（可辨色相）。"""
- **[C-05]** `YYZA/game/systems/mm_cast.rpy`:133 出现『未解锁』（谱系图空位应留白）："""亮起矩阵：已解锁=明亮浮现；未解锁=剪影微亮。"""
- **[C-05]** `YYZA/game/systems/mm_cast.rpy`:142 出现『未解锁』（谱系图空位应留白）："""idle 显示对象：未解锁 = 描边 + 灰剪影；已解锁 = 压暗彩绘。"""

## 🟡 提示（3）
- **[C-02]** 同一 ID 在多个 passage 被写入：H29 → ['d1s04_salon', 'search_ito']
- **[C-02]** 同一 ID 在多个 passage 被写入：H30 → ['ch2_hisae_room', 'd1s06_case', 'd3_interview']
- **[C-04]** 未见 record_blank() 调用，跳过强度检查
