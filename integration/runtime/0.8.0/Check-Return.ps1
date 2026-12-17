$ErrorActionPreference='Stop'
$Secret = Get-Content -LiteralPath "$env:LOCALAPPDATA\Koali\KSM\orgo-050.credential" | ConvertTo-SecureString
if (Test-Path Env:KSM_PASSWORD) { throw 'Use a fresh shell.' }
$env:KSM_PASSWORD = [System.Net.NetworkCredential]::new('', $Secret).Password
$env:PYTHONUTF8='1'
try {
    python "$PSScriptRoot\Check-Return.py"
    $Code=$LASTEXITCODE
    if ($Code -eq 0 -or $Code -eq 2) {
        Start-Process (Join-Path $PSScriptRoot 'data\return-report.html')
    }
    if ($Code -ne 0) { throw 'Return qualification incomplete (see report or logs).' }
}
finally { Remove-Item Env:KSM_PASSWORD -ErrorAction SilentlyContinue; $Secret.Dispose() }
