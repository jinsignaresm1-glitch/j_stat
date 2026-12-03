# SPDX-License-Identifier: GPL-3.0-only
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

if (-not (Test-Path -LiteralPath '.build_env\Scripts\python.exe')) {
    py -3 -m venv .build_env
}
$python = Join-Path $PSScriptRoot '.build_env\Scripts\python.exe'
& $python -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw 'No se pudieron instalar las dependencias de compilación.' }
& $python tools\empaquetar_complemento.py
if ($LASTEXITCODE -ne 0) { throw 'No se pudo empaquetar el complemento incluido.' }
$version = (& $python -c 'from jstat_base import VERSION; print(VERSION)').Trim()
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Versión de aplicación no válida.' }
$distVersion = Join-Path (Join-Path $PSScriptRoot 'dist') $version
& $python -m PyInstaller --clean --noconfirm --distpath $distVersion j_stat.spec
if ($LASTEXITCODE -ne 0) { throw 'Falló la compilación.' }
Write-Host "Ejecutable: $distVersion\j_stat.exe"
$iscc = Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'
if (-not (Test-Path -LiteralPath $iscc)) {
    $iscc = 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
}
if (Test-Path -LiteralPath $iscc) {
    & $iscc 'j_stat_instalador.iss'
    if ($LASTEXITCODE -ne 0) { throw 'Falló la creación del instalador.' }
    Write-Host "Instalador: $distVersion\j_stat_instalador.exe"
} else {
    Write-Host 'Inno Setup no está instalado. El ejecutable portable está listo y se conserva el archivo .iss.'
}
