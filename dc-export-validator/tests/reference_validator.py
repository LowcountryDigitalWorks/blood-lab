#!/usr/bin/env python3
"""Reference oracle for dc-export-validator.

Faithful Python port of the deterministic validation rules in
LowcountryDigitalWorks/document-control src/application/export.ts
(parseExport, validatePortableExport, assertCanonicalHash) at commit
d5173286e24aca55b8fcab631e82eadf08d22c40, including
normalizeDocumentVersionChangeSummary from
src/application/document-version-change-summary.ts.

The TypeScript validator throws on the FIRST violation, so this oracle
reports at most one error, with the exact message text produced by the
TypeScript source (including V8 TypeError text for malformed shapes that
the TypeScript code dereferences without a type check).

JavaScript semantics emulated: property access on primitives/null,
strict equality, truthiness, ToString for template interpolation,
relational comparison ToNumber, Array/String length in UTF-16 code units,
String.prototype.trim whitespace set, and iteration of arrays/strings.

CLI: dc-export reference [--json] [FILE|-]
Exit codes: 0 valid, 1 invalid, 2 unreadable / malformed JSON.
"""

from __future__ import annotations

import json
import math
import re
import sys
from typing import Any

EXPORT_FORMAT = "ldw.document-control.export"
EXPORT_VERSION = 1

ARRAY_FIELDS = [
    "identitySubjects",
    "tenantMemberships",
    "workspaces",
    "roleDefinitions",
    "roleBindings",
    "documents",
    "documentVersions",
    "templates",
    "templateVersions",
    "workflowDefinitions",
    "workflowInstances",
    "reviews",
    "approvals",
    "auditEvents",
]

CANONICAL_HASH = re.compile(r"\Asha256:[a-f0-9]{64}\Z")

JS_TRIM_CHARS = "".join(
    chr(c)
    for c in [0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x20, 0xA0, 0x1680]
    + list(range(0x2000, 0x200B))
    + [0x2028, 0x2029, 0x202F, 0x205F, 0x3000, 0xFEFF]
)


class Missing:
    def __repr__(self) -> str:
        return "undefined"


UNDEFINED = Missing()


class JsError(Exception):
    """A validation Error or runtime TypeError raised by the TS validator."""

    def __init__(self, message: str, kind: str = "Error") -> None:
        super().__init__(message)
        self.message = message
        self.kind = kind


