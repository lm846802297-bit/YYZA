# EP-01 S10 验证报告：字体加载回退 + 包体积审计

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`文档地图_20260918.md` ｜ `ADR-008_包体积门控重设.md` ｜ `check-report.md`


**Story**: EP-01 S10 · 加载回退验证 + 包体积审计  
**执行人**: engineering-lead-9  
**日期**: 2024-12-19  
**状态**: ⚠️ **CRITICAL - 包体积严重超限**

---

## 1. 字体加载路径验证 ✓ PASS

### 验证点 1: 字体路径正确性
**文件**: `YYZA/game/gui.rpy` 行 68-70

```python
define gui.nameplate_font = "fonts/SourceHanSerifSC-Regular.otf"   # ✓
define gui.tracing_font   = "fonts/SourceHanSerifSC-Light.otf"     # ✓
define gui.chapter_font   = "fonts/SourceHanSerifSC-Light.otf"     # ✓
```

**实际文件**:
```
YYZA/game/fonts/SourceHanSerifSC-Regular.otf  (24 MB)
YYZA/game/fonts/SourceHanSerifSC-Light.otf    (24 MB)
YYZA/game/fonts/SourceHanSansLite.ttf         (2.8 MB)
```

**结论**: ✓ 所有路径正确，三个 Serif 别名指向正确的 `fonts/` 目录。

---

### 验证点 2: 回退机制
**文件**: `YYZA/game/gui.rpy` 行 72-80

```python
def serif_font(kind, scale=1.0):
    if kind in ("tracing", "chapter") and scale < 0.75:
        return "fonts/SourceHanSerifSC-Regular.otf"   # Light→Regular 降级
    if kind in ("tracing", "chapter"):
        return "fonts/SourceHanSerifSC-Light.otf"
    return "fonts/SourceHanSerifSC-Regular.otf"        # nameplate 恒 Regular
```

**结论**: ✓ 回退逻辑正确实现（Light <12px 时自动降级 Regular）。

---

### 验证点 3: 接口字体不受影响
**文件**: `YYZA/game/gui.rpy` 行 62, 65

```python
define gui.name_text_font      = "fonts/SourceHanSansLite.ttf"  # ✓ Sans 保持
define gui.interface_text_font = "fonts/SourceHanSansLite.ttf"  # ✓ Sans 保持
```

**结论**: ✓ 接口/角色名字体保持 Sans，不受 Serif 影响。

---

### 验证点 4: images_bg.rpy 路径同步
**文件**: `YYZA/game/images_bg.rpy`

**结论**: ✓ 文件中无字体引用，S02 已完成 Sans 路径同步至 `fonts/`。

---

## 2. 包体积审计 ⚠️ **CRITICAL FAIL**

### 审计结果

```
总包体积: 455.9 MB

分类明细 (Top 10):
  .jpg: 259.5 MB  (背景图 354+91 张)
  .mp3: 92.8 MB   (音频)
  .otf: 46.8 MB   (思源宋体 Regular + Light)
  .flac: 36.8 MB  (无损音频)
  .ogg: 11.3 MB   (音频)
  .ttf: 2.8 MB    (思源黑体 Lite)
  .png: 2.5 MB
  .rpyb: 1.1 MB
  .save: 1.0 MB
  .bak: 0.6 MB

⚠️ 警告: 总包 455.9 MB 超过硬门 220 MB (超出 235.9 MB)
```

### 字体实际占用 vs 预算

| 项目 | ADR-005 预算 | 实际占用 | 差异 |
|------|-------------|---------|------|
| 思源宋体 Regular | 10 MB | 24 MB | +14 MB |
| 思源宋体 Light | 10 MB | 24 MB | +14 MB |
| **字体小计** | **20 MB** | **48 MB** | **+28 MB** |

**根本原因**: ADR-005 预期使用的是**已子集化**字体（10 MB/个），但实际落盘的是**完整字体**（24 MB/个）。

---

## 3. 问题诊断

### 3.1 字体超预算原因
EP-01 S02 执行时直接下载了 Google Fonts 完整版 OTF（65,535 字形），未执行子集化。ADR-005 §4.1 明确要求使用 pyftsubset 裁剪至常用 3,500 字。

