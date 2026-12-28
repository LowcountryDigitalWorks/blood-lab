import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildEvidencePackPdf } from './render-evidence-pack.mjs';
import { validateFixtureFile } from './validate-evidence-pack.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const RUNS = 3;
const BASELINE_PATH = join(__dirname, 'fixtures/evidence-pack-baseline.json');
function loadBloodpdfVersion() {
  const pkg = JSON.parse(readFileSync(join(__dirname, 'node_modules/bloodpdf/package.json'), 'utf8'));
  return pkg.version;
}

function stableWarnings(warnings) {
  return JSON.stringify(warnings ?? []);
}

const bloodpdfVersion = loadBloodpdfVersion();
if (bloodpdfVersion !== '1.1.0') {
  console.error('SHADOW_FAIL: expected bloodpdf@1.1.0, found ' + bloodpdfVersion);
  process.exit(1);
}

validateFixtureFile();
const baseline = JSON.parse(readFileSync(BASELINE_PATH, 'utf8'));
const runs = [];
for (let i = 0; i < RUNS; i++) {
  const rendered = await buildEvidencePackPdf();
  runs.push({
    run: i + 1,
    sha256: rendered.sha256,
    pageCount: rendered.pageCount,
    bytes: rendered.pdf.length,
    warnings: rendered.warnings ?? [],
  });
}

const uniqueHashes = new Set(runs.map((run) => run.sha256));
const uniquePages = new Set(runs.map((run) => run.pageCount));
const uniqueWarnings = new Set(runs.map((run) => stableWarnings(run.warnings)));
const observed = runs[0];
const diffs = [];

if (uniqueHashes.size !== 1) {
  diffs.push('non-deterministic SHA-256 across ' + RUNS + ' runs: ' + JSON.stringify(runs.map((run) => run.sha256)));
}
if (uniquePages.size !== 1) {
  diffs.push('non-deterministic page count across ' + RUNS + ' runs: ' + JSON.stringify(runs.map((run) => run.pageCount)));
}
if (uniqueWarnings.size !== 1) {
  diffs.push('non-deterministic warnings across ' + RUNS + ' runs');
}
if (baseline.bloodpdf !== '1.1.0') {
  diffs.push('baseline bloodpdf pin is ' + baseline.bloodpdf + ', expected 1.1.0');
}
if (observed.sha256 !== baseline.sha256) {
  diffs.push('SHA-256 drift: observed ' + observed.sha256 + ' baseline ' + baseline.sha256);
}
if (observed.pageCount !== baseline.pageCount) {
  diffs.push('page count drift: observed ' + observed.pageCount + ' baseline ' + baseline.pageCount);
}
if (stableWarnings(observed.warnings) !== stableWarnings(baseline.warnings)) {
  diffs.push('warnings drift: observed ' + stableWarnings(observed.warnings) + ' baseline ' + stableWarnings(baseline.warnings));
}

const report = {
  job: 'bloodpdf-1.1.0-shadow-comparison',
  bloodpdf: bloodpdfVersion,
  fonts: ['DejaVuSans.ttf', 'DejaVuSans-Bold.ttf'],
  runs: RUNS,
  deterministic: uniqueHashes.size === 1 && uniquePages.size === 1 && uniqueWarnings.size === 1,
  observed: {
    sha256: observed.sha256,
    pageCount: observed.pageCount,
    bytes: observed.bytes,
    warnings: observed.warnings,
  },
  baseline: {
    sha256: baseline.sha256,
    pageCount: baseline.pageCount,
    warnings: baseline.warnings,
  },
  match: diffs.length === 0,
  diffs,
};

console.log(JSON.stringify(report, null, 2));
if (diffs.length) {
  console.error('SHADOW_DIFF: ' + diffs.join(' | '));
  process.exit(1);
}
console.log('SHADOW_OK: 3x bloodpdf@1.1.0 renders match baseline SHA-256, page count, and warnings');
