#!/usr/bin/env python3
"""Python reference for the non-production sx-thread-lifecycle lab CLI."""
from __future__ import annotations

import json
import math
import sys

STATES = ("NEW", "IN_PROGRESS", "AWAITING_EXTERNAL", "AWAITING_STAFF", "COMPLETED", "EXPIRED", "DISPOSED")
ALLOWED = {
    "NEW": ("IN_PROGRESS", "COMPLETED", "EXPIRED"),
    "IN_PROGRESS": ("AWAITING_EXTERNAL", "COMPLETED", "EXPIRED"),
    "AWAITING_EXTERNAL": ("AWAITING_STAFF", "COMPLETED", "EXPIRED"),
    "AWAITING_STAFF": ("IN_PROGRESS", "COMPLETED", "EXPIRED"),
    "COMPLETED": ("EXPIRED", "DISPOSED"),
    "EXPIRED": ("DISPOSED",),
    "DISPOSED": (),
}
REPLY_ALLOWED = ("NEW", "IN_PROGRESS", "AWAITING_EXTERNAL", "AWAITING_STAFF")
OPS = {
    "transition": "transition",
    "transitionThread": "transition",
    "allowed": "allowed",
    "isThreadTransitionAllowed": "allowed",
    "staffReply": "staffReply",
    "requireStaffReplyAllowed": "staffReply",
    "isStaffReplyAllowed": "staffReply",
    "externalReply": "externalReply",
    "requireExternalReplyAllowed": "externalReply",
    "isExternalReplyAllowed": "externalReply",
    "activity": "activity",
    "recordThreadActivity": "activity",
    "externalActivity": "externalActivity",
    "recordExternalThreadActivity": "externalActivity",
}
REQUIRED_STRINGS = ("threadId", "deploymentId", "queueId", "routingCategory", "createdAt", "updatedAt", "lastActivityAt")
OPTIONAL_STRINGS = ("attentionAt", "completedAt", "dispositionDueAt", "disposedAt")
STATE_LIST = "a thread lifecycle state (NEW, IN_PROGRESS, AWAITING_EXTERNAL, AWAITING_STAFF, COMPLETED, EXPIRED, or DISPOSED)"


class Invalid(Exception):
    pass


def require(condition, path, expected):
    if not condition:
        raise Invalid(f"{path} must be {expected}")


def obj(n, key, path):
    v = n.get(key)
    require(isinstance(v, dict), path, "an object")
    return v


def string(n, key, path):
    v = n.get(key)
    require(isinstance(v, str), path, "a string")
    return v


def number(n, key, path):
    v = n.get(key)
    require(isinstance(v, float), path, "a number")
    return v


def state(n, key, path):
    s = string(n, key, path)
    require(s in STATES, path, STATE_LIST)
    return s


def thread_of(root):
    t = obj(root, "thread", "thread")
    for k in REQUIRED_STRINGS:
        string(t, k, f"thread.{k}")
    state(t, "state", "thread.state")
    number(t, "version", "thread.version")
    for k in OPTIONAL_STRINGS:
        if k in t:
            string(t, k, f"thread.{k}")
    return t


def report(op, code=None, message=None, allowed=None, thread=None):
    errors = [] if message is None else [message]
    return {
        "valid": code is None,
        "operation": op,
        "allowed": allowed,
        "thread": thread,
        "error_code": code,
        "errors": errors,
        "error_count": len(errors),
    }


def js_number(x):
    """JavaScript String(number) for a finite float (Python repr digits, JS placement)."""
    if x == 0:
        return "0"
    neg = x < 0
    r = repr(abs(x))
    if "e" in r:
        mant, exp = r.split("e")
        exp = int(exp)
    else:
        mant, exp = r, 0
    ip, _, fp = mant.partition(".")
    digits = (ip + fp).lstrip("0")
    n = len(ip.lstrip("0")) - (len(ip) - len(ip.lstrip("0")) if ip.lstrip("0") == "" else 0) + exp
    if ip.lstrip("0") == "":
        frac_lead = len(fp) - len(fp.lstrip("0"))
        n = -frac_lead + exp
    digits = digits.rstrip("0") or "0"
    k = len(digits)
    if k <= n <= 21:
        out = digits + "0" * (n - k)
    elif 0 < n <= 21:
        out = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        out = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        out = digits[0] + ("." + digits[1:] if k > 1 else "")
        out += f"e+{e}" if e >= 0 else f"e-{abs(e)}"
    return ("-" + out) if neg else out


def js_string_of_number(x):
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if math.isnan(x):
        return "NaN"
    return js_number(x)


