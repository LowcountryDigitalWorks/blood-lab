import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { contrastRatio, verifyA11yFixture } from '../scripts/verify-a11y-conformance.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const fixtureDir = join(__dirname, '..', 'a11y-fixtures');

function loadFixture(name) {
  return JSON.parse(readFileSync(join(fixtureDir, name), 'utf8'));
}

test('web-pass.json passes all WCAG 2.2 AA checks with zero errors or warnings', () => {
  const result = verifyA11yFixture(loadFixture('web-pass.json'));
  assert.equal(result.ok, true);
  assert.equal(result.error_count, 0);
  assert.equal(result.warning_count, 0);
});

test('web-fail.json catches lang, title, landmark, heading skip, label, alt, table scope, contrast, and focus', () => {
  const result = verifyA11yFixture(loadFixture('web-fail.json'));
  assert.equal(result.ok, false);
  const ids = new Set(result.violations.map((v) => v.rule_id));
  for (const expected of ['BB-A11Y-001', 'BB-A11Y-002', 'BB-A11Y-003', 'BB-A11Y-004', 'BB-A11Y-005', 'BB-A11Y-006', 'BB-A11Y-007']) {
    assert.ok(ids.has(expected), `Expected violation ${expected}`);
  }
  assert.equal(result.error_count, 8);
  assert.equal(result.warning_count, 1);
});

test('pdfua-pass.json passes all PDF/UA (ISO 14289-1) checks', () => {
  const result = verifyA11yFixture(loadFixture('pdfua-pass.json'));
  assert.equal(result.ok, true);
  assert.equal(result.error_count, 0);
  assert.equal(result.warning_count, 0);
});

test('pdfua-fail.json catches unmarked, lang, title, DisplayDocTitle, bookmarks, reading order, Figure alt, Table headers, and ToUnicode', () => {
  const result = verifyA11yFixture(loadFixture('pdfua-fail.json'));
  assert.equal(result.ok, false);
  const ids = new Set(result.violations.map((v) => v.rule_id));
  for (const expected of ['BP-PDFUA-001', 'BP-PDFUA-002', 'BP-PDFUA-003', 'BP-PDFUA-004', 'BP-PDFUA-005', 'BP-PDFUA-006', 'BP-PDFUA-007', 'BP-PDFUA-008']) {
    assert.ok(ids.has(expected), `Expected violation ${expected}`);
  }
  assert.equal(result.error_count, 9);
});

test('contrastRatio computes expected WCAG ratios', () => {
  const bw = contrastRatio('#000000', '#FFFFFF');
  assert.ok(bw > 20.9 && bw < 21.1);
  assert.equal(contrastRatio('invalid', '#FFFFFF'), null);
});

test('rejects unsupported target_type cleanly', () => {
  const result = verifyA11yFixture({ fixture_id: 'bad-01', target_type: 'unknown_tree' });
  assert.equal(result.ok, false);
  assert.equal(result.violations[0].rule_id, 'UNSUPPORTED_TARGET');
});
