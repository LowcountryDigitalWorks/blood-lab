# Upstream Accessibility & PDF/UA Conformance Fixtures (Internal Prep)

This directory holds **internal, non-production** conformance specs and checklists prepared inside `LowcountryDigitalWorks/blood-lab` (`LDW-45`) for future upstream contributions to:

- **`blood-browser`** (`context-dot-dev/blood-browser`) — HTML/ARIA accessibility-tree conformance checks aligned with **WCAG 2.2 AA**
- **`blood-pdf`** (`bloodpdf@1.1.0` shadow comparison target) — **PDF/UA (ISO 14289-1)** structural tagging and document-metadata checks

> **No external pushes:** These specs stay inside `blood-lab` until Eddie approves any upstream issue or PR.
> **Boundary note:** `src/domain/queue.ts` and `secure-exchange` remain strictly untouched.

## Why these fixtures exist

1. During the Blood ecosystem review, `bloodpdf@1.1.0` was observed to lack PDF/UA tagging, and indexed public issues on `anomalyco/blood` and `context-dot-dev/blood-browser` showed 0 dedicated accessibility/PDF-UA conformance suites.
2. Keeping deterministic pass/fail expectations in machine-readable JSON (`wcag-aa-pdfua-checklist.json`) lets future Blood or Node runners verify regressions consistently at `$0` incremental spend.

## Check Categories

| Surface | Standard | Focus Checks |
|---|---|---|
| `blood-browser` | WCAG 2.2 AA | Document `<title>` & `<html lang>`, landmark regions, heading hierarchy, form label associations, keyboard focus visibility, text contrast ratios (`>= 4.5:1` normal / `>= 3:1` large), image `alt` text |
| `blood-pdf` | PDF/UA (ISO 14289-1) | `MarkInfo /Marked true`, catalog `/Lang`, XMP `dc:title` + `DisplayDocTitle`, logical `StructTreeRoot` reading order, `Figure` `/Alt` descriptions, `Table` header scopes, embedded Unicode `ToUnicode` CMap |

## Suggested Next Step (When Upstream Issue Approved)

1. Convert each case in `wcag-aa-pdfua-checklist.json` into minimal paired pass/fail HTML or PDF fixture files.
2. Run a deterministic differential check against the target runtime (`blood-browser` or `bloodpdf`) and attach exact outputs to an upstream issue before opening any PR.
