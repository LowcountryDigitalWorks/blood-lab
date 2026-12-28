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

### bloodpdf-demo

Deterministic HTML-to-PDF prototype using `bloodpdf@1.1.0` and bundled DejaVu Sans fonts (see `bloodpdf-demo/FONT-NOTICE.md` and `bloodpdf-demo/README.md`):

- `bloodpdf-demo/render.mjs`: renders `ldw-sample.html` to `ldw-sample.pdf`.
- `bloodpdf-demo/validate-evidence-pack.mjs`: validates the synthetic `site-003` pack against the strict `ldw.client-report-evidence.v1` contract (`schema/ldw.client-report-evidence.v1.json`).
- `bloodpdf-demo/render-evidence-pack.mjs`: renders the validated synthetic evidence pack (`fixtures/evidence-pack-synthetic.json`) to HTML and `evidence-pack-synthetic.pdf`.
- `bloodpdf-demo/verify-determinism.mjs`: renders both documents 3 times each and asserts byte-identical SHA-256 hashes across all runs.
- `bloodpdf-demo/shadow-compare.mjs`: repeats 3x `bloodpdf@1.1.0` generation and compares SHA-256, page count, and warnings against `fixtures/evidence-pack-baseline.json`.

**Accessibility:** HTML remains the WCAG AA accessible deliverable. `bloodpdf` does not emit PDF/UA accessibility tags, so the PDF is a deterministic lab artifact rather than the accessible client copy.

## Requirements

- Blood `0.0.25` for `ledger-validator`, `receipt-redactor`, `schema-validator`, and `dc-export-validator`
- Python 3 for `ledger-validator/tests/diff_test.py`, `schema-validator/tests/diff_test.py`, and `dc-export-validator/tests/diff_test.py`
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

cd ../bloodpdf-demo
npm ci
node validate-evidence-pack.mjs
node render-evidence-pack.mjs
node verify-determinism.mjs
node shadow-compare.mjs
```

## CI

`.github/workflows/ci.yml` runs on `push` to `main` and on `pull_request`. It installs Blood v0.0.25 (SHA-256 verified), runs `blood check`, `blood test`, and `blood build` for all four Blood packages, verifies `receipt-redactor` positive and negative fixtures, runs the 14-case `ledger-validator`, 23-case `schema-validator`, and 133-case `dc-export-validator` differential suites, validates the `ldw.client-report-evidence.v1` fixture, and verifies 3x SHA-256 byte-identical PDF determinism in `bloodpdf-demo`. A separate `continue-on-error` shadow job pins `bloodpdf@1.1.0` plus bundled DejaVu fonts, records 3x PDF SHA-256, page count, and warnings, and reports baseline diffs without blocking required CI.

## License

MIT. See [LICENSE](LICENSE). Bundled DejaVu fonts keep their own license, described in `bloodpdf-demo/FONT-NOTICE.md`.
