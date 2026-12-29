#!/usr/bin/env python3
"""Differential tests for sx-evidence-verifier using deterministic synthetic data."""
from __future__ import annotations

import copy
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import reference_validator as ref

BINARY = ROOT / ("sx_evidence_verifier.exe" if sys.platform == "win32" else "sx_evidence_verifier")


def attestation(identifier="attestation-1", **changes):
    value = {
        "attestationId": identifier,
        "deploymentId": "deployment-a",
        "threadId": "thread-a",
        "actorRef": "staff-a",
        "attestedAt": "2026-08-12T12:00:00.000Z",
        "outcome": "TRANSFERRED",
        "destinationCategory": "ARCHIVE",
        "completionPolicyRef": "policy-a",
    }
    value.update(changes)
    return value


def control(action="SUPERSEDE", target="attestation-1", replacement="attestation-2", **changes):
    value = {
        "controlId": "control-1",
        "deploymentId": "deployment-a",
        "threadId": "thread-a",
        "targetAttestationId": target,
        "actorRef": "staff-a",
        "at": "2026-08-12T12:10:00.000Z",
        "action": action,
        "reasonCode": "CORRECTION",
    }
    if action == "SUPERSEDE":
        value["replacementAttestationId"] = replacement
    value.update(changes)
    return value


def base():
    return {
        "operation": "completion",
        "deploymentId": "deployment-a",
        "threadId": "thread-a",
        "policy": {
            "policyRef": "policy-a",
            "deploymentId": "deployment-a",
            "requiresTransferAttestation": True,
            "qualifyingOutcomes": ["TRANSFERRED", "FILED"],
            "allowedDestinationCategories": ["ARCHIVE"],
        },
        "attestations": [attestation()],
        "controls": [],
        "authorizedAttestationActorRefs": ["staff-a"],
    }


