param([string]$Destination = "")
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
if (-not $Destination) { $Destination = Join-Path $repoRoot ("backups/haven-" + (Get-Date -Format "yyyyMMdd-HHmmss")) }
New-Item -ItemType Directory -Force -Path $Destination | Out-Null
$filesPath = Join-Path $repoRoot "data/files"
if (-not (Test-Path (Join-Path $repoRoot ".env"))) { throw "Copy .env.example to .env and configure it before backing up." }
Push-Location $repoRoot
try {
    docker compose stop api
    docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /backups/haven-db.dump'
    if ($LASTEXITCODE -ne 0) { throw "Database backup failed." }
    Copy-Item -LiteralPath (Join-Path $repoRoot "backups/haven-db.dump") -Destination $Destination
    if (Test-Path $filesPath) { Copy-Item -LiteralPath $filesPath -Destination (Join-Path $Destination "files") -Recurse }
    Copy-Item -LiteralPath (Join-Path $repoRoot ".env") -Destination (Join-Path $Destination ".env")
    $manifest = Get-ChildItem -LiteralPath $Destination -File -Recurse | Get-FileHash -Algorithm SHA256 | ForEach-Object { "$($_.Hash) *$($_.Path.Substring($Destination.Length + 1))" }
    $manifest | Set-Content -LiteralPath (Join-Path $Destination "SHA256SUMS.txt")
    Write-Output "HAVEN backup created at $Destination"
}
finally {
    docker compose start api | Out-Null
    Pop-Location
}
