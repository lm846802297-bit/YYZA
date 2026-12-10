# 立绘去背手术回滚源（7 张，2026-10-25 批次）

> ⛔ **这不是垃圾，别清**。这 7 张是 `_archive_bak_20261025/fringefix/` 里**与当前仓库字节不同**的
> 全部件 —— 也就是说，去背/描边手术（`.bakfringefix20261025` 那批 776 张）**真的动过像素**的唯一 7 张，
> 是那次手术的**唯一回滚源**。其余 610 张与仓库同字节（可零损失清退，已于 2026-10-29 清掉 195 张）。

落点依据：`docs/00_看板与总览/文件存放规范_20261015.md` §「回滚源专用小目录」。
判据：35wq（只删同字节）｜35tu（可逆搬移）｜主人 m01942 ②。

| 文件 | 快照版 md5（回滚用） | 原快照路径 | 仓库现路径 |
|---|---|---|---|
| `spr__expr__spr_kisarazu_01_ne.png.bakfringefix20261025` | 17cdc291b6e84bab89ceeefc6727ed28（1498.6 KB） | `fringefix/spr__expr__spr_kisarazu_01_ne.png.bakfringefix20261025` | `YYZA/game/images/spr/expr/spr_kisarazu_01_ne.png` |
| `spr__expr__spr_kisarazu_01_su.png.bakfringefix20261025` | 4aeee2af2ded05a1949f1e8464c29658（1493.8 KB） | `fringefix/spr__expr__spr_kisarazu_01_su.png.bakfringefix20261025` | `YYZA/game/images/spr/expr/spr_kisarazu_01_su.png` |
| `spr__expr__spr_yugao_01_cl.png.bakfringefix20261025` | 1d49a580b68a62f0b1b6d9cd4f09aa0b（1292.3 KB） | `fringefix/spr__expr__spr_yugao_01_cl.png.bakfringefix20261025` | `YYZA/game/images/spr/expr/spr_yugao_01_cl.png` |
| `spr__expr__spr_yugao_01_fe.png.bakfringefix20261025` | 352748e6548f7f30217e81047db3f8f5（1355.6 KB） | `fringefix/spr__expr__spr_yugao_01_fe.png.bakfringefix20261025` | `YYZA/game/images/spr/expr/spr_yugao_01_fe.png` |
| `spr__expr__spr_yugao_01_ne.png.bakfringefix20261025` | 2f8d0b1c83ad32be94c233de8b2d0791（1234.0 KB） | `fringefix/spr__expr__spr_yugao_01_ne.png.bakfringefix20261025` | `YYZA/game/images/spr/expr/spr_yugao_01_ne.png` |
| `spr__expr__spr_yugao_01_sa.png.bakfringefix20261025` | acb1f51c58702ae7b6613808c6a8d025（1326.6 KB） | `fringefix/spr__expr__spr_yugao_01_sa.png.bakfringefix20261025` | `YYZA/game/images/spr/expr/spr_yugao_01_sa.png` |
| `spr__expr__spr_yugao_01_su.png.bakfringefix20261025` | b06f33c3d34e259677978a3ec98f724d（1304.9 KB） | `fringefix/spr__expr__spr_yugao_01_su.png.bakfringefix20261025` | `YYZA/game/images/spr/expr/spr_yugao_01_su.png` |

## 怎么回滚

```powershell
# 把某个文件换回手术前：
Copy-Item "<本目录>/<文件>" "<仓库>/<仓库现路径>" -Force
```

## 备注
- 快照版 mtime 均为 2026-09/10，仓库版是手术后的版本（mtime 更晚）。
- 这 7 张仓库现路径都在 `YYZA/game/images/spr/` 下，被 `.rpy` 按文件名引用（改名会断图）。

## ⚠️ 为什么后缀不带下划线（`.bakfringefix20261025` 而不是 `.bak_fringefix20261025`）

`.gitignore:19` 有 `*.bak_*`（全仓备份统一忽略）。带下划线 ⇒ 这 7 件**永远进不了 git**，
换机器／换 clone 就只剩「快照已被清退」这一个现实 ⇒ 回滚源等于没有。
去掉下划线即可入库（`git check-ignore` 对本目录 7 件已无命中）。

⛔ 后续新增回滚源请沿用本目录的命名（`<原名>.<批次名>`，批次名里**不要**出现 `.bak_`）。
