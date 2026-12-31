import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { sha256Hex, verifyArtifactBundle } from '../scripts/verify-artifact-bundle.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const fixtureDir = join(__dirname, '..', 'verifier-fixtures');

function loadFixture(name) {
  return JSON.parse(readFileSync(join(fixtureDir, name), 'utf8'));
}

test('valid-bundle.json passes all deterministic checks', () => {
  const bundle = loadFixture('valid-bundle.json');
  const result = verifyArtifactBundle(bundle);
  assert.equal(result.ok, true);
  assert.equal(result.errors.length, 0);
  assert.equal(result.artifact_count, 2);
});

test('tampered-bundle.json fails closed on SHA-256 and byte_length mismatch', () => {
  const bundle = loadFixture('tampered-bundle.json');
  const result = verifyArtifactBundle(bundle);
  assert.equal(result.ok, false);
  const codes = result.errors.map((e) => e.code);
  assert.ok(codes.includes('HASH_MISMATCH'));
  assert.ok(codes.includes('BYTE_LENGTH_MISMATCH'));
});

test('redaction-leak-bundle.json fails closed on unredacted PII patterns', () => {
  const bundle = loadFixture('redaction-leak-bundle.json');
  const result = verifyArtifactBundle(bundle);
  assert.equal(result.ok, false);
  const codes = result.errors.map((e) => e.code);
  assert.ok(codes.includes('REDACTION_LEAK'));
  assert.equal(result.errors.length, 3);
});

test('fails closed on synthetic secret-like token pattern without storing literal tokens', () => {
  const synthetic = ['ghp', '_'].join('') + 'Z'.repeat(24);
  const content = `token=${synthetic}\n`;
  const result = verifyArtifactBundle({
    schema_version: 'ldw.artifact-bundle.v1',
    bundle_id: 'ldw-test-secret-01',
    generated_at: '2026-12-30T05:00:00Z',
    producer: 'blood-lab-test',
    classification: 'internal',
    artifacts: [
      {
        path: 'sample.txt',
        media_type: 'text/plain',
        content_utf8: content,
        byte_length: Buffer.byteLength(content, 'utf8'),
        sha256: sha256Hex(content),
      },
    ],
  });
  assert.equal(result.ok, false);
  assert.ok(result.errors.some((e) => e.code === 'SECRET_LEAK'));
});

test('closed schema rejects unknown top-level and artifact fields', () => {
  const content = 'ok\n';
  const result = verifyArtifactBundle({
    schema_version: 'ldw.artifact-bundle.v1',
    bundle_id: 'ldw-test-unknown-01',
    generated_at: '2026-12-30T05:00:00Z',
    producer: 'blood-lab-test',
    classification: 'internal',
    extra_field: true,
    artifacts: [
      {
        path: 'report.txt',
        media_type: 'text/plain',
        content_utf8: content,
        byte_length: Buffer.byteLength(content, 'utf8'),
        sha256: sha256Hex(content),
        unexpected: 'nope',
      },
    ],
  });
  assert.equal(result.ok, false);
  const codes = result.errors.map((e) => e.code);
  assert.ok(codes.includes('UNKNOWN_FIELD'));
  assert.ok(codes.includes('UNKNOWN_ARTIFACT_FIELD'));
});

test('rejects path traversal and duplicate artifact paths', () => {
  const content = 'x';
  const hash = sha256Hex(content);
  const result = verifyArtifactBundle({
    schema_version: 'ldw.artifact-bundle.v1',
    bundle_id: 'ldw-test-path-01',
    generated_at: '2026-12-30T05:00:00Z',
    producer: 'blood-lab-test',
    classification: 'internal',
    artifacts: [
      { path: '../secret.txt', media_type: 'text/plain', content_utf8: content, byte_length: 1, sha256: hash },
      { path: 'dup.txt', media_type: 'text/plain', content_utf8: content, byte_length: 1, sha256: hash },
      { path: 'dup.txt', media_type: 'text/plain', content_utf8: content, byte_length: 1, sha256: hash },
    ],
  });
  assert.equal(result.ok, false);
  const codes = result.errors.map((e) => e.code);
  assert.ok(codes.includes('INVALID_ARTIFACT_PATH'));
  assert.ok(codes.includes('DUPLICATE_ARTIFACT_PATH'));
});
