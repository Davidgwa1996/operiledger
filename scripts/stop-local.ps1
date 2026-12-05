$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    docker compose stop app db
    if ($LASTEXITCODE -ne 0) { throw 'Could not stop the local app and database.' }
    Write-Output 'Local app and development database stopped. The database volume is retained.'
} finally { Pop-Location }
