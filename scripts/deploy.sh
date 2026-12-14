#!/usr/bin/env bash
# Put the agent on your cloud server and keep it running 24/7. Run it on your LAPTOP, from the repo folder.
#
#   bash scripts/deploy.sh USER@IP KEYFILE        first time, e.g.  bash scripts/deploy.sh ubuntu@1.2.3.4 ~/Downloads/key.pem
#   bash scripts/deploy.sh                        again later (remembers the server in .server_host / .server_key)
#   bash scripts/deploy.sh status | logs | trail | restart | stop | start | ssh | update | test-ssh
#
#   update   = copy new code only (not .env / login) and restart
#   --stop-local    stop an agent running on this laptop first (only ONE copy may run)
#   --skip-checks   don't run the offline tests before deploying (not recommended)
#
# It never prints secrets. .env and secrets/ go only over the encrypted SSH connection to YOUR server.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
ROOT=$(pwd)
ok()   { printf '\033[32mOK  \033[0m %s\n' "$*"; }
warn() { printf '\033[33mWARN\033[0m %s\n' "$*"; }
fail() { printf '\033[31mFAIL\033[0m %s\n' "$*"; echo "DEPLOY FAILED"; exit 1; }

CMD=deploy; STOP_LOCAL=0; SKIP=0; ARGS=()
for a in "$@"; do
  case "$a" in
    --stop-local) STOP_LOCAL=1;; --skip-checks) SKIP=1;;
    status|logs|trail|restart|stop|start|ssh|update|test-ssh|deploy) CMD=$a;;
    *) ARGS+=("$a");;
  esac
done
HOST="${ARGS[0]:-${TG_AGENT_HOST:-$(cat .server_host 2>/dev/null)}}"
KEY="${ARGS[1]:-${TG_AGENT_KEY:-$(cat .server_key 2>/dev/null)}}"
KEY="${KEY/#\~/$HOME}"
[ -n "$HOST" ] || fail "say which server: bash scripts/deploy.sh USER@IP KEYFILE   (USER is ubuntu / azureuser / opc ..., see deploy/README.md)"
[[ "$HOST" == *@* ]] || fail "'$HOST' must look like USER@IP, e.g. ubuntu@1.2.3.4"
SSH_OPTS=(-o ConnectTimeout=15 -o ServerAliveInterval=20 -o StrictHostKeyChecking=accept-new -o BatchMode=yes)
if [ -n "$KEY" ]; then
  [ -f "$KEY" ] || fail "key file not found: $KEY"
  chmod 600 "$KEY" 2>/dev/null || true
  [ "$(stat -c %a "$KEY" 2>/dev/null || stat -f %Lp "$KEY")" = 600 ] || warn "key file permissions are not 600 (on Windows drives: copy it into ~/.ssh first)"
  SSH_OPTS+=(-i "$KEY")
fi
S() { ssh "${SSH_OPTS[@]}" "$HOST" "$@"; }

case "$CMD" in
  status)  S 'systemctl is-active tg-agent; uptime -p; free -m | sed -n 2p; tail -5 tg-agent/logs/run.out'; exit;;
  logs)    S 'tail -n 50 -f tg-agent/logs/run.out'; exit;;
  trail)   S 'tail -n 40 tg-agent/logs/trail.log'; exit;;
  restart|stop|start) S "sudo systemctl $CMD tg-agent; systemctl is-active tg-agent"; exit;;
  ssh)     ssh "${SSH_OPTS[@]/BatchMode=yes/BatchMode=no}" "$HOST"; exit;;
esac

# ---------------------------------------------------------------- 1. can we reach the server?
echo "== 1. connect to $HOST"
for i in $(seq 1 12); do
  OUT=$(S 'echo CONNECTED' 2>&1) && break
  case "$OUT" in
    *"Permission denied"*) fail "the server refused the key. Check the user name (ubuntu / azureuser / opc) and the key file. deploy/README.md 'If something fails'";;
    *"Could not resolve"*) fail "'${HOST#*@}' is not a valid address: copy the PUBLIC IP from the cloud console";;
  esac
  [ "$i" = 1 ] && warn "no answer yet (a new VM takes 1-3 minutes to boot). Retrying for up to 3 minutes..."
  sleep 15
