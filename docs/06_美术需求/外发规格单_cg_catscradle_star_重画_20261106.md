# 外发规格单 · `cg_catscradle_star` 重画（五颗星 · 三十岁出头的青年手）

> 出单：2026-11-06 ｜ 依据：全量 CG 画面核对发现**既有**保真问题（非本轮回归）
> 现状图：`YYZA/game/images/cg/cg_catscradle_star.jpg`（1920×1080，2026-11-06 重画版）
> 目标图：同路径覆盖（旧图先归档，见 §六）

---

## 一、为什么要重画（两处硬伤，均有原文/设定依据）

### 硬伤 ① 星形数量错：应是「五颗星」，不是「一个五芒星」

| 来源 | 原文 |
|---|---|
| 原作 `脚本/原作/有翼之暗.md:1651` | 「木更津停止了挑绷子游戏。现在他的两手之间连着**五颗星**。」 |
| 设定集 `有翼之暗_角色设定集.md:168` | 「⚠️ **原文作"五颗星"，非"五芒星"**。」 |

⚠️ 设定集这句警告是**专门为这张图写的**——说明此前已有人踩过同一个坑。现图与旧图都是**单个五芒星**，属未修正的既有问题。

**「五颗星」的语义**：挑绷子（cat's cradle）双手十指之间可以同时绷出**多个独立的星形交叉**。「五颗星」＝**五处独立的星形/十字交叉**分布在双手之间，而**不是**一个被放大的五角星。

### 硬伤 ② 手的年龄感错：应是三十岁出头的青年手

| 来源 | 原文 |
|---|---|
| 设定集 `:176` | 木更津「**30 出头**，木更津侦探社得力干将」 |
| 原作（多处） | 挑绷子是**木更津**的习惯动作：「常玩挑绷子游戏，目的是为了能集中精神」 |

现图与旧图都是一双**皮肤松皱、青筋暴起、指节变形、指甲长而黄**的枯瘦老者手，与三十岁出头明显不符。

---

## 二、必须保留的要素（⛔ 一项都不能丢）

| # | 要素 | 依据 |
|---|---|---|
| 1 | **红线**（唯一饱和色，全书反复点名的道具色，且与「玫瑰」意象呼应） | 原作 L2795「这颜色跟你玩挑绷子的红线很般配」 |
| 2 | **两手十指撑线**的挑绷子姿态（不是单手持线、不是提线木偶） | 原作 L1651「两手之间」 |
| 3 | 深色衣袖（袖口入画即可，**⛔ 不露脸、不露身体**） | 本图定位＝局部特写；露脸会与整段演出冲突 |
| 4 | 近黑但有纹理的石质/暗色背景（⛔ 不得纯死黑） | 上版缺陷教训：纯死黑会被判为加工残块 |
| 5 | 画面**四边填满**，⛔ 无白条、⛔ 无黑块 | 判据 36ar（`check_cg_white_frame.py` 已门禁化） |
| 6 | 1920×1080，16:9 | 与 `systems/stage.rpy` 尺寸表一致（改尺寸要同步改表） |

---

## 三、画面规格

| 项 | 规格 |
|---|---|
| 尺寸 | **1920×1080**（生成时可用 2048×1152；⛔ 必须整幅填满，不得留白条/黑边） |
| 构图 | 俯视双手特写，两手在画面上部三分之一，手指张开撑线；背景留出空间给「星形网」 |
| 红线 | 细、哑光、略起毛（用旧了的棉线感）；**唯一高饱和元素** |
| 星形 | **五处独立交叉**，大小接近、沿两手手指之间的线网均匀分布；可从画面中清楚数出 5 处 |
| 手 | 肤色偏冷白、**皮肤紧致**、指节自然、指甲修剪干净、无老年斑无暴起青筋；**三十岁出头的男性手**（不画得过嫩，但⛔ 绝不是老人手） |
| 衣袖 | 深灰蓝或近黑，棉麻或呢料质感，袖口处可有轻微磨损 |
| 光照 | 单一柔光自左上斜射，手背与指节有明确高光；右侧与下缘渐入暗部 |
| 背景 | 近黑粗石面或深色木面，**必须有细微颗粒/起伏**（⛔ 不得纯 0 的死黑） |
| 色调 | 低饱和冷调，红线是唯一暖饱和色 |
| 文字 | ⛔ 无任何文字、字母、签名、水印、曲名 |

