## <auto>、D 勘查回响兑现——`_manor_inspected` 留痕账本在末章转玩家可见文案

**裁定顺序**：B → **D** → E → F → 鸦DLC 剩余章

**改动**（两文件 · commit `4fb08a9e`）
- `YYZA/game/script/manor.rpy`：`ch3_no_answer` 中性回响行（:3706）后、`$ _manor_reconsidered = False`（:3728）前，插 `_manor_echoes` 6 条按 key 兑现块（注释 8 行 + `python:` 块），`del _manor_echoes` 收尾。净 +21 行（3760→3781）。
- `tools/_verify_progress_doc.py`：manor 行数基线 3760→3781，同串前插 D 沿革注（判据 35lu）。

**设计原则**（按 key 存在性而非按数量分档——v5.7 已删 `_manor_seen` 三档阈值）
- C17 系统不得代劳推理：只复述现象（表还在走/雪还倒着落），不说「所以是…」
- C3 零分母：逐条独立、缺失不提示，不显示看过几处/总共几处
- C4 玩家面四不：纯第一人称现象层，无机制词
- C7 现象层不可改：`record_ending(6,3)` 值不动，只加可观察回想
- C16 密室庄独立：只活在密室庄 `ch3_no_answer`（E6），风格不回流主线
- 本块只读 `_manor_inspected` 不往里 append，保留留痕账本语义纯净

**验证**
- `renpy lint`：硬错 0 / 警告 0
- `check_my_text_style.py`：PASS=18 FAIL=0
- `check_ai_slop_style.py`：24238 条零命中
- `_verify_progress_doc.py`：manor.rpy 行数 3781 一致
- 纯 LF（crlf=0）、U+FFFD=0；零 delete、零记账键（plan_deployed 地板/对照期望不动）

**提交方式**：带 pathspec 隔离提交（并行会话 index 19 项在途未夹带）

**已知风险/未覆盖**
- `check_gen_drift`／`_verify_progress_doc` rc=4（d1_arrival +10、BG +1、透明底 +3、d5 R17）＝并行会话在途漂移，归改动者，不代改
- 本批 B 补词同步落地（commit `569d8a4b`）：`week2_cross_contradiction.rpy` 麦卡托保险柜段 4 句补语气词＋修「吗呢」叠用，净 6/6 行
