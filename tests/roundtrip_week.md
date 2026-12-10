# EP-03 · 周目系统 roundtrip 测试用例（S05）

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`_clearance_week_inheritance_20260919.md`


- **Epic**：EP-03 周目系统 / **ADR-007**（方案 B 混合持久化）
- **引擎**：Ren'Py 8.5.3
- **自动化脚本**：`tests/rt_week_persistent.py`（真机 copy-and-run，17 断言）
- **本轮范围**：S01 / S02 / S03 / S04(ch01) / S05 / S06（不含 S07–S09 密室庄）
- **状态**：函数级真机断言已自动化通过；跨存档/读档交互为半自动（需真机存读档）

---

## 一、用例表（RT-1 … RT-8，源自 EP-03 §五）

| # | 步骤 | 预期 | 覆盖方式 | 状态 |
|---|---|---|---|---|
| RT-1 | 全新安装 → 新存档 A → 通关一周目结局 | `week_ever_reached` 维持 1（一周目不提升）；`achieved_endings` 追加 | **自动**：S02 `record_ending_reached("E1",1)` 后 `week_ever_reached==1` 不上升；ending 入列 | ✅ 自动化通过 |
| RT-2 | 从 A 存档二周目重玩 → 达成二周目结局 | `week_ever_reached=2`；`locked_features["week_2_dual_memory"]=True` | **自动**：S03 `record_ending(2,2)` → dual=True；S02 `record_ending_reached(...,2)` 语义 | ✅ 自动化通过 |
| RT-3 | 通关后**新开存档 B** | B 中 `week_count==1`（当前周目重置）；`week_ever_reached` 仍=2（历史保留） | **半自动**（真机存/读档）：见 §二 步骤 | ⏳ 半自动 |
| RT-4 | B 存档推进到 ch03 尾声 | `_is_w2_or_more=True` → dual_memory 支线可见 | **半自动**：ch01_start 触发点（S04）+ ch03 跳转（本轮不覆盖 ch03 判据） | ⏳ 半自动 |
| RT-5 | 读回 A 存档 | A 上下文完整：`week_count`、`layer`、`collected` 恢复存档时值 | **半自动**（真机存/读档）：见 §二 步骤 | ⏳ 半自动 |
| RT-6 | B 存档达成三周目结局 | `week_ever_reached=3`；`locked_features["week_3_true_ending"]=True` | **自动**：S02 `record_ending_reached("E6",3)` → 两键全 True | ✅ 自动化通过 |
| RT-7 | 三周目后新开 C 存档 | C 中 `_is_w3_or_more=True` → ch3 直跳 final | **半自动**：S04 判据（`persistent.week_ever_reached>=3`）+ ch03 路径（本轮不覆盖 ch03） | ⏳ 半自动 |
| RT-8 | C 存档三周目 N6' 选「不接受」 | 世界崩坏 → E6 → 密室庄 11 label → 终局「接受」 | **依赖 EP03-S07**（密室庄剧本）后执行；本轮 N/A | ⛔ 依赖 S07 |

**关键不变式（自动化覆盖）**：
1. **存档隔离**：`week_count` 为 run state（随存档回退）；`week_ever_reached` 为 persistent（跨存档只升不降）。
   → 自动断言：S02「只升不降」+ S03「缺省 week 取 store.week_count」。
2. **结局再达成幂等**：`achieved_endings` 无重复。
   → 自动断言：S02/S03 幂等（`count==1`、长度不变）。
3. **既有记录逻辑不回归**：`achieved_endings` / `max_layer_ever` 语义不变。
   → 自动断言：S03 `record_ending(2,2)`/`record_ending(5,2)` → `max_layer_ever=5`。

---

## 二、半自动步骤（RT-3 / RT-4 / RT-5 / RT-7，需真机存读档）

> 目的：验证「存档快照 run state、persistent 全局共享」这条 ADR-007 §3.4 的核心路径。
> 前提：先跑一次 `python tests/rt_week_persistent.py` 让 persistent 处于已知状态，
> 或按下方步骤手动构造。调试可在游戏内 `Shift+O` 打开控制台执行 Python。

**RT-3 / RT-5（存档隔离 + 读档回退）**
1. 真机启动 → 控制台置 `persistent.week_ever_reached = 2`、`week_count = 2`。
2. 存档槽 A（save A）。记录：`week_count==2`、`layer`、`collected`。
3. 返回标题（不退出）→ 控制台置 `week_count = 1`（模拟新开）。
4. 存档槽 B（save B）。断言：`week_count==1` 且 `persistent.week_ever_reached==2`（历史保留）。
5. 读回 save A → 断言：`week_count`、`layer`、`collected` 均恢复为 A 存档时值（run state 随档回退）；
   `persistent.week_ever_reached` 仍为 2（persistent 不回退）。

**RT-4 / RT-7（触发点判据）**
1. 控制台置 `persistent.week_ever_reached = 2` → `jump ch01_start` → 断言 `_is_w2_or_more is True`、`_is_w3_or_more is False`。
2. 控制台置 `persistent.week_ever_reached = 3` → 重入 `ch01_start` → 断言两者均 `True`。
3. 新档（`week_ever_reached=1`）→ 断言两者均 `False`（与现状一致，无回归）。
   > 注：ch03 尾声内对 `_is_w2_or_more` 的消费（S04 的 ch03 部分）由后续任务落地，本轮不改 `script/ch03.rpy`。

---

## 三、自动化执行

```
python tests/rt_week_persistent.py     # 退出码 0 = 全 PASS；证据 tests/rt_week_results.txt
```

覆盖矩阵：S01（2 断言）/ S02（8 断言）/ S03（7 断言）= **17 断言**。
