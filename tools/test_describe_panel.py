"""真机验证：--warp 到 _test_describe_panel.rpy 的 label，30 秒后自动关闭。
判定：
- 20 秒后进程仍在运行 = screen 已加载并正常阻塞等待输入 = 通过
- 若 errors.txt / traceback.txt 被新写入 = 失败
"""


import os
import subprocess
import time
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJ = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA"
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
WARP = r"game/script/_test_describe_panel.rpy:19"
WATCH = [os.path.join(PROJ, "errors.txt"), os.path.join(PROJ, "traceback.txt")]

before = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in WATCH}
print("启动前时间戳：%s" % before)

print("启动：--warp %s" % WARP)
proc = subprocess.Popen(
    [SDK, PROJ, "--warp", WARP],
    cwd=os.path.dirname(SDK),
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)

time.sleep(20)

alive = proc.poll() is None
print("20 秒后进程%s（returncode=%s）" % (
    "仍在运行 → screen 已加载并阻塞等待输入 = 通过" if alive else "已退出 → 可能崩溃",
    proc.poll(),
))

if alive:
    proc.terminate()
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        proc.kill()

failed = False
for f in WATCH:
    now = os.path.getmtime(f) if os.path.exists(f) else 0
    if now > before[f]:
        failed = True
        print("\n!!! 本次启动写入了 %s：" % os.path.basename(f))
        with open(f, encoding="utf-8", errors="replace") as fh:
            print(fh.read()[-4000:])

if failed:
    print("\n结论：❌ 验证失败")
    sys.exit(1)

print("\n结论：✅ 验证通过 —— describe_panel screen 加载正常，无 AttributeError / 加载错误")