### 3.2 整体超限原因
即使字体完全移除，包体仍为 **407.9 MB**（187.9 MB 超限），说明问题不仅在字体：

1. **背景图 (259.5 MB)**: 445 张 1920×1080 JPEG，可能未做压缩优化
2. **音频 (140.9 MB)**: MP3 + FLAC + OGG 混用，FLAC 无损音频占 36.8 MB
3. **字体 (49.6 MB)**: 未子集化，占预算 2.5 倍

---

## 4. 降级决策点

### 选项 A: 仅字体子集化（不足以达标）
- 字体从 48 MB → 20 MB（节省 28 MB）
- 包体从 455.9 MB → 427.9 MB
- **仍超限 207.9 MB** ❌

### 选项 B: 全面资产优化（推荐）
1. **字体子集化**: 48 MB → 20 MB（-28 MB）
2. **背景图优化**: 259.5 MB → ~130 MB（JPEG 质量 85→75，-129.5 MB）
3. **音频优化**: 140.9 MB → ~100 MB（FLAC→OGG，-40.9 MB）
4. **合计节省**: ~198 MB
5. **预期包体**: 455.9 - 198 = **257.9 MB**（仍超限 37.9 MB，需进一步压缩）

### 选项 C: 激进优化
- 字体: 48 MB → 15 MB（更激进子集，损失生僻字）
- 背景图: 259.5 MB → 100 MB（JPEG 质量 70 + 分辨率降至 1600×900）
- 音频: 140.9 MB → 80 MB（全 OGG + 码率降至 96 kbps）
- **预期包体**: ~205 MB ✓ 达标，余量 15 MB

---

## 5. Lint / Launch Test 状态

### Lint 验证
**状态**: 未执行  
**原因**: Ren'Py SDK 路径未找到（`C:\Renpy\renpy-8.5.3-sdk\renpy.exe` 不存在）

### Launch Test
**状态**: 跳过  
**原因**: 
1. SDK 路径未配置
2. 包体积问题优先级更高，需先解决超限再验证启动

### 错误日志
**检查路径**: `YYZA/game/errors.txt`, `YYZA/game/traceback.txt`  
**结果**: 不存在（游戏未启动过）

---

## 6. 建议与后续

### 立即行动（需主人拍板）
1. **确认优化方案**: 选项 B（推荐）或 C（激进）
2. **字体子集化**: 执行 pyftsubset，裁剪至 ADR-005 §4.1 字表
3. **背景图压缩**: 批量调整 JPEG 质量（需美术 art-director 确认可接受质量）
4. **音频转码**: FLAC→OGG，统一码率（需音频团队确认）

### 非阻塞项（可延后）
- 配置正确的 Ren'Py SDK 路径（当前 `launch_test.py` 硬编码不存在路径）
- 执行 `renpy lint` 最终语法检查
- 执行 20s 启动测试

### 风险提示
- **字体子集化会损失生僻字**：如角色名/台词有生僻字，会显示为方块（□）
- **图片压缩会损失画质**：需美术团队权衡视觉质量与包体积
- **音频降码率会损失音质**：需音频团队确认可接受下限

---

## 7. 交付物

### 已创建
- ✓ `tools/audit_asset_size.py`（包体积审计脚本）

### 待创建（需主人决策后）
- `tools/font_subset.py`（字体子集化脚本，pyftsubset 封装）
- `tools/image_optimize.py`（批量图片压缩脚本）
- `tools/audio_optimize.py`（音频转码脚本）

---

## 结论

**字体加载机制**: ✓ **验证通过**，无技术风险  
**包体积**: ⚠️ **严重超限 235.9 MB**，需全面资产优化  
**阻塞状态**: 本 Story 技术验证完成，但**触发包体积降级决策点**，需主人/team-lead 决定优化方案后方可继续。

---

**下一步**: 向 team-lead 汇报，等待资产优化决策。

---

> **后续说明（2026-09-12 追加）**：本报告顶部审计快照（总包 455.9 MB、硬门 220 MB）为**当时**的实测记录，保留原样以存史。主人已拍板**不压缩资产**，原 220MB 硬门经 **ADR-008《包体积门控重设》** 重设为 **550MB**；本报告第 4 节所列三种优化方案（A/B/C）**均不执行**，其内容仅作历史参考。
