# G0 Runtime Fixture Strategy Review

## Git Baseline

- Branch: `feat/agent-mvp-v1`
- Commit: `b5c3d9178a48a4ebfe3419f9fa033169bf8eb1bb`
- Working Tree: only the pre-existing untracked `docs/reports/` directory.
- Diff Check: PASS.
- This review made no source, configuration, database, or runtime changes.

## Current Architecture

### Upload Flow

```text
Frontend upload
  -> POST /api/documents/upload
  -> DocumentUploadController
  -> Document row creation
  -> original-file storage
  -> AnalysisTask row creation
  -> async DocumentAnalysisProcessor
  -> AI Service /documents/upload
  -> AI Service /agent/skill/chat
  -> DeepSeek through the selected Agent runtime
```

### Document Creation

`DocumentUploadController.upload(...)` generates a vector document UUID, creates the user-owned Document with status `PENDING`, and stores the original uploaded file using `DocumentStorage`.

### Task Creation

The same controller creates an `AnalysisTask` for the newly persisted Document before scheduling processing.

### Analysis Trigger

The controller invokes the injected `DocumentAnalysisProcessor.process(...)`. The processor is a Spring bean whose method is annotated with `@Async`; async processing is enabled by `AsyncConfig`.

### Agent Trigger

The processor:

1. marks the task/document as processing;
2. calls AI Service `/documents/upload` to index the content;
3. calls AI Service `/agent/skill/chat` with the generated vector document ID in context;
4. persists success or failure status.

There is no document-only mode, queue hold, or separate task-creation endpoint in the current production API.

## G0.3 Problem

A real, indexed Document and its AnalysisTask can only be created through the required upload endpoint. That endpoint automatically triggers the Agent path. Therefore, it is not possible to create the requested real fixture while also forbidding any Agent or DeepSeek call.

Stopping AI Service would create a failed, non-indexed task rather than a valid runtime fixture. Direct database inserts, ownership changes, and fabricated results are explicitly prohibited and would not prove the user flow.

## Existing Options

### Existing Fixture Mechanism

**NO** for production-persistent fixtures.

Available repository resources:

- Offline evaluation case JSON, gold annotations, and skill fixtures.
- Demo startup/preflight scripts.
- Unit/integration test mocks.

These mechanisms are not a replacement for a user-owned Document, Task, Chroma vectors, original PDF, and persisted report created through the production upload flow. No seed script or fixture loader creates production API assets.

### Existing Demo Assets

- Available: **YES**, as local validated demo/evaluation metadata and historically uploaded sample resources.
- Reusable for this G0 fixture: **NO** without the existing owner's authenticated session.
- Reason: user isolation correctly scopes Documents and Tasks. The validated demo document is owned by user ID 1; its contents and task cannot be copied or reassigned to a dedicated G0 user.

### Option A - Real User Flow Fixture

```text
Create dedicated test user
  -> upload synthetic multi-page PDF
  -> allow automatic analysis
  -> collect persisted task/report/citations
  -> perform G0 runtime verification
```

| Assessment | Result |
|---|---|
| Feasible | YES, with explicit authorization for the one unavoidable real Agent/DeepSeek analysis. |
| Security Risk | Low when the account is dedicated, the PDF is synthetic/non-production, credentials are not committed or logged, and the run is scoped to that single fixture. |
| Recommended | YES. |

Benefits: validates the exact Frontend -> Backend -> AI Service -> Agent -> citation path and gives the next G0 run a repeatable, owner-isolated asset.

Cost: produces one genuine task and outbound LLM request. It must be an explicitly authorized test run.

### Option B - Reuse Existing Successful Demo

```text
Authorized owner login
  -> existing document/task
  -> runtime verification
```

| Assessment | Result |
|---|---|
| Feasible | Conditionally YES, only when the resource owner provides a legitimate authenticated session. |
| Security Risk | Moderate operationally because the asset is not dedicated to G0 and must never be accessed via a different user. |
| Recommended | NO as the default fixture strategy. |

This option may be useful for manual demo acceptance, but it does not establish an independently owned fixture.

### Option C - Add a Test Fixture API

| Assessment | Result |
|---|---|
| Requires Code Change | YES. |
| Allowed During G0 | NO. |
| Recommended | NO for G0. |

It would expand production surface area and is unnecessary when Option A is explicitly authorized.

## Recommendation

**Recommended Strategy: A**

Create a dedicated G0 test user through the existing registration API, generate or select a synthetic multi-page SaaS contract PDF that contains no customer data or personal information, and use the existing upload flow once.

### Security Impact

- No code or schema change is required.
- No user resource is copied or reassigned.
- The test user remains isolated from existing demo/production users.
- The contract is synthetic and purpose-limited.
- Credentials/JWT/API keys must not be stored in source, reports, logs, or Git.
- The one automatic Agent/DeepSeek execution is declared up front and can be observed for G0 evidence.

### Code Change Required

**NO**

### Next Phase

A narrowly authorized G0 fixture-creation execution using Option A, followed by `G0_RUNTIME_VERIFICATION_RETRY`. The authorization must expressly permit the one automatic Agent/DeepSeek invocation caused by the existing upload workflow.

## Decision

READY AFTER OPTION A
