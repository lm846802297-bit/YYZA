$ErrorActionPreference = 'Continue'
$renpy = 'C:\Renpy\renpy-8.5.3-sdk\renpy.exe'
$yyza = 'C:\Users\84680\Desktop\有翼之暗开发项目（副本）'
$logDir = $env:TEMP
$outLog = Join-Path $logDir 'rap_stdout.log'
$errLog = Join-Path $logDir 'rap_stderr.log'

$env:YYZA_NB_FLIP_PROBE = '1'
$env:YYZA_NB_FLIP_MODE = 'ingame'

Write-Host "start launch"
Write-Host "renpy=$renpy"
Write-Host "yyza=$yyza"

$proc = Start-Process -FilePath $renpy -ArgumentList $yyza -WorkingDirectory $yyza -RedirectStandardOutput $outLog -RedirectStandardError $errLog -PassThru
Write-Host "pid=$($proc.Id)"

Start-Sleep -Seconds 8
$proc.Refresh()

if ($proc.HasExited) {
    Write-Host "exited code=$($proc.ExitCode)"
} else {
    Write-Host "running MainWindowHandle=$($proc.MainWindowHandle) Title=$($proc.MainWindowTitle)"
}

Write-Host "--- stdout ---"
if (Test-Path $outLog) {
    Get-Content $outLog -TotalCount 50
} else {
    Write-Host "(no stdout file)"
}
Write-Host "--- stderr ---"
if (Test-Path $errLog) {
    Get-Content $errLog -TotalCount 30
} else {
    Write-Host "(no stderr file)"
}

$resultPath = Join-Path $yyza 'tools\_nb_flip_result.txt'
if (Test-Path $resultPath) {
    Write-Host "--- result ---"
    Get-Content $resultPath
}