#!/usr/bin/env node
/**
 * Zero-dependency Node 18+ accessibility conformance harness (LDW-45).
 *
 * Evaluates synthetic accessibility-tree (WCAG 2.2 AA) and PDF tag-tree
 * (PDF/UA ISO 14289-1) JSON snapshots deterministically.
 *
 * Usage:
 *   node scripts/verify-a11y-conformance.mjs <fixture.json> [--json]
 * Exit codes:
 *   0 = PASS (no error-severity violations)
 *   1 = FAIL (one or more error-severity violations)
 *   2 = USAGE (missing/unreadable/invalid input)
 */

import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

function parseHexColor(hex) {
  if (typeof hex !== 'string') return null;
  const cleaned = hex.trim().replace(/^#/, '');
  if (!/^[0-9a-fA-F]{6}$/.test(cleaned)) return null;
  return [
    parseInt(cleaned.slice(0, 2), 16) / 255,
    parseInt(cleaned.slice(2, 4), 16) / 255,
    parseInt(cleaned.slice(4, 6), 16) / 255,
  ];
}

function relativeLuminance(rgb) {
  const linear = rgb.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
}

export function contrastRatio(fgHex, bgHex) {
  const fg = parseHexColor(fgHex);
  const bg = parseHexColor(bgHex);
  if (!fg || !bg) return null;
  const l1 = relativeLuminance(fg);
  const l2 = relativeLuminance(bg);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

function isBcp47(lang) {
  return typeof lang === 'string' && /^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})*$/.test(lang.trim());
}

/**
 * Evaluate a WCAG 2.2 AA web accessibility-tree fixture.
 */
export function verifyWebA11y(doc) {
  const violations = [];
  const add = (rule_id, criterion, severity, path, message) => {
    violations.push({ rule_id, criterion, severity, path, message });
  };

  if (!isBcp47(doc.lang)) {
    add('BB-A11Y-001', 'WCAG 3.1.1', 'error', '$.lang', 'Root lang attribute is missing or not valid BCP 47.');
  }
  if (typeof doc.title !== 'string' || doc.title.trim().length === 0) {
    add('BB-A11Y-001', 'WCAG 2.4.2', 'error', '$.title', 'Document title is missing or empty.');
  }

  const landmarks = Array.isArray(doc.landmarks) ? doc.landmarks : [];
  if (!landmarks.includes('main')) {
    add('BB-A11Y-002', 'WCAG 1.3.1', 'error', '$.landmarks', 'Missing required "main" landmark role.');
  }

  const headings = Array.isArray(doc.headings) ? doc.headings : [];
  const h1Count = headings.filter((h) => h.level === 1).length;
  if (h1Count === 0) {
    add('BB-A11Y-002', 'WCAG 1.3.1', 'error', '$.headings', 'Missing top-level h1 heading.');
  } else if (h1Count > 1) {
    add('BB-A11Y-002', 'WCAG 1.3.1', 'warning', '$.headings', `Found ${h1Count} h1 headings; expected 1.`);
  }
  for (let i = 1; i < headings.length; i += 1) {
    const prev = headings[i - 1].level;
    const curr = headings[i].level;
    if (curr > prev + 1) {
      add(
        'BB-A11Y-002',
        'WCAG 1.3.1',
        'error',
        `$.headings[${i}]`,
        `Skipped heading level from h${prev} to h${curr}.`,
      );
    }
  }

  const forms = Array.isArray(doc.form_controls) ? doc.form_controls : [];
  forms.forEach((ctrl, idx) => {
    const hasLabel = (typeof ctrl.label === 'string' && ctrl.label.trim().length > 0)
      || (typeof ctrl.aria_label === 'string' && ctrl.aria_label.trim().length > 0);
    if (!hasLabel) {
      add('BB-A11Y-003', 'WCAG 1.3.1 / 4.1.2', 'error', `$.form_controls[${idx}]`, `Form control "${ctrl.id ?? idx}" lacks a programmatic label or aria_label.`);
    }
  });

  const images = Array.isArray(doc.images) ? doc.images : [];
  images.forEach((img, idx) => {
    const decorative = img.role === 'presentation' || img.role === 'none';
    const hasAlt = typeof img.alt === 'string';
    if (!hasAlt && !decorative) {
      add('BB-A11Y-004', 'WCAG 1.1.1', 'error', `$.images[${idx}]`, `Image "${img.src ?? idx}" is missing an alt attribute.`);
    } else if (hasAlt && img.alt.trim().length === 0 && !decorative) {
      add('BB-A11Y-004', 'WCAG 1.1.1', 'error', `$.images[${idx}]`, `Non-decorative image "${img.src ?? idx}" has empty alt text.`);
    }
  });

  const tables = Array.isArray(doc.tables) ? doc.tables : [];
  tables.forEach((tbl, idx) => {
    const headers = Array.isArray(tbl.headers) ? tbl.headers : [];
    if (headers.length === 0) {
      add('BB-A11Y-007', 'WCAG 1.3.1', 'error', `$.tables[${idx}].headers`, 'Data table must define header cells (th).');
    } else {
      headers.forEach((th, hIdx) => {
        if (!['col', 'row', 'colgroup', 'rowgroup'].includes(th.scope)) {
          add('BB-A11Y-007', 'WCAG 1.3.1', 'error', `$.tables[${idx}].headers[${hIdx}].scope`, `Table header "${th.text ?? hIdx}" is missing a valid scope attribute.`);
        }
      });
    }
  });

  if (doc.focus_visible === false) {
    add('BB-A11Y-005', 'WCAG 2.4.7', 'warning', '$.focus_visible', 'Keyboard focus indicator is suppressed or missing.');
  }

  const textSamples = Array.isArray(doc.text_contrast_samples) ? doc.text_contrast_samples : [];
  textSamples.forEach((sample, idx) => {
    const ratio = contrastRatio(sample.fg, sample.bg);
    if (ratio === null) {
      add('BB-A11Y-006', 'WCAG 1.4.3', 'error', `$.text_contrast_samples[${idx}]`, 'Invalid foreground/background hex colors.');
      return;
    }
    const min = sample.large_text === true ? 3.0 : 4.5;
    if (ratio < min) {
      add(
        'BB-A11Y-006',
        'WCAG 1.4.3',
        'error',
        `$.text_contrast_samples[${idx}]`,
        `Contrast ratio ${ratio.toFixed(2)}:1 is below required ${min.toFixed(1)}:1.`,
      );
    }
  });

  return violations;
}

