"""Catalog coverage analysis across all 7 Section 14 dimensions."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from cis_catalog.loaders.catalog_loader import CatalogLoader, LoadedBenchmark
from cis_catalog.models.enums import AssessmentType, TestStatus, VerificationStatus
from cis_catalog.models.rule import Rule
from cis_catalog.registry.benchmark_registry import (
    BenchmarkEntry,
    BenchmarkRegistry,
    cis_id_sort_key,
)
from cis_catalog.registry.profile_resolver import ProfileResolver
from cis_catalog.validators.catalog_validator import CatalogValidator
from cis_catalog.validators.schema_validator import ValidationReport


def _pct(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round((numerator / denominator) * 100.0, 2)


def _is_passing_test_status(status: TestStatus) -> bool:
    return status.value.upper() == "PASSING"


def _is_automated_spec_complete(rule: Rule) -> bool:
    return (
        bool(rule.audit_method.strip())
        and bool(rule.collector_type.strip())
        and len(rule.required_evidence) > 0
        and rule.expected_state is not None
        and bool(rule.evaluation_operator.value)
        and bool(rule.evaluation_logic.pass_condition)
        and bool(rule.evaluation_logic.fail_condition)
    )


def _has_manual_guidance(rule: Rule) -> bool:
    if rule.manual_review_requirements:
        return True
    return bool(rule.evaluation_logic.manual_review_condition)


class ProfileCoverageEntry(BaseModel):
    """Coverage breakdown for a single resolved CIS Benchmark profile."""

    model_config = ConfigDict(extra="forbid")

    profile_id: str
    title: str
    level: int | str
    target_environment: str
    inheritance_chain: list[str] = Field(default_factory=list)
    direct_rules: int = 0
    effective_rules: int = 0
    automated_rules: int = 0
    manual_rules: int = 0
    hybrid_rules: int = 0
    percentage_of_catalog: float = 0.0
    warnings: list[str] = Field(default_factory=list)


CIS_ID_PATTERN = re.compile(r"^\d+(?:\.\d+)+$")


@dataclass(frozen=True)
class OfficialCisIdValidationResult:
    """Validated and whitespace-normalized official CIS ID list check outcome."""

    normalized_ids: list[str]
    invalid_entries: list[str]
    duplicate_entries: list[str]
    whitespace_normalized: bool = False

    @property
    def is_valid(self) -> bool:
        """Return True only when all elements are valid CIS IDs without duplicates."""
        return not self.invalid_entries and not self.duplicate_entries


def validate_official_cis_ids(
    official_cis_ids: Sequence[Any],
) -> OfficialCisIdValidationResult:
    """Validate types, strip outer whitespace, enforce schema cis_id syntax, and check dupes."""
    if isinstance(official_cis_ids, (str, bytes)) or not isinstance(official_cis_ids, Sequence):
        return OfficialCisIdValidationResult(
            normalized_ids=[],
            invalid_entries=[
                "official_cis_ids must be a list/sequence of CIS ID strings, "
                f"got {type(official_cis_ids).__name__}"
            ],
            duplicate_entries=[],
        )

    normalized_ids: list[str] = []
    invalid_entries: list[str] = []
    positions_by_id: dict[str, list[int]] = {}
    whitespace_normalized = False

    for idx, raw_item in enumerate(official_cis_ids):
        if not isinstance(raw_item, str):
            invalid_entries.append(
                f"index {idx}: {raw_item!r} (expected str, got {type(raw_item).__name__})"
            )
            continue
        norm = raw_item.strip()
        if norm != raw_item:
            whitespace_normalized = True
        if not norm:
            invalid_entries.append(f"index {idx}: {raw_item!r} (empty/blank CIS ID)")
            continue
        if not CIS_ID_PATTERN.fullmatch(norm):
            invalid_entries.append(
                f"index {idx}: {raw_item!r} (does not match cis_id pattern ^\\d+(?:\\.\\d+)+$)"
            )
            continue
        normalized_ids.append(norm)
        positions_by_id.setdefault(norm, []).append(idx)

    duplicate_entries = [
        f"{cid!r} at indices {indices}"
        for cid, indices in positions_by_id.items()
        if len(indices) > 1
    ]
    return OfficialCisIdValidationResult(
        normalized_ids=normalized_ids,
        invalid_entries=invalid_entries,
        duplicate_entries=duplicate_entries,
        whitespace_normalized=whitespace_normalized,
    )


class OfficialBaselineInput(BaseModel):
    """User-supplied local official CIS ID baseline metadata for coverage comparison."""

    model_config = ConfigDict(extra="forbid")

    source: str = ""
    benchmark_id: str | None = None
    benchmark_version: str = ""
    complete_benchmark_coverage: bool = False
    official_total_recommendations: int | None = Field(default=None, ge=0)
    official_cis_ids: list[Any] = Field(default_factory=list)

    def validate_cis_ids(self) -> OfficialCisIdValidationResult:
        """Validate and normalize ``official_cis_ids`` using the shared helper."""
        return validate_official_cis_ids(self.official_cis_ids)


class MissingRulesDetails(BaseModel):
    """Honest gap accounting comparing official baseline, manifest, and catalog rules."""

    model_config = ConfigDict(extra="forbid")

    official_total_recommendations: int | None = None
    manifest_total_rules: int = 0
    catalog_total_rules: int = 0
    missing_from_catalog: list[str] = Field(default_factory=list)
    extra_in_catalog: list[str] = Field(default_factory=list)
    missing_count_vs_official: int | None = None
    official_matched_count: int | None = None
    official_missing_ids: list[str] = Field(default_factory=list)
    official_extra_ids: list[str] = Field(default_factory=list)
    official_coverage_status: str = "unavailable"
    official_coverage_percentage: float | None = None
    official_verification_blocker: str = ""


class BenchmarkCoverageReport(BaseModel):
    """Structured coverage report across all 7 Section 14 dimensions."""

    model_config = ConfigDict(extra="forbid")

    benchmark_id: str
    benchmark_version: str
    os_distribution: str
    os_version: str
    generated_at: str

    # Required Section 14 metrics
    total_official_recommendations: int | None = None
    total_catalog_rules: int
    verified_rules: int
    reference_verified_rules: int
    unverified_rules: int
    missing_rules: list[str] = Field(default_factory=list)
    missing_rules_details: MissingRulesDetails
    duplicate_rules: int = 0
    duplicate_rule_ids: list[str] = Field(default_factory=list)
    automated_rules: int
    manual_rules: int
    hybrid_rules: int = 0
    rules_with_tests: int
    rules_without_tests: int
    rules_without_tests_cis_ids: list[str] = Field(default_factory=list)
    rules_passing_tests: int
    rules_with_source_conflicts: int
    source_conflict_cis_ids: list[str] = Field(default_factory=list)
    rules_awaiting_official_verification: int = 0
    rules_blocked_by_licensing: int
    restricted_verbatim_content_rules: int = 0
    licensing_blocker_notes: str = ""

    # All 7 dimensions + section summary
    research_subset_comparison: dict[str, Any] | None = None
    dimensions: dict[str, Any] = Field(default_factory=dict)
    profile_coverage: list[ProfileCoverageEntry] = Field(default_factory=list)
    section_breakdown: list[dict[str, Any]] = Field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to a JSON-compatible dictionary."""
        return self.model_dump(mode="json")

    def to_json(self, indent: int = 2) -> str:
        """Serialize report to formatted JSON."""
        return json.dumps(self.to_dict(), indent=indent)

    def to_markdown(self) -> str:
        """Render full coverage report across all 7 Section 14 dimensions."""
        d1 = self.dimensions["official_benchmark_coverage"]
        d2 = self.dimensions["verified_rule_coverage"]
        d3 = self.dimensions["schema_validation_coverage"]
        d4 = self.dimensions["automated_specification_coverage"]
        d5 = self.dimensions["manual_recommendation_coverage"]
        d6 = self.dimensions["test_coverage"]

        official_str = (
            f"{d1['percentage']}%"
            if d1["available"] and d1["percentage"] is not None
            else "N/A"
        )
        official_total_str = (
            str(self.total_official_recommendations)
            if self.total_official_recommendations is not None
            else "`null` (unavailable)"
        )
        official_summary_note = (
            d1["notes"]
            if d1["available"]
            else f"Official coverage unavailable: {d1['notes']}"
        )

        official_missing_cnt = (
            str(self.missing_rules_details.missing_count_vs_official)
            if d1["available"] and self.missing_rules_details.missing_count_vs_official is not None
            else "N/A"
        )
        official_matched_str = (
            str(d1["matched_rules"])
            if d1["available"] and d1["matched_rules"] is not None
            else "N/A"
        )
        official_extra_str = (
            str(d1["extra_catalog_ids_count"])
            if d1["available"] and d1["extra_catalog_ids_count"] is not None
            else "N/A"
        )

        lines = [
            f"# Benchmark Coverage Report: {self.benchmark_id} v{self.benchmark_version}",
            "",
            f"- **Operating System**: `{self.os_distribution} {self.os_version}`",
            f"- **Generated At**: `{self.generated_at}`",
            f"- **Total Official Recommendations**: {official_total_str}",
            f"- **Official Benchmark Coverage**: {official_str}",
            "",
            "> **Honesty & Licensing Note**: "
            f"{self.missing_rules_details.official_verification_blocker}",
            "",
            "## Executive Summary Metrics (Section 14)",
            "",
            "| Metric | Value | Notes |",
            "|---|---:|---|",
            (
                f"| Total Official Recommendations | {official_total_str} "
                f"| {official_summary_note} |"
            ),
            f"| Total Catalog Rules | {self.total_catalog_rules} | Unique rules in catalog |",
            (
                f"| Officially Verified Rules (`OFFICIALLY_VERIFIED`) | {self.verified_rules} "
                "| Requires licensed CIS v2.0.0 PDF/XML |"
            ),
            (
                f"| Reference Verified Rules (`REFERENCE_VERIFIED`) "
                f"| {self.reference_verified_rules} "
                "| Cross-verified across MIT reference sources |"
            ),
            (
                f"| Source Conflict Rules (`SOURCE_CONFLICT`) "
                f"| {self.rules_with_source_conflicts} "
                "| Secondary NIST 800-53 R5 tag discrepancies |"
            ),
            (
                f"| Unverified / Needs Review Rules | {self.unverified_rules} "
                "| `UNVERIFIED` + `NEEDS_REVIEW` |"
            ),
            (
                f"| Missing Rules (Manifest vs Catalog) | {len(self.missing_rules)} "
                f"| Official missing: {official_missing_cnt} |"
            ),
            f"| Duplicate Rules | {self.duplicate_rules} | Duplicate `rule_uid` or `cis_id` |",
            f"| Automated Rules | {self.automated_rules} | Declarative machine-evaluable checks |",
            f"| Manual Rules | {self.manual_rules} | Administrator review required |",
            (
                f"| Rules With Authored Test Cases | {self.rules_with_tests} "
                "| Non-empty `test_cases` |"
            ),
            (
                f"| Rules Without Authored Test Cases | {self.rules_without_tests} "
                "| Empty `test_cases` |"
            ),
            (
                f"| Rules Passing Tests (`test_status == PASSING`) | {self.rules_passing_tests} "
                "| Execution pending test runner |"
            ),
            (
                f"| Rules Awaiting Official Verification | "
                f"{self.rules_awaiting_official_verification} "
                "| Missing `OFFICIALLY_VERIFIED` status |"
            ),
            (
                f"| Rules Blocked by Licensing / Distribution | {self.rules_blocked_by_licensing} "
                f"| {self.licensing_blocker_notes} |"
            ),
            "",
            "## 7 Coverage Dimensions",
            "",
            "### 1. Official Benchmark Coverage",
            f"- **Status**: `{d1['status']}`",
            f"- **Official Total**: {official_total_str}",
            f"- **Catalog Rules**: {d1['catalog_rules']}",
            f"- **Matched Official IDs**: {official_matched_str}",
            f"- **Missing Official IDs**: {official_missing_cnt}",
            f"- **Extra Catalog IDs**: {official_extra_str}",
            f"- **Coverage Percentage**: {official_str}",
            f"- **Notes**: {d1['notes']}",
            "",
            "### 2. Verified Rule Coverage",
            "| Verification Status | Count | % of Catalog |",
            "|---|---:|---:|",
            (
                f"| `OFFICIALLY_VERIFIED` | {d2['officially_verified']} "
                f"| {d2['officially_verified_percentage']}% |"
            ),
            (
                f"| `REFERENCE_VERIFIED` | {d2['reference_verified']} "
                f"| {d2['reference_verified_percentage']}% |"
            ),
            (
                f"| `SOURCE_CONFLICT` | {d2['source_conflict']} "
                f"| {d2['source_conflict_percentage']}% |"
            ),
            (
                f"| `UNVERIFIED` + `NEEDS_REVIEW` | {d2['unverified']} "
                f"| {d2['unverified_percentage']}% |"
            ),
            "",
            "### 3. Schema Validation Coverage",
            f"- **Catalog Valid**: `{d3['catalog_valid']}`",
            f"- **Checked Files**: {d3['checked_files']}",
            f"- **Checked Rules**: {d3['checked_rules']}",
            f"- **Valid Rules**: {d3['valid_rules']} ({d3['percentage']}%)",
            f"- **Errors / Warnings**: {d3['error_count']} errors, {d3['warning_count']} warnings",
            "",
            "### 4. Automated Specification Coverage",
            f"- **Total Automated Rules**: {d4['total_automated_rules']}",
            (
                f"- **Complete Declarative Specifications**: {d4['with_complete_specification']} "
                f"({d4['percentage']}%)"
            ),
            f"- **Incomplete Specifications**: {d4['without_complete_specification']}",
            "",
            "### 5. Manual Recommendation Coverage",
            f"- **Total Manual Rules**: {d5['total_manual_rules']}",
            (
                f"- **With Verification Guidance**: {d5['with_verification_guidance']} "
                f"({d5['percentage']}%)"
            ),
            f"- **Without Verification Guidance**: {d5['without_verification_guidance']}",
            "",
            "### 6. Test Coverage",
            (
                f"- **Rules With Authored `test_cases`**: {d6['rules_with_test_cases']} / "
                f"{d6['total_rules']} ({d6['authored_test_cases_percentage']}%)"
            ),
            (
                f"- **Rules Passing Tests (`test_status == PASSING`)**: "
                f"{d6['rules_passing_tests']} / {d6['total_rules']} "
                f"({d6['passing_tests_percentage']}%)"
            ),
            "- **Test Status Breakdown**: "
            + ", ".join(f"`{k}`: {v}" for k, v in sorted(d6["test_status_breakdown"].items())),
            "",
            "### 7. Profile Coverage",
            "",
            (
                "| Profile ID | Title | Inheritance Chain | Direct | Effective | Automated "
                "| Manual | % of Catalog |"
            ),
            "|---|---|---|---:|---:|---:|---:|---:|",
        ]
        for prof in self.profile_coverage:
            chain = " -> ".join(prof.inheritance_chain) if prof.inheritance_chain else "-"
            lines.append(
                f"| `{prof.profile_id}` | {prof.title} | `{chain}` | "
                f"{prof.direct_rules} | {prof.effective_rules} | "
                f"{prof.automated_rules} | {prof.manual_rules} | {prof.percentage_of_catalog}% |"
            )

        if self.section_breakdown:
            lines.extend(
                [
                    "",
                    "## Section Breakdown",
                    "",
                    "| Section | Title | Rules | Automated | Manual | `REFERENCE_VERIFIED` "
                    "| `SOURCE_CONFLICT` |",
                    "|---|---|---:|---:|---:|---:|---:|",
                ]
            )
            for sec in self.section_breakdown:
                lines.append(
                    f"| {sec['section_id']} | {sec['title']} | {sec['total_rules']} | "
                    f"{sec['automated_rules']} | {sec['manual_rules']} | "
                    f"{sec['reference_verified']} | {sec['source_conflict']} |"
                )

        return "\n".join(lines) + "\n"

    def profile_coverage_markdown(self) -> str:
        """Render standalone Markdown report for Profile Coverage (Dimension 7)."""
        lines = [
            f"# Profile Coverage Report: {self.benchmark_id} v{self.benchmark_version}",
            "",
            f"- **Operating System**: `{self.os_distribution} {self.os_version}`",
            f"- **Total Catalog Rules**: {self.total_catalog_rules}",
            f"- **Generated At**: `{self.generated_at}`",
            "",
            "```mermaid",
            "flowchart LR",
            "    L1S[\"level1-server\"] --> L2S[\"level2-server\"]",
            "    L1W[\"level1-workstation\"] --> L2W[\"level2-workstation\"]",
            "```",
            "",
            "## Resolved Profile Summary",
            "",
            (
                "| Profile ID | Title | Level | Target Env | Inheritance Chain | Direct Rules "
                "| Effective Rules | Automated | Manual | % of Catalog |"
            ),
            "|---|---|---:|---|---|---:|---:|---:|---:|---:|",
        ]
        for prof in self.profile_coverage:
            chain = " -> ".join(prof.inheritance_chain) if prof.inheritance_chain else "-"
            lines.append(
                f"| `{prof.profile_id}` | {prof.title} | {prof.level} "
                f"| {prof.target_environment} | "
                f"`{chain}` | {prof.direct_rules} | {prof.effective_rules} | "
                f"{prof.automated_rules} | {prof.manual_rules} | {prof.percentage_of_catalog}% |"
            )

        lines.extend(["", "## Profile Notes & Dependency Warnings", ""])
        any_warnings = False
        for prof in self.profile_coverage:
            if prof.warnings:
                any_warnings = True
                lines.append(f"### `{prof.profile_id}`")
                for warning in prof.warnings:
                    lines.append(f"- {warning}")
                lines.append("")
        if not any_warnings:
            lines.append("All profiles resolved cleanly with 0 dependency or conflict warnings.")

        return "\n".join(lines) + "\n"

    def missing_rules_markdown(self) -> str:
        """Render standalone Markdown report for Missing Rules and Verification Gaps."""
        details = self.missing_rules_details
        official_str = (
            str(details.official_total_recommendations)
            if details.official_total_recommendations is not None
            else "`null` (unavailable)"
        )
        official_cov_str = (
            f"{details.official_coverage_percentage}% "
            f"({details.official_matched_count}/{details.official_total_recommendations})"
            if details.official_coverage_status == "available"
            and details.official_coverage_percentage is not None
            else f"N/A ({details.official_verification_blocker})"
        )
        official_matched_str = (
            str(details.official_matched_count)
            if details.official_coverage_status == "available"
            and details.official_matched_count is not None
            else "N/A"
        )
        official_missing_str = (
            str(details.missing_count_vs_official)
            if details.official_coverage_status == "available"
            and details.missing_count_vs_official is not None
            else "N/A"
        )
        official_extra_str = (
            str(len(details.official_extra_ids))
            if details.official_coverage_status == "available"
            else "N/A"
        )
        lines = [
            f"# Missing Rules & Gap Report: {self.benchmark_id} v{self.benchmark_version}",
            "",
            f"- **Generated At**: `{self.generated_at}`",
            f"- **Official Total Recommendations**: {official_str}",
            f"- **Official Benchmark Coverage**: {official_cov_str}",
            (
                "- **Official ID Diff (Match / Missing / Extra)**: "
                f"{official_matched_str} / {official_missing_str} / {official_extra_str}"
            ),
            f"- **Manifest Total Rules**: {details.manifest_total_rules}",
            f"- **Catalog Total Rules**: {details.catalog_total_rules}",
            f"- **Missing From Catalog vs Manifest**: {len(details.missing_from_catalog)}",
            f"- **Extra in Catalog vs Manifest**: {len(details.extra_in_catalog)}",
            f"- **Duplicate Rules Detected**: {self.duplicate_rules}",
            "",
            "## 1. Official Benchmark Coverage & Verification Status",
            "",
            f"{details.official_verification_blocker}",
            "",
            f"- Official Benchmark Coverage Percentage: **{official_cov_str}**.",
            (
                "- Official ID Diff (Matched / Missing / Extra): "
                f"**{official_matched_str} / {official_missing_str} / {official_extra_str}**."
            ),
            (
                "- Rules awaiting official CIS v2.0.0 verification "
                "(`verification_status != OFFICIALLY_VERIFIED`): "
                f"**{self.rules_awaiting_official_verification}**."
            ),
            (
                "- Rules blocked by licensing / non-distributable content restrictions: "
                f"**{self.rules_blocked_by_licensing}**."
            ),
            "",
        ]
        if details.official_missing_ids:
            lines.append("### Official Recommendation IDs Missing From Catalog")
            for item in details.official_missing_ids:
                lines.append(f"- `{item}`")
            lines.append("")
        if details.official_extra_ids:
            lines.append("### Catalog Rule IDs Absent From Official Baseline")
            for item in details.official_extra_ids:
                lines.append(f"- `{item}`")
            lines.append("")
        lines.extend(["## 2. Manifest vs Catalog Consistency", ""])
        if details.missing_from_catalog:
            lines.append("### Rules Listed in Manifest but Missing From Catalog")
            for item in details.missing_from_catalog:
                lines.append(f"- `{item}`")
        else:
            lines.append(
                f"All **{details.manifest_total_rules}** rules listed in `manifest.yaml` are "
                "present in the catalog (**0** missing)."
            )

        if details.extra_in_catalog:
            lines.extend(["", "### Rules Present in Catalog but Absent From Manifest"])
            for item in details.extra_in_catalog:
                lines.append(f"- `{item}`")

        lines.extend(
            [
                "",
                f"## 3. Rules Without Authored Test Cases ({self.rules_without_tests})",
                "",
            ]
        )
        if self.rules_without_tests_cis_ids:
            for cis_id in self.rules_without_tests_cis_ids:
                lines.append(f"- `{cis_id}`")
        else:
            lines.append("All catalog rules include at least one authored test case.")

        lines.extend(
            [
                "",
                (
                    "## 4. Rules With Secondary Source Conflicts "
                    f"(`SOURCE_CONFLICT`: {self.rules_with_source_conflicts})"
                ),
                "",
                "The following CIS IDs carry `verification_status: SOURCE_CONFLICT` due to "
                "secondary NIST 800-53 Rev 5 tag discrepancies between `UBUNTU24-CIS` and "
                "`UBUNTU24-CIS-Audit`:",
                "",
            ]
        )
        if self.source_conflict_cis_ids:
            lines.append(", ".join(f"`{cid}`" for cid in self.source_conflict_cis_ids))
        else:
            lines.append("None.")

        return "\n".join(lines) + "\n"


