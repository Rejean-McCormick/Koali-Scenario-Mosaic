[CmdletBinding()]
param([Parameter(Mandatory)][string]$World)
$ErrorActionPreference='Stop'
& "$PSScriptRoot\Invoke-Live.ps1" -Mode next -World $World
