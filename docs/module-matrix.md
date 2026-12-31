# Blood Lab Module Matrix

**Scope:** Non-production experimental lab (`LowcountryDigitalWorks/blood-lab`, `main` at `543e11db17ee0d3be8dd291047c5554d675499ed`).  
**Toolchain:** Blood `v0.0.25` (pre-1.0, shadow differential only).  
**Cost & Data:** `$0` incremental spend; synthetic fixtures only.  
**Active boundary:** Do not touch `secure-exchange` `src/domain/queue.ts` or any active Grokbot branch/PR.

| Module | PR | Runtime / Size (`main.blood`) | Pinned Upstream Source | Reported Verification Counts | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `receipt-redactor` | [#1](https://github.com/LowcountryDigitalWorks/blood-lab/pull/1) | Blood `v0.0.25` (`23,531` B) | Synthetic fixtures | 6/6 Blood tests; 26 pos / 0 neg | Merged |
| `ledger-validator` | [#1](https://github.com/LowcountryDigitalWorks/blood-lab/pull/1) | Blood `v0.0.25` (`9,273` B) | Synthetic fixtures | 3/3 Blood tests; 14/14 diff | Merged |
| `bloodpdf-demo` | [#1](https://github.com/LowcountryDigitalWorks/blood-lab/pull/1), [#3](https://github.com/LowcountryDigitalWorks/blood-lab/pull/3) | Node + `bloodpdf@1.1.0` (CI continue-on-error) | `ldw.client-report-evidence.v1` | Determinism + schema validator; HTML remains WCAG AA primary (`bloodpdf` lacks PDF/UA) | Merged |
| `schema-validator` | [#2](https://github.com/LowcountryDigitalWorks/blood-lab/pull/2) | Blood `v0.0.25` (`40,606` B) | `modernization-stack-lab` (6 JSON Schema 2020-12 contracts + envelope) | 6/6 Blood tests; 23/23 diff | Merged |
| `dc-export-validator` | [#4](https://github.com/LowcountryDigitalWorks/blood-lab/pull/4) | Blood `v0.0.25` (`49,128` B) | `document-control` `src/application/export.ts` at `d5173286e24aca55b8fcab631e82eadf08d22c40` | 6/6 Blood tests; 133/133 diff; 17,496/17,496 TS oracle | Merged |
| `sx-attachment-metadata` | [#5](https://github.com/LowcountryDigitalWorks/blood-lab/pull/5) | Blood `v0.0.25` (`59,341` B) | `secure-exchange` `src/domain/attachment.ts` at `1fe74deeb4c346872070e2a4c75ec4e824d191fc` | 7/7 Blood tests; 383/383 diff; 364/364 TS oracle | Merged |
| `sx-evidence-verifier` | [#6](https://github.com/LowcountryDigitalWorks/blood-lab/pull/6) | Blood `v0.0.25` (`16,551` B) | `secure-exchange` `src/domain/policy.ts` + `in-memory-workflow-store.ts` | 4/4 Blood tests; 380/380 diff; 289/289 TS oracle | Merged |
| `sx-thread-lifecycle` | [#7](https://github.com/LowcountryDigitalWorks/blood-lab/pull/7) | Blood `v0.0.25` (`24,600` B) | `secure-exchange` `src/domain/thread.ts` at `a0650ec49ee43ac2ef249293908507208956942c` | 6/6 Blood tests; 638/638 diff; 528/528 TS oracle | Merged |

## Totals (from merged PRs #1–#7)

- **Modules:** 8 (`7` Blood `v0.0.25` modules, `1` Node/evidence-pack demo)
- **Blood unit tests:** 38
- **Differential checks:** 1,571
- **TypeScript oracle checks:** 18,677

## Running the inventory verifier

```bash
node scripts/verify-lab-inventory.mjs
node scripts/verify-lab-inventory.mjs --json
```

The verifier is pure Node (`fs` + `path`, zero dependencies) and exits non-zero if any expected module directory or required entrypoint file is missing. Exact on-disk fixture/test file counts are computed dynamically at runtime by walking `<module>/fixtures` and `<module>/tests`.
