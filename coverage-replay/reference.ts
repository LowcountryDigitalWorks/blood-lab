// Only the host handles raw pages. Keys use JSON tuples to avoid separator collisions.
type Entry = { id: string; revision: string; arrived: number; body: string };
type Page = {
  source: string;
  cursor: string;
  next: string | null;
  rows: Entry[];
};
type Window = { from: number; until: number };
type Manifest = {
  schedule: Window;
  request: Window;
  asOf: number;
  sources: string[];
  expected: (Entry & { source: string })[];
  pages: Page[];
  execution: string;
  prior: string;
  mode: string;
  delivery: string;
  target: [string, string] | null;
  receipt: [string, string] | null;
};
const string = (s: unknown): s is string => typeof s === "string" && !!s.trim();
const key = (source: string, row: Entry) =>
  JSON.stringify([source, row.id, row.revision]);
const token = (x: Manifest["target"]) =>
  Array.isArray(x) && x.length === 2 && x.every(string)
    ? JSON.stringify(x)
    : "";
export function replay(m: Manifest) {
  const { from, until } = m.schedule;
  const valid =
    [from, until, m.asOf].every(Number.isSafeInteger) &&
    from >= 0 &&
    from < until &&
    until <= m.asOf &&
    m.request.from === from &&
    m.request.until === until;
  const sources = new Set(m.sources);
  let ok =
    !!sources.size &&
    sources.size === m.sources.length &&
    m.sources.every(string);
  const expected: { key: string; body: string }[] = [],
    observed: typeof expected = [];
  const validRow = (r: Entry) =>
    string(r.id) &&
    string(r.revision) &&
    string(r.body) &&
    Number.isSafeInteger(r.arrived);
  const inside = (r: Entry) => r.arrived >= from && r.arrived < until;
  for (const r of m.expected) {
    if (!sources.has(r.source) || !validRow(r) || !inside(r)) ok = false;
    expected.push({ key: key(r.source, r), body: r.body });
  }
  let visited = 0;
  for (const source of sources) {
    const pages = m.pages.filter((p) => p.source === source);
    const map = new Map(pages.map((p) => [p.cursor, p]));
    const seen = new Set<string>();
    let cursor: string | null = "start";
    while (cursor !== null) {
      const p: Page | undefined = map.get(cursor);
      if (!p || seen.has(cursor) || !string(cursor) || !Array.isArray(p.rows)) {
        ok = false;
        break;
      }
      seen.add(cursor);
      visited++;
      for (const row of p.rows) {
        if (!validRow(row)) ok = false;
        else if (inside(row))
          observed.push({ key: key(source, row), body: row.body });
      }
      cursor = p.next;
    }
  }
  if (visited !== m.pages.length) ok = false;
  const { execution, prior, mode, delivery } = m;
  const target = token(m.target),
    receipt = token(m.receipt);
  const normalized = {
    window: valid ? "valid" : "invalid",
    pages: ok ? "complete" : "partial",
    expected,
    observed,
    execution,
    prior,
    mode,
    delivery,
    target,
    receipt,
  };
  const want = new Map(expected.map((r) => [r.key, r.body]));
  const found = new Map<string, string>();
  const conflicts = new Set<string>();
  for (const { key, body } of observed) {
    if (
      (found.has(key) && body !== found.get(key)) ||
      (want.has(key) && body !== want.get(key))
    )
      conflicts.add(key);
    // Never rewrite the first observation. Any differing later value is a conflict.
    if (!found.has(key)) found.set(key, body);
  }
  const missing = [...want.keys()].filter((k) => !found.has(k)).sort();
  const unexpected = [...found.keys()].filter((k) => !want.has(k)).sort();
  const covered =
    valid &&
    ok &&
    want.size === expected.length &&
    !conflicts.size &&
    !missing.length &&
    !unexpected.length;
  const delivered =
    mode === "draft"
      ? delivery === "none" && !target && !receipt
      : mode === "save" &&
        delivery === "confirmed" &&
        !!target &&
        target === receipt;
  const flags = [execution === "success", covered, prior === "read", delivered];
  return {
    normalized,
    verdict: [...flags, flags.every(Boolean)].map(Number).join(""),
    missing,
    unexpected,
    conflicts: [...conflicts].sort(),
  };
}
if (process.argv[1]?.endsWith("reference.ts")) {
  process.stdin.setEncoding("utf8");
  let input = "";
  for await (const chunk of process.stdin) input += chunk.toString();
  console.log(JSON.stringify(JSON.parse(input).map(replay)));
}
