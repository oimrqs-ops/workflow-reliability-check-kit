#!/usr/bin/env python3
"""Focused workflow reliability checks for CSV run exports."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path


ALLOWED_STATUSES = {"success", "failed", "retried", "running", "skipped"}
REQUIRED_COLUMNS = {
    "run_id",
    "workflow",
    "trigger",
    "status",
    "attempt",
    "duration_ms",
    "idempotency_key",
    "error_code",
}


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str
    severity: str = "fail"


def load_rows(source: str) -> tuple[list[dict[str, str]], list[str], str]:
    path = Path(source)
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        rows = [{key: (value or "").strip() for key, value in row.items()} for row in reader]
    return rows, fieldnames, str(path.resolve())


def to_int(value: str, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def audit_rows(
    rows: list[dict[str, str]],
    fieldnames: list[str],
    source_label: str,
    slow_ms: int = 5000,
) -> dict:
    fields = set(fieldnames)
    missing_columns = sorted(REQUIRED_COLUMNS - fields)
    run_ids = [row.get("run_id", "") for row in rows]
    nonblank_run_ids = [run_id for run_id in run_ids if run_id]
    duplicate_run_ids = sorted({run_id for run_id in nonblank_run_ids if nonblank_run_ids.count(run_id) > 1})
    blank_triggers = [row.get("run_id", "(missing run_id)") for row in rows if not row.get("trigger", "")]
    invalid_status_rows = [
        row.get("run_id", "(missing run_id)")
        for row in rows
        if row.get("status", "").lower() not in ALLOWED_STATUSES
    ]
    failed_without_error = [
        row.get("run_id", "(missing run_id)")
        for row in rows
        if row.get("status", "").lower() == "failed" and not row.get("error_code", "")
    ]
    retried_without_attempt = [
        row.get("run_id", "(missing run_id)")
        for row in rows
        if row.get("status", "").lower() == "retried" and to_int(row.get("attempt", "")) <= 1
    ]

    idempotency_map: dict[str, list[str]] = {}
    for row in rows:
        key = row.get("idempotency_key", "")
        if key:
            idempotency_map.setdefault(key, []).append(row.get("run_id", "(missing run_id)"))
    duplicate_idempotency = {key: ids for key, ids in idempotency_map.items() if len(ids) > 1}

    slow_runs = [
        {
            "run_id": row.get("run_id", "(missing run_id)"),
            "duration_ms": to_int(row.get("duration_ms", "")),
        }
        for row in rows
        if to_int(row.get("duration_ms", "")) > slow_ms
    ]

    checks = [
        CheckResult(
            "required_columns",
            not missing_columns,
            "Missing columns: " + ", ".join(missing_columns) if missing_columns else "Required columns present",
        ),
        CheckResult("row_count", bool(rows), "No run rows found"),
        CheckResult(
            "run_id_integrity",
            bool(rows) and len(nonblank_run_ids) == len(rows) and not duplicate_run_ids,
            "Blank or duplicate run IDs found"
            if rows
            else "No run rows found",
        ),
        CheckResult("trigger_presence", not blank_triggers, "Blank triggers found"),
        CheckResult("status_values", not invalid_status_rows, "Invalid statuses found"),
        CheckResult("failed_rows_have_error_code", not failed_without_error, "Failed rows without error code found"),
        CheckResult("retried_rows_have_attempt", not retried_without_attempt, "Retried rows with attempt <= 1 found"),
        CheckResult(
            "duplicate_idempotency_keys",
            not duplicate_idempotency,
            "Duplicate idempotency keys found",
            severity="warn",
        ),
        CheckResult(
            "slow_runs",
            not slow_runs,
            f"Runs above {slow_ms} ms found",
            severity="warn",
        ),
    ]

    passed = sum(1 for item in checks if item.passed)
    failed = sum(1 for item in checks if not item.passed and item.severity == "fail")
    warnings = sum(1 for item in checks if not item.passed and item.severity == "warn")

    status_counts: dict[str, int] = {}
    for row in rows:
        status = row.get("status", "").lower() or "blank"
        status_counts[status] = status_counts.get(status, 0) + 1

    return {
        "source": source_label,
        "rows": len(rows),
        "status_counts": status_counts,
        "duplicate_run_ids": duplicate_run_ids,
        "blank_triggers": blank_triggers,
        "invalid_status_rows": invalid_status_rows,
        "failed_without_error": failed_without_error,
        "retried_without_attempt": retried_without_attempt,
        "duplicate_idempotency_keys": duplicate_idempotency,
        "slow_runs": slow_runs,
        "checks": [item.__dict__ for item in checks],
        "summary": {
            "checks": len(checks),
            "passed": passed,
            "failed": failed,
            "warnings": warnings,
        },
    }


def write_report(report: dict, out_dir: Path, slow_ms: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = report["summary"]
    lines = [
        "# Workflow Reliability Report",
        "",
        f"- source: `{report['source']}`",
        f"- rows: `{report['rows']}`",
        f"- checks: `{summary['checks']}`",
        f"- passed: `{summary['passed']}`",
        f"- failed: `{summary['failed']}`",
        f"- warnings: `{summary['warnings']}`",
        "",
        "## Status counts",
        "",
    ]

    for status, count in sorted(report["status_counts"].items()):
        lines.append(f"- `{status}`: `{count}`")

    lines.extend(
        [
            "",
            "## Findings",
            "",
        ]
    )

    for item in report["checks"]:
        status = "PASS" if item["passed"] else ("WARN" if item["severity"] == "warn" else "FAIL")
        detail = "OK" if item["passed"] else item["detail"]
        lines.append(f"- `{status}` {item['name']}: {detail}")

    if report["duplicate_run_ids"]:
        lines.extend(
            [
                "",
                "## Duplicate run IDs",
                "",
                "- " + ", ".join(report["duplicate_run_ids"]),
            ]
        )

    if report["duplicate_idempotency_keys"]:
        lines.extend(["", "## Duplicate idempotency keys", ""])
        for key, run_ids in sorted(report["duplicate_idempotency_keys"].items()):
            lines.append(f"- `{key}`: " + ", ".join(run_ids))

    if report["slow_runs"]:
        lines.extend(["", f"## Slow runs above {slow_ms} ms", ""])
        for item in report["slow_runs"]:
            lines.append(f"- `{item['run_id']}`: `{item['duration_ms']}` ms")

    lines.extend(
        [
            "",
            "## Next pass",
            "",
            "- Fix failed rows before expanding scope.",
            "- Re-run after each mapping, retry, or dedupe change.",
            "- Keep the final handoff tied to one workflow path and one acceptance check.",
        ]
    )

    (out_dir / "workflow-reliability-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / "workflow-reliability-summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run focused workflow reliability checks.")
    parser.add_argument("source", help="CSV export of workflow runs")
    parser.add_argument("--out", default="out", help="Output directory")
    parser.add_argument("--slow-ms", type=int, default=5000, help="Warn above this duration")
    args = parser.parse_args()

    rows, fieldnames, source_label = load_rows(args.source)
    report = audit_rows(rows, fieldnames, source_label, slow_ms=args.slow_ms)
    write_report(report, Path(args.out), slow_ms=args.slow_ms)

    summary = report["summary"]
    print(
        f"checks={summary['checks']} passed={summary['passed']} "
        f"failed={summary['failed']} warnings={summary['warnings']}"
    )
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
