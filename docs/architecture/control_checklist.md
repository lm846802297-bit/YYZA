# 控制清单 · Phase 3 → Phase 4 门控

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`文档地图_20260918.md` ｜ `ADR-008_包体积门控重设.md` ｜ `main.md`


- **版本**：v2.0（2026-09-12）
- **性质**：**本文件显式 supersede** `docs/architecture/控制清单.md` v0.1（Phase 3 Round 1, 13.7KB）
- **负责人**：程基岩（engineering-lead）

---

## 一、ADR 落盘前检查（每条 ADR 3–4 项）

### 1.1 ADR-005 · 字体方案
- [ ] `fonts/OFL.txt` 存在（SIL OFL 1.1 原文，208 行）
- [ ] 包体积门控已取消（2026-09-12 主人裁定，ADR-008 §10；仅记录）
- [ ] Serif 加载失败回退 Sans 已测（Ren'Py 原生行为）
- [ ] `about.rpy` 追加字体致谢段（Source Han Sans / Source Han Serif + SIL OFL 出处）
- [ ] `gui.rpy` 追加 3 字体别名（`nameplate_font` / `tracing_font` / `chapter_font`），`text_font` 保持不变
- [ ] `preferences.text_size_scale` 三档接口（0.5 / 1.0 / 1.5）

### 1.2 ADR-006 · 色盲模式
- [ ] 4 类交互点全覆盖（选择按钮 / 证据分类 / 结局标记 / F.7）
- [ ] `preferences.colorblind` 开关可切换（默认 False）
- [ ] 符号不遮挡原有信息（前置 1 字符宽）
- [ ] 50% 字号缩放下符号不重叠（Phase 4 视觉验收）
- [ ] 100% / 150% 字号缩放下符号 + 文字排版无溢出
- [ ] `preferences.colorblind=False` 下所有符号消失，UI 与默认完全一致
- [ ] `data/colorblind_symbols.rpy` 定义 6 符号映射（●◆▲○□△）
- [ ] 黑影三态颜色不受开关影响（视觉验证）

### 1.3 ADR-007 · 存档与周目系统
- [ ] persistent 键名与 ADR-004 无冲突（`week_ever_reached` / `locked_features` 是新增键）
- [ ] 存档 / 读档 roundtrip 测试（新存档 → 达成结局 → 新开存档 → 验证 persistent 保留）
- [ ] `week_ever_reached` 跨存档持久验证
- [ ] migration 脚本模板就绪（Phase 4 首个周目触发 PR 附）
- [ ] `systems/week.rpy` 新增（约 30 行）
- [ ] `ch01_start` label 开头插入 3 行触发点

---

## 二、Phase 3 → Phase 4 门控（硬门，缺一不进 Phase 4）

**状态（2026-09-12 03:45 实测）：9/9 PASS ✅ → 门控放行**

- [x] **3 条新 ADR（005 / 006 / 007）全部标 Accepted**（架构评审.md §二：005 PASS / 006 CONCERNS 可接受 / 007 PASS）
- [x] **`renpy lint` FATAL = 0**（实测 2026-09-12 03:45，469 dialogue blocks / 11 menus / 740 images / 29 screens，0 错）
- [x] **`launch_test.py` 20s 无新 `errors.txt`**（实测：启动成功，20s 未崩溃）
- [x] **`audit_dupes.py` 无重复 screen / style / function**（报告的"重复"全部是 Ren'Py 官方模板 `screens.rpy` 的 touch variant + 样式兼容段，非项目代码，判定 PASS）
- [x] **`check_rpy.py` 基线**（实测 FATAL 0 / WARN 2 / INFO 1，净改善）：
  - C-13 终局文案硬编码已消失（ch03 尾声重构成果）
  - 新增 2 条 C-05 均为工具误报（`variables.rpy:65` 注释 `（1/2/3）`、`images_spr.rpy:14` 代码 `1057.0/1400.0`），非玩家可见文案，不阻塞
- [x] **`design/art-bible/_废弃文档索引.md` 已建**（含 v3.2 §1 黑影规格作废标记）
- [x] **主人对 5 项开放问题表态**（2026-09-12：Q1 不恢复 / Q2 部分 Serif / Q3 4 交互点 / Q4 LICENSE 打包 / Q5 方案 B，全部按推荐落地）
- [x] **主架构 `main.md` v2.0 已落盘**（supersede v0.1，274 行）
- [x] **架构评审 `架构评审.md` 已落盘**（181 行，逐 ADR 判定 + 交叉一致性 + 开放问题表）

---

## 三、CI 检查项

| 检查 | 工具 | 触发时机 | 硬门阈值 |
|---|---|---|---|
| 语法 / 静态检查 | `renpy lint` | 每次 PR | FATAL = 0 |
| 启动测试 | `launch_test.py` | 每次 PR + Phase 4 每 commit | 20s 无新 errors.txt |
| 重复检查 | `audit_dupes.py` | 每次 PR | 无重复 |
| 基线维持 | `check_rpy.py` | 每次 PR | FATAL 0 / WARN 2 / INFO 1（2 条 WARN 均为 C-05 工具误报，净改善） |
| 包体积 | `audit_asset_size.py` | Phase 4 结束前 | 总包仅记录、无硬门（ADR-008 §10） |

