$root = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path (Join-Path $root "enem_app_native.py"))) { $root = $PSScriptRoot }

$shell = New-Object -ComObject WScript.Shell
$shortcutPath = Join-Path ([Environment]::GetFolderPath("Desktop")) "ENEM IA PRO.lnk"
$shortcut = $shell.CreateShortcut($shortcutPath)

$exePath = Join-Path $root "ENEM_IA_PRO\ENEM_IA_PRO.exe"
$vbsPath = Join-Path $root "desktop\Abrir ENEM IA PRO (Sem Janela CMD).vbs"

if (Test-Path $vbsPath) {
  $shortcut.TargetPath = "wscript.exe"
  $shortcut.Arguments = "//nologo `"$vbsPath`""
} elseif (Test-Path $exePath) {
  $shortcut.TargetPath = $exePath
} else {
  $shortcut.TargetPath = "pythonw.exe"
  $shortcut.Arguments = "`"$(Join-Path $root 'enem_app_native.py')`""
}

$shortcut.WorkingDirectory = $root
$iconIco = Join-Path $root "static\icon.ico"
if (Test-Path $iconIco) { $shortcut.IconLocation = "$iconIco,0" }
$shortcut.Save()
Write-Host "Atalho criado em: $shortcutPath"
