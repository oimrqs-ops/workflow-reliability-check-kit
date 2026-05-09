# Workflow Reliability Check Kit

Public proof kit for turning flaky automation history into an evidence-backed reliability report before anyone rebuilds the workflow.

It demonstrates a practical paid diagnostic pattern:

- read a CSV export of workflow runs, webhook deliveries, CRM sync attempts, or no-code scenario history;
- validate basic run integrity before anyone starts guessing at the cause;
- flag missing IDs, blank triggers, invalid statuses, failed rows without error codes, bad retry metadata, duplicate idempotency keys, and slow runs;
- write a Markdown summary plus machine-readable JSON output;
- leave a short handoff so the next operator can keep the scope tight.

## Buyer Confidence Checks

- Turns "sometimes it breaks" into counts: failed runs, duplicates, retry gaps, slow runs, missing IDs, and missing error codes.
- Produces rerunnable evidence: Markdown report, JSON summary, sample export, tests, and handoff notes.
- Fits n8n, Make, Zapier, webhook, CRM sync, and no-code workflow rescue where the buyer needs diagnosis before rebuild.
- Keeps the boundary clean: no live queue manipulation, stress tests, secrets, private payloads, credentialed access, or fake incident claims.

## Why this exists

Many automation jobs do not start with a rebuild. They start with unclear run
history: duplicates, silent failures, flaky retries, missing error notes, or a
handoff sheet that says "sometimes it breaks" without enough evidence to act.

This kit turns that vague first pass into a concrete report with counts,
check-level findings, and a rerunnable output folder.

## Files

- `workflow_reliability_check.py` - CLI runner and CSV audit engine.
- `sample_runs.csv` - intentionally imperfect sample export.
- `test_workflow_reliability_check.py` - standard-library tests.
- `handoff.md` - example client handoff note.

## Usage

Run against the included sample:

```bash
python3 workflow_reliability_check.py sample_runs.csv --out out
```

Expected output on the sample:

```text
checks=9 passed=4 failed=3 warnings=2
```

Generated files:

- `out/workflow-reliability-report.md`
- `out/workflow-reliability-summary.json`

Run tests:

```bash
python3 -m unittest test_workflow_reliability_check.py
```

## What it checks

- required columns present
- at least one run row exists
- run IDs are present and unique
- triggers are present
- statuses use an allowed set
- failed rows include an error code
- retried rows have `attempt > 1`
- duplicate idempotency keys are flagged
- slow runs above the threshold are highlighted

## Boundary

This is for workflow data the client owns or is authorized to review. It is not
a live monitor, credential harvester, queue manipulator, stress tool, or
incident simulator. Do not commit private payloads, tokens, webhook secrets,
customer records, or internal logs into this repo.

## OIMRQS Ops Context

This repo is part of the OIMRQS Ops public proof shelf: focused programming and technical-ops work across web, internal tools, automations, data cleanup, dashboards, APIs, webhooks, QA and handoff.

- Site: https://oimrqs-ops.x9kqz.uk/
- Examples: https://oimrqs-ops.x9kqz.uk/examples/
- Portfolio: https://oimrqs-ops.x9kqz.uk/portfolio/
- Proof library: https://oimrqs-ops.x9kqz.uk/proof/
