<#
setup.ps1 - puts BoilerMech Logistics on the VM the first time (Part C of the deployment guide, steps C1 to C11).
Run on the VM in PowerShell, opened with "Run as administrator", from the folder that holds this file:

    Set-ExecutionPolicy -Scope Process Bypass -Force
    .\setup.ps1

The folder elogistic-data (made on the PC with "1 TAKE THE DATA OUT.bat") next to this one is read into the new database.
For the real move after a rehearsal, with a fresh elogistic-data folder:   .\setup.ps1 -ReplaceData

It can be run again: a step that is done already is skipped, and nothing that holds data is ever deleted.
It never prints a password. The passwords it makes are kept in files only administrators can open.
#>
param(
  [string]$Zip = '',
  [string]$Data = '',
  [string]$Site = '',
  [string]$PublicHost = 'autopro.boilermech.com',
  [switch]$ReplaceData,
  [switch]$SkipIis
)
$ErrorActionPreference = 'Stop'
$App      = 'elogistic'
$service  = "$App-backend"
$pgService = "$App-postgresql"
$here     = $PSScriptRoot
$root     = "C:\apps\$App"
$backend  = "$root\backend"
$frontend = "$root\frontend"
$dataDir  = "C:\apps\data\$App"
$pgRoot   = 'C:\apps\postgresql\17'
$pgData   = "C:\apps\data\$App-postgresql"
$secrets  = "C:\apps\data\$App-admin"
$logs     = "C:\apps\logs\$App"
$pgPort   = 5433

