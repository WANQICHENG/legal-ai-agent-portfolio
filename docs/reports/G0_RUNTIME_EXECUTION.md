# G0 Runtime Execution Report

## Environment

- Branch: feat/agent-mvp-v1
- Commit: b5c3d9178a48a4ebfe3419f9fa033169bf8eb1bb
- Diff check: PASS. Working tree contains only requested untracked docs/reports files.
- Frontend, Backend, and AI Service were started locally.
- AI Service used the existing demo startup script with AGENT_CORE_V2_ENABLED=true and DEMO_NETWORK_MODE=DIRECT. Default configuration was not changed.

## Test User and Contract

- Primary successful fixture user: ID 5; created at 2026-08-24 16:03:34.
- Authentication succeeded during the controlled registration, login, and upload session.
- No password, JWT, cookie, API key, or service token was recorded.
- Contract: g0_runtime_synthetic_saas_contract.pdf, a four-page synthetic SaaS agreement.
- The PDF has no real customer, personal, company, or production data. It contains service scope, payment, renewal/termination, liability, and data-protection clauses.
- Structural PDF validation: 4 pages and 2,800 extractable characters. Visual rendering was unavailable because no PDF renderer exists in this environment.

## Upload and Persistence

| Field | Value |
|---|---|
| Database Document ID | 27 |
| Vector Document ID | 1f52b9b1-8a4b-48d8-83b6-ad88aebf5a59 |
| Task ID | 27 |
| Upload HTTP | 200 |
| Document / Task status | SUCCESS / SUCCESS |

The normal upload API created the Document and Task, stored the original PDF, indexed it, called the Agent, and persisted the report. No direct database write or fabricated result was used.

## Ownership, Retrieval, and Citation

- Document #27 is owned by user #5.
- Equivalent dedicated-user access verification: own document content returned HTTP 200; Document #18 and Task #18 returned HTTP 404.
- Chroma legal_documents scope for user #5 and the vector document ID: 5 chunks; pages 1,1,2,3,4; chunk indexes 0,1,2,3,4; all metadata filenames match the synthetic PDF.
- Task #27 result is valid JSON with 5 risk issues and 3 report sources.
- First risk has one bound evidence item with page 1 and chunk 0.
- Evidence binding and persisted filename/page/chunk metadata: PASS.
- Browser PDF open/highlight interaction: NOT RUN; end-user PDF location therefore NOT VERIFIED.

## Runtime Trace

Observed safe AI logs recorded these V2 failure traces:

| Run ID | Node | Category | Total duration |
|---|---|---|---:|
| 2b219066-cb11-4e4a-834b-eadf687b7f18 | legal_reasoner | VALIDATION_ERROR | 44,148.68 ms |
| aa67f90e-75d1-409e-867e-0d2771a3ed8d | legal_reasoner | UNKNOWN | 49,594.07 ms |
| c3ae78db-e532-45dd-96d5-50ce31997587 | planner | VALIDATION_ERROR | 14,191.19 ms |
| 3710fa64-6342-47d7-8ca2-f1c64556cea7 | planner | VALIDATION_ERROR | 11,458.08 ms |
| 52c2dc19-e6c7-4aab-872a-753173cc88c0 | planner | VALIDATION_ERROR | 26,760.90 ms |

- Planner: executed and failed in three controlled calls.
- LegalReasoner: executed and failed in two upload-backed calls.
- Evidence Collector, Legal Retriever, and Verifier: no independently retrievable successful node trace remained after restart.
- Trace storage is bounded in process memory. Restart removes historical in-memory traces.

## LLM Runtime

- Provider: configured DeepSeek-compatible service.
- Real Agent path: YES. AI Service processed real agent requests and Task #27 persisted a successful analysis.
- DeepSeek called: YES for the upload-backed analysis and controlled calls.
- Model name and token usage: NOT AVAILABLE in retained G0 evidence.
- Token tracking: FAIL for this acceptance run. LLMMetricsStore is in memory and its info logs were not retained in the available stream.

## Stability Test

The fixed question was submitted three consecutive times against the same synthetic-contract content and one isolated user/document scope.

| Run | HTTP | Outcome | Observed terminal node |
|---:|---:|---|---|
| 1 | 502 | failed | planner / VALIDATION_ERROR |
| 2 | 502 | failed | planner / VALIDATION_ERROR |
| 3 | 502 | failed | planner / VALIDATION_ERROR |

No retry policy, Prompt, Agent node, Retriever, model setting, or code was changed. These three failures are retained as observed, not replaced with a successful run.

## Failure Recovery

- AI Service restart: PASS.
- Post-restart health: HTTP 200.
- Task #27 after restart: SUCCESS with result present.
- Trace/metrics restart persistence: FAIL by design because both stores are memory-only.
- Timeout injection and browser-refresh behavior: NOT RUN; no authorized fault-injection or browser session was available.

## Result

G0 STATUS: BLOCKED

## Blocking Items

1. Three consecutive Agent requests did not succeed; all failed at Planner validation.
2. Successful node trace histories and LLM metrics are not externally retained across the required AI restart.
3. Browser-level PDF citation opening/highlighting was not exercised.
4. No timeout fault-injection path was available without adding test code or changing runtime configuration.

No P0 work, retry/timeout modification, progress UI work, or Legal RAG expansion was started.
