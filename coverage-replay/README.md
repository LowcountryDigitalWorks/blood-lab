# Coverage replay

Offline synthetic experiment for [roadmap #12](https://github.com/LowcountryDigitalWorks/blood-lab/pull/12). Run `blood check && blood test && blood build && python3 compare.py` here with Blood 0.0.25, Node 24 and Python 3.10+. Without the binary, `python3 compare.py --host-only` reports Blood as skipped. An absent binary fails the full run.

The TypeScript host checks the requested UTC epoch interval against an independent occurrence, paginates each source by cursor (including empty sources), and supplies the separate expected and observed records to the Blood and Python decisions. Use arrival or revision event time in [from, until). The host returns sorted missing, unexpected and conflicting keys. Blood compares bodies for each exact JSON tuple of source, ID and revision. Identical retries are harmless. An unverified save blocks progress. A draft cannot send. The result never writes a checkpoint.

The five digits mean successful execution, full coverage, readable prior body, satisfied delivery contract and checkpoint eligibility. Only 11111 qualifies. Process exit 0 means the verdict was evaluated. Two passes must match the hand-labelled cases. The harness also verifies rejection of an empty suite and an intentionally wrong expected result.

Scope is generated typed fixtures only. The native program consumes trusted normalized input. The host supplies window and pagination decisions to both other implementations. This does not independently verify the collector, provenance, provider receipts, raw JSON validity, local-time scheduling or real-world coverage. Reject untrusted input before normalization. No production data or calls.
