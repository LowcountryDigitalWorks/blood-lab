#!/usr/bin/env python3
"""Differential test: Blood dc_export_validator binary vs Python reference_validator.py.

Asserts 0 mismatches on exit code and byte-identical --json output across all
committed synthetic fixtures plus generated edge-case, malformed, and
missing-file inputs. Also replays the 10 cases of
LowcountryDigitalWorks/document-control tests/unit/export-roundtrip.test.ts
(commit d5173286e24aca55b8fcab631e82eadf08d22c40) and checks the expected
accept/reject outcome and first error message on both implementations.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOOD_BIN = ROOT / "dc_export_validator"
PY_REF = ROOT / "tests" / "reference_validator.py"
FIXTURES = ROOT / "fixtures"


def run_cmd(cmd: list[str], stdin: str | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, input=stdin)
    return proc.returncode, proc.stdout, proc.stderr


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def lifecycle_records(src: dict, states: dict | None = None) -> list[dict]:
    out = []
    for d in src["workflowDefinitions"]:
        out.append({
            "tenantId": src["tenant"]["id"],
            "workflowDefinitionId": d["id"],
            "workflowDefinitionVersion": d["version"],
            "lifecycleState": (states or {}).get((d["id"], d["version"]), "active"),
            "changedBySubjectId": src["identitySubjects"][0]["id"],
            "changedAt": src["exportedAt"],
        })
    return out


def assignment(src: dict, **kw) -> dict:
    a = {
        "tenantId": src["tenant"]["id"],
        "workspaceId": src["workspaces"][0]["id"],
        "workflowDefinitionId": src["workflowDefinitions"][0]["id"],
        "workflowDefinitionVersion": src["workflowDefinitions"][0]["version"],
        "isDefault": True,
        "createdBySubjectId": src["identitySubjects"][0]["id"],
        "createdAt": src["exportedAt"],
        "updatedBySubjectId": src["identitySubjects"][0]["id"],
        "updatedAt": src["exportedAt"],
    }
    a.update(kw)
    return a


def source_roundtrip_cases() -> list[tuple[str, str, int, str | None]]:
    """The 10 cases from tests/unit/export-roundtrip.test.ts."""
    src = load_fixture("valid-synthetic-export.json")
    cases: list[tuple[str, str, int, str | None]] = []

    cases.append(("rt01-roundtrip", json.dumps(src, indent=2), 0, None))

    legacy = copy.deepcopy(src)
    legacy.pop("workspaceWorkflowAssignments", None)
    legacy.pop("workflowDefinitionLifecycles", None)
    cases.append(("rt02-legacy-without-workflow-config", json.dumps(legacy), 0, None))

    le = copy.deepcopy(src)
    le["workflowDefinitionLifecycles"] = lifecycle_records(src)
    le["workflowDefinitionLifecycles"][0]["lifecycleState"] = "deprecated"
    cases.append(("rt03-lifecycle-roundtrip", json.dumps(le, indent=2), 0, None))

    t = copy.deepcopy(src)
    t["workspaceWorkflowAssignments"] = [assignment(src, workflowDefinitionId="missing-workflow", workflowDefinitionVersion=1)]
    cases.append(("rt04-assignment-missing-definition", json.dumps(t), 1, "missing workflow definition version"))

    d = src["workflowDefinitions"][0]
    le = copy.deepcopy(src)
    le["workspaceWorkflowAssignments"] = [assignment(src)]
    le["workflowDefinitionLifecycles"] = lifecycle_records(src, {(d["id"], d["version"]): "retired"})
    cases.append(("rt05-assignment-retired", json.dumps(le), 1, "references a retired workflow version"))

    t = copy.deepcopy(src)
    t["workflowDefinitionLifecycles"] = [{
        "tenantId": "tenant-other",
        "workflowDefinitionId": d["id"],
        "workflowDefinitionVersion": d["version"],
        "lifecycleState": "active",
        "changedAt": src["exportedAt"],
    }]
    cases.append(("rt06-lifecycle-cross-tenant", json.dumps(t), 1, "tenant boundary"))

    t = copy.deepcopy(src)
    t["version"] = 2
    cases.append(("rt07-unknown-version", json.dumps(t), 1, "Unsupported"))

    t = copy.deepcopy(src)
    t["workspaces"] = [dict(src["workspaces"][0], tenantId="tenant-other")]
    cases.append(("rt08-cross-tenant-workspace", json.dumps(t), 1, "tenant boundary"))

    t = copy.deepcopy(src)
    t["approvals"] = [dict(src["approvals"][0], contentHash="sha256:" + "f" * 64)]
    cases.append(("rt09-approval-hash-mismatch", json.dumps(t), 1, "exact evidence"))

    t = copy.deepcopy(src)
    del t["reviews"]
    cases.append(("rt10-missing-reviews", json.dumps(t), 1, "reviews must be an array"))
    return cases


def build_synthetic_cases() -> list[tuple[str, str]]:
    src = load_fixture("valid-synthetic-export.json")
    cases: list[tuple[str, str]] = []

    cases.append(("root-array", "[]"))
    cases.append(("root-null", "null"))
    cases.append(("root-string", '"export"'))
    x = copy.deepcopy(src); x["version"] = "1"
    cases.append(("version-as-string", json.dumps(x)))
    cases.append(("version-1-point-0", json.dumps(src).replace('"version": 1', '"version": 1.0', 1)))
    x = copy.deepcopy(src); x["workflowDefinitionLifecycles"] = None
    cases.append(("lifecycles-null", json.dumps(x)))
    x = copy.deepcopy(src); x["workspaceWorkflowAssignments"] = None
    cases.append(("assignments-null", json.dumps(x)))
    x = copy.deepcopy(src); x["tenant"] = None
    cases.append(("tenant-null", json.dumps(x)))
    for coll in ["identitySubjects", "tenantMemberships", "workspaces", "roleDefinitions", "roleBindings",
                 "documents", "documentVersions", "templates", "templateVersions", "workflowDefinitions",
                 "workflowInstances", "reviews", "approvals", "auditEvents"]:
        x = copy.deepcopy(src); x[coll] = [None]
        cases.append((f"null-element-{coll}", json.dumps(x)))
        x = copy.deepcopy(src); x[coll] = [7]
        cases.append((f"number-element-{coll}", json.dumps(x)))
    x = copy.deepcopy(src); x["workflowDefinitionLifecycles"] = [None]
    cases.append(("null-element-lifecycles", json.dumps(x)))
    x = copy.deepcopy(src); x["workspaceWorkflowAssignments"] = [None]
    cases.append(("null-element-assignments", json.dumps(x)))
    x = copy.deepcopy(src); x["roleDefinitions"][0]["tenantId"] = None
    cases.append(("role-tenant-null", json.dumps(x)))
    x = copy.deepcopy(src); x["roleDefinitions"][0]["retiredAt"] = None
    cases.append(("role-retired-at-null", json.dumps(x)))
    x = copy.deepcopy(src); x["documentVersions"][0]["changeSummary"] = None
    cases.append(("change-summary-null", json.dumps(x)))
    x = copy.deepcopy(src); x["documentVersions"][0]["changeSummary"] = 5
    cases.append(("change-summary-number", json.dumps(x)))
    x = copy.deepcopy(src); x["documentVersions"][0]["changeSummary"] = "\U0001F600"
    cases.append(("change-summary-astral-length", json.dumps(x)))
    x = copy.deepcopy(src); x["documentVersions"][0]["changeSummary"] = "\u00a0ok summary\u3000"
    cases.append(("change-summary-nbsp-trim", json.dumps(x)))
    x = copy.deepcopy(src); x["documentVersions"][0]["changeSummary"] = "x" * 501
    cases.append(("change-summary-too-long", json.dumps(x)))
    x = copy.deepcopy(src); del x["workflowDefinitions"][0]["states"]
    cases.append(("states-missing", json.dumps(x)))
    x = copy.deepcopy(src); x["workflowDefinitions"][0]["states"] = None
    cases.append(("states-null", json.dumps(x)))
    x = copy.deepcopy(src); x["workflowDefinitions"][0]["states"] = {}
    cases.append(("states-object", json.dumps(x)))
    x = copy.deepcopy(src); x["workflowDefinitions"][0]["states"] = 3
    cases.append(("states-number", json.dumps(x)))
    x = copy.deepcopy(src); del x["workflowDefinitions"][0]["transitions"]
    cases.append(("transitions-missing", json.dumps(x)))
    x = copy.deepcopy(src); x["workflowDefinitions"][0]["transitions"] = [None]
    cases.append(("transitions-null-element", json.dumps(x)))
    x = copy.deepcopy(src); x["workflowDefinitions"][0]["transitions"] = "ab"
    cases.append(("transitions-string", json.dumps(x)))
    x = copy.deepcopy(src); x["workflowDefinitions"][0]["version"] = "1"
    cases.append(("definition-version-string", json.dumps(x)))
    x = copy.deepcopy(src); x["documents"][0]["sourceTemplateVersion"] = "1"
    cases.append(("source-template-version-string", json.dumps(x)))
    x = copy.deepcopy(src); x["approvals"][0]["workflowDefinitionVersion"] = "1"
    cases.append(("approval-definition-version-string", json.dumps(x)))
    x = copy.deepcopy(src); x["documentVersions"][0]["contentHash"] = None
    cases.append(("document-hash-null", json.dumps(x)))
    x = copy.deepcopy(src); x["identitySubjects"][0]["id"] = 7
    cases.append(("subject-id-number", json.dumps(x)))
    x = copy.deepcopy(src); x["workspaces"][0]["id"] = {"k": 1}; x["workspaces"][0]["tenantId"] = "tenant-other"
    cases.append(("workspace-id-object", json.dumps(x)))
    x = copy.deepcopy(src); x["roleBindings"].append(copy.deepcopy(x["roleBindings"][0]))
    cases.append(("duplicate-role-binding-id-allowed", json.dumps(x)))
    x = copy.deepcopy(src); x["templateVersions"].append(dict(x["templateVersions"][0], id="template-version-dup"))
    cases.append(("duplicate-template-version-key-allowed", json.dumps(x)))
    dup = json.dumps(src).replace('"format": "ldw.document-control.export"', '"format": "bad", "format": "ldw.document-control.export"', 1)
    cases.append(("duplicate-key-last-wins", dup))
    cases.append(("malformed-trailing-garbage", json.dumps(src) + " trailing"))
    cases.append(("malformed-empty", ""))
    cases.append(("malformed-truncated", json.dumps(src)[:40]))
    return cases


def compare(label: str, path: Path, stdin: str | None = None) -> bool:
    args = ["--json", "-"] if stdin is not None else ["--json", str(path)]
    b_rc, b_out, b_err = run_cmd([str(BLOOD_BIN)] + args, stdin)
    p_rc, p_out, p_err = run_cmd([sys.executable, str(PY_REF)] + args, stdin)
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


def main() -> int:
    if not BLOOD_BIN.exists():
        print(f"ERROR: Blood binary not found at {BLOOD_BIN}; run 'blood build' first", file=sys.stderr)
        return 2

    total = 0
    passed = 0
    mismatches = 0

    cases: list[tuple[str, Path]] = [(f"fixture:{p.name}", p) for p in sorted(FIXTURES.glob("*.json"))]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for name, content in build_synthetic_cases():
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

        # stdin parity
        total += 1
        if compare("synthetic:stdin-valid", tmp, (FIXTURES / "valid-synthetic-export.json").read_text(encoding="utf-8")):
            passed += 1
            print("PASS [synthetic:stdin-valid]")
        else:
            mismatches += 1

        rt_pass = 0
        rt_cases = source_roundtrip_cases()
        for label, content, want_rc, needle in rt_cases:
            p = tmp / f"{label}.json"
            p.write_text(content, encoding="utf-8")
            total += 1
            ok = compare(f"source-test:{label}", p)
            for impl in ([str(BLOOD_BIN)], [sys.executable, str(PY_REF)]):
                rc, out, _ = run_cmd(impl + ["--json", str(p)])
                if rc != want_rc:
                    print(f"MISMATCH [source-test:{label}] expected exit {want_rc}, got {rc} from {impl[-1]}", file=sys.stderr)
                    ok = False
                elif needle is not None:
                    errs = json.loads(out)["errors"]
                    if not errs or needle not in errs[0]:
                        print(f"MISMATCH [source-test:{label}] expected error containing {needle!r}, got {errs!r}", file=sys.stderr)
                        ok = False
            if ok:
                passed += 1
                rt_pass += 1
                print(f"PASS [source-test:{label}] exit={want_rc}")
            else:
                mismatches += 1

    print(f"source-roundtrip-cases: total={len(rt_cases)} passed={rt_pass}")
    print(f"differential-test: total={total} passed={passed} mismatches={mismatches}")
    return 0 if mismatches == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
