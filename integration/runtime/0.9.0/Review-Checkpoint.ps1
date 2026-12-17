[CmdletBinding()]
param([Parameter(Mandatory)][string]$World,[Parameter(Mandatory)][ValidatePattern('^T[0-5]$')][string]$Checkpoint)
$ErrorActionPreference='Stop'
& "$PSScriptRoot\Invoke-Live.ps1" -Mode review -World $World -Checkpoint $Checkpoint