def cases():
    result = []

    def add(name, request, expected=...):
        result.append({"name": name, "request": copy.deepcopy(request), "want": expected})

    def change(name, path, value, want=..., delete=False, request=None):
        r = copy.deepcopy(base() if request is None else request)
        cur = r
        for key in path[:-1]:
            cur = cur[key]
        if delete:
            del cur[path[-1]]
        else:
            cur[path[-1]] = copy.deepcopy(value)
        add(name, r, want)

    need = "QUALIFYING_TRANSFER_ATTESTATION_REQUIRED"
    add("valid-completion", base(), None)
    r = base()
    r["operation"] = "evaluateCompletionPolicy"
    add("completion-alias", r, None)
    r = base()
    r["policy"]["requiresTransferAttestation"] = False
    r["policy"]["qualifyingOutcomes"] = []
    r["policy"]["allowedDestinationCategories"] = []
    r["attestations"] = []
    add("transfer-not-required", r, None)
    change("no-attestations", ["attestations"], [], need)
    for field, value in [
        ("outcome", "FAILED"),
        ("threadId", "other-thread"),
        ("deploymentId", "other-deployment"),
        ("completionPolicyRef", "other-policy"),
        ("destinationCategory", "UNAPPROVED"),
        ("actorRef", "unauthorized"),
        ("destinationCategory", "archive"),
    ]:
        change(f"nonqualifying-{field}-{value}", ["attestations", 0, field], value, need)
    change("filed-attestation", ["attestations", 0, "outcome"], "FILED", None)
    change("no-authorized-actors", ["authorizedAttestationActorRefs"], [], need)
    for action in ("SUPERSEDE", "INVALIDATE"):
        change(f"controlled-{action.lower()}", ["controls"], [control(action)], need)
    change("no-destinations", ["policy", "allowedDestinationCategories"], [], "INVALID_POLICY")
    change("no-outcomes", ["policy", "qualifyingOutcomes"], [], "INVALID_POLICY")
    change("foreign-policy", ["policy", "deploymentId"], "other-deployment", "INVALID_POLICY")
    r = base()
    r["policy"]["deploymentId"] = "other-deployment"
    r["policy"]["requiresTransferAttestation"] = False
    add("foreign-policy-precedes-waiver", r, "INVALID_POLICY")
    for field in ("deploymentId", "threadId"):
        change(f"foreign-control-{field}", ["controls"], [control("INVALIDATE", **{field: "other"})], None)
    change("first-qualifying-attestation", ["attestations"],
           [attestation("first"), attestation("second")], None)
    r = base()
    r["attestations"] = [attestation("first"), attestation("second")]
    r["controls"] = [control("SUPERSEDE", "first", "second")]
    add("superseded-first-selects-second", r, None)
    for index, identifier in enumerate(['quote"slash\\', "line\n\r\t\b\f\x01", "unicode-é-😀", ""]):
        change(f"escaped-identifier-{index}", ["attestations", 0, "attestationId"], identifier, None)
    change("explicit-failed-outcome-policy", ["policy", "qualifyingOutcomes"], ["FAILED"], need)
    r = base()
    r["policy"]["qualifyingOutcomes"] = ["FAILED"]
    r["attestations"][0]["outcome"] = "FAILED"
    add("policy-explicitly-accepts-failed", r, None)

    ats = [attestation(), attestation("attestation-2"), attestation("attestation-3"),
           attestation("foreign", deploymentId="other-deployment"),
           attestation("other-thread", threadId="other-thread")]

    def cr(c, existing=None):
        return {"operation": "control", "attestations": copy.deepcopy(ats),
                "controls": copy.deepcopy(existing or []), "control": copy.deepcopy(c)}

    inv = "INVALID_ATTESTATION_CONTROL"
    add("valid-supersede", cr(control()), None)
    add("valid-invalidate", cr(control("INVALIDATE")), None)
    r = cr(control())
    r["operation"] = "validateAttestationControl"
    add("control-alias", r, None)
    for name, c in [
        ("missing-target", control(target="missing")),
        ("foreign-target", control(target="foreign")),
        ("other-thread-target", control(target="other-thread")),
        ("self-replacement", control(replacement="attestation-1")),
        ("missing-replacement", control(replacement="missing")),
        ("foreign-replacement", control(replacement="foreign")),
        ("invalidate-with-replacement", control("INVALIDATE", replacementAttestationId="attestation-2")),
    ]:
        add(name, cr(c), inv)
    c = control()
    del c["replacementAttestationId"]
    add("supersede-without-replacement", cr(c), inv)
    add("duplicate-control", cr(control(), [control("INVALIDATE")]), inv)
    add("prior-foreign-control", cr(control(), [control("INVALIDATE", deploymentId="other")]), None)
    add("prior-other-thread-control", cr(control(), [control("INVALIDATE", threadId="other")]), None)
    add("invalidated-replacement-allowed-by-source",
        cr(control(), [control("INVALIDATE", target="attestation-2")]), None)

    chain = [control("SUPERSEDE", "attestation-1", "attestation-2"),
             control("SUPERSEDE", "attestation-2", "attestation-3"),
             control("INVALIDATE", target="attestation-3")]
    for name, cs, want in [
        ("empty-history", [], None),
        ("valid-history", chain, None),
        ("duplicate-history", chain + [control("INVALIDATE")], inv),
        ("late-invalid-history", [control("INVALIDATE", target="missing")], inv),
        ("cyclic-history-source-parity",
         [control("SUPERSEDE", "attestation-1", "attestation-2"),
          control("SUPERSEDE", "attestation-2", "attestation-1")], None),
    ]:
        add(name, {"operation": "history", "attestations": ats, "controls": cs}, want)

    for i, value in enumerate([None, [], "text", 1, True]):
        add(f"invalid-root-{i}", value, "INVALID_INPUT")
    change("unknown-operation", ["operation"], "delete", "INVALID_INPUT")
    change("nonstring-operation", ["operation"], [], "INVALID_INPUT")
    change("missing-operation", ["operation"], None, "INVALID_INPUT", delete=True)

    # Every consumed completion field is mandatory and strictly typed.
    b = base()
    b["controls"] = [control()]
    paths = []
    for key in b:
        paths.append([key])
    paths += [["policy", k] for k in b["policy"]]
    paths += [["attestations", 0, k] for k in
              ("attestationId", "deploymentId", "threadId", "actorRef", "outcome",
               "destinationCategory", "completionPolicyRef")]
    paths += [["controls", 0, k] for k in
              ("deploymentId", "threadId", "targetAttestationId", "action", "reasonCode",
               "replacementAttestationId")]
    for path in paths:
        label = ".".join(str(p) for p in path)
        change(f"null-{label}", path, None, "INVALID_INPUT", request=b)
        if path != ["controls", 0, "replacementAttestationId"]:
            change(f"missing-{label}", path, None, "INVALID_INPUT", delete=True, request=b)
    for path in (["attestations", 0], ["controls", 0], ["authorizedAttestationActorRefs", 0],
                 ["policy", "qualifyingOutcomes", 0], ["policy", "allowedDestinationCategories", 0]):
        change("bad-element-" + ".".join(map(str, path)), path, 7, "INVALID_INPUT", request=b)
    change("unknown-outcome", ["attestations", 0, "outcome"], "UNKNOWN", "INVALID_INPUT")
    change("unknown-policy-outcome", ["policy", "qualifyingOutcomes"], ["UNKNOWN"], "INVALID_INPUT")
    change("unknown-action", ["controls", 0, "action"], "DELETE", "INVALID_INPUT", request=b)
    change("unknown-reason", ["controls", 0, "reasonCode"], "UNKNOWN", "INVALID_INPUT", request=b)
    change("string-boolean", ["policy", "requiresTransferAttestation"], "false", "INVALID_INPUT")
    change("missing-control", ["control"], None, "INVALID_INPUT", delete=True, request=cr(control()))
    change("invalid-control-shape", ["control", "action"], 1, "INVALID_INPUT", request=cr(control()))
    add("invalid-history", {"operation": "history", "attestations": ats, "controls": [None]}, "INVALID_INPUT")
    r = base()
    r["policy"]["requiresTransferAttestation"] = False
    r["attestations"] = [None]
    add("malformed-input-rejected-even-when-not-required", r, "INVALID_INPUT")
    return result


