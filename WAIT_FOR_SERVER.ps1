# Open Edge only when the backend really responds in PostgreSQL mode.
$ProgressPreference = 'SilentlyContinue'
for ($i = 0; $i -lt 240; $i++) {
    try {
        $r = Invoke-RestMethod -Uri 'http://127.0.0.1:18765/api/health' -TimeoutSec 2 -ErrorAction Stop
        if ($r.ok -eq $true -and $r.mode -eq 'postgresql') {
            Start-Process 'http://127.0.0.1:18765/login.html'
            break
        }
    } catch { }
    Start-Sleep -Milliseconds 250
}