function Step([string]$t) { Write-Host ''; Write-Host "== $t" -ForegroundColor Cyan }
function Good([string]$t) { Write-Host "   OK  $t" -ForegroundColor Green }
function Note([string]$t) { Write-Host "   $t" }
function Run([string]$Exe, [string[]]$Arguments) {
  # Windows PowerShell 5.1 turns a program's messages into errors when "Stop" is set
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
function Lock-Admins([string]$Path, [string[]]$More = @()) {
  $rule = if (Test-Path $Path -PathType Container) { '(OI)(CI)F' } else { 'F' }
  # by number, so it works on a Windows in any language: administrators, SYSTEM
  Run 'icacls.exe' (@($Path, '/inheritance:r', '/grant:r', "*S-1-5-32-544:$rule", "*S-1-5-18:$rule") + $More) | Out-Null
}
function Read-Env([string]$Path) {
  $h = @{}
  foreach ($l in [IO.File]::ReadAllLines($Path)) { if ($l -match '^\s*([A-Za-z_]+)\s*=(.*)$') { $h[$matches[1]] = $matches[2].Trim() } }
  return $h
}
function Set-EnvLine([string]$Text, [string]$Key, [string]$Value) {
  $line = "$Key=$Value"
  $rx = New-Object Text.RegularExpressions.Regex("(?m)^$Key=.*?(?=\r?$)")
  if ($rx.IsMatch($Text)) { return $rx.Replace($Text, [Text.RegularExpressions.MatchEvaluator]{ param($m) $line }, 1) }
  return $Text.TrimEnd() + "`r`n$line`r`n"
}

# ---------------------------------------------------------------------------------------------------------------------
Step '1. Checks (nothing is changed yet)'
$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
  # a login in the Administrators group that has not used "Run as administrator" still shows the group in whoami
  $inGroup = (& whoami.exe /groups /fo csv 2>$null | Out-String) -match 'S-1-5-32-544'
  if ($inGroup) { throw 'Close this window. Press the Windows key, type PowerShell, right-click it > "Run as administrator", and run the three lines again.' }
  throw "The login $($env:USERDOMAIN)\$($env:USERNAME) is not an administrator of this server ($($env:COMPUTERNAME)), so nothing can be installed. Send this line to IT: please add $($env:USERDOMAIN)\$($env:USERNAME) to the local Administrators group of $($env:COMPUTERNAME). Then sign out, sign in again and run this file."
}
if (-not [Environment]::Is64BitProcess) { throw 'Use the 64-bit Windows PowerShell.' }
if (-not $Zip) {
  $found = Get-ChildItem $here, (Split-Path $here) -Filter "$App-*.zip" -File | Where-Object { $_.Name -match "^$App-\d+\.\d+\.\d+\.zip$" } | Sort-Object LastWriteTime -Descending | Select-Object -First 1
  if (-not $found) { throw "The release $App-<version>.zip is not here. Copy it next to this folder, or name it with -Zip." }
  $Zip = $found.FullName
}
foreach ($p in $Zip, "$here\WinSW-x64.exe", "$here\$service.xml", "$here\deploy.json", "$here\env.example") { if (-not (Test-Path $p)) { throw "Missing: $p" } }
$sum = "$Zip.sha256.txt"
if (Test-Path $sum) {
  $want = ((Get-Content $sum -Raw).Trim() -split '\s+')[0]
  if ((Get-FileHash $Zip -Algorithm SHA256).Hash -ne $want) { throw 'The zip was damaged while it was copied. Copy it again.' }
  Good 'the release was copied without damage'
}
$cfg = Get-Content "$here\deploy.json" -Raw | ConvertFrom-Json
$port = [int]$cfg.port
$installed = [bool](Get-Service $service -ErrorAction SilentlyContinue)
if (-not $installed -and (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)) { throw "Port $port is used by another program on this server. Ask for a release with another port." }
if (-not (Get-Service $pgService -ErrorAction SilentlyContinue) -and (Get-NetTCPConnection -State Listen -LocalPort $pgPort -ErrorAction SilentlyContinue)) { throw "Port $pgPort (for PostgreSQL) is used by another program on this server." }
$free = (Get-PSDrive C).Free / 1GB
if ($free -lt 5) { throw ('Only {0:N1} GB free on C:. At least 5 GB is needed.' -f $free) }
Good ('port {0} is free or already ours, {1:N0} GB free on C:' -f $port, $free)
$dataGiven = [bool]$Data
if (-not $Data) {
  $d = Get-ChildItem $here, (Split-Path $here) -Directory -Filter 'elogistic-data*' | Where-Object { Test-Path "$($_.FullName)\manifest.json" } | Sort-Object { (Get-Item "$($_.FullName)\manifest.json").LastWriteTime } -Descending | Select-Object -First 1
  if ($d) { $Data = $d.FullName }
}
if ($Data) {
  $Data = (Resolve-Path $Data).Path
  if (-not (Test-Path "$Data\manifest.json")) { throw "$Data is not a complete export (no manifest.json)." }
}
# IIS: whatever is missing is said, and the app itself is still installed (run this file again when it is there)
$iisMissing = @()
if ($SkipIis) { $iisMissing += 'left out on request (-SkipIis)' }
elseif (-not (Get-Module -ListAvailable WebAdministration)) { $iisMissing += 'IIS with its PowerShell module (Windows feature Web-Server, Web-Scripting-Tools)' }
else {
  Import-Module WebAdministration
  if (-not (Get-WebGlobalModule | Where-Object { $_.Name -eq 'RewriteModule' })) { $iisMissing += 'the IIS module URL Rewrite 2.1' }
  $proxy = $null
  try { $proxy = Get-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.webServer/proxy' -Name 'enabled' } catch { }
  if (-not $proxy) { $iisMissing += 'the IIS module Application Request Routing 3.0 (ARR)' }
  elseif (-not $proxy.Value) { $iisMissing += '"Enable proxy" (IIS Manager > server > Application Request Routing Cache > Server Proxy Settings)' }
  else {
    $wait = Get-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.webServer/proxy' -Name 'timeout'
    if ($wait -and $wait.Value.TotalSeconds -lt 300) { Write-Warning ('The proxy time-out of IIS is {0:N0} seconds. A long scanned invoice can take longer; 300 is advised (Server Proxy Settings > Time-out).' -f $wait.Value.TotalSeconds) }
  }
  if (-not $Site) {
    $https = @(Get-Website | Where-Object { $_.bindings.Collection | Where-Object { $_.protocol -eq 'https' } })
    $named = @($https | Where-Object { $_.bindings.Collection | Where-Object { $_.protocol -eq 'https' -and $_.bindingInformation -like "*:$PublicHost" } })
    if ($named.Count -eq 1) { $Site = $named[0].Name } elseif ($https.Count -eq 1) { $Site = $https[0].Name }
    elseif ($https.Count -eq 0) { $iisMissing += "an IIS site with HTTPS and the certificate of $PublicHost" }
    else { $iisMissing += ('the name of the site: run again with -Site "<name>". Sites here: ' + (($https | ForEach-Object { $_.Name }) -join ', ')) }
  } elseif (-not (Get-Website | Where-Object { $_.Name -eq $Site })) { $iisMissing += "a site named `"$Site`"" }
}
if ($iisMissing.Count) { foreach ($m in $iisMissing) { Write-Warning "Missing for the web address: $m" } } else { Good "IIS is ready; the site is `"$Site`"" }

# ---------------------------------------------------------------------------------------------------------------------
Step '2. Folders'
foreach ($d in $frontend, $backend, "C:\apps\releases\$App", "C:\apps\backups\$App", $logs, $dataDir, "$dataDir\files", $secrets, 'C:\apps\scripts', "C:\apps\data\$App-backups") { New-Item -ItemType Directory -Force $d | Out-Null }
foreach ($d in $secrets, "C:\apps\data\$App-backups", "C:\apps\backups\$App") { Lock-Admins $d }
Good "C:\apps\$App, $dataDir"

# ---------------------------------------------------------------------------------------------------------------------
Step '3. The program'
if ($installed) {
  if (Test-Path 'C:\apps\scripts\backup-elogistic.ps1') { & 'C:\apps\scripts\backup-elogistic.ps1'; Good 'the database was copied first' }
  Stop-Service $service; (Get-Service $service).WaitForStatus('Stopped', '00:00:30')
  $before = "C:\apps\backups\$App\$App-" + (Get-Date -Format 'yyyyMMdd-HHmm')
  robocopy $root $before /E /NFL /NDL /NJH /NJS /R:2 /W:2 | Out-Null
  if ($LASTEXITCODE -ge 8) { Start-Service $service; throw "The version before could not be kept (robocopy code $LASTEXITCODE). Nothing was changed." }
  Get-ChildItem "C:\apps\backups\$App" -Directory | Sort-Object Name -Descending | Select-Object -Skip 3 | Remove-Item -Recurse -Force
  Good "the version before is kept in $before"
}
$tmp = Join-Path $env:TEMP "$App-new"
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::ExtractToDirectory($Zip, $tmp)
$top = (Get-ChildItem $tmp | Select-Object -ExpandProperty Name | Sort-Object) -join ','
if ($top -ne 'backend,frontend') { throw "The zip must contain exactly frontend\ and backend\. Found: $top" }
robocopy "$tmp\backend" $backend /MIR /NFL /NDL /NJH /NJS /R:2 /W:2 /XF .env "$service.exe" "$service.xml" | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copying the backend failed (robocopy code $LASTEXITCODE)" }
robocopy "$tmp\frontend" $frontend /MIR /NFL /NDL /NJH /NJS /R:2 /W:2 | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copying the frontend failed (robocopy code $LASTEXITCODE)" }
Remove-Item $tmp -Recurse -Force
$version = (Get-Content "$backend\package.json" -Raw | ConvertFrom-Json).version
Copy-Item $Zip "C:\apps\releases\$App\" -Force
Copy-Item "$here\WinSW-x64.exe" "$backend\$service.exe" -Force
Copy-Item "$here\$service.xml" "$backend\$service.xml" -Force
Copy-Item "$here\deploy.json" "$root\deploy.json" -Force
$python = "$backend\python\python.exe"
Good "version $version"

# ---------------------------------------------------------------------------------------------------------------------
Step '4. PostgreSQL (only for this app, only on this server)'
$superFile = "$secrets\postgres-password.txt"
if (-not (Test-Path "$pgRoot\bin\postgres.exe")) {
  if (-not (Test-Path "$here\postgresql-17.10.zip")) { throw "Missing: $here\postgresql-17.10.zip" }
  New-Item -ItemType Directory -Force $pgRoot | Out-Null
  [IO.Compression.ZipFile]::ExtractToDirectory("$here\postgresql-17.10.zip", $pgRoot)
}
if (-not (Test-Path "$pgData\PG_VERSION")) {
  if (-not (Test-Path $superFile)) { Write-Text $superFile (New-Secret 24) }
  New-Item -ItemType Directory -Force $pgData | Out-Null
  # initdb gives up its administrator rights: the person running this needs rights of their own on the folder
  Run 'icacls.exe' @($pgData, '/grant', "$($env:USERDOMAIN)\$($env:USERNAME):(OI)(CI)F") | Out-Null
  Run 'icacls.exe' @($pgRoot, '/grant', "$($env:USERDOMAIN)\$($env:USERNAME):(OI)(CI)RX") | Out-Null
  $pw = "$pgData-pw.txt"
  Copy-Item $superFile $pw
  try {
    Run 'icacls.exe' @($pw, '/inheritance:r', '/grant:r', "$($env:USERDOMAIN)\$($env:USERNAME):F") | Out-Null
    Run "$pgRoot\bin\initdb.exe" @('-D', $pgData, '-U', 'postgres', '-E', 'UTF8', '--locale=C', '--locale-provider=icu', '--icu-locale=en-US', '-A', 'scram-sha-256', "--pwfile=$pw", '--data-checksums') | Out-Null
  } finally { Remove-Item $pw -Force -ErrorAction SilentlyContinue }
  $conf = @"

# BoilerMech Logistics (written by setup.ps1)
listen_addresses = '127.0.0.1'
port = $pgPort
max_connections = 40
shared_buffers = 256MB
password_encryption = scram-sha-256
log_destination = 'stderr'
logging_collector = on
log_directory = 'log'
log_filename = 'postgresql-%a.log'
log_truncate_on_rotation = on
log_rotation_age = 1d
log_timezone = 'Asia/Kuala_Lumpur'
"@
  [IO.File]::AppendAllText("$pgData\postgresql.conf", $conf)
  Write-Text "$pgData\pg_hba.conf" "# only this server, only with a password`r`nhost all all 127.0.0.1/32 scram-sha-256`r`n"
  Good 'made a new, empty database server'
}
if (-not (Get-Service $pgService -ErrorAction SilentlyContinue)) {
  Run "$pgRoot\bin\pg_ctl.exe" @('register', '-N', $pgService, '-D', $pgData, '-S', 'auto') | Out-Null
  Run 'sc.exe' @('config', $pgService, 'obj=', "NT SERVICE\$pgService") | Out-Null
  Run 'sc.exe' @('failure', $pgService, 'reset=', '3600', 'actions=', 'restart/10000/restart/30000/restart/60000') | Out-Null
}
Run 'icacls.exe' @($pgRoot, '/grant', "NT SERVICE\${pgService}:(OI)(CI)RX") | Out-Null
Run 'icacls.exe' @($pgData, '/inheritance:r', '/grant:r', '*S-1-5-32-544:(OI)(CI)F', '*S-1-5-18:(OI)(CI)F', "NT SERVICE\${pgService}:(OI)(CI)F") | Out-Null
if ((Get-Service $pgService).Status -ne 'Running') { Start-Service $pgService }
$env:PGPASSWORD = (Get-Content $superFile -Raw).Trim()
for ($i = 0; $i -lt 30; $i++) { & "$pgRoot\bin\pg_isready.exe" -q -h 127.0.0.1 -p $pgPort; if ($LASTEXITCODE -eq 0) { break }; Start-Sleep 1 }
if ($LASTEXITCODE -ne 0) { throw "PostgreSQL does not answer. Look in $pgData\log." }
Good "PostgreSQL answers on 127.0.0.1:$pgPort"

# ---------------------------------------------------------------------------------------------------------------------
Step '5. Settings'
$envFile = "$backend\.env"
if (-not (Test-Path $envFile)) {
  $t = [IO.File]::ReadAllText("$here\env.example")
  $t = Set-EnvLine $t 'DB_PASSWORD' (New-Secret 24)
  $t = Set-EnvLine $t 'SESSION_SECRET' (New-Secret 48)
  $t = Set-EnvLine $t 'PUBLIC_ORIGIN' "https://$PublicHost"
  Write-Host ''
  Write-Host '   Two questions. Press Enter to leave one for later (then change it in the .env file and restart the service).'
  $relay = (Read-Host '   Address of the company mail relay (in Uptime Kuma: Settings > Notifications)').Trim()
  if ($relay) {
    $t = Set-EnvLine $t 'SMTP_HOST' $relay
    $rp = (Read-Host '   Its port [25]').Trim(); if (-not $rp) { $rp = '25' }
    $t = Set-EnvLine $t 'SMTP_PORT' $rp
  }
  Note 'For Claude: when IT gives a token of the AI gateway, put it in the .env file (AI_GATEWAY_TOKEN and AI_GATEWAY_PATH); it is then used instead of a key.'
  $sec = Read-Host '   Claude API key (it is not shown while you paste it)' -AsSecureString
  $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
  try { $key = ([Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)).Trim() } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
  if ($key) { $t = Set-EnvLine $t 'ANTHROPIC_API_KEY' $key }
  $key = $null
  Write-Text $envFile $t
  Good "$envFile written"
} else { Good 'the .env file is kept as it is' }
Lock-Admins $envFile
$settings = Read-Env $envFile

# ---------------------------------------------------------------------------------------------------------------------
Step '6. The database of the app'
$sql = "$secrets\make-database.sql"
$dbUser = $settings['DB_USER']; $dbName = $settings['DB_NAME']; $dbPass = $settings['DB_PASSWORD'].Replace("'", "''")
if ($dbUser -notmatch '^[a-z_][a-z0-9_]*$' -or $dbName -notmatch '^[a-z_][a-z0-9_]*$') { throw 'DB_USER and DB_NAME must be plain lower-case names.' }
Write-Text $sql @"
\set ON_ERROR_STOP on
SELECT 'CREATE ROLE $dbUser LOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='$dbUser') \gexec
ALTER ROLE $dbUser WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD '$dbPass';
SELECT 'CREATE DATABASE $dbName OWNER $dbUser' WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname='$dbName') \gexec
REVOKE ALL ON DATABASE $dbName FROM PUBLIC;
GRANT ALL ON DATABASE $dbName TO $dbUser;
"@
try { Run "$pgRoot\bin\psql.exe" @('-X', '-q', '-h', '127.0.0.1', '-p', "$pgPort", '-U', 'postgres', '-d', 'postgres', '-f', $sql) | Out-Null }
finally { Remove-Item $sql -Force -ErrorAction SilentlyContinue; $env:PGPASSWORD = $null }
Good "$dbName, owned by $dbUser"

# ---------------------------------------------------------------------------------------------------------------------
Step '7. The data from the cloud'
$taken = $false
if ($Data) {
  Note "from $Data"
  $more = @(); if ($ReplaceData) { $more = @('--replace') } elseif (-not $dataGiven) { $more = @('--if-empty') }
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  & $python -X utf8 -u "$backend\move\import_to_vm.py" $Data @more
  $code = $LASTEXITCODE; $ErrorActionPreference = $old
  if ($code -ne 0) { throw 'The data was not taken over completely (see above). The app was not started.' }
  $taken = $true
} else { Note 'There is no elogistic-data folder here: the app starts with what is in its database now.' }

# ---------------------------------------------------------------------------------------------------------------------
Step '8. The Windows service'
if (-not $installed) { Run "$backend\$service.exe" @('install') | Out-Null } else { Run "$backend\$service.exe" @('refresh') | Out-Null }
Run 'sc.exe' @('config', $service, 'obj=', "NT SERVICE\$service", 'start=', 'delayed-auto') | Out-Null
Run 'icacls.exe' @($backend, '/grant', "NT SERVICE\${service}:(OI)(CI)RX") | Out-Null
Run 'icacls.exe' @($logs, '/grant', "NT SERVICE\${service}:(OI)(CI)M") | Out-Null
Run 'icacls.exe' @($dataDir, '/inheritance:r', '/grant:r', '*S-1-5-32-544:(OI)(CI)F', '*S-1-5-18:(OI)(CI)F', "NT SERVICE\${service}:(OI)(CI)M") | Out-Null
Lock-Admins $envFile @("NT SERVICE\${service}:R")
Start-Service $service
$url = "http://127.0.0.1:$port/$App/api/health"
$health = $null
for ($i = 0; $i -lt 60 -and -not $health; $i++) {
  Start-Sleep -Seconds 2
  try { $r = Invoke-RestMethod $url -TimeoutSec 5; if ($r.status -eq 'ok') { $health = $r } } catch { }
}
if (-not $health) { throw "The app did not start. Read the newest files in $logs." }
Good "$service runs version $($health.version), the database answers"

# ---------------------------------------------------------------------------------------------------------------------
Step '9. IIS'
if (-not $iisMissing.Count) {
  if (-not (Test-Path "IIS:\AppPools\$App-pool")) { New-WebAppPool -Name "$App-pool" | Out-Null }
  Set-ItemProperty "IIS:\AppPools\$App-pool" -Name managedRuntimeVersion -Value ''
  if (-not (Get-WebApplication -Site $Site -Name $App)) { New-WebApplication -Site $Site -Name $App -PhysicalPath $frontend -ApplicationPool "$App-pool" | Out-Null }
  Run 'icacls.exe' @($frontend, '/grant', "IIS AppPool\$App-pool:(OI)(CI)RX", '*S-1-5-17:(OI)(CI)RX') | Out-Null
  $seen = $null
  try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $seen = Invoke-RestMethod "https://$PublicHost/$App/api/health" -TimeoutSec 20
  } catch { Write-Warning "https://$PublicHost/$App/api/health does not answer from this server: $($_.Exception.Message)" }
  if ($seen -and $seen.status -eq 'ok') { Good "https://$PublicHost/$App/ works" }
}

# ---------------------------------------------------------------------------------------------------------------------
Step '10. A copy of the database every night'
Copy-Item "$here\backup-elogistic.ps1", "$here\check-elogistic.ps1" 'C:\apps\scripts\' -Force
$action  = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -File C:\apps\scripts\backup-elogistic.ps1'
$trigger = New-ScheduledTaskTrigger -Daily -At '01:40'
$who     = New-ScheduledTaskPrincipal -UserId 'S-1-5-18' -LogonType ServiceAccount -RunLevel Highest
$set     = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName "$App database copy" -Action $action -Trigger $trigger -Principal $who -Settings $set -Force | Out-Null
& "C:\apps\scripts\backup-elogistic.ps1"
Good "every night at 01:40, the last 14 are kept in C:\apps\data\$App-backups"

# ---------------------------------------------------------------------------------------------------------------------
# the copied company data is only needed until it is in the database: it lies where others can open it. Only on request.
if ($taken -and (Split-Path $Data -Leaf) -like 'elogistic-data*' -and (Test-Path "$Data\manifest.json")) {
  Step '11. The copied data in this folder'
  Note "$Data holds company data, and it is in the database and in $dataDir\files now."
  Note 'The export on your own PC stays. Everyone who can open this folder can read it, so it is better deleted.'
  if ((Read-Host '   Type DELETE to delete it here, or press Enter to keep it') -ceq 'DELETE') {
    Remove-Item -LiteralPath $Data -Recurse -Force
    if (Test-Path $Data) { Write-Warning "$Data could not be deleted completely. Delete it by hand." } else { Good "$Data is deleted" }
  } else { Note 'Kept. Delete it by hand when everything is checked.' }
}

Write-Host ''
if ($iisMissing.Count) {
  Write-Host "The app is installed and running on this server. People cannot open it yet; still missing:" -ForegroundColor Yellow
  foreach ($m in $iisMissing) { Write-Host "   - $m" -ForegroundColor Yellow }
  Write-Host 'When that is there, run this file again. Nothing is lost: what is done already is kept.'
} else {
  Write-Host "DONE. Open https://$PublicHost/$App/ on your PC and sign in." -ForegroundColor Green
}
Write-Host 'Check Claude and e-mail with:  C:\apps\scripts\check-elogistic.ps1'
