<#
setup.ps1 - puts BoilerMech Logistics on the VM the first time (Part C of the deployment guide, steps C1 to C11), together
with the two services every app of this server uses: the shared login service (3090) and the AI gateway (3100).
Run on the VM in PowerShell, opened with "Run as administrator", from the folder that holds this file:

    Set-ExecutionPolicy -Scope Process Bypass -Force
    .\setup.ps1

The folder elogistic-data (made on the PC with "1 TAKE THE DATA OUT.bat") next to this one is read into the new database.
For the real move after a rehearsal, with a fresh elogistic-data folder:   .\setup.ps1 -ReplaceData

It can be run again: a step that is done already is skipped, and nothing that holds data is ever deleted.
It never prints a password or a key. What it makes and what you type is only in the .env of the service it belongs to, which
only administrators and that service can open. Needed beforehand: Node.js, SQL Server and IIS, as in step C0 of the guide; what is missing is said.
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
$OutputEncoding = New-Object Text.UTF8Encoding($false)     # what is handed to node: letters of any language
$App      = 'elogistic'
$service  = "$App-backend"
$here     = $PSScriptRoot
$root     = "C:\apps\$App"
$backend  = "$root\backend"
$frontend = "$root\frontend"
$dataDir  = "C:\apps\data\$App"
$logs     = "C:\apps\logs\$App"
$node     = 'C:\Program Files\nodejs\node.exe'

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
function Set-EnvLine([string]$Text, [string]$Key, [string]$Value) {
  $line = "$Key=$Value"
  $rx = New-Object Text.RegularExpressions.Regex("(?m)^$Key=.*?(?=\r?$)")
  if ($rx.IsMatch($Text)) { return $rx.Replace($Text, [Text.RegularExpressions.MatchEvaluator]{ param($m) $line }, 1) }
  return $Text.TrimEnd() + "`r`n$line`r`n"
}

function Read-Hidden([string]$Question) {
  $sec = Read-Host $Question -AsSecureString
  $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
  try { return ([Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)).Trim() } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}
