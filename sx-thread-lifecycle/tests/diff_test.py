#!/usr/bin/env python3
"""Differential tests for sx-thread-lifecycle using deterministic synthetic data."""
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

BINARY = ROOT / ("sx_thread_lifecycle.exe" if sys.platform == "win32" else "sx_thread_lifecycle")

STATES = list(ref.STATES)
AT = "2026-08-12T13:00:00.000Z"
DUE = "2026-08-19T13:00:00.000Z"


def thread(state="IN_PROGRESS", version=7, **changes):
    value = {
        "deploymentId": "deployment-a",
        "threadId": "thread-a",
        "queueId": "queue-a",
        "routingCategory": "GENERAL",
        "state": state,
        "createdAt": "2026-08-12T12:00:00.000Z",
        "updatedAt": "2026-08-12T12:00:00.000Z",
        "lastActivityAt": "2026-08-12T12:00:00.000Z",
        "attentionAt": "2026-08-12T12:00:00.000Z",
        "version": version,
    }
    value.update(changes)
    return value


def transition(state="IN_PROGRESS", target="AWAITING_EXTERNAL", version=7, expected=None, due=None, **changes):
    options = {"at": AT}
    if due is not None:
        options["dispositionDueAt"] = due
    return {
        "operation": "transition",
        "thread": thread(state, version, **changes),
        "targetState": target,
        "expectedVersion": version if expected is None else expected,
        "options": options,
    }


