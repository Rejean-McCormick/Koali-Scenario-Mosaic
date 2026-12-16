param(
    [string]$Konnaxion = 'C:\mycode\Konnaxion\Konnaxion',
    [string]$Orgo = 'C:\mycode\Orgo\Orgo'
)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
python "$PSScriptRoot\Validate-Native.py" --konnaxion $Konnaxion --orgo $Orgo
if ($LASTEXITCODE -ne 0) { throw 'Native candidate validation failed.' }
