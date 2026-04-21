import csv
import json
import tempfile
import unittest
from pathlib import Path

from workflow_reliability_check import audit_rows, write_report


def rows_from_text(text: str):
    reader = csv.DictReader(text.strip().splitlines())
    return list(reader), reader.fieldnames or []


GOOD_CSV = """run_id,workflow,trigger,status,attempt,duration_ms,idempotency_key,error_code
run-001,lead-sync,webhook,success,1,820,lead-001,
run-002,lead-sync,webhook,failed,1,1120,lead-002,TIMEOUT
run-003,lead-sync,webhook,retried,2,1830,lead-002,
"""


BAD_CSV = """run_id,workflow,trigger,status,attempt,duration_ms,idempotency_key,error_code
run-001,lead-sync,webhook,success,1,820,lead-001,
run-001,lead-sync,,failed,1,720,lead-001,
run-003,lead-sync,manual,stalled,1,6200,lead-003,
"""


class WorkflowReliabilityCheckTests(unittest.TestCase):
    def test_audit_accepts_good_rows(self):
        rows, fieldnames = rows_from_text(GOOD_CSV)
        report = audit_rows(rows, fieldnames, "inline")
        self.assertEqual(report["summary"]["failed"], 0)
        self.assertEqual(report["summary"]["warnings"], 1)

    def test_audit_flags_integrity_issues(self):
        rows, fieldnames = rows_from_text(BAD_CSV)
        report = audit_rows(rows, fieldnames, "inline")
        self.assertGreaterEqual(report["summary"]["failed"], 3)
        self.assertGreaterEqual(report["summary"]["warnings"], 1)

    def test_write_report_outputs_files(self):
        rows, fieldnames = rows_from_text(GOOD_CSV)
        report = audit_rows(rows, fieldnames, "inline")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_report(report, out, slow_ms=5000)
            self.assertTrue((out / "workflow-reliability-report.md").exists())
            self.assertTrue((out / "workflow-reliability-summary.json").exists())
            data = json.loads((out / "workflow-reliability-summary.json").read_text())
            self.assertEqual(data["summary"]["failed"], 0)


if __name__ == "__main__":
    unittest.main()
