[CmdletBinding()]
param([switch]$EnableWorker, [int]$OllamaPid = 0)
$ErrorActionPreference = 'Stop'
if ($EnableWorker -or $OllamaPid) { throw 'USE_START_GUARDED_WITH_DEDICATED_OLLAMA_EXE' }
& (Join-Path $PSScriptRoot 'start-guarded.ps1')
if ($LASTEXITCODE -ne 0) { throw 'GUARDED_START_FAILED' }
