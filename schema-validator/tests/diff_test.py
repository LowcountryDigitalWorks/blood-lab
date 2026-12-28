#!/usr/bin/env python3
"""Differential test: Blood schema_validator binary vs Python reference_validator.py.

Asserts 0 mismatches on exit code and byte-identical JSON output across all
committed fixtures plus synthetic edge-case and malformed inputs.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOOD_BIN = ROOT / "schema_validator"
PY_REF = ROOT / "tests" / "reference_validator.py"
FIXTURES = ROOT / "fixtures"


def run_cmd(cmd: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def build_synthetic_cases() -> list[tuple[str, str]]:
    cases: list[tuple[str, str]] = []

    # 1. Leap year valid timestamp (2024-02-29)
    leap_ok = load_fixture("valid-watch.json")
    leap_ok["created_at"] = "2024-02-29T00:00:00Z"
    leap_ok["observed_at"] = "2024-02-29T23:59:59Z"
    leap_ok["freshness"]["as_of"] = "2024-02-29T23:59:59Z"
    cases.append(("leap-year-valid", json.dumps(leap_ok)))

    # 2. Non-leap year Feb 29 invalid
    leap_bad = copy.deepcopy(leap_ok)
    leap_bad["created_at"] = "2025-02-29T00:00:00Z"
    cases.append(("non-leap-feb29-invalid", json.dumps(leap_bad)))

    # 3. Incoherent timestamps (observed_at < created_at and as_of != observed_at)
    incoh = load_fixture("valid-maps.json")
    incoh["created_at"] = "2026-10-05T12:00:00Z"
    incoh["observed_at"] = "2026-10-01T12:00:00Z"
    incoh["freshness"]["as_of"] = "2026-10-02T12:00:00Z"
    cases.append(("incoherent-timestamps", json.dumps(incoh)))

    # 4. Execute authority true & human_review_required false & CUSTOMER classification
    auth_bad = load_fixture("valid-discovery.json")
    auth_bad["execute"] = True
    auth_bad["human_review_required"] = False
    auth_bad["data_classification"] = "CUSTOMER"
    auth_bad["credential"] = "disallowed-extra-field"
    cases.append(("authority-and-extra-field", json.dumps(auth_bad)))

    # 5. Wrong provider for domain
    prov_bad = load_fixture("valid-discovery.json")
    prov_bad["provider"] = "atlas"
    cases.append(("wrong-provider-for-domain", json.dumps(prov_bad)))

    # 6. Bad hex64 ldw_id & idempotency_key (uppercase / wrong length)
    hex_bad = load_fixture("valid-watch.json")
    hex_bad["ldw_id"] = "ldw_" + "A" * 64
    hex_bad["idempotency_key"] = "replay_short"
    cases.append(("bad-hex64-ids", json.dumps(hex_bad)))

    # 7. Confidence bounds (<0, >1, and boolean-as-number)
    conf_bad = load_fixture("valid-ingest.json")
    conf_bad["data"]["confidence"] = True
    conf_bad["data"]["fields"][0]["confidence"] = -0.01
    cases.append(("confidence-bool-and-negative", json.dumps(conf_bad)))

    # 8. String maxLength > 1200 and maxItems > 30
    bounds_bad = load_fixture("valid-maps.json")
    bounds_bad["data"]["revision"] = "x" * 1201
    bounds_bad["data"]["topics"] = [{"id": f"t{i}", "title": f"T{i}"} for i in range(31)]
    cases.append(("string-and-array-bounds", json.dumps(bounds_bad)))

    # 9. Docs recipient label/email pattern violations + bad evidence_timestamp
    docs_bad = load_fixture("valid-docs.json")
    docs_bad["data"]["evidence_timestamp"] = "2026-04-31T10:00:00Z"
    docs_bad["data"]["recipients"] = [{"label": "Real Person", "address": "real@example.com"}]
    docs_bad["data"]["execute"] = True
    cases.append(("docs-patterns-and-date", json.dumps(docs_bad)))

    # 10. Missing required nested fields (provenance, freshness, failure, data)
    missing_nested = load_fixture("valid-evidence.json")
    del missing_nested["provenance"]
    del missing_nested["freshness"]
    del missing_nested["failure"]
    del missing_nested["data"]
    cases.append(("missing-nested-objects", json.dumps(missing_nested)))

    # 11. Unknown domain (prototype pollution check from modernization-stack-lab)
    cases.append(("unknown-domain-toString", json.dumps({"domain": "toString"})))

    # 12. Non-object root (array)
    cases.append(("non-object-root", json.dumps([1, 2, 3])))

    # 13. Trailing garbage malformed JSON
    cases.append(("malformed-trailing-garbage", '{"domain":"watch"} trailing'))

    # 14. Empty input malformed JSON
    cases.append(("malformed-empty", ""))

    return cases


def main() -> int:
    if not BLOOD_BIN.exists():
        print(f"ERROR: Blood binary not found at {BLOOD_BIN}; run 'blood build' first", file=sys.stderr)
        return 2

    cases: list[tuple[str, Path]] = [
        (f"fixture:{p.name}", p)
        for p in sorted(FIXTURES.glob("*.json"))
    ]

    mismatches = 0
    passed = 0

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for name, content in build_synthetic_cases():
            p = tmp / f"{name}.json"
            p.write_text(content, encoding="utf-8")
            cases.append((f"synthetic:{name}", p))

        # Also test missing file (exit code 2)
        cases.append(("synthetic:missing-file", tmp / "does-not-exist.json"))

        for label, path in cases:
            b_rc, b_out, b_err = run_cmd([str(BLOOD_BIN), "--json", str(path)])
            p_rc, p_out, p_err = run_cmd([sys.executable, str(PY_REF), "--json", str(path)])

            case_ok = True
            if b_rc != p_rc:
                print(f"MISMATCH [{label}] exit code: blood={b_rc} python={p_rc}", file=sys.stderr)
                case_ok = False
            elif b_rc in (0, 1):
                try:
                    b_json = json.loads(b_out)
                    p_json = json.loads(p_out)
                except json.JSONDecodeError as exc:
                    print(f"MISMATCH [{label}] invalid JSON output: {exc}", file=sys.stderr)
                    print(f"  blood stdout:  {b_out!r}", file=sys.stderr)
                    print(f"  python stdout: {p_out!r}", file=sys.stderr)
                    case_ok = False
                else:
                    if b_json != p_json or b_out.strip() != p_out.strip():
                        print(f"MISMATCH [{label}] JSON output differs:", file=sys.stderr)
                        print(f"  blood:  {b_out.strip()}", file=sys.stderr)
                        print(f"  python: {p_out.strip()}", file=sys.stderr)
                        case_ok = False

            if case_ok:
                passed += 1
                print(f"PASS [{label}] exit={b_rc}")
            else:
                mismatches += 1

    print(f"differential-test: total={len(cases)} passed={passed} mismatches={mismatches}")
    return 0 if mismatches == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
