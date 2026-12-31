"""Synthetic replay comparisons. No I/O beyond the local processes and source files."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def row(revision="1", at=100, body="a"):
    return dict(id="sample", revision=revision, arrived=at, body=body)


def page(cursor="start", next_cursor=None, rows=None, source="inbox"):
    return dict(source=source, cursor=cursor, next=next_cursor,
                rows=[row()] if rows is None else rows)


def wanted(*rows):
    return [dict(r, source="inbox") for r in rows]


def cases():
    window = dict(from_=100, until=200)
    window["from"] = window.pop("from_")
    base = dict(schedule=window, request=window, asOf=200, sources=["inbox"],
                expected=wanted(row()), pages=[page()], execution="success",
                prior="read", mode="draft", delivery="none", target=None, receipt=None)
    out = []

    def case(name, bits="10110", **changes):
        out.append((name, bits, {**base, **changes}))

    good = "11111"
    case("lower", good)
    case("empty", good, expected=[], pages=[page(rows=[])])
    case("upper", good, expected=[], pages=[page(rows=[row(at=200)])])
    case("missing", pages=[page(rows=[])])
    case("unexpected", expected=[])
    case("before", pages=[page(rows=[row(at=99)])])
    case("changed", pages=[page(rows=[row("2")])])
    case("wrong-source", pages=[page(source="other")])
    case("no-sources", sources=[], pages=[], expected=[])
    case("missing-source", sources=["inbox","feed"])
    case("two-sources", good, sources=["inbox","feed"],pages=[page(),page(rows=[],source="feed")])
    case("only-last", pages=[page("later")])
    case("no-last", pages=[page("start","later")])
    case("loop", pages=[page("start","later"),page("later","start")])
    case("orphan", pages=[page(),page("extra")])
    case("duplicate-cursor", pages=[page(),page()])
    case("body-missing", pages=[page(rows=[row(body="")])])
    case("prior-unavailable", "11010",prior="unavailable")
    case("execution-failed","01110",execution="failed")
    case("future",asOf=199)
    case("shift",request={"from":101,"until":201})
    case("repeated-hour",request={"from":3700,"until":3800})
    case("inverted",schedule={"from":200,"until":100})
    case("duplicate-expected", expected=wanted(row(),row()))
    case("conflict", pages=[page(rows=[row(),row(body="b")])])
    case("whitespace-only", pages=[page(rows=[row(body="  ")])])
    case("conflict-reversed", pages=[page(rows=[row(body="b"),row()])])
    case("conflict-then-retry", pages=[page(rows=[row(),row(body="b"),row()])])
    case("retry", good,pages=[page(rows=[row(),row()])])
    pages=[page("start","b"),page("b",None,[row(),row("2")])]
    for i, order in enumerate([pages, pages[::-1]]):
        case(f"order-{i}",good,pages=order,expected=wanted(row(),row("2")))
    case("illegal-draft-send","11100",delivery="confirmed")
    target=["draft","v1"]
    for label,status,receipt,bits in [
            ("saved","confirmed",target,good),("timeout","unknown",None,"11100"),
            ("no-readback","confirmed",None,"11100"),
            ("wrong-id","confirmed",["other","v1"],"11100"),
            ("wrong-version","confirmed",["draft","v2"],"11100")]:
        case(label,bits,mode="save",delivery=status,target=target,receipt=receipt)
    return out


def independent(n):
    expected = {(r["key"], r["body"]) for r in n["expected"]}
    observed = {(r["key"], r["body"]) for r in n["observed"]}
    covered = (n["window"] == "valid" and n["pages"] == "complete"
               and len({k for k, _ in expected}) == len(n["expected"]) and expected == observed)
    draft = n["mode"] == "draft" and n["delivery"] == "none" and not (n["target"] or n["receipt"])
    saved = (n["mode"] == "save" and n["delivery"] == "confirmed"
             and bool(n["target"]) and n["target"] == n["receipt"])
    bits = [n["execution"] == "success", covered, n["prior"] == "read", draft or saved]
    return "".join(str(int(x)) for x in bits + [all(bits)])


def run(command, data):
    return subprocess.run(command, text=True, input=json.dumps(data), capture_output=True,
                          check=True, timeout=10).stdout.strip()


def suite(rows, host_only):
    if not rows:
        raise ValueError("empty suite")
    outputs = json.loads(run(["node","reference.ts"], [m for _,_,m in rows]))
    results = []
    for (label, wanted_bits, _), output in zip(rows, outputs, strict=True):
        n = output["normalized"]
        answers = [output["verdict"], independent(n)]
        if not host_only:
            answers.append(run(["./coverage_replay"], n))
        if any(value != wanted_bits for value in answers):
            raise ValueError((label, wanted_bits, answers))
        if label in ("missing","unexpected","conflict") and not output[{"conflict":"conflicts"}.get(label,label)]:
            raise ValueError(label)
        if label.startswith("conflict") and output["conflicts"] != ['["inbox","sample","1"]']:
            raise ValueError("lost conflict evidence")
        results.append(output)
    return results


if __name__ == "__main__":
    host = sys.argv[1:] == ["--host-only"]
    if sys.argv[1:] and not host:
        raise SystemExit("unknown arguments")
    fixtures = cases()
    for bad in [[], [("mutant","00000",fixtures[0][2])]]:
        try:
            suite(bad, host)
        except ValueError:
            continue
        raise RuntimeError("negative control escaped")
    first = suite(fixtures,host)
    if first != suite(fixtures,host):
        raise RuntimeError("unstable replay")
    files = ["main.blood","reference.ts","compare.py","package.blood"]
    print(json.dumps(dict(executed=len(first),matched=len(first),failed=0,
        skipped=["Blood"] if host else [], passes=2, corpus="fixed-v1",
        compiler=None if host else subprocess.check_output(["blood","--version"],text=True).strip(),
        sources={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in files})))
