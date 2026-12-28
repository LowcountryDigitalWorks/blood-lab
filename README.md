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

### bloodpdf-demo

Deterministic HTML-to-PDF prototype using the `bloodpdf` WebAssembly package and bundled DejaVu Sans fonts (see `bloodpdf-demo/FONT-NOTICE.md`):

- `bloodpdf-demo/render.mjs`: renders `ldw-sample.html` to `ldw-sample.pdf`.
- `bloodpdf-demo/render-evidence-pack.mjs`: renders the synthetic `ldw.client-report-evidence.v1` evidence pack (`fixtures/evidence-pack-synthetic.json`, "Harbor Oaks Synthetic Demo") to `evidence-pack-synthetic.pdf`.
- `bloodpdf-demo/verify-determinism.mjs`: renders both documents 3 times each and asserts byte-identical SHA-256 hashes across all runs.

## Requirements

- Blood `0.0.25` for `ledger-validator`, `receipt-redactor`, and `schema-validator`
- Python 3 for `ledger-validator/tests/diff_test.py` and `schema-validator/tests/diff_test.py`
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

cd ../bloodpdf-demo
npm ci
node render-evidence-pack.mjs
node verify-determinism.mjs
```

## CI

`.github/workflows/ci.yml` runs on `push` to `main` and on `pull_request`. It installs Blood v0.0.25 (SHA-256 verified), runs `blood check`, `blood test`, and `blood build` for all three Blood packages, verifies `receipt-redactor` positive and negative fixtures, runs the 14-case `ledger-validator` and 23-case `schema-validator` differential suites, and verifies 3x SHA-256 byte-identical PDF determinism in `bloodpdf-demo`.

## License

MIT. See [LICENSE](LICENSE). Bundled DejaVu fonts keep their own license, described in `bloodpdf-demo/FONT-NOTICE.md`.