def type_name(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "string"
    return "object"


def utf16_len(s: str) -> int:
    return len(s.encode("utf-16-le", errors="surrogatepass")) // 2


def js_number_to_str(n: float | int) -> str:
    if isinstance(n, int):
        f = float(n)
        if int(f) != n and abs(n) > 2**53:
            n = f
        else:
            return str(n)
    if math.isnan(n):
        return "NaN"
    if math.isinf(n):
        return "Infinity" if n > 0 else "-Infinity"
    if n == 0:
        return "0"
    r = repr(n)
    neg = r.startswith("-")
    if neg:
        r = r[1:]
    if "e" in r:
        mant, exp = r.split("e")
        exp_i = int(exp)
    else:
        mant, exp_i = r, 0
    if "." in mant:
        ip, fp = mant.split(".")
    else:
        ip, fp = mant, ""
    digits = (ip + fp).lstrip("0")
    # decimal exponent of first significant digit
    lead_zeros = len((ip + fp)) - len(digits)
    point = len(ip) - lead_zeros + exp_i  # position of decimal point relative to digits
    digits = digits.rstrip("0") or "0"
    k = len(digits)
    nn = point
    if k <= nn <= 21:
        out = digits + "0" * (nn - k)
    elif 0 < nn <= 21:
        out = digits[:nn] + "." + digits[nn:]
    elif -6 < nn <= 0:
        out = "0." + "0" * (-nn) + digits
    else:
        e = nn - 1
        m = digits[0] + ("." + digits[1:] if k > 1 else "")
        out = m + "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return ("-" + out) if neg else out


def js_to_string(v: Any) -> str:
    if v is UNDEFINED:
        return "undefined"
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return js_number_to_str(v)
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return ",".join("" if (x is None or x is UNDEFINED) else js_to_string(x) for x in v)
    return "[object Object]"


def prop(v: Any, key: str) -> Any:
    """JavaScript property access v[key] (throws TypeError on null/undefined)."""
    if v is UNDEFINED:
        raise JsError(f"Cannot read properties of undefined (reading '{key}')", "TypeError")
    if v is None:
        raise JsError(f"Cannot read properties of null (reading '{key}')", "TypeError")
    if isinstance(v, dict):
        return v.get(key, UNDEFINED)
    if isinstance(v, list):
        if key == "length":
            return len(v)
        if re.fullmatch(r"0|[1-9][0-9]*", key):
            i = int(key)
            return v[i] if i < len(v) else UNDEFINED
        return UNDEFINED
    if isinstance(v, str):
        if key == "length":
            return utf16_len(v)
        if re.fullmatch(r"0|[1-9][0-9]*", key):
            units = v.encode("utf-16-le", errors="surrogatepass")
            i = int(key)
            if (i + 1) * 2 <= len(units):
                return units[i * 2 : i * 2 + 2].decode("utf-16-le", errors="surrogatepass")
        return UNDEFINED
    return UNDEFINED


def strict_eq(a: Any, b: Any) -> bool:
    if a is UNDEFINED or b is UNDEFINED:
        return a is UNDEFINED and b is UNDEFINED
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    if (isinstance(a, (dict, list)) or isinstance(b, (dict, list))):
        return a is b
    return False


def truthy(v: Any) -> bool:
    if v is UNDEFINED or v is None:
        return False
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return not (v == 0 or (isinstance(v, float) and math.isnan(v)))
    if isinstance(v, str):
        return len(v) > 0
    return True


def to_number(v: Any) -> float:
    if v is UNDEFINED:
        return math.nan
    if v is None:
        return 0.0
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = v.strip(JS_TRIM_CHARS)
        if s == "":
            return 0.0
        try:
            if re.fullmatch(r"0[xX][0-9a-fA-F]+", s):
                return float(int(s, 16))
            if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?|Infinity|[+-]Infinity", s):
                return math.nan
            return float(s)
        except ValueError:
            return math.nan
    if isinstance(v, list):
        return to_number(js_to_string(v))
    return math.nan


def less_than(a: Any, b: float) -> bool:
    if isinstance(a, str) and isinstance(b, str):
        return a < b
    x = to_number(a)
    return x < b  # NaN comparisons are False


def is_record(v: Any) -> bool:
    return isinstance(v, dict)


def require_record(value: Any, label: str) -> dict:
    if not isinstance(value, dict):
        raise JsError(f"{label} must be an object.")
    return value


def require_array(value: Any, label: str) -> list:
    if not isinstance(value, list):
        raise JsError(f"{label} must be an array.")
    return value


def require_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or utf16_len(value) == 0:
        raise JsError(f"{label} must be a non-empty string.")
    return value


def index_by_id(values: list, label: str) -> dict:
    index: dict[str, Any] = {}
    for value in values:
        vid = require_string(prop(value, "id"), f"{label}.id")
        if vid in index:
            raise JsError(f"{label} contains duplicate id {vid}.")
        index[vid] = value
    return index


def assert_tenant(actual: Any, expected: str, label: str) -> None:
    if not strict_eq(actual, expected):
        raise JsError(f"{label} crosses the exported tenant boundary.")


def assert_referenced(index: dict, id_: Any, label: str) -> Any:
    if isinstance(id_, str) and id_ in index:
        return index[id_]
    # Map keys are strings here; a non-string id can never match a string key
    # unless it is the same primitive. JS Map uses SameValueZero.
    if not isinstance(id_, str):
        for k, v in index.items():
            if strict_eq(k, id_):
                return v
    raise JsError(f"{label} references missing id {js_to_string(id_)}.")


def assert_canonical_hash(h: Any, label: str) -> None:
    if not isinstance(h, str) or not CANONICAL_HASH.match(h):
        raise JsError(f"{label} does not contain a canonical SHA-256 hash.")


def normalize_change_summary(value: Any) -> str:
    if not isinstance(value, str):
        if value is None:
            raise JsError("Cannot read properties of null (reading 'trim')", "TypeError")
        if value is UNDEFINED:
            raise JsError("Cannot read properties of undefined (reading 'trim')", "TypeError")
        raise JsError("value.trim is not a function", "TypeError")
    summary = value.strip(JS_TRIM_CHARS)
    n = utf16_len(summary)
    if n < 3 or n > 500:
        raise JsError(
            "Document version change summary must be between 3 and 500 characters.",
            "DocumentVersionChangeSummaryValidationError",
        )
    for ch in summary:
        cp = ord(ch)
        if cp < 32 or cp == 127:
            raise JsError(
                "Document version change summary cannot contain control characters.",
                "DocumentVersionChangeSummaryValidationError",
            )
    return summary


def iterate(v: Any, expr: str) -> list:
    if isinstance(v, list):
        return list(v)
    if isinstance(v, str):
        return list(v)
    if expr == "states":
        t = type_name(v)
        if v is UNDEFINED:
            raise JsError("undefined is not iterable (cannot read property Symbol(Symbol.iterator))", "TypeError")
        if v is None:
            raise JsError("null is not iterable (cannot read property Symbol(Symbol.iterator))", "TypeError")
        if t in ("number", "boolean"):
            raise JsError(f"{t} {js_to_string(v)} is not iterable (cannot read property Symbol(Symbol.iterator))", "TypeError")
        raise JsError(f"{t} is not iterable (cannot read property Symbol(Symbol.iterator))", "TypeError")
    raise JsError(f"{expr} is not iterable", "TypeError")


def includes(container: Any, needle: Any) -> bool:
    if isinstance(container, list):
        for x in container:
            if strict_eq(x, needle) or (
                isinstance(x, float) and isinstance(needle, float) and math.isnan(x) and math.isnan(needle)
            ):
                return True
        return False
    if isinstance(container, str):
        return js_to_string(needle) in container
    raise JsError("definition.states.includes is not a function", "TypeError")


def key2(a: Any, b: Any) -> str:
    return f"{js_to_string(a)}:{js_to_string(b)}"


def validate_portable_export(data: Any) -> None:
    tenant = prop(data, "tenant")
    tenant_id = require_string(prop(tenant, "id"), "tenant.id")
    require_string(prop(tenant, "name"), "tenant.name")
    require_string(prop(tenant, "slug"), "tenant.slug")

    if not strict_eq(prop(prop(data, "tenantConfiguration"), "tenantId"), tenant_id):
        raise JsError("Tenant configuration crosses the exported tenant boundary.")

    subjects = index_by_id(prop(data, "identitySubjects"), "identitySubjects")
    workspaces = index_by_id(prop(data, "workspaces"), "workspaces")
    documents = index_by_id(prop(data, "documents"), "documents")
    document_versions = index_by_id(prop(data, "documentVersions"), "documentVersions")
    templates = index_by_id(prop(data, "templates"), "templates")
    workflow_instances = index_by_id(prop(data, "workflowInstances"), "workflowInstances")

    for workspace in prop(data, "workspaces"):
        assert_tenant(prop(workspace, "tenantId"), tenant_id, f"workspace {js_to_string(prop(workspace, 'id'))}")

    active_membership_keys: set[str] = set()
    for membership in prop(data, "tenantMemberships"):
        assert_tenant(prop(membership, "tenantId"), tenant_id, f"membership {js_to_string(prop(membership, 'id'))}")
        assert_referenced(subjects, prop(membership, "subjectId"), "membership subject")
        active_membership_keys.add(key2(prop(membership, "tenantId"), prop(membership, "subjectId")))

    role_definitions = index_by_id(prop(data, "roleDefinitions"), "roleDefinitions")
    for role in prop(data, "roleDefinitions"):
        if prop(role, "tenantId") is not UNDEFINED:
            assert_tenant(prop(role, "tenantId"), tenant_id, f"role definition {js_to_string(prop(role, 'id'))}")
        if prop(role, "scope") not in ("platform", "tenant", "workspace") or not isinstance(prop(role, "scope"), str):
            raise JsError(f"Role definition {js_to_string(prop(role, 'id'))} has an invalid scope.")
        if prop(role, "retiredAt") is not UNDEFINED:
            require_string(prop(role, "retiredAt"), f"role definition {js_to_string(prop(role, 'id'))} retiredAt")
            if truthy(prop(role, "isSystem")) or not strict_eq(prop(role, "scope"), "workspace") or not truthy(prop(role, "tenantId")):
                raise JsError(
                    f"Only tenant-owned custom workspace roles may be retired ({js_to_string(prop(role, 'id'))})."
                )

    for binding in prop(data, "roleBindings"):
        role = assert_referenced(role_definitions, prop(binding, "roleDefinitionId"), "role definition")
        assert_referenced(subjects, prop(binding, "subjectId"), "role-binding subject")

        if strict_eq(prop(role, "scope"), "platform"):
            if prop(binding, "tenantId") is not UNDEFINED or prop(binding, "workspaceId") is not UNDEFINED:
                raise JsError(f"Platform role binding {js_to_string(prop(binding, 'id'))} must be unscoped.")
            continue

        if not truthy(prop(binding, "tenantId")):
            raise JsError(f"Role binding {js_to_string(prop(binding, 'id'))} is missing a tenant scope.")
        assert_tenant(prop(binding, "tenantId"), tenant_id, f"role binding {js_to_string(prop(binding, 'id'))}")
        if key2(tenant_id, prop(binding, "subjectId")) not in active_membership_keys:
            raise JsError(f"Role binding {js_to_string(prop(binding, 'id'))} targets a non-member subject.")

        if strict_eq(prop(role, "scope"), "workspace"):
            if not truthy(prop(binding, "workspaceId")):
                raise JsError(f"Workspace role binding {js_to_string(prop(binding, 'id'))} lacks a workspace.")
            workspace = assert_referenced(workspaces, prop(binding, "workspaceId"), "role-binding workspace")
            assert_tenant(prop(workspace, "tenantId"), tenant_id, f"workspace {js_to_string(prop(workspace, 'id'))}")
        elif prop(binding, "workspaceId") is not UNDEFINED:
            raise JsError(f"Tenant role binding {js_to_string(prop(binding, 'id'))} must not name a workspace.")

    template_version_by_key: dict[str, Any] = {}
    for template in prop(data, "templates"):
        assert_tenant(prop(template, "tenantId"), tenant_id, f"template {js_to_string(prop(template, 'id'))}")
        assert_referenced(workspaces, prop(template, "workspaceId"), "template workspace")

    for version in prop(data, "templateVersions"):
        assert_tenant(prop(version, "tenantId"), tenant_id, f"template version {js_to_string(prop(version, 'id'))}")
        assert_canonical_hash(prop(version, "contentHash"), f"template version {js_to_string(prop(version, 'id'))}")
        assert_referenced(templates, prop(version, "templateId"), "template version template")
        assert_referenced(subjects, prop(version, "createdBySubjectId"), "template creator")
        template_version_by_key[key2(prop(version, "templateId"), prop(version, "versionNumber"))] = version

    for document in prop(data, "documents"):
        assert_tenant(prop(document, "tenantId"), tenant_id, f"document {js_to_string(prop(document, 'id'))}")
        assert_referenced(workspaces, prop(document, "workspaceId"), "document workspace")

        if strict_eq(prop(document, "templateProvenance"), "approved_template"):
            if (
                not truthy(prop(document, "sourceTemplateId"))
                or prop(document, "sourceTemplateVersion") is UNDEFINED
                or not truthy(prop(document, "sourceTemplateHash"))
            ):
                raise JsError(f"Document {js_to_string(prop(document, 'id'))} has incomplete template provenance.")
            source = template_version_by_key.get(
                key2(prop(document, "sourceTemplateId"), prop(document, "sourceTemplateVersion"))
            )
            if source is None or not strict_eq(prop(source, "contentHash"), prop(document, "sourceTemplateHash")):
                raise JsError(f"Document {js_to_string(prop(document, 'id'))} template provenance does not match.")
        elif (
            prop(document, "sourceTemplateId") is not UNDEFINED
            or prop(document, "sourceTemplateVersion") is not UNDEFINED
            or prop(document, "sourceTemplateHash") is not UNDEFINED
        ):
            raise JsError(f"Document {js_to_string(prop(document, 'id'))} carries unexpected template references.")

    for version in prop(data, "documentVersions"):
        assert_tenant(prop(version, "tenantId"), tenant_id, f"document version {js_to_string(prop(version, 'id'))}")
        assert_canonical_hash(prop(version, "contentHash"), f"document version {js_to_string(prop(version, 'id'))}")
        assert_referenced(documents, prop(version, "documentId"), "document version document")
        assert_referenced(subjects, prop(version, "createdBySubjectId"), "document creator")
        if prop(version, "changeSummary") is not UNDEFINED:
            normalize_change_summary(prop(version, "changeSummary"))

    for document in prop(data, "documents"):
        if truthy(prop(document, "currentVersionId")):
            version = assert_referenced(document_versions, prop(document, "currentVersionId"), "current document version")
            if not strict_eq(prop(version, "documentId"), prop(document, "id")) or not strict_eq(prop(version, "tenantId"), tenant_id):
                raise JsError(f"Document {js_to_string(prop(document, 'id'))} current version crosses a boundary.")

    workflow_definitions: dict[str, Any] = {}
    for definition in prop(data, "workflowDefinitions"):
        assert_tenant(prop(definition, "tenantId"), tenant_id, f"workflow definition {js_to_string(prop(definition, 'id'))}")
        states_len = prop(prop(definition, "states"), "length")
        if less_than(prop(definition, "version"), 1) or strict_eq(states_len, 0):
            raise JsError(f"Workflow definition {js_to_string(prop(definition, 'id'))} is structurally invalid.")
        states_list = iterate(prop(definition, "states"), "states")
        distinct: list = []
        for s in states_list:
            if not any(strict_eq(s, d) or (isinstance(s, float) and isinstance(d, float) and math.isnan(s) and math.isnan(d)) for d in distinct):
                distinct.append(s)
        if len(distinct) != states_len:
            raise JsError(f"Workflow definition {js_to_string(prop(definition, 'id'))} has duplicate states.")
        for transition in iterate(prop(definition, "transitions"), "definition.transitions"):
            if not includes(prop(definition, "states"), prop(transition, "from")) or not includes(prop(definition, "states"), prop(transition, "to")):
                raise JsError(
                    f"Workflow definition {js_to_string(prop(definition, 'id'))} has a transition to an undefined state."
                )
        workflow_definitions[key2(prop(definition, "id"), prop(definition, "version"))] = definition

    lifecycle_by_key: dict[str, Any] = {}
    lifecycles = prop(data, "workflowDefinitionLifecycles")
    if lifecycles is not UNDEFINED:
        for lifecycle in lifecycles:
            assert_tenant(
                prop(lifecycle, "tenantId"),
                tenant_id,
                f"workflow lifecycle {js_to_string(prop(lifecycle, 'workflowDefinitionId'))}",
            )
            key = key2(prop(lifecycle, "workflowDefinitionId"), prop(lifecycle, "workflowDefinitionVersion"))
            if key not in workflow_definitions:
                raise JsError(f"Workflow lifecycle {key} references a missing workflow definition version.")
            if key in lifecycle_by_key:
                raise JsError(f"Workflow lifecycle contains duplicate version {key}.")
            ls = prop(lifecycle, "lifecycleState")
            if not (isinstance(ls, str) and ls in ("active", "deprecated", "retired")):
                raise JsError(f"Workflow lifecycle {key} has an invalid state.")
            require_string(prop(lifecycle, "changedAt"), f"workflow lifecycle {key} changedAt")
            if prop(lifecycle, "changedBySubjectId") is not UNDEFINED:
                assert_referenced(subjects, prop(lifecycle, "changedBySubjectId"), "workflow lifecycle actor")
            lifecycle_by_key[key] = lifecycle
        if len(lifecycle_by_key) != len(workflow_definitions):
            raise JsError("Workflow lifecycle export must contain exactly one record per workflow definition version.")

    assignments = prop(data, "workspaceWorkflowAssignments")
    assignment_list = [] if assignments is UNDEFINED else assignments
    for assignment in assignment_list:
        assert_tenant(
            prop(assignment, "tenantId"),
            tenant_id,
            f"workspace workflow assignment {js_to_string(prop(assignment, 'workspaceId'))}",
        )
        workspace = assert_referenced(workspaces, prop(assignment, "workspaceId"), "workspace workflow assignment workspace")
        assert_tenant(
            prop(workspace, "tenantId"),
            tenant_id,
            f"workspace workflow assignment {js_to_string(prop(assignment, 'workspaceId'))}",
        )
        assignment_key = key2(prop(assignment, "workflowDefinitionId"), prop(assignment, "workflowDefinitionVersion"))
        if assignment_key not in workflow_definitions:
            raise JsError(
                f"Workspace workflow assignment {js_to_string(prop(assignment, 'workspaceId'))} references a missing workflow definition version."
            )
        lc = lifecycle_by_key.get(assignment_key)
        if lc is not None and strict_eq(prop(lc, "lifecycleState"), "retired"):
            raise JsError(
                f"Workspace workflow assignment {js_to_string(prop(assignment, 'workspaceId'))} references a retired workflow version."
            )
        assert_referenced(subjects, prop(assignment, "createdBySubjectId"), "workspace workflow assignment creator")
        assert_referenced(subjects, prop(assignment, "updatedBySubjectId"), "workspace workflow assignment updater")

    default_keys: set[str] = set()
    for assignment in assignment_list:
        if not truthy(prop(assignment, "isDefault")):
            continue
        ws_id = prop(assignment, "workspaceId")
        ws_key = js_to_string(ws_id)
        if ws_key in default_keys:
            raise JsError(
                f"Workspace {js_to_string(ws_id)} has more than one default workflow in the export."
            )
        default_keys.add(ws_key)

    for instance in prop(data, "workflowInstances"):
        assert_tenant(prop(instance, "tenantId"), tenant_id, f"workflow instance {js_to_string(prop(instance, 'id'))}")
        version = assert_referenced(document_versions, prop(instance, "documentVersionId"), "workflow document version")
        if not strict_eq(prop(version, "documentId"), prop(instance, "documentId")):
            raise JsError(f"Workflow instance {js_to_string(prop(instance, 'id'))} references mismatched document data.")
        definition = workflow_definitions.get(
            key2(prop(instance, "workflowDefinitionId"), prop(instance, "workflowDefinitionVersion"))
        )
        if definition is None or not includes(prop(definition, "states"), prop(instance, "state")):
            raise JsError(f"Workflow instance {js_to_string(prop(instance, 'id'))} is not bound to a valid definition state.")

    for review in prop(data, "reviews"):
        assert_tenant(prop(review, "tenantId"), tenant_id, f"review {js_to_string(prop(review, 'id'))}")
        instance = assert_referenced(workflow_instances, prop(review, "workflowInstanceId"), "review workflow instance")
        if not strict_eq(prop(instance, "documentVersionId"), prop(review, "documentVersionId")):
            raise JsError(f"Review {js_to_string(prop(review, 'id'))} references the wrong document version.")
        assert_referenced(subjects, prop(review, "actorSubjectId"), "review actor")

    for approval in prop(data, "approvals"):
        assert_tenant(prop(approval, "tenantId"), tenant_id, f"approval {js_to_string(prop(approval, 'id'))}")
        assert_canonical_hash(prop(approval, "contentHash"), f"approval {js_to_string(prop(approval, 'id'))}")
        version = assert_referenced(document_versions, prop(approval, "documentVersionId"), "approval document version")
        instance = assert_referenced(workflow_instances, prop(approval, "workflowInstanceId"), "approval workflow instance")
        assert_referenced(subjects, prop(approval, "actorSubjectId"), "approval actor")
        if (
            not strict_eq(prop(version, "documentId"), prop(approval, "documentId"))
            or not strict_eq(prop(version, "contentHash"), prop(approval, "contentHash"))
            or not strict_eq(prop(instance, "documentVersionId"), prop(approval, "documentVersionId"))
            or not strict_eq(prop(instance, "workflowDefinitionId"), prop(approval, "workflowDefinitionId"))
            or not strict_eq(prop(instance, "workflowDefinitionVersion"), prop(approval, "workflowDefinitionVersion"))
        ):
            raise JsError(f"Approval {js_to_string(prop(approval, 'id'))} does not bind exact evidence.")

    for event in prop(data, "auditEvents"):
        assert_tenant(prop(event, "tenantId"), tenant_id, f"audit event {js_to_string(prop(event, 'id'))}")
        assert_referenced(workspaces, prop(event, "workspaceId"), "audit workspace")
        assert_referenced(subjects, prop(event, "actorSubjectId"), "audit actor")


def parse_export(candidate: Any) -> tuple[bool, str | None, list[str]]:
    """Returns (valid, format, errors). Raises nothing for validation errors."""
    fmt: str | None = None
    try:
        root = require_record(candidate, "export")
        f = root.get("format", UNDEFINED)
        if isinstance(f, str):
            fmt = f
        v = root.get("version", UNDEFINED)
        version_ok = isinstance(v, (int, float)) and not isinstance(v, bool) and v == EXPORT_VERSION
        if not (isinstance(f, str) and f == EXPORT_FORMAT) or not version_ok:
            raise JsError("Unsupported document-control export format or version.")
        require_string(root.get("exportedAt", UNDEFINED), "exportedAt")
        require_record(root.get("tenant", UNDEFINED), "tenant")
        require_record(root.get("tenantConfiguration", UNDEFINED), "tenantConfiguration")
        for field in ARRAY_FIELDS:
            require_array(root.get(field, UNDEFINED), field)
        if "workflowDefinitionLifecycles" in root:
            require_array(root["workflowDefinitionLifecycles"], "workflowDefinitionLifecycles")
        if "workspaceWorkflowAssignments" in root:
            require_array(root["workspaceWorkflowAssignments"], "workspaceWorkflowAssignments")
        validate_portable_export(root)
        return True, fmt, []
    except JsError as e:
        return False, fmt, [e.message]


def _reject_constant(name: str) -> Any:
    raise ValueError(f"invalid JSON constant {name}")


def validate_text(text: str) -> dict:
    candidate = json.loads(text, parse_constant=_reject_constant)
    valid, fmt, errors = parse_export(candidate)
    return {"valid": valid, "format": fmt, "error_count": len(errors), "errors": errors}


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
        if from_stdin:
            raw = sys.stdin.buffer.read()
        else:
            with open(source, "rb") as fh:
                raw = fh.read()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        print(f"dc-export-validator: cannot read {source}", file=sys.stderr)
        return 2
    try:
        rep = validate_text(text)
    except (ValueError, RecursionError):
        print(f"dc-export-validator: invalid JSON in {source}", file=sys.stderr)
        return 2

    if json_mode:
        print(json.dumps(rep, separators=(",", ":"), ensure_ascii=False))
    else:
        f_label = rep["format"] if rep["format"] is not None else "<unknown>"
        print(f"dc-export-validator: {source}")
        print(f"format: {f_label}")
        print(f"errors: {rep['error_count']}")
        for e in rep["errors"]:
            print(f"  - {e}")
        print("result: VALID" if rep["valid"] else "result: INVALID")
    return 0 if rep["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
