"""Validation report formatting to JSON and Markdown."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from cis_catalog.validators.schema_validator import ValidationReport


class ValidationReporter:
    """Formats ``ValidationReport`` instances into JSON or Markdown."""

    def to_dict(self, report: ValidationReport) -> dict[str, Any]:
        """Convert a ``ValidationReport`` into a summary-enriched dictionary."""
        code_counts = dict(sorted(Counter(issue.code for issue in report.issues).items()))
        return {
            "valid": report.valid,
            "checked_files": report.checked_files,
            "checked_rules": report.checked_rules,
            "error_count": len(report.errors),
            "warning_count": len(report.warnings),
            "issue_counts_by_code": code_counts,
            "issues": [issue.model_dump(mode="json") for issue in report.issues],
        }

    def to_json(self, report: ValidationReport, indent: int = 2) -> str:
        """Render a ``ValidationReport`` as formatted JSON."""
        return json.dumps(self.to_dict(report), indent=indent)

    def to_markdown(
        self,
        report: ValidationReport,
        title: str = "Catalog Validation Report",
    ) -> str:
        """Render a ``ValidationReport`` as a structured Markdown report."""
        status_label = "PASSED" if report.valid else "FAILED"
        lines = [
            f"# {title}",
            "",
            f"- **Validation Status**: `{status_label}`",
            f"- **Checked Files**: {report.checked_files}",
            f"- **Checked Rules**: {report.checked_rules}",
            f"- **Errors**: {len(report.errors)}",
            f"- **Warnings**: {len(report.warnings)}",
            "",
            "## Summary",
            "",
            "| Metric | Value |",
            "|---|---:|",
            f"| Overall Valid | `{report.valid}` |",
            f"| Checked Files | {report.checked_files} |",
            f"| Checked Rules | {report.checked_rules} |",
            f"| Error Count | {len(report.errors)} |",
            f"| Warning Count | {len(report.warnings)} |",
        ]

        if report.issues:
            code_counts = Counter(issue.code for issue in report.issues)
            lines.extend(
                [
                    "",
                    "## Issue Breakdown by Code",
                    "",
                    "| Code | Count |",
                    "|---|---:|",
                ]
            )
            for code in sorted(code_counts):
                lines.append(f"| `{code}` | {code_counts[code]} |")

            lines.extend(
                [
                    "",
                    "## Detailed Issues",
                    "",
                    "| Severity | Code | Rule UID | File Path | Field Path | Message |",
                    "|---|---|---|---|---|---|",
                ]
            )
            for issue in report.issues:
                uid = issue.rule_uid or "-"
                fpath = issue.file_path or "-"
                field = issue.field_path or "-"
                msg = issue.message.replace("|", "\\|").replace("\n", " ")
                lines.append(
                    f"| `{issue.severity}` | `{issue.code}` | `{uid}` | "
                    f"`{fpath}` | `{field}` | {msg} |"
                )
        else:
            lines.extend(
                [
                    "",
                    "## Detailed Issues",
                    "",
                    "All JSON Schema and semantic catalog validation checks passed with "
                    "**0 errors** and **0 warnings**.",
                ]
            )

        return "\n".join(lines) + "\n"
