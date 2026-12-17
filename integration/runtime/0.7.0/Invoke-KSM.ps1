[CmdletBinding()]
param(
    [ValidateSet('refresh','prepare','start')][string]$Mode = 'refresh',
    [string]$World,
    [string]$Checkpoint,
    [string]$Konnaxion = 'C:\mycode\Konnaxion\Konnaxion',
    [string]$KonnaxionWorlds = 'C:\mycode\Konnaxion\Konnaxion_Worlds',
    [string]$Orgo = 'C:\mycode\Orgo\Orgo',
    [string]$OrgoWorlds = 'C:\mycode\Orgo\Orgo_Worlds'
)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$Credential = Join-Path $env:LOCALAPPDATA 'Koali\KSM\orgo-050.credential'
if (!(Test-Path -LiteralPath $Credential)) { throw 'Existing 0.6.0 DPAPI credential missing; do not generate a new password.' }
if (Test-Path Env:KSM_PASSWORD) { throw 'KSM_PASSWORD already exists in this process; use a fresh shell.' }
$Secret = Get-Content -LiteralPath $Credential | ConvertTo-SecureString
$env:KSM_PASSWORD = [System.Net.NetworkCredential]::new('', $Secret).Password
try {
    $ArgsList = @(
        (Join-Path $PSScriptRoot 'Integrate.py'),
        '--mode', $Mode,
        '--konnaxion', $Konnaxion,
        '--konnaxion-worlds', $KonnaxionWorlds,
        '--orgo', $Orgo,
        '--orgo-worlds', $OrgoWorlds
    )
    if ($Mode -eq 'start') {
        if (!$World -or $Checkpoint -notmatch '^T[0-5]$') { throw 'Specify -World ksm-... -Checkpoint T0..T5.' }
        $ArgsList += @('--world', $World, '--checkpoint', $Checkpoint)
    }
    python @ArgsList
    if ($LASTEXITCODE -ne 0) { throw 'KSM stopped; no automatic reset or cleanup of runtime data.' }
}
finally {
    Remove-Item Env:KSM_PASSWORD -ErrorAction SilentlyContinue
    $Secret.Dispose()
}