/**
 * Evaluate a PDF/UA (ISO 14289-1) tag-tree fixture.
 */
export function verifyPdfUa(doc) {
  const violations = [];
  const add = (rule_id, criterion, severity, path, message) => {
    violations.push({ rule_id, criterion, severity, path, message });
  };

  if (!doc.mark_info || doc.mark_info.marked !== true) {
    add('BP-PDFUA-001', 'ISO 14289-1 7.1', 'error', '$.mark_info.marked', 'PDF catalog must set /MarkInfo << /Marked true >>.');
  }

  const structTree = Array.isArray(doc.struct_tree) ? doc.struct_tree : [];
  if (structTree.length === 0) {
    add('BP-PDFUA-001', 'ISO 14289-1 7.1', 'error', '$.struct_tree', 'Missing or empty /StructTreeRoot.');
  }

  if (!isBcp47(doc.lang)) {
    add('BP-PDFUA-002', 'ISO 14289-1 7.2', 'error', '$.lang', 'PDF catalog /Lang is missing or not valid BCP 47.');
  }

  if (typeof doc.title !== 'string' || doc.title.trim().length === 0) {
    add('BP-PDFUA-003', 'ISO 14289-1 7.1', 'error', '$.title', 'Missing XMP dc:title metadata.');
  }
  if (doc.display_doc_title !== true) {
    add('BP-PDFUA-003', 'ISO 14289-1 7.1', 'error', '$.display_doc_title', 'ViewerPreferences /DisplayDocTitle must be true.');
  }

  // Reading order monotonicity check
  let lastOrder = -Infinity;
  structTree.forEach((node, idx) => {
    if (typeof node.reading_order === 'number') {
      if (node.reading_order <= lastOrder) {
        add(
          'BP-PDFUA-007',
          'ISO 14289-1 7.1',
          'error',
          `$.struct_tree[${idx}].reading_order`,
          `Non-monotonic reading_order ${node.reading_order} after ${lastOrder}.`,
        );
      }
      lastOrder = node.reading_order;
    } else {
      add('BP-PDFUA-007', 'ISO 14289-1 7.1', 'error', `$.struct_tree[${idx}].reading_order`, 'Structure node missing numeric reading_order.');
    }

    if (node.tag === 'Figure' && (typeof node.alt !== 'string' || node.alt.trim().length === 0)) {
      add('BP-PDFUA-004', 'ISO 14289-1 7.3', 'error', `$.struct_tree[${idx}].alt`, 'Figure tag must include non-empty /Alt description.');
    }

    if (node.tag === 'Table') {
      const headers = Array.isArray(node.headers) ? node.headers : [];
      if (headers.length === 0) {
        add('BP-PDFUA-005', 'ISO 14289-1 7.5', 'error', `$.struct_tree[${idx}].headers`, 'Table tag must include TH header cells.');
      } else {
        headers.forEach((th, hIdx) => {
          if (!['Column', 'Row', 'Both'].includes(th.scope)) {
            add('BP-PDFUA-005', 'ISO 14289-1 7.5', 'error', `$.struct_tree[${idx}].headers[${hIdx}].scope`, 'Table TH cell missing valid PDF /Scope.');
          }
        });
      }
    }
  });

  const pageCount = typeof doc.page_count === 'number' ? doc.page_count : 1;
  const bookmarks = Array.isArray(doc.bookmarks) ? doc.bookmarks : [];
  if (pageCount > 1 && bookmarks.length === 0) {
    add('BP-PDFUA-008', 'ISO 14289-1 7.1 / WCAG 2.4.5', 'error', '$.bookmarks', 'Multi-page PDF must include a bookmark outline.');
  }

  const fonts = Array.isArray(doc.fonts) ? doc.fonts : [];
  fonts.forEach((font, idx) => {
    if (font.to_unicode !== true) {
      add('BP-PDFUA-006', 'ISO 14289-1 7.21.4', 'error', `$.fonts[${idx}].to_unicode`, `Font "${font.name ?? idx}" lacks /ToUnicode CMap.`);
    }
  });

  return violations;
}

