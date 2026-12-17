[CmdletBinding()]
param([string]$OllamaExe = '')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py -PathType Leaf)) { throw 'INSTALL_REQUIRED' }
$previous = $env:ALODBE_BUSINESS_ROOT
try {
    $env:ALODBE_BUSINESS_ROOT = $root
    Push-Location $root
    try {
        if ($OllamaExe) {
            & $py -m business_ai.windows_supervisor --ollama-exe $OllamaExe
        } else {
            & $py -m business_ai.windows_supervisor
        }
        if ($LASTEXITCODE -ne 0) { throw 'GUARDED_START_FAILED' }
    } finally { Pop-Location }
} finally { $env:ALODBE_BUSINESS_ROOT = $previous }
