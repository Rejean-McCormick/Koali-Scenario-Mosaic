[CmdletBinding()]
param([int]$KxApiPort=21131)
$ErrorActionPreference='Stop'
$Root = Join-Path $env:LOCALAPPDATA 'Koali\KSM\ik-080'
$Kx = 'C:\mycode\Konnaxion\Konnaxion'
$Orgo = 'C:\mycode\Orgo\Orgo'
# Check owner source before any change and refresh the already qualified 0.7 data.
python "$PSScriptRoot\Patch-Adapters.py" --konnaxion $Kx --orgo $Orgo
if ($LASTEXITCODE -ne 0) { throw 'Owner source mismatch' }
& "$PSScriptRoot\..\0.7.0\Refresh-KSM.ps1"
New-Item -ItemType Directory -Path $Root -Force | Out-Null
# Restrict credentials to this Windows user and SYSTEM; no tokens in repo.
$Sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
& icacls.exe $Root /inheritance:r /grant:r "*${Sid}:(OI)(CI)F" '*S-1-5-18:(OI)(CI)F' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Credential directory ACL failed' }
python "$PSScriptRoot\Prepare-Routes.py" --directory $Root --port $KxApiPort
if ($LASTEXITCODE -ne 0) { throw 'Route preparation stopped' }
Write-Host 'Prepared only. No adapter source patch, no service restart.' -ForegroundColor Green
