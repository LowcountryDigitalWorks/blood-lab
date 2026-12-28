# bloodpdf-demo

Non-production deterministic HTML-to-PDF prototype for Lowcountry Digital Works lab work.

## Accessibility

**HTML remains the WCAG AA accessible deliverable.** `bloodpdf` does not emit PDF/UA accessibility tags, so PDF output is a deterministic lab artifact and is not a substitute for the HTML report.

## Evidence pack contract

`fixtures/evidence-pack-synthetic.json` is a 100% synthetic `site-003` pack that conforms to LDW `ldw.client-report-evidence.v1`:

- `schema_version`: `ldw.client-report-evidence.v1`
- `report_type`: `recurring-service`
- `reporting_contract.profile_id`: `recurring-service-v1`
- closed objects (`additionalProperties: false`); unknown fields such as `client_display_name` are rejected
- `source_coverage` uses `source_id`, `expected`, `state`, `observed_at`, window dates, `coverage_note`, and `evidence_refs`
- `evidence_refs` uses `ref_id`, `ref`, `role`, `classification`, and `client_ref`

The vendored schema lives at `schema/ldw.client-report-evidence.v1.json`. `validate-evidence-pack.mjs` checks the synthetic fixture and asserts that `fixtures/evidence-pack-legacy-invalid.json` is rejected.

## Render

```sh
npm ci
node validate-evidence-pack.mjs
node render-evidence-pack.mjs
node verify-determinism.mjs
node shadow-compare.mjs
```

Rendering uses `bloodpdf@1.1.0` and the bundled DejaVu Sans fonts in `fonts/`.

## Shadow comparison baseline

`fixtures/evidence-pack-baseline.json` stores the checked-in deterministic SHA-256, page count, and warnings for the synthetic evidence-pack PDF. `shadow-compare.mjs` renders the pack 3 times, records those values, and reports any drift.

CI runs this comparison in a `continue-on-error` job so baseline diffs are visible without blocking required checks yet.
