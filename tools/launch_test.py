"""真机启动验证：起一次 Ren'Py 游戏，20 秒后自动关闭，检查是否产生新的错误报告。

判定：errors.txt / traceback.txt 若在本次启动后仍被写入 → 启动失败，打印内容。
"""
import os
import subprocess
import time
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PROJ = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA"
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

watch = [os.path.join(PROJ, "errors.txt"), os.path.join(PROJ, "traceback.txt")]
before = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in watch}

print("启动：%s" % SDK)
proc = subprocess.Popen([SDK, PROJ], cwd=os.path.dirname(SDK),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

time.sleep(20)

alive = proc.poll() is None
print("20 秒后进程%s（returncode=%s）" % ("仍在运行 → 未崩溃" if alive else "已退出", proc.poll()))

if alive:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()

failed = False
for f in watch:
    now = os.path.getmtime(f) if os.path.exists(f) else 0
    if now > before[f]:
        failed = True
        print("\n!!! 本次启动写入了 %s：" % os.path.basename(f))
        print(open(f, encoding="utf-8", errors="replace").read())

if failed:
    print("\n结论：启动失败")
    sys.exit(1)
print("\n结论：启动成功，无新错误报告")
