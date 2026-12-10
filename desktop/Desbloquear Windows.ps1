# Remove a marca de arquivo baixado da internet (Mark-of-the-Web) na pasta extraida
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host "Desbloqueando arquivos do ENEM IA PRO em: $root" -ForegroundColor Cyan
Get-ChildItem -Path $root -Recurse -File | ForEach-Object {
    try { Unblock-File -Path $_.FullName -ErrorAction SilentlyContinue } catch {}
}
$parent = Split-Path -Parent $root
if (Test-Path (Join-Path $parent "app.py")) {
    Get-ChildItem -Path $parent -Recurse -File | ForEach-Object {
        try { Unblock-File -Path $_.FullName -ErrorAction SilentlyContinue } catch {}
    }
}
Write-Host "Concluido! Se o Windows 11 Smart App Control ainda bloquear o .exe por falta de certificado pago, execute 'Iniciar ENEM IA PRO.bat'." -ForegroundColor Green
Pause
