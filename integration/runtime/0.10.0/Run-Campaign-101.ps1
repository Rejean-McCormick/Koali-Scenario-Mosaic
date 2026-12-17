[CmdletBinding()]
param([switch]$Apply,[ValidateRange(1,100)][int]$MaxRounds=50)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
if (!$Apply) {
    python "$PSScriptRoot\Campaign-101.py"
    if ($LASTEXITCODE -ne 0) { throw 'Plan non qualifie.' }
    return
}
if (Test-Path Env:KSM_PASSWORD) { throw 'Utiliser une nouvelle console PS7.' }
$Secret=Get-Content -LiteralPath "$env:LOCALAPPDATA\Koali\KSM\orgo-050.credential" | ConvertTo-SecureString
$env:KSM_PASSWORD=[System.Net.NetworkCredential]::new('', $Secret).Password
try {
    python "$PSScriptRoot\Campaign-101.py" --apply --max-rounds $MaxRounds
    if ($LASTEXITCODE -ne 0) { throw 'Campagne 0.10.1 interrompue; inspecter le journal puis relancer sans reset.' }
} finally {
    Remove-Item Env:KSM_PASSWORD -ErrorAction SilentlyContinue
    $Secret.Dispose()
}
