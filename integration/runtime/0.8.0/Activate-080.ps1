[CmdletBinding()]
param([switch]$AllowControlledRestart)
$ErrorActionPreference='Stop'
if (!$AllowControlledRestart) { throw 'Explicit -AllowControlledRestart required: Konnaxion autoreload and Orgo worker replacement.' }
$Kx = 'C:\mycode\Konnaxion\Konnaxion'
$Orgo = 'C:\mycode\Orgo\Orgo'
$Root = Join-Path $env:LOCALAPPDATA 'Koali\KSM\ik-080'
$Overlay = Join-Path $Root 'worker.compose.json'
if (!(Test-Path -LiteralPath $Overlay)) { throw 'Run Prepare-080.ps1 first.' }
$Route = Get-Content -LiteralPath (Join-Path $Root 'orgo-routes.json') -Raw | ConvertFrom-Json
$Port = ([uri]$Route.routes[0].endpoint).Port
$Base = Join-Path $Orgo 'docker-compose.yml'
Push-Location $Orgo
try {
    # Preserve and check non-worker container identities. Do not start or stop them.
    $Services = @('postgres','api','web')
    $Before = @{}
    foreach ($S in $Services) {
        $Before[$S] = (& docker compose -f $Base ps -q $S | Out-String).Trim()
        if ($LASTEXITCODE -ne 0 -or !$Before[$S]) { throw "Missing running service: $S" }
    }
    $OldWorker = (& docker compose -f $Base ps -q worker | Out-String).Trim()
    if (!$OldWorker) { throw 'Existing worker required.' }
    # Reject changes in effective legacy worker environment rather than silently
    # recreating the worker with a different .env. Values are never printed.
    $ExistingEnvLines = (& docker inspect --format '{{json .Config.Env}}' $OldWorker | Out-String)
    if ($LASTEXITCODE -ne 0) { throw 'Worker environment inspection failed.' }
    $ExistingEnv = @{}
    foreach ($Line in ($ExistingEnvLines | ConvertFrom-Json)) {
        $Pair = $Line.Split('=',2)
        $ExistingEnv[$Pair[0]] = $Pair[1]
    }
    $ConfigJson = (& docker compose -f $Base config --format json | Out-String)
    if ($LASTEXITCODE -ne 0) { throw 'Compose configuration inspection failed.' }
    $ExpectedEnv = ($ConfigJson | ConvertFrom-Json -AsHashtable).services.worker.environment
    foreach ($Name in $ExpectedEnv.Keys) {
        if (!$ExistingEnv.ContainsKey($Name) -or [string]$ExistingEnv[$Name] -cne [string]$ExpectedEnv[$Name]) { throw "Existing worker environment differs from current Compose: $Name. No restart." }
    }
    Remove-Variable ExistingEnvLines, ExistingEnv, ConfigJson, ExpectedEnv -ErrorAction SilentlyContinue
    Write-Host 'PASS existing worker environment unchanged'

    # Host reachability from existing worker; no credential and no mutation.
    @"
fetch('http://host.docker.internal:$Port/health/ready/',{redirect:'error',signal:AbortSignal.timeout(5000)}).then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))
"@ | docker compose -f $Base exec -T worker node -
    if ($LASTEXITCODE -ne 0) { throw 'Konnaxion backend not accessible from existing worker. No patches made.' }
    python "$PSScriptRoot\Patch-Adapters.py" --konnaxion $Kx --orgo $Orgo --apply
    if ($LASTEXITCODE -ne 0) { throw 'Patch stopped' }
    Push-Location "$Kx\backend"
    try {
        & .\.venv\Scripts\python.exe .\manage.py check --settings=config.settings.local
        if ($LASTEXITCODE -ne 0) { throw 'Konnaxion check failed; worker not replaced.' }
    } finally { Pop-Location }
    # Wait for native backend autoreload. Invalid-token probe is non-mutating.
    $Ready = $false
    $ProbeBody = @{source=@{organization=$Route.routes[0].organization_id}} | ConvertTo-Json -Compress
    for ($i=0; $i -lt 20; $i++) {
        $Status = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/integrations/ik/konnaxion/ksm-return/" -Method Post -ContentType 'application/json' -Body $ProbeBody -SkipHttpErrorCheck -TimeoutSec 10
        if ($Status.StatusCode -eq 401 -and $Status.Content -match 'IK_UNAUTHENTICATED') { $Ready=$true; break }
        Start-Sleep -Seconds 2
    }
    if (!$Ready) { throw 'Konnaxion native endpoint not loaded. Restart only its usual backend; then rerun this block.' }
    # Test the new endpoint from the existing worker before replacement, no token.
    @"
fetch('http://host.docker.internal:$Port/api/integrations/ik/konnaxion/ksm-return/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source:{organization:'$($Route.routes[0].organization_id)'}}),redirect:'error',signal:AbortSignal.timeout(10000)}).then(r=>process.exit(r.status===401?0:1)).catch(()=>process.exit(1))
"@ | docker compose -f $Base exec -T worker node -
    if ($LASTEXITCODE -ne 0) { throw 'Scoped endpoint not reachable from worker; old worker kept.' }
    # Build first while the existing worker continues; build includes native tsc.
    docker compose -f $Base -f $Overlay build worker
    if ($LASTEXITCODE -ne 0) { throw 'Worker build failed; old worker not replaced.' }
    docker compose -f $Base -f $Overlay up -d --no-deps --no-build worker
    if ($LASTEXITCODE -ne 0) { throw 'Worker activation failed; inspect logs. Do not reset the DB.' }
    foreach ($S in $Services) {
        $After = (& docker compose -f $Base ps -q $S | Out-String).Trim()
        if ($LASTEXITCODE -ne 0 -or $After -ne $Before[$S]) { throw "Unexpected service identity change: $S" }
    }
    # Verify mount shape without exposing tokens.
    @'
const fs=require('fs');const d=JSON.parse(fs.readFileSync('/run/koali-ksm/routes.json','utf8'));
if(d.universe!=='koali-scenario-mosaic'||d.routes.length!==13)process.exit(1);
console.log('PASS scoped worker registry: 13 routes');
'@ | docker compose -f $Base -f $Overlay exec -T worker node -
    if ($LASTEXITCODE -ne 0) { throw 'Worker scoped registry unavailable' }
    Write-Host 'ACTIVATED: scoped return publisher. Other service containers retained. Run Check-Return.ps1 after 60–90 seconds.' -ForegroundColor Green
}
finally { Pop-Location }
