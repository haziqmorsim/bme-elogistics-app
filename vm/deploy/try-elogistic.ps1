<#
try-elogistic.ps1 - a rehearsal of BoilerMech Logistics on the VM that needs no administrator rights.

Everything goes into one folder of the person who runs it (%LOCALAPPDATA%\elogistic-try). Nothing is installed: no Windows
service, nothing in IIS, nothing in C:\apps, no other program is touched. The app answers only on this VM itself:
http://127.0.0.1:3010/elogistic/   E-mail and Claude are off, so nobody gets a message from the rehearsal.

    powershell -ExecutionPolicy Bypass -File try-elogistic.ps1            start (the first time: unpack and read the data)
    powershell -ExecutionPolicy Bypass -File try-elogistic.ps1 -Stop      stop

The folder elogistic-data beside this folder is moved into the private folder, so it does not stay where others can open it.
#>
param([switch]$Stop, [switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$kit  = Split-Path $here
$root = Join-Path $env:LOCALAPPDATA 'elogistic-try'
$port = 3010
$pgPort = 5434
$pg   = "$root\postgresql"
$pgData = "$root\database"
$log  = "$root\app.log"
$url  = "http://127.0.0.1:$port/elogistic/"

function Say([string]$t) { Write-Host ("{0:HH:mm:ss}  {1}" -f (Get-Date), $t) }
function Run([string]$Exe, [string[]]$Arguments) {
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  try { $out = & $Exe @Arguments 2>&1 | ForEach-Object { "$_" } } finally { $ErrorActionPreference = $old }
  if ($LASTEXITCODE -ne 0) { throw ("{0} stopped with code {1}:`r`n{2}" -f (Split-Path $Exe -Leaf), $LASTEXITCODE, ($out -join "`r`n")) }
  return $out
}
function New-Secret([int]$Bytes) {
  $b = New-Object byte[] $Bytes
  $r = [Security.Cryptography.RandomNumberGenerator]::Create(); $r.GetBytes($b); $r.Dispose()
  return ([Convert]::ToBase64String($b)).Replace('+', '-').Replace('/', '_').TrimEnd('=')
}
function Write-Text([string]$Path, [string]$Text) { [IO.File]::WriteAllText($Path, $Text, (New-Object Text.UTF8Encoding($false))) }
function Test-Port([int]$P) {
  $c = New-Object Net.Sockets.TcpClient
  try { $c.Connect('127.0.0.1', $P); return $true } catch { return $false } finally { $c.Close() }
}
# only the programs of the rehearsal's own folder
function Get-Ours([string]$Name) { Get-Process -Name $Name -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith("$root\", [StringComparison]::OrdinalIgnoreCase) } }

if ($Stop) {
  Get-Ours 'python' | Stop-Process -Force
  if (Test-Path "$pgData\postmaster.pid") { Run "$pg\bin\pg_ctl.exe" @('stop', '-D', $pgData, '-m', 'fast') | Out-Null }
  Say 'Stopped. Run this file again without -Stop to start.'
  return
}

New-Item -ItemType Directory -Force $root | Out-Null
$zip = Get-ChildItem $kit -Filter 'elogistic-*.zip' -File | Where-Object { $_.Name -match '^elogistic-\d+\.\d+\.\d+\.zip$' } | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $zip) { throw "The release elogistic-<version>.zip is not in $kit" }
Add-Type -AssemblyName System.IO.Compression.FileSystem

if (-not (Test-Path "$root\$($zip.BaseName)\backend\run_vm.py")) {
  Say "Checking and unpacking $($zip.Name)"
  $want = ((Get-Content "$($zip.FullName).sha256.txt" -Raw).Trim() -split '\s+')[0]
  if ((Get-FileHash $zip.FullName -Algorithm SHA256).Hash -ne $want) { throw 'The zip was damaged while it was copied. Copy it again.' }
  if (Test-Path "$root\$($zip.BaseName)") { Remove-Item "$root\$($zip.BaseName)" -Recurse -Force }
  [IO.Compression.ZipFile]::ExtractToDirectory($zip.FullName, "$root\$($zip.BaseName)")
}
$backend = "$root\$($zip.BaseName)\backend"
$python = "$backend\python\python.exe"

if (-not (Test-Path "$pg\bin\postgres.exe")) {
  Say 'Unpacking PostgreSQL'
  [IO.Compression.ZipFile]::ExtractToDirectory("$here\postgresql-17.10.zip", $pg)
}
$superFile = "$root\postgres-password.txt"
if (-not (Test-Path $superFile)) { Write-Text $superFile (New-Secret 24) }
if (-not (Test-Path "$pgData\PG_VERSION")) {
  Say 'Making a new, empty database server'
  Run "$pg\bin\initdb.exe" @('-D', $pgData, '-U', 'postgres', '-E', 'UTF8', '--locale=C', '--locale-provider=icu', '--icu-locale=en-US', '-A', 'scram-sha-256', "--pwfile=$superFile", '--data-checksums') | Out-Null
  [IO.File]::AppendAllText("$pgData\postgresql.conf", "`nlisten_addresses = '127.0.0.1'`nport = $pgPort`nmax_connections = 40`nshared_buffers = 128MB`npassword_encryption = scram-sha-256`n")
  Write-Text "$pgData\pg_hba.conf" "host all all 127.0.0.1/32 scram-sha-256`r`n"
}
if (-not (Test-Port $pgPort)) {
  Say 'Starting PostgreSQL'
  Start-Process "$pg\bin\pg_ctl.exe" -ArgumentList "start -D `"$pgData`" -l `"$root\postgresql.log`"" -WindowStyle Hidden
}
for ($i = 0; $i -lt 40; $i++) { & "$pg\bin\pg_isready.exe" -q -h 127.0.0.1 -p $pgPort; if ($LASTEXITCODE -eq 0) { break }; Start-Sleep 1 }
if ($LASTEXITCODE -ne 0) { throw "PostgreSQL does not answer. Look in $root\postgresql.log" }

if (-not (Test-Path "$root\settings.env")) {
  $t = [IO.File]::ReadAllText("$here\env.example")
  $set = @{ PORT = "$port"; PUBLIC_ORIGIN = "http://127.0.0.1:$port"; DB_PORT = "$pgPort"; DB_PASSWORD = (New-Secret 24); SESSION_SECRET = (New-Secret 48); DATA_DIR = "$root\data" }
  $lines = foreach ($l in ($t -split "`r?`n")) { if ($l -match '^([A-Z_]+)=' -and $set.ContainsKey($matches[1])) { "$($matches[1])=$($set[$matches[1]])" } else { $l } }
  Write-Text "$root\settings.env" (($lines -join "`r`n") + "`r`nBM_SECURE_COOKIES=0`r`n")
}
Copy-Item "$root\settings.env" "$backend\.env" -Force
$env1 = @{}
foreach ($l in [IO.File]::ReadAllLines("$root\settings.env")) { if ($l -match '^([A-Z_]+)=(.*)$') { $env1[$matches[1]] = $matches[2].Trim() } }
$env:PGPASSWORD = (Get-Content $superFile -Raw).Trim()
$sql = "$root\make-database.sql"
Write-Text $sql @"
\set ON_ERROR_STOP on
SELECT 'CREATE ROLE $($env1['DB_USER']) LOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='$($env1['DB_USER'])') \gexec
ALTER ROLE $($env1['DB_USER']) WITH LOGIN NOSUPERUSER PASSWORD '$($env1['DB_PASSWORD'])';
SELECT 'CREATE DATABASE $($env1['DB_NAME']) OWNER $($env1['DB_USER'])' WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname='$($env1['DB_NAME'])') \gexec
"@
try { Run "$pg\bin\psql.exe" @('-X', '-q', '-h', '127.0.0.1', '-p', "$pgPort", '-U', 'postgres', '-d', 'postgres', '-f', $sql) | Out-Null }
finally { Remove-Item $sql -Force; $env:PGPASSWORD = $null }
Say 'The database is ready'

# the exported data: into the private folder first, so that it does not stay in the shared one
if (Test-Path "$kit\elogistic-data\manifest.json") {
  if (Test-Path "$root\elogistic-data") { Rename-Item "$root\elogistic-data" ("elogistic-data-before-{0:yyyyMMdd-HHmmss}" -f (Get-Date)) }
  Say 'Moving the exported data into the private folder'
  Move-Item "$kit\elogistic-data" "$root\elogistic-data"
}
if (-not (Test-Port $port)) {
  if (Test-Path "$root\elogistic-data\manifest.json") {
    Say 'Reading the data (every table and file is compared)'
    $ErrorActionPreference = 'Continue'
    & $python -X utf8 -u "$backend\move\import_to_vm.py" "$root\elogistic-data" --if-empty 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE; $ErrorActionPreference = 'Stop'
    if ($code -ne 0) { throw 'The data was not taken over completely (see above).' }
  }
  Say 'Starting the app'
  Start-Process 'cmd.exe' -ArgumentList "/c `"`"$python`" -X utf8 -u `"$backend\run_vm.py`" > `"$log`" 2>&1`"" -WorkingDirectory $backend -WindowStyle Hidden
}
$health = $null
for ($i = 0; $i -lt 60 -and -not $health; $i++) {
  Start-Sleep 2
  try { $r = Invoke-RestMethod "$($url)api/health" -TimeoutSec 5; if ($r.status -eq 'ok') { $health = $r } } catch { }
}
if (-not $health) { Get-Content $log -Tail 15 -ErrorAction SilentlyContinue; throw "The app did not start. The last lines of $log are above." }
Say "READY: version $($health.version), the database answers."
Say "Open on this VM: $url"
if (-not $NoBrowser) { Start-Process $url }
