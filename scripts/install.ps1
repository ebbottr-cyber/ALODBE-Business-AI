[CmdletBinding()]
param([string]$Python = 'C:\Python312\python.exe')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (!(Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'PYTHON_NOT_FOUND' }
& $Python -m venv (Join-Path $root '.venv')
if ($LASTEXITCODE -ne 0) { throw 'VENV_FAILED' }
$py = Join-Path $root '.venv\Scripts\python.exe'
& $py -m pip install "$root[test]"
if ($LASTEXITCODE -ne 0) { throw 'INSTALL_FAILED' }
& $py -m pytest (Join-Path $root 'tests') -q -k 'not test_feed'
if ($LASTEXITCODE -ne 0) { throw 'TEST_FAILED' }
Write-Host 'CORE_INSTALL_COMPLETE; OPTIONAL_INTEGRATIONS_NOT_INSTALLED; AUTOSTART_OFF'
