#!/usr/bin/env node
/**
 * Zero-dependency Node 18+ Contract-Diff Audit Pack CLI (LDW-45).
 *
 * Compares two artifact bundle manifests (`before.json` vs `after.json`) for:
 *   - Schema drift (`schema_version` mismatch)
 *   - Redaction policy downgrade (`require_redacted: true -> false`)
 *   - Added / removed / modified / unchanged artifacts (deterministic sort)
 *   - SHA-256 & byte-length integrity mismatches
 *   - Newly introduced unredacted PII / secret-like patterns
 *
 * Usage:
 *   node scripts/diff-artifact-bundles.mjs <before.json> <after.json> [--json]
 * Exit codes:
 *   0 = CLEAN (no schema drift, integrity errors, or redaction regressions)
 *   1 = REGRESSION (one or more blocking drift/integrity/redaction findings)
 *   2 = USAGE (missing/unreadable/invalid inputs)
 */

import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const PII_AND_SECRET_PATTERNS = [
  { id: 'github_pat', isSecret: true, regex: /\bghp_[A-Za-z0-9]{20,}\b/ },
  { id: 'aws_access_key', isSecret: true, regex: /\bAKIA[0-9A-Z]{16}\b/ },
  { id: 'private_key_pem', isSecret: true, regex: /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/ },
  { id: 'ssn_like', isSecret: false, regex: /\b\d{3}-\d{2}-\d{4}\b/ },
  { id: 'email_raw', isSecret: false, regex: /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/ },
  { id: 'us_phone_raw', isSecret: false, regex: /(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}(?!\d)/ },
];

export function sha256Hex(content) {
  return createHash('sha256').update(content, 'utf8').digest('hex');
}

function scanLeaks(content) {
  const hits = [];
  for (const pat of PII_AND_SECRET_PATTERNS) {
    if (pat.regex.test(content)) {
      hits.push({ id: pat.id, isSecret: pat.isSecret });
    }
  }
  return hits;
}

function checkIntegrity(bundle, sideLabel, findings) {
  const map = new Map();
  const artifacts = Array.isArray(bundle.artifacts) ? bundle.artifacts : [];
  for (const art of artifacts) {
    if (!art || typeof art.path !== 'string' || typeof art.content_utf8 !== 'string') {
      findings.push({
        code: 'INVALID_ARTIFACT',
        side: sideLabel,
        path: art?.path ?? '(unknown)',
        message: 'Artifact entry missing string path or content_utf8.',
      });
      continue;
    }
    const actualBytes = Buffer.byteLength(art.content_utf8, 'utf8');
    const actualHash = sha256Hex(art.content_utf8);
    if (art.byte_length !== actualBytes) {
      findings.push({
        code: 'BYTE_LENGTH_MISMATCH',
        side: sideLabel,
        path: art.path,
        message: `Declared byte_length ${art.byte_length} != computed ${actualBytes}.`,
      });
    }
    if (typeof art.sha256 !== 'string' || art.sha256.toLowerCase() !== actualHash) {
      findings.push({
        code: 'HASH_MISMATCH',
        side: sideLabel,
        path: art.path,
        message: `Declared sha256 ${art.sha256} != computed ${actualHash}.`,
      });
    }
    map.set(art.path, {
      sha256: actualHash,
      byte_length: actualBytes,
      content_utf8: art.content_utf8,
    });
  }
  return map;
}

