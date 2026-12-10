$ErrorActionPreference = 'Continue'
$renpy = 'C:\Renpy\renpy-8.5.3-sdk\renpy.exe'
$yyza = 'C:\Users\84680\Desktop\有翼之暗开发项目（副本）'
$env:YYZA_NB_FLIP_PROBE = '1'
$env:YYZA_NB_FLIP_MODE = 'title'
$outLog = $env:TEMP + '\rap_stdout.log'
$errLog = $env:TEMP + '\rap_stderr.log'

# 清理旧结果文件
$resultPath = Join-Path $yyza 'tools\_nb_flip_result.txt'
if (Test-Path $resultPath) { Remove-Item $resultPath -Force }

Write-Host "启动游戏..."
$proc = Start-Process -FilePath $renpy -ArgumentList $yyza -WorkingDirectory $yyza -RedirectStandardOutput $outLog -RedirectStandardError $errLog -PassThru
Write-Host "PID=$($proc.Id)"

# 等 6 秒让游戏窗口显示
Start-Sleep -Seconds 6
$proc.Refresh()

if ($proc.HasExited) {
    Write-Host "FATAL: 进程在 6s 内退出，code=$($proc.ExitCode)"
    Write-Host "--- stdout ---"
    if (Test-Path $outLog) { Get-Content $outLog }
    Write-Host "--- stderr ---"
    if (Test-Path $errLog) { Get-Content $errLog }
    exit 1
}

# Add Win32 API
Add-Type @"
using System.Runtime.InteropServices;
public class Win32Ops {
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndInsertAfter, int X, int Y, int cx, int cy, uint uFlags);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr hWnd, int X, int Y, int W, int H, bool bRepaint);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hWnd, out RECT lpRect);
    [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr hWnd, ref POINT lpPoint);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int x, y; }
    public const int SWP_NOZORDER = 0x0004;
    public const int SWP_FRAMECHANGED = 0x0020;
    public const int SW_SHOW = 5;
    public const int SW_SHOWMAXIMIZED = 3;
}
"@

$hwnd = $proc.MainWindowHandle
Write-Host "MainWindowHandle=$hwnd  Title=$($proc.Title)"

if ($hwnd -eq 0) {
    Write-Host "WARN: MainWindowHandle 为 0，尝试找有翼之暗窗口..."
    # FindWindow 备用
    $findType = @"
using System.Runtime.InteropServices;
public class Finder {
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindowW(string lpClassName, string lpWindowName);
}
"@
    Add-Type $findType
    $hwnd = [Finder]::FindWindowW($null, "有翼之暗")
    Write-Host "FindWindowW(有翼之暗)=$hwnd"
    if ($hwnd -eq [IntPtr]::Zero) {
        $hwnd = [Finder]::FindWindowW($null, "A Ren'Py Game")
        Write-Host "FindWindowW(A Ren'Py Game)=$hwnd"
    }
}

if ($hwnd -ne [IntPtr]::Zero) {
    # 移窗口到 (0,0) 1920x1080（SWP_NOZORDER 保留 z-order；不 resize 标题栏等）
    # 注意：MoveWindow 含标题栏，使用里 content area 实际是 1920-15=1905×1055（边框）
    # 最佳用 SetWindowPos(SWP_FRAMECHANGED) 让游戏重画
    $res = [Win32Ops]::SetWindowPos($hwnd, [IntPtr]::Zero, 0, 0, 1920, 1080, 0x0024)  # SWP_NOZORDER | SWP_FRAMECHANGED
    Write-Host "SetWindowPos (0,0) 1920x1080 -> $res"

    # 等 2 秒让位置生效
    Start-Sleep -Seconds 2

    # 验证位置
    $rect = New-Object Win32Ops+RECT
    [Win32Ops]::GetWindowRect($hwnd, [ref]$rect) | Out-Null
    Write-Host "After move: WindowRect=($($rect.Left),$($rect.Top),$($rect.Right),$($rect.Bottom)) size=($($rect.Right-$rect.Left),$($rect.Bottom-$rect.Top))"
} else {
    Write-Host "ERROR: 找不到游戏窗口"
}

# 等游戏跑完（探针会 quit(status=)）
Write-Host "等待探针结束..."
$timeout = 90
$elapsed = 0
while (-not $proc.HasExited -and $elapsed -lt $timeout) {
    Start-Sleep -Seconds 2
    $elapsed += 2
    if (Test-Path $resultPath) {
        Write-Host "  [$($elapsed)s] result file 出现，等探针退出..."
    }
}

if ($proc.HasExited) {
    Write-Host "进程退出 code=$($proc.ExitCode)"
} else {
    Write-Host "WARN: 进程未退出，强杀"
    $proc.Kill()
}

Write-Host "--- result ---"
if (Test-Path $resultPath) {
    Get-Content $resultPath
} else {
    Write-Host "(无 result 文件)"
}

Write-Host "--- 探针日志 (后 60 行) ---"
$logPath = Join-Path $yyza 'tools\_nb_flip_probe.log'
if (Test-Path $logPath) {
    Get-Content $logPath -Tail 60
}

Write-Host "--- stdout ---"
if (Test-Path $outLog) {
    Get-Content $outLog
}

# 还原 archive_library.rpy（让并行 session 进度不丢）
$bak = Join-Path $yyza 'YYZA\game\systems\archive_library.rpy.disabled_by_me_test'
$dst = Join-Path $yyza 'YYZA\game\systems\archive_library.rpy'
if (Test-Path $bak) {
    Move-Item $bak $dst -Force
    Write-Host "已还原 archive_library.rpy"
}