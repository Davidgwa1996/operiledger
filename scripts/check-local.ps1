$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $binding = docker compose port app 8000
    if ($LASTEXITCODE -ne 0 -or "$binding" -notmatch '^127\.0\.0\.1:(\d+)$') {
        throw 'The local OperiLedger app has no loopback port. Run scripts/start-local.ps1.'
    }
    $url = 'http://localhost:' + $Matches[1]
    $ready = Invoke-RestMethod -Uri "$url/health/ready" -TimeoutSec 5
    if ($ready.status -ne 'ready') { throw 'Database, migrations or frontend unavailable.' }
    $page = Invoke-WebRequest -UseBasicParsing -Uri "$url/" -TimeoutSec 5
    if ($page.StatusCode -ne 200 -or $page.Content -notmatch 'id="root"') { throw 'Frontend entry point unavailable.' }
    $assets = @(
        @{ Pattern = '<script[^>]*src="(/assets/[^"]+\.js)"'; Type = 'javascript' }
        @{ Pattern = '<link[^>]*href="(/assets/[^"]+\.css)"'; Type = 'text/css' }
    )
    foreach ($asset in $assets) {
        $match = [regex]::Match($page.Content, $asset.Pattern)
        if (-not $match.Success) { throw 'The frontend entry is missing a compiled asset.' }
        $resource = Invoke-WebRequest -UseBasicParsing -Method Head -Uri ($url + $match.Groups[1].Value) -TimeoutSec 5
        if ($resource.StatusCode -ne 200 -or $resource.Headers['Content-Type'] -notmatch $asset.Type) {
            throw 'A compiled frontend asset is unavailable.'
        }
    }
    $manifest = Invoke-RestMethod -Uri "$url/manifest.webmanifest" -TimeoutSec 5
    if ($manifest.start_url -ne '/' -or $manifest.display -ne 'standalone') { throw 'Application manifest unavailable.' }
    $session = Invoke-RestMethod -Uri "$url/api/v1/auth/session" -TimeoutSec 5
    if ($session.authenticated -ne $false) { throw 'Unexpected anonymous session response.' }
    Write-Output "OperiLedger is ready at $url/"
} finally { Pop-Location }