def stringify(v):
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, float):
        if not math.isfinite(v):
            return "null"
        return js_number(v)
    if isinstance(v, str):
        return escape(v)
    if isinstance(v, list):
        return "[" + ",".join(stringify(e) for e in v) + "]"
    return "{" + ",".join(escape(k) + ":" + stringify(val) for k, val in v.items()) + "}"


def next_thread(t, updates):
    out = dict(t)
    for k, v in updates:
        out[k] = v
    return stringify(out)


def stale(op, t, expected):
    if t["version"] != expected:
        return report(op, "STALE_VERSION",
                      f"Expected thread version {js_string_of_number(expected)}, found {js_string_of_number(t['version'])}.")
    return None


def bumped(t):
    return float(t["version"] + 1.0)


def transition(root):
    t = thread_of(root)
    target = state(root, "targetState", "targetState")
    expected = number(root, "expectedVersion", "expectedVersion")
    options = obj(root, "options", "options")
    at = string(options, "at", "options.at")
    due_present = "dispositionDueAt" in options
    due = string(options, "dispositionDueAt", "options.dispositionDueAt") if due_present else None
    s = stale("transition", t, expected)
    if s is not None:
        return s
    if target not in ALLOWED[t["state"]]:
        return report("transition", "INVALID_TRANSITION", f"Transition {t['state']} -> {target} is not allowed.")
    updates = [("state", target), ("updatedAt", at), ("version", bumped(t))]
    if target == "COMPLETED":
        updates.append(("completedAt", at))
        if due_present:
            updates.append(("dispositionDueAt", due))
    if target == "DISPOSED":
        updates.append(("disposedAt", at))
    return report("transition", thread=next_thread(t, updates))


def allowed(root):
    f = state(root, "from", "from")
    to = state(root, "to", "to")
    return report("allowed", allowed=to in ALLOWED[f])


def reply(root, op, who):
    t = thread_of(root)
    if t["state"] in REPLY_ALLOWED:
        return report(op, allowed=True)
    return report(op, "REPLY_NOT_ALLOWED", f"{who} reply is not allowed while thread is {t['state']}.", allowed=False)


def activity(root, op):
    t = thread_of(root)
    expected = number(root, "expectedVersion", "expectedVersion")
    at = string(root, "at", "at")
    s = stale(op, t, expected)
    if s is not None:
        return s
    updates = [("updatedAt", at), ("lastActivityAt", at)]
    if op == "externalActivity":
        updates.append(("attentionAt", at))
    updates.append(("version", bumped(t)))
    return report(op, thread=next_thread(t, updates))


def evaluate(root):
    if not isinstance(root, dict):
        return report(None, "INVALID_INPUT", "root must be an object")
    raw = root.get("operation")
    op = OPS.get(raw) if isinstance(raw, str) else None
    if op is None:
        return report(None, "INVALID_INPUT",
                      "operation must be one of: transition, allowed, staffReply, externalReply, activity, externalActivity")
    try:
        if op == "transition":
            return transition(root)
        if op == "allowed":
            return allowed(root)
        if op == "staffReply":
            return reply(root, op, "Staff")
        if op == "externalReply":
            return reply(root, op, "External")
        return activity(root, op)
    except Invalid as e:
        return report(op, "INVALID_INPUT", str(e))


def parse(text):
    def reject_constant(value):
        raise ValueError(f"invalid JSON constant: {value}")
    return json.loads(text, parse_constant=reject_constant, parse_int=float, parse_float=float)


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
    allowed_text = "null" if r["allowed"] is None else ("true" if r["allowed"] else "false")
    thread = "null" if r["thread"] is None else r["thread"]
    errors = ",".join(escape(e) for e in r["errors"])
    return (
        '{"valid":' + ("true" if r["valid"] else "false")
        + ',"operation":' + opt(r["operation"])
        + ',"allowed":' + allowed_text
        + ',"thread":' + thread
        + ',"error_code":' + opt(r["error_code"])
        + ',"errors":[' + errors + '],"error_count":' + str(r["error_count"]) + "}\n"
    )


def render_human(r):
    out = f"sx-thread-lifecycle: {r['operation'] if r['operation'] is not None else '<unknown>'}\n"
    if r["allowed"] is not None:
        out += "allowed: true\n" if r["allowed"] else "allowed: false\n"
    if r["thread"] is not None:
        out += f"thread: {r['thread']}\n"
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
            sys.stderr.write("usage: sx-thread-lifecycle [--json] [FILE|-]\n")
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
        sys.stderr.write(f"sx-thread-lifecycle: cannot read {source}\n")
        return 2
    try:
        root = parse(text)
    except ValueError:
        sys.stderr.write(f"sx-thread-lifecycle: invalid JSON in {source}\n")
        return 2
    r = evaluate(root)
    sys.stdout.buffer.write((render_json(r) if json_mode else render_human(r)).encode("utf-8"))
    return 0 if r["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
