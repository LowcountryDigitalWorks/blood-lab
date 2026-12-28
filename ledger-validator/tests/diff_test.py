#!/usr/bin/env python3
"""Differential test runner: Blood ledger_validator vs. Python reference_validator."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOOD_BIN = ROOT / "ledger_validator"
PY_REF = ROOT / "tests" / "reference_validator.py"

SYNTHETIC_CASES: list[tuple[str, str]] = [
    (
        "schema-2.0-valid",
        json.dumps(
            {
                "schema_version": "2.0",
                "items": [
                    {
                        "id": "v2-alpha",
                        "name": "V2 Alpha",
                        "status": "queued",
                        "url": "https://example.invalid/v2-alpha",
                    }
                ],
            }
        ),
    ),
    (
        "missing-schema-version-valid",
        json.dumps(
            {
                "items": [
                    {
                        "id": "no-sv",
                        "title": "No Schema Version",
                        "status": "done",
                        "bucket": "archive",
                    }
                ]
            }
        ),
    ),
    (
        "bare-array-valid",
        json.dumps(
            [
                {
                    "id": "arr-1",
                    "name": "Array Item 1",
                    "status": "review",
                    "url": "https://example.invalid/arr-1",
                }
            ]
        ),
    ),
    (
        "unsupported-schema-version",
        json.dumps({"schema_version": "9.9", "items": []}),
    ),
    (
        "non-string-schema-version",
        json.dumps({"schema_version": 1, "items": []}),
    ),
    (
        "empty-items-valid",
        json.dumps({"schema_version": "1.0", "items": []}),
    ),
    (
        "non-object-item",
        json.dumps({"schema_version": "1.0", "items": ["not-an-object", 42]}),
    ),
    (
        "missing-items-key",
        json.dumps({"schema_version": "1.0", "records": []}),
    ),
    (
        "items-not-array",
        json.dumps({"schema_version": "1.0", "items": {"id": "x"}}),
    ),
    (
        "whitespace-required-fields",
        json.dumps(
            {
                "schema_version": "1.0",
                "items": [
                    {"id": "   ", "name": " ", "status": "\t", "url": "   "}
                ],
            }
        ),
    ),
    (
        "case-insensitive-dup-url",
        json.dumps(
            {
                "schema_version": "1.0",
                "items": [
                    {
                        "id": "u1",
                        "name": "One",
                        "status": "queued",
                        "url": "https://Example.Invalid/Path",
                    },
                    {
                        "id": "u2",
                        "name": "Two",
                        "status": "queued",
                        "url": "  https://example.invalid/path  ",
                    },
                ],
            }
        ),
    ),
    (
        "malformed-json",
        '{"schema_version": "1.0", "items": [',
    ),
]


def run_cmd(cmd: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout, proc.stderr


def main() -> int:
    if not BLOOD_BIN.exists():
        print(f"ERROR: Blood binary not found at {BLOOD_BIN}. Run 'blood build' first.", file=sys.stderr)
        return 2

    cases: list[tuple[str, Path]] = [
        ("fixture:valid-ledger.json", ROOT / "fixtures" / "valid-ledger.json"),
        ("fixture:invalid-ledger.json", ROOT / "fixtures" / "invalid-ledger.json"),
    ]

    mismatches = 0
    passed = 0

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for name, content in SYNTHETIC_CASES:
            p = tmp / f"{name}.json"
            p.write_text(content, encoding="utf-8")
            cases.append((f"synthetic:{name}", p))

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
