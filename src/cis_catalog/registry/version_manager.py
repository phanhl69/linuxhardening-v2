"""Benchmark version comparison and diff reporting (Section 12)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from cis_catalog.models.rule import Rule
from cis_catalog.registry.benchmark_registry import BenchmarkEntry, cis_id_sort_key


class RuleDiffEntry(BaseModel):
    """Detailed change record for a single rule across two benchmark versions."""

    model_config = ConfigDict(extra="forbid")

    change_kind: Literal["added", "removed", "modified", "renumbered"]
    cis_id_old: str | None = None
    cis_id_new: str | None = None
    rule_uid_old: str | None = None
    rule_uid_new: str | None = None
    title_old: str | None = None
    title_new: str | None = None
    changed_categories: list[str] = Field(default_factory=list)
    field_diffs: dict[str, tuple[Any, Any]] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class BenchmarkDiffReport(BaseModel):
    """Structured diff comparing two CIS Benchmark versions (Section 12)."""

    model_config = ConfigDict(extra="forbid")

    old_benchmark_id: str
    old_version: str
    new_benchmark_id: str
    new_version: str
    added_rules: list[RuleDiffEntry] = Field(default_factory=list)
    removed_rules: list[RuleDiffEntry] = Field(default_factory=list)
    modified_rules: list[RuleDiffEntry] = Field(default_factory=list)
    renumbered_rules: list[RuleDiffEntry] = Field(default_factory=list)
    unchanged_count: int = 0
    changed_profiles: list[RuleDiffEntry] = Field(default_factory=list)
    changed_assessment_types: list[RuleDiffEntry] = Field(default_factory=list)
    changed_applicability: list[RuleDiffEntry] = Field(default_factory=list)
    changed_expected_configuration: list[RuleDiffEntry] = Field(default_factory=list)
    changed_remediation: list[RuleDiffEntry] = Field(default_factory=list)

    def to_markdown(self) -> str:
        """Render a human-readable Markdown Benchmark Diff Report."""
        lines = [
            f"# Benchmark Diff Report: {self.old_benchmark_id} {self.old_version} -> "
            f"{self.new_benchmark_id} {self.new_version}",
            "",
            "## Summary",
            f"- Added rules: {len(self.added_rules)}",
            f"- Removed rules: {len(self.removed_rules)}",
            f"- Modified rules: {len(self.modified_rules)}",
            f"- Renumbered rules: {len(self.renumbered_rules)}",
            f"- Unchanged rules: {self.unchanged_count}",
            f"- Changed profiles: {len(self.changed_profiles)}",
            f"- Changed assessment types: {len(self.changed_assessment_types)}",
            f"- Changed applicability: {len(self.changed_applicability)}",
            f"- Changed expected configuration: {len(self.changed_expected_configuration)}",
            f"- Changed remediation requirements: {len(self.changed_remediation)}",
        ]
        return "\n".join(lines) + "\n"


_APPLICABILITY_FIELDS = (
    "supported_operating_systems",
    "supported_os_versions",
    "supported_profiles",
    "required_packages",
    "required_services",
    "required_capabilities",
    "applicability_conditions",
    "dependencies",
    "conflicts",
    "alternative_group",
    "not_applicable_conditions",
)
_EXPECTED_CONFIG_FIELDS = (
    "audit_method",
    "collector_type",
    "expected_state",
    "evaluation_operator",
    "evaluation_conditions",
    "configuration_precedence",
)
_REMEDIATION_FIELDS = (
    "remediation_summary",
    "recommended_state",
    "remediation_type",
    "remediation_impact",
    "change_risk",
    "approval_required",
    "backup_required",
    "restart_required",
    "reboot_required",
    "rollback_supported",
)


def _normalize_title(title: str) -> str:
    return " ".join(title.lower().split())


def _diff_rule_pair(
    old_rule: Rule,
    new_rule: Rule,
    *,
    renumbered: bool = False,
) -> tuple[list[str], dict[str, tuple[Any, Any]]]:
    field_diffs: dict[str, tuple[Any, Any]] = {}
    categories: list[str] = []

    if sorted(old_rule.profiles) != sorted(new_rule.profiles):
        field_diffs["profiles"] = (old_rule.profiles, new_rule.profiles)
        categories.append("profiles")

    if old_rule.assessment_type != new_rule.assessment_type:
        field_diffs["assessment_type"] = (
            old_rule.assessment_type.value,
            new_rule.assessment_type.value,
        )
        categories.append("assessment_type")

    if old_rule.severity != new_rule.severity:
        field_diffs["severity"] = (old_rule.severity.value, new_rule.severity.value)
        categories.append("severity")

    if old_rule.title != new_rule.title:
        field_diffs["title"] = (old_rule.title, new_rule.title)
        categories.append("title")

    for field_name in _APPLICABILITY_FIELDS:
        old_val = getattr(old_rule, field_name)
        new_val = getattr(new_rule, field_name)
        if old_val != new_val:
            field_diffs[field_name] = (old_val, new_val)
            if "applicability" not in categories:
                categories.append("applicability")

    for field_name in _EXPECTED_CONFIG_FIELDS:
        old_val = getattr(old_rule, field_name)
        new_val = getattr(new_rule, field_name)
        if old_val != new_val:
            old_out = old_val.value if hasattr(old_val, "value") else old_val
            new_out = new_val.value if hasattr(new_val, "value") else new_val
            field_diffs[field_name] = (old_out, new_out)
            if "expected_configuration" not in categories:
                categories.append("expected_configuration")

    old_logic = old_rule.evaluation_logic.model_dump(by_alias=True)
    new_logic = new_rule.evaluation_logic.model_dump(by_alias=True)
    if old_logic != new_logic:
        field_diffs["evaluation_logic"] = (old_logic, new_logic)
        if "expected_configuration" not in categories:
            categories.append("expected_configuration")

    for field_name in _REMEDIATION_FIELDS:
        old_val = getattr(old_rule, field_name)
        new_val = getattr(new_rule, field_name)
        if old_val != new_val:
            old_out = old_val.value if hasattr(old_val, "value") else old_val
            new_out = new_val.value if hasattr(new_val, "value") else new_val
            field_diffs[field_name] = (old_out, new_out)
            if "remediation" not in categories:
                categories.append("remediation")

    if renumbered and "renumbered" not in categories:
        categories.append("renumbered")

    return categories, field_diffs


class VersionManager:
    """Compares two benchmark releases without assuming identical CIS IDs are unchanged."""

    def compare_benchmarks(
        self,
        old_benchmark: BenchmarkEntry,
        new_benchmark: BenchmarkEntry,
    ) -> BenchmarkDiffReport:
        report = BenchmarkDiffReport(
            old_benchmark_id=old_benchmark.benchmark_id,
            old_version=old_benchmark.benchmark_version,
            new_benchmark_id=new_benchmark.benchmark_id,
            new_version=new_benchmark.benchmark_version,
        )

        old_by_uid = old_benchmark.rules_by_uid
        old_by_cis = old_benchmark.rules_by_cis_id
        new_by_cis = new_benchmark.rules_by_cis_id

        matched_old_uids: set[str] = set()
        matched_new_uids: set[str] = set()

        def _record_category_buckets(entry: RuleDiffEntry) -> None:
            if "profiles" in entry.changed_categories:
                report.changed_profiles.append(entry)
            if "assessment_type" in entry.changed_categories:
                report.changed_assessment_types.append(entry)
            if "applicability" in entry.changed_categories:
                report.changed_applicability.append(entry)
            if "expected_configuration" in entry.changed_categories:
                report.changed_expected_configuration.append(entry)
            if "remediation" in entry.changed_categories:
                report.changed_remediation.append(entry)

        # 1. Detect explicit renumbering via `supersedes` when CIS ID changed
        for new_rule in new_benchmark.rules:
            for prev_uid in new_rule.supersedes:
                old_rule = old_by_uid.get(prev_uid)
                if old_rule is not None and old_rule.cis_id != new_rule.cis_id:
                    matched_old_uids.add(old_rule.rule_uid)
                    matched_new_uids.add(new_rule.rule_uid)
                    categories, diffs = _diff_rule_pair(old_rule, new_rule, renumbered=True)
                    entry = RuleDiffEntry(
                        change_kind="renumbered",
                        cis_id_old=old_rule.cis_id,
                        cis_id_new=new_rule.cis_id,
                        rule_uid_old=old_rule.rule_uid,
                        rule_uid_new=new_rule.rule_uid,
                        title_old=old_rule.title,
                        title_new=new_rule.title,
                        changed_categories=categories,
                        field_diffs=diffs,
                        notes=["Matched via supersedes reference"],
                    )
                    report.renumbered_rules.append(entry)
                    _record_category_buckets(entry)
                    break

        # 2. Match rules sharing CIS ID and verify if requirements actually stayed identical
        for cis_id in sorted(set(old_by_cis) & set(new_by_cis), key=cis_id_sort_key):
            old_rule = old_by_cis[cis_id]
            new_rule = new_by_cis[cis_id]
            if old_rule.rule_uid in matched_old_uids or new_rule.rule_uid in matched_new_uids:
                continue
            matched_old_uids.add(old_rule.rule_uid)
            matched_new_uids.add(new_rule.rule_uid)

            categories, diffs = _diff_rule_pair(old_rule, new_rule, renumbered=False)
            if not diffs:
                report.unchanged_count += 1
            else:
                notes: list[str] = []
                if _normalize_title(old_rule.title) != _normalize_title(new_rule.title):
                    notes.append(
                        "Same cis_id has a different title across versions; "
                        "verify requirement identity"
                    )
                entry = RuleDiffEntry(
                    change_kind="modified",
                    cis_id_old=old_rule.cis_id,
                    cis_id_new=new_rule.cis_id,
                    rule_uid_old=old_rule.rule_uid,
                    rule_uid_new=new_rule.rule_uid,
                    title_old=old_rule.title,
                    title_new=new_rule.title,
                    changed_categories=categories,
                    field_diffs=diffs,
                    notes=notes,
                )
                report.modified_rules.append(entry)
                _record_category_buckets(entry)

        # 3. Heuristic renumber detection for remaining unmatched rules with identical title
        unmatched_old_by_title: dict[str, list[Rule]] = {}
        for old_rule in old_benchmark.rules:
            if old_rule.rule_uid not in matched_old_uids:
                unmatched_old_by_title.setdefault(_normalize_title(old_rule.title), []).append(
                    old_rule
                )

        for new_rule in new_benchmark.rules:
            if new_rule.rule_uid in matched_new_uids:
                continue
            norm_title = _normalize_title(new_rule.title)
            candidates = unmatched_old_by_title.get(norm_title, [])
            if len(candidates) == 1 and candidates[0].rule_uid not in matched_old_uids:
                old_rule = candidates[0]
                matched_old_uids.add(old_rule.rule_uid)
                matched_new_uids.add(new_rule.rule_uid)
                categories, diffs = _diff_rule_pair(old_rule, new_rule, renumbered=True)
                entry = RuleDiffEntry(
                    change_kind="renumbered",
                    cis_id_old=old_rule.cis_id,
                    cis_id_new=new_rule.cis_id,
                    rule_uid_old=old_rule.rule_uid,
                    rule_uid_new=new_rule.rule_uid,
                    title_old=old_rule.title,
                    title_new=new_rule.title,
                    changed_categories=categories,
                    field_diffs=diffs,
                    notes=["Matched by identical normalized title after CIS ID change"],
                )
                report.renumbered_rules.append(entry)
                _record_category_buckets(entry)

        # 4. Remaining unmatched rules are added or removed
        for new_rule in new_benchmark.rules:
            if new_rule.rule_uid not in matched_new_uids:
                report.added_rules.append(
                    RuleDiffEntry(
                        change_kind="added",
                        cis_id_new=new_rule.cis_id,
                        rule_uid_new=new_rule.rule_uid,
                        title_new=new_rule.title,
                    )
                )

        for old_rule in old_benchmark.rules:
            if old_rule.rule_uid not in matched_old_uids:
                report.removed_rules.append(
                    RuleDiffEntry(
                        change_kind="removed",
                        cis_id_old=old_rule.cis_id,
                        rule_uid_old=old_rule.rule_uid,
                        title_old=old_rule.title,
                    )
                )

        return report
