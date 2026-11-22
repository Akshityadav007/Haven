param([string]$Destination = "")
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$age = Get-Command age -ErrorAction SilentlyContinue
$recipient = $env:AGE_RECIPIENT
if (-not $age) { throw "Install age and make its executable available in PATH before backing up." }
if (-not $recipient -or $recipient -notmatch '^age1[0-9a-z]{20,}$') { throw "Set AGE_RECIPIENT to the public age1... recipient. Keep its private identity outside this computer and outside the backup." }
if (-not (Test-Path (Join-Path $repoRoot ".env"))) { throw "Copy .env.example to .env and configure it before backing up." }
if (-not $Destination) { $Destination = Join-Path $repoRoot ("backups/haven-" + (Get-Date -Format "yyyyMMdd-HHmmss")) }
$Destination = [System.IO.Path]::GetFullPath($Destination)
New-Item -ItemType Directory -Force -Path $Destination | Out-Null
$backupName = "haven-" + (Get-Date -Format "yyyyMMdd-HHmmss") + "-" + [guid]::NewGuid().ToString("N")
$encryptedPath = Join-Path $Destination "$backupName.zip.age"
$staging = Join-Path $repoRoot ("backups/.staging-" + [guid]::NewGuid().ToString("N"))
$archive = Join-Path ([System.IO.Path]::GetTempPath()) "$backupName.zip"
$apiWasRunning = $false
New-Item -ItemType Directory -Force -Path $staging | Out-Null
Push-Location $repoRoot
try {
    $runningServices = docker compose ps --services --status running
    if ($LASTEXITCODE -ne 0) { throw "Could not inspect Compose service state." }
    $apiWasRunning = $runningServices -contains "api"
    docker compose stop api
    if ($LASTEXITCODE -ne 0) { throw "Could not stop the Haven API for a consistent backup." }

    $dumpPath = Join-Path $staging "haven-db.dump"
    $containerDumpPath = "/backups/" + (Split-Path $staging -Leaf) + "/haven-db.dump"
    docker compose exec -T db sh -c ('pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "' + $containerDumpPath + '"')
    if ($LASTEXITCODE -ne 0) { throw "Database backup failed." }

    $filesPath = Join-Path $repoRoot "data/files"
    if (Test-Path $filesPath) { Copy-Item -LiteralPath $filesPath -Destination (Join-Path $staging "files") -Recurse }
    Copy-Item -LiteralPath (Join-Path $repoRoot ".env") -Destination (Join-Path $staging ".env")
    $manifest = Get-ChildItem -LiteralPath $staging -File -Recurse | Get-FileHash -Algorithm SHA256 | ForEach-Object { "$($_.Hash) *$($_.Path.Substring($staging.Length + 1))" }
    $manifest | Set-Content -LiteralPath (Join-Path $staging "SHA256SUMS.txt") -Encoding ascii
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::CreateFromDirectory($staging, $archive, [System.IO.Compression.CompressionLevel]::Optimal, $false)

    & $age.Source --recipient $recipient --output $encryptedPath $archive
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $encryptedPath)) { throw "age encryption failed; no plaintext backup was retained." }
    Write-Output "Encrypted HAVEN backup created at $encryptedPath"
}
finally {
    Remove-Item -LiteralPath $staging -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $archive -Force -ErrorAction SilentlyContinue
    if ($apiWasRunning) { docker compose start api | Out-Null }
    Pop-Location
}
