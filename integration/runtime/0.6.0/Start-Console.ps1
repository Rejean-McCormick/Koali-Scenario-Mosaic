[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$Public = Join-Path $PSScriptRoot 'data\public-local'
$Receipt = Join-Path $PSScriptRoot 'data\final-receipt.json'
if (!(Test-Path -LiteralPath $Receipt) -or !(Test-Path -LiteralPath (Join-Path $Public 'index.html'))) {
    throw 'Activation non qualifiee : aucune console de succes disponible.'
}
Write-Host 'Console locale: http://127.0.0.1:4323/'
Write-Host 'Ctrl+C to stop. Only generated HTML is served (no journal, password or token).'
python -m http.server 4323 --bind 127.0.0.1 --directory $Public
if ($LASTEXITCODE -ne 0) { throw 'Console failed' }
