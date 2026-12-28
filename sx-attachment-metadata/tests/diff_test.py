#!/usr/bin/env python3
"""Differential test: Blood sx_attachment_metadata binary vs Python reference_validator.py.

Asserts 0 mismatches on exit code and byte-identical --json output across all
committed synthetic fixtures plus generated edge-case, malformed, missing-file,
and stdin inputs. Also replays the 13 cases of
LowcountryDigitalWorks/secure-exchange tests/unit/attachment.test.ts
(commit 1fe74deeb4c346872070e2a4c75ec4e824d191fc) and checks the expected
accept/reject outcome and error message on both implementations.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOOD_BIN = ROOT / "sx_attachment_metadata"
PY_REF = ROOT / "tests" / "reference_validator.py"
FIXTURES = ROOT / "fixtures"

P = {"policyRef": "attachment-policy-a-v1", "deploymentId": "deployment-a", "maxAttachmentSizeBytes": 1024,
     "maxAttachmentsPerMessage": 3, "allowedMediaCategories": ["DOCUMENT", "TEXT"],
     "allowedMediaTypes": ["application/pdf", "text/plain"], "allowedExtensions": ["pdf", "txt"]}
M = {"originalDisplayFilename": "Record.PDF", "declaredMediaCategory": "DOCUMENT",
     "declaredMediaType": "application/pdf", "sizeBytes": 42}


def run_cmd(cmd: list[str], stdin: str | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, input=stdin)
    return proc.returncode, proc.stdout, proc.stderr


def norm(m: dict | None = None, p: dict | None = None) -> str:
    mm = copy.deepcopy(M)
    mm.update(m or {})
    pp = copy.deepcopy(P)
    pp.update(p or {})
    return json.dumps({"operation": "normalize", "policy": pp, "input": mm})


def build_synthetic_cases() -> list[tuple[str, str]]:
    cases: list[tuple[str, str]] = []
    for i, f in enumerate([
        "a/../../b.pdf", "....pdf", "..\\x.txt", "\\\\?\\C:\\x.pdf", "\u00a0.pdf", "\u3000report.pdf",
        "report.pdf\u0000", "x" * 119 + ".pdf", "x" * 120 + ".pdf", " lead and trail .pdf ", "...a...",
        "a.b.c.d.txt", "file.name.with.dots.PDF", "\u0130.pdf", "\u03a3\u03a3.pdf", "A\u03a3.pdf",
        "\U0001F600" * 60 + ".pdf", "\u007f", "\u001f.pdf", "semi:.pdf", "backtick.pdf", "tilde~.pdf",
    ]):
        cases.append((f"filename-{i:02d}", norm({"originalDisplayFilename": f})))
    for i, s in enumerate(["1e2", "1.0", "-0", "9007199254740991", "1e309", "5e-324", "0.5"]):
        cases.append((f"size-token-{i}", norm().replace('"sizeBytes": 42', f'"sizeBytes": {s}')))
    for i, mt in enumerate(["\u0130/pdf", "TEXT/PLAIN", " application/pdf", "application/pdf\u00a0", "Application/PDF "]):
        cases.append((f"media-type-{i}", norm({"declaredMediaType": mt})))
    cases.append(("policy-media-kelvin", json.dumps({"operation": "policy", "policy": dict(P, allowedMediaTypes=["application/\u212adf"])})))
    cases.append(("policy-ext-dotted-upper", json.dumps({"operation": "policy", "policy": dict(P, allowedExtensions=["\u0130"])})))
    cases.append(("dup-operation-key", '{"operation": "policy", "operation": "normalize", "policy": ' + json.dumps(P) + ', "input": ' + json.dumps(M) + "}"))
    cases.append(("dup-filename-key", norm().replace('"originalDisplayFilename": "Record.PDF"', '"originalDisplayFilename": "a.zip", "originalDisplayFilename": "Record.PDF"')))
    cases.append(("scan-version-missing", json.dumps({"operation": "scan", "attachment": {"state": "QUARANTINED"}, "scanResultRef": "s", "outcome": "CLEAN", "at": "t"})))
    cases.append(("scan-attachment-array", json.dumps({"operation": "scan", "attachment": [], "scanResultRef": "s", "outcome": "CLEAN", "at": "t"})))
    cases.append(("retrieve-state-number", json.dumps({"operation": "retrieve", "attachment": {"state": 1}})))
    cases.append(("attachment-safe-name-number", json.dumps({"operation": "attachment", "attachment": {"safeDownloadFilename": 3}})))
    cases.append(("policy-categories-object", json.dumps({"operation": "policy", "policy": dict(P, allowedMediaCategories={})})))
    cases.append(("policy-types-bool", json.dumps({"operation": "policy", "policy": dict(P, allowedMediaTypes=True)})))
    cases.append(("normalize-input-string", json.dumps({"operation": "normalize", "policy": P, "input": "x.pdf"})))
    cases.append(("normalize-input-array", json.dumps({"operation": "normalize", "policy": P, "input": []})))
    cases.append(("root-bool", "true"))
    cases.append(("root-array-with-operation", '[{"operation": "policy"}]'))
    cases.append(("malformed-trailing-garbage", norm() + " trailing"))
    cases.append(("malformed-empty", ""))
    cases.append(("malformed-truncated", norm()[:30]))
    cases.append(("malformed-nan", '{"operation": NaN}'))
    cases.append(("malformed-bom", "\ufeff" + norm()))
    cases.append(("malformed-single-quotes", "{'operation': 'policy'}"))
    return cases


def compare(label: str, path: Path, stdin: str | None = None) -> bool:
    args = ["--json", "-"] if stdin is not None else ["--json", str(path)]
    b_rc, b_out, _ = run_cmd([str(BLOOD_BIN)] + args, stdin)
    p_rc, p_out, _ = run_cmd([sys.executable, str(PY_REF)] + args, stdin)
    ok = True
    if b_rc != p_rc:
        print(f"MISMATCH [{label}] exit code: blood={b_rc} python={p_rc}", file=sys.stderr)
        ok = False
    elif b_rc in (0, 1):
        if b_out != p_out:
            print(f"MISMATCH [{label}] JSON output differs:", file=sys.stderr)
            print(f"  blood:  {b_out!r}", file=sys.stderr)
            print(f"  python: {p_out!r}", file=sys.stderr)
            ok = False
    return ok


# (fixture, expected exit, expected error substring or None, expected safe filename or None)
SOURCE_CASES = [
    ("src01-normalizes-bounded-declared-metadata.json", 0, None, "Record.PDF"),
    ("src02-rejects-oversized.json", 1, "Attachment size is outside the configured policy.", None),
    ("src03-unsupported-media-type.json", 1, "Declared attachment media type is not permitted.", None),
    ("src04-unsupported-extension.json", 1, "Declared attachment filename extension is not permitted.", None),
    ("src05-path-safe-filename.json", 0, None, "report.pdf"),
    ("src06-control-shaped-filename.json", 1, "Attachment display filename is invalid.", None),
    ("src07-invalid-policy-duplicate-extensions.json", 1, "Extensions must be a non-empty bounded unique list.", None),
    ("src08-clean-scan.json", 0, None, None),
    ("src09-malicious-scan.json", 0, None, None),
    ("src10-indeterminate-scan.json", 0, None, None),
    ("src11-exact-replay-idempotent.json", 0, None, None),
    ("src12-new-scan-from-clean.json", 1, "Attachment is not eligible for a scan-state transition.", None),
    ("src13a-retrieve-clean.json", 0, None, None),
    ("src13b-retrieve-pending_upload.json", 1, "Attachment is not eligible for normal retrieval.", None),
    ("src13b-retrieve-quarantined.json", 1, "Attachment is not eligible for normal retrieval.", None),
    ("src13b-retrieve-rejected.json", 1, "Attachment is not eligible for normal retrieval.", None),
    ("src13b-retrieve-deleted.json", 1, "Attachment is not eligible for normal retrieval.", None),
]


def main() -> int:
    if not BLOOD_BIN.exists():
        print(f"ERROR: Blood binary not found at {BLOOD_BIN}; run 'blood build' first", file=sys.stderr)
        return 2

    total = 0
    passed = 0
    mismatches = 0

    cases: list[tuple[str, Path]] = []

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        # Full committed corpus (310 synthetic request files) stored compactly in fixtures/corpus.json.
        corpus = json.loads((FIXTURES / "corpus.json").read_text(encoding="utf-8"))
        cdir = tmp / "corpus"
        cdir.mkdir()
        corpus_names = set()
        for entry in corpus["cases"]:
            p = cdir / entry["name"]
            p.write_bytes(entry["content"].encode("utf-8"))
            corpus_names.add(entry["name"])
            cases.append((f"fixture:{entry['name']}", p))
        # Representative individual fixtures must be byte-identical to their corpus entries.
        individual = sorted(p for p in FIXTURES.glob("*.json") if p.name != "corpus.json")
        by_name = {e["name"]: e["content"] for e in corpus["cases"]}
        for p in individual:
            if p.name not in corpus_names or p.read_bytes() != by_name[p.name].encode("utf-8"):
                print(f"MISMATCH [individual:{p.name}] not identical to corpus.json entry", file=sys.stderr)
                mismatches += 1
        fixture_count = len(corpus_names)
        synthetic = build_synthetic_cases()
        for name, content in synthetic:
            p = tmp / f"{name}.json"
            p.write_text(content, encoding="utf-8")
            cases.append((f"synthetic:{name}", p))
        cases.append(("synthetic:missing-file", tmp / "does-not-exist.json"))

        for label, path in cases:
            total += 1
            if compare(label, path):
                passed += 1
                rc = run_cmd([str(BLOOD_BIN), "--json", str(path)])[0]
                print(f"PASS [{label}] exit={rc}")
            else:
                mismatches += 1

        total += 1
        if compare("synthetic:stdin-valid", tmp, (FIXTURES / "src01-normalizes-bounded-declared-metadata.json").read_text(encoding="utf-8")):
            passed += 1
            print("PASS [synthetic:stdin-valid]")
        else:
            mismatches += 1

        src_pass = 0
        src_tests_passed: set[int] = set()
        for fixture, want_rc, needle, safe in SOURCE_CASES:
            label = f"source-test:{fixture[:-5]}"
            path = FIXTURES / fixture
            total += 1
            ok = compare(label, path)
            blood_out = ""
            for impl in ([str(BLOOD_BIN)], [sys.executable, str(PY_REF)]):
                rc, out, _ = run_cmd(impl + ["--json", str(path)])
                if impl[0] == str(BLOOD_BIN):
                    blood_out = out
                if rc != want_rc:
                    print(f"MISMATCH [{label}] expected exit {want_rc}, got {rc} from {impl[-1]}", file=sys.stderr)
                    ok = False
                    continue
                rep = json.loads(out)
                if needle is not None and (not rep["errors"] or needle not in rep["errors"][0]):
                    print(f"MISMATCH [{label}] expected error containing {needle!r}, got {rep['errors']!r}", file=sys.stderr)
                    ok = False
                if safe is not None and rep["safe_filename"] != safe:
                    print(f"MISMATCH [{label}] expected safe_filename {safe!r}, got {rep['safe_filename']!r}", file=sys.stderr)
                    ok = False
            if ok and fixture[:5] in ("src08", "src09", "src10"):
                want_state = {"src08": "CLEAN", "src09": "REJECTED", "src10": "QUARANTINED"}[fixture[:5]]
                got = json.loads(blood_out)["result"]
                if got["state"] != want_state or got["version"] != 2:
                    print(f"MISMATCH [{label}] expected state {want_state} version 2, got {got!r}", file=sys.stderr)
                    ok = False
            if ok:
                passed += 1
                src_pass += 1
                src_tests_passed.add(int(fixture[3:5]))
                print(f"PASS [{label}] exit={want_rc}")
            else:
                mismatches += 1

    print(f"fixtures: {fixture_count} (from fixtures/corpus.json; {len(individual)} kept as individual files); generated synthetic cases: {len(synthetic)} + missing-file + stdin")
    print(f"source-attachment-test-cases: total=13 passed={len(src_tests_passed)} (replays={len(SOURCE_CASES)})")
    print(f"differential-test: total={total} passed={passed} mismatches={mismatches}")
    return 0 if mismatches == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
