# DocuTrust AI, one command on Windows (PowerShell 5.1 or newer).
# run.bat [start|stop|logs|status|update|reset]
param([string]$Command = "start")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Say($m) { Write-Host ""; Write-Host "  $m" }
function Die($m) { Write-Host ""; Write-Host "  X $m" -ForegroundColor Red; Write-Host ""; exit 1 }
function Quiet($cmd) { try { & $cmd @args *> $null; return ($LASTEXITCODE -eq 0) } catch { return $false } }

# ---- Docker -----------------------------------------------------------------------------------
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Die "Docker is not installed. Install Docker Desktop: https://www.docker.com/products/docker-desktop/  (or: winget install Docker.DockerDesktop), then run run.bat again."
}
if (-not (Quiet docker info)) { Die "Docker is installed but not running. Start Docker Desktop, wait until it says running, then run run.bat again." }
if (-not (Quiet docker compose version)) { Die "Docker Compose v2 is missing. Update Docker Desktop." }

# ---- .env: created once, secrets filled in for you --------------------------------------------
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Say "Created .env from .env.example. Add your own keys there any time." }

function EnvGet($key) {
  $line = Get-Content .env | Where-Object { $_ -match "^$key=" } | Select-Object -Last 1
  if ($line) { return $line.Substring($key.Length + 1).Trim() } else { return "" }
}
function EnvSet($key, $value) {
  $lines = @(Get-Content .env)
  $found = $false
  $out = foreach ($l in $lines) { if ($l -match "^$key=") { $found = $true; "$key=$value" } else { $l } }
  if (-not $found) { $out = @($out) + "$key=$value" }
  # UTF-8 without a byte-order mark, which Docker would read as part of the first key
  [IO.File]::WriteAllLines((Join-Path $Root ".env"), [string[]]$out, (New-Object Text.UTF8Encoding($false)))
}
function Secret() {
  $bytes = New-Object byte[] 24
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  return (($bytes | ForEach-Object { $_.ToString("x2") }) -join "")
}
function Fill($key, $value) {
  $current = EnvGet $key
  if (-not $current -or $current.StartsWith("change-me")) {
    if (-not $value) { $value = Secret }
    EnvSet $key $value
  }
}
Fill DJANGO_SECRET_KEY
Fill DOCUTRUST_ORIGIN_SECRET
Fill POSTGRES_PASSWORD
Fill DOCUTRUST_ADMIN_USERNAME "admin"
Fill DOCUTRUST_ADMIN_PASSWORD

# ---- Commands that need no setup --------------------------------------------------------------
switch ($Command) {
  "stop"   { docker compose down; exit $LASTEXITCODE }
  "logs"   { docker compose logs -f --tail 100; exit $LASTEXITCODE }
  "status" { docker compose ps -a; exit $LASTEXITCODE }
  "reset"  {
    $answer = Read-Host "  This deletes ALL DocuTrust data on this computer (accounts, documents). Type DELETE to continue"
    if ($answer -ne "DELETE") { Die "Cancelled." }
    docker compose down -v; exit $LASTEXITCODE
  }
  { $_ -in "start", "update", "rebuild" } { }
  default { Die "Unknown command '$Command'. Use: start, stop, logs, status, update, rebuild, reset." }
}
$buildFlag = @()
if ($Command -eq "update") {
  if (Get-Command git -ErrorAction SilentlyContinue) { git pull --ff-only }
  $buildFlag = @("--build")
} elseif ($Command -eq "rebuild") {
  $buildFlag = @("--build")
}

# ---- Private AI: the Ollama on this computer, with the small model ----------------------------
# No model server is downloaded as an image. The launcher starts the Ollama you already have and makes sure the model
# is there (smollm2:135m by default, pulled once only if missing). OLLAMA_MODE=off skips all of this.
$mode = EnvGet "OLLAMA_MODE"; if (-not $mode) { $mode = "auto" }
$chat = EnvGet "DOCUTRUST_OLLAMA_MODEL"; if (-not $chat) { $chat = "smollm2:135m" }
$env:CHAT_MODEL = $chat
function OllamaUp { try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://127.0.0.1:11434/api/tags | Out-Null; return $true } catch { return $false } }
if ($mode -ne "off") {
  if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Say "Ollama is not installed, so the private model is skipped (cloud only). Install it from https://ollama.com/download and run run.bat again."
    $mode = "off"
  } else {
    if (-not (OllamaUp)) {
      Say "Starting Ollama on this computer..."
      Start-Process ollama -ArgumentList "serve" -WindowStyle Hidden
      for ($i = 0; $i -lt 30 -and -not (OllamaUp); $i++) { Start-Sleep -Seconds 1 }
    }
    if (-not (OllamaUp)) { Say "Ollama did not start; continuing without the private model."; $mode = "off" }
    elseif (-not ((ollama list) -match "^$([regex]::Escape($chat))\s")) {
      Say "Downloading the model $chat (once)..."
      ollama pull $chat
      if ($LASTEXITCODE -ne 0) { Say "Could not download $chat; continuing without it."; $mode = "off" }
    }
  }
}
if ($mode -ne "off") { $mode = "host" }

$shown = if ($mode -eq "host") { $chat } else { "off" }
Say "Starting DocuTrust AI (private model: $shown). The first run builds everything and can take several minutes."
docker compose up -d @buildFlag --remove-orphans
if ($LASTEXITCODE -ne 0) { Die "Docker could not start the services. If a port is busy, free 3100 and 8300 (netstat -ano | findstr :3100)." }

Write-Host -NoNewline "  Waiting for the website"
$ready = $false
for ($i = 0; $i -lt 120 -and -not $ready; $i++) {
  try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://127.0.0.1:3100/ | Out-Null; $ready = $true } catch { Write-Host -NoNewline "."; Start-Sleep -Seconds 2 }
}
Write-Host ""
if (-not $ready) { Die "The website did not come up. See what happened with: run.bat logs" }

$admin = EnvGet "DOCUTRUST_ADMIN_USERNAME"
Write-Host @"

  OK DocuTrust AI is running

    Website   http://localhost:3100
    Admin     http://localhost:8300/admin/   (user: $admin, password: DOCUTRUST_ADMIN_PASSWORD in .env)

    Stop      run.bat stop       Logs   run.bat logs       Update   run.bat update
"@
if ($mode -eq "host") { Say "Chat with the private model: AI chat, then Model provider, then Local ($chat)." }
if (-not $env:NO_BROWSER) { Start-Process "http://localhost:3100" }
