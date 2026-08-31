# G0_RUNTIME_ACCESS_PREPARATION_RESULT

## A. Environment

- Branch: `feat/agent-mvp-v1`
- Commit: `b5c3d9178a48a4ebfe3419f9fa033169bf8eb1bb`
- Working tree at start: only the pre-existing untracked `docs/reports/` directory; no tracked code or configuration changes.
- Frontend: available locally on `127.0.0.1:5173` (HTTP 200).
- Backend: running locally on `127.0.0.1:8080`; protected endpoint correctly returns HTTP 401 without a JWT.
- AI Service: available locally on `127.0.0.1:8000/health` (HTTP 200).
- Database: available through the running Backend. Existing registration and protected document-list checks completed successfully.
- Vector Store: existing local Chroma contract collection remains available for the validated demo contract; no vector mutation was performed in G0.1.

## B. Feature Flag

- `AGENT_CORE_V2_ENABLED`: `false` in the current/default AI Service configuration.
- Activation available: **YES**.
- Activation location: `ai-service/scripts/start_demo_ai.sh`.
- Required command for a future G0 retry:

  ```bash
  ./ai-service/scripts/start_demo_ai.sh
  ```

  The script starts an AI Service child process with `AGENT_CORE_V2_ENABLED=true` and `DEMO_NETWORK_MODE=DIRECT`, clears proxy variables for that child process, and does not change the persisted default setting.

## C. Authentication

| Check | Result | Evidence |
|---|---|---|
| Register | PASS | Existing `POST /api/users` returned HTTP 200 for one isolated local verification account. |
| Login | PASS | Existing `POST /api/auth/login` returned HTTP 200. |
| JWT | PASS | Login returned a JWT; its value was used only in-process and was neither logged nor persisted. |
| Frontend Session | PASS (implementation) | The Login page calls the existing auth store, which stores the token in `localStorage`; the Axios interceptor sends `Authorization: Bearer <token>` for API calls. |

- Test account created: **YES**.
- Test account user ID: `2`.
- The randomly generated username, password, and JWT were deliberately not recorded.
- The JWT-authenticated `GET /api/documents` check returned HTTP 200.

## D. Runtime Access

- Frontend to Backend: available; frontend uses the existing Axios base URL and JWT interceptor.
- Backend to AI Service: statically wired through `AiServiceClient`, with `X-Service-Token` and trusted `X-User-Id` headers.
- Agent endpoint: `POST /agent/skill/chat` is registered by AI Service OpenAPI. A request without the internal service token returns HTTP 401, confirming the internal boundary is active.
- No Agent request, contract upload, task creation, or DeepSeek call was made during G0.1.

## E. Trace Availability

- Trace storage: bounded in-process memory via `AgentExecutionTraceStore`.
- Capacity: up to 100 run records.
- Node information: node name, status, timestamps, duration, and classified error category only.
- Historical Trace: **NO** after an AI Service restart.
- Restart Persistence: **NO**. Trace data is not stored in MySQL, Redis, or files in this MVP.
- A future G0 execution must collect its `run_id` and trace before restarting the AI Service.

## F. LLM Metrics

- Available: **YES** during an Agent Core v2 run.
- Storage: bounded in-process memory via `LLMMetricsStore`, grouped by `run_id`.
- Available fields: `run_id`, `node_name`, `model_name`, `duration_ms`, `input_tokens`, `output_tokens`, `total_tokens`, `success`, and `error_category`.
- Token fields are safely `null` when the provider does not supply usage metadata; no token estimation is performed.
- Missing for G0.1: no real V2 Agent run was intentionally executed, so there is no new runtime metric sample to inspect.

## G. Remaining Blockers

### Blocker

1. The validated fixed demo contract (`citation_v1_gold_contract.pdf`, database document ID `18`) belongs to its existing owner. The newly created isolated account (user ID `2`) must not access it under the projectss user-isolation policy.
2. A G0 retry therefore requires either:
   - an authenticated browser session for the existing authorized demo user; or
   - explicit authorization to upload and process the fixed test contract under a dedicated local test user.
3. The future G0 retry must restart the AI Service using `start_demo_ai.sh` so the V2 Agent Core is activated for that process while the persisted default remains `false`.

### Warning

- Local command-line HTTP checks require bypassing the workstation proxy for `127.0.0.1`; this is an execution-environment condition only and no environment/configuration was changed.
- Trace and metrics must be observed before an AI Service restart because both stores are memory-only.

## H. Final Decision

G0 READY: NO

G0.1 prepared and verified the local service, authentication, V2 activation, service-auth, trace, and metrics prerequisites. It intentionally did not run an Agent request or DeepSeek. The remaining authorization/document-ownership condition must be resolved before the fixed-contract G0 runtime verification can be repeated.
