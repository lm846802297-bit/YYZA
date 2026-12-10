## 13b. 自造 screen 补无障碍 `alt` 的一致性清单（官方 self_voicing 文档 · 2026-11-14 实证）

> 取证＝**Ren'Py 官方 8.5.4 文档正文**（`self_voicing.html`）。本仓 17 条宪法关注**叙事层可及性**，本节是**引擎级 UI 无障碍**——
> Ren'Py **现成内置**自述（self-voicing）模式，本仓大量**自造屏面**（图鉴／勘验／成就／存档槽等）往往「只显示图、语义在别处」，
> 正是无障碍的盲区。⭐ 这是**零依赖增强**，不与 C1 不剧透／C7 现象层冲突，但 **alt 文本别当叙事手段**。

### 引擎已内建（⛔ 不需引入任何库）

- **开关**：`v` 切自述、`Shift+A` 开无障碍菜单、上下方向键在可聚焦 displayable 间移动。
- **平台合成器**：Windows=Microsoft Speech API／Mac=`say`／Linux=`espeak`（或需装）／Android/iOS/Chrome OS=内置 TTS／Web=Web Speech API；
  默认语音按平台设 `config.tts_voice`（Win `"Mark"`／Mac `"Alex"`／Linux `"english_rp"`）。
- **其他模式**：`Shift+C` 剪贴板模式（复制文本而非 TTS，配屏幕阅读器）／**`Shift+Alt+V` 调试模式**（把要读的文本**显示在屏上**——开发期自查神器）。

### 文本提取优先级（官方明列）

Ren'Py 从 displayable 提取朗读文本的顺序：**① 显式 `alt`（样式属性／`Action`／`BarValue`）→ ② `Action`/`BarValue` 实例文本 → ③ `Text` displayable 文本**。
⇒ **按钮／图位若语义不在可见文本里（只显示图），必须显式给 `alt`**，否则自述读不出语义。

### 自造 screen 加 `alt` 的一致性清单（写屏面时照做）

1. **纯图按钮／图位**：加 `alt "语义描述"`（如 `imagebutton: alt "打开勘验记录"`）——别让「只显示图标」的按钮在自述里是空白。
2. **`Character` 的 `who_alt`／`what_alt`**：给名字/正文设朗读形态（`define thought = Character(None, what_italic=True, what_alt="内心：[text]")`）。
3. **`extra_alt`**：聚焦时按 `?` 读额外细节——适合给图位补「画面里有什么」的扩展描述。
4. **`{alt}…{/alt}`**（听得见看不见）／**`{noalt}…{/noalt}`**（看得见听不见）——同串两种读/显形态时用。
5. **描述性文本 `alt` 角色对象**：给纯演出段补「看不见的视觉信息」朗读（`e "台词" alt "旁白描述画面"`）；
   `config.descriptive_text_character` 可换成专门角色。
6. **开发期自查**：`Shift+Alt+V` 调试模式**肉眼看哪些元素没被读到**（尤其自造屏面的图位/图标按钮）。

### 硬约束

- ⛔ **`renpy.alt(s)` 只用于无障碍，不用于玩法**（官方明说 `intended for accessibility only; should not be used for gameplay`）。
- ⛔ **alt 文本是「同一信息的另一种读法」，⛔ 别借它塞新信息/线索**——否则违反 C1 不剧透／C7 现象层（朗读内容＝现象层文本，须与可见文本一致）。
- ✅ `alt` 走 Ren'Py 字符串翻译机制（将来多语言版自动跟着翻译）；子文本只许 `[text]` 替换。
