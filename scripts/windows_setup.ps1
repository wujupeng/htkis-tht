param(
  [string]$SharePath="\\172.17.11.123\share",
  [string]$Username="dell",
  [string]$Password="9090",
  [string]$SubDir="Temperature",
  [string]$LocalPath="C:\Temperature",
  [string]$Port="27315",
  [string]$DatabaseUrl="mysql+pymysql://admin:admin888@2.0.0.2:3306/Temperature",
  [string]$BaseUrl="http://192.168.65.201/data/th",
  [int]$Sampling=10
)
$ErrorActionPreference = "Stop"
Write-Host "[1/9] Connect share"
cmd /c "net use $SharePath /user:$Username $Password" | Out-Null
$Target = Join-Path $SharePath $SubDir
Write-Host "[2/9] Prepare local path: $LocalPath"
New-Item -ItemType Directory -Force -Path $LocalPath | Out-Null
Write-Host "[3/9] Copy project files to local path"
robocopy $Target $LocalPath *.* /E /NFL /NDL /NJH /NJS /NC /NS | Out-Null
Write-Host "[4/9] Create venv and install deps"
Set-Location $LocalPath
$pyexe = ""
try { $pyexe = & py -3 -c "import sys; print(sys.executable)" } catch {}
if (-not $pyexe) { try { $pyexe = & python -c "import sys; print(sys.executable)" } catch {} }
if (-not $pyexe) { throw "Python not found. Please install Python 3.x." }
& $pyexe -m venv .venv
& "$LocalPath\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "$LocalPath\.venv\Scripts\python.exe" -m pip install -r "$LocalPath\requirements.txt"
Write-Host "[5/9] Write environment file"
$envContent = @(
  "STRICT_DB=1",
  "BASE_URL=$BaseUrl",
  "DATABASE_URL=$DatabaseUrl",
  "SECRET_KEY=change-this",
  "SAMPLING_INTERVAL_SECONDS=$Sampling",
  "ACCESS_TOKEN_EXPIRE_MINUTES=120",
  "PORT=$Port"
) -join "`n"
Set-Content -Path "$LocalPath\temperature.env" -Value $envContent -Encoding UTF8
Write-Host "[6/9] Create startup task"
$startScript = "$LocalPath\scripts\windows_start.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$startScript`" -EnvFile `"$LocalPath\temperature.env`" -Port $Port" -WorkingDirectory "$LocalPath"
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -RunLevel Highest
try {
  $task = New-ScheduledTask -Action $action -Trigger $trigger -Principal $principal
  Register-ScheduledTask -TaskName "TemperatureApp" -InputObject $task -Force | Out-Null
} catch {
  $actionCmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$startScript`""
  cmd /c "schtasks /Create /F /TN TemperatureApp /SC ONSTART /RL HIGHEST /TR `"$actionCmd`"" | Out-Null
}
Write-Host "[7/9] Open firewall"
try { New-NetFirewallRule -DisplayName "TemperatureApp" -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow | Out-Null } catch {}
Write-Host "[8/9] Start task"
try { Start-ScheduledTask -TaskName "TemperatureApp" } catch { cmd /c "schtasks /Run /TN TemperatureApp" | Out-Null }
Write-Host "[9/9] Done. Visit http://<this_windows_server_ip>:$Port/web/index.html"
