#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
python=~/kubiko-micro/.venv/bin/python
if [[ -x /snap/ollama/current/bin/ollama ]]; then
    ollama=/snap/ollama/current/bin/ollama
    export OLLAMA_MODELS=${OLLAMA_MODELS:-/var/snap/ollama/common/models}
else
    ollama=$(command -v ollama)
    export OLLAMA_MODELS=${OLLAMA_MODELS:-$HOME/.ollama/models}
fi
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}

# Ollama initialise une identité à chaque premier lancement, même en mode local.
# Le fichier factice existe uniquement dans le montage privé du serveur hors ligne.
mounts=(--tmpfs "$HOME/.ollama" --ro-bind /dev/null "$HOME/.ollama/id_ed25519")
if [[ $OLLAMA_MODELS == "$HOME/.ollama/"* ]]; then
    mounts+=(--bind "$OLLAMA_MODELS" "$OLLAMA_MODELS")
fi

exec bwrap --unshare-net --die-with-parent --bind / / --dev-bind /dev /dev "${mounts[@]}" -- bash -c '
    set -euo pipefail
    python=$1 ollama=$2 script=$3
    shift 3
    export OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 KUBIKO_OFFLINE=1
    log=$(mktemp)
    "$ollama" serve >"$log" 2>&1 &
    server=$!
    cleanup() {
        kill "$server" 2>/dev/null || true
        wait "$server" 2>/dev/null || true
        rm -f -- "$log"
    }
    trap cleanup EXIT
    ready=0
    for _ in {1..50}; do
        if curl --noproxy "*" -fsS --max-time 1 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
            ready=1
            break
        fi
        kill -0 "$server" 2>/dev/null || break
        sleep 0.1
    done
    if [[ $ready == 0 ]]; then
        cat -- "$log" >&2
        exit 1
    fi
    "$python" "$script" "$@"
' bash "$python" "$ollama" "$project_dir/kubiko.py" "$@"
