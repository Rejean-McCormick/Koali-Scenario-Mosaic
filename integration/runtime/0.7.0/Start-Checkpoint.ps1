param([Parameter(Mandatory)][string]$World,[Parameter(Mandatory)][string]$Checkpoint)
$ErrorActionPreference = 'Stop'
& "$PSScriptRoot\Invoke-KSM.ps1" -Mode start -World $World -Checkpoint $Checkpoint