export function verifyA11yFixture(fixture) {
  if (!fixture || typeof fixture !== 'object' || Array.isArray(fixture)) {
    return {
      ok: false,
      target_type: null,
      fixture_id: null,
      error_count: 1,
      warning_count: 0,
      violations: [{ rule_id: 'INVALID_FIXTURE', criterion: 'schema', severity: 'error', path: '$', message: 'Fixture root must be a JSON object.' }],
    };
  }

  let violations;
  if (fixture.target_type === 'web_a11y_tree') {
    violations = verifyWebA11y(fixture);
  } else if (fixture.target_type === 'pdf_tag_tree') {
    violations = verifyPdfUa(fixture);
  } else {
    return {
      ok: false,
      target_type: fixture.target_type ?? null,
      fixture_id: fixture.fixture_id ?? null,
      error_count: 1,
      warning_count: 0,
      violations: [{
        rule_id: 'UNSUPPORTED_TARGET',
        criterion: 'schema',
        severity: 'error',
        path: '$.target_type',
        message: `Unsupported target_type: ${JSON.stringify(fixture.target_type)}. Expected "web_a11y_tree" or "pdf_tag_tree".`,
      }],
    };
  }

  violations.sort((a, b) => a.rule_id.localeCompare(b.rule_id) || a.path.localeCompare(b.path));
  const errorCount = violations.filter((v) => v.severity === 'error').length;
  const warningCount = violations.filter((v) => v.severity === 'warning').length;

  return {
    ok: errorCount === 0,
    target_type: fixture.target_type,
    fixture_id: typeof fixture.fixture_id === 'string' ? fixture.fixture_id : null,
    error_count: errorCount,
    warning_count: warningCount,
    violations,
  };
}

function runCli() {
  const args = process.argv.slice(2);
  const jsonFlag = args.includes('--json');
  const fileArg = args.find((a) => !a.startsWith('--'));

  if (!fileArg) {
    console.error('Usage: node scripts/verify-a11y-conformance.mjs <fixture.json> [--json]');
    process.exit(2);
  }

  let parsed;
  try {
    parsed = JSON.parse(readFileSync(resolve(fileArg), 'utf8'));
  } catch (err) {
    console.error(`Failed to read or parse fixture JSON: ${err.message}`);
    process.exit(2);
  }

  const result = verifyA11yFixture(parsed);
  if (jsonFlag) {
    console.log(JSON.stringify(result, null, 2));
  } else {
    const label = result.ok ? 'PASS' : 'FAIL';
    console.log(`[${label}] fixture=${result.fixture_id ?? 'unknown'} type=${result.target_type ?? 'unknown'} errors=${result.error_count} warnings=${result.warning_count}`);
    for (const v of result.violations) {
      const stream = v.severity === 'error' ? console.error : console.log;
      stream(`  ${v.severity.toUpperCase()} ${v.rule_id} (${v.criterion}) @ ${v.path}: ${v.message}`);
    }
  }

  process.exit(result.ok ? 0 : 1);
}

if (import.meta.url === `file://${resolve(process.argv[1] ?? '')}`) {
  runCli();
}
