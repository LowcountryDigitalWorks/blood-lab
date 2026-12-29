#!/usr/bin/env python3
"""Python reference for the non-production sx-evidence-verifier lab CLI."""
from __future__ import annotations

import json
import sys

OUTCOMES = ("TRANSFERRED", "FILED", "FAILED")
OPS = {
    "completion": "completion",
    "evaluateCompletionPolicy": "completion",
    "control": "control",
    "validateAttestationControl": "control",
    "history": "history",
}


class Invalid(Exception):
    pass


def require(condition, path, expected):
    if not condition:
        raise Invalid(f"{path} must be {expected}")


def obj(n, key, path):
    v = n.get(key)
    require(isinstance(v, dict), path, "an object")
    return v


def arr(n, key, path):
    v = n.get(key)
    require(isinstance(v, list), path, "an array")
    return v


def string(n, key, path):
    v = n.get(key)
    require(isinstance(v, str), path, "a string")
    return v


def objects(n, key):
    a = arr(n, key, key)
    for i, e in enumerate(a):
        require(isinstance(e, dict), f"{key}[{i}]", "an object")
        yield i, e


def attestations(root):
    a = arr(root, "attestations", "attestations")
    for i, e in objects(root, "attestations"):
        for k in ("attestationId", "deploymentId", "threadId", "actorRef", "outcome",
                  "destinationCategory", "completionPolicyRef"):
            v = string(e, k, f"attestations[{i}].{k}")
            if k == "outcome":
                require(v in OUTCOMES, f"attestations[{i}].outcome", "TRANSFERRED, FILED, or FAILED")
    return a


def control_shape(e, p):
    for k in ("deploymentId", "threadId", "targetAttestationId", "action", "reasonCode"):
        v = string(e, k, f"{p}.{k}")
        if k == "action":
            require(v in ("SUPERSEDE", "INVALIDATE"), f"{p}.action", "SUPERSEDE or INVALIDATE")
        if k == "reasonCode":
            require(v in ("CORRECTION", "ENTERED_IN_ERROR", "POLICY_MISMATCH"),
                    f"{p}.reasonCode", "CORRECTION, ENTERED_IN_ERROR, or POLICY_MISMATCH")
    if "replacementAttestationId" in e:
        string(e, "replacementAttestationId", f"{p}.replacementAttestationId")


def controls(root):
    a = arr(root, "controls", "controls")
    for i, e in objects(root, "controls"):
        control_shape(e, f"controls[{i}]")
    return a


def strings(n, key, path):
    a = arr(n, key, path)
    for i, e in enumerate(a):
        require(isinstance(e, str), f"{path}[{i}]", "a string")
    return a


def report(op, code=None, message=None, identifier=None):
    errors = [] if message is None else [message]
    return {
        "valid": code is None,
        "operation": op,
        "qualifying_attestation_id": identifier,
        "error_code": code,
        "errors": errors,
        "error_count": len(errors),
    }


def completion(root):
    dep = string(root, "deploymentId", "deploymentId")
    thread = string(root, "threadId", "threadId")
    p = obj(root, "policy", "policy")
    pref = string(p, "policyRef", "policy.policyRef")
    pdep = string(p, "deploymentId", "policy.deploymentId")
    required = p.get("requiresTransferAttestation")
    require(isinstance(required, bool), "policy.requiresTransferAttestation", "a boolean")
    outcomes = strings(p, "qualifyingOutcomes", "policy.qualifyingOutcomes")
    for i, v in enumerate(outcomes):
        require(v in OUTCOMES, f"policy.qualifyingOutcomes[{i}]", "TRANSFERRED, FILED, or FAILED")
    destinations = strings(p, "allowedDestinationCategories", "policy.allowedDestinationCategories")
    ats = attestations(root)
    cs = controls(root)
    actors = strings(root, "authorizedAttestationActorRefs", "authorizedAttestationActorRefs")

    def deny(code):
        return report("completion", code, f"Completion policy rejected the attempt: {code}.")

    if pdep != dep:
        return deny("INVALID_POLICY")
    if not required:
        return report("completion")
    if not outcomes or not destinations:
        return deny("INVALID_POLICY")
    disqualified = {
        c["targetAttestationId"] for c in cs
        if c["deploymentId"] == dep and c["threadId"] == thread
    }
    for a in ats:
        if (a["deploymentId"] == dep and a["threadId"] == thread
                and a["completionPolicyRef"] == pref and a["outcome"] in outcomes
                and a["destinationCategory"] in destinations and a["actorRef"] in actors
                and a["attestationId"] not in disqualified):
            return report("completion", identifier=a["attestationId"])
    return deny("QUALIFYING_TRANSFER_ATTESTATION_REQUIRED")


