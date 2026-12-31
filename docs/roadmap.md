# Blood Lab roadmap

Proposed 30 December 2026 · Synthetic inputs only · No new spend · Research only

The most useful next tool is a small offline verifier that can answer “did we cover every expected record?” when a process finishes successfully. Keep the existing queue experiment separate. Compare results with a simple implementation in the product's current language before choosing Blood for any new job.

## Evidence at the starting revision

At [543e11db](https://github.com/LowcountryDigitalWorks/blood-lab/commit/543e11db17ee0d3be8dd291047c5554d675499ed) the repository contains seven Blood packages plus a Node-driven PDF demonstration. [Blood CI](https://github.com/LowcountryDigitalWorks/blood-lab/actions/runs/52430435565) ran the following comparisons against Python references.

| Package | Cases | What to retain |
| --- | ---: | --- |
| Ledger validator | 14 | Schema versions, duplicate IDs and deterministic errors |
| Schema validator | 23 | Closed contracts, calendar dates and coherent timestamps |
| Document export | 133 | First error, tenant and reference consistency |
| Attachment metadata | 383 | UTF-16 lengths, normalization and filename behavior |
| Transfer evidence | 380 | Attestation selection, invalidation and supersession |
| Thread lifecycle | 638 | Version checks, transition order and reply rules |

All 1,571 comparisons matched. The redaction fixtures and repeated PDF renders are separate checks. The optional PDF comparison job can report drift without failing the overall run, so read its result directly.

The merged PRs also report comparisons with the original TypeScript functions in [#4](https://github.com/LowcountryDigitalWorks/blood-lab/pull/4) (17,496), [#5](https://github.com/LowcountryDigitalWorks/blood-lab/pull/5) (364), [#6](https://github.com/LowcountryDigitalWorks/blood-lab/pull/6) (289) and [#7](https://github.com/LowcountryDigitalWorks/blood-lab/pull/7) (528). These 18,677 reported comparisons have a different scope from the recurring CI suites. Never add the counts to claim unique coverage.

### Coordinate with work already proposed

At review time the following were separate open drafts. Recheck their status before selecting work. Do not assume their files exist on main.

- [#8 — module inventory](https://github.com/LowcountryDigitalWorks/blood-lab/pull/8). Use its inventory as a starting point if accepted. A directory count alone cannot verify behavior.
- [#9 — artifact verifier](https://github.com/LowcountryDigitalWorks/blood-lab/pull/9). Reuse the closed manifest and redaction fixtures for integrity checks before interpreting a report.
- [#10 — accessibility checks](https://github.com/LowcountryDigitalWorks/blood-lab/pull/10). Separate checks on supplied metadata from evidence gathered from the rendered document and assistive technology.
- [#11 — contract diff](https://github.com/LowcountryDigitalWorks/blood-lab/pull/11). Compare two independently validated bundles. A clean diff between two incomplete bundles must never prove completeness.

## Priorities and exit tests

### 3c · Keep the existing queue proposal independent

Respect the existing owner's scope. This plan creates no second implementation. For a future read-only port of queue rules, distinguish normalization, configuration validation and exact category membership. Test whitespace, embedded controls, case, duplicate categories after trimming, 64/65 and 80/81 UTF-16 code units, and a supplementary character at the boundary. Preserve first-error order. Membership alone says nothing about authorization to route or mutate a queue.

### 3d · Make the original comparisons repeatable

Build one local runner with a manifest of package, compiler, source revision, reference revision, seed, fixture set and comparison mode. Run the current CLI and independent reference against identical inputs. Save a small machine-readable result with executed, matched, failed, skipped and out-of-domain counts. Emit the smallest synthetic reproducer for a difference.

- Keep well-typed parity separate from malformed input and CLI behavior. Preserve the distinction between process success and an evaluated negative answer, such as the thread validator returning an allowed value of false.
- Include duplicate JSON keys, lone surrogates versus replacement characters, JavaScript trim and UTF-16 length, missing versus null, integer limits, invalid leap days and byte ordering. Record any known difference explicitly. No silent normalization of a mismatch.
- Pin the original product version. When source access is restricted, run that comparison in an authorized environment and publish only sanitized synthetic results. Leave the comparison unverified if unavailable.
- Require the runner to detect an intentionally changed expected result, a missing binary, a skipped required suite and an empty test set. Re-run identical seeds twice. Require identical verdicts, counts and normalized outputs. Exclude elapsed time from deterministic comparisons.

### 4a · Verify collection windows and draft delivery offline

Call the proposed first new Blood module `coverage-replay`. Its input is a synthetic JSON manifest. No network, account, model or clock access. The collector supplies the expected sources and a predeclared UTC interval. An independent fixture supplies expected IDs and revisions. A worker may never certify its own list of expected records.

1. Validate the interval against the supplied schedule occurrence. Include the lower bound and exclude the upper bound. Use arrival time for intake and keep publication time separate. Model changes to earlier records using revision or update watermarks.
2. For each required source, check page continuity, final cursor or lower-bound evidence, readable bodies and provenance. A metadata response alone cannot stand in for a digest body. Where completeness cannot be established, report partial coverage.
3. Compare expected and observed source, record and revision tuples. Deduplicate identical retries, surface conflicting payloads and retain changed revisions. Report missing, unexpected and conflicting IDs in stable order.
4. Report execution, coverage, prior comparison, delivery and checkpoint eligibility separately. Only require delivery for a task whose contract promises it. A draft-only task must never send anything. A claimed write requires a matching destination ID and version on readback.
5. Emit a decision only. The caller owns the checkpoint and performs any permitted state change. Unknown delivery requires reconciliation before a retry.

| Synthetic case | Required outcome |
| --- | --- |
| Complete empty interval with every source exhausted | Verified empty |
| Correct terminal status but a missing in-window record | Coverage failed with the missing ID |
| Last page only, cursor loop or unreadable prior body | Relevant coverage or comparison incomplete |
| Wrong local date, future end, daylight-saving repeat or gap | Reject an inconsistent interval, distinguish offset-qualified occurrences |
| Same ID on adjacent pages and then a new revision | One record per revision, no silent overwrite |
| Saved status claimed with absent readback, timeout or restart | Delivery unconfirmed, no checkpoint |
| A required test was skipped or its result belongs to another revision | No acceptance |

Start with a small TypeScript reference and hand-checked expected results. Compare the same corpus with Blood and Python. Accept a prototype only when all cases, permutations of page order with preserved cursor relationships, and repeat runs agree with the expected decisions. A false clean result blocks advancement. This test evaluates the supplied evidence. It cannot prove an independent source was truthful.

### 4b · Measure where the work goes

Prototype a usage report over synthetic run traces. Keep provider, actual model, model version, attempt, fallback, tool calls, input, cached input, output, cache writes, cost provenance and accepted outcome separate. Never add cached input to total input twice. Count retries in cost even when a result failed.

- Input hit rate is the sum of cached input divided by the sum of input for comparable observations. If input is missing or zero, leave it unknown. Show coverage of the telemetry. Label cached input divided by total tokens as a separate metric.
- Keep observed cash, estimates, subscription allocation and quota remaining distinct. An absent price is unknown. Suppress cost per acceptance when there are no accepted results.
- Replay four variants against identical sources. Compare the original input, a bounded change set, a stable instruction prefix and deterministic filtering before inference. Compare uncached tokens, output, latency, tool calls and verified results. The offline verifier can estimate token differences. Only provider telemetry establishes real cache hits or billed savings.

### 4c · Reuse the existing report and contract work

Compare the existing Node evidence-pack checks with a narrow Blood validation pass. Reuse the existing fixture schema. Test missing source references, cross-scope records, an outdated schema, duplicate IDs, failed redaction and an unchanged report with incomplete coverage. Preserve HTML as the primary accessible format. Retain deterministic PDF checks and separate visual and accessibility review. A metadata checklist or stable PDF hash cannot establish PDF/UA or WCAG conformance.

### 5 · Decide whether a port earns its maintenance

Compare release builds against the actual current TypeScript or Python utility first. Add a Rust comparison only if a maintained implementation exists. Test small, medium and large synthetic sets, for example 10, 1,000 and 100,000 records. Separate startup, parsing, validation and serialization. Record machine, versions, flags, input bytes, corpus seed, cold startup, warm p50/p95 over at least 30 measured repetitions, peak memory, output size and total workflow time. Measure the cost of moving data between processes.

Keep the incumbent unless behavior matches and the alternative materially improves a measured bottleneck, such as at least 25% lower end-to-end p95 or peak memory on the intended workload, or a demonstrated offline portability benefit. A percent gain on an insignificant step is insufficient. Report engineering effort, compatibility and maintenance cost alongside speed. Document a no-port decision when it wins.

- Preserve Blood 0.0.25 as the required baseline. Compare [0.0.28](https://github.com/anomalyco/blood/releases/tag/v0.0.28) separately with pinned artifacts and the same corpus. Do not auto-upgrade. [Upstream](https://github.com/anomalyco/blood) still describes pre-alpha compatibility and ownership-checker limitations.
- Prove the smallest pure validator on native Linux first, then evaluate Windows and WebAssembly independently. For WebAssembly, measure module size, initialization, copy overhead, host imports and memory limits. Test identical semantics without a network dependency.
- A later pilot could run alongside an existing report generator with no writes and no authority over a decision. Disabling the comparison restores the original path. Production use needs a separate security, correctness, maintenance and product review.

## Ecosystem shortlist

Discovery sources include [Built with Blood](https://builtwithblood.com/), [blood.so](https://blood.so/), [HOL](https://hol.org/blood-lang), [Awesome Blood](https://github.com/hashgraph-online/awesome-blood) and [another community index](https://github.com/kishorek/awesome-blood). Their inventories overlap. A directory entry or scanner score is discovery evidence only. The notes below reflect upstream documentation, not executed dependency tests.

Start with the [first-party inventory at 0.0.25](https://github.com/anomalyco/blood/blob/v0.0.25/pkg/README.md). Consider csv, md, time, bsqlite, grammar and otel before adding dependencies. The first-party pdf package reads and manipulates existing documents. The current demo uses a separate HTML renderer.

### Compare against the current baseline first

- [blood-meter](https://github.com/lestercrafton/blood-meter) — compare fixed-point accounting and retry cases with the usage report. Test missing prices and duplicate settlement explicitly.
- [blood-route](https://github.com/lestercrafton/blood-route) — compare which reviewed low-risk classifications can skip an inference call. Measure errors and abstentions.
- [blood-scrub](https://github.com/lestercrafton/blood-scrub) — compare with the existing receipt redactor using synthetic positives and benign near-matches. Require independent review of both missed values and excessive masking.
- [blood-preflight](https://github.com/lestercrafton/blood-preflight) — evaluate migration hints within its documented range ending at 0.0.25. Do not infer support for the newer compiler.
- [blood-traces](https://github.com/AgnostAI/blood-traces) — study aggregation of synthetic OpenTelemetry spans. Keep raw prompts, payloads and customer data out of traces.
- [bloody-agents](https://github.com/hlix-ai/bloody-agents) — compare replay logs, approvals and capability boundaries with a read-only reference workflow.
- [bloodpdf](https://github.com/ilyasakin/bloodpdf) — continue comparing the pinned renderer with the baseline. Review version drift separately from accessibility.

### Compare designs before importing code

- [jsonschema-blood](https://github.com/Hebilicious/jsonschema-blood) — run a supported-keyword matrix against existing contracts before considering replacement. Retain domain checks for dates, references and tenant scope.
- [Notation Durable](https://github.com/notationlabs/durable) — investigate TypeScript/Blood interoperability using one synthetic history, stable step IDs and restart replay. Never run two writers on the same live state.
- [errpath](https://github.com/jagreehal/errpath-blood) — use error-path diagrams to identify missing negative cases in local validation functions.
- [blood-gateway](https://github.com/lestercrafton/blood-gateway) — study the boundary between a host and small Wasm checks. Keep tool execution outside this lab.
- [blood-browser](https://github.com/context-dot-dev/blood-browser) and [Vessel](https://github.com/handotdev/vessel) — consider static fixture comparisons only. Preserve real-browser tests and the established application stack.

### Evaluate in a separate compiler or infrastructure experiment

- [cicatrix](https://github.com/elcoosp/cicatrix) — test dependency-aware invalidation when one record changes. Its memoized computations are distinct from provider prompt caching.
- [dag.blood](https://github.com/calionauta/dag.blood) — study durable task graphs and failure visibility. Use synthetic event replay, with no production scheduler.
- [coag](https://github.com/elcoosp/coag) — study reproducible generated test cases and minimization for our own pure validators.
- [trabecule](https://github.com/elcoosp/trabecule) — compare retrieval of a small synthetic corpus with exact search. Reject stale or out-of-scope matches even when similarity is high.
- [HOL Blood Scanner](https://github.com/hashgraph-online/blood-scanner) — compare source inventory and capability reporting with manual inspection. The five projects from cicatrix through this scanner document 0.0.28 in their reviewed material.
- [blood-instructor](https://github.com/Zul-Qarnain/blood-instructor) — compare structured extraction error reporting using prerecorded examples. Its reviewed version targets 0.0.26.
- [bloodmq](https://github.com/t-tiger/bloodmq) — study queued job semantics only if Redis or Valkey interoperability becomes necessary. The project shows 0.0.26 and brings an additional service dependency.

Before any trial, record the exact repository, revision, license, compiler, direct and transitive dependencies, native code, required permissions, maintenance status and rollback path. Keep an explicit skip reason for incompatible candidates. No package installation, hosted service, external submission, production port or change to shared enforcement is part of this roadmap.