done
echo "$OUT" | grep -q CONNECTED || fail "cannot reach $HOST on port 22. Is the VM running? Is the IP the PUBLIC one? Does the firewall/security group allow SSH (port 22)?
      $(echo "$OUT" | tail -2)"
ok "SSH works"
[ "$CMD" = test-ssh ] && { echo "$HOST" > .server_host; [ -n "$KEY" ] && echo "$KEY" > .server_key; exit 0; }

# ---------------------------------------------------------------- 2. local checks
echo "== 2. check this laptop"
[ -f agent.py ] || fail "agent.py not found. Build it first (BUILD.md §0), or run this from the repo folder"
[ -f requirements.txt ] || fail "requirements.txt missing"
if [ "$CMD" = deploy ]; then
  [ -f .env ] || fail ".env missing: cp .env.example .env and fill it in"
  [ -f secrets/tg.session ] || fail "not logged in to Telegram yet: run  python setup.py  (you type the code), then deploy again"
fi
PY=python3; [ -x .venv/bin/python ] && PY=.venv/bin/python
if [ "$SKIP" = 0 ]; then
  if $PY scripts/check.py all >/tmp/tg-deploy-check.log 2>&1; then ok "offline tests pass"
  else tail -25 /tmp/tg-deploy-check.log; fail "offline tests fail on this laptop: fix them first (python scripts/check.py all)"; fi
fi
LOCAL=$(pgrep -f "python[0-9.]* .*agent\.py" | while read -r p; do [ "$(readlink -f /proc/$p/cwd 2>/dev/null)" = "$ROOT" ] && echo "$p"; done)
if [ -n "$LOCAL" ]; then
  if [ "$STOP_LOCAL" = 1 ]; then kill $LOCAL; sleep 3; ok "stopped the agent running on this laptop"
  else fail "the agent is RUNNING on this laptop. Only one copy may run with one Telegram login. Stop it (Ctrl+C) or add --stop-local"; fi
fi
ok "laptop ready"

# ---------------------------------------------------------------- 3. copy
echo "== 3. copy files to the server"
tar czf - --exclude=./.env --exclude=./secrets --exclude=./.venv --exclude=./logs --exclude=./workspace --exclude=./.git \
    --exclude='*.pem' --exclude=./.server_host --exclude=./.server_key --exclude='__pycache__' . \
  | S 'mkdir -p ~/tg-agent && tar xzf - -C ~/tg-agent' || fail "copying the code failed"
ok "code copied"
if [ "$CMD" = deploy ]; then
  tar czf - .env secrets | S 'cd ~/tg-agent && umask 077 && tar xzf - && chmod 600 .env && chmod 700 secrets && chmod 600 secrets/*' \
    || fail "copying .env and the login failed"
  ok ".env and Telegram login copied (encrypted SSH, readable only by you on the server)"
fi

# ---------------------------------------------------------------- 4. install + start + verify (on the server)
echo "== 4. set up the server (first time: 3-8 minutes)"
S 'bash ~/tg-agent/scripts/server_setup.sh' 2>&1 | tee /tmp/tg-deploy-remote.log
grep -q "DEPLOY OK" /tmp/tg-deploy-remote.log || fail "server setup did not finish. The FAIL line above says why"

echo "$HOST" > .server_host; [ -n "$KEY" ] && echo "$KEY" > .server_key
echo
ok "DONE. The agent runs 24/7 on $HOST (it restarts by itself and after reboots)."
echo "     In Telegram, open your status group and send:  !status"
echo "     From this laptop:  bash scripts/deploy.sh status | logs | trail"
echo "     Do NOT start agent.py on this laptop any more (one Telegram login = one running copy)."
