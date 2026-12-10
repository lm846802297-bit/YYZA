# 外发规格单 · N3 肖像暗门「画框半开」补图

> 用途：`n3_vote.rpy` 肖像暗门一拍。当前该拍是「肖像近景 → scene black（黑场暗示墙开）」。
> 本图插在 **黑场之前**，让玩家**亲眼看见画框真的转开、墙缝透出暗道**，替代纯黑场暗示。
> 依据原作（`脚本/原作/有翼之暗.md` L8272-8274）：
> 「我站到多侍摩的肖像画前，轻轻摁了一下画框的边缘。／于是，两米见方的画框毫无滞涩地转动起来。宽约五十厘米的墙缝后现出了一条窄道。」

---

## 1. 资产标识

| 项 | 值 |
|---|---|
| 建议 image 名 | `cg_n3_portrait_door_ajar` |
| 建议文件名 | `cg_n3_portrait_door_ajar.jpg` |
| 落位目录 | `YYZA/game/images/cg/`（与既有 CG 同目录） |
| 类型 | 演出向 CG（⛔ 不做 unlock_cg、⛔ 不进图鉴，同 `cg_yugao_grandfather_portrait` 口径） |
| 挂点章节 | N3 表决之夜 · 肖像画·暗门（`YYZA/game/script/n3_vote.rpy`） |

## 2. 画面内容（单镜头，一图一事）

一个静止瞬间：**大厅楼梯平台的墙上，那幅两米见方的男性肖像画框正绕竖直边轴被推开约三分之一，露出一条竖直的暗缝，缝后是向下延伸的窄道内部。**

必须承载的语义（原文逐条）：
- **画框在转动中**（不是已经全开、也不是关着的）——「毫无滞涩地转动起来」的进行态；画框整体作为一扇门绕一侧轴偏转，透视上呈梯形。
- **墙缝透光/透暗**：缝后是「宽约五十厘米」的竖缝，里面比大厅暗，隐约可见窄道向下延伸的暗示（台阶弱轮廓、深处黑暗）。⛔ 缝后**不得画人物、不得画人形轮廓**（玩家此时尚不知通道通向何方，也无人在内）。
- **墙开了、里面是暗的**：主调偏暗，缝是画面唯一的「开口」。

## 3. 主体一致性（与 d2 已建立的同一幅肖像，⛔ 不得漂移）

画框内仍是 **d2_encounter 已建立的那幅多侍摩肖像**，特征逐项对齐（依据 `d2_encounter.rpy:301` 段引用的原作 L8266）：
- 男性、年长，戴**单片『一眼』镜**（monocle，单眼，⛔ 不是双片眼镜）；
- 身穿**燕尾服**、打**蝴蝶领结**（white tie 晚礼服，⛔ 不是军装、⛔ 不是西装便服）；
- 面容**粗犷、军士风、锐利眼神＋结实下巴**；
- ⛔ **不得画成畝傍本人**——是「酷似畝傍」，非等同（保真度优先，防血脉伏笔漂移）；
- 画风为**明治末期至大正年间的陈旧油画肖像**（原作：「根据画的陈旧程度推测…明治末期至大正年间的作品」），带岁月泛黄/油彩肌理。
- ⛔ 画框推开时，**画中人物主体仍应大致可见**（框转开 1/3，人像大部分仍在框内露出），不得把脸完全裁掉或让框完全遮死。

## 4. 场景 / 光线（按权威语义表，勿凭色彩冷暖直觉）

- **地点**：苍鸦城一楼楼梯平台（中央大厅上楼梯处）。背景需可辨：**深红地毯（略发黑）**、楼梯平台、墙上挂画位；可含一对甲胄门卫的弱剪影或仅作虚化暗示（原作 L8260「一对甲胄宛如门卫」），⛔ 不得画完整清晰人物。
- **时间/光线**：宅内夜／昏暗室内光，主光来自大厅一侧，使**推开的墙缝成为画面最暗的负空间**；缝内可有极弱纵深暗度，不靠加亮缝内来「看得清」。
- **氛围**：静谧、隐秘、一点悬疑的「暗门初现」，不是惊悚跳吓。

## 5. 构图与规格

| 项 | 要求 |
|---|---|
| 画幅 | 16:9，**1920×1080**（与既有 CG 一致） |
| 视点 | 玩家站画前平视略仰，画框占画面主体（约 55–70% 宽） |
| 画框转开量 | 约 1/3，露出的墙缝清晰可辨但**不喧宾夺主** |
| 留白 | 画面下缘/侧缘留出平台与地毯，交代「大厅楼梯平台」空间 |
| 输出 | 横屏 JPEG q90（判据 35pv 口径） |
| 人物 | ⛔ 画面内**不得出现任何活人/玩家角色/手部**（本拍只有景与画，防剧透＋防替玩家推断） |

## 6. 生图 Prompt（文生，可直接交外发方）

```
A single cinematic still, 16:9, dark atmospheric interior of a Meiji-to-Taisho era Western-style mansion stair landing at night. A large two-meter-square antique oil portrait in an ornate gold frame hangs on the wall, but the framed painting is swinging OPEN like a hidden door, pivoted about one vertical side edge, rotated open about one-third, revealing a narrow vertical gap roughly fifty centimeters wide behind it. Through the gap: a dark narrow passage descending, dim, deeper darkness inside, faint hint of descending steps — no people, no figure, no silhouette inside. The portrait still shows most of its subject: an elderly stern military-air man in formal white-tie evening dress — black tailcoat, white bow tie, and a single monocle over one eye — rugged face, sharp eyes, strong jaw, painted in a faded aged oil-painting style with yellowed varnish and craquelure, Taisho-era portrait. Deep crimson carpet slightly darkened on the floor, stair landing visible, dim interior lamplight from one side, the open wall gap is the darkest void in frame. Mysterious, quiet, secretive mood. No text, no watermark, no UI. No living person, no hands in frame.
```

Negative（如有该字段）：
```
people, person, figure, silhouette of a person, hands, monocle on both eyes, eyeglasses with two lenses, military uniform, modern suit, bright passage interior, text, caption, watermark, signature, UI elements
```

## 7. 验收项（出图后逐项核，全过才算可交付）

1. **尺寸**：1920×1080（16:9），JPEG 可读。
2. **单眼**：画中人确为**单片 monocle／单眼**，非双片眼镜（一致性高频漂移点，须放大核）。
3. **礼服**：燕尾服＋蝴蝶领结成立，非军装／非现代西装。
4. **画框在转开中**：可见框绕竖轴偏转、呈梯形透视，露出一道竖缝；非全关、非全开。
5. **缝后无人物**：暗道内不得有人形/轮廓/手。
6. **主调偏暗**：缝是画面最暗负空间；量亮度分位确认墙缝区域显著暗于大厅（不得把缝内画亮）。
7. **非畝傍本人**：是「酷似」的长辈肖像，与 d2 那幅同一人，不与 yugao 立绘撞脸。
8. **无文字/水印/UI**。
9. **接线落点**（接线时由我执行）：在 `n3_vote.rpy` 该拍 `（两米见方的画框毫无滞涩地转动起来。）` 之后、当前 `scene black with dissolve` 之前，插入 `scene cg_n3_portrait_door_ajar with Dissolve(0.9)`；并在 `images_cg.rpy` 补一行 `image cg_n3_portrait_door_ajar = "images/cg/cg_n3_portrait_door_ajar.jpg"` 声明；跑 `renpy lint` 零 ERROR/WARNING。

> 注：接线属写库改动，须待本图验收通过后按 §7.9 单独执行并回归（不与出图同批）。
