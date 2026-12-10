# 宫古 · 立绘成果包（2026-10-23 出图 / 2026-10-24 补档）

> 🔗 **关联**：上级 `../README.md` ｜ 同项目规范 `docs/04_CG与美术/立绘修改落地规范_两端同步_20261024.md`（判据 35rr）
> **补档原因**：本批出图（2026-10-23 批 A）早于「成果落回美术源目录」规范
> （该规范由木更津批主人点名后才立），当时只把定稿直接写进游戏侧、删掉中间产物
> ⇒ 成果库只剩 3 张出图原件。2026-10-24 主人点名补齐。

## 一、目录内容

| 子目录 | 内容 | 规格 |
|---|---|---|
| `01_出图原件_1024x1536` | ImageGen 图生图原始产物（含灰底／假棋盘格，未去背） | 1024×1536 **RGB** |
| `02_定稿成品_587x1400` | 去背后定稿（已入游戏，与游戏侧 md5 一致） | 587×1400 **RGBA** |

游戏内对应位置：`YYZA/game/images/spr/spr_miyako_01.png`
（本目录 `02_定稿成品_587x1400/spr_miyako_01.png` md5 = `009290f3b092c7c37e43dd39460dca4a`，**两边一致**）

## 二、出图（ImageGen 图生图）

- refImage＝`cg_hisae_02_corridor_moonlight.jpg`（日纱家政妇，画风最近），`input_fidelity=medium`。
- 两轮：首轮裙摆顶／底边被切 ⇒ prompt 加「头顶／脚底各留 8%」重出。

## 三、去背（四次迭代，⚠️ 教训在此）

| 版本 | 方法 | 结果 |
|---|---|---|
| v1 | `tools/cutout_gen.cutout()` | **0 透明 —— 判据不匹配**：它认「浅色棋盘 V≥212 & SP≤22」，本图是实色灰底 (120,120,120) |
| v2 | 自写灰底 flood（SP<18 & 88<V<170） | 围裙影部（SP 极低、V≈98–130）与灰底**同频段** ⇒ 胸口被连通吞掉，绿底实测穿帮 |
| v3 | GrabCut（人物矩形种子） | 围裙保住，但 8 个 <200px 碎片、半透区 6.6% 逼近灰底色 ⇒ 主人打回 |
| **v4 ✅** | **rembg/u2net 语义去背** | 1 个连通块零碎片、半透 1.6%、轮廓无灰边、水印随灰底一并消失 |

> **结论（已判据化）**：人像去背**一律先上 rembg**，⛔ 别再走色键 / GrabCut。
> 频率对照证明 SP 阈值切不开：SP<8 时背景命中 1.000 且围裙误伤 0.953。

## 四、验收读数（定稿成品实测）

| 指标 | 读数 |
|---|---|
| 尺寸 / 模式 | 587×1400 / RGBA |
| alpha=0 占比 | **40.5%**（正常立绘区间 20%–70%） |
| 半透占比 | 3.3% |
| 四角 alpha | **0 / 0 / 0 / 0** |
| alpha bbox | `(11, 1, 575, 1372)` |
| 底部补白 | 28px（防裙摆贴底边观感，与 kisarazu/makkato/horii 同口径） |
| 右下角水印 | alpha>0 占比 **0.000**（随灰底一并清除） |

## 五、⚠️ 出图原件里的「假透明」

`01_出图原件_1024x1536/..._全身透明底立绘_正面_...10-56-08.png` 文件名虽写「透明底」，
实测 **mode=RGB，棋盘格是 AI 画进像素里的图案**（四角像素 252,253,253 / 229,230,229 交替）。
⇒ 文件名里的「透明底」**不可信**，判是否去背只认 `mode` 含 A ＋ `alpha=0` 占比。

## 六、接线（5 处，缺一即半成品）

| 文件:行 | 内容 |
|---|---|
| `YYZA/game/images_spr_png.rpy:288/565/837/956` | 四张元数据表 `_SPR_SIZE/FIG/BBOX/SERIES_DISP_H` |
| `YYZA/game/images_spr_png.rpy:1545` | `image spr_miyako_01 = "images/spr/spr_miyako_01.png"` |
| `YYZA/game/data/estate_scene.rpy:69` | `ESTATE_CAST_SPR["miyako"]` |
| `YYZA/game/data/estate_scene.rpy:116` | `ESTATE_CAST_IDLE["miyako"]` 两句旁白 |
| `YYZA/game/systems/estate_explore.rpy:304` | `estate_cast_speaker["miyako"] = None`（角色集明载无直接台词，纯旁白；键必须登记否则判幽灵键） |
| `YYZA/game/data/estate_cast.rpy:128/134` | 两条日程 `cast_miyako_storage_d3`／`cast_miyako_hall_d5`（原 `who:""` 死数据 → `"miyako"`） |

## 七、验证

- `check_estate_map.py` **PASS=140 FAIL=0**，映射键含 miyako（10 个）。
- 探针 case `miyako`（d3 昼储藏室）**5/5 PASS**；`--all` 四 case 全 PASS。