export function diffArtifactBundles(beforeBundle, afterBundle) {
  const blockingFindings = [];
  if (!beforeBundle || typeof beforeBundle !== 'object' || !afterBundle || typeof afterBundle !== 'object') {
    return {
      ok: false,
      schema_drift: false,
      added: [],
      removed: [],
      modified: [],
      unchanged: [],
      blocking_findings: [{ code: 'INVALID_INPUT', side: 'both', path: '$', message: 'Both bundles must be JSON objects.' }],
    };
  }

  const schemaDrift = beforeBundle.schema_version !== afterBundle.schema_version;
  if (schemaDrift) {
    blockingFindings.push({
      code: 'SCHEMA_DRIFT',
      side: 'diff',
      path: '$.schema_version',
      message: `Schema changed from "${beforeBundle.schema_version}" to "${afterBundle.schema_version}".`,
    });
  }

  const beforeRedacted = beforeBundle.redaction_policy?.require_redacted === true;
  const afterRedacted = afterBundle.redaction_policy?.require_redacted === true;
  if (beforeRedacted && !afterRedacted) {
    blockingFindings.push({
      code: 'REDACTION_POLICY_DOWNGRADE',
      side: 'after',
      path: '$.redaction_policy.require_redacted',
      message: 'Redaction policy weakened from true to false.',
    });
  }

  const beforeMap = checkIntegrity(beforeBundle, 'before', blockingFindings);
  const afterMap = checkIntegrity(afterBundle, 'after', blockingFindings);

  const allPaths = [...new Set([...beforeMap.keys(), ...afterMap.keys()])].sort();
  const added = [];
  const removed = [];
  const modified = [];
  const unchanged = [];

  for (const p of allPaths) {
    const b = beforeMap.get(p);
    const a = afterMap.get(p);
    if (!b && a) {
      added.push(p);
    } else if (b && !a) {
      removed.push(p);
    } else if (b.sha256 !== a.sha256) {
      modified.push(p);
    } else {
      unchanged.push(p);
    }

    if (a) {
      const leaks = scanLeaks(a.content_utf8);
      for (const leak of leaks) {
        if (leak.isSecret || beforeRedacted || afterRedacted || leak.id === 'ssn_like') {
          blockingFindings.push({
            code: leak.isSecret ? 'SECRET_LEAK' : 'REDACTION_REGRESSION',
            side: 'after',
            path: p,
            message: `Detected ${leak.id} pattern in after artifact "${p}".`,
          });
        }
      }
    }
  }

  blockingFindings.sort((x, y) => x.path.localeCompare(y.path) || x.code.localeCompare(y.code));

  return {
    ok: blockingFindings.length === 0,
    before_bundle_id: beforeBundle.bundle_id ?? null,
    after_bundle_id: afterBundle.bundle_id ?? null,
    schema_drift: schemaDrift,
    added,
    removed,
    modified,
    unchanged,
    blocking_findings: blockingFindings,
  };
}

function runCli() {
  const args = process.argv.slice(2);
  const jsonFlag = args.includes('--json');
  const files = args.filter((a) => !a.startsWith('--'));

  if (files.length !== 2) {
    console.error('Usage: node scripts/diff-artifact-bundles.mjs <before.json> <after.json> [--json]');
    process.exit(2);
  }

  let before;
  let after;
  try {
    before = JSON.parse(readFileSync(resolve(files[0]), 'utf8'));
    after = JSON.parse(readFileSync(resolve(files[1]), 'utf8'));
  } catch (err) {
    console.error(`Failed to read or parse bundle JSON: ${err.message}`);
    process.exit(2);
  }

  const result = diffArtifactBundles(before, after);
  if (jsonFlag) {
    console.log(JSON.stringify(result, null, 2));
  } else {
    const label = result.ok ? 'CLEAN' : 'REGRESSION';
    console.log(
      `[${label}] before=${result.before_bundle_id ?? 'unknown'} after=${result.after_bundle_id ?? 'unknown'} `
      + `added=${result.added.length} removed=${result.removed.length} modified=${result.modified.length} `
      + `unchanged=${result.unchanged.length} findings=${result.blocking_findings.length}`,
    );
    for (const f of result.blocking_findings) {
      console.error(`  ${f.code} (${f.side}) @ ${f.path}: ${f.message}`);
    }
  }

  process.exit(result.ok ? 0 : 1);
}

if (import.meta.url === `file://${resolve(process.argv[1] ?? '')}`) {
  runCli();
}
