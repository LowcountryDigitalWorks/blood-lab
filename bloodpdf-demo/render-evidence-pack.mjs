import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { createEngine } from 'bloodpdf';
import { validateEvidencePack } from './validate-evidence-pack.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));

function esc(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function severityClass(value) {
  const token = String(value).toLowerCase();
  if (token === 'available' || token === 'verified' || token === 'included' || token === 'low' || token === 'informational') {
    return 'badge-pass';
  }
  if (token === 'partial' || token === 'stale' || token === 'medium' || token === 'high' || token === 'critical' || token === 'open') {
    return 'badge-warn';
  }
  return 'badge-info';
}

function emptyRow(colspan, label) {
  return '<tr><td colspan="' + colspan + '">' + esc(label) + '</td></tr>';
}

function scalar(value) {
  if (value === null) return 'null';
  return String(value);
}

export function renderEvidencePackHtml(pack) {
  validateEvidencePack(pack);

  const coverageRows = pack.source_coverage.length
    ? pack.source_coverage
        .map(
          (coverage) =>
            '<tr>' +
            '<td>' + esc(coverage.source_id) + '</td>' +
            '<td class="' + severityClass(coverage.state) + '">' + esc(coverage.state.toUpperCase()) + '</td>' +
            '<td>' + esc(coverage.expected ? 'yes' : 'no') + '</td>' +
            '<td>' + esc(coverage.window_start) + ' to ' + esc(coverage.window_end) + '</td>' +
            '<td>' + esc(coverage.coverage_note) + '</td>' +
            '</tr>'
        )
        .join('\n')
    : emptyRow(5, 'No source coverage recorded.');

  const obsRows = pack.observations.length
    ? pack.observations
        .map(
          (observation) =>
            '<tr>' +
            '<td><strong>' + esc(observation.observation_id) + '</strong></td>' +
            '<td>' + esc(observation.category) + '</td>' +
            '<td class="' + severityClass(observation.severity) + '">' + esc(observation.severity.toUpperCase()) + '</td>' +
            '<td>' + esc(observation.state) + '</td>' +
            '<td>' + esc(observation.summary) + '</td>' +
            '<td>' + esc(scalar(observation.current_value)) + '</td>' +
            '</tr>'
        )
        .join('\n')
    : emptyRow(6, 'No observations recorded.');

  const workRows = pack.work_completed.length
    ? pack.work_completed
        .map(
          (work) =>
            '<tr>' +
            '<td><strong>' + esc(work.work_id) + '</strong></td>' +
            '<td>' + esc(work.completed_at) + '</td>' +
            '<td>' + esc(work.service_id) + '</td>' +
            '<td>' + esc(work.summary) + '</td>' +
            '<td class="' + severityClass(work.scope) + '">' + esc(work.scope.toUpperCase()) + '</td>' +
            '</tr>'
        )
        .join('\n')
    : emptyRow(5, 'No completed work recorded.');

  const openRows = pack.open_items.length
    ? pack.open_items
        .map(
          (item) =>
            '<tr>' +
            '<td><strong>' + esc(item.item_id) + '</strong></td>' +
            '<td>' + esc(item.scope) + '</td>' +
            '<td>' + esc(item.status) + '</td>' +
            '<td>' + esc(item.summary) + '</td>' +
            '</tr>'
        )
        .join('\n')
    : emptyRow(4, 'No open items recorded.');

  const recRows = pack.recommendation_candidates.length
    ? pack.recommendation_candidates
        .map(
          (recommendation) =>
            '<tr>' +
            '<td><strong>' + esc(recommendation.recommendation_id) + '</strong></td>' +
            '<td class="' + severityClass(recommendation.priority) + '">' + esc(recommendation.priority.toUpperCase()) + '</td>' +
            '<td>' + esc(recommendation.cost_state) + '</td>' +
            '<td>' + esc(recommendation.summary) + '</td>' +
            '</tr>'
        )
        .join('\n')
    : emptyRow(4, 'No recommendation candidates recorded.');

  const decRows = pack.decisions_required.length
    ? pack.decisions_required
        .map(
          (decision) =>
            '<tr>' +
            '<td><strong>' + esc(decision.decision_id) + '</strong></td>' +
            '<td>' + esc(decision.requested_from) + '</td>' +
            '<td>' + esc(decision.state) + '</td>' +
            '<td>' + esc(decision.summary) + '</td>' +
            '</tr>'
        )
        .join('\n')
    : emptyRow(4, 'No decisions required.');

  const nextItems = pack.planned_next_period.length
    ? pack.planned_next_period
        .map((plan) => '<li><strong>' + esc(plan.plan_id) + '</strong> · ' + esc(plan.state) + ' · ' + esc(plan.summary) + '</li>')
        .join('\n')
    : '<li>No planned work recorded for the next period.</li>';

  const refRows = pack.evidence_refs.length
    ? pack.evidence_refs
        .map(
          (evidence) =>
            '<tr>' +
            '<td><strong>' + esc(evidence.ref_id) + '</strong></td>' +
            '<td>' + esc(evidence.ref) + '</td>' +
            '<td>' + esc(evidence.role) + '</td>' +
            '<td>' + esc(evidence.classification) + '</td>' +
            '<td>' + esc(evidence.client_ref) + '</td>' +
            '</tr>'
        )
        .join('\n')
    : emptyRow(5, 'No evidence references recorded.');

  const siteRef = pack.site_ref ? pack.site_ref : 'n/a';
  const title = pack.client_ref + ' / ' + siteRef;

  return [
    '<!DOCTYPE html>',
    '<html lang="en"><head><meta charset="utf-8"><title>' + esc(title) + ' Evidence Pack</title></head><body>',
    '<div class="header">',
    '  <div><div class="brand">Lowcountry Digital Works</div><div class="brand-sub">Client Report Evidence Pack Prototype · ' + esc(pack.schema_version) + '</div></div>',
    '  <div class="doc-meta"><div class="doc-title">' + esc(title) + '</div><div class="doc-sub">Report ID: ' + esc(pack.report_id) + ' · Period: ' + esc(pack.report_period.start) + ' to ' + esc(pack.report_period.end) + ' (' + esc(pack.report_period.timezone) + ')</div></div>',
    '</div>',
    '<table class="meta-grid"><tbody>',
    '  <tr><td class="meta-label">Client Ref</td><td>' + esc(pack.client_ref) + '</td><td class="meta-label">Site</td><td>' + esc(siteRef) + '</td></tr>',
    '  <tr><td class="meta-label">Report Type</td><td>' + esc(pack.report_type) + '</td><td class="meta-label">Generated (UTC)</td><td>' + esc(pack.generated_at) + '</td></tr>',
    '  <tr><td class="meta-label">Profile</td><td>' + esc(pack.reporting_contract.profile_id) + '</td><td class="meta-label">Cadence</td><td>' + esc(pack.reporting_contract.cadence) + '</td></tr>',
    '  <tr><td class="meta-label">Services</td><td colspan="3">' + esc(pack.contracted_services.join(' · ')) + '</td></tr>',
    '</tbody></table>',
    '<h2>1. Source Coverage</h2>',
    '<table class="data"><thead><tr><th>Source</th><th>State</th><th>Expected</th><th>Window</th><th>Coverage Note</th></tr></thead><tbody>' + coverageRows + '</tbody></table>',
    '<h2>2. Observations</h2>',
    '<table class="data"><thead><tr><th>ID</th><th>Category</th><th>Severity</th><th>State</th><th>Summary</th><th>Value</th></tr></thead><tbody>' + obsRows + '</tbody></table>',
    '<h2>3. Work Completed</h2>',
    '<table class="data"><thead><tr><th>ID</th><th>Completed</th><th>Service</th><th>Summary</th><th>Scope</th></tr></thead><tbody>' + workRows + '</tbody></table>',
    '<h2>4. Open Items &amp; Recommendations</h2>',
    '<table class="data"><thead><tr><th>ID</th><th>Scope</th><th>Status</th><th>Open Item</th></tr></thead><tbody>' + openRows + '</tbody></table>',
    '<table class="data"><thead><tr><th>ID</th><th>Priority</th><th>Cost</th><th>Recommendation Candidate</th></tr></thead><tbody>' + recRows + '</tbody></table>',
    '<h2>5. Decisions Required</h2>',
    '<table class="data"><thead><tr><th>ID</th><th>Requested From</th><th>State</th><th>Decision</th></tr></thead><tbody>' + decRows + '</tbody></table>',
    '<h2>6. Planned Next Period</h2>',
    '<ul class="compact">' + nextItems + '</ul>',
    '<h2>7. Evidence Artifact References</h2>',
    '<table class="data"><thead><tr><th>Ref</th><th>Locator</th><th>Role</th><th>Classification</th><th>Client</th></tr></thead><tbody>' + refRows + '</tbody></table>',
    '<div class="disclaimer"><strong>Non-production synthetic lab artifact:</strong> 100% synthetic site-003 fixture with zero real client data. HTML is the WCAG AA accessible deliverable. PDF output is rendered deterministically with bloodpdf 1.1.0 and bundled DejaVu Sans fonts and has no PDF/UA accessibility tags.</div>',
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
    return { pdf: result.pdf, pageCount: result.pageCount, renderMs: +Number(result.renderMs).toFixed(2), warnings: result.warnings, sha256, html };
  } finally {
    engine.dispose();
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const out = await buildEvidencePackPdf();
  writeFileSync(join(__dirname, 'evidence-pack-synthetic.pdf'), out.pdf);
  writeFileSync(join(__dirname, 'evidence-pack-synthetic.html'), out.html);
  console.log(JSON.stringify({
    file: 'evidence-pack-synthetic.pdf',
    html: 'evidence-pack-synthetic.html',
    bytes: out.pdf.length,
    pageCount: out.pageCount,
    renderMs: out.renderMs,
    warnings: out.warnings,
    sha256: out.sha256,
  }));
}
