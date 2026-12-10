# 章名卡片九章基线（chapter_nine）

这里是 `tools/check_chapter_nine.py` 的比对基准：九章章名卡各一张（序章、第一~第七日、尾声），
外加 `manifest.json`（文件名 / 正文带亮像素数 / 生成日期）。

## 日常怎么跑

```powershell
python tools/check_chapter_nine.py          # 跑真机探针 + 与基线逐像素比对（约 16-30s）
python tools/check_chapter_nine.py --no-run # 只比对上次探针产物
```

判定：①九张图正文带（y=380..700）亮像素 ≥3000（防缺字空框）；②与基线逐像素差异 ≤0.1%（抗 AA）。
任何一张 FAIL ⇒ 先目视，再决定是回归还是「确实改了版式」。

## 什么时候重建基线

只有在**有意改动章名卡版式/文案**、且真机九张人工确认无误后才重建：

```powershell
python tools/run_chapter_bg_shot.py --variant nine
python tools/check_chapter_nine.py --update
```

⛔ 不要为了让器变绿而 `--update`：先解释差异来源。
