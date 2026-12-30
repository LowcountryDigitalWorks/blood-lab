# Contract-Diff Audit Pack (Synthetic Example)

Sample before/after artifact bundle manifests demonstrating `scripts/diff-artifact-bundles.mjs` (`LDW-45`, `$0` spend, zero secrets).

## Files

- `before-bundle.json` — baseline `ldw.artifact-bundle.v1` bundle (`summary.txt`, `metrics.json`) with valid SHA-256 hashes and `require_redacted: true`.
- `after-bundle-clean.json` — clean update (`changelog.txt` added, `metrics.json` updated, `summary.txt` unchanged; valid hashes, still redacted). Expected exit code: `0`.
- `after-bundle-regression.json` — intentional negative example triggering `SCHEMA_DRIFT`, `REDACTION_POLICY_DOWNGRADE`, `HASH_MISMATCH`, and `REDACTION_REGRESSION` using synthetic `.invalid` / `555` data. Expected exit code: `1`.

## Run Locally

```bash
node scripts/diff-artifact-bundles.mjs \
  examples/contract-diff-audit-pack/before-bundle.json \
  examples/contract-diff-audit-pack/after-bundle-clean.json

node scripts/diff-artifact-bundles.mjs \
  examples/contract-diff-audit-pack/before-bundle.json \
  examples/contract-diff-audit-pack/after-bundle-regression.json
```
