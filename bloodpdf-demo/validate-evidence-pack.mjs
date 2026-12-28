import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const SCHEMA_PATH = join(__dirname, 'schema/ldw.client-report-evidence.v1.json');
const DEFAULT_FIXTURE = join(__dirname, 'fixtures/evidence-pack-synthetic.json');

function die(message) {
  throw new Error(message);
}

function isObj(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function resolveRef(schema, ref) {
  if (!ref.startsWith('#/$defs/')) die('unsupported $ref: ' + ref);
  const def = schema.$defs[ref.slice('#/$defs/'.length)];
  if (!def) die('unknown $ref: ' + ref);
  return def;
}

function typeOf(value) {
  if (value === null) return 'null';
  if (Array.isArray(value)) return 'array';
  return typeof value;
}

function checkFormat(value, format, path) {
  if (format === 'date') {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
    if (!match) die(path + ' must be YYYY-MM-DD');
    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
    const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
    if (month < 1 || month > 12 || day < 1 || day > days[month - 1]) {
      die(path + ' must be a valid calendar date');
    }
    return;
  }
  if (format === 'date-time') {
    const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$/.exec(value);
    if (!match) die(path + ' must be an ISO date-time with timezone');
    checkFormat(match[1] + '-' + match[2] + '-' + match[3], 'date', path);
    if (Number(match[4]) > 23 || Number(match[5]) > 59 || Number(match[6]) > 59) {
      die(path + ' must be a valid ISO date-time with timezone');
    }
    return;
  }
  die(path + ' uses unsupported format: ' + format);
}

function validateNode(schemaRoot, nodeSchema, value, path) {
  const schema = nodeSchema.$ref ? resolveRef(schemaRoot, nodeSchema.$ref) : nodeSchema;

  if (Object.prototype.hasOwnProperty.call(schema, 'const') && value !== schema.const) {
    die(path + ' must equal ' + JSON.stringify(schema.const));
  }
  if (schema.enum && !schema.enum.includes(value)) {
    die(path + ' has unsupported value');
  }

  if (schema.type) {
    const allowed = Array.isArray(schema.type) ? schema.type : [schema.type];
    const actual = typeOf(value);
    const numberOk = actual === 'number' && Number.isFinite(value);
    const typeOk = allowed.includes(actual) && (actual !== 'number' || numberOk);
    if (!typeOk) die(path + ' must be ' + allowed.join(' | '));
  }

  if (typeof value === 'string') {
    if (schema.minLength !== undefined && value.length < schema.minLength) {
      die(path + ' is shorter than minLength ' + schema.minLength);
    }
    if (schema.maxLength !== undefined && value.length > schema.maxLength) {
      die(path + ' exceeds maxLength ' + schema.maxLength);
    }
    if (schema.pattern && !new RegExp(schema.pattern).test(value)) {
      die(path + ' does not match required pattern');
    }
    if (schema.format) checkFormat(value, schema.format, path);
  }

  if (Array.isArray(value)) {
    if (schema.minItems !== undefined && value.length < schema.minItems) {
      die(path + ' must contain at least ' + schema.minItems + ' item(s)');
    }
    if (schema.uniqueItems) {
      const seen = new Set(value.map((item) => JSON.stringify(item)));
      if (seen.size !== value.length) die(path + ' must contain unique items');
    }
    if (schema.items) {
      value.forEach((item, index) => validateNode(schemaRoot, schema.items, item, path + '[' + index + ']'));
    }
  }

  if (isObj(value) && (schema.properties || schema.required || schema.additionalProperties === false)) {
    const properties = schema.properties || {};
    for (const key of schema.required || []) {
      if (!Object.prototype.hasOwnProperty.call(value, key)) {
        die(path + ' missing required field: ' + key);
      }
    }
    if (schema.additionalProperties === false) {
      for (const key of Object.keys(value)) {
        if (!Object.prototype.hasOwnProperty.call(properties, key)) {
          die(path + ' contains unexpected field: ' + key);
        }
      }
    }
    for (const [key, child] of Object.entries(properties)) {
      if (Object.prototype.hasOwnProperty.call(value, key)) {
        validateNode(schemaRoot, child, value[key], path + '.' + key);
      }
    }
  }
}

function uniqIds(items, key, path) {
  const seen = new Set();
  for (const item of items) {
    if (seen.has(item[key])) die(path + ' contains duplicate ' + key + ': ' + item[key]);
    seen.add(item[key]);
  }
  return seen;
}

function assertRefs(ids, refs, path) {
  for (const ref of refs) {
    if (!ids.has(ref)) die(path + ' references unknown evidence ref: ' + ref);
  }
}

function assertScope(pack, item, path) {
  if (item.client_ref !== undefined && item.client_ref !== pack.client_ref) {
    die(path + ' client scope mismatch');
  }
  if (item.site_ref !== undefined && item.site_ref !== pack.site_ref) {
    die(path + ' site scope mismatch');
  }
}

export function loadSchema() {
  return JSON.parse(readFileSync(SCHEMA_PATH, 'utf8'));
}

export function validateEvidencePack(pack, schema = loadSchema()) {
  validateNode(schema, schema, pack, 'pack');

  if (pack.report_period.start > pack.report_period.end) {
    die('report_period start must not be after end');
  }
  try {
    new Intl.DateTimeFormat('en-US', { timeZone: pack.report_period.timezone }).format(new Date());
  } catch {
    die('report_period.timezone must be a valid IANA timezone');
  }

  const contracted = new Set(pack.contracted_services);
  for (const serviceId of pack.reporting_contract.service_ids) {
    if (!contracted.has(serviceId)) die('reporting service is not contracted: ' + serviceId);
  }

  const evidenceIds = uniqIds(pack.evidence_refs, 'ref_id', 'evidence_refs');
  for (const ref of pack.evidence_refs) {
    if (ref.client_ref !== pack.client_ref) die('evidence_ref:' + ref.ref_id + ' client scope mismatch');
    assertScope(pack, ref, 'evidence_ref:' + ref.ref_id);
  }

  const sourceIds = uniqIds(pack.source_coverage, 'source_id', 'source_coverage');
  const coverageById = new Map();
  for (const coverage of pack.source_coverage) {
    if (coverage.window_start > coverage.window_end) {
      die('source_coverage:' + coverage.source_id + ' window invalid');
    }
    assertRefs(evidenceIds, coverage.evidence_refs, 'source_coverage:' + coverage.source_id + '.evidence_refs');
    assertScope(pack, coverage, 'source_coverage:' + coverage.source_id);
    coverageById.set(coverage.source_id, coverage);
  }

  const observationIds = uniqIds(pack.observations, 'observation_id', 'observations');
  for (const observation of pack.observations) {
    if (!sourceIds.has(observation.source_id)) {
      die('observation:' + observation.observation_id + ' references unknown source');
    }
    const coverage = coverageById.get(observation.source_id);
    if (['unavailable', 'not-authorized', 'not-applicable'].includes(coverage.state)) {
      die('observation:' + observation.observation_id + ' cannot be emitted from ' + coverage.state + ' source');
    }
    if (observation.trend && observation.trend !== 'new') {
      if (!Object.prototype.hasOwnProperty.call(observation, 'previous_value')) {
        die('observation:' + observation.observation_id + ' trend requires previous_value');
      }
      if (!Object.prototype.hasOwnProperty.call(observation, 'unit')) {
        die('observation:' + observation.observation_id + ' trend requires comparable unit');
      }
    }
    assertRefs(evidenceIds, observation.evidence_refs, 'observation:' + observation.observation_id + '.evidence_refs');
    assertScope(pack, observation, 'observation:' + observation.observation_id);
  }

  uniqIds(pack.work_completed, 'work_id', 'work_completed');
  for (const work of pack.work_completed) {
    if (!contracted.has(work.service_id)) die('work:' + work.work_id + ' service is not contracted');
    assertRefs(evidenceIds, work.evidence_refs, 'work:' + work.work_id + '.evidence_refs');
    assertScope(pack, work, 'work:' + work.work_id);
  }

  uniqIds(pack.open_items, 'item_id', 'open_items');
  for (const item of pack.open_items) {
    if (item.service_id !== undefined && !contracted.has(item.service_id)) {
      die('open_item:' + item.item_id + ' service is not contracted');
    }
    assertRefs(evidenceIds, item.evidence_refs, 'open_item:' + item.item_id + '.evidence_refs');
    assertScope(pack, item, 'open_item:' + item.item_id);
  }

  const decisionIds = uniqIds(pack.decisions_required, 'decision_id', 'decisions_required');
  for (const decision of pack.decisions_required) {
    assertRefs(evidenceIds, decision.evidence_refs, 'decision:' + decision.decision_id + '.evidence_refs');
    assertScope(pack, decision, 'decision:' + decision.decision_id);
  }

  uniqIds(pack.recommendation_candidates, 'recommendation_id', 'recommendation_candidates');
  for (const recommendation of pack.recommendation_candidates) {
    for (const trigger of recommendation.trigger_refs) {
      if (!observationIds.has(trigger) && !decisionIds.has(trigger)) {
        die('recommendation:' + recommendation.recommendation_id + ' trigger is not observation/decision: ' + trigger);
      }
    }
    assertScope(pack, recommendation, 'recommendation:' + recommendation.recommendation_id);
  }

  uniqIds(pack.planned_next_period, 'plan_id', 'planned_next_period');
  for (const plan of pack.planned_next_period) {
    if (!contracted.has(plan.service_id)) die('plan:' + plan.plan_id + ' service is not contracted');
    if (plan.state === 'conditional') {
      if (!plan.decision_ref) die('plan:' + plan.plan_id + ' conditional state requires decision_ref');
      if (!decisionIds.has(plan.decision_ref)) die('plan:' + plan.plan_id + ' decision_ref unknown');
    } else if (plan.decision_ref !== undefined) {
      die('plan:' + plan.plan_id + ' planned state must not carry decision_ref');
    }
    assertRefs(evidenceIds, plan.evidence_refs, 'plan:' + plan.plan_id + '.evidence_refs');
    assertScope(pack, plan, 'plan:' + plan.plan_id);
  }

  return {
    valid: true,
    schema_version: pack.schema_version,
    report_type: pack.report_type,
    profile_id: pack.reporting_contract.profile_id,
    site_ref: pack.site_ref ?? null,
    source_count: pack.source_coverage.length,
    observation_count: pack.observations.length,
  };
}

export function validateFixtureFile(path = DEFAULT_FIXTURE) {
  const pack = JSON.parse(readFileSync(path, 'utf8'));
  return { pack, result: validateEvidencePack(pack) };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const target = process.argv[2] ? process.argv[2] : DEFAULT_FIXTURE;
  try {
    const { result } = validateFixtureFile(target);
    console.log(JSON.stringify({ file: target, ...result }));
    if (!process.argv[2]) {
      const legacyPath = join(__dirname, 'fixtures/evidence-pack-legacy-invalid.json');
      let rejected = false;
      try {
        validateFixtureFile(legacyPath);
      } catch (error) {
        rejected = true;
        console.log(JSON.stringify({ file: legacyPath, valid: false, error: error.message }));
      }
      if (!rejected) {
        throw new Error('legacy fixture was accepted by the strict schema');
      }
    }
    console.log('VALIDATION_OK');
  } catch (error) {
    console.error('VALIDATION_FAIL: ' + error.message);
    process.exit(1);
  }
}
