## 14b. 上 Steam／itch 前的构建链路（官方 build.html · 2026-11-14 实证 · 发布期）

> 取证＝**Ren'Py 官方 8.5.4 文档正文**（`build.html`／`achievement.html`）。本 skill 此前只覆盖**写章/提交/收尾**，
> 缺**发布链路**——本节补齐。🔴 **这是发布期操作，不是开发期日常**：凡标 **〔须裁定〕** 的步骤动 `options.rpy`／建
> `old-game/`／装 Steam Support，**一律先请主人裁定再动手**（开发期本仓用散文件，不必现在改构建配置）。
> ⭐ 完整出处见 `参考资料/开源仓库借鉴清单_全游戏开发.md` §十八·D。

### 核心机制：`old-game` 保 `.rpyc` ID（存档兼容的根）

- `.rpyc` 存**唯一 ID**、**存档依赖这些 ID**；改 `.rpy` 会生成新 `.rpyc` ID ⇒ **打破存档兼容**（跨发布/跨团队尤甚）。
- **解法**：在 `game/` **旁**建 `old-game/`，放**上一发布的 `.rpyc`**（同目录结构、非 `.rpyc` 忽略）；
  启动时若某 `.rpy` 改了而 `old-game` 有对应 `.rpyc` ⇒ 用它保 ID。
- **构建三步（顺序即官方原文）**：构建页 **「Force Recompile」→「Update old-game」→「Build」**；
  已发布过的可把最新发布 `game/` 的 `.rpyc` 拷进 `old-game/`。

### 11 步 checklist

| # | 步骤 | 谁 | 说明／命令 |
|---|---|---|---|
| 0 | **〔须裁定〕拍板本次上平台** | 主人 | 确认目标渠道（Steam／itch）、是否启用 Steam 支持；发布决策，非工程自决 |
| 1 | **〔须裁定〕装 Steam 支持** | 主人裁定→执行 | Launcher「preferences → Install libraries → Install Steam Support」（官方：只许被接受的合作伙伴分发启用了 Steam 的构建） |
| 2 | **〔须裁定〕设 `config.steam_appid`** | 主人裁定→执行 | `define config.steam_appid = <id>`（`options.rpy`／独立 `.rpy`），启动时 Ren'Py 自动设置 |
| 3 | **〔须裁定〕定 `build.*` 基础配置** | 主人裁定→执行 | `init python` 块内设 `build.name`／`build.directory_name`／`build.executable_name`（默认在 `options.rpy`；`build.name` ⛔ 无空格冒号分号） |
| 4 | **准备 `old-game/`**（保 `.rpyc` ID） | 工程 | `game/` 旁建、放上一发布 `.rpyc`；已发布过则拷最新发布 `game/` 的 `.rpyc` 进去 |
| 5 | **分类打包文件** | 工程 | `build.classify(pattern, file_list)`（先匹配优先；`**`=全部、`*` 不含 `/`）；未分类→`all`；排除用 `None`／空串。⛔ 别把开发期探针/散件打进正式包 |
| 6 | **构建三步保 ID** | 工程 | 「Force Recompile → Update old-game → Build」 |
| 7 | **选对包格式** | 工程 | 上商店走 **「for Markets」** 包（喂上传进程，不直接运行）；itch 可配 `build.itch_project`／`build.itch_channels` |
| 8 | **可追溯（36bm）** | 工程 | `build.info.setdefault("build_host", socket.gethostname())`＋`build.time` → `game/cache/build_info.json` 记读数时点 |
| 9 | **旧档实测** | 工程 | 出包前用 §14（本 skill）旧档流程验证：改动章节在新包里**旧存档能读**（`.rpyc` ID 未漂移实证） |
| 10 | **⛔ 平台红线** | 工程 | **不在 Windows 上解包再重打包跑 Linux/Mac**（权限位丢失）；Mac 包 updater 不可用（另配 `build.update_formats`） |

### 硬约束

- 🔴 **裁定边界就在「要不要上平台／动 `options.rpy`」这一刀**——步骤 0-3 主人拍板后，4-10 是工程可自主执行的机械步骤。
- 🔴 **`old-game`（步骤 4/6）＋ 旧档实测（步骤 9，即 §14）合起来才是完整存档兼容防线**——前者管跨发布保 ID，后者管单次改动后的实测，互补。
- ⛔ **默认包与商店包不同**：PC/Linux/Mac 的 zip/tar.bz2 是直接运行的；**上商店走「for Markets」**（不直接运行、喂上传进程）。
