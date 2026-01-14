param(
  [string]$EnvFile = "$PSScriptRoot\..\temperature.env",
  [string]$Port = "27315"
)
if (Test-Path $EnvFile) {
  Get-Content $EnvFile | ForEach-Object {
    if ($_ -and $_ -match "=") {
      $k,$v = $_.Split("=",2)
      if ($k -and $v) { Set-Item -Path env:$k -Value $v }
    }
  }
}
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
$python = "$root\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }
if ($env:PORT) { $Port = $env:PORT }
& $python -m uvicorn server.main:app --host 0.0.0.0 --port $Port
