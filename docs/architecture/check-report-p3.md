# check_rpy 报告（自动生成）

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`check-report.md` ｜ `check-report_20260915b.md` ｜ `check-report_20260915c.md`

> 目标：`YYZA/game`
> 口径：静态启发式（见 tools/check_rpy.py 顶部边界说明）

| 级别 | 数 |
|---|---|
| 🔴 FATAL | 0 |
| 🟠 WARN | 2 |
| 🟡 INFO | 1 |

## 🔴 致命（阻断提交）（0）
- 无

## 🟠 警告（2）
- **[C-05]** `YYZA/game/data/variables.rpy`:65 出现 x/y 形式分母：default week_count              = 1       # 周目计数（1/2/3）
- **[C-05]** `YYZA/game/images_spr.rpy`:14 出现 x/y 形式分母：return Transform(img, size=(int(round(h * 1057.0 / 1400.0)),

## 🟡 提示（1）
- **[C-04]** 未见 record_blank() 调用，跳过强度检查