def cases():
    result = []

    def add(name, request):
        result.append({"name": name, "request": copy.deepcopy(request)})

    # Source unit tests: tests/unit/thread-lifecycle.test.ts
    for frm in STATES:
        for to in ref.ALLOWED[frm]:
            add(f"src-lifecycle-allows-{frm}-{to}", transition(frm, to, 7, due=DUE if to == "COMPLETED" else None))
    for frm, to in [("NEW", "AWAITING_STAFF"), ("NEW", "DISPOSED"), ("COMPLETED", "IN_PROGRESS"), ("EXPIRED", "COMPLETED")]:
        add(f"src-lifecycle-rejects-{frm}-{to}", transition(frm, to, 3))
    add("src-lifecycle-stale-version", transition("IN_PROGRESS", "AWAITING_EXTERNAL", 4, expected=3))
    for target in STATES:
        add(f"src-lifecycle-disposed-terminal-{target}", transition("DISPOSED", target, 3))

    # Full 7x7 transition matrix, with and without dispositionDueAt.
    for frm in STATES:
        for to in STATES:
            add(f"matrix-{frm}-{to}", transition(frm, to, 2))
            add(f"matrix-due-{frm}-{to}", transition(frm, to, 2, due=DUE))

    # Stale version takes precedence over an invalid transition.
    add("stale-precedes-invalid-transition", transition("DISPOSED", "NEW", 5, expected=4))
    add("stale-precedes-invalid-transition-completed", transition("COMPLETED", "NEW", 5, expected=9))
    add("expected-version-float-equal", transition("NEW", "IN_PROGRESS", 7, expected=7.0))
    add("negative-zero-version", transition("NEW", "IN_PROGRESS", -0.0, expected=0))
    add("fractional-version", transition("NEW", "IN_PROGRESS", 2.5))
    add("large-version", transition("NEW", "IN_PROGRESS", 9007199254740992))
    add("exponent-version", {**transition("NEW", "IN_PROGRESS"), "thread": {**thread("NEW"), "version": 1e2}, "expectedVersion": 100})
    add("overflow-version-infinity", {**transition("NEW", "IN_PROGRESS"), "expectedVersion": 1e309,
                                      "thread": {**thread("NEW"), "version": 1e309}})
    add("overflow-version-stale", {**transition("NEW", "IN_PROGRESS"), "thread": {**thread("NEW"), "version": 1e309}})

    # Completion metadata preserved or replaced.
    add("complete-without-due-keeps-existing-due", transition("IN_PROGRESS", "COMPLETED", 1, dispositionDueAt="2026-08-01T00:00:00.000Z"))
    add("complete-with-due-replaces-existing-due", transition("IN_PROGRESS", "COMPLETED", 1, due=DUE, dispositionDueAt="2026-08-01T00:00:00.000Z"))
    add("expire-completed-keeps-completion-fields", transition("COMPLETED", "EXPIRED", 1, completedAt=AT, dispositionDueAt=DUE))
    add("dispose-completed-keeps-completion-fields", transition("COMPLETED", "DISPOSED", 1, completedAt=AT))
    add("dispose-expired-sets-disposed", transition("EXPIRED", "DISPOSED", 1))
    add("recomplete-overwrites-completed-at", transition("NEW", "COMPLETED", 1, completedAt="2026-01-01T00:00:00.000Z"))
    add("extra-fields-preserved", transition("NEW", "IN_PROGRESS", 1, syntheticNote="keep", extra={"nested": [1, 2.50, None, True]}))
    add("reordered-keys-preserved", {"operation": "transition", "thread": {"version": 3, "state": "NEW", "threadId": "t",
                                    "deploymentId": "d", "queueId": "q", "routingCategory": "R", "createdAt": "c",
                                    "updatedAt": "u", "lastActivityAt": "l"}, "targetState": "EXPIRED",
                                    "expectedVersion": 3, "options": {"at": AT}})
    for i, ident in enumerate(['quote"slash\\', "line\n\r\t\b\f\x01", "unicode-é-😀", ""]):
        add(f"escaped-identifier-{i}", transition("NEW", "IN_PROGRESS", 1, threadId=ident))
    r = transition("NEW", "IN_PROGRESS")
    r["operation"] = "transitionThread"
    add("transition-alias", r)

    # isThreadTransitionAllowed over the full matrix plus aliases.
    for frm in STATES:
        for to in STATES:
            add(f"allowed-{frm}-{to}", {"operation": "allowed", "from": frm, "to": to})
    add("allowed-alias", {"operation": "isThreadTransitionAllowed", "from": "NEW", "to": "EXPIRED"})

    # Reply eligibility: reply-eligibility.test.ts and external-reply-lifecycle.test.ts.
    for op, alias in [("staffReply", "requireStaffReplyAllowed"), ("externalReply", "requireExternalReplyAllowed")]:
        for st in STATES:
            add(f"src-{op}-{st}", {"operation": op, "thread": thread(st)})
            add(f"src-{op}-alias-{st}", {"operation": alias, "thread": thread(st)})

    # Activity: thread-activity.test.ts and external-reply-lifecycle.test.ts.
    add("src-activity-updates-without-lifecycle-change",
        {"operation": "activity", "thread": thread("AWAITING_EXTERNAL", 5, attentionAt="2026-08-12T12:30:00.000Z"),
         "expectedVersion": 5, "at": "2026-08-12T14:00:00.000Z"})
    add("src-activity-stale", {"operation": "activity", "thread": thread(version=6), "expectedVersion": 5, "at": AT})
    add("src-external-activity-sets-attention",
        {"operation": "externalActivity",
         "thread": thread("AWAITING_EXTERNAL", 7, updatedAt="2026-08-13T01:00:00.000Z",
                          lastActivityAt="2026-08-13T01:00:00.000Z", attentionAt="2026-08-13T00:50:00.000Z"),
         "expectedVersion": 7, "at": "2026-08-13T01:05:00.000Z"})
    add("src-external-activity-stale",
        {"operation": "externalActivity", "thread": thread("AWAITING_EXTERNAL", 7), "expectedVersion": 6, "at": AT})
    for op, alias in [("activity", "recordThreadActivity"), ("externalActivity", "recordExternalThreadActivity")]:
        for st in STATES:
            # Domain activity recording does not check lifecycle state.
            add(f"{op}-{st}", {"operation": op, "thread": thread(st, 4), "expectedVersion": 4, "at": AT})
        add(f"{op}-alias", {"operation": alias, "thread": thread(), "expectedVersion": 7, "at": AT})
        add(f"{op}-adds-attention-when-absent", {"operation": op, "thread": {k: v for k, v in thread().items() if k != "attentionAt"},
                                                "expectedVersion": 7, "at": AT})

    # Input validation.
    for i, value in enumerate([None, [], "text", 1, True]):
        add(f"invalid-root-{i}", value)
    add("unknown-operation", {"operation": "delete", "thread": thread()})
    add("nonstring-operation", {"operation": [], "thread": thread()})
    add("missing-operation", {"thread": thread()})

    base = transition("IN_PROGRESS", "COMPLETED", 7, due=DUE)
    paths = [["thread"], ["targetState"], ["expectedVersion"], ["options"]]
    paths += [["thread", k] for k in list(ref.REQUIRED_STRINGS) + ["state", "version"] + list(ref.OPTIONAL_STRINGS)]
    paths += [["options", "at"], ["options", "dispositionDueAt"]]
    full = copy.deepcopy(base)
    full["thread"].update({"completedAt": AT, "disposedAt": AT})
    for path in paths:
        label = ".".join(path)
        for bad_value in (None, 5 if path[-1] not in ("version", "expectedVersion") else "7"):
            r = copy.deepcopy(full)
            cur = r
            for key in path[:-1]:
                cur = cur[key]
            cur[path[-1]] = bad_value
            add(f"bad-{label}-{json.dumps(bad_value)}", r)
        if path[-1] not in ref.OPTIONAL_STRINGS:
            r = copy.deepcopy(full)
            cur = r
            for key in path[:-1]:
                cur = cur[key]
            del cur[path[-1]]
            add(f"missing-{label}", r)
    add("unknown-thread-state", transition("PAUSED", "NEW"))
    add("lowercase-thread-state", transition("new", "IN_PROGRESS"))
    r = transition()
    r["targetState"] = "CLOSED"
    add("unknown-target-state", r)
    add("unknown-from", {"operation": "allowed", "from": "paused", "to": "NEW"})
    add("unknown-to", {"operation": "allowed", "from": "NEW", "to": None})
    add("missing-to", {"operation": "allowed", "from": "NEW"})
    add("boolean-version", {**transition(), "thread": thread(version=True)})
    add("thread-array", {"operation": "staffReply", "thread": []})
    add("reply-missing-thread", {"operation": "externalReply"})
    add("activity-missing-at", {"operation": "activity", "thread": thread(), "expectedVersion": 7})
    add("activity-bad-at", {"operation": "externalActivity", "thread": thread(), "expectedVersion": 7, "at": 1})
    add("optional-null-rejected-even-when-stale", transition("NEW", "IN_PROGRESS", 7, expected=1, completedAt=None))
    return result