def generated():
    rng = random.Random(20261228)
    out = []
    for n in range(240):
        r = base()
        ats = []
        for i in range(rng.randrange(0, 6)):
            a = attestation(f"a{i}")
            a["deploymentId"] = rng.choice(["deployment-a"] * 5 + ["deployment-b"])
            a["threadId"] = rng.choice(["thread-a"] * 5 + ["thread-b"])
            a["actorRef"] = rng.choice(["staff-a", "staff-b"])
            a["outcome"] = rng.choice(["TRANSFERRED", "FILED", "FAILED"])
            a["destinationCategory"] = rng.choice(["ARCHIVE", "ARCHIVE", "OTHER"])
            a["completionPolicyRef"] = rng.choice(["policy-a"] * 4 + ["policy-b"])
            ats.append(a)
        cs = []
        for i in range(rng.randrange(0, 4)):
            action = rng.choice(["SUPERSEDE", "INVALIDATE"])
            c = control(action, target=f"a{rng.randrange(0, 5)}", replacement=f"a{rng.randrange(0, 5)}")
            if rng.random() < 0.15:
                c["threadId"] = "thread-b"
            cs.append(c)
        r["attestations"] = ats
        r["controls"] = cs
        r["policy"]["requiresTransferAttestation"] = rng.random() > 0.08
        if n % 3 == 1:
            action = rng.choice(["SUPERSEDE", "INVALIDATE"])
            c = control(action, target=f"a{rng.randrange(0, 5)}", replacement=f"a{rng.randrange(0, 5)}")
            r = {"operation": "control", "attestations": ats, "controls": cs, "control": c}
        elif n % 3 == 2:
            # Half of generated histories are clean forward-only chains.
            if n % 2 == 0:
                cs = []
                for i in range(len(ats)):
                    cs.append(control("INVALIDATE", target=ats[i]["attestationId"],
                                      deploymentId=ats[i]["deploymentId"], threadId=ats[i]["threadId"]))
            r = {"operation": "history", "attestations": ats, "controls": cs}
        out.append({"name": f"generated-{n:03d}", "request": r})
    return out


