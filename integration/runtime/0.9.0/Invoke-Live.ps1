[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('serve','check','review','resolve','next')][string]$Mode,
      [string]$World,[string]$Checkpoint)
$ErrorActionPreference='Stop'
if (Test-Path Env:KSM_PASSWORD) { throw 'Utiliser une nouvelle console PS7.' }
$Secret=Get-Content -LiteralPath "$env:LOCALAPPDATA\Koali\KSM\orgo-050.credential" | ConvertTo-SecureString
$env:KSM_PASSWORD=[System.Net.NetworkCredential]::new('', $Secret).Password
$env:PYTHONUTF8='1'
try {
    $Arguments=@("$PSScriptRoot\Live-Editorial.py",$Mode)
    if ($World) { $Arguments+=@('--world',$World) }
    if ($Checkpoint) { $Arguments+=@('--checkpoint',$Checkpoint) }
    & python @Arguments
    if ($LASTEXITCODE -ne 0) { throw 'KSM 0.9.0 interrompu; aucun reset automatique.' }
} finally {
    Remove-Item Env:KSM_PASSWORD -ErrorAction SilentlyContinue
    $Secret.Dispose()
}
