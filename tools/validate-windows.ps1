# Run in a disposable Windows x64 VM/CI user, from the repository root.
$ErrorActionPreference = 'Stop'
python tools/build.py
if ($LASTEXITCODE) { throw 'Build failed' }
$dest = Join-Path $env:TEMP ('微信 Reader install ' + [guid]::NewGuid().ToString('N'))
$exe = (Resolve-Path 'out/WeChat-Local-Reader-Setup-x64.exe').Path
$proc = Start-Process -FilePath $exe -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',('/DIR="' + $dest + '"')) -Wait -PassThru
if ($proc.ExitCode) { throw "Installer: $($proc.ExitCode)" }
python tests/installed.py $dest
if ($LASTEXITCODE) { throw 'Reader integration failed' }
$p = Start-Process (Join-Path $dest 'unins000.exe') -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait -PassThru
if ($p.ExitCode -or (Test-Path (Join-Path $dest 'node/node.exe'))) { throw 'Uninstall failed' }

