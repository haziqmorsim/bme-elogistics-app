<#
  deploy.ps1 - updates an app that is ALREADY set up on the VM.
  Lives in C:\apps\scripts\ on the VM. Run in PowerShell as Administrator:
    C:\apps\scripts\deploy.ps1 -App app1 -Zip C:\apps\releases\app1\app1-1.3.0.zip
  With database changes shipped in backend\db\migrations\:
    C:\apps\scripts\deploy.ps1 -App app1 -Zip ... -Migrations 004-add-orders.sql,005-orders-index.sql
#>
param(
  [Parameter(Mandatory)][ValidatePattern('^[a-z0-9-]+$')][string]$App,
  [Parameter(Mandatory)][string]$Zip,
  [string[]]$Migrations = @()
)
$ErrorActionPreference = 'Stop'
$root    = "C:\apps\$App"
$backups = "C:\apps\backups\$App"
$service = "$App-backend"
$stamp   = Get-Date -Format 'yyyyMMdd-HHmm'

# ---------- 1. CHECKS: nothing live is touched until all of these pass ----------
$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
  throw 'Open PowerShell with "Run as administrator" and try again.'
}
foreach ($p in "$root\deploy.json", "$root\frontend", "$root\backend", "$root\backend\.env",
               "$root\backend\$service.exe", "$root\backend\$service.xml", $Zip) {
  if (-not (Test-Path $p)) { throw "Missing: $p" }
}
if (-not (Get-Service $service -ErrorAction SilentlyContinue)) { throw "Service $service is not installed" }
$cfg = Get-Content "$root\deploy.json" -Raw | ConvertFrom-Json

$tmp = Join-Path $env:TEMP "$App-new"
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
Expand-Archive -Path $Zip -DestinationPath $tmp

$top = (Get-ChildItem $tmp | Select-Object -ExpandProperty Name | Sort-Object) -join ','
if ($top -ne 'backend,frontend') { throw "The zip must contain exactly frontend\ and backend\ at the top. Found: $top" }
foreach ($p in "$tmp\frontend\index.html", "$tmp\frontend\web.config",
               "$tmp\backend\package.json", "$tmp\backend\node_modules") {
  if (-not (Test-Path $p)) { throw "The zip is missing $p - wrong package?" }
}
if (Get-ChildItem "$tmp\backend", "$tmp\frontend" -Force -File -Filter '.env*') {
  throw 'The zip contains a .env file. Remove secrets from the package and rebuild it.'
}
foreach ($m in $Migrations) {
  if (-not (Test-Path "$tmp\backend\db\migrations\$m")) { throw "Migration not found in the zip: $m" }
}
$newVersion = (Get-Content "$tmp\backend\package.json" -Raw | ConvertFrom-Json).version
Write-Host "Checks passed. Deploying $App $newVersion ..." -ForegroundColor Cyan

# ---------- 2. STOP and BACK UP the current version ----------
Stop-Service $service
(Get-Service $service).WaitForStatus('Stopped', '00:00:30')
New-Item -ItemType Directory -Force $backups | Out-Null
$backup = "$backups\$App-$stamp"
robocopy $root $backup /E /NFL /NDL /NJH /NJS /R:2 /W:2 | Out-Null
if ($LASTEXITCODE -ge 8) {
  Start-Service $service
  throw "Backup failed (robocopy code $LASTEXITCODE). Nothing was changed and the old version was restarted."
}
Write-Host "Backed up the current version to $backup"

# ---------- 3. DATABASE CHANGES (only if -Migrations was given) ----------
if ($Migrations.Count -gt 0) {
  $bak = Join-Path $cfg.sqlBackupDir "$($cfg.database)-$stamp-before-$newVersion.bak"
  sqlcmd -S 127.0.0.1,1433 -E -b -Q "BACKUP DATABASE [$($cfg.database)] TO DISK = N'$bak' WITH INIT, COPY_ONLY"
  if ($LASTEXITCODE -ne 0) { Start-Service $service; throw 'Database backup failed. Nothing was changed.' }
  Write-Host "Backed up the database to $bak"
  foreach ($m in $Migrations) {
    Write-Host "Running migration $m"
    sqlcmd -S 127.0.0.1,1433 -E -b -d $cfg.database -i "$tmp\backend\db\migrations\$m"
    if ($LASTEXITCODE -ne 0) {
      throw "Migration $m FAILED. The app is stopped and its files are unchanged. Restore the database from $bak (guide Part E), then start $service."
    }
  }
}

# ---------- 4. REPLACE the files (keeps .env, the WinSW files and logs) ----------
robocopy "$tmp\backend" "$root\backend" /MIR /NFL /NDL /NJH /NJS /R:2 /W:2 /XF .env "$service.exe" "$service.xml" /XD logs | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copying backend files failed (robocopy code $LASTEXITCODE). Roll back with rollback.ps1." }
robocopy "$tmp\frontend" "$root\frontend" /MIR /NFL /NDL /NJH /NJS /R:2 /W:2 | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copying frontend files failed (robocopy code $LASTEXITCODE). Roll back with rollback.ps1." }

# ---------- 5. START and CHECK health ----------
Start-Service $service
$url = "http://127.0.0.1:$($cfg.port)/$App/api/health"
$health = $null
for ($i = 0; $i -lt 15 -and -not $health; $i++) {
  Start-Sleep -Seconds 2
  try { $r = Invoke-RestMethod $url -TimeoutSec 5; if ($r.status -eq 'ok') { $health = $r } } catch { }
}
Remove-Item $tmp -Recurse -Force
if (-not $health) {
  Write-Warning "$App did NOT pass its health check at $url"
  Write-Warning "Look at C:\apps\logs\$App, or roll back:  C:\apps\scripts\rollback.ps1 -App $App"
  exit 1
}
Write-Host "OK: $App is running version $($health.version)" -ForegroundColor Green
if ($health.version -ne $newVersion) { Write-Warning "Expected version $newVersion but health reports $($health.version)" }

# ---------- 6. TIDY UP: keep only the newest backups and release zips ----------
$keep = if ($cfg.keepBackups) { [int]$cfg.keepBackups } else { 5 }
Get-ChildItem $backups -Directory | Sort-Object Name -Descending | Select-Object -Skip $keep | Remove-Item -Recurse -Force
Get-ChildItem "C:\apps\releases\$App" -File -Filter '*.zip' | Sort-Object LastWriteTime -Descending | Select-Object -Skip $keep | Remove-Item -Force
