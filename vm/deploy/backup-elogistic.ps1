<# backup-elogistic.ps1 - one copy of the database of BoilerMech Logistics (every night, by the Task Scheduler).
   To put one back: stop elogistic-backend, then  pg_restore --clean --if-exists  (see the guide). #>
$ErrorActionPreference = 'Stop'
$to = 'C:\apps\data\elogistic-backups'
$bin = 'C:\apps\postgresql\17\bin'
$file = Join-Path $to ('elogistic_db-' + (Get-Date -Format 'yyyyMMdd-HHmm') + '.dump')
$env:PGPASSWORD = (Get-Content 'C:\apps\data\elogistic-admin\postgres-password.txt' -Raw).Trim()
try {
  & "$bin\pg_dump.exe" -h 127.0.0.1 -p 5433 -U postgres -Fc -f "$file.part" elogistic_db
  if ($LASTEXITCODE -ne 0) { throw "pg_dump stopped with code $LASTEXITCODE" }
  & "$bin\pg_restore.exe" --list "$file.part" | Out-Null
  if ($LASTEXITCODE -ne 0) { throw 'The copy cannot be read back' }
  Move-Item "$file.part" $file -Force
} finally { $env:PGPASSWORD = $null; Remove-Item "$file.part" -Force -ErrorAction SilentlyContinue }
Get-ChildItem $to -Filter 'elogistic_db-*.dump' | Sort-Object Name -Descending | Select-Object -Skip 14 | Remove-Item -Force
