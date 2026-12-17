$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py)) { throw 'INSTALL_REQUIRED' }
if (Get-NetTCPConnection -LocalPort 9130 -State Listen -ErrorAction SilentlyContinue) { throw 'PORT_IN_USE' }
& $py -m uvicorn business_ai.panel:app --host 127.0.0.1 --port 9130
if ($LASTEXITCODE -ne 0) { throw 'PREVIEW_FAILED' }
