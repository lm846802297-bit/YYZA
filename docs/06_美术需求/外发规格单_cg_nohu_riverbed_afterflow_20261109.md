# 外发规格单 · `cg_nohu_riverbed_afterflow` 终局河底后段差分（蝴蝶消散·河水复流）

> 出单：2026-11-09 ｜ 依据：h26-4 建议经实测确认叙事落点成立（可选增强，非缺图）
> 底图：`YYZA/game/images/cg/cg_nohu_riverbed_end.jpg`（399 KB，2026-10-31；画面＝苍白河底·弟弟带笑等待）
> 目标图：新增 `images/cg/cg_nohu_riverbed_afterflow.jpg`（**新增帧，不覆盖底图**）

---

## 一、为什么要补

### 叙事落点（`YYZA/game/script/nohu_ch26.rpy:690-708`）

终局河底段由**单帧** `cg_nohu_riverbed_end` 承担三拍旁白，其中最末两拍的画面变化**完全靠旁白承担**：

| 挂点行 | 帧 | 旁白 | 现状 |
|---|---|---|---|
| `:696` | `cg_nohu_riverbed_end` | 「弟弟在苍白的河底等待着我，脸上带着那不可思议的微笑。」 | ✅ 已有画面承载 |
| `:701` | （同上，无新帧） | 「不久之后，当蝴蝶的踪影消失，原本没有流水的河床中，**河水开始潺潺地流动**……」 | ⚠️ 画面无流水变化，靠旁白 |
| `:706` | （同上） | 「我已经看不到任何东西了。」 | 靠旁白 |

### 对比：前段已用两帧呈现「无水 → 雨」

- `:601` `cg_nohu_riverbed` —— **无水的河床**（弟弟独白段）
- `:614` `bg_nohu_river_rain` —— 转**雨**（「好痛」破伤风段）

即「无水河床」与「雨中河岸」都有独立画面，唯独**「蝴蝶消散／河水复流」这个终局关键转变**没有画面承载，是全章最末的高光意象。补后段差分＝给「流水复现」一个可见的画面落点，与演出节奏一致。

---

## 二、画面规格（差分：在底图基础上改，非重画）

| 项 | 规格 |
|---|---|
| 尺寸 | **1920×1080**（生成可用 2048×1152，⛔ 整幅填满，无白条/黑边） |
| 构图 | 与底图同机位同景别：苍白／浅色的河底空间，纵深感向画面深处收束 |
| **底图保留要素**（⛔ 一项都不能丢） | 浅色／苍白的河床地面与水面基调；纵深感；冷调低饱和 |
| **差分改动①** | 画面中**有潺潺流动的水流**（细带状水面流光、涟漪、流线），呼应「河水开始潺潺地流动」 |
| **差分改动②** | **蝴蝶已消散**（⛔ 画面内不得再出现成群蝴蝶；若有残留可留极淡的一两只远去剪影，但不作为主体） |
| **禁止** | ⛔ 不出现人物／尸体／五官；⛔ 不出现文字、签名、水印；⛔ 不改整体冷调与低饱和基调 |
| 文字 | 无任何文字、字母、签名、水印、曲名 |

### 现象层纪律（C17）
「蝴蝶消散」是**原作现象层事实**，按原样呈现即可；**⛔ 不得添加任何解释性符号**（如光柱、神迹、重生暗示、宗教意象），不替玩家定性这一幕「意味着什么」。

---

## 三、可直接使用的生成提示词（英文，i2i 基于底图）

```
Use the reference image as the base. Keep the SAME pale riverbed space, the SAME
camera angle, the SAME cool low-saturation tone and depth composition.

MODIFY: now a thin stream of water FLOWS gently across the riverbed — visible
ripples, soft flowing current lines, faint glints on the moving water surface,
as if a dry river has just begun to flow again.

REMOVE: any butterflies or swarms — they have just vanished. Do not draw a swarm.

Do NOT add: people, faces, bodies, corpses, light beams, religious or rebirth
symbolism, text, letters, signature, watermark.

STYLE: restrained painterly realism matching the reference, low saturation, cool
pale tones, quiet and still atmosphere.

FRAMING: full-bleed 16:9, content filling the entire frame to all four edges and
corners. Absolutely NO white bars, NO black bars, NO letterboxing.
```

**负面提示词**：

```
people, face, body, corpse, character, butterfly swarm, light beam, divine light,
religious symbol, warm tone, high saturation, text, signature, watermark,
white border, black bar, letterbox
```

---

## 四、验收项（逐条打勾）

- [ ] 尺寸 1920×1080（或 2048×1152 等比裁到 1920×1080）
- [ ] 四边四角有画面内容；`python tools/check_cg_white_frame.py` 对该图 0 命中
- [ ] **有可见水流**（涟漪／流光／流线），区别于底图的无水／静水
- [ ] **无成群蝴蝶**（已消散）
- [ ] 与底图同机位同景别、基调一致（可并排对比）
- [ ] 无人物／五官／尸体；无文字／水印；无解释性符号
- [ ] `python tools/check_lint.py` 通过
- [ ] 落地后真机截图复核（`splashscreen` 门控探针，⛔ 不只看文件）

---

## 五、落位与接线（生成后由本项目侧执行，外发方不做）

1. 新图落 `YYZA/game/images/cg/cg_nohu_riverbed_afterflow.jpg`（1920×1080）
2. `images_cg.rpy` 补 `image cg_nohu_riverbed_afterflow = "images/cg/cg_nohu_riverbed_afterflow.jpg"` 声明
3. `nohu_ch26.rpy:701` 前插入 `scene cg_nohu_riverbed_afterflow with dissolve`（承接 riverbed_end，给「流水复流」独立一帧）；是否登记 CG 画廊由主人裁定
4. 重跑 `tools/check_nohu_dlc.py` 与 `check_lint.py`，真机截图复核

> ⛔ **外发方只出图**：接线、声明、门禁、画廊登记均由本项目侧完成，本规格单不含这些步骤的执行。
