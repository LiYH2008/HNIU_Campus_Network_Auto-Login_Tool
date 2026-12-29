$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
& "$PSScriptRoot\build-tray.ps1"
$python = Join-Path $PSScriptRoot '.env\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) {
    python -m venv .env
    & $python -m pip install -r requirements.txt
    if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
}
& $python make_icons.py
if ($LASTEXITCODE) { throw 'Icon generation failed.' }
& $python -m PyInstaller --noconfirm --clean --windowed --onefile --noupx --log-level WARN  --name HNIU.By.LiYH.v2.0.3 --distpath ..\dist --icon icons\app.ico --version-file version.txt --add-data 'app.js;.' --add-data 'app.html;.' --add-data 'app.css;.' --add-data 'lib;lib' --add-data 'icons;icons' --collect-all pythonnet --collect-all clr_loader client.py
if ($LASTEXITCODE) { throw 'Build failed.' }
Get-Item -LiteralPath '..\dist\HNIU.By.LiYH.v2.0.3.exe' | Select-Object Name,Length,LastWriteTime