def control_problem(c, ats, prior):
    def exists(identifier):
        return any(a["deploymentId"] == c["deploymentId"] and a["threadId"] == c["threadId"]
                   and a["attestationId"] == identifier for a in ats)

    target = c["targetAttestationId"]
    if not exists(target):
        return "Attestation control target does not exist in the authoritative scope."
    if any(o["deploymentId"] == c["deploymentId"] and o["threadId"] == c["threadId"]
           and o["targetAttestationId"] == target for o in prior):
        return "Attestation is already superseded or invalidated."
    if c["action"] == "SUPERSEDE":
        if "replacementAttestationId" not in c or c["replacementAttestationId"] == target:
            return "Supersession requires a distinct replacement attestation."
        if not exists(c["replacementAttestationId"]):
            return "Supersession replacement does not exist in the authoritative scope."
    elif "replacementAttestationId" in c:
        return "Invalidation must not specify a replacement attestation."
    return None


def evaluate(root):
    if not isinstance(root, dict):
        return report(None, "INVALID_INPUT", "root must be an object")
    raw = root.get("operation")
    op = OPS.get(raw) if isinstance(raw, str) else None
    if op is None:
        return report(None, "INVALID_INPUT", "operation must be one of: completion, control, history")
    try:
        if op == "completion":
            return completion(root)
        ats = attestations(root)
        cs = controls(root)
        if op == "control":
            c = obj(root, "control", "control")
            control_shape(c, "control")
            problem = control_problem(c, ats, cs)
            if problem is not None:
                return report(op, "INVALID_ATTESTATION_CONTROL", problem)
            return report(op)
        for i, c in enumerate(cs):
            problem = control_problem(c, ats, cs[:i])
            if problem is not None:
                return report(op, "INVALID_ATTESTATION_CONTROL", f"controls[{i}]: {problem}")
        return report(op)
    except Invalid as e:
        return report(op, "INVALID_INPUT", str(e))


def parse(text):
    def reject_constant(value):
        raise ValueError(f"invalid JSON constant: {value}")
    return json.loads(text, parse_constant=reject_constant)


def escape(s):
    short = {'"': '\\"', "\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t"}
    out = ['"']
    for ch in s:
        if ch in short:
            out.append(short[ch])
        elif ord(ch) < 32:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def render_json(r):
    def opt(v):
        return "null" if v is None else escape(v)
    errors = ",".join(escape(e) for e in r["errors"])
    return (
        '{"valid":' + ("true" if r["valid"] else "false")
        + ',"operation":' + opt(r["operation"])
        + ',"qualifying_attestation_id":' + opt(r["qualifying_attestation_id"])
        + ',"error_code":' + opt(r["error_code"])
        + ',"errors":[' + errors + '],"error_count":' + str(r["error_count"]) + "}\n"
    )


def render_human(r):
    out = f"sx-evidence-verifier: {r['operation'] if r['operation'] is not None else '<unknown>'}\n"
    if r["qualifying_attestation_id"] is not None:
        out += f"qualifying_attestation_id: {r['qualifying_attestation_id']}\n"
    if r["error_code"] is not None:
        out += f"error_code: {r['error_code']}\n"
    for e in r["errors"]:
        out += f"  - {e}\n"
    return out + ("result: VALID\n" if r["valid"] else "result: INVALID\n")


def main():
    json_mode = False
    path = None
    for a in sys.argv[1:]:
        if a == "--json" and not json_mode:
            json_mode = True
        elif path is None and (a == "-" or not a.startswith("-")):
            path = a
        else:
            sys.stderr.write("usage: sx-evidence-verifier [--json] [FILE|-]\n")
            return 2
    stdin = path is None or path == "-"
    source = "<stdin>" if stdin else path
    try:
        if stdin:
            data = sys.stdin.buffer.read()
        else:
            with open(path, "rb") as f:
                data = f.read()
        text = data.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        sys.stderr.write(f"sx-evidence-verifier: cannot read {source}\n")
        return 2
    try:
        root = parse(text)
    except ValueError:
        sys.stderr.write(f"sx-evidence-verifier: invalid JSON in {source}\n")
        return 2
    r = evaluate(root)
    sys.stdout.buffer.write((render_json(r) if json_mode else render_human(r)).encode("utf-8"))
    return 0 if r["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
