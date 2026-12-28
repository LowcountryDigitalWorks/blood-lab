#!/usr/bin/env python3
"""Python reference validator for modernization-stack-lab synthetic contracts.

Non-production differential reference paired with schema-validator/main.blood.
Covers all 6 domain JSON Schema 2020-12 contracts (common + discovery, ingest,
evidence, watch, docs, maps) and src/validate.ts calendar/coherence rules.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime

DOMAINS = ("discovery", "ingest", "evidence", "watch", "docs", "maps")
DOMAIN_PROVIDERS = {
    "discovery": ("google-forms", "tally", "dashform"),
    "ingest": ("oss-ingest",),
    "evidence": ("sellseo-reference", "wqt", "gas"),
    "watch": ("follow-it",),
    "docs": ("plutusdoc", "suitedash"),
    "maps": ("atlas",),
}

TOP_ALLOWED = (
    "schema_version",
    "domain",
    "provider",
    "provider_record_id",
    "ldw_id",
    "created_at",
    "observed_at",
    "source_ref",
    "provenance",
    "freshness",
    "raw_ref",
    "normalized_state",
    "status",
    "failure",
    "idempotency_key",
    "human_review_required",
    "data_classification",
    "execute",
    "data",
)


def utf8_len(s: str) -> int:
    return len(s.encode("utf-8"))


def is_prefixed_hex64(s: str, prefix: str) -> bool:
    if not s.startswith(prefix) or len(s) != len(prefix) + 64:
        return False
    return all(c in "0123456789abcdef" for c in s[len(prefix) :])


def is_synthetic_ref(s: str) -> bool:
    n = utf8_len(s)
    if n < 1 or n > 1200:
        return False
    if s.startswith("synthetic://"):
        rest = s[12:]
    elif s.startswith("fixture://"):
        rest = s[10:]
    else:
        return False
    if not rest:
        return False
    return all(
        ("a" <= c <= "z") or ("0" <= c <= "9") or c in "/_:.-"
        for c in rest
    )


def is_synthetic_email(s: str) -> bool:
    prefix = "synthetic-"
    suffix = "@example.invalid"
    if not s.startswith(prefix) or not s.endswith(suffix):
        return False
    mid = s[len(prefix) : len(s) - len(suffix)]
    if not mid:
        return False
    return all(("a" <= c <= "z") or ("0" <= c <= "9") or c == "-" for c in mid)


def is_valid_utc_timestamp(s: str) -> bool:
    if len(s) != 20:
        return False
    if (
        s[4] != "-"
        or s[7] != "-"
        or s[10] != "T"
        or s[13] != ":"
        or s[16] != ":"
        or s[19] != "Z"
    ):
        return False
    parts = (s[0:4], s[5:7], s[8:10], s[11:13], s[14:16], s[17:19])
    if not all(p.isascii() and p.isdigit() for p in parts):
        return False
    y, m, d, hh, mm, ss = (int(p) for p in parts)
    try:
        datetime(y, m, d, hh, mm, ss)
    except ValueError:
        return False
    return True


def full_path(prefix: str, key: str) -> str:
    return key if not prefix else f"{prefix}.{key}"


def check_no_extra_fields(obj: dict, prefix: str, allowed: tuple[str, ...], errs: list[str]) -> None:
    allowed_set = set(allowed)
    for k in obj.keys():
        if k not in allowed_set:
            errs.append(f"unexpected field: {full_path(prefix, k)}")


def check_const_str(obj: dict, prefix: str, key: str, expected: str, errs: list[str]) -> None:
    p = full_path(prefix, key)
    if key not in obj:
        errs.append(f"missing required field: {p}")
        return
    v = obj[key]
    if not isinstance(v, str):
        errs.append(f"{p} must be a string")
    elif v != expected:
        errs.append(f'{p} must equal "{expected}"')


def check_const_bool(obj: dict, prefix: str, key: str, expected: bool, errs: list[str]) -> None:
    p = full_path(prefix, key)
    exp_s = "true" if expected else "false"
    if key not in obj:
        errs.append(f"missing required field: {p}")
        return
    v = obj[key]
    if not isinstance(v, bool):
        errs.append(f"{p} must be a boolean")
    elif v is not expected:
        errs.append(f"{p} must equal {exp_s}")


def check_bool(obj: dict, prefix: str, key: str, errs: list[str]) -> None:
    p = full_path(prefix, key)
    if key not in obj:
        errs.append(f"missing required field: {p}")
        return
    if not isinstance(obj[key], bool):
        errs.append(f"{p} must be a boolean")


def check_str_bounds(
    obj: dict, prefix: str, key: str, min_len: int, max_len: int, errs: list[str]
) -> str | None:
    p = full_path(prefix, key)
    if key not in obj:
        errs.append(f"missing required field: {p}")
        return None
    v = obj[key]
    if not isinstance(v, str):
        errs.append(f"{p} must be a string")
        return None
    n = utf8_len(v)
    if n < min_len or n > max_len:
        errs.append(f"{p} length must be between {min_len} and {max_len}")
        return None
    return v


def check_enum_str(
    obj: dict, prefix: str, key: str, allowed: tuple[str, ...], errs: list[str]
) -> None:
    p = full_path(prefix, key)
    if key not in obj:
        errs.append(f"missing required field: {p}")
        return
    v = obj[key]
    if not isinstance(v, str):
        errs.append(f"{p} must be a string")
    elif v not in allowed:
        errs.append(f'{p} has invalid enum value "{v}"')


def check_synthetic_ref(obj: dict, prefix: str, key: str, errs: list[str]) -> None:
    p = full_path(prefix, key)
    if key not in obj:
        errs.append(f"missing required field: {p}")
        return
    v = obj[key]
    if not isinstance(v, str):
        errs.append(f"{p} must be a string")
    elif not is_synthetic_ref(v):
        errs.append(f"{p} must match synthetic/fixture URI pattern")


def check_timestamp(obj: dict, prefix: str, key: str, errs: list[str]) -> str | None:
    p = full_path(prefix, key)
    if key not in obj:
        errs.append(f"missing required field: {p}")
        return None
    v = obj[key]
    if not isinstance(v, str):
        errs.append(f"{p} must be a string")
        return None
    if not is_valid_utc_timestamp(v):
        errs.append(f"{p} must be a valid UTC ISO-8601 timestamp")
        return None
    return v


def check_hex64(obj: dict, prefix: str, key: str, id_prefix: str, errs: list[str]) -> None:
    p = full_path(prefix, key)
    if key not in obj:
        errs.append(f"missing required field: {p}")
        return
    v = obj[key]
    if not isinstance(v, str):
        errs.append(f"{p} must be a string")
    elif not is_prefixed_hex64(v, id_prefix):
        errs.append(f"{p} must match {id_prefix}<64 lowercase hex>")


def check_confidence(obj: dict, prefix: str, key: str, errs: list[str]) -> None:
    p = full_path(prefix, key)
    if key not in obj:
        errs.append(f"missing required field: {p}")
        return
    v = obj[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        errs.append(f"{p} must be a number")
    elif not math.isfinite(v):
        errs.append(f"{p} must be a finite number")
    elif v < 0.0 or v > 1.0:
        errs.append(f"{p} must be between 0 and 1")


def validate_discovery_data(data: dict, errs: list[str]) -> None:
    allowed = (
        "question",
        "answer",
        "answer_state",
        "question_kind",
        "follow_up_reason",
        "answer_provenance",
        "prohibited_data_guard",
        "stopping_state",
        "normalized_field",
        "human_qualification_required",
    )
    check_no_extra_fields(data, "data", allowed, errs)
    check_str_bounds(data, "data", "question", 1, 1200, errs)
    check_str_bounds(data, "data", "answer", 1, 1200, errs)
    check_enum_str(data, "data", "answer_state", ("KNOWN", "UNKNOWN", "NOT_SURE"), errs)
    check_enum_str(data, "data", "question_kind", ("FIXED", "ADAPTIVE_FOLLOW_UP"), errs)
    check_str_bounds(data, "data", "follow_up_reason", 0, 1200, errs)
    check_str_bounds(data, "data", "answer_provenance", 1, 1200, errs)
    check_enum_str(data, "data", "prohibited_data_guard", ("PASS_SYNTHETIC",), errs)
    check_enum_str(data, "data", "stopping_state", ("COMPLETE", "HUMAN_REVIEW", "INSUFFICIENT"), errs)
    check_str_bounds(data, "data", "normalized_field", 1, 1200, errs)
    check_const_bool(data, "data", "human_qualification_required", True, errs)


def validate_ingest_data(data: dict, errs: list[str]) -> None:
    allowed = (
        "input_ref",
        "media_class",
        "extraction_adapter",
        "fields",
        "tables",
        "confidence",
        "provenance",
        "validation_required",
        "destination_candidate",
    )
    check_no_extra_fields(data, "data", allowed, errs)
    check_synthetic_ref(data, "data", "input_ref", errs)
    check_enum_str(data, "data", "media_class", ("DOCUMENT", "EMAIL", "TABLE"), errs)
    check_str_bounds(data, "data", "extraction_adapter", 1, 1200, errs)
    if "fields" not in data:
        errs.append("missing required field: data.fields")
    elif not isinstance(data["fields"], list):
        errs.append("data.fields must be an array")
    else:
        fields = data["fields"]
        if len(fields) > 30:
            errs.append("data.fields exceeds maxItems 30")
        for idx, item in enumerate(fields):
            p = f"data.fields[{idx}]"
            if not isinstance(item, dict):
                errs.append(f"{p} must be an object")
            else:
                check_no_extra_fields(item, p, ("name", "value", "confidence", "source_location"), errs)
                check_str_bounds(item, p, "name", 1, 1200, errs)
                check_str_bounds(item, p, "value", 1, 1200, errs)
                check_confidence(item, p, "confidence", errs)
                check_str_bounds(item, p, "source_location", 1, 1200, errs)
    if "tables" not in data:
        errs.append("missing required field: data.tables")
    elif not isinstance(data["tables"], list):
        errs.append("data.tables must be an array")
    else:
        tables = data["tables"]
        if len(tables) > 30:
            errs.append("data.tables exceeds maxItems 30")
        for idx, tbl in enumerate(tables):
            p = f"data.tables[{idx}]"
            if not isinstance(tbl, dict):
                errs.append(f"{p} must be an object")
            else:
                check_no_extra_fields(tbl, p, ("name", "columns", "rows"), errs)
                check_str_bounds(tbl, p, "name", 1, 1200, errs)
                if "columns" not in tbl:
                    errs.append(f"missing required field: {p}.columns")
                elif not isinstance(tbl["columns"], list):
                    errs.append(f"{p}.columns must be an array")
                else:
                    cols = tbl["columns"]
                    if len(cols) > 30:
                        errs.append(f"{p}.columns exceeds maxItems 30")
                    for cidx, col in enumerate(cols):
                        if not isinstance(col, str):
                            errs.append(f"{p}.columns[{cidx}] must be a string")
                        elif utf8_len(col) < 1 or utf8_len(col) > 1200:
                            errs.append(f"{p}.columns[{cidx}] length must be between 1 and 1200")
                if "rows" not in tbl:
                    errs.append(f"missing required field: {p}.rows")
                elif not isinstance(tbl["rows"], list):
                    errs.append(f"{p}.rows must be an array")
                else:
                    rows = tbl["rows"]
                    if len(rows) > 30:
                        errs.append(f"{p}.rows exceeds maxItems 30")
                    for ridx, row in enumerate(rows):
                        if not isinstance(row, list):
                            errs.append(f"{p}.rows[{ridx}] must be an array")
                        else:
                            if len(row) > 30:
                                errs.append(f"{p}.rows[{ridx}] exceeds maxItems 30")
                            for kidx, cell in enumerate(row):
                                if not isinstance(cell, str):
                                    errs.append(f"{p}.rows[{ridx}][{kidx}] must be a string")
                                elif utf8_len(cell) < 1 or utf8_len(cell) > 1200:
                                    errs.append(f"{p}.rows[{ridx}][{kidx}] length must be between 1 and 1200")
    check_confidence(data, "data", "confidence", errs)
    check_str_bounds(data, "data", "provenance", 1, 1200, errs)
    check_const_bool(data, "data", "validation_required", True, errs)
    check_enum_str(data, "data", "destination_candidate", ("HUMAN_REVIEW", "CUSTOMER_NATIVE_SYSTEM"), errs)


def validate_evidence_data(data: dict, errs: list[str]) -> None:
    allowed = (
        "finding",
        "evidence",
        "confidence",
        "why_it_matters",
        "explanation",
        "action_candidate",
        "cta_class",
        "verification_state",
        "recheck_ref",
    )
    check_no_extra_fields(data, "data", allowed, errs)
    check_str_bounds(data, "data", "finding", 1, 1200, errs)
    if "evidence" not in data:
        errs.append("missing required field: data.evidence")
    elif not isinstance(data["evidence"], list):
        errs.append("data.evidence must be an array")
    else:
        ev = data["evidence"]
        if len(ev) > 30:
            errs.append("data.evidence exceeds maxItems 30")
        for idx, item in enumerate(ev):
            p = f"data.evidence[{idx}]"
            if not isinstance(item, dict):
                errs.append(f"{p} must be an object")
            else:
                check_no_extra_fields(item, p, ("reference", "verification_method"), errs)
                check_synthetic_ref(item, p, "reference", errs)
                check_str_bounds(item, p, "verification_method", 1, 1200, errs)
    check_confidence(data, "data", "confidence", errs)
    check_str_bounds(data, "data", "why_it_matters", 1, 1200, errs)
    check_str_bounds(data, "data", "explanation", 1, 1200, errs)
    check_str_bounds(data, "data", "action_candidate", 1, 1200, errs)
    check_enum_str(data, "data", "cta_class", ("FREE_FIT", "DISCOVERY", "RECHECK", "NONE"), errs)
    check_enum_str(
        data,
        "data",
        "verification_state",
        ("SYNTHETIC_VERIFIED", "RECHECK_REQUIRED", "UNVERIFIED"),
        errs,
    )
    check_synthetic_ref(data, "data", "recheck_ref", errs)


def validate_watch_data(data: dict, errs: list[str]) -> None:
    allowed = (
        "source",
        "observation",
        "change_class",
        "importance",
        "upstream_contract_ref",
        "routing_recommendation",
        "owner_reasoning_needed",
        "dedupe_ref",
        "execute",
    )
    check_no_extra_fields(data, "data", allowed, errs)
    check_synthetic_ref(data, "data", "source", errs)
    check_str_bounds(data, "data", "observation", 1, 1200, errs)
    check_enum_str(data, "data", "change_class", ("NO_CHANGE", "STATE_CHANGE", "NEW_ITEM", "SOURCE_ERROR"), errs)
    check_enum_str(data, "data", "importance", ("NONE", "LOW", "MATERIAL", "UNKNOWN"), errs)
    check_const_str(data, "data", "upstream_contract_ref", "business-operations#521", errs)
    check_const_str(data, "data", "routing_recommendation", "DEFER_TO_WATCH_EVENT_001", errs)
    check_bool(data, "data", "owner_reasoning_needed", errs)
    check_synthetic_ref(data, "data", "dedupe_ref", errs)
    check_const_bool(data, "data", "execute", False, errs)


def validate_docs_data(data: dict, errs: list[str]) -> None:
    allowed = (
        "document_id",
        "provider_document_id",
        "lifecycle_event",
        "evidence_timestamp",
        "recipients",
        "audit",
        "provider_readback",
        "external_action",
        "human_approval_required",
        "execute",
    )
    check_no_extra_fields(data, "data", allowed, errs)
    check_str_bounds(data, "data", "document_id", 1, 1200, errs)
    check_str_bounds(data, "data", "provider_document_id", 1, 1200, errs)
    check_enum_str(
        data,
        "data",
        "lifecycle_event",
        (
            "DRAFT",
            "READY_FOR_APPROVAL",
            "APPROVED",
            "SENT",
            "VIEWED",
            "SIGNED_PARTIAL",
            "COMPLETED",
            "DECLINED",
            "VOIDED",
            "FAILED",
        ),
        errs,
    )
    check_timestamp(data, "data", "evidence_timestamp", errs)
    if "recipients" not in data:
        errs.append("missing required field: data.recipients")
    elif not isinstance(data["recipients"], list):
        errs.append("data.recipients must be an array")
    else:
        recs = data["recipients"]
        if len(recs) > 30:
            errs.append("data.recipients exceeds maxItems 30")
        for idx, rec in enumerate(recs):
            p = f"data.recipients[{idx}]"
            if not isinstance(rec, dict):
                errs.append(f"{p} must be an object")
            else:
                check_no_extra_fields(rec, p, ("label", "address"), errs)
                lbl = check_str_bounds(rec, p, "label", 1, 1200, errs)
                if lbl is not None and not lbl.startswith("Synthetic "):
                    errs.append(f'{p}.label must start with "Synthetic "')
                if "address" not in rec:
                    errs.append(f"missing required field: {p}.address")
                elif not isinstance(rec["address"], str):
                    errs.append(f"{p}.address must be a string")
                elif not is_synthetic_email(rec["address"]):
                    errs.append(f"{p}.address must match synthetic-<slug>@example.invalid")
    if "audit" not in data:
        errs.append("missing required field: data.audit")
    elif not isinstance(data["audit"], list):
        errs.append("data.audit must be an array")
    else:
        aud = data["audit"]
        if len(aud) > 30:
            errs.append("data.audit exceeds maxItems 30")
        for idx, item in enumerate(aud):
            if not isinstance(item, str):
                errs.append(f"data.audit[{idx}] must be a string")
            elif utf8_len(item) < 1 or utf8_len(item) > 1200:
                errs.append(f"data.audit[{idx}] length must be between 1 and 1200")
    if "provider_readback" not in data:
        errs.append("missing required field: data.provider_readback")
    elif not isinstance(data["provider_readback"], dict):
        errs.append("data.provider_readback must be an object")
    else:
        pr = data["provider_readback"]
        check_no_extra_fields(pr, "data.provider_readback", ("state", "revision", "reference"), errs)
        check_str_bounds(pr, "data.provider_readback", "state", 1, 1200, errs)
        check_str_bounds(pr, "data.provider_readback", "revision", 1, 1200, errs)
        check_synthetic_ref(pr, "data.provider_readback", "reference", errs)
    check_enum_str(
        data,
        "data",
        "external_action",
        ("NONE", "SEND_CANDIDATE", "SIGNATURE_CANDIDATE"),
        errs,
    )
    check_const_bool(data, "data", "human_approval_required", True, errs)
    check_const_bool(data, "data", "execute", False, errs)


def validate_maps_data(data: dict, errs: list[str]) -> None:
    allowed = (
        "map_id",
        "provider_map_id",
        "revision",
        "topics",
        "relationships",
        "source",
        "export_format",
        "readback_ref",
    )
    check_no_extra_fields(data, "data", allowed, errs)
    check_str_bounds(data, "data", "map_id", 1, 1200, errs)
    check_str_bounds(data, "data", "provider_map_id", 1, 1200, errs)
    check_str_bounds(data, "data", "revision", 1, 1200, errs)
    if "topics" not in data:
        errs.append("missing required field: data.topics")
    elif not isinstance(data["topics"], list):
        errs.append("data.topics must be an array")
    else:
        topics = data["topics"]
        if len(topics) > 30:
            errs.append("data.topics exceeds maxItems 30")
        for idx, t in enumerate(topics):
            p = f"data.topics[{idx}]"
            if not isinstance(t, dict):
                errs.append(f"{p} must be an object")
            else:
                check_no_extra_fields(t, p, ("id", "title"), errs)
                check_str_bounds(t, p, "id", 1, 1200, errs)
                check_str_bounds(t, p, "title", 1, 1200, errs)
    if "relationships" not in data:
        errs.append("missing required field: data.relationships")
    elif not isinstance(data["relationships"], list):
        errs.append("data.relationships must be an array")
    else:
        rels = data["relationships"]
        if len(rels) > 30:
            errs.append("data.relationships exceeds maxItems 30")
        for idx, r in enumerate(rels):
            p = f"data.relationships[{idx}]"
            if not isinstance(r, dict):
                errs.append(f"{p} must be an object")
            else:
                check_no_extra_fields(r, p, ("from", "to", "kind"), errs)
                check_str_bounds(r, p, "from", 1, 1200, errs)
                check_str_bounds(r, p, "to", 1, 1200, errs)
                check_enum_str(r, p, "kind", ("RELATED", "PARENT"), errs)
    check_synthetic_ref(data, "data", "source", errs)
    check_enum_str(data, "data", "export_format", ("JSON", "MARKDOWN", "OPML"), errs)
    check_synthetic_ref(data, "data", "readback_ref", errs)


def validate(text: str) -> dict:
    root = json.loads(text)
    errs: list[str] = []
    if not isinstance(root, dict):
        errs.append("root must be a JSON object")
        return {"valid": False, "schema": None, "error_count": len(errs), "errors": errs}
    domain = root.get("domain")
    if not isinstance(domain, str) or domain not in DOMAINS:
        errs.append("unknown or missing domain")
        return {"valid": False, "schema": None, "error_count": len(errs), "errors": errs}

    schema_id = f"urn:ldw:lab:{domain}:v1"
    check_no_extra_fields(root, "", TOP_ALLOWED, errs)
    check_const_str(root, "", "schema_version", "ldw.lab-record.v1", errs)
    check_enum_str(root, "", "provider", DOMAIN_PROVIDERS[domain], errs)
    check_str_bounds(root, "", "provider_record_id", 1, 1200, errs)
    check_hex64(root, "", "ldw_id", "ldw_", errs)
    created_at = check_timestamp(root, "", "created_at", errs)
    observed_at = check_timestamp(root, "", "observed_at", errs)
    check_synthetic_ref(root, "", "source_ref", errs)

    if "provenance" not in root:
        errs.append("missing required field: provenance")
    elif not isinstance(root["provenance"], dict):
        errs.append("provenance must be an object")
    else:
        prov = root["provenance"]
        check_no_extra_fields(prov, "provenance", ("method", "fixture_id", "adapter_revision"), errs)
        check_const_str(prov, "provenance", "method", "MOCK_FIXTURE", errs)
        check_str_bounds(prov, "provenance", "fixture_id", 1, 1200, errs)
        check_const_str(prov, "provenance", "adapter_revision", "lab-001.v1", errs)

    as_of: str | None = None
    if "freshness" not in root:
        errs.append("missing required field: freshness")
    elif not isinstance(root["freshness"], dict):
        errs.append("freshness must be an object")
    else:
        fresh = root["freshness"]
        check_no_extra_fields(fresh, "freshness", ("state", "as_of"), errs)
        check_const_str(fresh, "freshness", "state", "FIXTURE", errs)
        as_of = check_timestamp(fresh, "freshness", "as_of", errs)

    check_synthetic_ref(root, "", "raw_ref", errs)
    check_const_str(root, "", "normalized_state", "REFERENCE_ONLY", errs)
    check_const_str(root, "", "status", "NORMALIZED", errs)

    if "failure" not in root:
        errs.append("missing required field: failure")
    elif not isinstance(root["failure"], dict):
        errs.append("failure must be an object")
    else:
        fail = root["failure"]
        check_no_extra_fields(fail, "failure", ("code", "reason"), errs)
        check_const_str(fail, "failure", "code", "NONE", errs)
        check_const_str(fail, "failure", "reason", "", errs)

    check_hex64(root, "", "idempotency_key", "replay_", errs)
    check_const_bool(root, "", "human_review_required", True, errs)
    check_const_str(root, "", "data_classification", "SYNTHETIC", errs)
    check_const_bool(root, "", "execute", False, errs)

    if created_at is not None and observed_at is not None and observed_at < created_at:
        errs.append("incoherent timestamps: observed_at precedes created_at")
    if observed_at is not None and as_of is not None and as_of != observed_at:
        errs.append("incoherent timestamps: freshness.as_of must equal observed_at")

    if "data" not in root:
        errs.append("missing required field: data")
    elif not isinstance(root["data"], dict):
        errs.append("data must be an object")
    else:
        data = root["data"]
        if domain == "discovery":
            validate_discovery_data(data, errs)
        elif domain == "ingest":
            validate_ingest_data(data, errs)
        elif domain == "evidence":
            validate_evidence_data(data, errs)
        elif domain == "watch":
            validate_watch_data(data, errs)
        elif domain == "docs":
            validate_docs_data(data, errs)
        else:
            validate_maps_data(data, errs)

    return {
        "valid": len(errs) == 0,
        "schema": schema_id,
        "error_count": len(errs),
        "errors": errs,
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
        print(f"schema-validator: cannot read {source}", file=sys.stderr)
        return 2
    try:
        rep = validate(text)
    except json.JSONDecodeError:
        print(f"schema-validator: invalid JSON in {source}", file=sys.stderr)
        return 2

    if json_mode:
        print(json.dumps(rep, separators=(",", ":"), ensure_ascii=False))
    else:
        s_label = rep["schema"] if rep["schema"] is not None else "<unknown>"
        print(f"schema-validator: {source}")
        print(f"schema: {s_label}")
        print(f"errors: {rep['error_count']}")
        for e in rep["errors"]:
            print(f"  - {e}")
        print("result: VALID" if rep["valid"] else "result: INVALID")
    return 0 if rep["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
