<#
  rollback.ps1 - puts back the version saved by the last deploy (or a backup you name).
  Lives in C:\apps\scripts\ on the VM. Run in PowerShell as Administrator:
    C:\apps\scripts\rollback.ps1 -App app1
    C:\apps\scripts\rollback.ps1 -App app1 -Backup app1-20261218-1530
#>
param(
  [Parameter(Mandatory)][ValidatePattern('^[a-z0-9-]+$')][string]$App,
  [string]$Backup
)
$ErrorActionPreference = 'Stop'
$root    = "C:\apps\$App"
$service = "$App-backend"
if (-not $Backup) {
  $Backup = (Get-ChildItem "C:\apps\backups\$App" -Directory | Sort-Object Name -Descending | Select-Object -First 1).Name
}
$src = "C:\apps\backups\$App\$Backup"
if (-not $Backup -or -not (Test-Path "$src\backend\package.json")) { throw "Backup not found: $src" }
$cfg = Get-Content "$root\deploy.json" -Raw | ConvertFrom-Json

Write-Host "Rolling back $App to $Backup ..." -ForegroundColor Cyan
Stop-Service $service
(Get-Service $service).WaitForStatus('Stopped', '00:00:30')
robocopy $src $root /MIR /NFL /NDL /NJH /NJS /R:2 /W:2 | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copy failed (robocopy code $LASTEXITCODE)" }
Start-Service $service

$url = "http://127.0.0.1:$($cfg.port)/$App/api/health"
for ($i = 0; $i -lt 15; $i++) {
  Start-Sleep -Seconds 2
  try { $r = Invoke-RestMethod $url -TimeoutSec 5; if ($r.status -eq 'ok') { break } } catch { $r = $null }
}
if ($r.status -eq 'ok') { Write-Host "OK: $App is back on version $($r.version)" -ForegroundColor Green }
else { Write-Warning "$App still fails its health check. Look at C:\apps\logs\$App" ; exit 1 }
