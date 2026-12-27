$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue
py -3 -m PyInstaller --noconfirm --clean LimitNotch.spec
if (-not (Test-Path "dist\LimitNotch.exe")) {
    throw "dist\LimitNotch.exe was not created"
}
$sizeMb = [math]::Round((Get-Item "dist\LimitNotch.exe").Length / 1MB, 1)
Write-Host "Built: dist\LimitNotch.exe ($sizeMb MB)"
