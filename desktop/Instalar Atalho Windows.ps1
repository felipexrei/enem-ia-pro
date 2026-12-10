$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$projRoot = if (Test-Path (Join-Path $root "app.py")) { $root } else { Split-Path -Parent $root }
$targetBat = Join-Path $projRoot "desktop\Iniciar ENEM IA PRO.bat"
if (-not (Test-Path $targetBat)) { $targetBat = Join-Path $root "Iniciar ENEM IA PRO.bat" }
$iconPath = Join-Path $projRoot "static\icon.ico"
$desktop = [Environment]::GetFolderPath("Desktop")
$lnkPath = Join-Path $desktop "ENEM IA PRO.lnk"

$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut($lnkPath)
$sc.TargetPath = $targetBat
$sc.WorkingDirectory = $projRoot
if (Test-Path $iconPath) { $sc.IconLocation = $iconPath }
$sc.Description = "ENEM IA PRO Beta 2.2"
$sc.Save()

Write-Host "Atalho criado na Area de Trabalho: $lnkPath" -ForegroundColor Green
Pause
