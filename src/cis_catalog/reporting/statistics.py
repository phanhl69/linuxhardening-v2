"""Filtered and full statistical breakdowns across a BenchmarkRegistry."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from cis_catalog.models.enums import (
    AssessmentType,
    ImplementationStatus,
    Severity,
    VerificationStatus,
)
from cis_catalog.registry.benchmark_registry import BenchmarkRegistry, cis_id_sort_key


def _sort_breakdown(counts: Counter[str], *, natural_keys: bool = False) -> dict[str, int]:
    key_fn = cis_id_sort_key if natural_keys else str
    return {k: counts[k] for k in sorted(counts, key=key_fn)}


class CatalogStatisticsReport(BaseModel):
    """Structured statistical breakdown across filtered or full catalog rules."""

    model_config = ConfigDict(extra="forbid")

    total_benchmarks: int
    total_rules: int
    applied_filters: dict[str, str] = Field(default_factory=dict)
    by_section: dict[str, int] = Field(default_factory=dict)
    by_profile: dict[str, int] = Field(default_factory=dict)
    by_severity: dict[str, int] = Field(default_factory=dict)
    by_severity_source: dict[str, int] = Field(default_factory=dict)
    by_assessment_type: dict[str, int] = Field(default_factory=dict)
    by_verification_status: dict[str, int] = Field(default_factory=dict)
    by_implementation_status: dict[str, int] = Field(default_factory=dict)
    by_audit_method: dict[str, int] = Field(default_factory=dict)
    by_evaluation_operator: dict[str, int] = Field(default_factory=dict)
    by_test_status: dict[str, int] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize statistics report to a JSON-compatible dictionary."""
        return self.model_dump(mode="json")

    def to_json(self, indent: int = 2) -> str:
        """Serialize statistics report to formatted JSON."""
        return json.dumps(self.to_dict(), indent=indent)

    def to_markdown(self, title: str = "Catalog Statistics Report") -> str:
        """Render statistics breakdowns as a Markdown report."""
        lines = [
            f"# {title}",
            "",
            f"- **Benchmarks Indexed**: {self.total_benchmarks}",
            f"- **Matching Rules**: {self.total_rules}",
        ]
        if self.applied_filters:
            filter_str = ", ".join(f"`{k}={v}`" for k, v in sorted(self.applied_filters.items()))
            lines.append(f"- **Applied Filters**: {filter_str}")
        else:
            lines.append("- **Applied Filters**: None (full catalog)")

        sections: list[tuple[str, dict[str, int]]] = [
            ("By Section", self.by_section),
            ("By Profile", self.by_profile),
            ("By Severity", self.by_severity),
            ("By Severity Source", self.by_severity_source),
            ("By Assessment Type", self.by_assessment_type),
            ("By Verification Status", self.by_verification_status),
            ("By Implementation Status", self.by_implementation_status),
            ("By Audit Method", self.by_audit_method),
            ("By Evaluation Operator", self.by_evaluation_operator),
            ("By Test Status", self.by_test_status),
        ]

        for heading, mapping in sections:
            lines.extend(["", f"## {heading}", "", "| Category | Count |", "|---|---:|"])
            if mapping:
                for key, count in mapping.items():
                    lines.append(f"| `{key}` | {count} |")
            else:
                lines.append("| *(none)* | 0 |")

        return "\n".join(lines) + "\n"


class StatisticsAnalyzer:
    """Computes full or filtered statistics across a ``BenchmarkRegistry``."""

    def __init__(self, registry: BenchmarkRegistry | None = None) -> None:
        self._registry = registry

    def analyze(
        self,
        registry: BenchmarkRegistry | None = None,
        *,
        os_distribution: str | None = None,
        os_version: str | None = None,
        benchmark_id: str | None = None,
        benchmark_version: str | None = None,
        section_id: str | None = None,
        profile: str | None = None,
        severity: Severity | str | None = None,
        assessment_type: AssessmentType | str | None = None,
        verification_status: VerificationStatus | str | None = None,
        implementation_status: ImplementationStatus | str | None = None,
    ) -> CatalogStatisticsReport:
        """Compute rule statistics matching optional filter criteria."""
        target_registry = registry or self._registry
        if target_registry is None:
            raise ValueError("A BenchmarkRegistry instance must be provided.")

        rules = target_registry.list_rules(
            os_distribution=os_distribution,
            os_version=os_version,
            benchmark_id=benchmark_id,
            benchmark_version=benchmark_version,
            section_id=section_id,
            profile=profile,
            severity=severity,
            assessment_type=assessment_type,
            verification_status=verification_status,
            implementation_status=implementation_status,
        )

        raw_filters: dict[
            str,
            str | Severity | AssessmentType | VerificationStatus | ImplementationStatus | None,
        ] = {
            "os_distribution": os_distribution,
            "os_version": os_version,
            "benchmark_id": benchmark_id,
            "benchmark_version": benchmark_version,
            "section_id": section_id,
            "profile": profile,
            "severity": severity,
            "assessment_type": assessment_type,
            "verification_status": verification_status,
            "implementation_status": implementation_status,
        }
        applied_filters: dict[str, str] = {
            k: (v.value if hasattr(v, "value") else str(v))
            for k, v in raw_filters.items()
            if v is not None
        }

        by_section: Counter[str] = Counter()
        by_profile: Counter[str] = Counter()
        by_severity: Counter[str] = Counter()
        by_severity_source: Counter[str] = Counter()
        by_assessment: Counter[str] = Counter()
        by_verification: Counter[str] = Counter()
        by_implementation: Counter[str] = Counter()
        by_audit_method: Counter[str] = Counter()
        by_operator: Counter[str] = Counter()
        by_test_status: Counter[str] = Counter()

        for rule in rules:
            by_section[rule.section_id] += 1
            for prof in rule.profiles:
                by_profile[prof] += 1
            by_severity[rule.severity.value] += 1
            by_severity_source[rule.severity_source.value] += 1
            by_assessment[rule.assessment_type.value] += 1
            by_verification[rule.verification_status.value] += 1
            by_implementation[rule.implementation_status.value] += 1
            by_audit_method[rule.audit_method] += 1
            by_operator[rule.evaluation_operator.value] += 1
            by_test_status[rule.test_status.value] += 1

        benchmarks_count = len(
            target_registry.list_benchmarks(
                os_distribution=os_distribution,
                os_version=os_version,
            )
        )

        return CatalogStatisticsReport(
            total_benchmarks=benchmarks_count,
            total_rules=len(rules),
            applied_filters=applied_filters,
            by_section=_sort_breakdown(by_section, natural_keys=True),
            by_profile=_sort_breakdown(by_profile),
            by_severity=_sort_breakdown(by_severity),
            by_severity_source=_sort_breakdown(by_severity_source),
            by_assessment_type=_sort_breakdown(by_assessment),
            by_verification_status=_sort_breakdown(by_verification),
            by_implementation_status=_sort_breakdown(by_implementation),
            by_audit_method=_sort_breakdown(by_audit_method),
            by_evaluation_operator=_sort_breakdown(by_operator),
            by_test_status=_sort_breakdown(by_test_status),
        )
