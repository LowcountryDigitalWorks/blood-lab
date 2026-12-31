import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { diffArtifactBundles, sha256Hex } from '../scripts/diff-artifact-bundles.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const packDir = join(__dirname, '..', 'examples', 'contract-diff-audit-pack');

function load(name) {
  return JSON.parse(readFileSync(join(packDir, name), 'utf8'));
}

test('clean before/after bundle diff reports added/modified/unchanged with zero regressions', () => {
  const result = diffArtifactBundles(load('before-bundle.json'), load('after-bundle-clean.json'));
  assert.equal(result.ok, true);
  assert.equal(result.schema_drift, false);
  assert.deepEqual(result.added, ['changelog.txt']);
  assert.deepEqual(result.removed, []);
  assert.deepEqual(result.modified, ['metrics.json']);
  assert.deepEqual(result.unchanged, ['summary.txt']);
  assert.equal(result.blocking_findings.length, 0);
});

test('regression bundle diff catches schema drift, policy downgrade, hash mismatch, and redaction regression', () => {
  const result = diffArtifactBundles(load('before-bundle.json'), load('after-bundle-regression.json'));
  assert.equal(result.ok, false);
  assert.equal(result.schema_drift, true);
  const codes = new Set(result.blocking_findings.map((f) => f.code));
  assert.ok(codes.has('SCHEMA_DRIFT'));
  assert.ok(codes.has('REDACTION_POLICY_DOWNGRADE'));
  assert.ok(codes.has('HASH_MISMATCH'));
  assert.ok(codes.has('REDACTION_REGRESSION'));
});

test('detects synthetic secret-like token regression without storing literal tokens', () => {
  const contentBefore = 'status=ok\n';
  const synthetic = ['ghp', '_'].join('') + 'Q'.repeat(24);
  const contentAfter = `status=ok\nkey=${synthetic}\n`;
  const result = diffArtifactBundles(
    {
      schema_version: 'ldw.artifact-bundle.v1',
      bundle_id: 'b-1',
      redaction_policy: { require_redacted: true },
      artifacts: [{ path: 'a.txt', content_utf8: contentBefore, byte_length: Buffer.byteLength(contentBefore), sha256: sha256Hex(contentBefore) }],
    },
    {
      schema_version: 'ldw.artifact-bundle.v1',
      bundle_id: 'b-2',
      redaction_policy: { require_redacted: true },
      artifacts: [{ path: 'a.txt', content_utf8: contentAfter, byte_length: Buffer.byteLength(contentAfter), sha256: sha256Hex(contentAfter) }],
    },
  );
  assert.equal(result.ok, false);
  assert.ok(result.blocking_findings.some((f) => f.code === 'SECRET_LEAK'));
});
