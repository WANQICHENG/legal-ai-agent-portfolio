#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
AI_SERVICE_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
DEMO_PYTHON="${AI_SERVICE_DIR}/venv/bin/python"
DEMO_AI_HOST="${DEMO_AI_HOST:-127.0.0.1}"
DEMO_AI_PORT="${DEMO_AI_PORT:-8000}"
DEMO_AI_PID_FILE="${DEMO_AI_PID_FILE:-/tmp/legal-ai-agent-demo-ai.pid}"

if [[ ! -x "${DEMO_PYTHON}" ]]; then
    echo "Demo AI virtual environment is missing: ai-service/venv" >&2
    exit 1
fi

export AGENT_CORE_V2_ENABLED=true
export DEMO_NETWORK_MODE=DIRECT
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
export NO_PROXY="${NO_PROXY:+${NO_PROXY},}api.deepseek.com,deepseek.com"
export no_proxy="${NO_PROXY}"

umask 077
cd "${AI_SERVICE_DIR}"
"${DEMO_PYTHON}" -m uvicorn app.main:app \
    --host "${DEMO_AI_HOST}" \
    --port "${DEMO_AI_PORT}" &
DEMO_AI_PID=$!
printf '%s\n' "${DEMO_AI_PID}" > "${DEMO_AI_PID_FILE}"

cleanup() {
    if kill -0 "${DEMO_AI_PID}" 2>/dev/null; then
        kill "${DEMO_AI_PID}" 2>/dev/null || true
        wait "${DEMO_AI_PID}" 2>/dev/null || true
    fi
    rm -f -- "${DEMO_AI_PID_FILE}"
}
trap cleanup EXIT INT TERM

echo "Demo AI Service starting (network=DIRECT, agent_core_v2=enabled, port=${DEMO_AI_PORT})"
wait "${DEMO_AI_PID}"
