[CmdletBinding()]
param([switch]$EnableWorker, [int]$OllamaPid = 0)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py)) { throw 'INSTALL_REQUIRED' }
if (Get-NetTCPConnection -LocalPort 9130 -State Listen -ErrorAction SilentlyContinue) { throw 'PORT_IN_USE' }
if ($EnableWorker -and $OllamaPid -le 0) { throw 'DEDICATED_OLLAMA_PID_REQUIRED' }
$names = @('ALODBE_BUSINESS_TOKEN','ALODBE_BUSINESS_DB','ALODBE_BUSINESS_ENABLE_WORKER','ALODBE_BUSINESS_OLLAMA_PID')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name,'Process') }
try {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $env:ALODBE_BUSINESS_TOKEN = [Convert]::ToBase64String($bytes)
    $env:ALODBE_BUSINESS_DB = Join-Path $root 'var\jobs.sqlite3'
    $env:ALODBE_BUSINESS_ENABLE_WORKER = if ($EnableWorker) { '1' } else { '0' }
    if ($EnableWorker) { $env:ALODBE_BUSINESS_OLLAMA_PID = [string]$OllamaPid } else { Remove-Item Env:ALODBE_BUSINESS_OLLAMA_PID -ErrorAction SilentlyContinue }
    Write-Host 'LOCAL PREVIEW ONLY - no HTTPS or physical RAM cap'
    Write-Host ('Local access token: ' + $env:ALODBE_BUSINESS_TOKEN)
    Push-Location $root
    try {
        & $py -m uvicorn business_ai.panel:app --host 127.0.0.1 --port 9130 --workers 1 --no-proxy-headers
        if ($LASTEXITCODE -ne 0) { throw 'PREVIEW_FAILED' }
    } finally { Pop-Location }
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$previous[$name],'Process') }
}
