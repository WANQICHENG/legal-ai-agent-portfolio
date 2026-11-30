# P5.4 Final Cleanup Audit

Status: **BLOCKED** — required regression and trust-boundary checks pass, but the existing P5.4 browser suite fails at 390px with 125% CSS zoom.

Date: 2026-09-03. Branch: `feat/agent-mvp-v1`.
HEAD: `7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2` (unchanged).
Commit: NO. Push: NO.

## A. Cleanup Result

The previously listed `/tmp/p54*` component copies and browser artifacts were already absent at audit start. No project-owned `.orig`, `.rej`, `.patch`, `.bak`, `.tmp`, Python cache, screenshot or browser-test report artifacts were found outside dependency internals.

This audit installed external Playwright 1.58.2 / Chromium headless shell 145.0.7632.6 in a disposable directory. The installer encountered incomplete downloads/TLS disconnects; a resumed download of the same official archive completed and passed ZIP integrity testing. No project dependency or lockfile was changed.

After testing, the audit's localhost Vite process was stopped. These inspected, explicit targets were deleted:

| Target | Content |
| --- | --- |
| `/tmp/p54-audit.jPXCKH` | Approximately 385 MB of browser/tooling/archive, 19 synthetic screenshots, temporary font configuration/cache/links, and one diagnostic script |
| `frontend/dist` | Generated frontend build |
| `backend/target` | Compiled classes and generated test reports |
| `frontend/node_modules/.tmp` | TypeScript build cache |
| `frontend/node_modules/.vite` | Vite dependency cache |
| `frontend/node_modules/.vite-temp` | Generated Vite configuration cache |

These were deleted, not moved to trash; they are regenerable. Original Windows fonts, installed project dependencies, AI venv, environment files, data, formal source, tests and reports were retained. No remaining `/tmp/p54*` or project-owned test artifact directories were found.

All **784** tracked/non-ignored-untracked files present at audit start had identical SHA-256 hashes after regression and cleanup, before adding this report. This cleanup changes no existing file.

## B. Evidence Boundary Audit

Confirmed data path:

`Existing LegalRiskReport → existing evidence locators / citation metadata → trust presentation`

- `ContractEvidence` supplies document ID, filename, page, chunk index and quote. Its public schema does not provide an independent per-evidence verification result or Evidence ID.
- The UI displays returned locator metadata only. It explicitly distinguishes chunk position from Evidence ID and shows the latter as not provided.
- Evidence verification is displayed as `未提供` (Not provided), not an inferred Verified/PASS/Trusted state.
- Unverified quote text is not rendered in the trust panel. Its source button is disabled, and the panel does not emit the event that would forward a quote to the existing highlighter.
- The parser still retains the existing quote field in application data. This is display suppression, not removal from the API response or a data-redaction guarantee.
- Independent original-contract PDF viewing/paging remains available. It is not labeled as an independently verified evidence action.
- Internal verified report types and ledger `VERIFIED_REPORT` status are not promoted to per-evidence verification. No new ledger join, Evidence record or verification result is generated.
- Missing evidence uses the neutral `No verified evidence attached` message; unknown injected verification fields do not change that boundary.

Result: PASS for the audited presentation contract and synthetic tests.

## C. Citation Boundary Audit

- Citation IDs originate from existing issue `legal_citation_ids`. Details use matching report source metadata only; missing or multiple matching sources are not presented as a trusted selection.
- Legal Evidence ID, article ID, source name, effective date, version and content hash are existing source fields, not UI-generated references.
- `publicSourceDomain` displays only a hostname from an accepted HTTP(S) URL. It excludes URL credentials, path, query and fragment; unsupported schemes and local/IP examples are rejected. It makes no network request or claim about the site's authority.
- `displayContentHash` only accepts an existing 64-hex-character value. It does not compute or verify integrity.
- Source effectiveness (`active`, `repealed`, `unknown`) remains source metadata, not citation-verification status.
- Source verification, integrity verification and overall citation/provenance verification remain `未提供`.
- No provider response, full legal source content, hidden reasoning or prompt is rendered by the trust panel. Unrecognized provider/verification fields are not selected by report parsing.

Result: PASS for the audited presentation contract. URL sanitization specifically applies to `source_url`; this is not arbitrary-sensitive-text redaction of every allowed metadata field or user document.

## D. UI Validation

The unchanged `frontend/tests/p5_4_trust_flow.cjs` ran with synthetic API responses and local CJK fonts.

| Viewport / condition | Result |
| --- | --- |
| 1920×1080, including 125% CSS zoom | PASS, complete test flow |
| 1366×768, including 125% CSS zoom | PASS, complete test flow |
| 390×844, default zoom | Setup, progress, report/filter and trust-detail assertions pass up to the zoom step |
| 390×844, 125% CSS zoom | FAIL: horizontal overflow |

Failure location: `frontend/tests/p5_4_trust_flow.cjs:143`, `screenshot('trust-zoom125')`. The assertion at line 105 checks document width against viewport width.

A disposable diagnostic copy kept the same assertion and recorded:

```text
step: trust-zoom125
innerWidth: 390
document.documentElement.scrollWidth: 400
document.documentElement.style.zoom: 1.25
overflowing containers: app-layout, app-header, app-main, page-container
```

The existing `frontend/src/style.css:32` sets `body { min-width: 320px; }`; 320 × 1.25 = 400, consistent with the observed overflow. The rule also exists in HEAD and was not introduced or modified during this audit. No layout fix or test relaxation was applied because the requested scope permits cleanup/documentation only.

The normal-zoom mobile screenshot was inspected: the evidence/citation panels stack vertically, missing trust states remain visible, and no quote or URL-secret sentinel is shown. Its unsupported TXT preview is an intentional synthetic test state. The test stops at the zoom failure, so subsequent mobile conversation/error/empty/PDF steps are **not certified**. Screenshots were deleted as requested.

