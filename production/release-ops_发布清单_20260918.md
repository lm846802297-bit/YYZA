# 《有翼之暗》release-ops 发布清单（2026-09-18 立）

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`playtest_plan_v2_20260919.md` ｜ `待办清单_20260915.md` ｜ `test_plan.md`


> 用途：QA/发布流程的标准化文档——版本规范、构建步骤、补丁说明模板、发布硬门。
> 依据：开发进度 §五 P3「发布：构建/版本/补丁说明（release-ops 清单）」＋路线图裁定 I1/I2/C-7（版权红线）。
> 状态：🟡 立档待用（项目未到首发；开发期保留 `_test_state_machine.rpy` 等守门员，⛔ 只打包排除不删文件）。

---

## 一、版本号规范（SemVer 简化）

| 段位 | 规则 | 示例 |
|---|---|---|
| x.y.z | 主.次.补丁（修复/新功能/破坏性变更） | 1.0.0 |
| -rcN | 预发布候选（发布前冻结内容后打） | 1.0.0-rc1 |
| -devN | 开发中（不发布，仅存档/交接用） | 0.9.0-dev3 |

- 现状：`options.rpy` `config.version = "0.1.0"`（开发基线，保留至首发冻结）
- 首发：升 `1.0.0`（首版即完整版口径；不搞 0.x 长跑）
- 发布后补丁：修复 → `1.0.1`；新功能 → `1.1.0`
- 同步点：`config.version`（options.rpy:24）＋主菜单版本显示（screens.rpy:1333 自动读 config.version，改一处即可）

## 二、构建步骤（Ren'Py 8.5.3 · distribute）

1. **前置校验**（任一 FAIL 即停）：
   - `renpy.exe <项目目录> lint` → 0 错 0 警
   - `python tools/check_rpy.py` → **FATAL=0**
   - `python tools/_verify_progress_doc.py` → 0 漂移
   - 三周目存档继承实测（`week_ever_reached` 跨档；SaveInheritance 7 字段）→ PASS
   - Playtest 两轮（读过/未读原作分组，重点 N1–N4）→ 无 blocker
2. **打包硬门**（2026-09-18 已落地 `options.rpy` `build.classify`，无需手工删文件）：
   - `game/**_probe.rpy|.rpyc`（10+ 探针：_cg/_char/_end1/_graph/_movie/_nb/_spr_pilot/_stage/_ui_shot/_voice）
   - `game/**_test*.rpy|.rpyc`（`systems/_test_state_machine.rpy`＝init 断言末行 raise——对玩家是启动崩溃，⛔ 必排除）
   - `game/**.rpy.bak*`（带日期后缀的 .bak_2026xxxx，`**.bak` 匹配不到）
   - `game/saves/**`（探针存档/开发痕迹）
   - `game/log.txt`、`log.txt`、`errors.txt`
3. **构建**：Ren'Py launcher → 项目 → Build Distributions（itch.io zip 优先；Steam 未授权不做）
4. **产物验收**：解包检查——⛔ 无探针/存档/日志/`.bak`；`config.version` 正确；启动直达主菜单无 traceback

## 三、补丁说明模板（CHANGELOG 条目）

```markdown
## [x.y.z] - YYYY-MM-DD
### 新增
- ...
### 修复
- ...
### 变更
- ...
### 已知问题
- ...
```

## 四、发布硬门 checklist（合并自开发进度 §五 P3）

- [ ] lint 0 错 0 警 ＋ check_rpy FATAL=0 ＋ 对数 0 漂移
- [ ] 打包硬门（见上 §二-2，已落地代码；发布前再复核一次）
- [ ] 三周目存档继承实测（week_ever_reached 跨档）
- [ ] Playtest 两轮（读过/未读原作分组；重点 N1–N4 与「该不该能推出」）
- [ ] 版本号升 1.0.0 ＋ CHANGELOG 条目
- [ ] 🔴 版权红线（C-7）：同人改编**免费**发布（itch.io 免费档）；⛔ Steam 收费需麻耶雄嵩/新星社授权（未获取前永不做商业发布）

## 五、发布策略备忘

- 平台：itch.io 免费（I2 裁定：完整版跑通后发；商店页/截图/宣传视频现成素材：麦卡托走近序列 WebM＋封面备件待生成）
- 宣传：封面 1 张＋宣传图（AI 管线，P2 备件，存 outputs/ 备而不发）
- 多语言：只做英语且最后一轮（I3 裁定：万行级剧本≈百小时级，UI 字符串先行）
