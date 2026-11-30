# M1 Demo Stability Runbook

This runbook prepares one controlled Legal AI Agent demonstration. It does not
change Agent behavior and does not provide a fallback or canned result.

## Demo contracts

Primary demo contract:

- Database document ID: `18`
- Task ID: `18`
- Filename: `citation_v1_gold_contract.pdf`
- Vector document ID: `a48e95df-8db3-458c-a2eb-87b6458f0801`
- Fixed question: `请分析这份合同的付款期限、自动续期和违约责任风险`

This is the primary contract because it is the known stable control case with
real Agent output, citations, and exact PDF highlighting.

Manual backup contract:

- Database document ID: `19`
- Task ID: `19`
- Filename: `AI法律Agent测试合同_企业软件服务合同.pdf`
- Vector document ID: `1d19e21d-fd8f-40f3-b534-6f22f05dd091`

The backup is a presenter choice only. The application does not automatically
switch contracts, retry the Agent, or present cached output as a live result.

## Demo network mode

`DEMO_NETWORK_MODE=DIRECT` is selected for M1. Three unauthenticated probes via
the current proxy and three direct probes all received complete HTTP `401`
responses. Direct probes were consistently lower latency.

The route is scoped only to the demo AI process. The startup script unsets proxy
variables in that process and does not modify shell profiles, `.env` files, or
system proxy settings.

## Start services

Start Backend and Frontend using their normal local development configuration.
Start the AI Service with the M1 wrapper:

```bash
cd ~/projects/legal-ai-agent
./ai-service/scripts/start_demo_ai.sh
```

The wrapper:

- enables `AGENT_CORE_V2_ENABLED=true` only in the demo AI process;
- selects the direct DeepSeek route only in that process;
- uses the existing `ai-service/.env` secrets without printing them;
- starts Uvicorn without reload;
- writes only a process ID to `/tmp/legal-ai-agent-demo-ai.pid`.

The production/default configuration remains
`AGENT_CORE_V2_ENABLED=false`.

## Run the non-model preflight

After Backend, Frontend, and the demo AI process are running:

```bash
cd ~/projects/legal-ai-agent/ai-service
venv/bin/python -m scripts.demo_preflight
```

During an uncommitted code review only, the Git cleanliness gate can be relaxed:

```bash
DEMO_PREFLIGHT_REQUIRE_CLEAN=false \
  venv/bin/python -m scripts.demo_preflight
```

Do not use that override for the actual presentation.

The preflight performs no inference. It checks:

- expected Git branch and, by default, a clean worktree;
- AI `/health`, Backend availability, and Frontend availability;
- the selected unauthenticated DeepSeek HTTP/TLS route;
- the running AI process feature flag and proxy isolation;
- the primary vector document through read-only SQLite;
- the primary document/task pair through one fixed read-only MySQL `SELECT`.

The preflight never calls `/chat/completions`, `/agent/skill/chat`, or an Agent
runner. It does not upload files or modify the database.

## Manual acceptance gate

After preflight reports `READY FOR DEMO`, obtain explicit authorization for one
real DeepSeek Agent request. The user performs the browser login and submits the
fixed question exactly once. Do not retry automatically if it fails.
