#!/usr/bin/env node
/**
 * Pure-Node manifest verifier for LowcountryDigitalWorks/blood-lab.
 *
 * Verifies that all expected lab modules exist, contain required entrypoints
 * (main.blood + package.blood or bloodpdf-demo scripts), and reports exact
 * fixture and test file counts without requiring the Blood compiler.
 *
 * Usage:
 *   node scripts/verify-lab-inventory.mjs [--root <path>] [--json]
 */

import fs from "node:fs";
import path from "node:path";

const EXPECTED_MODULES = [
  {
    name: "receipt-redactor",
    kind: "blood",
    pr: 1,
    upstream: "synthetic",
    requiredFiles: ["main.blood", "package.blood"],
  },
  {
    name: "ledger-validator",
    kind: "blood",
    pr: 1,
    upstream: "synthetic",
    requiredFiles: ["main.blood", "package.blood"],
  },
  {
    name: "bloodpdf-demo",
    kind: "node",
    pr: 3,
    upstream: "ldw.client-report-evidence.v1",
    requiredFiles: [
      "package.json",
      "validate-evidence-pack.mjs",
      "render-evidence-pack.mjs",
      "shadow-compare.mjs",
      "verify-determinism.mjs",
    ],
  },
  {
    name: "schema-validator",
    kind: "blood",
    pr: 2,
    upstream: "modernization-stack-lab",
    requiredFiles: ["main.blood", "package.blood"],
  },
  {
    name: "dc-export-validator",
    kind: "blood",
    pr: 4,
    upstream: "document-control@d5173286e24aca55b8fcab631e82eadf08d22c40",
    requiredFiles: ["main.blood", "package.blood"],
  },
  {
    name: "sx-attachment-metadata",
    kind: "blood",
    pr: 5,
    upstream: "secure-exchange@1fe74deeb4c346872070e2a4c75ec4e824d191fc",
    requiredFiles: ["main.blood", "package.blood"],
  },
  {
    name: "sx-evidence-verifier",
    kind: "blood",
    pr: 6,
    upstream: "secure-exchange (policy.ts + in-memory-workflow-store.ts)",
    requiredFiles: ["main.blood", "package.blood"],
  },
  {
    name: "sx-thread-lifecycle",
    kind: "blood",
    pr: 7,
    upstream: "secure-exchange@a0650ec49ee43ac2ef249293908507208956942c",
    requiredFiles: ["main.blood", "package.blood"],
  },
];

function parseArgs(argv) {
  let root = process.cwd();
  let json = false;
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--json") {
      json = true;
    } else if (arg === "--root" && argv[i + 1]) {
      root = path.resolve(argv[i + 1]);
      i += 1;
    } else {
      throw new Error(`Unknown or incomplete argument: ${arg}`);
    }
  }
  return { root, json };
}

function countFilesRecursive(dirPath) {
  if (!fs.existsSync(dirPath)) return 0;
  let count = 0;
  for (const entry of fs.readdirSync(dirPath, { withFileTypes: true })) {
    const full = path.join(dirPath, entry.name);
    if (entry.isDirectory()) {
      count += countFilesRecursive(full);
    } else if (entry.isFile()) {
      count += 1;
    }
  }
  return count;
}

function verifyInventory(root) {
  const results = [];
  const errors = [];

  for (const spec of EXPECTED_MODULES) {
    const modDir = path.join(root, spec.name);
    const exists = fs.existsSync(modDir) && fs.statSync(modDir).isDirectory();
    const missingFiles = [];

    if (!exists) {
      errors.push(`Missing module directory: ${spec.name}`);
      results.push({
        name: spec.name,
        kind: spec.kind,
        pr: spec.pr,
        upstream: spec.upstream,
        present: false,
        missingFiles: [...spec.requiredFiles],
        fixtureFiles: 0,
        testFiles: 0,
      });
      continue;
    }

    for (const rel of spec.requiredFiles) {
      const target = path.join(modDir, rel);
      if (!fs.existsSync(target) || !fs.statSync(target).isFile()) {
        missingFiles.push(rel);
        errors.push(`Missing required file: ${spec.name}/${rel}`);
      }
    }

    results.push({
      name: spec.name,
      kind: spec.kind,
      pr: spec.pr,
      upstream: spec.upstream,
      present: true,
      missingFiles,
      fixtureFiles: countFilesRecursive(path.join(modDir, "fixtures")),
      testFiles: countFilesRecursive(path.join(modDir, "tests")),
    });
  }

  return {
    ok: errors.length === 0,
    root,
    moduleCount: results.length,
    errors,
    modules: results,
  };
}

function main() {
  const { root, json } = parseArgs(process.argv.slice(2));
  const report = verifyInventory(root);

  if (json) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    console.log(`blood-lab inventory check (${report.root})`);
    for (const m of report.modules) {
      const status = m.present && m.missingFiles.length === 0 ? "PASS" : "FAIL";
      console.log(
        `  [${status}] ${m.name} (PR #${m.pr}, ${m.kind}) — fixtures: ${m.fixtureFiles}, tests: ${m.testFiles}`
      );
      if (m.missingFiles.length > 0) {
        console.log(`         missing: ${m.missingFiles.join(", ")}`);
      }
    }
    if (!report.ok) {
      console.error(`\nFAILED with ${report.errors.length} error(s):`);
      for (const e of report.errors) console.error(`  - ${e}`);
    } else {
      console.log(`\nOK: ${report.moduleCount}/${report.moduleCount} modules verified.`);
    }
  }

  process.exit(report.ok ? 0 : 1);
}

main();