class CoverageAnalyzer:
    """Computes Section 14 coverage metrics for a CIS Benchmark catalog entry."""

    def __init__(self, *, profile_resolver: ProfileResolver | None = None) -> None:
        self.profile_resolver = profile_resolver or ProfileResolver()

    def analyze(
        self,
        benchmark: BenchmarkEntry | LoadedBenchmark,
        *,
        validation_report: ValidationReport | None = None,
        schemas_dir: str | Path | None = None,
        official_cis_ids: Sequence[str] | None = None,
        official_benchmark_version: str | None = None,
        official_benchmark_id: str | None = None,
        official_source: str | None = None,
        official_baseline_complete: bool = False,
        official_baseline: OfficialBaselineInput | dict[str, Any] | None = None,
    ) -> BenchmarkCoverageReport:
        """Compute all 7 coverage dimensions and required summary metrics."""
        loaded_bm: LoadedBenchmark | None = None
        if isinstance(benchmark, LoadedBenchmark):
            loaded_bm = benchmark
            registry = BenchmarkRegistry()
            entry = registry.register_benchmark(benchmark)
        else:
            entry = benchmark

        rules = entry.rules
        total_rules = len(rules)

        # Validation report resolution
        if validation_report is None:
            validator = CatalogValidator(schemas_dir=schemas_dir)
            if loaded_bm is not None:
                validation_report = validator.validate_benchmark(loaded_bm)
            elif entry.metadata and entry.metadata.source_file:
                bm_dir = Path(entry.metadata.source_file).parent
                reloaded = CatalogLoader().load_benchmark_dir(bm_dir, strict=False)
                loaded_bm = reloaded
                validation_report = validator.validate_benchmark(reloaded)
            else:
                validation_report = ValidationReport()
                for rule in rules:
                    rule_dict = rule.model_dump(mode="json", by_alias=True, exclude_none=True)
                    validation_report.merge(
                        CatalogValidator(schemas_dir=None).validate_rule_dict(
                            rule_dict,
                            file_path=rule.source_file or "",
                            metadata=entry.metadata,
                            known_profiles=set(entry.profiles.keys()) or None,
                        )
                    )

        # 1. Official benchmark coverage & manifest diff
        catalog_official_total: int | None = None
        if entry.metadata and entry.metadata.official_total_recommendations is not None:
            catalog_official_total = entry.metadata.official_total_recommendations
        elif entry.manifest and entry.manifest.official_total_rules is not None:
            catalog_official_total = entry.manifest.official_total_rules

        supplied_official_total: int | None = None
        id_check: OfficialCisIdValidationResult | None = None
        if official_baseline is not None:
            parsed_baseline = (
                official_baseline
                if isinstance(official_baseline, OfficialBaselineInput)
                else OfficialBaselineInput.model_validate(official_baseline)
            )
            id_check = parsed_baseline.validate_cis_ids()
            official_cis_ids = parsed_baseline.official_cis_ids
            official_source = parsed_baseline.source
            official_benchmark_version = parsed_baseline.benchmark_version
            official_benchmark_id = parsed_baseline.benchmark_id
            official_baseline_complete = parsed_baseline.complete_benchmark_coverage
            supplied_official_total = parsed_baseline.official_total_recommendations

        # Keep trusted catalog/manifest total unless external baseline passes all acceptance checks
        official_total: int | None = catalog_official_total

        manifest_uids = (
            [m.rule_uid for m in entry.manifest.rules] if entry.manifest else []
        )
        catalog_uids = set(entry.rules_by_uid.keys())
        missing_from_catalog = sorted(set(manifest_uids) - catalog_uids)
        extra_in_catalog = (
            sorted(catalog_uids - set(manifest_uids)) if entry.manifest and manifest_uids else []
        )

        # Duplicate detection across loaded rule records + validation errors
        duplicate_ids: list[str] = []
        catalog_cis_counts = Counter(r.cis_id for r in rules)
        if loaded_bm is not None:
            uid_counts = Counter(
                r.rule.rule_uid for r in loaded_bm.rule_records if r.rule is not None
            )
            cis_counts = Counter(
                r.rule.cis_id for r in loaded_bm.rule_records if r.rule is not None
            )
            for uid, cnt in sorted(uid_counts.items()):
                if cnt > 1:
                    duplicate_ids.append(f"rule_uid:{uid} (x{cnt})")
            for cid, cnt in sorted(cis_counts.items()):
                if cnt > 1:
                    duplicate_ids.append(f"cis_id:{cid} (x{cnt})")
        else:
            for cid, cnt in sorted(catalog_cis_counts.items()):
                if cnt > 1:
                    duplicate_ids.append(f"cis_id:{cid} (x{cnt})")
        for issue in validation_report.errors:
            if issue.code in {"DUPLICATE_RULE_UID", "DUPLICATE_CIS_ID"}:
                marker = f"{issue.code}:{issue.rule_uid or issue.field_path}"
                if marker not in duplicate_ids:
                    duplicate_ids.append(marker)

        official_matched_count: int | None = None
        official_missing_ids: list[str] = []
        official_extra_ids: list[str] = []
        official_pct: float | None = None
        missing_vs_official: int | None = None
        official_status = "unavailable"
        research_subset_comparison: dict[str, Any] | None = None

        dup_catalog_cis = [
            d for d in duplicate_ids if d.startswith(("cis_id:", "DUPLICATE_CIS_ID:"))
        ]

        if official_cis_ids is None:
            if official_total is not None:
                official_notes = (
                    f"Official Benchmark coverage percentage is unavailable: "
                    f"official_total_recommendations={official_total} is recorded without "
                    "a verified official CIS ID set (file-count division is omitted)."
                )
                blocker_note = (
                    f"official_total_recommendations ({official_total}) is present without "
                    "an official CIS ID set; official coverage percentage and ID diff are "
                    "omitted."
                )
            else:
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable because "
                    "official_total_recommendations is null "
                    "(CIS WorkBench PDF requires authentication)."
                )
                blocker_note = (
                    "official_total_recommendations is null: official CIS Ubuntu Linux 24.04 LTS "
                    "Benchmark v2.0.0 PDF/XML is gated behind CIS WorkBench authentication "
                    "(CIS-WORKBENCH-AUTH-GATE). Percentage is intentionally omitted."
                )
        else:
            if id_check is None:
                id_check = validate_official_cis_ids(official_cis_ids)
            normalized_ids = id_check.normalized_ids
            has_benchmark_id = isinstance(official_benchmark_id, str) and bool(
                official_benchmark_id.strip()
            )
            has_source = isinstance(official_source, str) and bool(official_source.strip())
            has_version = isinstance(official_benchmark_version, str) and bool(
                official_benchmark_version.strip()
            )
            rejected_total_note = (
                f" (Rejected baseline declared total={supplied_official_total}; "
                "ignored for official metrics.)"
                if supplied_official_total is not None
                else ""
            )

            if has_benchmark_id and official_benchmark_id != entry.benchmark_id:
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable: official benchmark_id "
                    f"{official_benchmark_id!r} does not match catalog {entry.benchmark_id!r}."
                    f"{rejected_total_note}"
                )
                blocker_note = official_notes
            elif has_version and official_benchmark_version != entry.benchmark_version:
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable: official version "
                    f"{official_benchmark_version!r} does not match catalog benchmark version "
                    f"{entry.benchmark_version!r}.{rejected_total_note}"
                )
                blocker_note = official_notes
            elif (
                len(official_cis_ids) == 0
                or catalog_official_total == 0
                or supplied_official_total == 0
            ):
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable: official CIS ID "
                    f"baseline is empty (0 recommendations).{rejected_total_note}"
                )
                blocker_note = official_notes
            elif id_check.invalid_entries:
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable: invalid CIS ID "
                    f"entries in official_cis_ids ({'; '.join(id_check.invalid_entries)})."
                    f"{rejected_total_note}"
                )
                blocker_note = official_notes
            elif id_check.duplicate_entries:
                norm_hint = (
                    " after trimming outer whitespace"
                    if id_check.whitespace_normalized
                    else ""
                )
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable: duplicate IDs "
                    f"detected in official_cis_ids{norm_hint} "
                    f"({'; '.join(id_check.duplicate_entries)}).{rejected_total_note}"
                )
                blocker_note = official_notes
            elif dup_catalog_cis:
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable: duplicate CIS IDs "
                    f"detected in catalog before ID-set matching.{rejected_total_note}"
                )
                blocker_note = official_notes
            elif (
                not has_benchmark_id
                or not has_source
                or not official_baseline_complete
                or not has_version
            ):
                # Missing identity, provenance, or completeness: record as research subset only
                subset_set = set(normalized_ids)
                catalog_set = {r.cis_id for r in rules}
                subset_matched = catalog_set & subset_set
                research_subset_comparison = {
                    "is_official_coverage": False,
                    "benchmark_id": (
                        official_benchmark_id.strip()
                        if has_benchmark_id and official_benchmark_id is not None
                        else None
                    ),
                    "source": (
                        official_source.strip()
                        if has_source and official_source is not None
                        else None
                    ),
                    "benchmark_version": (
                        official_benchmark_version.strip()
                        if has_version and official_benchmark_version is not None
                        else None
                    ),
                    "complete_benchmark_coverage": official_baseline_complete,
                    "subset_ids_count": len(subset_set),
                    "matched_rules": len(subset_matched),
                    "subset_match_percentage": _pct(len(subset_matched), len(subset_set)),
                    "missing_from_catalog": sorted(
                        subset_set - catalog_set, key=cis_id_sort_key
                    ),
                    "catalog_only_rules_count": len(catalog_set - subset_set),
                }
                missing_reqs: list[str] = []
                if not has_benchmark_id:
                    missing_reqs.append("benchmark_id")
                if not has_source:
                    missing_reqs.append("verified source attribution")
                if not has_version:
                    missing_reqs.append("benchmark_version")
                if not official_baseline_complete:
                    missing_reqs.append("complete-benchmark confirmation")
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable: supplied ID set "
                    f"lacks {', '.join(missing_reqs)} (recorded under research_subset_comparison "
                    f"only).{rejected_total_note}"
                )
                blocker_note = official_notes
            elif (
                catalog_official_total is not None
                and supplied_official_total is not None
                and catalog_official_total != supplied_official_total
            ):
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable: baseline "
                    f"declared total={supplied_official_total} conflicts with catalog "
                    f"metadata/manifest official_total_recommendations={catalog_official_total}."
                )
                blocker_note = official_notes
            elif (
                catalog_official_total is not None
                and catalog_official_total != len(normalized_ids)
            ):
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable: "
                    f"catalog official_total_recommendations={catalog_official_total} conflicts "
                    f"with len(official_cis_ids)={len(normalized_ids)}.{rejected_total_note}"
                )
                blocker_note = official_notes
            elif (
                supplied_official_total is not None
                and supplied_official_total != len(normalized_ids)
            ):
                official_notes = (
                    "Official Benchmark coverage percentage is unavailable: "
                    f"supplied official_total_recommendations={supplied_official_total} conflicts "
                    f"with len(official_cis_ids)={len(normalized_ids)} "
                    "(ignored for official metrics)."
                )
                blocker_note = official_notes
            else:
                official_set = set(normalized_ids)
                catalog_set = {r.cis_id for r in rules}
                matched_ids = catalog_set & official_set
                official_missing_ids = sorted(
                    official_set - catalog_set, key=cis_id_sort_key
                )
                official_extra_ids = sorted(
                    catalog_set - official_set, key=cis_id_sort_key
                )
                official_matched_count = len(matched_ids)
                missing_vs_official = len(official_missing_ids)
                official_total = len(official_set)
                official_pct = _pct(official_matched_count, official_total)
                official_status = "available"
                official_notes = (
                    f"Catalog matches {official_matched_count} of {official_total} official "
                    f"CIS recommendation IDs ({official_pct}%; source={official_source!r}); "
                    f"missing={missing_vs_official}, extra={len(official_extra_ids)}."
                )
                blocker_note = official_notes

        missing_details = MissingRulesDetails(
            official_total_recommendations=official_total,
            manifest_total_rules=len(manifest_uids),
            catalog_total_rules=total_rules,
            missing_from_catalog=missing_from_catalog,
            extra_in_catalog=extra_in_catalog,
            missing_count_vs_official=missing_vs_official,
            official_matched_count=official_matched_count,
            official_missing_ids=official_missing_ids,
            official_extra_ids=official_extra_ids,
            official_coverage_status=official_status,
            official_coverage_percentage=official_pct,
            official_verification_blocker=blocker_note,
        )

        # 2. Verification status counts
        verif_counts = Counter(r.verification_status for r in rules)
        officially_verified = verif_counts[VerificationStatus.OFFICIALLY_VERIFIED]
        reference_verified = verif_counts[VerificationStatus.REFERENCE_VERIFIED]
        source_conflict_rules = sorted(
            [
                r.cis_id
                for r in rules
                if r.verification_status == VerificationStatus.SOURCE_CONFLICT
            ],
            key=cis_id_sort_key,
        )
        source_conflict_count = len(source_conflict_rules)
        unverified_count = (
            verif_counts[VerificationStatus.UNVERIFIED]
            + verif_counts[VerificationStatus.NEEDS_REVIEW]
        )

        # 3. Schema validation coverage
        failing_rule_uids = {
            issue.rule_uid
            for issue in validation_report.errors
            if issue.rule_uid is not None
        }
        invalid_rule_count = len(failing_rule_uids)
        valid_rule_count = max(0, total_rules - invalid_rule_count)

        # 4 & 5. Automated vs Manual specification coverage
        automated_list = [r for r in rules if r.assessment_type == AssessmentType.AUTOMATED]
        manual_list = [r for r in rules if r.assessment_type == AssessmentType.MANUAL]
        hybrid_list = [r for r in rules if r.assessment_type == AssessmentType.HYBRID]

        auto_complete = [r for r in automated_list if _is_automated_spec_complete(r)]
        auto_incomplete_ids = [
            r.cis_id for r in automated_list if not _is_automated_spec_complete(r)
        ]

        manual_guided = [r for r in manual_list if _has_manual_guidance(r)]
        manual_unguided_ids = [r.cis_id for r in manual_list if not _has_manual_guidance(r)]

        # 6. Test coverage (honest: test_cases authored vs test_status == PASSING)
        rules_with_tests = sum(1 for r in rules if len(r.test_cases) > 0)
        rules_without_tests_ids = [r.cis_id for r in rules if len(r.test_cases) == 0]
        rules_without_tests = len(rules_without_tests_ids)
        rules_passing_tests = sum(1 for r in rules if _is_passing_test_status(r.test_status))
        test_status_breakdown = dict(sorted(Counter(r.test_status.value for r in rules).items()))

        # Licensing / gated source blockers (distinct from awaiting official verification)
        restricted_verbatim = sum(
            1
            for r in rules
            if not r.distributable
            or r.license_restriction.value in {"restricted_no_redistribute", "user_supplied_only"}
        )
        awaiting_official = sum(
            1 for r in rules if r.verification_status != VerificationStatus.OFFICIALLY_VERIFIED
        )
        licensing_notes = (
            f"{awaiting_official} rules awaiting official CIS v2.0.0 PDF verification; "
            f"{restricted_verbatim} rules blocked by licensing/distribution restrictions."
        )

        # 7. Profile coverage via ProfileResolver
        profile_entries: list[ProfileCoverageEntry] = []
        profile_keys = list(entry.profiles.keys())
        if not profile_keys and entry.metadata:
            profile_keys = list(entry.metadata.profiles)

        for pid in profile_keys:
            resolved = self.profile_resolver.resolve(entry, pid)
            prof_def = entry.profiles.get(pid)
            if prof_def and prof_def.included_rules:
                direct_count = len(prof_def.included_rules)
            else:
                direct_count = sum(
                    1 for r in rules if pid in r.profiles or pid in r.supported_profiles
                )

            eff_rules = resolved.rules
            p_auto = sum(1 for r in eff_rules if r.assessment_type == AssessmentType.AUTOMATED)
            p_manual = sum(1 for r in eff_rules if r.assessment_type == AssessmentType.MANUAL)
            p_hybrid = sum(1 for r in eff_rules if r.assessment_type == AssessmentType.HYBRID)

            profile_entries.append(
                ProfileCoverageEntry(
                    profile_id=resolved.profile_id,
                    title=prof_def.title if prof_def else pid,
                    level=prof_def.level if prof_def else "unknown",
                    target_environment=prof_def.target_environment if prof_def else "unknown",
                    inheritance_chain=resolved.inheritance_chain,
                    direct_rules=direct_count,
                    effective_rules=len(eff_rules),
                    automated_rules=p_auto,
                    manual_rules=p_manual,
                    hybrid_rules=p_hybrid,
                    percentage_of_catalog=_pct(len(eff_rules), total_rules),
                    warnings=resolved.warnings,
                )
            )

        # Section breakdown
        section_titles: dict[str, str] = {}
        if entry.metadata:
            for sec in entry.metadata.sections:
                section_titles[sec.section_id] = sec.title

        rules_by_sec: dict[str, list[Rule]] = {}
        for rule in rules:
            rules_by_sec.setdefault(rule.section_id, []).append(rule)

        section_breakdown: list[dict[str, Any]] = []
        for sec_id in sorted(rules_by_sec, key=cis_id_sort_key):
            sec_rules = rules_by_sec[sec_id]
            section_breakdown.append(
                {
                    "section_id": sec_id,
                    "title": section_titles.get(sec_id, f"Section {sec_id}"),
                    "total_rules": len(sec_rules),
                    "automated_rules": sum(
                        1 for r in sec_rules if r.assessment_type == AssessmentType.AUTOMATED
                    ),
                    "manual_rules": sum(
                        1 for r in sec_rules if r.assessment_type == AssessmentType.MANUAL
                    ),
                    "reference_verified": sum(
                        1
                        for r in sec_rules
                        if r.verification_status == VerificationStatus.REFERENCE_VERIFIED
                    ),
                    "source_conflict": sum(
                        1
                        for r in sec_rules
                        if r.verification_status == VerificationStatus.SOURCE_CONFLICT
                    ),
                }
            )

        dimensions: dict[str, Any] = {
            "official_benchmark_coverage": {
                "available": official_status == "available",
                "status": official_status,
                "official_total_recommendations": official_total,
                "catalog_rules": total_rules,
                "matched_rules": official_matched_count,
                "missing_official_ids_count": (
                    len(official_missing_ids) if official_status == "available" else None
                ),
                "extra_catalog_ids_count": (
                    len(official_extra_ids) if official_status == "available" else None
                ),
                "percentage": official_pct,
                "notes": official_notes,
            },
            "verified_rule_coverage": {
                "total_rules": total_rules,
                "officially_verified": officially_verified,
                "officially_verified_percentage": _pct(officially_verified, total_rules),
                "reference_verified": reference_verified,
                "reference_verified_percentage": _pct(reference_verified, total_rules),
                "source_conflict": source_conflict_count,
                "source_conflict_percentage": _pct(source_conflict_count, total_rules),
                "unverified": unverified_count,
                "unverified_percentage": _pct(unverified_count, total_rules),
                "needs_review": verif_counts[VerificationStatus.NEEDS_REVIEW],
            },
            "schema_validation_coverage": {
                "catalog_valid": validation_report.valid,
                "checked_files": validation_report.checked_files,
                "checked_rules": validation_report.checked_rules or total_rules,
                "valid_rules": valid_rule_count,
                "invalid_rules": invalid_rule_count,
                "percentage": _pct(valid_rule_count, total_rules),
                "error_count": len(validation_report.errors),
                "warning_count": len(validation_report.warnings),
            },
            "automated_specification_coverage": {
                "total_automated_rules": len(automated_list),
                "with_complete_specification": len(auto_complete),
                "without_complete_specification": len(auto_incomplete_ids),
                "percentage": _pct(len(auto_complete), len(automated_list)),
                "incomplete_cis_ids": auto_incomplete_ids,
            },
            "manual_recommendation_coverage": {
                "total_manual_rules": len(manual_list),
                "with_verification_guidance": len(manual_guided),
                "without_verification_guidance": len(manual_unguided_ids),
                "percentage": _pct(len(manual_guided), len(manual_list)),
                "missing_guidance_cis_ids": manual_unguided_ids,
            },
            "test_coverage": {
                "total_rules": total_rules,
                "rules_with_test_cases": rules_with_tests,
                "rules_without_test_cases": rules_without_tests,
                "authored_test_cases_percentage": _pct(rules_with_tests, total_rules),
                "rules_passing_tests": rules_passing_tests,
                "passing_tests_percentage": _pct(rules_passing_tests, total_rules),
                "test_status_breakdown": test_status_breakdown,
                "rules_without_tests_cis_ids": rules_without_tests_ids,
            },
            "profile_coverage": [p.model_dump(mode="json") for p in profile_entries],
        }

        return BenchmarkCoverageReport(
            benchmark_id=entry.benchmark_id,
            benchmark_version=entry.benchmark_version,
            os_distribution=entry.os_distribution,
            os_version=entry.os_version,
            generated_at=datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            total_official_recommendations=official_total,
            total_catalog_rules=total_rules,
            verified_rules=officially_verified,
            reference_verified_rules=reference_verified,
            unverified_rules=unverified_count,
            missing_rules=missing_from_catalog,
            missing_rules_details=missing_details,
            duplicate_rules=len(duplicate_ids),
            duplicate_rule_ids=duplicate_ids,
            automated_rules=len(automated_list),
            manual_rules=len(manual_list),
            hybrid_rules=len(hybrid_list),
            rules_with_tests=rules_with_tests,
            rules_without_tests=rules_without_tests,
            rules_without_tests_cis_ids=rules_without_tests_ids,
            rules_passing_tests=rules_passing_tests,
            rules_with_source_conflicts=source_conflict_count,
            source_conflict_cis_ids=source_conflict_rules,
            rules_awaiting_official_verification=awaiting_official,
            rules_blocked_by_licensing=restricted_verbatim,
            restricted_verbatim_content_rules=restricted_verbatim,
            licensing_blocker_notes=licensing_notes,
            research_subset_comparison=research_subset_comparison,
            dimensions=dimensions,
            profile_coverage=profile_entries,
            section_breakdown=section_breakdown,
        )