function Get-EnvLine([string]$Path, [string]$Key) {
  foreach ($l in [IO.File]::ReadAllLines($Path)) { if ($l -match "^$Key=(.*)$") { $v = $matches[1].Trim(); if (-not $v.StartsWith('<')) { return $v } } }
  return ''
}
function Use-Python([string[]]$Arguments, [string]$Otherwise) {
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  & $python -X utf8 -u @Arguments
  $code = $LASTEXITCODE; $ErrorActionPreference = $old
  if ($code -ne 0) { throw $Otherwise }
}
function Expand-To([string]$Archive, [string]$To) {
  if (Test-Path $To) { Remove-Item $To -Recurse -Force }
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  [IO.Compression.ZipFile]::ExtractToDirectory($Archive, $To)
}
# the files of a service that is one folder (login service, AI gateway); its .env stays
function Copy-Service([string]$Name, [string]$Folder, [string]$Archive) {
  if (Get-Service $Name -ErrorAction SilentlyContinue) { Stop-Service $Name; (Get-Service $Name).WaitForStatus('Stopped', '00:00:30') }
  $new = Join-Path $env:TEMP "$Name-new"
  Expand-To $Archive $new
  New-Item -ItemType Directory -Force $Folder | Out-Null
  robocopy $new $Folder /MIR /NFL /NDL /NJH /NJS /R:2 /W:2 /XF .env "$Name.exe" | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "Copying $Name failed (robocopy code $LASTEXITCODE)" }
  Remove-Item $new -Recurse -Force
  Copy-Item "$here\WinSW-x64.exe" "$Folder\$Name.exe" -Force
}
# as a Windows service under an account of its own that can read its files and write its log, nothing more
function Start-OwnService([string]$Name, [string]$Folder, [string]$Log, [string]$Health, [string[]]$Writes = @()) {
  $there = [bool](Get-Service $Name -ErrorAction SilentlyContinue)
  if ($there) { Run "$Folder\$Name.exe" @('refresh') | Out-Null } else { Run "$Folder\$Name.exe" @('install') | Out-Null }
  Run 'sc.exe' @('config', $Name, 'obj=', "NT SERVICE\$Name", 'start=', 'delayed-auto') | Out-Null
  Run 'icacls.exe' @($Folder, '/grant', "NT SERVICE\${Name}:(OI)(CI)RX") | Out-Null
  Run 'icacls.exe' @($Log, '/grant', "NT SERVICE\${Name}:(OI)(CI)M") | Out-Null
  foreach ($w in $Writes) { Run 'icacls.exe' @($w, '/inheritance:r', '/grant:r', '*S-1-5-32-544:(OI)(CI)F', '*S-1-5-18:(OI)(CI)F', "NT SERVICE\${Name}:(OI)(CI)M") | Out-Null }
  Lock-Admins "$Folder\.env" @("NT SERVICE\${Name}:R")
  Start-Service $Name
  $answer = $null
  for ($i = 0; $i -lt 60 -and -not $answer; $i++) {
    Start-Sleep -Seconds 2
    try { $r = Invoke-RestMethod $Health -TimeoutSec 5; if ($r.status -eq 'ok') { $answer = $r } } catch { }
  }
  return $answer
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
foreach ($p in $Zip, "$here\auth.zip", "$here\ai-gateway.zip", "$here\WinSW-x64.exe", "$here\$service.xml", "$here\deploy.json", "$here\env.example") { if (-not (Test-Path $p)) { throw "Missing: $p" } }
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
foreach ($x in @(3090, 'auth-backend'), @(3100, 'ai-gateway')) {
  if (-not (Get-Service $x[1] -ErrorAction SilentlyContinue) -and (Get-NetTCPConnection -State Listen -LocalPort $x[0] -ErrorAction SilentlyContinue)) {
    throw "Port $($x[0]) is used by another program on this server. It belongs to $($x[1]) (port list of the guide)."
  }
}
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
# what the platform must have before an app can be installed (guide, step C0)
$need = @()
if (-not (Test-Path $node)) { $need += "Node.js 22 or later in C:\Program Files\nodejs" }
else {
  $nodeVersion = (& $node -v).Trim()
  if ([int]($nodeVersion -replace '^v(\d+)\..*$', '$1') -lt 22) { $need += "Node.js 22 or later (this server has $nodeVersion)" } else { Good "Node.js $nodeVersion" }
}
if (-not (Get-NetTCPConnection -State Listen -LocalPort 1433 -ErrorAction SilentlyContinue)) { $need += 'SQL Server, listening on 127.0.0.1 port 1433, with "SQL Server and Windows Authentication mode"' } else { Good 'SQL Server listens on port 1433' }
if (-not (Get-Command sqlcmd -ErrorAction SilentlyContinue)) { $need += 'sqlcmd (it comes with the SQL Server tools)' }
if ($need.Count) {
  foreach ($m in $need) { Write-Host "   Missing: $m" -ForegroundColor Yellow }
  throw 'Nothing was changed. Send the lines that begin with "Missing" to IT, and run this file again when it is there.'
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
$authDir = 'C:\apps\auth'; $gateDir = 'C:\apps\ai-gateway'; $gateData = 'C:\apps\data\ai-gateway'
foreach ($d in $frontend, $backend, "C:\apps\releases\$App", "C:\apps\backups\$App", $logs, 'C:\apps\logs\auth', 'C:\apps\logs\ai-gateway', $dataDir, "$dataDir\files", $gateData, 'C:\apps\scripts', $cfg.sqlBackupDir) { New-Item -ItemType Directory -Force $d | Out-Null }
foreach ($f in 'deploy.ps1', 'rollback.ps1') { if (-not (Test-Path "C:\apps\scripts\$f")) { Copy-Item "$here\platform\$f" 'C:\apps\scripts\' } }
Lock-Admins "C:\apps\backups\$App"
# SQL Server writes its copies itself, under the name of its own service
$sqlPid = (Get-NetTCPConnection -State Listen -LocalPort 1433 | Select-Object -First 1).OwningProcess
$sqlService = Get-CimInstance Win32_Service -Filter "ProcessId=$sqlPid" | Select-Object -First 1
if ($sqlService) { Run 'icacls.exe' @($cfg.sqlBackupDir, '/grant', "NT SERVICE\$($sqlService.Name):(OI)(CI)M") | Out-Null }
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
Expand-To $Zip $tmp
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
Step '4. Settings'
$envFile = "$backend\.env"
if (-not (Test-Path $envFile)) {
  $t = [IO.File]::ReadAllText("$here\env.example")
  $t = Set-EnvLine $t 'DB_PASSWORD' (New-Secret 24)
  $t = Set-EnvLine $t 'SESSION_SECRET' (New-Secret 48)
  $t = Set-EnvLine $t 'PUBLIC_ORIGIN' "https://$PublicHost"
  Write-Host ''
  Write-Host '   One question. Press Enter to leave it for later (then change it in the .env file and restart the service).'
  $relay = (Read-Host '   Address of the company mail relay (in Uptime Kuma: Settings > Notifications)').Trim()
  if ($relay) {
    $t = Set-EnvLine $t 'SMTP_HOST' $relay
    $rp = (Read-Host '   Its port [25]').Trim(); if (-not $rp) { $rp = '25' }
    $t = Set-EnvLine $t 'SMTP_PORT' $rp
  }
  Write-Text $envFile $t
  Good "$envFile written"
} else { Good 'the .env file is kept as it is' }
Lock-Admins $envFile

# ---------------------------------------------------------------------------------------------------------------------
Step '5. The database, its login and its tables'
Use-Python @("$backend\move\make_database.py") 'The database could not be made (see above). The app was not started.'

# ---------------------------------------------------------------------------------------------------------------------
Step '6. The data from the cloud'
$taken = $false
if ($Data) {
  Note "from $Data"
  $more = @(); if ($ReplaceData) { $more = @('--replace') } elseif (-not $dataGiven) { $more = @('--if-empty') }
  Use-Python (@("$backend\move\import_to_vm.py", $Data) + $more) 'The data was not taken over completely (see above). The app was not started.'
  $taken = $true
} else { Note 'There is no elogistic-data folder here: the app starts with what is in its database now.' }

# ---------------------------------------------------------------------------------------------------------------------
Step '7. The shared login service (port 3090)'
Copy-Service 'auth-backend' $authDir "$here\auth.zip"
if (-not (Test-Path "$authDir\.env")) {
  $t = [IO.File]::ReadAllText("$authDir\env.example")
  $t = Set-EnvLine $t 'PUBLIC_ORIGIN' "https://$PublicHost"
  $t = Set-EnvLine $t 'DB_PASSWORD' (New-Secret 24)
  foreach ($k in 'SMTP_HOST', 'SMTP_PORT') { $v = Get-EnvLine $envFile $k; if ($v) { $t = Set-EnvLine $t $k $v } }
  Write-Host ''
  Write-Host '   Choose a password for the admin screen of the login service (http://127.0.0.1:3090/admin, only on this server).'
  Write-Host '   At least 12 characters. It is not shown while you type. Keep it in your password manager.'
  $hash = ''
  while (-not $hash) {
    $one = Read-Hidden '   Admin password'; $two = Read-Hidden '   The same again'
    if ($one -cne $two) { Write-Host '   They are not the same. Try again.' -ForegroundColor Yellow; continue }
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    $hash = ($one | & $node "$authDir\tools\hash-password.js" 2>$null | Out-String).Trim()
    $ErrorActionPreference = $old
    if (-not $hash.StartsWith('$argon2id$')) { $hash = ''; Write-Host '   Use at least 12 characters, and not a common password.' -ForegroundColor Yellow }
  }
  $one = $two = $null
  $t = Set-EnvLine $t 'ADMIN_PASSWORD_HASH' $hash
  Write-Text "$authDir\.env" $t
}
Lock-Admins "$authDir\.env"
Use-Python @("$backend\move\make_database.py", "$authDir\.env", "$authDir\db\migrations") 'The database of the login service could not be made (see above).'
Use-Python @("$backend\move\connect_login.py", "$authDir\.env") 'The app could not be connected with the login service (see above).'
$h = Start-OwnService 'auth-backend' $authDir 'C:\apps\logs\auth' 'http://127.0.0.1:3090/health'
if (-not $h) { throw 'The login service did not start. Read the newest files in C:\apps\logs\auth.' }
Good "auth-backend runs version $($h.version), the database answers"

# ---------------------------------------------------------------------------------------------------------------------
Step '8. The AI gateway (port 3100)'
Copy-Service 'ai-gateway' $gateDir "$here\ai-gateway.zip"
if (-not (Test-Path "$gateDir\.env")) {
  $t = [IO.File]::ReadAllText("$gateDir\env.example")
  Write-Host ''
  Write-Host '   Press Enter to leave one for later (then change it in C:\apps\ai-gateway\.env and restart the service).'
  $key = Read-Hidden '   Claude API key (it is not shown while you paste it)'
  if ($key) { $t = Set-EnvLine $t 'ANTHROPIC_API_KEY' $key }
  $key = $null
  $proxy = (Read-Host '   Outbound proxy for api.anthropic.com, for example http://proxy:8080 (Enter: none)').Trim()
  if ($proxy) { $t = Set-EnvLine $t 'OUTBOUND_PROXY' $proxy }
  Write-Text "$gateDir\.env" $t
}
Lock-Admins "$gateDir\.env"
if (-not (Get-EnvLine $envFile 'AI_GATEWAY_TOKEN') -or -not (Test-Path "$gateData\apps.json")) {
  Push-Location $gateDir
  try { $token = (Run $node @('--env-file=.env', 'tools\register-app.js', $App, '--models', 'claude-haiku-5-5,claude-sonnet-5-6', '--per-minute', '120', '--at-once', '12') | Out-String).Trim() } finally { Pop-Location }
  $t = [IO.File]::ReadAllText($envFile)
  $t = Set-EnvLine $t 'AI_GATEWAY_TOKEN' $token
  $t = Set-EnvLine $t 'AI_GATEWAY_PATH' '/v1/messages'
  Write-Text $envFile $t
  $token = $null
  Good "$App may use the gateway"
}
$h = Start-OwnService 'ai-gateway' $gateDir 'C:\apps\logs\ai-gateway' 'http://127.0.0.1:3100/health' @($gateData)
if ($h) { Good "ai-gateway runs version $($h.version)" } else { Write-Warning 'The AI gateway is not ready: it has no Claude key yet, or see C:\apps\logs\ai-gateway. Until then scans are read with Tesseract.' }

# ---------------------------------------------------------------------------------------------------------------------
Step '9. The app'
Copy-Item "$here\$service.xml" "$backend\$service.xml" -Force
$h = Start-OwnService $service $backend $logs "http://127.0.0.1:$port/$App/api/health" @($dataDir)
if (-not $h) { throw "The app did not start. Read the newest files in $logs." }
Good "$service runs version $($h.version), the database answers"

# ---------------------------------------------------------------------------------------------------------------------
Step '10. IIS'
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
Step '11. A copy of the database every night'
Copy-Item "$here\backup-elogistic.ps1", "$here\check-elogistic.ps1" 'C:\apps\scripts\' -Force
$action  = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -File C:\apps\scripts\backup-elogistic.ps1'
$trigger = New-ScheduledTaskTrigger -Daily -At '01:40'
$who     = New-ScheduledTaskPrincipal -UserId 'S-1-5-18' -LogonType ServiceAccount -RunLevel Highest
$set     = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName "$App database copy" -Action $action -Trigger $trigger -Principal $who -Settings $set -Force | Out-Null
& "C:\apps\scripts\backup-elogistic.ps1"
Good "every night at 01:40, the last 14 are kept in $($cfg.sqlBackupDir)"

# ---------------------------------------------------------------------------------------------------------------------
# the copied company data is only needed until it is in the database: it lies where others can open it. Only on request.
if ($taken -and (Split-Path $Data -Leaf) -like 'elogistic-data*' -and (Test-Path "$Data\manifest.json")) {
  Step '12. The copied data in this folder'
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
