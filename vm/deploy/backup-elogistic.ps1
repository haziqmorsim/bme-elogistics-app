<# backup-elogistic.ps1 - one copy of the databases elogistic_db and auth_db (every night, by the Task Scheduler).
   To put one back: stop its service, then in SSMS or sqlcmd, as in Part E of the guide:
   RESTORE DATABASE [elogistic_db] FROM DISK = N'<the file>' WITH REPLACE #>
$ErrorActionPreference = 'Stop'
$cfg = Get-Content 'C:\apps\elogistic\deploy.json' -Raw | ConvertFrom-Json
$to = $cfg.sqlBackupDir
foreach ($db in $cfg.database, 'auth_db') {
  $file = Join-Path $to ("$db-night-" + (Get-Date -Format 'yyyyMMdd-HHmm') + '.bak')
  sqlcmd -S '127.0.0.1,1433' -E -C -b -Q "BACKUP DATABASE [$db] TO DISK = N'$file' WITH INIT, COPY_ONLY, CHECKSUM"
  if ($LASTEXITCODE -ne 0) { throw "The copy of $db was not made (sqlcmd code $LASTEXITCODE)" }
  Get-ChildItem $to -Filter "$db-night-*.bak" | Sort-Object Name -Descending | Select-Object -Skip 14 | Remove-Item -Force
}
