# blood-lab

Experimental [Blood](https://github.com/anomalyco/blood) v0.0.25 prototypes from Lowcountry Digital Works LLC.

**Non-production.** Blood is early pre-alpha. These packages are lab experiments only (MIT). They are not production services, and they are not a substitute for the Python, TypeScript, or Rust used for production work.

## Packages

### ledger-validator (v0.2)

Validates a JSON ledger document. The root may be an array of items, or an object with an `items` array and an optional `schema_version` (`"1.0"` or `"2.0"`).

Each item must have:

- `id`
- `name` or `title`
- `status`
- `url` or `bucket`

Features:

- `--json` deterministic JSON output (`valid`, `schema_version`, `item_count`, `error_count`, `errors`).
- `schema_version` validation (accepts omitted, `"1.0"`, or `"2.0"`; rejects unsupported or non-string versions).
- Duplicate `id` and case-insensitive duplicate `url`/`bucket` reporting.
- Differential test suite (`ledger-validator/tests/diff_test.py`) comparing the compiled Blood binary against `ledger-validator/tests/reference_validator.py` across 14 synthetic fixtures (asserting `0` mismatches on exit code and JSON output).
- Exit code `0` means valid, `1` means invalid, and `2` means the input could not be read or parsed.

### receipt-redactor (v0.2)

Scrubs common secret and PII patterns from receipt text while leaving public addresses, versions, dates, harmless IDs, and ordinary text unchanged.

Covered patterns (including parity with `LowcountryDigitalWorks/.github/workflow-templates/secret-pattern-check.yml`):

- PEM private key headers/blocks (`BEGIN (RSA|OPENSSH|EC|...) PRIVATE KEY`)
- Bearer tokens (`Bearer <token>`)
- AWS access key IDs (`AKIA[0-9A-Z]{16}`)
- Slack tokens (`xoxb-`, `xoxp-`, `xoxa-`, `xoxr-`, `xoxs-`, `xapp-`)
- JWTs (`eyJ...\.eyJ...\....`)
- Known prefixes (`github_pat_`, `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`, `sk_live_`, `sk_test_`, `sk-`, `tskey-`)
- Long secret assignment values (`32+` chars for `api_key`, `secret`, `token`, `password`, `auth`, etc.)
- Email addresses
- US and international phone numbers
- Private, loopback, link-local, and CGNAT IPv4 addresses
- Private, link-local, and loopback IPv6 addresses (`fc00::/7`, `fd00::/8`, `fe80::/10`, `::1`)

Synthetic fixtures:

- `receipt-redactor/fixtures/receipt-synthetic.txt` (positive fixture; all values fake)
- `receipt-redactor/fixtures/negative-corpus.txt` (benign corpus; asserts `0` false-positive redactions)

### schema-validator (v0.1 — Phase 2 shadow differential port)

Non-production shadow differential port of [LowcountryDigitalWorks/modernization-stack-lab](https://github.com/LowcountryDigitalWorks/modernization-stack-lab)'s JSON Schema 2020-12 synthetic contracts and `src/validate.ts` timestamp checks.

Covered contracts (all 6 domains + common envelope):

- `urn:ldw:lab:common:v1` (18 shared envelope fields, `additionalProperties: false`, `ldw_`/`replay_` 64-hex IDs, `synthetic://`/`fixture://` URI refs, `execute=false`, `human_review_required=true`, `data_classification="SYNTHETIC"`)
- `urn:ldw:lab:discovery:v1` (`google-forms`, `tally`, `dashform`)
- `urn:ldw:lab:ingest:v1` (`oss-ingest`)
- `urn:ldw:lab:evidence:v1` (`sellseo-reference`, `wqt`, `gas`)
- `urn:ldw:lab:watch:v1` (`follow-it`)
- `urn:ldw:lab:docs:v1` (`plutusdoc`, `suitedash`)
- `urn:ldw:lab:maps:v1` (`atlas`)
- Calendar-valid UTC ISO-8601 timestamps (`YYYY-MM-DDTHH:MM:SSZ`) and coherence checks (`observed_at >= created_at`, `freshness.as_of == observed_at`).

Features:

- `--json` deterministic JSON output (`valid`, `schema`, `error_count`, `errors`) and human-readable default output.
- Differential test suite (`schema-validator/tests/diff_test.py`) comparing the compiled Blood binary against `schema-validator/tests/reference_validator.py` across 23 synthetic fixtures (valid, invalid, edge-case, and malformed; asserts `0` mismatches on exit code and byte-identical JSON output).
- Exit code `0` means valid, `1` means invalid (schema violations), and `2` means unreadable or malformed JSON.

### dc-export-validator (v0.1 — Phase 2b shadow differential port)

Non-production shadow differential port of the deterministic portable-export validation rules in [LowcountryDigitalWorks/document-control](https://github.com/LowcountryDigitalWorks/document-control) `src/application/export.ts` (`parseExport`, `validatePortableExport`, `assertCanonicalHash`) at commit `d5173286e24aca55b8fcab631e82eadf08d22c40`, following `docs/contracts/export-v1.md`.

Covered rules:

- format/version discriminator (`ldw.document-control.export`, version `1`) and required top-level records/collections (including the optional additive `workflowDefinitionLifecycles` and `workspaceWorkflowAssignments`);
- required non-empty tenant `id`/`name`/`slug` and `exportedAt`;
- duplicate `id` checks (`identitySubjects`, `workspaces`, `documents`, `documentVersions`, `templates`, `workflowInstances`, `roleDefinitions`) and duplicate lifecycle versions;
- tenant boundary isolation for tenant configuration, workspaces, memberships, roles, bindings, templates, documents, versions, workflows, reviews, approvals, and audit events;
- referential integrity for subjects, workspaces, documents, document versions, templates, workflow definitions, and workflow instances; role scope and binding rules;
- approved-template provenance (exact template ID/version/hash);
- canonical hash format `^sha256:[a-f0-9]{64}$` on template versions, document versions, and approvals;
- document-version `changeSummary` (3–500 UTF-16 units after trim, no control characters);
- workflow definition structure, lifecycle completeness, workspace assignment integrity (missing/retired versions, one default per workspace), and instance state binding;
- exact approval binding (document, version ID, `sha256:` content hash, workflow instance, workflow definition ID/version).

The TypeScript validator throws on the first violation, so the port reports at most one error, using the TypeScript message text.

Features:

- `--json` deterministic JSON output (`valid`, `format`, `error_count`, `errors`) and human-readable default output; reads a file or stdin.
- 57 committed fixtures under `dc-export-validator/fixtures/` (6 valid, 49 invalid, 2 malformed), all derived from the synthetic `Harbor Works Demo` export (`*.example.invalid` identities only).
- Differential test suite (`dc-export-validator/tests/diff_test.py`) comparing the compiled Blood binary against `dc-export-validator/tests/reference_validator.py` across 133 cases (57 committed fixtures + generated edge/malformed/missing-file/stdin cases + the 10 cases of `tests/unit/export-roundtrip.test.ts`), asserting `0` mismatches on exit code and byte-identical JSON output.
- Exit code `0` means valid, `1` means invalid, and `2` means unreadable input, malformed JSON, or a usage error.

### sx-attachment-metadata (v0.1 — Phase 2c shadow differential port)

Non-production shadow differential port of the deterministic attachment rules in [LowcountryDigitalWorks/secure-exchange](https://github.com/LowcountryDigitalWorks/secure-exchange) `src/domain/attachment.ts` (`validateAttachmentFilePolicy`, `normalizeDeclaredAttachmentMetadata`, `safeFilename`, `extensionFromFilename`, `validateAttachment`, `applyAttachmentScanResult`, `requireAttachmentRetrievable`) at commit `1fe74deeb4c346872070e2a4c75ec4e824d191fc`.

Covered rules:

- attachment file policy: non-empty `policyRef`/`deploymentId`, positive safe-integer size and per-message limits (`maxAttachmentsPerMessage <= 20`), non-empty bounded (max 32) unique allow-lists, lowercase normalized media types (`type/subtype`, max 128) and extensions (max 16);
- declared metadata: display filename length 1–255 UTF-16 units with no C0/DEL control characters (CRLF injection is rejected, not stripped), positive safe-integer `sizeBytes` within `maxAttachmentSizeBytes`, permitted media category, trimmed/lowercased permitted media type, and permitted extension derived from the safe filename;
- path-safe download filename: keeps only the last `/` or `\` segment (strips traversal), replaces every character outside `A-Za-z0-9._ -` with `_`, strips leading/trailing dots and spaces, collapses runs of spaces, falls back to `attachment`, and truncates to 120 characters;
- stored attachment metadata checks (identifiers, safe filename shape, size, version, state) and scan-result / retrieval state rules (`applyAttachmentScanResult`, `requireAttachmentRetrievable`).

The TypeScript source throws on the first violation, so the port reports at most one error, using the TypeScript message text (or the V8 `TypeError` text for malformed shapes).

Input is a JSON request envelope with an `operation` member: `normalize` (`policy` + `input`), `policy` (`policy`), `attachment` (`attachment`), `scan` (`attachment`, `scanResultRef`, `outcome`, `at`), or `retrieve` (`attachment`). The full TypeScript function names are accepted as aliases.

Features:

- `--json` deterministic JSON output (`valid`, `operation`, `safe_filename`, `normalized`, `result`, `error_code`, `errors`, `error_count`) and human-readable default output; reads a file or stdin.
- 310 committed synthetic fixtures (including the `POLICY` and attachment records of the source unit tests): the full set is stored in `sx-attachment-metadata/fixtures/corpus.json`, and 27 representative fixtures (all 13 `tests/unit/attachment.test.ts` cases, filename sanitization edges, malformed JSON, and unknown-operation requests) are also kept as individual files under `sx-attachment-metadata/fixtures/`.
- Differential test suite (`sx-attachment-metadata/tests/diff_test.py`) comparing the compiled Blood binary against `sx-attachment-metadata/tests/reference_validator.py` across 383 cases (310 corpus fixtures + generated edge/malformed/missing-file/stdin cases + replays of all 13 cases of `tests/unit/attachment.test.ts`), asserting `0` mismatches on exit code and byte-identical JSON output.
- Exit code `0` means valid, `1` means invalid, and `2` means unreadable input, malformed JSON, or a usage error.
- Known boundary: the Blood JSON parser decodes unpaired surrogate escapes as U+FFFD, whereas JavaScript keeps the lone surrogate; such inputs can differ from the TypeScript source only in the echoed `originalDisplayFilename`.

### sx-evidence-verifier (v0.1 — Phase 3a shadow differential port)

Read-only, non-production shadow differential port of transfer-evidence rules in [LowcountryDigitalWorks/secure-exchange](https://github.com/LowcountryDigitalWorks/secure-exchange) at commit `a0650ec49ee43ac2ef249293908507208956942c`:

- `completion` (alias `evaluateCompletionPolicy`): ports `src/domain/policy.ts` `evaluateCompletionPolicy`. It checks policy deployment scope, waiver rules, attestation deployment/thread, completion policy, outcome, destination category, authorized actors, and supersession/invalidation controls. It returns the first qualifying attestation, preserving input order.
- `control` (alias `validateAttestationControl`): ports the deterministic `validateControl` rules in `src/adapters/in-memory-workflow-store.ts`. A supersession needs a distinct replacement in the same deployment and thread; an invalidation must not name a replacement; an attestation can be controlled only once.
- `history`: a lab-only replay that applies the same control rules to an ordered `controls` array, starting with an empty history.

Input is a JSON object with `operation` and the fields for that operation. `completion` takes `deploymentId`, `threadId`, `policy`, `attestations`, `controls`, and `authorizedAttestationActorRefs` (a JSON array representing the TypeScript `ReadonlySet`). `control` takes `attestations`, existing `controls`, and the proposed `control`. `history` takes `attestations` and `controls`. See `sx-evidence-verifier/fixtures/` for complete synthetic examples.

Unlike the TypeScript functions, which assume already-typed records, this CLI requires every consumed field to have the declared type and validates all of them before evaluation. Additional record fields are ignored. Duplicate JSON keys follow the parser's last-value behavior. Unpaired surrogate escapes are decoded by Blood as U+FFFD.

`--json` returns `valid`, the canonical `operation`, `qualifying_attestation_id`, `error_code`, `errors`, and `error_count`; the default output is human-readable. The CLI reads one file or stdin. Exit code `0` means allowed or valid, `1` means denied or invalid, and `2` means unreadable input, malformed JSON, or a usage error. `sx-evidence-verifier/tests/diff_test.py` compares byte-identical output and exit codes with `tests/reference_validator.py` across fixed synthetic fixtures, seeded generated cases, and CLI edge cases.

This package does not authenticate actors, verify cryptographic signatures, write workflow state, or complete threads. Like the source, it does not reject cyclic supersession chains by itself; every controlled attestation is disqualified during completion evaluation.

### sx-thread-lifecycle (v0.1 — Phase 3b shadow differential port)

Read-only, non-production shadow differential port of the thread lifecycle rules in [LowcountryDigitalWorks/secure-exchange](https://github.com/LowcountryDigitalWorks/secure-exchange) `src/domain/thread.ts` at commit `a0650ec49ee43ac2ef249293908507208956942c`:

- `transition` (alias `transitionThread`): ports `transitionThread`. The expected version is checked first (`STALE_VERSION`), then `ALLOWED_THREAD_TRANSITIONS` (`INVALID_TRANSITION`). On success it returns the next thread: `state`, `updatedAt`, and `version + 1`; completing also sets `completedAt` and, when supplied, `dispositionDueAt`; disposing sets `disposedAt`. Other fields keep their values and key order, and new fields are appended, as with object spread.
- `allowed` (alias `isThreadTransitionAllowed`): ports `isThreadTransitionAllowed` for `from` and `to`. The evaluation succeeds (exit `0`) even when the answer is `false`; the answer is in `allowed`.
- `staffReply` (aliases `requireStaffReplyAllowed`, `isStaffReplyAllowed`) and `externalReply` (aliases `requireExternalReplyAllowed`, `isExternalReplyAllowed`): replies are allowed only in `NEW`, `IN_PROGRESS`, `AWAITING_EXTERNAL`, and `AWAITING_STAFF`; otherwise `REPLY_NOT_ALLOWED`.
- `activity` (alias `recordThreadActivity`) and `externalActivity` (alias `recordExternalThreadActivity`): version-checked updates of `updatedAt`, `lastActivityAt`, and `version`; external activity also sets `attentionAt`. Like the source, neither checks the lifecycle state.

States: `NEW`, `IN_PROGRESS`, `AWAITING_EXTERNAL`, `AWAITING_STAFF`, `COMPLETED`, `EXPIRED`, `DISPOSED`. `DISPOSED` is terminal.

Input is a JSON object with `operation` and the fields for that operation. See `sx-thread-lifecycle/fixtures/` for complete synthetic examples.

Unlike the TypeScript functions, which assume already-typed records, this CLI requires every consumed field to have the declared type (including known lifecycle states) and validates all of them before evaluation. Additional thread fields are ignored by the rules and preserved in the returned thread. Duplicate JSON keys follow the parser's last-value behavior.

`--json` returns `valid`, the canonical `operation`, `allowed`, `thread`, `error_code`, `errors`, and `error_count`; the default output is human-readable. The CLI reads one file or stdin and never writes thread state. Exit code `0` means allowed or valid, `1` means denied or invalid, and `2` means unreadable input, malformed JSON, or a usage error. `sx-thread-lifecycle/tests/diff_test.py` compares byte-identical output and exit codes with `tests/reference_validator.py`.

This package does not authorize actors, apply the application-level rule that completion must go through the completion-policy path (`USE_COMPLETION_SERVICE`), evaluate completion policy (see `sx-evidence-verifier`), or persist workflow state.

### bloodpdf-demo

Deterministic HTML-to-PDF prototype using `bloodpdf@1.1.0` and bundled DejaVu Sans fonts (see `bloodpdf-demo/FONT-NOTICE.md` and `bloodpdf-demo/README.md`):

- `bloodpdf-demo/render.mjs`: renders `ldw-sample.html` to `ldw-sample.pdf`.
- `bloodpdf-demo/validate-evidence-pack.mjs`: validates the synthetic `site-003` pack against the strict `ldw.client-report-evidence.v1` contract (`schema/ldw.client-report-evidence.v1.json`).
- `bloodpdf-demo/render-evidence-pack.mjs`: renders the validated synthetic evidence pack (`fixtures/evidence-pack-synthetic.json`) to HTML and `evidence-pack-synthetic.pdf`.
- `bloodpdf-demo/verify-determinism.mjs`: renders both documents 3 times each and asserts byte-identical SHA-256 hashes across all runs.
- `bloodpdf-demo/shadow-compare.mjs`: repeats 3x `bloodpdf@1.1.0` generation and compares SHA-256, page count, and warnings against `fixtures/evidence-pack-baseline.json`.

**Accessibility:** HTML remains the WCAG AA accessible deliverable. `bloodpdf` does not emit PDF/UA accessibility tags, so the PDF is a deterministic lab artifact rather than the accessible client copy.

## Requirements

- Blood `0.0.25` for `ledger-validator`, `receipt-redactor`, `schema-validator`, `dc-export-validator`, `sx-attachment-metadata`, `sx-evidence-verifier`, and `sx-thread-lifecycle`
- Python 3 for `ledger-validator/tests/diff_test.py`, `schema-validator/tests/diff_test.py`, `dc-export-validator/tests/diff_test.py`, `sx-attachment-metadata/tests/diff_test.py`, `sx-evidence-verifier/tests/diff_test.py`, and `sx-thread-lifecycle/tests/diff_test.py`
- Node.js 20 or newer for `bloodpdf-demo`

## Build and test

```sh
cd ledger-validator
blood check && blood test && blood build
./ledger_validator --json fixtures/valid-ledger.json
python3 tests/diff_test.py

cd ../receipt-redactor
blood check && blood test && blood build
./receipt_redactor fixtures/receipt-synthetic.txt
./receipt_redactor fixtures/negative-corpus.txt

cd ../schema-validator
blood check && blood test && blood build
./schema_validator --json fixtures/valid-discovery.json
python3 tests/diff_test.py

cd ../dc-export-validator
blood check && blood test && blood build
./dc_export_validator --json fixtures/valid-synthetic-export.json
python3 tests/diff_test.py

cd ../sx-attachment-metadata
blood check && blood test && blood build
./sx_attachment_metadata --json fixtures/src01-normalizes-bounded-declared-metadata.json
python3 tests/diff_test.py

cd ../sx-evidence-verifier
blood check && blood test && blood build
./sx_evidence_verifier --json fixtures/valid-completion.json
python3 tests/diff_test.py

cd ../sx-thread-lifecycle
blood check && blood test && blood build
./sx_thread_lifecycle --json fixtures/valid-transition.json
python3 tests/diff_test.py

cd ../bloodpdf-demo
npm ci
node validate-evidence-pack.mjs
node render-evidence-pack.mjs
node verify-determinism.mjs
node shadow-compare.mjs
```

## CI

`.github/workflows/ci.yml` runs on `push` to `main` and on `pull_request`. It installs Blood v0.0.25 (SHA-256 verified), runs `blood check`, `blood test`, and `blood build` for all seven Blood packages, verifies `receipt-redactor` positive and negative fixtures, runs the 14-case `ledger-validator`, 23-case `schema-validator`, 133-case `dc-export-validator`, 383-case `sx-attachment-metadata`, 380-case `sx-evidence-verifier`, and 638-case `sx-thread-lifecycle` differential suites, validates the `ldw.client-report-evidence.v1` fixture, and verifies 3x SHA-256 byte-identical PDF determinism in `bloodpdf-demo`. A separate `continue-on-error` shadow job pins `bloodpdf@1.1.0` plus bundled DejaVu fonts, records 3x PDF SHA-256, page count, and warnings, and reports baseline diffs without blocking required CI.

## Roadmap

- Completed: Phases 1–2b (initial validators, redaction, PDF determinism), Phase 2c (attachment metadata), Phase 3a (transfer-evidence verification), Phase 3b (thread lifecycle transitions).
- Phase 3c remains a separate candidate for read-only queue and routing comparisons. Phase 3d would make the original TypeScript comparisons repeatable.
- The first proposed new utility verifies a synthetic collection window and draft delivery from recorded inputs. Follow it with usage accounting and report validation. Benchmark against the current implementation before selecting a language.
- See the [lab roadmap and ecosystem shortlist](docs/roadmap.md) for proposed acceptance tests, draft dependencies, compiler comparisons and portability experiments.
- Production promotion remains out of scope until Blood matures and passes security audits.

## License

MIT. See [LICENSE](LICENSE). Bundled DejaVu fonts keep their own license, described in `bloodpdf-demo/FONT-NOTICE.md`.
