[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$OllamaExe)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (!(Test-Path -LiteralPath $OllamaExe -PathType Leaf)) { throw 'OLLAMA_NOT_FOUND' }
if (Get-NetTCPConnection -LocalPort 11435 -State Listen -ErrorAction SilentlyContinue) { throw 'MODEL_PORT_IN_USE' }
$names = @('OLLAMA_HOST','OLLAMA_MODELS','OLLAMA_NUM_PARALLEL','OLLAMA_MAX_LOADED_MODELS','OLLAMA_NO_CLOUD')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name,'Process') }
try {
    $env:OLLAMA_HOST = '127.0.0.1:11435'
    $env:OLLAMA_MODELS = Join-Path $root 'var\ollama-models'
    $env:OLLAMA_NUM_PARALLEL = '1'
    $env:OLLAMA_MAX_LOADED_MODELS = '1'
    $env:OLLAMA_NO_CLOUD = '1'
    New-Item -ItemType Directory -Force -Path $env:OLLAMA_MODELS | Out-Null
    Write-Host 'Dedicated local preview; no model download, no autostart, no hard RAM cap.'
    & $OllamaExe serve
    if ($LASTEXITCODE -ne 0) { throw 'OLLAMA_FAILED' }
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$previous[$name],'Process') }
}