---

## 四、可直接使用的生成提示词（英文）

```
A close-up painting of two hands playing cat's cradle, seen from slightly above.

CRITICAL REQUIREMENT: the red thread must form FIVE SEPARATE small star-shaped
crossings spread out between the fingers of both hands — five distinct figures
that can be counted, NOT one single large pentagram.

HANDS: the hands of a man in his early thirties. Skin is smooth and taut, knuckles
clean and natural, nails neatly trimmed, faint tendons, NO wrinkles, NO age spots,
NO bulging blue veins, NO long yellow nails. Pale cool-toned skin. Clearly adult
and capable, but decidedly NOT the hands of an old man.

THREAD: thin matte cotton thread, slightly fuzzy from use, deep saturated crimson.
The red is the only warm saturated colour in the entire image.

SLEEVES: dark blue-grey or near-black cloth cuffs at the lower edge of the frame,
subtle worn texture.

LIGHTING: a single soft warm light rakes in from the upper left, picking out the
knuckles and the taut thread; the right side and lower edge fall into shadow.

BACKGROUND: near-black rough stone or dark wood with faint visible grain and
subtle undulation — deep shadow but NEVER flat pure black, keep faint texture in
every corner and edge of the frame.

STYLE: restrained painterly realism, shallow depth of field, low saturation overall.

FRAMING: full-bleed 16:9 composition, picture content filling the entire frame
to all four edges and corners. Absolutely NO white bars, NO black bars, NO empty
black rectangles, NO letterboxing anywhere.

Do not include any text, letters, signature, watermark, or sheet music.
```

**负面提示词（用于支持 negative prompt 的服务）**：

```
old wrinkled hands, age spots, bulging veins, long yellow nails, elderly,
single large pentagram, star of David, one big star, face, portrait, person,
blood, weapon, white border, black bar, letterbox, empty corner, text, watermark
```

---

## 五、验收项（逐条打勾，缺一不算通过）

- [ ] 尺寸 1920×1080（或先出 2048×1152 再等比裁到 1920×1080）
- [ ] **四边与四角全部有画面内容**；`python tools/check_cg_white_frame.py` 对该图 0 命中
- [ ] 红线能数出 **五处独立星形交叉**
- [ ] 手的年龄感为**三十岁出头**（对照：无皱、无老年斑、指甲短净）
- [ ] 无脸、无身体、无第二人
- [ ] 无文字/签名/水印（含生成服务底部白条必须裁净：近白像素占比应为 0.000%）
- [ ] 背景近黑但**有纹理**（⛔ 不得大片纯 0）
- [ ] `python tools/check_lint.py` 通过（图片数不异常）
- [ ] 真机截图复核（`splashscreen` 门控探针，⛔ 不只看文件）

---

## 六、落位与回退

1. 旧图先归档：`design/art_backup/` 下按日期建目录，保留原文件（⛔ 不删）
2. 新图覆盖 `YYZA/game/images/cg/cg_catscradle_star.jpg`
3. `systems/stage.rpy` 尺寸表无需改（仍 1920×1080）
4. `images_cg.rpy` 无需改（声明路径不变）
5. 生成原图（含白条）另存 `design/art_backup/<日期>/regen_src/`，并补 `image cg_catscradle_star_regen = ...` 退役声明（否则判孤儿）

---

## 七、附：为什么这张图的「手」值得较真

木更津的挑绷子不是随便的动作，是**人物性格的载体**——「名侦探这玩意儿不是工作而是一种兴趣爱好」的从容，以及「遇越离谱的现场越亢奋」的那种近乎审美的猎奇。一双枯瘦老人手会把「三十岁天才的从容」读成「衰老者的习惯」，语义方向就偏了。

而「五颗星」与「五芒星」更不只是数量差别：**五芒星**是神秘学符号（暗示仪式、邪术），**五颗星**只是一双手撑出的线网形状（纯粹的、无意义的手部动作）——后者才符合「只是为了集中精神」这个设定。画成五芒星会给玩家凭空添加一层不存在的暗示，属**现象层污染**。
