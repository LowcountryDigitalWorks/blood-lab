#!/usr/bin/env node
/**
 * Pure-Node deterministic contract-and-artifact verifier prototype (LDW-45).
 *
 * Combines:
 *   1. Closed envelope schema validation (inspired by schema-validator)
 *   2. Secret & PII redaction leak detection (inspired by receipt-redactor)
 *   3. SHA-256 artifact manifest integrity verification (fail-closed)
 *
 * Zero external dependencies. Runs on Node 18+.
 * Usage:
 *   node scripts/verify-artifact-bundle.mjs <bundle.json> [--json]
 * Exit codes:
 *   0 = PASS (all checks satisfied)
 *   1 = FAIL (validation, redaction, or integrity error)
 *   2 = USAGE (missing/unreadable input)
 */

import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

export const SUPPORTED_SCHEMAS = new Set([
  'ldw.artifact-bundle.v1',
  'ldw.client-report-evidence.v1',
]);

const ALLOWED_TOP_LEVEL_KEYS = new Set([
  'schema_version',
  'bundle_id',
  'generated_at',
  'producer',
  'classification',
  'artifacts',
  'redaction_policy',
]);

const ALLOWED_ARTIFACT_KEYS = new Set([
  'path',
  'media_type',
  'content_utf8',
  'sha256',
  'byte_length',
]);

const ALLOWED_CLASSIFICATIONS = new Set([
  'public',
  'internal',
  'redacted_client',
]);

const SECRET_AND_PII_PATTERNS = [
  { id: 'github_pat', regex: /\bghp_[A-Za-z0-9]{20,}\b/ },
  { id: 'github_fine_grained', regex: /\bgithub_pat_[A-Za-z0-9_]{20,}\b/ },
  { id: 'aws_access_key', regex: /\bAKIA[0-9A-Z]{16}\b/ },
  { id: 'private_key_pem', regex: /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/ },
  { id: 'bearer_token', regex: /Bearer\s+[A-Za-z0-9\-._~+/]{20,}=*/i },
  { id: 'ssn_like', regex: /\b\d{3}-\d{2}-\d{4}\b/ },
  { id: 'email_raw', regex: /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/ },
  { id: 'us_phone_raw', regex: /(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}(?!\d)/ },
];

export function sha256Hex(input) {
  return createHash('sha256').update(input, 'utf8').digest('hex');
}

function isPlainObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

/**
 * Verify a parsed artifact bundle deterministically.
 * Fails closed on unknown keys, unsupported schema, missing fields,
 * SHA-256 / byte-length mismatch, or unredacted secrets/PII.
 */
