import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createEngine } from 'bloodpdf';
import { renderEvidencePackHtml } from './render-evidence-pack.mjs';
import { validateFixtureFile } from './validate-evidence-pack.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const RUNS = 3;

const fontRegular = readFileSync(join(__dirname, 'fonts/DejaVuSans.ttf'));
const fontBold = readFileSync(join(__dirname, 'fonts/DejaVuSans-Bold.ttf'));

async function renderOnce(html, css) {
  const engine = await createEngine();
  try {
    engine.registerFont({ family: 'DejaVu Sans', weight: 400, data: fontRegular });
    engine.registerFont({ family: 'DejaVu Sans', weight: 700, data: fontBold });
    const res = engine.renderDetailed(html, { css, pageSize: 'Letter', margin: '16mm' });
    const sha256 = createHash('sha256').update(res.pdf).digest('hex');
    return { bytes: res.pdf.length, pageCount: res.pageCount, sha256, warnings: res.warnings };
  } finally {
    engine.dispose();
  }
}

async function verifyDoc(name, html, css) {
  const results = [];
  for (let i = 0; i < RUNS; i++) {
    results.push(await renderOnce(html, css));
  }
  const uniqueHashes = new Set(results.map((r) => r.sha256));
  const deterministic = uniqueHashes.size === 1;
  console.log(JSON.stringify({
    document: name,
    runs: RUNS,
    deterministic,
    sha256: results[0].sha256,
    bytes: results[0].bytes,
    pageCount: results[0].pageCount,
    warnings: results[0].warnings,
  }));
  if (!deterministic) {
    console.error('FAIL: non-deterministic SHA-256 for ' + name + ': ' + JSON.stringify(results.map((r) => r.sha256)));
    return false;
  }
  return true;
}

const validation = validateFixtureFile();
console.log(JSON.stringify({ validation: validation.result }));

const sampleHtml = readFileSync(join(__dirname, 'ldw-sample.html'), 'utf8');
const sampleCss = readFileSync(join(__dirname, 'ldw-sample.css'), 'utf8');

const packHtml = renderEvidencePackHtml(validation.pack);
const packCss = readFileSync(join(__dirname, 'evidence-pack.css'), 'utf8');

const okSample = await verifyDoc('ldw-sample', sampleHtml, sampleCss);
const okPack = await verifyDoc('evidence-pack-synthetic', packHtml, packCss);

if (!okSample || !okPack) {
  process.exit(1);
}
console.log('DETERMINISM_OK: all 3x2 renders byte-identical');
