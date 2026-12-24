# 会话交接 · 有翼之暗开发项目（副本）／退役区与旧备份清理（QA253）

> 下一个会话：先读本页「一句话状态」，再按需看当天日志与 `MEMORY.md`。

## 一句话状态（2026-12-25 · QA253）

按现行 14 天／60 天与 keep=3 规则清理：`trash_retire.py --apply` 清掉 3 个超期退役项（QA251 移入的两个重复旧草稿——已核对与 tracked references 等价；2026-10-31 旧 UI PNG 备份 `retired_ui_20261211`），`.trash/` 超期 0，仅余 60 天窗口的 `_retire_qa88_20261219`（3.45GB 可逆暂存）；`archive_baks.py --apply` 归档 20 个可动旧 `.bak`（707.8KB）到 `tools/_archive_bak_20261225`，二次干跑待归档 0，`check_archive_expiry.py` 无超期。

## 当前状态与基线

- 上一轮 QA252 已推送：`main a59412e0`／`public-full b7720fa0`（补登 5 个数据驱动场景回放 label 豁免，`check_flow_coverage.py` 已转 PASS）。
- 本轮只清理 ignored 的 `.trash/` 与 `.bak` 归档区并更新日志／交接，不改游戏或门禁代码。
- 验证：`trash_retire.py` 复查超期 0；`archive_baks.py` 二次干跑待归档 0；`check_archive_expiry.py` rc=0。
- 已知基线：本机 `renpy.exe ... lint` 启动崩溃 `3221225477`（既存环境问题）；`check_deps.py` 仍为唯一筛查器候选（可选包全环境缺失，未擅自装库）。

## 下一步（未获授权前⛔ 不动手）

1. **`check_deps.py`**：若要让 closeout 零 REVIEW，需主人批准安装缺失可选包（仅影响部分工具，非游戏运行）。
2. **`.trash/_retire_qa88_20261219`**：3.45GB 可逆暂存，按 60 天窗口保留，到期前不动。
3. **后续新备份**：等并行会话结束或新 `.bak` 超 keep=3 后，再干跑 `archive_baks.py`。