Desktop/laptop coverage includes:

`Risk Dashboard → Risk Filter → Finding Detail → Evidence/Citation → existing read-only Conversation Entry`

It also covers neutral missing/ambiguous references, hidden quote/provider/error sentinels, empty/malformed reports, permission/network/upload failures, missing conversations and original PDF paging. No uncaught page errors were reported in the passing complete runs.

Existing P5.2 and P5.3 browser suites also passed at both 1920×1080 and 1366×768.

Result: **BLOCKED**. Desktop success and default-zoom mobile checks do not override the failed existing mobile zoom assertion. Separate authorization for a minimal responsive CSS repair and revalidation is needed before freezing P5.4 as accepted.

## E. Security

- Audited the 10 P5.4 source/test files listed below, their report parser and the existing task/conversation display paths.
- Credential-pattern scanning found no private-key header, long API-key pattern or JWT-shaped credential in those 10 files. Scans did not read `.env` contents.
- Only the existing `.env.example` matched Git-visible environment/credential filename checks; real environment files were not added.
- Production trust components do not use `v-html`, raw response rendering or stack-trace forwarding.
- SSR tests confirm provider/hidden-field sentinels, query/fragment secrets and unverified quotes are absent from rendered output. Tests also cover fake verification metadata, missing/ambiguous citations and neutral status badges.
- Browser assertions confirm the same sentinels stay hidden in the exercised views. Existing error mapping uses fixed public messages instead of backend exception bodies.
- Conversation display uses structured reports for assistant turns; malformed assistant output does not fall back to raw model text. Existing user-authored messages and original documents are not claimed to be automatically redacted.
- All browser APIs were mocked. Authentication fixtures are synthetic. No real contract, login, backend/database workflow, DeepSeek call or Agent Graph execution was used for this audit.

Result: PASS for scoped static/deterministic display checks; not a repository-wide security certification or a guarantee against sensitive text embedded in arbitrary public metadata.

## F. Regression

All required commands were rerun during this audit:

| Check | Command / test | Result |
| --- | --- | --- |
| Frontend types | `npm run type-check` | PASS |
| Frontend build | `npm run build` | PASS; 1727 modules |
| Presentation / trust components | `node --test tests/p5_3_risk_presentation.cjs tests/p5_4_trust_components.cjs` | 13 passed (5 presentation + 8 trust) |
| Backend full suite | `mvn test` | 102 passed, 0 failures/errors/skips |
| AI full suite | `PYTHONDONTWRITEBYTECODE=1 venv/bin/pytest -q -s -p no:cacheprovider` | 597 passed, 47 subtests passed |
| P5.2 existing browser suite | `frontend/tests/p5_2_user_flow.cjs` | Both desktop/laptop viewports PASS |
| P5.3 existing browser suite | `frontend/tests/p5_3_dashboard.cjs` | Both desktop/laptop viewports PASS |
| P5.4 existing browser suite | `frontend/tests/p5_4_trust_flow.cjs` | Desktop/laptop PASS; mobile zoom FAIL |
| Format audit | `git diff --check` | PASS |
| Source integrity | Before/after SHA-256 | All 784 existing files unchanged |

Existing build annotation/large-bundle warnings remain non-blocking. No evaluation threshold, test assertion or source behavior was changed to produce passing results. AI cache suppression does not change test selection. Generated test reports/build outputs were removed only after results were collected.

## G. Runtime Boundary

All entries describe **this cleanup audit**; older uncommitted P4/P5 work is preserved.

| Component | Impact |
| --- | --- |
| Agent Graph | NO CHANGE |
| Planner | NO CHANGE |
| Reasoner | NO CHANGE |
| Verifier | NO CHANGE |
| Prompt | NO CHANGE |
| Retriever | NO CHANGE |
| Citation Builder | NO CHANGE |
| Evidence Pipeline | NO CHANGE |
| Finding Ledger | NO CHANGE |
| Conversation Runtime | NO CHANGE |
| HITL Runtime | NO CHANGE |
| Skill Resolver / Skill Runtime | NO CHANGE |
| Risk logic / verification logic | NO CHANGE |
| API / data structures | NO CHANGE |
| Evaluation / Gold / thresholds | NO CHANGE |

The P5.4 implementation files reviewed are:

```text
frontend/src/types/api.ts
frontend/src/utils/legalReport.ts
frontend/src/components/RiskItemCard.vue
frontend/src/components/EvidenceCitationPanel.vue
frontend/src/components/TrustStatusBadge.vue
frontend/src/utils/trustPresentation.ts
frontend/tests/p5_4_trust_components.cjs
frontend/tests/p5_4_trust_flow.cjs
frontend/tests/p5_3_dashboard.cjs
frontend/tests/p5_2_user_flow.cjs
```

The sole project file added by this cleanup is `docs/reports/P5_4_FINAL_CLEANUP_AUDIT.md`. No existing source/test/report file was changed. The historical P5.4 implementation report is not present; this audit does not fabricate a prior completed acceptance.

The aggregate Git diff contains older AI/runtime/evaluation changes and earlier frontend work. Those must not be attributed to this cleanup. Branch/HEAD remain unchanged, the staging area is empty, and intentional uncommitted work remains. No `git add`, commit, push, new branch or history rewrite was performed.

Final decision: **P5.4 FINAL CLEANUP STATUS: BLOCKED** solely on the outstanding UI acceptance failure. Cleanup, trust-boundary checks and required build/unit regressions passed. Do not automatically enter P5.5.

Validated on finite acceptance scenarios; not production-scale reliability evidence.
