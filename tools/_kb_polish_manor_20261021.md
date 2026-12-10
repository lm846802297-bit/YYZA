## 一、密室庄剧本打磨Ⅰ｜段界「消化·回指」旁白 7 处 18 行（manor.rpy 3382→3400）

**任务来源**：密室庄主线剧本打磨（总方针 ③「允许对剧本与剧情作一定程度的修改」）。对象＝`YYZA/game/script/manor.rpy` 的 `ch3_secret_manor_queen`（第三后期密室对局，七段论证：第五处伤 → 封闭层 → 时间窗 → 排除链 → 伪证假设 → 操控假设 → 第三后期奎因）。

**问题（两处）**：① 七个论证段之间几乎无旁白过渡，读者要一口气连吃七段密集推理，段界缺少「消化＋回指」的呼吸；② 立绘挂点「在位未接线」——`spr_makkato_01_de`（收起傲慢）差分已在盘，但全文件零 `show`（表情写进 `sprite_fit` 表 ≠ 画面职能兑现）。

**做什么**：`tools/_polish_manor.py`（新建一次性脚本，锚点断言＋dry-run＋精确插入行校验）经 `wb_io.write_checked` 落盘，**＋18 行／0 删除**，⛔ 未改任何一句台词、未动任何 voice 调用与时序。

| # | 新行号 | 插入旁白（要点） | 兑现的画面职能 |
| --- | --- | --- | --- |
| ① | 1974–1975 | 那栋楼的死者躺在四楼理科准备室／这栋房子的死者在地窖（石墙·吊灯） | 段界·两案现场并置，替读者分清「抄些什么」 |
| ② | 2033–2035 | 第五处伤是门替他盖的章／床、杯子、脚印一样都不多／地窖里却多出来一具 | 段 1 收束回指（物证的「不缺」与「多出来」） |
| ③ | 2055–2056 | 他给那栋楼请了个证人：广播＋四点整动画／这栋房子也有证人——地窖里某人手腕上的表，指针还在走 | 封闭层对位（广播时钟 ⟷ 手表），不越过现象层 |
| ④ | 2180–2181 | 那十分钟一钉，每个名字后面都跟着一串行踪／而这一位，连个名字也没有 | 时间窗→排除链的过渡（第一次点出「无名者」只作为**行踪缺口**） |
| ⑤ | 2298–2299 | 第一遍划掉的他要重算一次／我口袋里那本手帐，从头到尾，一个字也没有 | 排除链→伪证假设（手帐空白＝主角的私有记号，非答案） |
| ⑥ | 2376–2377 | 窗外的稿纸一直在半空里打转／转了很久，没有一张落地 | 伪证假设→操控假设（稿纸＝纸上的案子，悬而不落） |
| ⑦ | 2429–2433 | `show expression spr_fit_alpha("spr_makkato_01_de") as spr_m at sprite_left` ＋ `pause 1.0` ＋「他讲完的那个案子，最后一页写着没有凶手／翻过去是空白／而这栋房子不在纸上」 | 立绘「在位未接线」消盲＋操控假设→第三后期奎因的转场 |

**校验（四道，实测读数）**：

| 项 | 命令 | 读数 |
| --- | --- | --- |
| 落盘 | `_polish_manor.py --apply` | `3382 -> 3400（+18）`｜CRLF 0→0｜裸 LF 3382→3400｜`git diff --numstat = 18 0` |
| 文风 | `check_my_text_style.py --base 7713d2d` | PASS=16 FAIL=0（新增行 31,892 字；NPC 1919／NAR 5463） |
| AI 味 | `check_ai_slop_style.py` | ✅ 零命中（受检 21,810 条） |
| 零分母 | `check_zero_denominator.py` | rc=0（2 项＝既有登记豁免，非新增） |
| 语法 | `renpy.exe "YYZA" lint` | ✅ `Ren'Py 8.5.3.26051504 lint report, generated at: Wed Oct 21 21:49:40 2026`，0 error（15,308 dialogue blocks／270 menus／1,651 images／217 screens），零 traceback |
| 真机 | `renpy.exe YYZA run --warp script/manor.rpy:{1974,2299,2429}` ×3 | 全 rc=124（超时杀进程＝预期）／**零 traceback** —— 三处新旁白与新 `show` 均无运行期异常 |
| 图名 | `check_image_defined.py` | 扫描 919 处 show/scene，**0 强候选／0 弱候选** |
| 生成物 | `check_gen_drift.py` | ✅ 无漂移 10／有漂移 0／缺失 0 |
| 基线 | `python tools/_verify_progress_doc.py` | **manor.rpy 3382→3400**（含对账备注）⇒ ✅ 零漂移 |
| 全量 | `run_checks.py --quiet`（119 个） | **117 PASS／1 REVIEW／1 FAIL**（43.2s） |

**门禁红灯归因（非本批）**：唯一 FAIL＝`check_gate_controls.py`（②③⑤⑥），因**并行会话**新增的 `check_journal_flip_static.py` 的对照件叫 `ctrl_check_journal_flip_static.py`，而 `ctrl_for()` 规则要求 `ctrl_journal_flip_static.py` ⇒ 覆盖数 86/87、missing=1（复跑确认与 `manor.rpy`／`_verify_progress_doc.py` 改动无关）；REVIEW＝`check_ctrl_encoding_guard.py` 报同一对照件「缺 stderr」。⛔ 未动他人文件（另一并行会话同日同结论：「未动他人文件，待对方改命名后复跑」）。

**留痕**：`YYZA/game/script/manor.rpy`（+18 行）｜`tools/_verify_progress_doc.py`（manor 基线 3382→3400，`.bak_baselinemanor_20261021`）｜`tools/_polish_manor.py`（一次性脚本，`tools/_*.py` 本地态不入库）。
