# G0_RUNTIME_VERIFICATION_RESULT

## Scope

This is a read-only runtime verification. No application code, schema, configuration, environment variable, dependency, or Feature Flag was modified. No real Agent or DeepSeek request was submitted.

## A. Environment

| Component | Result | Evidence |
| --- | --- | --- |
| Frontend | PASS | Existing Vite development server returned HTTP 200 on the local frontend endpoint. |
| Backend | PASS (protected) | Spring Boot started and listened on port 8080. An unauthenticated protected request returned HTTP 401, confirming the authentication boundary. |
| AI Service | PASS | FastAPI `/health` returned HTTP 200 with `{"status":"AI Service Running"}`. |
| Database | PASS | Read-only SELECT confirmed fixed Document #18 and AnalysisTask #18 are both `SUCCESS`; the persisted result is valid JSON. |
| Vector Store | PASS | `legal_documents` contains exactly 4 chunks for user `1` and vector document `a48e95df-8db3-458c-a2eb-87b6458f0801`, with the expected filename, pages 1–4, and chunk indexes 0–3. |

## B. Full Flow

| Step | Result | Evidence |
| --- | --- | --- |
| Upload | Historical PASS | Fixed existing Demo Document #18 was used. No new document was created. |
| Task | Historical PASS | AnalysisTask #18 is `SUCCESS`. |
| Analysis | Historical PASS | Persisted result is valid JSON and contains 4 risk issues. |
| Agent | BLOCKED for fresh run | A new authenticated Agent submission was not possible without a supplied/reused JWT. |
| Citation | Historical PASS | Persisted risk result includes filename, page, and quote fields for issue evidence. |
| Persistence | PASS | Fixed Document #18, Task #18, and a non-empty persisted report remain present after service startup. |

Fixed Demo identifiers:

- Database document ID: `18`
- Task ID: `18`
- Vector document ID: `a48e95df-8db3-458c-a2eb-87b6458f0801`
- Filename: `citation_v1_gold_contract.pdf`

## C. Agent Trace

| Node | Result |
| --- | --- |
| Planner | BLOCKED |
| Contract Evidence Collector | BLOCKED |
| LegalReasoner | BLOCKED |
| Verifier | BLOCKED |
| Report Adapter | BLOCKED |

Reason: the current configured value of `AGENT_CORE_V2_ENABLED` is `false`. G0 rules prohibit changing Feature Flags or environment variables. In addition, execution traces are in-memory and no trace from the historical task is available after the runtime restart.

## D. LLM Runtime

| Field | Result |
| --- | --- |
| Provider | Not newly verified |
| Model | Not newly verified |
| Calls | Not newly verified |
| Tokens | Not newly verified |
| Latency | Not newly verified |
| Status | BLOCKED |

A fresh DeepSeek call would require a valid authenticated Agent submission and an Agent Core v2 run. G0 did not invent credentials, send a direct internal request that bypasses Backend, or change the Feature Flag.

## E. Failure Observation

| Scenario | Result | Issue |
| --- | --- | --- |
| AI Service unavailable | NOT EXECUTED | Requires an authenticated user flow to observe Backend and Frontend propagation. |
| LLM timeout | NOT EXECUTED | Inducing the scenario would require modifying transport/configuration behavior or sending a real Agent request. |
| Retriever failure | NOT EXECUTED | Inducing the scenario would require code/configuration changes or a real authenticated Agent request. |

## F. Issues Classification

### Blocker

1. **No authenticated runtime path available:** no reusable browser session or `EVALUATION_JWT_TOKEN` was available. G0 rules prohibit constructing or reading a JWT.
2. **Agent Core v2 is disabled by current configuration:** the value is `false`, while the requested Planner → Evidence Collector → LegalReasoner → Verifier trace requires v2. G0 rules prohibit changing the Feature Flag.
3. **Historical trace is unavailable:** Trace storage is process-local; the existing successful Task #18 persists its report but not an accessible fresh runtime trace after service restart.

### Passed

- Fixed Demo contract, task, report structure, evidence fields, database persistence, Chroma collection, user/document vector scope, and local service startup were verified.
- Backend and AI Service authentication boundaries returned HTTP 401 without required credentials/headers.

### Warning

- Local direct probes required proxy bypass because the host proxy intercepts normal localhost `curl` traffic. This was handled per request with `--noproxy '*'`; no environment or service configuration was changed.

## G. Final Status

G0 STATUS: BLOCKED
