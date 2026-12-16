[CmdletBinding()]
param(
    [string]$Mosaic='C:\mycode\kOA-Linux\Koali_Scenario_Mosaic',
    [string]$Konnaxion='C:\mycode\Konnaxion\Konnaxion',
    [string]$KonnaxionWorlds='C:\mycode\Konnaxion\Konnaxion_Worlds',
    [string]$Orgo='C:\mycode\Orgo\Orgo',
    [string]$OrgoWorlds='C:\mycode\Orgo\Orgo_Worlds',
    [string]$Framework='C:\mycode\Kristal\Kristal-Framework',
    [string]$KnowledgeRoot='C:\mycode\Kristal\kristal-public',
    [switch]$Apply
)
$ErrorActionPreference='Stop'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:PYTHONDONTWRITEBYTECODE='1'
$NativeArgs=@('--mosaic',$Mosaic,'--konnaxion',$Konnaxion,'--konnaxion-worlds',$KonnaxionWorlds,'--orgo',$Orgo,'--orgo-worlds',$OrgoWorlds,'--framework',$Framework,'--knowledge-root',$KnowledgeRoot)
try {
    if ($Apply) {
        if (Test-Path Env:KSM_PASSWORD) { throw 'KSM_PASSWORD already set; remove it first.' }
        $Secret=Read-Host 'Mot de passe synthetique des 13 organisations Orgo (12+ caracteres; garder le meme pour une reprise)' -AsSecureString
        $Plain=[System.Net.NetworkCredential]::new('', $Secret).Password
        if ($Plain.Length -lt 12 -or $Plain.Length -gt 200) { throw '12 a 200 caracteres requis' }
        $env:KSM_PASSWORD=$Plain
        $Plain=$null
        $NativeArgs+= '--apply'
    }
    python (Join-Path $PSScriptRoot 'Activate.py') @NativeArgs
    if ($LASTEXITCODE -ne 0) { throw 'KSM activation stopped; inspect error and do not force.' }
}
finally {
    if ($Apply) { Remove-Item Env:KSM_PASSWORD -ErrorAction SilentlyContinue }
    if ($Secret) { $Secret.Dispose() }
}
