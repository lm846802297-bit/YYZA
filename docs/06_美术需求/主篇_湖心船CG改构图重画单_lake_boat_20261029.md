# 《有翼之暗》主篇 · 湖心二号船 CG 改构图重画单 · lake_boat（2026-10-29）

> **立项依据**：主人 2026-10-29 裁定「C1 立项『改构图重画』：明确要求露出船底底板缝（移尸体或改角度）」。
> 前序：看板 §九百九十四（本轮「文案 vs 画面」缺口处置，C1 为唯一未闭环项）。
> **性质**：**改构图重画**（⛔ 非补缺口、⛔ 非简单加血）——现有构图里**不存在**可承载「船板缝隙积血」的画面区域。
> **结论前置**：本单只解决一件事——让「船板缝隙里积着血，血量多得反常」这句旁白**首次拥有画面依托**。

## 一、立项依据（三重证据：为什么「补血」这条路已被证伪）

| # | 证据 | 内容 |
|---|---|---|
| ① | 热点坐标实测 | `lb_blood (0.73,0.67)` 邻域 rgb≈**(14,15,17)** ＝船内**暗部**（近乎纯黑），不是可见木板面 |
| ② | 区域量化 | `0.60–0.84 × 0.54–0.80` 窗内暗像素占 **74.7%**；该处是阴影里的船体，**底板缝被两具尸体完全遮住** |
| ③ | 三条路线已证伪（⛔ 勿重复） | ①text2img 全新生成 ⇒ 构图/视角/姿态/色调全变，破坏同场景连续性；②img2img「只补血」⇒ 把两具无头颈部糊成一团血红、丢掉原苍白断面、「2号」字缘 AI 融化；③程序化叠加积血 ⇒ 两轮均被判「红色涂抹」而非「板缝积血」 |

**⇒ 结论**：画面里**没有承载面**。要么改构图让底板露出来，要么这句旁白永远无据。
（判据 **35wx**：先证「承载面在不在」，再谈怎么画。）

## 二、文案侧约束（⛔ 文案不改）

本条旁白**有原作依据，不可删改**：

- 原作 `脚本/原作/有翼之暗.md` L5982：「**从船里残留的血量来看**，两人应该都是在这里被斩首的。」
- `YYZA/game/script/d5_makkato.rpy:708` 堀井台词同句
- `d5_makkato.rpy:797`：「（湖心的小船。**船板上的血已经干涸发黑**——它一直这么漂在湖心，没人动过。）」
- 线索 `H11`（湖心的小船）是推理链基石

⇒ **画面必须服从文案**，不是文案迁就画面。

## 三、现状与目标

| 项 | 现状 | 目标 |
|---|---|---|
| 文件 | `YYZA/game/images/cg/cg_lake_boat_scene.jpg`（1920×1080，md5 `2a036fd6…`） | **新文件** `cg_lake_boat_scene_v2.jpg`（⛔ 不覆盖原件，见 §五） |
| 构图 | 中远景平视，两具无头尸并排跪坐／前倾，**船底底板被身体完全遮挡** | **露出船底底板缝**：改机位（略俯）或移开身体遮挡，使近侧船内底板可见 ≥ **画面宽 12%** 的连续平面 |
| 积血 | 无（严格血色判据实测 0.80%，且全部来自牡丹印花） | 板缝暗红积血＋低洼处浅积（血量需读出「反常」），并保留「颈项血沿胸前流下染红牡丹」 |
| 风格 | 暖金夕照、低饱和厚涂 | **同族不变**（⛔ 不许换成冷调/写实渲染，会与同场景连续性冲突） |
| 声明 | `images_cg.rpy:463` `image cg_lake_boat_scene = "images/cg/cg_lake_boat_scene.jpg"` | 同址改指新文件 |

## 四、出图规格与说明卡（可直接外发，无需项目上下文）

- **规格**：CG｜1920×1080｜16:9｜JPEG q92｜无 alpha｜落位 `YYZA/game/images/cg/`
- **风格锚**：以 `cg_lake_boat_scene.jpg` 为**唯一参考图**（图生图），保持暖金夕照、低饱和厚涂、湖面雾气空气透视
- **必保留**：双胞胎双无头尸（颈部为苍白平滑断面，⛔ 不许糊成血团）、赤色春衫＋牡丹纹、船首蓝字「**2号**」、黑色船篷/舱盖、右侧缆绳孔
- **必新增**：① 近侧船内底板可见，**木板纵缝清晰**；② 板缝内暗红积血（沿缝断续、低洼加深、边缘不规则），血量读出「多得反常」但⛔ 不糊成一片血泊；③ 颈项血沿胸前流下、染红牡丹瓣纹
- **禁止**：改人物数量/姿态语义、换镜头景别到特写、加入可读文字、任何水印/签名/边框、卡通或高饱和

**关键 Prompt（英文，供外发执行）**：

```
A wide 16:9 cinematic visual-novel CG, painterly low-saturation impasto style, warm golden dusk light over a misty lake.
Two headless female bodies side by side inside a small wooden rowboat, wearing crimson spring kimonos with large peony patterns,
their neck stumps clean pale smooth cross-sections (NOT covered in blood). The camera is slightly elevated and angled so that
the near-side interior floor Planking of the boat is clearly visible between and beside the bodies: grey weathered wooden planks
with distinct longitudinal seams occupying at least 12% of the frame width as a continuous flat area.
Dark red blood has pooled and seeped into those plank seams — discontinuous along each seam, darker and thicker in the low areas,
irregular edges, with a shallow accumulation that reads as a conspicuously large amount of blood, yet not a single flat crimson pool.
Blood flows down from each neck stump onto the chest, staining the peony petals crimson.
Black canvas canopy over the stern, painted blue characters "2号" on the bow side, mooring rope hole on the right gunwale.
Misty lake water, distant dark treeline, painterly impasto texture, literary mystery atmosphere.
```

