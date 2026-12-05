$ErrorActionPreference = 'Stop'
$target = Join-Path (Split-Path -Parent $PSScriptRoot) '.env'
function New-LocalKey([int]$length) {
    $bytes = New-Object byte[] $length
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($bytes) } finally { $generator.Dispose() }
    return [Convert]::ToBase64String($bytes).Replace('+','-').Replace('/','_')
}
if (Test-Path -LiteralPath $target) { Write-Output 'Existing local .env retained.'; return }
$lines = @("DJANGO_SECRET_KEY=$(New-LocalKey 64)", "FIELD_ENCRYPTION_KEY=$(New-LocalKey 32)", "POSTGRES_PASSWORD=$((New-LocalKey 32).TrimEnd('='))", "OPERILEDGER_TEST_PASSWORD=$((New-LocalKey 32).TrimEnd('='))")
$stream = [IO.File]::Open($target, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
try {
    $bytes = [Text.Encoding]::UTF8.GetBytes(($lines -join [Environment]::NewLine))
    $stream.Write($bytes, 0, $bytes.Length)
} finally { $stream.Dispose() }
Write-Output 'Created independent local credentials in the ignored .env file.'