---

## 四、Phase 4 制作检查表（Serif 具体使用位置）

> 追认 ADR-005 §3.2 + art-bible v3 §3.3 + 主架构 §9

- [ ] 角色名牌 style（`who` 前缀）→ **Serif Regular 20–22 px**（`gui.rpy`）
- [ ] 追记浮层文字（`visible_annotations`）→ **Serif Light 22–26 px**（`systems/notebook.rpy`）
- [ ] 章节页标题 → **Serif Light 22–26 px**（`ch01/02/03.rpy`）
- [ ] 尾声卷标题 → **Serif Light 22–26 px**（`epilogue.rpy`）
- [ ] 关于页 / 制作人员名单标题 → **Serif Regular 20 px**（`gui.rpy` / `about.rpy`）
- [ ] 字号缩放接口 `preferences.text_size_scale` 三档（50 / 100 / 150%）
- [ ] Serif 加载失败回退 Sans（Ren'Py 原生行为，无需代码）
- [ ] OFL.txt 随包发布 + about.rpy 追加字体致谢段

---

## 五、Phase 4 制作检查表（色盲符号）

> 追认 ADR-006 §3

- [ ] `data/colorblind_symbols.rpy` 新增（约 20 行）
- [ ] `gui.rpy` menu 选项 style 前置符号（● ◆ ▲ 按顺序）
- [ ] `systems/notebook.rpy` 三处叠加符号（页签 / 详情 / 时间轴）
- [ ] `preferences.colorblind` 布尔开关（默认 False）
- [ ] 设置面板"色盲辅助"开关
- [ ] 4 类交互点全覆盖（选择按钮 / 证据分类 / 结局标记 / F.7）
- [ ] 色盲符号随字号缩放，50% 档（12px）仍可辨（ADR-006 §7 / main.md §9.2）
- [ ] 色盲模式下 F.7 记号符号色为 `#e8cf9a`（12.4:1）；关闭时恢复 `#555555`（ADR-006 §3.4 例外）

---

## 六、Phase 4 制作检查表（周目系统）

> 追认 ADR-007 §3

- [ ] `data/variables.rpy` 追加 3 行 persistent 初始化（`week_ever_reached` / `locked_features`）
- [ ] `systems/week.rpy` 新增（约 30 行）
- [ ] `ch01_start` label 开头插入 3 行触发点
- [ ] `ending_screen` 调用 `record_ending_reached(ending_id, week)`
- [ ] 存档 / 读档 roundtrip 测试
- [ ] migration 脚本模板（Phase 4 首个周目触发 PR 附）

---

## 七、Phase 4 尾声双线融合检查（Round 3 方案 C）

> 追认 GDD-07 + 主架构 §2 尾声层

- [ ] `systems/epilogue_dual.rpy` 实现双线叙事（主角 ↔ 香月视角）
- [ ] `epilogue.rpy` 章节接入
- [ ] 黑影 character **不恢复**（Q1 已拍板）
- [ ] `data/characters.rpy` **不改动**（黑影已删）
- [ ] 卷标题使用 Serif Light 22–26 px（ADR-005 §3.2）

---

## 八、CI 输出格式约定

- `check_rpy.py` 输出必须包含 FATAL / WARN / INFO 三级计数
- `launch_test.py` 输出必须包含启动耗时 + errors.txt diff
- `audit_dupes.py` 输出必须列出重复项（若有）
- `audit_asset_size.py` 输出必须列出各分类体积 + 剩余余量

---

## 九、与 v0.1 控制清单差异

| 项 | v0.1（控制清单.md） | v2.0（本文件） |
|---|---|---|
| ADR 覆盖 | ADR-001~004 | ADR-001~007（新增 005/006/007） |
| 字体检查 | 无 | ADR-005 授权 / 包体积 / 加载回退 |
| 色盲检查 | 无 | ADR-006 4 交互点 / 字号缩放兼容 |
| 周目检查 | 无 | ADR-007 persistent 键 / roundtrip / migration |
| 包体积门控 | 未量化 | 已取消（ADR-008 §10） |
| Serif 使用位置 | 未定义 | 6 处具体清单 |
| 尾声双线 | 未定义 | Round 3 方案 C 检查项 |
| Phase 4 制作表 | 无 | 字体 / 色盲 / 周目 三张分表 |

---

## 十、不做的（铁律）

- ❌ 不修改 ADR-001~004 与旧架构文档（v0.1 保留存档，不删除）
- ❌ 不写任何 .rpy 代码（Phase 4 才落代码）
- ❌ 不 git commit（Phase 3 结束前）
- ❌ 不恢复 black_shadow character（Q1 已拍板）
- ❌ 不修改 A 套 `screens/`（已停用）
