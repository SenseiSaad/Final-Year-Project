#!/usr/bin/env bash
# DocuTrust AI, one command on Linux and macOS.   ./run.sh            start everything
#   ./run.sh stop | logs | status | update | rebuild | reset | native
set -e
cd "$(dirname "$0")"

say() { printf '\n  %s\n' "$*"; }
die() { printf '\n  ✗ %s\n\n' "$*" >&2; exit 1; }

case "${1:-start}" in
  native) shift; exec bash scripts/run-native.sh "$@" ;;
esac

# ---- Docker -----------------------------------------------------------------------------------
if ! command -v docker >/dev/null 2>&1; then
  case "$(uname -s)" in
    Darwin) die "Docker is not installed. Get Docker Desktop: https://www.docker.com/products/docker-desktop/ (or: brew install --cask docker)" ;;
    *)      die "Docker is not installed. Install it with: curl -fsSL https://get.docker.com | sh   then log out and in again." ;;
  esac
fi
docker info >/dev/null 2>&1 || die "Docker is installed but not running. Start Docker Desktop (or: sudo systemctl start docker), then run ./run.sh again."
docker compose version >/dev/null 2>&1 || die "Docker Compose v2 is missing. Update Docker, or install the docker-compose-plugin package."

# ---- .env: created once, secrets filled in for you --------------------------------------------
[ -f .env ] || { cp .env.example .env; say "Created .env from .env.example. Add your own keys there any time."; }

env_get() { sed -n "s/^$1=//p" .env | tail -n 1; }
env_set() {
  local key="$1" value="$2" tmp
  tmp="$(mktemp)"
  if grep -q "^$key=" .env; then
    awk -v k="$key" -v v="$value" 'BEGIN{FS=OFS="="} $1==k {print k "=" v; next} {print}' .env > "$tmp"
  else
    { cat .env; printf '\n%s=%s\n' "$key" "$value"; } > "$tmp"
  fi
  cat "$tmp" > .env && rm -f "$tmp"
}
secret() { openssl rand -hex 24 2>/dev/null || LC_ALL=C tr -dc 'a-f0-9' </dev/urandom | head -c 48; }
fill() { # fill KEY [VALUE]: set it when empty or still a placeholder
  local current; current="$(env_get "$1")"
  if [ -z "$current" ] || [[ "$current" == change-me* ]]; then env_set "$1" "${2:-$(secret)}"; fi
}
fill DJANGO_SECRET_KEY
fill DOCUTRUST_ORIGIN_SECRET
fill POSTGRES_PASSWORD
fill DOCUTRUST_ADMIN_USERNAME admin
fill DOCUTRUST_ADMIN_PASSWORD

# ---- Commands that need no setup ----------------------------------------------------------------
case "${1:-start}" in
  stop)   exec docker compose down ;;
  logs)   exec docker compose logs -f --tail 100 ;;
  status) exec docker compose ps -a ;;
  reset)
    printf '  This deletes ALL DocuTrust data on this computer (accounts, documents). Type DELETE to continue: '
    read -r answer; [ "$answer" = DELETE ] || die "Cancelled."
    exec docker compose down -v ;;
esac

# ---- Private AI: the Ollama on this computer, with the small model ----------------------------
# No model server is downloaded as an image. The launcher starts the Ollama you already have and makes sure the model
# is there (smollm2:135m by default, about 270 MB, pulled once only if missing). OLLAMA_MODE=off skips all of this.
mode="$(env_get OLLAMA_MODE)"; mode="${mode:-auto}"
chat_model="$(env_get DOCUTRUST_OLLAMA_MODEL)"; chat_model="${chat_model:-smollm2:135m}"
export CHAT_MODEL="$chat_model"
if [ "$mode" != off ]; then
  if ! command -v ollama >/dev/null 2>&1; then
    say "Ollama is not installed, so the private model is skipped (cloud only). Install it from https://ollama.com/download and run ./run.sh again."
    mode=off
  else
    # On Linux the containers reach this computer through the Docker bridge, so Ollama must listen there; Mac and
    # Windows (Docker Desktop) reach it on the normal local address.
    if [ "$(uname -s)" = Linux ]; then
      bridge="$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}' 2>/dev/null || true)"
      addr="${bridge:-172.17.0.1}:11434"
    else
      addr="127.0.0.1:11434"
    fi
    export OLLAMA_HOST="$addr"
    if ! curl -fsS --max-time 2 "http://$addr/api/tags" >/dev/null 2>&1; then
      if [ "$(uname -s)" = Linux ] && curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
        say "Your Ollama only listens on 127.0.0.1, which Docker cannot reach. Run it once like this, then start again:"
        say "  sudo systemctl edit ollama   (add: Environment=\"OLLAMA_HOST=0.0.0.0\")   or stop it and let ./run.sh start Ollama for you."
        mode=off
      else
        say "Starting Ollama on this computer..."
        (nohup ollama serve >"${TMPDIR:-/tmp}/docutrust-ollama.log" 2>&1 &)
        for _ in $(seq 1 30); do curl -fsS --max-time 2 "http://$addr/api/tags" >/dev/null 2>&1 && break; sleep 1; done
      fi
    fi
    if [ "$mode" != off ]; then
      curl -fsS --max-time 2 "http://$addr/api/tags" >/dev/null 2>&1 || { say "Ollama did not start; continuing without the private model."; mode=off; }
    fi
    if [ "$mode" != off ] && ! ollama list | awk '{print $1}' | grep -qx "$chat_model"; then
      say "Downloading the model $chat_model (once)..."
      ollama pull "$chat_model" || { say "Could not download $chat_model; continuing without it."; mode=off; }
    fi
  fi
fi
[ "$mode" = off ] || mode=host

build_flag=""
case "${1:-start}" in
  update)  git pull --ff-only || true; build_flag="--build" ;;
  rebuild) build_flag="--build" ;;
  start)   ;;
  *) die "Unknown command '$1'. Use: start, stop, logs, status, update, rebuild, reset, native." ;;
esac

say "Starting DocuTrust AI (private model: $([ "$mode" = host ] && echo "$chat_model" || echo off)). The first run builds everything and can take several minutes."
docker compose up -d $build_flag --remove-orphans || die "Docker could not start the services. If a port is busy, free 3100 and 8300 (lsof -i :3100)."

printf '  Waiting for the website'
for _ in $(seq 1 120); do
  curl -fsS --max-time 2 -o /dev/null http://127.0.0.1:3100/ 2>/dev/null && { ready=1; break; }
  printf '.'; sleep 2
done
echo
[ -n "${ready:-}" ] || die "The website did not come up. See what happened with: ./run.sh logs"

cat <<MSG

  ✓ DocuTrust AI is running

    Website   http://localhost:3100
    Admin     http://localhost:8300/admin/   (user: $(env_get DOCUTRUST_ADMIN_USERNAME), password: DOCUTRUST_ADMIN_PASSWORD in .env)

    Stop      ./run.sh stop       Logs   ./run.sh logs       Update   ./run.sh update
MSG
if [ "$mode" = host ]; then
  say "Chat with the private model: AI chat, then Model provider, then Local ($chat_model)."
fi
[ -n "${NO_BROWSER:-}" ] || { command -v xdg-open >/dev/null 2>&1 && xdg-open http://localhost:3100 >/dev/null 2>&1 || { command -v open >/dev/null 2>&1 && open http://localhost:3100; }; } || true