def execute(command, args, data=None):
    p = subprocess.run(command + args, input=data if data is not None else b"",
                       capture_output=True, timeout=10, cwd=ROOT)
    return p.returncode, p.stdout, p.stderr


def main():
    if not BINARY.is_file():
        print(f"ERROR: Blood binary not found at {BINARY}. Run 'blood build' first.", file=sys.stderr)
        return 2
    commands = [[str(BINARY)], [sys.executable, str(ROOT / "tests" / "reference_validator.py")]]
    failures = []
    total = 0

    def check(label, args, data=None, expected=None, expected_exit=None):
        nonlocal total
        total += 1
        b, p = [execute(cmd, args, data) for cmd in commands]
        ok = b == p
        if expected is not None:
            try:
                ok = ok and json.loads(b[1]) == expected and b[0] == (0 if expected["valid"] else 1)
            except (ValueError, UnicodeDecodeError):
                ok = False
        if expected_exit is not None:
            ok = ok and b[0] == expected_exit
        if not ok:
            failures.append(label)
            print(f"FAIL [{label}]\n blood={b!r}\n python={p!r}\n expected={expected!r}", file=sys.stderr)

    corpus = json.loads((ROOT / "fixtures" / "corpus.json").read_text(encoding="utf-8"))
    for case in corpus["cases"]:
        data = json.dumps(case["request"], ensure_ascii=True).encode("utf-8")
        check(case["name"], ["--json"], data, expected=case["expected"])
    for case in generated():
        data = json.dumps(case["request"], ensure_ascii=False).encode("utf-8")
        check(case["name"], ["--json", "-"], data, expected=ref.evaluate(case["request"]))

    valid = json.dumps(base(), ensure_ascii=False).encode("utf-8")
    for filename, code in [("valid-completion.json", 0), ("invalid-completion.json", 1)]:
        check(filename + "-json", ["--json", "fixtures/" + filename], expected_exit=code)
        check(filename + "-human", ["fixtures/" + filename], expected_exit=code)
    check("reversed-arguments", ["fixtures/valid-completion.json", "--json"], expected_exit=0)
    check("human-stdin", [], valid, expected_exit=0)
    denied = base()
    denied["attestations"] = []
    check("human-denied-stdin", ["-"], json.dumps(denied).encode(), expected_exit=1)
    check("missing-file", ["--json", "fixtures/does-not-exist.json"], expected_exit=2)
    check("directory", ["--json", "fixtures"], expected_exit=2)
    for i, args in enumerate([["--unknown"], ["--json", "--json"], ["a", "b"], ["-", "--bad"]]):
        check(f"usage-{i}", args, valid, expected_exit=2)
    for i, data in enumerate([b"", b"{", b"{} trailing", b"NaN", b"[1,]", b"\xff"]):
        check(f"malformed-{i}", ["--json"], data, expected_exit=2)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "input.json"
        path.write_bytes(valid)
        first = execute(commands[0], ["--json", str(path)])
        check("deterministic-replay", ["--json", str(path)], expected=json.loads(first[1]))
        if path.read_bytes() != valid:
            failures.append("input-modified")

    print(f"differential-test: total={total} passed={total - len([f for f in failures if f != 'input-modified'])} mismatches={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
