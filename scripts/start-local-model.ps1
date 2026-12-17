[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$OllamaExe)
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'start-guarded.ps1') -OllamaExe $OllamaExe
if ($LASTEXITCODE -ne 0) { throw 'GUARDED_START_FAILED' }
