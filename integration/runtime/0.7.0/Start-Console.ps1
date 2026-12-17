$ErrorActionPreference = 'Stop'
$Public = Join-Path $PSScriptRoot 'data\public-local'
if (!(Test-Path -LiteralPath (Join-Path $Public 'index.html'))) { throw 'Run Refresh-KSM.ps1 or Prepare-KSM.ps1 first.' }
Write-Host 'Console: http://127.0.0.1:4324 (Ctrl+C to stop)'
python -m http.server 4324 --bind 127.0.0.1 --directory $Public
if ($LASTEXITCODE -ne 0) { throw 'Console failed' }
