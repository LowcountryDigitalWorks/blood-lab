import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { createEngine } from 'bloodpdf';

const __dirname = dirname(fileURLToPath(import.meta.url));

function esc(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function severityClass(sev) {
  if (sev === 'pass' || sev === 'complete' || sev === 'done') return 'badge-pass';
  if (sev === 'warn' || sev === 'partial' || sev === 'high') return 'badge-warn';
  return 'badge-info';
}

export function renderEvidencePackHtml(pack) {
  const coverageRows = pack.source_coverage
    .map(
      (c) =>
        '<tr>' +
        '<td>' + esc(c.source) + '</td>' +
        '<td class="' + severityClass(c.status) + '">' + esc(c.status.toUpperCase()) + '</td>' +
        '<td class="num">' + esc(c.coverage_pct) + '%</td>' +
        '<td>' + esc(c.note) + '</td>' +
        '</tr>'
    )
    .join('\n');

  const obsRows = pack.observations
    .map(
      (o) =>
        '<tr>' +
        '<td><strong>' + esc(o.id) + '</strong></td>' +
        '<td>' + esc(o.category) + '</td>' +
        '<td class="' + severityClass(o.severity) + '">' + esc(o.severity.toUpperCase()) + '</td>' +
        '<td>' + esc(o.summary) + '</td>' +
        '</tr>'
    )
    .join('\n');

  const workRows = pack.work_completed
    .map(
      (w) =>
        '<tr>' +
        '<td><strong>' + esc(w.id) + '</strong></td>' +
        '<td>' + esc(w.date) + '</td>' +
        '<td>' + esc(w.title) + '</td>' +
        '<td class="' + severityClass(w.status) + '">' + esc(w.status.toUpperCase()) + '</td>' +
        '</tr>'
    )
    .join('\n');

  const openRows = pack.open_items
    .map(
      (i) =>
        '<tr>' +
        '<td><strong>' + esc(i.id) + '</strong></td>' +
        '<td>' + esc(i.owner) + '</td>' +
        '<td>' + esc(i.priority) + '</td>' +
        '<td>' + esc(i.summary) + '</td>' +
        '</tr>'
    )
    .join('\n');

  const recRows = pack.recommendation_candidates
    .map(
      (r) =>
        '<tr>' +
        '<td><strong>' + esc(r.id) + '</strong></td>' +
        '<td class="' + severityClass(r.impact) + '">' + esc(r.impact.toUpperCase()) + '</td>' +
        '<td>' + esc(r.effort) + '</td>' +
        '<td>' + esc(r.summary) + '</td>' +
        '</tr>'
    )
    .join('\n');

  const decRows = pack.decisions_required
    .map(
      (d) =>
        '<tr>' +
        '<td><strong>' + esc(d.id) + '</strong></td>' +
        '<td>' + esc(d.due) + '</td>' +
        '<td>' + esc(d.prompt) + '</td>' +
        '</tr>'
    )
    .join('\n');

  const nextItems = pack.planned_next_period.map((item) => '<li>' + esc(item) + '</li>').join('\n');

  const refRows = pack.evidence_refs
    .map(
      (e) =>
        '<tr>' +
        '<td><strong>' + esc(e.ref_id) + '</strong></td>' +
        '<td>' + esc(e.artifact) + '</td>' +
        '<td><code>' + esc(e.sha256_prefix) + '</code></td>' +
        '</tr>'
    )
    .join('\n');

  return [
    '<!DOCTYPE html>',
    '<html lang="en"><head><meta charset="utf-8"><title>' + esc(pack.client_display_name) + ' Evidence Pack</title></head><body>',
    '<div class="header">',
    '  <div><div class="brand">Lowcountry Digital Works</div><div class="brand-sub">Client Report Evidence Pack Prototype · ' + esc(pack.schema_version) + '</div></div>',
    '  <div class="doc-meta"><div class="doc-title">' + esc(pack.client_display_name) + '</div><div class="doc-sub">Report ID: ' + esc(pack.report_id) + ' · Period: ' + esc(pack.report_period.start) + ' to ' + esc(pack.report_period.end) + '</div></div>',
    '</div>',
    '<table class="meta-grid"><tbody>',
    '  <tr><td class="meta-label">Client Ref</td><td>' + esc(pack.client_ref) + '</td><td class="meta-label">Site</td><td>' + esc(pack.site_ref) + '</td></tr>',
    '  <tr><td class="meta-label">Report Type</td><td>' + esc(pack.report_type) + '</td><td class="meta-label">Generated (UTC)</td><td>' + esc(pack.generated_at) + '</td></tr>',
    '  <tr><td class="meta-label">Services</td><td colspan="3">' + esc(pack.contracted_services.join(' · ')) + '</td></tr>',
    '</tbody></table>',
    '<h2>1. Source Coverage</h2>',
    '<table class="data"><thead><tr><th>Source</th><th>Status</th><th class="num">Coverage</th><th>Notes</th></tr></thead><tbody>' + coverageRows + '</tbody></table>',
    '<h2>2. Observations</h2>',
    '<table class="data"><thead><tr><th>ID</th><th>Category</th><th>Severity</th><th>Summary</th></tr></thead><tbody>' + obsRows + '</tbody></table>',
    '<h2>3. Work Completed</h2>',
    '<table class="data"><thead><tr><th>ID</th><th>Date</th><th>Activity</th><th>Status</th></tr></thead><tbody>' + workRows + '</tbody></table>',
    '<h2>4. Open Items &amp; Recommendations</h2>',
    '<table class="data"><thead><tr><th>ID</th><th>Owner</th><th>Priority</th><th>Open Item</th></tr></thead><tbody>' + openRows + '</tbody></table>',
    '<table class="data"><thead><tr><th>ID</th><th>Impact</th><th>Effort</th><th>Recommendation Candidate</th></tr></thead><tbody>' + recRows + '</tbody></table>',
    '<h2>5. Decisions Required</h2>',
    '<table class="data"><thead><tr><th>ID</th><th>Target Date</th><th>Decision Prompt</th></tr></thead><tbody>' + decRows + '</tbody></table>',
    '<h2>6. Planned Next Period</h2>',
    '<ul class="compact">' + nextItems + '</ul>',
    '<h2>7. Evidence Artifact References</h2>',
    '<table class="data"><thead><tr><th>Ref</th><th>Artifact</th><th>SHA-256 Prefix</th></tr></thead><tbody>' + refRows + '</tbody></table>',
    '<div class="disclaimer"><strong>Non-production synthetic lab artifact:</strong> ' + esc(pack.reporting_contract.synthetic_disclaimer) + ' Rendered deterministically with bloodpdf (WebAssembly) and bundled DejaVu Sans fonts; output has no PDF/UA accessibility tags.</div>',
    '<footer><span>Lowcountry Digital Works LLC · Beaufort, SC area</span><span>bloodpdf evidence-pack prototype (MIT lab)</span></footer>',
    '</body></html>',
  ].join('\n');
}

export async function buildEvidencePackPdf() {
  const pack = JSON.parse(readFileSync(join(__dirname, 'fixtures/evidence-pack-synthetic.json'), 'utf8'));
  const css = readFileSync(join(__dirname, 'evidence-pack.css'), 'utf8');
  const html = renderEvidencePackHtml(pack);
  const engine = await createEngine();
  try {
    engine.registerFont({ family: 'DejaVu Sans', weight: 400, data: readFileSync(join(__dirname, 'fonts/DejaVuSans.ttf')) });
    engine.registerFont({ family: 'DejaVu Sans', weight: 700, data: readFileSync(join(__dirname, 'fonts/DejaVuSans-Bold.ttf')) });
    const result = engine.renderDetailed(html, { css, pageSize: 'Letter', margin: '16mm' });
    const sha256 = createHash('sha256').update(result.pdf).digest('hex');
    return { pdf: result.pdf, pageCount: result.pageCount, renderMs: +Number(result.renderMs).toFixed(2), warnings: result.warnings, sha256 };
  } finally {
    engine.dispose();
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const out = await buildEvidencePackPdf();
  writeFileSync(join(__dirname, 'evidence-pack-synthetic.pdf'), out.pdf);
  console.log(JSON.stringify({
    file: 'evidence-pack-synthetic.pdf',
    bytes: out.pdf.length,
    pageCount: out.pageCount,
    renderMs: out.renderMs,
    warnings: out.warnings,
    sha256: out.sha256,
  }));
}
