$ErrorActionPreference = 'Stop'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $compiler /nologo /optimize+ /target:library /codepage:65001 /reference:System.Drawing.dll /reference:System.Windows.Forms.dll "/out:$PSScriptRoot\lib\Hniu.Tray.dll" "$PSScriptRoot\TrayMenu.cs" "$PSScriptRoot\FloatingBall.cs"
if ($LASTEXITCODE) { throw 'Tray renderer compilation failed.' }
