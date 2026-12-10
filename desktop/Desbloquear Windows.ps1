$root = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path (Join-Path $root "enem_app_native.py"))) { $root = $PSScriptRoot }
Get-ChildItem -Path $root -Recurse -Force -ErrorAction SilentlyContinue | ForEach-Object {
  try { Unblock-File -Path $_.FullName -ErrorAction SilentlyContinue } catch {}
  try { Remove-Item -Path ($_.FullName + ":Zone.Identifier") -Force -ErrorAction SilentlyContinue } catch {}
}
Write-Host "Arquivos desbloqueados em: $root"