def generated():
    rng = random.Random(20261228)
    out = []
    ops = ["transition", "allowed", "staffReply", "externalReply", "activity", "externalActivity"]
    for n in range(300):
        op = ops[n % len(ops)]
        st = rng.choice(STATES)
        version = rng.choice([0, 1, 3, 7, 12, 2.5])
        t = thread(st, version)
        if rng.random() < 0.3:
            t["completedAt"] = "2026-08-10T00:00:00.000Z"
        if rng.random() < 0.3:
            t["dispositionDueAt"] = "2026-08-20T00:00:00.000Z"
        if rng.random() < 0.2:
            t["disposedAt"] = "2026-08-21T00:00:00.000Z"
        if rng.random() < 0.15:
            del t["attentionAt"]
        expected = version if rng.random() < 0.75 else rng.choice([0, 1, 3, 6, 8])
        if op == "transition":
            r = {"operation": op, "thread": t, "targetState": rng.choice(STATES), "expectedVersion": expected,
                 "options": {"at": AT}}
            if rng.random() < 0.5:
                r["options"]["dispositionDueAt"] = DUE
        elif op == "allowed":
            r = {"operation": op, "from": st, "to": rng.choice(STATES)}
        elif op in ("staffReply", "externalReply"):
            r = {"operation": op, "thread": t}
        else:
            r = {"operation": op, "thread": t, "expectedVersion": expected, "at": "2026-08-13T01:05:00.000Z"}
        if rng.random() < 0.05:
            r["thread"] = {**t, "state": "UNKNOWN"} if "thread" in r else t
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
        want = json.loads(ref.render_json(ref.evaluate(ref.parse(data.decode("utf-8")))))
        check(case["name"], ["--json", "-"], data, expected=want)

    valid = json.dumps(transition("IN_PROGRESS", "COMPLETED", 7, due=DUE), ensure_ascii=False).encode("utf-8")
    for filename, code in [("valid-transition.json", 0), ("invalid-transition.json", 1)]:
        check(filename + "-json", ["--json", "fixtures/" + filename], expected_exit=code)
        check(filename + "-human", ["fixtures/" + filename], expected_exit=code)
    check("reversed-arguments", ["fixtures/valid-transition.json", "--json"], expected_exit=0)
    check("human-stdin", [], valid, expected_exit=0)
    denied = transition("DISPOSED", "NEW", 3)
    check("human-denied-stdin", ["-"], json.dumps(denied).encode(), expected_exit=1)
    check("allowed-false-exit-zero", ["--json"], json.dumps({"operation": "allowed", "from": "EXPIRED", "to": "NEW"}).encode(), expected_exit=0)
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

    print(f"differential-test: total={total} passed={total - len(failures)} mismatches={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