- **Negative prompt**：
```
blood-covered heads, gore on neck stumps, extra bodies, extra heads, changed camera framing to close-up, cool color grade,
photorealistic 3D render, cartoon, saturated colors, readable text, watermark, signature, border, deformed limbs
```

## 五、🔴 接线纪律（⛔ 同名覆盖不成立）

1. 新图落 `YYZA/game/images/cg/cg_lake_boat_scene_v2.jpg`，**旧图保留**（回退点，md5 `2a036fd6…`）。
2. 改 **`YYZA/game/images_cg.rpy:463`** 一行指向新文件（⛔ 不是目录自动接管）。
3. 三处下游同批复核（都按名字引用，改指针即全部生效，⛔ 别逐个改）：
   - `data/investigation_sites.rpy:372` `"cg": "cg_lake_boat_scene"`（勘验屏底图）
   - `systems/stage.rpy:355` 尺寸表 `("images/cg/cg_lake_boat_scene.jpg", (1920,1080))` ← **此路径是硬编码字符串，必须同批改**
   - `systems/gallery.rpy:38` CG 回廊条目 `"cg_lake_boat_scene": (…, "cg_lake_boat_scene.jpg")` ← **同上**
4. `d5_makkato.rpy:598` 的 `unlock_cg("cg_lake_boat_scene")` 不变（id 不动）。

## 六、验收清单（回图后逐条打勾，⛔ 不许只看「像不像」）

| # | 验收项 | 判据 |
|---|---|---|
| 1 | 尺寸/格式 | 1920×1080、JPEG、无 alpha |
| 2 | **零水印** | `python tools/check_watermark_game.py` 或 min-channel 扫描：右下 ROI 残留亮像素 = 0（⚠️ 实测水印常在 (1947,1105)-(2023,1127)，⛔ 别套旧固定框 (1927,1064)-(2016,1116)） |
| 3 | **底板可见** | 近侧船内底板连续平面 ≥ 画面宽 12%（人工量或分区标注） |
| 4 | **板缝积血** | 沿缝断续、低洼加深、边缘不规则；⛔ 不是均匀红色涂抹（本轮三次失败的通病） |
| 5 | **颈部保真** | 两具断颈为苍白平滑断面，⛔ 未被血糊成一团（判据 **35wy**） |
| 6 | **连续性** | 与旧图逐像素比对：**人物姿态语义、船篷、「2号」字、色调**不得变；允许变的是机位与底板露出 |
| 7 | **风格** | 暖金夕照＋低饱和厚涂，与 `bg_chapel_day`／`bg_hisae_room` 同族 |
| 8 | 红线 | 无开发者术语、无「案发/凶手」定性、画面零可读文字（除「2号」）、不剧透 C1 |

## 七、成本与风险

- **工作量**：等同新出一张场景 CG（⛔ 不是改图级工作量）。需一次成图＋至少一轮局部修（手/脚/衣褶接血处）。
- **风险①（最高）**：改机位会牵动同场景其它热点坐标。`lake_boat` 现有 5 个 ambient 热点（`lb_bodies`／`lb_peony`／`lb_blood`／`lb_mark`／`amb_hyp_drift`）坐标全部按旧构图标注 ⇒ **回图后必须全量重标**，并跑 `check_investigation_sites.py` 第 ⑥ 条（120px 不重叠）。
- **风险②**：若新机位下「2号」字被遮挡，会丢掉 `lb_mark` 热点的画面依据 ⇒ 出图时须显式保住该字。
- **风险③**：老玩家 CG 回廊已解锁条目指向同名 id，换图后视觉突变属预期（`gallery.rpy` 展示新图）。
- 🔴 **风险④（2026-10-29 新增 · 出图前必读）**：本单是**「承载面缺失」型**返工的活样本——
  根因不是「没画血」，而是**船底底板被两具尸体遮死**（热点 `(0.73,0.67)` 实测 rgb(14,15,17)、
  该窗内暗像素 74.7%）。⇒ 出图规格必须按
  **`design/art-bible/资产规格与命名规范.md` §1.9「勘验热点与构图的前置约束」**执行，
  三条要点：
  ① **先定「可点物件清单」再定构图**（本图 5 个：双胞胎遗体／牡丹纹春衫／船板积血／船首「2号」／缆绳孔）；
  ② 任意两个需各自可点的物件，**至少一轴间距 ≥120px**（命中区 120×120）；⛔ 别为多一个热点把物件画散；
  ③ 承载「文案所指之物」的表面**必须真的画出来**，且写成**可量**要求（本单＝底板连续平面 ≥ 画面宽 12%）。
  ⚠️ `lake_boat` 现最小两两间距 **134px**（14 站点里最紧的三站之一）⇒ 新构图若更挤，
  回图后只能把热点挪离语义精确位，重演 `hisae_room` 那 13 条 `anchor_offset` 的老路。

## 八、关联

- 看板 §九百九十四（本轮处置）
- 判据 `35wx`（先证承载面）、`35wy`（图像「只改 X」是软约束）、`35xp`（`needs_art` 的窄射程）
- **`design/art-bible/资产规格与命名规范.md` §1.9**（2026-10-29 新增：勘验热点与构图的前置约束）
- `data/investigation_sites.rpy:386-401` 的 `lb_blood` 对账注释（已写明三条证伪记录与「待改镜头重画」）
