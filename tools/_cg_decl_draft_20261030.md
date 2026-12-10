# CG 登记注释草案（自动生成 · ⛔ 仅供审阅，未写入任何生产文件）

> ⚠️ **本文件已被 `_cg_decl_draft_20261031.md` 取代**（内容相同，仅生成日期不同；
> 后者另含 `_measured` / `_inferred` 两个分批子集）。保留此份仅为历史留档（35pj）。
> ✅ 实际采纳请以 **20261031** 那三份为准。

> 生成于 `tools/gen_cg_decl_draft.py`。共 **180** 条
> 用途：给 `images.rpy` 里**无章节标记**的 CG 补注释，使 `check_cg_decl_consistency.py` 能覆盖。

## 怎么用

1. 逐条看「建议标记」与「首挂点原文」是否对得上画面；
2. 对得上的直接采纳；对不上的 —是**标记错**还是**挂点错**— 记在备注里；
3. 「全部挂点标记」列若出现多个，判断是「跨章复用」还是「挂错了一处」。

⛔ 本文件不会自动写库。补注释请人工/批量脚本另做，并跑 `check_cg_decl_consistency.py` 复核。

| # | CG 名 | 声明于 | 建议标记 | 全部挂点标记 | 首挂点 | 首挂点原文 | 现有注释 |
|---:|---|---|---|---|---|---|---|
| 1 | `cg_nohu_body` | images.rpy | **章8** | 章8 | nohu_ch08.rpy:147 | （远臣今天早晨被人发现倒在鹭之池畔时，尸体业已冰冷。发现尸体的是到池边来钓鱼的老人。） | 远臣 · 鹭之池畔的尸体（原作 L2495 起） ｜ 叔叔之死改用 cg_nohu_uncle_death_indoor（2026-10-29 新出）。 ｜ ✅ 现挂点：nohu_ch08:147／nohu_ending_main:322（远臣·鹭之池畔）。 |
| 2 | `cg_nohu_footprints` | images.rpy | **章2** | 章2／章16 | nohu_ch02.rpy:386 | （土路上有一个坑。脸盆那么大。） |  ｜ 故 cg_nohu_semiko_pale 本批⛔ 不登记（只登记真正用到的名字）。 ｜ ⚠️ 原拟的 L907「蝉子心虚」用立绘差分 spr_nohu_semiko_01_pa 代替， |
| 3 | `cg_nohu_road_pothole` | images.rpy | **章0** | 章0 | nohu_ch00-01.rpy:92 | （是谁在这种地方挖的。） |  ｜ 资产 `YYZA/game/images/cg/cg_nohu_road_pothole.jpg` 已在位，⛔ 不自造图名。 ｜ `scene` 会 image not found 崩屏（check_image_defined REVIEW 候选坐实）。 |
| 4 | `cg_anastasia_corner_figure` | images_cg.rpy | **日8（推断）** | 日8（推断） | d8_l4_reveal.rpy:740 | （栖身于置棺室角落的人，似乎终于有了开口的意思。） |  ｜ 🔴 脸完全在暗处：下文才揭其身份，⛔ 此处给脸即剧透。 ｜ 依据 L8448「栖身于置棺室角落的人，似乎终于有了开口的意思」。 |
| 5 | `cg_arima_death` | images_cg.rpy | **日1（推断）** | 日1（推断） | d1b_ch3.rpy:143 | 警部抠出被有马的左手紧紧攥住的钥匙，入神地查看着，一时无语。钥匙由黄铜铸成，打造得十分华丽，与菅彦用来开门的那把一样。 | 有马死亡场景（C11） |
| 6 | `cg_arima_hellgate` | images_cg.rpy | **日1** | 日1 | d1_arrival.rpy:877 | 门扉表面刻着精致的雕画，最深处竟削去三厘米之多，可见门板本身就厚度惊人。 | 地狱之门现场（原 A2） |
| 7 | `cg_arima_scene` | images_cg.rpy | **日1** | 日1 | d1_arrival.rpy:710 | 门厅的衣帽架上，挂着一颗人头。 |  ｜ ---- 补录遗漏声明（2026-10-04 全库扫描发现，有磁盘文件+剧本引用但无声明）---- |
| 8 | `cg_armor_pair_stair` | images_cg.rpy | **日1** | 日1 | d1_arrival.rpy:294 | （从简易的轮廓线条来看，估计是意大利文艺复兴时期的作品。和门柱不同，甲胄似乎受到了悉心的保养，光滑的曲面散发着银色的光泽。） |  ｜ ⛔ 不对称是刻意的（原文「外形设计上有微妙不同」），不是画坏。 ｜ 用于固定的铁管裸露在外」⇒ 出图必须让**右座缺铁靴、露出支撑管**，这是伊都铁靴伏笔的一环。 |
| 9 | `cg_arrival_wide` | images_cg.rpy | **日1** | 日1 | d1_arrival.rpy:77 | 翌日，我们向今镜家赶去。 |  |
| 10 | `cg_cafe_snow_window` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:314 |  |  ｜ 009 咖啡馆内景·三窗·积雪街道·热咖啡与摊开的书稿（＝bg_cafe 的 CG 级增强） ｜ 017/018＝密室庄和室语义族（bg_manor_tatami 已上屏，m10674 ⛔ 不混包）。 |
| 11 | `cg_catscradle_star` | images_cg.rpy | **日1（推断）** | 日1（推断） | d1b_ch3.rpy:871 | 木更津将手从红线中解脱出来，从内口袋里掏出一张纸。是昨天收到的恐吓信。 |  ｜ 依据「两手之间连着**五颗星**」「唯有正玩着挑绷子游戏的手在机械式地忙个不停」。 ｜ ④ 挑绷子（红线五颗星）——木更津标志动作，旁白提及 11 次但无图 |
| 12 | `cg_cellar_arch_figure` | images_cg.rpy | **日7** | 日7 | d7_church.rpy:1664 | 各桩命案里都有特征明显的装饰，这显然是凶手的布置。 |  ｜ 014 地下石拱廊·壁烛·尽头的光与人影（地廊氛围） |
| 13 | `cg_chapel_altar_candles` | images_cg.rpy | **日7** | 日7 | d7_church.rpy:1643 |  |  ｜ 011 礼拜堂祭坛·十字架·成排烛台·圣像画（＝bg_chapel_day 的 CG 级增强） |
| 14 | `cg_church_final` | images_cg.rpy | **日7** | 日7 | d7_church.rpy:1598 | 我们紧紧跟着木更津。 |  |
| 15 | `cg_church_truth` | images_cg.rpy | **日7** | 日7／N案3（推断） | d7_church.rpy:1939 | 礼拜堂被沉重的气息所笼罩。 |  |
| 16 | `cg_corridor_armor_candles` | images_cg.rpy | **日1（推断）** | 日1（推断） | d1b_ch3.rpy:1128 | （之后的几天，我照着这个答案去解释每一件事。） |  ｜ 012 哥特长廊·红毯·壁烛·靠墙的一套甲胄（＝bg_corridor 的 CG 级增强） |
| 17 | `cg_corridor_figure_afar` | images_cg.rpy | **日3（推断）** | 日3（推断） | d3_branch_morning.rpy:66 | （楼下没有人。） |  ｜ 013 哥特长廊深处·红毯尽头立着一个人影（氛围，无面部特写） |
| 18 | `cg_dawn_wide` | images_cg.rpy | **日6** | 日6 | d6_kagamigi.rpy:65 | 第六天。 |  |
| 19 | `cg_door_ajar_corridor` | images_cg.rpy | **日5（推断）** | 日5（推断） | d5_branch_makkato.rpy:75 | （有一扇门开着一条缝。） |  ｜ 画出来等于把后续要读的内容提前泄底（C1 不剧透）。 ｜ ⛔ 不画房间内部、⛔ 不画桌上那张纸——纸上是几行小字（:90）， |
| 20 | `cg_e3_candle_extinguish` | images_cg.rpy | **N案3（推断）** | N案3（推断） | n3_vote.rpy:534 | （礼拜堂的烛火，一根一根熄了。） | E-ART-4 礼拜堂烛火将熄·一缕残烟 |
| 21 | `cg_e3_chapel_candles` | images_cg.rpy | **N案3（推断）** | N案3（推断） | n3_vote.rpy:394 | （礼拜堂里，木更津的声音还在梁上绕。） | E-ART-1 礼拜堂夜·烛火成排·长椅末排视角 ｜ ---- E3/L4/N3 结局 CG（2026-10-04 去水印后接入）---- |
| 22 | `cg_e3_manor_snow` | images_cg.rpy | **N案3（推断）** | N案3（推断） | n3_vote.rpy:548 | 葬礼办了三天。 | E-ART-2 雪夜苍鸦城远景·静立 |
| 23 | `cg_e3_servant_cross` | images_cg.rpy | **N案3（推断）** | N案3（推断） | n3_vote.rpy:561 | 临走那天，我又路过礼拜堂。 | E-ART-3 家政妇擦十字架·低头侧影 |
| 24 | `cg_e6_accusation_ten` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:383 | 他们的脸，我一个也认不出。 |  ｜ 十死者列阵·纸背虚空（真相圣经 H01–H15 十人之死 · 雾绘不出现） ｜ ---- E6 控诉清单段演出 CG（2026-10-09 · G8 缺口交付 · 主人自出图）---- |
| 25 | `cg_e7_reveal_record` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:1655 | 她就要带着梅德韦杰夫的血脉，嫁进今镜家。 |  ｜ 🔴 守 C1 不剧透：⛔ 不出现夕颜、⛔ 不直陈「她在作曲」；标签为空白圆盘（⛔ 无可读文字）。 ｜ 黑胶唱片＝全书最高频道具（旁白 41 次）＋E7「补完曾祖父未写完的曲子」。 |
| 26 | `cg_ev_arima_photos` | images_cg.rpy | **日1（推断）** | 日1（推断） | d1b_ch3.rpy:562 |  | E6 有马房间赛马照片墙（d1b d1s05_case·空间性格） |
| 27 | `cg_ev_brocade_note` | images_cg.rpy | **日5** | 日5 | d5_makkato.rpy:738 | （凑近，细看这张锦书）": | E2 春衫袖兜锦书·湖图箭头拙字（d5 ch2_lake_boat·H52） |
| 28 | `cg_ev_cleaver_weapon` | images_cg.rpy | **日7** | 日7 | d7_church.rpy:2086 | （凑近，细看这把砍刀）": | E5 雾绘垂手握大砍刀（d7 ch3_truth_reveal·A7 前细部） |
| 29 | `cg_ev_orange_pips` | images_cg.rpy | **日1（推断）** | 日1（推断） | d1b_ch3.rpy:153 | （凑近，细看这几粒橘核）": | E3 尸体周围酸橙橘核（d1b d1s03_gate·H04） |
| 30 | `cg_ev_queen_book` | images_cg.rpy | **日7** | 日7 | d7_church.rpy:834 | 我可能在寂静的楼道里等了三十分钟左右吧，木更津终于出来了。他虽然绷着脸，但又透出一丝轻松。 | E7 医院走廊等待·奎因文库本（d7·U03 伏线） |
| 31 | `cg_ev_ring_shiitsuki` | images_cg.rpy | **日6** | 日6 | d6_kagamigi.rpy:318 | （凑近，看清戒指上的刻字）": | E1 旧银订婚戒磨平刻字（d6 ch2_identity·原作 L6918-6921） ｜ 叙事内嵌全屏插镜（非图鉴屏）：scene 后对白可压 CG 持续，0.8–1.2s「定睛一看」镜头；1920x1080 JPEG q90 ｜ ---- P0-G 物证特写插镜（2026-09-19 · 执行单 |
| 32 | `cg_ev_two_letters` | images_cg.rpy | **序** | 序 | d0_detective.rpy:148 | （凑近，把两封信看个仔细）": | E4 桌上白委托信＋牛皮纸剪贴恐吓信（d0 prologue_look·H24/H25/H28） |
| 33 | `cg_gate` | images_cg.rpy | **日1（推断）** | 日1（推断） | d1b_ch3.rpy:34 | 空无一物。 |  |
| 34 | `cg_gold_cross` | images_cg.rpy | **日3** | 日3 | d3_amine.rpy:1744 | （东正教的十字架，与一般的十字架不同——要在受磔刑的耶稣脚下，斜着打入一根楔子。） |  ｜ ⛔ 不刻任何文字。 ｜ 依据「背负的『丰』字形之物」＝东正教十字（短斜杠＋顶横）。 |
| 35 | `cg_hall` | images_cg.rpy | **日1** | 日1 | d1_arrival.rpy:257 | （门口那辆灰色的厢形车，车窗一直关着。） |  |
| 36 | `cg_hiasa_death` | images_cg.rpy | **日6** | 日6 | d6_kagamigi.rpy:107 | 用人们的房间在餐厅的背后。日纱的头与身体，是在她自己的房间里被发现的。 | 日纱死亡场景（A5） |
| 37 | `cg_ito_room_cabinet_head` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:735 | （是的，就在畝傍还活着的十点前，你瞅准时机待畝傍下楼后，将化过妆的多侍摩的头放在柜子上——） |  ｜ 对应「趁畝傍下楼把头放上柜子」一段；⛔ 不画伤口、不画血，只给「轮廓不对」的不安感 ｜ ② 伊都二楼房间·柜上的多侍摩首级（白布覆盖，刻意不可辨五官） |
| 38 | `cg_ito_room_scene` | images_cg.rpy | **日1** | 日1 | d1_arrival.rpy:496 | 屋子右侧的一角集中了一个十人左右的鉴识课小团队，时而有闪光灯亮起，另有四五个便衣警察。其中一个发现有人进来，便上前向辻村招呼道： | 伊都房间案发现场（原 A1） ｜ ---- 案发现场CG（美术/CG/案发现场cg 目录导入 · 2026-09-19）---- |
| 39 | `cg_k_art_chapel_cross` | images_cg.rpy | **日1（推断）** | 日1（推断）／日8（推断） | d1b_ch3.rpy:1148 | （这些话，本可以早一点说。） | K-ART-1 礼拜堂特写·十字架与烛台·烛火将尽 |
| 40 | `cg_kirie_gallows_scene` | images_cg.rpy | **日7** | 日7 | d7_church.rpy:2099 | （中道教授说过——神经纤维是突触，切断之后，只要核心不受破坏，就能再生。） | A7 地狱之门·雾绘横卧断头台＋脚下头颅（原作 L8204·R07） |
| 41 | `cg_kisarazu_leave_01` | images_cg.rpy | **日4** | 日4 | d4_sizuma.rpy:1827 |  | 雪径黄昏·人影渐远（第一帧，主人截图） ｜ M11 木更津离开苍鸦城 CG（2026-09-22 接入 · 2026-09-22 调换顺序） |
| 42 | `cg_kisarazu_leave_02` | images_cg.rpy | **日4** | 日4 | d4_sizuma.rpy:1831 |  | 苍鸦城远景·雪径背影（第二帧，AI生成） |
| 43 | `cg_kurasu_three_spires_dusk` | images_cg.rpy | **日1** | 日1 | d1_arrival.rpy:113 | 青色屋脊从宅邸中央向左右斜切下来，其两翼各耸立着一座同为淡青色的锥形房顶，塔尖朝天，整体恰呈一个『山』字。象征着神圣数字『3』的这三座尖塔直刺云天，脚下则牢牢地扎根于地面。 |  ｜ 继续承担 L107 那句「铁叶窗＋粗糙砖墙＋正门」的正立面描述。 ｜ ⇒ 玩家从画面数不出「三座」、也读不出「山」字。⛔ 旧图不删（已进画廊，35pj 留档）， |
| 44 | `cg_l5_corner_shadow` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:789 | （『你倒是动了一番脑筋啊。』） |  ｜ 这是项目纪律「不指明谁在场」的最严格一次执行（她是谁由后半段揭晓，画面不得先答）。 ｜ ⛔ 全图无任何可指认人形/脸/眼/肢体：靠「墙被遮住一块 + 尘埃被挡」传递「有东西在」， |
| 45 | `cg_l5_fallen_crown` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:1017 | （我把丑话说在前头。你最好别做出有失体面的反抗，比如企图杀我。） |  ｜ ⛔ 无人物、无血、无可读纹章；表达的是「退位」而非暴力 ｜ ② 幕三·「身后崩溃的她」——倾倒在石地上的旧皇冠（宝石暗淡、蒙尘起蛛网） |
| 46 | `cg_l5_light_beyond_door` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:1058 | （我信。『她』就在那道黑影里。）": |  ｜ 替代原先此句之后直接切「压暗棺材」的语义冲突；⛔ 光中无人形、门内无可辨景物 ｜ ③ 「天界的灿烂光芒，正包裹着我的未来」——石室门口涌入的强光 |
| 47 | `cg_l5_puppet_piece` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:1008 | （……如果现在你还是一位纯正的公主，还拥有皇族的尊严，那我奉劝你，不如痛痛快快地去死。） |  ｜ ⛔ 棋子上无任何字/符号；⛔ 无人物、无手；画面靠「脱格」而不靠暴力表达 ｜ ① 幕二·「你只是一个傀儡。一个失败者」——棋盘上一枚被提出格外的黑子 |
| 48 | `cg_l5_theater_five_cases` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:657 | （你凭借自己的演技和表现力，让空洞的纸糊道具看起来如真的一般。） |  ｜ 对应 epilogue.rpy L650 起（幕一·五案完整复盘）；画面不含血迹（血色由旁白承担） ｜ ① L5 剧场「五案复盘」——五件物证在暗桌上列成一排，仅剪影可辨 |
| 49 | `cg_lake_boat_scene` | images_cg.rpy | **日5** | 日5 | d5_makkato.rpy:596 | 此时麦卡托已在向码头走去。 | 2026-10-29 换稿 v2（C1 改构图重画）：露出船底底板缝 ≥12% 画面宽（原作 L5896-5904·H45/H46；2026-09-19 接入，横向 1920x1080 全屏场景） |
| 50 | `cg_lake_fog_boat` | images_cg.rpy | **日5** | 日5 | d5_makkato.rpy:538 | 在前头带路的麦卡托突然停下脚步。小径在此处豁然开朗，眼前现出了一个大湖。 |  ｜ 015 雾锁湖面·远山倒影·湖心一叶点灯小舟（＝bg_lake 的 CG 级增强） |
| 51 | `cg_lake_still_boats_snow` | images_cg.rpy | **日5（推断）** | 日5（推断） | d5_branch_makkato.rpy:143 | （几艘小船系在木桩上。） |  ｜ ⚠️ m04769：原作湖**未结冰**，全链改水面 ⇒ 必须是水不是冰（有倒影、无裂纹）。 ｜ 原文「（湖面平得像一面镜子。）」「（几艘小船系在木桩上。）」「（船板上落了薄薄一层雪。）」 |
| 52 | `cg_makkato_arrive_01` | images_cg.rpy | **日5** | 日5 | d5_makkato.rpy:56 | 第五天上午，木更津入山的翌日，一个男人站在荒凉的今镜家门前。 | 远景·山道尽头黑点（雪后今镜家门前） ｜ ⚠️ 顺序按空间关系（非生成时间戳）：远景→中景→近景特写（2026-09-19 真机截图核验后重排）。 ｜ 三张 A 类 1920x1080 全屏 CG（生成源 2304x1728 居中裁 16:9）；对应 d5_makkato.rpy ch2_d |
| 53 | `cg_makkato_arrive_02` | images_cg.rpy | **日5** | 日5 | d5_makkato.rpy:59 | 他身穿无尾晚礼服，打着时髦的蝴蝶领结，手执棒状拐杖，头戴高筒礼帽。 | 中景·雾中走近（手杖/轮廓于雾中显形） |
| 54 | `cg_makkato_arrive_03` | images_cg.rpy | **日5** | 日5 | d5_makkato.rpy:63 | 他本人恐怕也有所意识——只见他抡了一圈拐杖，用中指一顶礼帽，从帽檐下露出锐利的双目。 | 近景·门前特写（黑燕尾礼服·白手套·帽檐阴影） |
| 55 | `cg_makkato_dead_scene` | images_cg.rpy | **日7** | 日7 | d7_church.rpy:1221 | 铺陈于门后的世界—— | A6 麦卡托房间·无头尸＋桌上惊愕人头（主人标杆 v3 定稿 2026-09-17·原作 L7581-7620） |
| 56 | `cg_makkato_guest_room` | images_cg.rpy | **日5** | 日5 | d5_makkato.rpy:121 | 麦卡托华丽地一甩不知何时穿上身的黑斗篷，上楼去了。 | 1990s麦卡托客房（非案发现场，2026-09-19 接入） |
| 57 | `cg_makkato_hall` | images_cg.rpy | **日7** | 日7 | d7_church.rpy:138 |  | 2026-10-23 会客厅版（美术债 m05631③ 路径 A）：底图与 bg_hall 一致（原作 L6584 一楼会客厅），不再穿帮。出图规格＝横屏全屏（1536x1024→裁16:9→1920x1080） |
| 58 | `cg_manor_back_hall_shadow` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:750 | （你和山部结伴来到畝傍的房间，先让他进屋，发现化过妆的多侍摩的头。） |  ｜ 对应「从背后将他击倒」；⛔ 不指明是谁（剪影不可辨识即设计），⛔ 无血 ｜ ③ 宅内走廊·从背后击倒的瞬间（逆光剪影，无脸） |
| 59 | `cg_manor_cement_pour` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:3060 | （然后，暗下去。） |  ｜ ===== 2026-10-23 密室庄包 B 组 7 张（1920x1080 横屏全屏）===== |
| 60 | `cg_manor_crack_light` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:1152 | （墙根处，有一道极细的缝——像是这面墙，本来是可以打开的。） |  |
| 61 | `cg_manor_kitchen_alibi` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:704 | （弄坏扶手的自然不是双胞胎，而是你。建议畝傍修理扶手的也是你。） |  ｜ 对应「在那段时间里你一直在厨房准备午餐」；⛔ 钟面刻意不给刻度与指针（防凭空给出时间） ｜ ④ 厨房·「两人份午餐」的不在场证明（空无一人，时钟面无刻度无指针） |
| 62 | `cg_manor_kitchen_night` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:2764 | 「等什么？」 |  |
| 63 | `cg_manor_manuscript` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:3117 | （我不记得，自己是什么时候把它收起来的。） |  |
| 64 | `cg_manor_paper_name` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:491 | （……是我的名字。） |  |
| 65 | `cg_manor_sealed_final` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:3106 | （别的，还是缺着。） |  |
| 66 | `cg_manor_stairs_corridor` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:1107 | （他说得很平。平得像在念一个公式。） |  |
| 67 | `cg_mastermind_vision` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2208 |  |  ｜ CG2 主谋视角——纯俯瞰夜色城郭全景，无人物 |
| 68 | `cg_mephisto_map_4f` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:2041 | （他把那张平面图推到我面前。） |  ｜ 原作《没有答案的绘本》插图资料图：黑线稿平面图（566x1301 PNG），讲述期间可调出查看 ｜ ---- 墨菲斯托学院四层平面图（manor.rpy 绘本讲述 · 2026-09-15 追加）---- |
| 69 | `cg_n3_beiyings_deep_coat` | images_cg.rpy | **N案3（推断）** | N案3（推断） | n3_vote.rpy:355 |  | N3-P2-A 石阶远去的背影·深灰大衣版（2026-10-04 改名：原 cg_n3背影_deep_coat，非ASCII文件名→ZIP兼容） |
| 70 | `cg_n3_beiyings_long_coat` | images_cg.rpy | **N案3（推断）** | N案3（推断） | n3_vote.rpy:358 |  | N3-P2-B 石阶远去的背影·长风衣版（2026-10-04 改名：原 cg_n3背影_long_coat，非ASCII文件名→ZIP兼容） |
| 71 | `cg_n3_empty_chapel` | images_cg.rpy | **N案3（推断）** | N案3（推断） | n3_branch_unwritten.rpy:65 | （礼拜堂空了。） | N3-P1 空礼拜堂长镜·散场冷灰 |
| 72 | `cg_nohu_armor_in_vines` | images_cg.rpy | **章18** | 章18 | nohu_ch18.rpy:180 | 朝萩仍固执己见。他打开床之间旁边壁橱的门。壁橱大约一个榻米大，分为两层，下方摆着藤蔓编织的笼子，上方则叠放着数层棉被。看样子翼赞会成员真的会在这里住宿。但他们似乎不太常洗衣服，房间内闻起来有一股汗臭味。 |  |
| 73 | `cg_nohu_bandaged_hand` | images_cg.rpy | **章20** | 章20 | nohu_ch20.rpy:73 | （头仪叫人端来清水和布条。他看了那只手一会儿，没有说话。） |  |
| 74 | `cg_nohu_bandaged_marked_hand` | images_cg.rpy | **章21** | 章21 | nohu_ch21.rpy:272 | （我不禁看了一下自己的右手。） |  |
| 75 | `cg_nohu_beyond_fence` | images_cg.rpy | **章11** | 章11 | nohu_ch11.rpy:95 | （在那之后，我曾数度想要剃光头发。我觉得头发实在太沉重了。） |  |
| 76 | `cg_nohu_body_lighter` | images_cg.rpy | **章14** | 章14 | nohu_ch14.rpy:1035 | 倒在地上的，是乙骨的尸体。 |  |
| 77 | `cg_nohu_bookstore_kayoko` | images_cg.rpy | **章11** | 章11 | nohu_ch11.rpy:42 | （「婚丧喜庆的各式礼仪」「炒鱿鱼＝高尔夫球一百题」——她每天都在这些书籍的包围下敲打着收银台的键盘。） |  |
| 78 | `cg_nohu_boy_cries_murder` | images_cg.rpy | **章22** | 章22 | nohu_ch22.rpy:542 | （「他是被人杀死的？我怎么听说他是自杀的？」） |  |
| 79 | `cg_nohu_childhood_flashback` | images_cg.rpy | **章2** | 章2 | nohu_ch02.rpy:129 | （期末的成绩单发下来。） |  |
| 80 | `cg_nohu_doll_cold_hand` | images_cg.rpy | **章9** | 章9 | nohu_ch09.rpy:374 | （她的手是冰冷的，仿佛是以木头制造的。） |  |
| 81 | `cg_nohu_doll_double_night` | images_cg.rpy | **章14** | 章14 | nohu_ch14.rpy:209 | 阿啄感到相当佩服，不住地点头。但是他似乎还是有些疑惑： |  |
| 82 | `cg_nohu_doll_fading_candle` | images_cg.rpy | **章8** | 章8 | nohu_ch08.rpy:809 | （昨天她还那么有精神地开怀大笑，现在却像是即将熄灭的蜡烛。） |  ｜ ===== 2026-10-23 鸦CG 39 张落库（批 CG39）· 1920x1080 横屏全屏 · 无 alpha ===== |
| 83 | `cg_nohu_ebisu_door_scene` | images_cg.rpy | **章14** | 章14 | nohu_ch14.rpy:825 | 那的确是乙骨先生。他靠在隔间门上，脖子无力地往后仰，脸朝着天花板。 |  ｜ 本张＝「推开门看见的那一刻」，那张＝「点起火后看清的那一眼」。 ｜ ⚠️ 与 ch14:1017 的 cg_nohu_body_lighter（打火机照出尸体）分工： |
| 84 | `cg_nohu_forged_note` | images_cg.rpy | **章14** | 章14 | nohu_ch14.rpy:915 | 我考虑了一会儿，终于决定前往。 |  ｜ cg_nohu_forged_note「伪造的字条」（nohu_ch14.rpy:896 scene；gallery:265） |
| 85 | `cg_nohu_fuyu_corner_death` | images_cg.rpy | **章24** | 章24 | nohu_ch24.rpy:249 | （当我踏入起居室，看到飞溅在墙上的血迹。冬日背靠着墙蹲在起居室的一角，额头上流着血。） |  ｜ · 墙上只有**颜色变深的不规则溅痕**，⛔ 不是鲜红大片 ｜ · 血迹只有**额角沿脸颊一道半干的细流** —— ⛔ 不画血泊、不画开放性伤口、不画内脏 |
| 86 | `cg_nohu_hand_behind_door` | images_cg.rpy | **章14** | 章14 | nohu_ch14.rpy:796 | 从屋内隔间门的后方露出一只手。手臂反射幽暗的月光，散发诡异的光泽。 |  |
| 87 | `cg_nohu_hand_reach_throat` | images_cg.rpy | **章19** | 章19 | nohu_ch19.rpy:484 | 樱花发现自己无意识地将手伸到弟弟喉咙处，连忙把手收回来。 |  |
| 88 | `cg_nohu_handprint_missing_ringfinger` | images_cg.rpy | **章15** | 章15 | nohu_ch15.rpy:851 | （如果真是这样，那么我不免觉得这是一件很讽刺的事情。从五行的观点来看，拥有五只手指的村民信奉以四为基础的教义，而只有四只手指的男人却试图制作大镜教所缺乏的第五元素。） |  ｜ cg_nohu_handprint_missing_ringfinger「缺了一指的手印」（nohu_ch15.rpy:841 scene； |
| 89 | `cg_nohu_handprint_naganase_wall` | images_cg.rpy | **章16** | 章16 | nohu_ch16.rpy:499 | （「也许乙骨就是因此而丧命，而这件事也跟野长濑的自杀有关？」） |  ｜ cg_nohu_handprint_naganase_wall「墙上的手印」（nohu_ch16.rpy:491 scene；gallery |
| 90 | `cg_nohu_hiding_closet` | images_cg.rpy | **章22** | 章22 | nohu_ch22.rpy:321 | （脚步声仍继续接近。我放弃思索，抓起背包和鞋子迅速躲进壁橱里，屏息等候第二位访客。） |  |
| 91 | `cg_nohu_highschool_reversal` | images_cg.rpy | **章2** | 章2 | nohu_ch02.rpy:211 | （上高中以后，我认真练起了体育。） |  |
| 92 | `cg_nohu_knife_no_blood` | images_cg.rpy | **章3** | 章3 | nohu_ch03.rpy:525 | 橘花相信自己的想法没有错。他跟哥哥讨论过这件事。 |  ｜ cg_nohu_knife_no_blood「刀与指尖」（nohu_ch03.rpy:495 scene；gallery:263） ｜ 纯注册补齐（1:1 文件、无别名、不动玩法逻辑）。 |
| 93 | `cg_nohu_lakeside_rope_site` | images_cg.rpy | **章10** | 章10 | nohu_ch10.rpy:549 | （在形成阴影的树林旁，有一处立了细木桩并系起粗绳的场所，就像是举办开工典礼的建筑用地一般。那里大概就是命案发生的现场吧？） |  ｜ cg_nohu_lakeside_rope_site 鹭之池畔·木桩粗绳与白沙（nohu_ch10.rpy:541 插入型·CG-96／W- |
| 94 | `cg_nohu_makkato_backlit_dusk` | images_cg.rpy | **章10** | 章10 | nohu_ch10.rpy:585 | （我回头，看到麦卡托背对着夕阳站在那儿。他单手拄着金属拐杖，身上仍旧像上次那样穿着晚礼服。） |  ｜ （立绘一致性是本项目硬约束，CG 里改成正脸反而容易失真）。 ｜ ✅ 用背对镜头＋逆光剪影：既合原文（他背对夕阳），也天然规避「脸画不准」的风险 |
| 95 | `cg_nohu_makkato_mark_deduction` | images_cg.rpy | **章22** | 章22 | nohu_ch22.rpy:265 | （「……斑纹？」） |  |
| 96 | `cg_nohu_minookiya_shake_head` | images_cg.rpy | **章11** | 章11 | nohu_ch11.rpy:259 | （老人看到我，寂寞地摇摇头。） |  |
| 97 | `cg_nohu_mirror_gold` | images_cg.rpy | **章12** | 章12 | nohu_ch12.rpy:401 | （「九千两百一十六年？」） |  |
| 98 | `cg_nohu_mirror_shadow` | images_cg.rpy | **章7** | 章7 | nohu_ch07.rpy:460 | （持统院坐在本殿右方，中央垂着白幕。纯白色的布让人目眩。） |  |
| 99 | `cg_nohu_mother_death_news` | images_cg.rpy | **章20** | 章20 | nohu_ch20.rpy:266 | 阿啄被杀了。 |  |
| 100 | `cg_nohu_mottled_arm` | images_cg.rpy | **章9** | 章9 | nohu_ch09.rpy:1091 | （见证过奇迹的老人以稳健的口吻叙说。虽然他生性狡猾，但他的表情看起来也不像是在说谎。） |  |
| 101 | `cg_nohu_otsukuni_workshop` | images_cg.rpy | **章4** | 章4 | nohu_ch04.rpy:264 | （那屋子不像住处，更像工作室。室内朴素得像穷学生的宿舍。门开着。） |  |
| 102 | `cg_nohu_palace_clock_face` | images_cg.rpy | **章10** | 章10 | nohu_ch10.rpy:676 | （他脸上露出侮蔑的表情，这大概就是他对整座村庄的态度吧。） |  ｜ 也 ⛔ 不出现任何汉字/英文/厂牌字样（只有罗马数字与内圈刻度）。 ｜ ⚠️ 刻度只作象征：⛔ 不追求「能读出几点」（暗调旧钟的压迫感优先于可读性）， |
| 103 | `cg_nohu_palace_fire` | images_cg.rpy | **章26** | 章26 | nohu_ch26.rpy:196 | （宫殿冒着白烟熊熊燃烧。才刚下过雨，火势却旺盛得彷彿连续好几天都是晴天。） |  |
| 104 | `cg_nohu_rain_funeral` | images_cg.rpy | **章9** | 章9 | nohu_ch09.rpy:132 | （不知是否因为我的暗自嘲讽，葬礼那天一整天都下着雨。雨势没有停止的迹象，替原本干燥的大地带来滋润。） |  |
| 105 | `cg_nohu_riverbed_end` | images_cg.rpy | **章26** | 章26 | nohu_ch26.rpy:706 | （弟弟在苍白的河底等待着我，脸上带着那不可思议的微笑。） |  |
| 106 | `cg_nohu_riverside_identity_reveal` | images_cg.rpy | **章26** | 章26 | nohu_ch26.rpy:592 |  |  |
| 107 | `cg_nohu_sakura_at_door` | images_cg.rpy | **章23** | 章23 | nohu_ch23.rpy:146 | 凉爽的秋风吹在橘花的脸上。他飞快地跑回家，看到哥哥就站在门口。 |  |
| 108 | `cg_nohu_sakura_empty_room` | images_cg.rpy | **章3** | 章3 | nohu_ch03.rpy:751 |  |  ｜ 门口硬边日光/空着的地面），实测高饱和红像素 = 0。 ｜ 改画「孤身少年坐地」被内容安全策略拦截；最终改**纯景物**（打翻的碗/掉落的筷子/ |
| 109 | `cg_nohu_sashimi_chicken` | images_cg.rpy | **章19** | 章19 | nohu_ch19.rpy:434 | 这些是为弟弟准备的生鱼片，为弟弟准备的蒸鸡。 |  |
| 110 | `cg_nohu_severed_fingers` | images_cg.rpy | **章26** | 章26 | nohu_ch26.rpy:314 | （少了那一根指头，他已经不能算是完美的大镜，却仍得继续扮演神明。） |  |
| 111 | `cg_nohu_shoji_hole_stone` | images_cg.rpy | **章13** | 章13 | nohu_ch13.rpy:758 | （这天晚上，一颗包裹在纸张里的小石头从纸门外被丢进室内，在纸门上留下小小的洞，一直滚到我的脚边。） |  |
| 112 | `cg_nohu_strangle_from_behind` | images_cg.rpy | **章23** | 章23 | nohu_ch23.rpy:262 | 弟弟毫不怀疑地以好奇的眼神看着自己——樱花一步一步地接近他，像是要隐藏脚步声一般。每踏出一步，他就告诉自己，这是通往梦想的一步。 |  |
| 113 | `cg_nohu_ten_triangle_riceballs` | images_cg.rpy | **章21** | 章21 | nohu_ch21.rpy:539 | （这些饭团不知道是不是头仪亲手做的。上面没有包海苔，而且每个都是扁平的三角形。） |  |
| 114 | `cg_nohu_toi_pink_ears` | images_cg.rpy | **章1** | 章1 | nohu_ch00-01.rpy:641 | （草丛动了一下。） |  |
| 115 | `cg_nohu_tokuro_fist` | images_cg.rpy | **章6** | 章6 | nohu_ch06.rpy:305 | （他往前踏了一步，似乎暗示不惜动用武力赶走我。这个男人应该不会只是威吓而已，他属于那种会做出激烈举动的类型。） |  |
| 116 | `cg_nohu_uncle_death_indoor` | images_cg.rpy | **章3** | 章3／章14 | nohu_ch03.rpy:436 | 叔叔是在一个下雪的早上，被发现倒在自己家中的。 |  ｜ ⛔ 只让衣料在腹部位置颜色变深，不画伤口/血泊/内脏（同 cg_storage_cement_floor 口径）。 ｜ 「屋子的四周，没有留下任何足迹。」 |
| 117 | `cg_nohu_underfloor_stream` | images_cg.rpy | **章12** | 章12 | nohu_ch12.rpy:255 | （持统院清凉的声音和潺潺的流水声相重叠。我从刚刚就一直听到水声，不过现在可以清晰地听出声音是从地板底下传来的。） |  |
| 118 | `cg_nohu_white_hair_man` | images_cg.rpy | **章11** | 章11 | nohu_ch11.rpy:118 | （我回头，看到一名弯腰驼背的老人站在中庭。灰色的和服让他看起来就像院中的石头。） |  |
| 119 | `cg_nohu_white_robe_guard` | images_cg.rpy | **章4** | 章4 | nohu_ch04.rpy:784 | （左手边一棵只剩叶子的樱花古木树荫下，走出一个穿白色古装的男子。袖口绑着一条黑绳，头戴乌帽，长发以和纸束起，脚穿草鞋。） |  |
| 120 | `cg_nohu_wooden_key` | images_cg.rpy | **章24** | 章24 | nohu_ch24.rpy:358 | （不久后，她停住了手指，使出最后的力气从袖口掏出一把钥匙。） |  |
| 121 | `cg_nohu_youth_burst_in` | images_cg.rpy | **章6** | 章6 | nohu_ch06.rpy:104 |  |  |
| 122 | `cg_ossuary_bloodstain` | images_cg.rpy | **日4（推断）** | 日4（推断）／日4 | d4_contradictions.rpy:38 | （你俯身看向棺材旁的地面。） |  ｜ 剧本挂点：d4_contradictions.rpy l4_contradiction_bloodstain (:35 scene) ｜ L4 二周目深层矛盾捕捉·骨室血迹对比特写（2026-09-22 接入） |
| 123 | `cg_ossuary_coffin_vigil` | images_cg.rpy | **日4** | 日4 | d4_sizuma.rpy:970 | 菅彦似乎不愿参与开棺，向后退了一步。 |  ｜ ⭐ 20 张里最后启用的一张：纯空镜、无人物、无血迹，挂 d4 入殓所开棺段 ｜ 007 置棺室·石棺与十字架墙·天使雕像·烛火（2026-10-20 启用；原 cjk_cg_007） |
| 124 | `cg_ossuary_open` | images_cg.rpy | **日4** | 日4 | d4_sizuma.rpy:1190 | 傍晚，木更津为入山苦修，离开了苍鸦城。 |  |
| 125 | `cg_p10_prop_still_life` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2470 | 那些时刻，他不是不在场。 |  |
| 126 | `cg_p18_spectator` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2298 | （走廊很长。灯只亮着最里面那一盏。） |  ｜ p18 看客（**定稿**·cand4）夜幕长廊中着深色长外套的青年背影立于走廊近端，双手空垂身侧，前方一列紧闭橡木门没入远端昏黄灯下，地面 ｜ ⭐ 定稿 = cand4（人物稍近观者、门 5 扇、薄雾）；其余 3 张作旁支候选入画廊（alt1/2/3） |
| 127 | `cg_p2_atmo_02_hearth_fire` | images_cg.rpy | **日8（推断）** | 日8（推断） | d8_l4_reveal.rpy:1024 |  | A2 壁炉火光·东正教圣像（d8_l4_reveal:742） |
| 128 | `cg_p2_atmo_03_snow_window` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:1613 | （——这栋房子的窗外，全是碎掉的世界。） | A3 雪窗白桦·和室窗景（manor:707） |
| 129 | `cg_p2_atmo_04_room_candle` | images_cg.rpy | **日8（推断）** | 日8（推断）／尾声 | d8_l4_reveal.rpy:911 | （久到我几乎以为她不会再开口了。） | A4 起居室烛光·深夜一隅（d8_l4_reveal:639） |
| 130 | `cg_p2_atmo_05_chapel_candle` | images_cg.rpy | **日7** | 日7／尾声 | d7_church.rpy:1767 | 这是…… | A5 圣坛烛火·白昼礼拜堂（d7_church:1075） |
| 131 | `cg_p2_atmo_06_snow_night_window` | images_cg.rpy | **日5** | 日5 | d5_makkato.rpy:1052 |  | A6 雪夜庭园窗景（d5_makkato:763） |
| 132 | `cg_p2_atmo_07_hellgate_facade` | images_cg.rpy | **日1** | 日1 | d1_arrival.rpy:107 |  | A7 苍鸦城铁叶门·初见（d1_arrival:63） |
| 133 | `cg_p2_atmo_08_lake_mirror` | images_cg.rpy | **日5** | 日5 | d5_makkato.rpy:545 | 麦卡托一指湖的中央。 | A8 如镜湖面·风停水静（d5_makkato:388） |
| 134 | `cg_p2_memory_01_cafe_protagonist` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:317 |  | B1 咖啡馆·主角视角·热咖啡 |
| 135 | `cg_p2_memory_02_cafe_kozuki` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:334 | （——我端起了咖啡。） | B2 咖啡馆·香月视角·空杯手影 |
| 136 | `cg_p2_memory_03_corridor_protagonist` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:353 |  | B3 走廊·主角视角 |
| 137 | `cg_p2_memory_04_corridor_kozuki` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:366 | （——我走过走廊时，走廊是空的。） | B4 走廊·香月视角·剪影 |
| 138 | `cg_p2_memory_05_scene_protagonist` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:391 |  | B5 现场·主角视角·月光冷蓝 |
| 139 | `cg_p2_memory_06_scene_kozuki` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:404 | （——'我那时不在'。） | B6 现场·香月视角·剪影 |
| 140 | `cg_p2_memory_07_dark_branch` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:485 | （——原来'我那时不在'……） | B7 暗线深化·俯视审视 |
| 141 | `cg_p2_memory_08_frozen_frame` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:257 |  | B8 画面定格·黑白灰剪影 |
| 142 | `cg_p2_memory_09_ossuary_final` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:623 | 黑暗中，只有我的呼吸，和另一道气息。 | B9 终极对质前·棺材剪影 |
| 143 | `cg_p2_memory_10_morning_sunlight` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:1242 |  | B10 最终场景·清晨阳光 |
| 144 | `cg_shattered_mirror` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2112 | 你把香月读成了主谋。 |  ｜ CG1 碎裂镜——暗金雕花古镜自中心放射状碎裂，每块碎片反射不同空间（穹顶大厅／雾中石阶／夜空／纯白房间） ｜ ---- 觉醒系统·CG（2026-10-04 入库）---- |
| 145 | `cg_shizuma_bath` | images_cg.rpy | **日4** | 日4 | d4_sizuma.rpy:172 | 静马的尸体就横躺在这片满目皆是浅茶色的空间里。他的头当然也已经被割下。到了这第四次，我甚至连吃惊的力气也没有了。 | B9 浴室·静马全裸无头尸＋头颅滚落（原作 L4691-4713） ｜ 已接入：B9 静马浴室（d4_sizuma:156）· B8 畝傍储藏室（d3_amine:389）· A7 雾绘断头台（d7_church ｜ A 类空间叙事现场图：1920x1080 JPEG q90 / seed 3 /  |
| 146 | `cg_silhouette_boat_afternoon_r15` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2338 | （这些门，我一扇一扇都推过了。） |  ｜ R15 湖心（午后/—）小划艇静停湖心，艇上坐着一个垂首人影、背对画面、长发垂落，木桨横在座板无 |
| 147 | `cg_silhouette_cell_night_r03` | images_cg.rpy | **密室庄0（推断）** | 密室庄0（推断） | manor.rpy:781 | （墙角蜷着一个人。铁链拖在地上。） |  ｜ ⚠️ 2026-10-22 迁出（主人 m03603）→ 2026-10-22 救回（主人点名处置）：cg_silhouette_cell_ ｜ R03 地下牢房（夜/—）瘦小人影蜷坐墙角窄床、双臂环膝、长发遮面、脚拖细铁链，墙上刻满正字 |
| 148 | `cg_silhouette_chapel_dawn_r07` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2391 | 「靠的根本不是推理。」他说。 |  ｜ R07 礼拜堂圣坛前（清晨/—）披长袍的人影背对画面跪于石阶、双手合十低头，身前燃尽烛堆与斜倒的金色磔台 |
| 149 | `cg_silhouette_coffin_noon_r21` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2507 | 斩首让身份可以被替换。 |  ｜ R21 地下置棺室（正午/—）佝偻人影背对画面立于被推开棺盖的灰白石棺旁、低头看向棺内，棺内空无一物只 |
| 150 | `cg_silhouette_corridor_night_r10` | images_cg.rpy | **日4** | 日4 | d4_sizuma.rpy:589 | （黑斗篷、奇异树枝、提灯——那样一个背影立在二楼走廊尽头的话。） |  ｜ R10 二楼走廊（夜/—）着黑斗篷、手持奇异树枝与提灯的人影背对画面立于约五十米走廊尽头，两侧只有 |
| 151 | `cg_silhouette_cradle_night_r20` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2205 | （窗前站着个人，一直没有动。） |  ｜ ⚠️ 2026-10-22 迁出（主人 m03603）→ 2026-10-22 救回（主人点名处置）：cg_silhouette_cradl ｜ R20 婴幼儿室（夜/—）瘦削人影背对画面立于窗前、双臂垂落，屋内只有一张空婴儿床与一把摇晃过的摇 |
| 152 | `cg_silhouette_funeral_dawn_r05` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2004 | （伞压得很低，看不清脸。） |  ｜ ⚠️ 2026-10-22 迁出（主人 m03603）→ 2026-10-22 救回（主人点名处置）：cg_silhouette_funer ｜ R05 西大路街（清晨/—）七八个撑黑伞的黑衣送葬人影背对画面沿雪街远去，伞面低压遮头，前方蒙黑纱马 |
| 153 | `cg_silhouette_harbin_night_r01` | images_cg.rpy | **日2** | 日2 | d2_encounter.rpy:380 | （雪地上有一个人的背影。她在那里站了很久。） |  ｜ ⚠️ 2026-10-23 救回（主人 m04202）：R01 哈尔滨街角·夜 补景到位 ⇒ 该剪影接进正文（见下两行说明）；原迁出批 =  ｜ R01 哈尔滨街角（夜/—）毛皮领长大衣的女性背影立于雪地，怀抱襁褓，旁为敞门空马车与覆雪洋葱顶教堂 |
| 154 | `cg_silhouette_inverted_night_r17` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2008 | 走进这栋宅子的人，都接受了。 |  ｜ R17 虚空中（夜/—）人影背对画面孤零零立于翻涌云海边缘，脚下无底红色深渊，头顶是倒悬的三塔与 |
| 155 | `cg_silhouette_pavilion_afternoon_r09` | images_cg.rpy | **日2** | 日2 | d2_encounter.rpy:510 | （亭子的背阴处，有人背对着我坐在石凳上读书。远远望去，那一身素色几乎化进了常青藤里。） |  ｜ R09 中庭石亭（午后/—）着长裙的年轻女子人影背对画面坐石凳低头读书，膝上摊外文书，长发垂落遮侧脸 |
| 156 | `cg_silhouette_piano_night_r02` | images_cg.rpy | **日5** | 日5 | d5_makkato.rpy:833 | （钢琴前坐着个人。手悬在琴键上，一直没有落下来。） |  ｜ ⚠️ 2026-10-22 迁出（主人 m03603）→ 2026-10-22 救回（主人点名处置）：cg_silhouette_piano ｜ R02 苍鸦城三楼琴房（夜/—）披长外套的瘦削男人影背对画面坐于立式钢琴前，双手悬在琴键上方，谱架摊俄语 |
| 157 | `cg_silhouette_pond_night_r04` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2026 | （水里还站着一个人。白的。） |  ｜ ⚠️ 2026-10-22 迁出（主人 m03603）→ 2026-10-22 救回（主人点名处置）：cg_silhouette_pond_ ｜ R04 宅后池塘（夜/—）白衣瘦长人影背对画面立于齐膝黑水中，水中倒映颠倒的三塔与冷月，岸上倾倒熄 |
| 158 | `cg_silhouette_pond_shore_night_r16` | images_cg.rpy | **日3** | 日3 | d3_amine.rpy:1540 | （水里倒着三座塔，也倒着一个人的影子。） |  ｜ ⚠️ 2026-10-23 救回（主人 m04202）：R16 宅后池塘·塘边·夜 补景到位 ⇒ 该剪影接进正文（见下两行说明）；原迁出批  ｜ R16 宅后池塘（夜/—）披长外套的高大男人影背对画面立于塘边低头望黑水，水中倒映颠倒的三塔与冷月 |
| 159 | `cg_silhouette_redhall_night_r13` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2032 | （红毯一直铺到望不见的地方，两侧的门长得一模一样。） |  ｜ R13 无出口红色空间（夜/—）高大人影背对画面立于悬空红毯楼梯交错处，四周沿墙无限重复排列相同橡木门， |
| 160 | `cg_silhouette_spiral_night_r06` | images_cg.rpy | **日4** | 日4 | d4_sizuma.rpy:953 | （提灯的光只够照亮脚下两三级台阶。再往下是黑的，回头看上面，也是黑的。） |  ｜ R06 尖塔螺旋石阶（夜/—）提铁笼油灯的人影背对画面沿阶下行、一手扶壁，光晕只照亮脚下两三阶，上下俱 |
| 161 | `cg_silhouette_twins_day_r12` | images_cg.rpy | **尾声** | 尾声 | epilogue.rpy:2255 | 他死了。而我还在这里。 |  ｜ R12 外庭小路（白昼/—）两个身材完全相同、穿一样连衣裙的长发少女背影并肩沿小路远去，步伐一致几乎 ｜ ⚠️ 2026-10-22 迁出（主人 m03603）：cg_silhouette_avenue_day_r11 的图已移到 `美术/有翼之 |
| 162 | `cg_snow_cabin_interior` | images_cg.rpy | **日4（推断）** | 日4（推断） | d4_branch_snow.rpy:255 | （那是一间小屋。门没有锁。） |  ｜ ⛔ 不点破门后是什么（C4 四不）；本张只承担「有人住过，但这几天没人提过它」。 ｜ 原文「（灶里的灰还是温的。）」「（桌上放着一只旧杯子。）」「（杯底有一圈干了的水痕。）」 |
| 163 | `cg_snow_falling_face_up` | images_cg.rpy | **日4（推断）** | 日4（推断） | d4_branch_snow.rpy:400 | （雪落在脸上，不凉了。） |  ｜ 🔴 环境致死：⛔ 画人、⛔ 画身体／脸／手、⛔ 血与伤口 ⇒ 只给仰视的雪与正在收窄的视野。 ｜ 原文「（然后我就坐下了。）」「（雪落在脸上，不凉了。）」 |
| 164 | `cg_snow_lost_forest` | images_cg.rpy | **日4（推断）** | 日4（推断） | d4_branch_snow.rpy:370 | （我不知道自己在什么地方。） |  ｜ ⇒ 关键在于**重复**：每个方向都一模一样，⛔ 无路、无脚印、无地标。 ｜ 原文「（树还是那些树。雪还是那些雪。）」「（我不知道自己在什么地方。）」 |
| 165 | `cg_snow_ridge_path` | images_cg.rpy | **日4（推断）** | 日4（推断） | d4_branch_snow.rpy:137 | （山脊上风更大。） |  ｜ 原文「（山脊上风更大。）」「（脚下的雪，踩下去是空的。）」⇒ 只给窄脊与两侧落空。 ｜ ② 抄山脊 —— d4_snow_layer2_ridge（:136） |
| 166 | `cg_snow_seated_figure` | images_cg.rpy | **日4（推断）** | 日4（推断） | d4_branch_snow.rpy:167 | （雪地里坐着一个人。） |  ｜ 🔴 m13008 乙案：⛔ 不写「找到木更津」⇒ 人物**背对镜头**、不给脸、不给可辨认特征。 ｜ 原文「（雪地里坐着一个人。）」「（他没有回头。）」「（他一直在看前面。前面只有雪。）」 |
| 167 | `cg_snow_shadow_figure` | images_cg.rpy | **日4（推断）** | 日4（推断） | d4_branch_snow.rpy:324 | （树影里站着一个人。雪太大，看不清脸。） |  ｜ 🔴 只给模糊人形剪影：⛔ 无五官、⛔ 无凶器、⛔ 无动作、⛔ 无血 ⇒ 无法指认是谁。 ｜ 原文「（树影里站着一个人。雪太大，看不清脸。）」 |
| 168 | `cg_snow_window_hand` | images_cg.rpy | **日7（推断）** | 日7（推断） | d7_branch_night.rpy:120 | （我用手背擦了一下。） |  ｜ 010 咖啡馆窗内望出·按在结霜玻璃上的一只手·雪夜街巷（010 无对应 bg ⇒ 新构图） |
| 169 | `cg_storage_cement_floor` | images_cg.rpy | **日3** | 日3 | d3_amine.rpy:665 | 储藏室没有窗，除了取用食物，也不会有人进来，是大白天偷偷斩首的绝佳场所。 |  ｜ 🔴 画面零血色（实测高饱和红像素 = 0）：⛔ 不画血、⛔ 无尸、⛔ 无兵器。 ｜ 原文「铺着水泥的地上鲜血横流」由**旁白承担**；本张只补「水泥地质感＋拖拽痕」。 |
| 170 | `cg_sugihiko_cross` | images_cg.rpy | **日7** | 日7 | d7_church.rpy:2207 |  | 菅彦十字架现场（B10） |
| 171 | `cg_two_footprint_lines_snow` | images_cg.rpy | **日5（推断）** | 日5（推断） | d5_branch_makkato.rpy:181 | （雪地上有两行脚印。） |  ｜ 观者位置＝站在玄关里没动过（门框在两侧、门槛在下）。 ｜ 🔴 职能＝「什么都不做也是一种做」的视觉化：两行并排、无人、无第三行； |
| 172 | `cg_u_art_manor_sealed` | images_cg.rpy | **日8（推断）** | 日8（推断） | d8_l4_reveal.rpy:1770 | （后来有人问起，那座洋馆里到底死了多少人。） | U-ART-1 苍鸦城外观·阴天微雨·封门 |
| 173 | `cg_unebi_storage` | images_cg.rpy | **日3** | 日3 | d3_amine.rpy:645 | 畝傍（没有头）呈「大」字形倒在白色地板的中央。不，由于头颅已被砍下，应该说成「」字形才对。 | B8 一楼储藏室·畝傍无头「大」字尸＋血泊（原作 L3560-3690） |
| 174 | `cg_yugao_grandfather_portrait` | images_cg.rpy | **日2** | 日2 | d2_encounter.rpy:301 |  |  ｜ ⛔ 演出向图：不做 unlock_cg、不进图鉴（它只是该段的细节补足，非可收藏 CG）。 ｜ 「锐利眼神＋结实下巴」，但⛔ 不画成畝傍本人（是「酷似」，不是等同）。 |
| 175 | `cg_kozuki_03_writing` | images_cg_spr.rpy | **日2** | 日2 | d2_encounter.rpy:934 |  |  ｜ ====================================================================== ｜ ⛔ 不入画廊：立绘场景化再利用，非剧情 CG。 |
| 176 | `cg_kozuki_05_reading` | images_cg_spr.rpy | **日7** | 日7 | d7_church.rpy:829 |  |  ｜ ====================================================================== ｜ 紧接既有 cg_ev_queen_book 书封特写 ⇒ 中景→特写的镜头推进。 |
| 177 | `cg_makkato_03` | images_cg_spr.rpy | **（无）** | （无） | l6_makkato_reflection.rpy:46 |  |  ｜ [人物 CG] cg_makkato_03.jpg  B 类人物特写（原伪立绘转正） |
| 178 | `cg_yugao_02_balcony_butterfly` | images_cg_spr.rpy | **日3** | 日3 | d3_amine.rpy:247 | （冷酷的黑暗女王，不过是夕颜的一个侧面。） |  ｜ ====================================================================== ｜ ✅ 入 CG_CATALOG（通关后可在图鉴查看；同 12/18 现状——场景化插镜，非剧情新 CG）。 |
| 179 | `cg_yugao_12_hand_holding` | images_cg_spr.rpy | **日3** | 日3 | d3_amine.rpy:188 | 夕颜责备完静马，执起了我的手。宛如蝴蝶飞舞一般，夕颜的手与我的手重叠在了一起。 |  ｜ ====================================================================== ｜ ⛔ 不入画廊：立绘场景化再利用，非剧情 CG（同 03/05/18 先例）。 |
| 180 | `cg_yugao_18_fable_reading` | images_cg_spr.rpy | **日3** | 日3 | d3_amine.rpy:295 | 夕颜望着屹立于叶缝之间的苍鸦城，缓缓开始了讲述。 |  ｜ ====================================================================== ｜ ⛔ 不入画廊：立绘场景化再利用，非剧情 CG（同 03/05 先例）。 |
