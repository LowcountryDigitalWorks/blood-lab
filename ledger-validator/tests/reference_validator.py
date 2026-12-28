#!/usr/bin/env python3
"""Python reference validator for differential testing against ledger-validator (Blood v0.2)."""

from __future__ import annotations

import json
import sys
from typing import Any

SUPPORTED_SCHEMA_VERSIONS = {"1.0", "2.0"}


def field_str(item: dict[str, Any], key: str, alt: str = "") -> str | None:
    val = item.get(key)
    found = val if isinstance(val, str) else None
    if found is None and alt:
        alt_val = item.get(alt)
        if isinstance(alt_val, str):
            found = alt_val
    if found is None or found.strip() == "":
        return None
    return found


def tally(seen: dict[str, int], dups: list[str], key: str) -> None:
    n = seen.get(key, 0)
    seen[key] = n + 1
    if n == 1:
        dups.append(key)


def validate_doc(doc: Any) -> dict[str, Any]:
    schema_version: str | None = None
    problems: list[str] = []
    dup_ids: list[str] = []
    dup_urls: list[str] = []
    total = 0

    if isinstance(doc, list):
        items = doc
    elif isinstance(doc, dict):
        if "schema_version" in doc:
            sv = doc["schema_version"]
            if isinstance(sv, str):
                schema_version = sv
                if sv not in SUPPORTED_SCHEMA_VERSIONS:
                    problems.append(
                        f'unsupported schema_version "{sv}" (supported: 1.0, 2.0)'
                    )
            else:
                problems.append("schema_version must be a string")
        if "items" not in doc:
            problems.append('root object has no "items" array')
            return _build_summary(schema_version, total, problems, dup_ids, dup_urls)
        items = doc["items"]
    else:
        problems.append("root is neither an object nor an array")
        return _build_summary(schema_version, total, problems, dup_ids, dup_urls)

    if not isinstance(items, list):
        problems.append('"items" is not an array')
        return _build_summary(schema_version, total, problems, dup_ids, dup_urls)

    seen_ids: dict[str, int] = {}
    seen_urls: dict[str, int] = {}

    for idx, item in enumerate(items):
        label = f"item #{idx}"
        if not isinstance(item, dict):
            problems.append(f"{label} is not an object")
            continue
        total += 1
        item_id = field_str(item, "id")
        if item_id is not None:
            tally(seen_ids, dup_ids, item_id)
        else:
            problems.append(f'{label} missing required field "id"')

        if field_str(item, "name", "title") is None:
            problems.append(f'{label} missing required field "name"/"title"')

        if field_str(item, "status") is None:
            problems.append(f'{label} missing required field "status"')

        url_val = field_str(item, "url", "bucket")
        if url_val is not None:
            tally(seen_urls, dup_urls, url_val.strip().lower())
        else:
            problems.append(f'{label} missing required field "url"/"bucket"')

    return _build_summary(schema_version, total, problems, dup_ids, dup_urls)


def _build_summary(
    schema_version: str | None,
    total: int,
    problems: list[str],
    dup_ids: list[str],
    dup_urls: list[str],
) -> dict[str, Any]:
    errors = list(problems)
    errors.extend(f"duplicate id: {d}" for d in dup_ids)
    errors.extend(f"duplicate url: {d}" for d in dup_urls)
    return {
        "valid": len(errors) == 0,
        "schema_version": schema_version,
        "item_count": total,
        "error_count": len(errors),
        "errors": errors,
    }


def main(argv: list[str]) -> int:
    json_mode = False
    file_arg: str | None = None
    for a in argv:
        if a == "--json":
            json_mode = True
        elif file_arg is None:
            file_arg = a

    from_stdin = file_arg is None or file_arg == "-"
    source = "<stdin>" if from_stdin else file_arg
    try:
        text = sys.stdin.read() if from_stdin else open(source, "r", encoding="utf-8").read()
    except OSError:
        print(f"ledger-validator: cannot read {source}", file=sys.stderr)
        return 2

    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        print(f"ledger-validator: invalid JSON in {source}", file=sys.stderr)
        return 2

    summary = validate_doc(doc)
    if json_mode:
        print(json.dumps(summary, separators=(",", ":")))
    else:
        print(f"ledger-validator: {source}")
        print(f"result: {'VALID' if summary['valid'] else 'INVALID'}")
    return 0 if summary["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
