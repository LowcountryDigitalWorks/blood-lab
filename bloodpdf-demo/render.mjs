import { readFileSync, writeFileSync } from 'node:fs';
import { createEngine } from 'bloodpdf';

const t0 = performance.now();
const engine = await createEngine();
const initMs = performance.now() - t0;
engine.registerFont({ family: 'DejaVu Sans', weight: 400, data: readFileSync('./fonts/DejaVuSans.ttf') });
engine.registerFont({ family: 'DejaVu Sans', weight: 700, data: readFileSync('./fonts/DejaVuSans-Bold.ttf') });
const html = readFileSync('./ldw-sample.html', 'utf8');
const css = readFileSync('./ldw-sample.css', 'utf8');
const opts = { css, pageSize: 'Letter', margin: '16mm' };

const cold = engine.renderDetailed(html, opts);
const warm = [];
let last = cold;
for (let i = 0; i < 20; i++) { last = engine.renderDetailed(html, opts); warm.push(Number(last.renderMs)); }
warm.sort((a, b) => a - b);
writeFileSync('ldw-sample.pdf', last.pdf);
const same = Buffer.from(cold.pdf).equals(Buffer.from(last.pdf));
console.log(JSON.stringify({
  initMs: +initMs.toFixed(2),
  coldMs: +Number(cold.renderMs).toFixed(2),
  warmMedianMs: +warm[10].toFixed(2),
  warmMinMs: +warm[0].toFixed(2),
  warmMaxMs: +warm[19].toFixed(2),
  pageCount: last.pageCount,
  bytes: last.pdf.length,
  warnings: last.warnings,
  deterministic: same,
}));
engine.dispose();
