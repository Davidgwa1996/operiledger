param([switch]$Demo)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Install Docker Desktop with Linux containers.' }
    docker info --format '{{.OSType}}' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop and wait for its engine to be ready.' }
    & "$PSScriptRoot/init-local.ps1"
    docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Check the local Compose configuration and .env.' }
    docker compose up --build --wait -d app
    if ($LASTEXITCODE -ne 0) { throw 'Local startup failed. Inspect docker compose logs app.' }
    $deadline = (Get-Date).AddSeconds(90)
    do {
        try {
            & "$PSScriptRoot/check-local.ps1"
            break
        } catch {
            if ((Get-Date) -ge $deadline) { throw }
            Start-Sleep -Seconds 2
        }
    } while ($true)
    if ($Demo) {
        docker compose exec -T app python manage.py seed_demo
        if ($LASTEXITCODE -ne 0) { throw 'The app started but the fictional business could not be prepared.' }
    }
} finally { Pop-Location }