export function verifyArtifactBundle(bundle) {
  const errors = [];
  const findings = [];

  if (!isPlainObject(bundle)) {
    return {
      ok: false,
      schema_version: null,
      bundle_id: null,
      artifact_count: 0,
      errors: [{ code: 'INVALID_ENVELOPE', path: '$', message: 'Bundle root must be a JSON object.' }],
      findings,
    };
  }

  for (const key of Object.keys(bundle)) {
    if (!ALLOWED_TOP_LEVEL_KEYS.has(key)) {
      errors.push({
        code: 'UNKNOWN_FIELD',
        path: `$.${key}`,
        message: `Unexpected top-level field "${key}" rejected by closed schema.`,
      });
    }
  }

  const schemaVersion = bundle.schema_version;
  if (typeof schemaVersion !== 'string' || !SUPPORTED_SCHEMAS.has(schemaVersion)) {
    errors.push({
      code: 'UNSUPPORTED_SCHEMA',
      path: '$.schema_version',
      message: `Unsupported or missing schema_version: ${JSON.stringify(schemaVersion)}.`,
    });
  }

  if (typeof bundle.bundle_id !== 'string' || !/^[A-Za-z0-9._:-]{3,80}$/.test(bundle.bundle_id)) {
    errors.push({
      code: 'INVALID_BUNDLE_ID',
      path: '$.bundle_id',
      message: 'bundle_id must be a 3-80 char identifier matching [A-Za-z0-9._:-].',
    });
  }

  if (typeof bundle.generated_at !== 'string' || Number.isNaN(Date.parse(bundle.generated_at))) {
    errors.push({
      code: 'INVALID_TIMESTAMP',
      path: '$.generated_at',
      message: 'generated_at must be a valid ISO-8601 timestamp string.',
    });
  }

  if (typeof bundle.producer !== 'string' || bundle.producer.trim().length < 2) {
    errors.push({
      code: 'INVALID_PRODUCER',
      path: '$.producer',
      message: 'producer must be a non-empty string.',
    });
  }

  if (!ALLOWED_CLASSIFICATIONS.has(bundle.classification)) {
    errors.push({
      code: 'INVALID_CLASSIFICATION',
      path: '$.classification',
      message: `classification must be one of ${[...ALLOWED_CLASSIFICATIONS].join(', ')}.`,
    });
  }

  const redactionRequired =
    isPlainObject(bundle.redaction_policy) && bundle.redaction_policy.require_redacted === true;
  const allowEmail =
    isPlainObject(bundle.redaction_policy) && bundle.redaction_policy.allow_email === true;

  if (!Array.isArray(bundle.artifacts) || bundle.artifacts.length === 0) {
    errors.push({
      code: 'EMPTY_ARTIFACTS',
      path: '$.artifacts',
      message: 'artifacts must be a non-empty array.',
    });
  } else {
    const seenPaths = new Set();
    bundle.artifacts.forEach((artifact, idx) => {
      const base = `$.artifacts[${idx}]`;
      if (!isPlainObject(artifact)) {
        errors.push({ code: 'INVALID_ARTIFACT', path: base, message: 'Artifact must be an object.' });
        return;
      }

      for (const key of Object.keys(artifact)) {
        if (!ALLOWED_ARTIFACT_KEYS.has(key)) {
          errors.push({
            code: 'UNKNOWN_ARTIFACT_FIELD',
            path: `${base}.${key}`,
            message: `Unexpected artifact field "${key}" rejected by closed schema.`,
          });
        }
      }

      if (typeof artifact.path !== 'string' || artifact.path.length === 0 || artifact.path.includes('..') || artifact.path.startsWith('/')) {
        errors.push({
          code: 'INVALID_ARTIFACT_PATH',
          path: `${base}.path`,
          message: 'Artifact path must be a non-empty relative path without "..".',
        });
      } else if (seenPaths.has(artifact.path)) {
        errors.push({
          code: 'DUPLICATE_ARTIFACT_PATH',
          path: `${base}.path`,
          message: `Duplicate artifact path "${artifact.path}".`,
        });
      } else {
        seenPaths.add(artifact.path);
      }

      if (typeof artifact.media_type !== 'string' || !artifact.media_type.includes('/')) {
        errors.push({
          code: 'INVALID_MEDIA_TYPE',
          path: `${base}.media_type`,
          message: 'media_type must be a valid MIME-like string.',
        });
      }

      if (typeof artifact.content_utf8 !== 'string') {
        errors.push({
          code: 'MISSING_CONTENT',
          path: `${base}.content_utf8`,
          message: 'content_utf8 must be a string.',
        });
        return;
      }

      const actualBytes = Buffer.byteLength(artifact.content_utf8, 'utf8');
      if (artifact.byte_length !== actualBytes) {
        errors.push({
          code: 'BYTE_LENGTH_MISMATCH',
          path: `${base}.byte_length`,
          message: `Expected byte_length ${artifact.byte_length}, computed ${actualBytes}.`,
        });
      }

      const actualHash = sha256Hex(artifact.content_utf8);
      if (typeof artifact.sha256 !== 'string' || artifact.sha256.toLowerCase() !== actualHash) {
        errors.push({
          code: 'HASH_MISMATCH',
          path: `${base}.sha256`,
          message: `Expected sha256 ${artifact.sha256}, computed ${actualHash}.`,
        });
      }

      // Redaction & secret scan (secrets always fail closed; PII fails when required).
      for (const pattern of SECRET_AND_PII_PATTERNS) {
        const isPii = pattern.id === 'email_raw' || pattern.id === 'us_phone_raw' || pattern.id === 'ssn_like';
        if (pattern.id === 'email_raw' && allowEmail && !redactionRequired) {
          continue;
        }
        if (pattern.regex.test(artifact.content_utf8)) {
          if (!isPii || redactionRequired || pattern.id === 'ssn_like') {
            errors.push({
              code: isPii ? 'REDACTION_LEAK' : 'SECRET_LEAK',
              path: `${base}.content_utf8`,
              message: `Detected disallowed ${pattern.id} pattern in artifact content.`,
            });
          } else {
            findings.push({
              code: 'PII_ADVISORY',
              path: `${base}.content_utf8`,
              message: `Found ${pattern.id} pattern (redaction not required by bundle policy).`,
            });
          }
        }
      }
    });
  }

  // Deterministic ordering of errors & findings
  errors.sort((a, b) => a.path.localeCompare(b.path) || a.code.localeCompare(b.code));
  findings.sort((a, b) => a.path.localeCompare(b.path) || a.code.localeCompare(b.code));

  return {
    ok: errors.length === 0,
    schema_version: typeof schemaVersion === 'string' ? schemaVersion : null,
    bundle_id: typeof bundle.bundle_id === 'string' ? bundle.bundle_id : null,
    artifact_count: Array.isArray(bundle.artifacts) ? bundle.artifacts.length : 0,
    errors,
    findings,
  };
}

function runCli() {
  const args = process.argv.slice(2);
  const jsonFlag = args.includes('--json');
  const fileArg = args.find((arg) => !arg.startsWith('--'));

  if (!fileArg) {
    console.error('Usage: node scripts/verify-artifact-bundle.mjs <bundle.json> [--json]');
    process.exit(2);
  }

  let parsed;
  try {
    const raw = readFileSync(resolve(fileArg), 'utf8');
    parsed = JSON.parse(raw);
  } catch (err) {
    console.error(`Failed to read or parse JSON bundle: ${err.message}`);
    process.exit(2);
  }

  const result = verifyArtifactBundle(parsed);
  if (jsonFlag) {
    console.log(JSON.stringify(result, null, 2));
  } else {
    const status = result.ok ? 'PASS' : 'FAIL';
    console.log(`[${status}] bundle=${result.bundle_id ?? 'unknown'} schema=${result.schema_version ?? 'unknown'} artifacts=${result.artifact_count} errors=${result.errors.length}`);
    for (const err of result.errors) {
      console.error(`  ERROR ${err.code} @ ${err.path}: ${err.message}`);
    }
    for (const finding of result.findings) {
      console.log(`  WARN  ${finding.code} @ ${finding.path}: ${finding.message}`);
    }
  }

  process.exit(result.ok ? 0 : 1);
}

if (import.meta.url === `file://${resolve(process.argv[1] ?? '')}`) {
  runCli();
}
