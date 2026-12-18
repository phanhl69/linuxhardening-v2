"""Unit tests for the reporting package (coverage, statistics, validation, diff)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests.conftest import REPO_ROOT, SCHEMAS_DIR, make_valid_rule_dict

from cis_catalog.loaders.catalog_loader import CatalogLoader, LoadedBenchmark, RawRuleRecord
from cis_catalog.loaders.yaml_loader import PathTraversalError
from cis_catalog.models import BenchmarkManifest, BenchmarkMetadata, ProfileDefinition, Rule
from cis_catalog.registry import BenchmarkEntry, BenchmarkRegistry
from cis_catalog.reporting import (
    BenchmarkCoverageReport,
    CoverageAnalyzer,
    DiffReporter,
    StatisticsAnalyzer,
    ValidationReporter,
)
from cis_catalog.validators import CatalogValidator, ValidationIssue, ValidationReport

pytestmark = pytest.mark.unit


def _make_benchmark_entry(
    *,
    rules: list[Rule],
    profiles: dict[str, ProfileDefinition] | None = None,
    official_total: int | None = None,
    manifest_rule_uids: list[str] | None = None,
    benchmark_version: str = "2.0.0",
) -> BenchmarkEntry:
    prof_dict = profiles or {
        "level-1-server": ProfileDefinition(
            profile_id="level-1-server",
            title="Level 1 - Server",
            level=1,
            target_environment="server",
            included_rules=[r.rule_uid for r in rules if "level-1-server" in r.profiles],
        ),
        "level-2-server": ProfileDefinition(
            profile_id="level-2-server",
            title="Level 2 - Server",
            level=2,
            target_environment="server",
            inherits_from=["level-1-server"],
            included_rules=[
                r.rule_uid
                for r in rules
                if "level-2-server" in r.profiles and "level-1-server" not in r.profiles
            ],
        ),
    }
    metadata = BenchmarkMetadata(
        benchmark_id="cis_ubuntu_24_04_lts",
        title="CIS Ubuntu Linux 24.04 LTS Benchmark",
        os_distribution="ubuntu",
        os_version="24.04",
        benchmark_version=benchmark_version,
        official_total_recommendations=official_total,
        profiles=list(prof_dict.keys()),
    )
    manifest = None
    if manifest_rule_uids is not None:
        manifest = BenchmarkManifest(
            benchmark_id="cis_ubuntu_24_04_lts",
            benchmark_version=benchmark_version,
            os_distribution="ubuntu",
            os_version="24.04",
            official_total_rules=official_total,
            catalog_total_rules=len(manifest_rule_uids),
            profiles=list(prof_dict.keys()),
            rules=[
                {
                    "rule_uid": uid,
                    "cis_id": uid.split(".")[-1].replace("_", "."),
                    "section_id": "1",
                    "file_path": f"rules/section_1/{uid}.yaml",
                }
                for uid in manifest_rule_uids
            ],
        )
    return BenchmarkEntry(
        benchmark_id="cis_ubuntu_24_04_lts",
        benchmark_version=benchmark_version,
        os_distribution="ubuntu",
        os_version="24.04",
        metadata=metadata,
        manifest=manifest,
        profiles=prof_dict,
        rules_by_uid={r.rule_uid: r for r in rules},
        rules_by_cis_id={r.cis_id: r for r in rules},
    )


def test_coverage_analyzer_unverified_official_total_never_fabricates_percentage() -> None:
    rules = [
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="1.1.1.1",
                profiles=["level-1-server", "level-2-server"],
                verification_status="REFERENCE_VERIFIED",
                overrides={"test_status": "PASSING"},
            )
        ),
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="1.1.1.2",
                profiles=["level-2-server"],
                verification_status="SOURCE_CONFLICT",
                overrides={"test_status": "NOT_TESTED"},
            )
        ),
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="1.1.1.3",
                profiles=["level-1-server"],
                assessment_type="Manual",
                verification_status="UNVERIFIED",
                overrides={"test_cases": [], "test_status": "NOT_TESTED"},
            )
        ),
    ]
    entry = _make_benchmark_entry(
        rules=rules,
        official_total=None,
        manifest_rule_uids=[r.rule_uid for r in rules] + ["cis.ubuntu.24.04.v2_0_0.9_9_9_9"],
    )

    report = CoverageAnalyzer().analyze(entry)
    assert isinstance(report, BenchmarkCoverageReport)
    assert report.total_official_recommendations is None
    assert report.total_catalog_rules == 3
    assert report.verified_rules == 0
    assert report.reference_verified_rules == 1
    assert report.rules_with_source_conflicts == 1
    assert report.source_conflict_cis_ids == ["1.1.1.2"]
    assert report.unverified_rules == 1
    assert report.automated_rules == 2
    assert report.manual_rules == 1
    assert report.rules_with_tests == 2
    assert report.rules_without_tests == 1
    assert report.rules_without_tests_cis_ids == ["1.1.1.3"]
    assert report.rules_passing_tests == 1
    assert report.missing_rules == ["cis.ubuntu.24.04.v2_0_0.9_9_9_9"]
    assert report.rules_awaiting_official_verification == 3
    assert report.rules_blocked_by_licensing == 0
    assert report.restricted_verbatim_content_rules == 0

    dim_official = report.dimensions["official_benchmark_coverage"]
    assert dim_official["available"] is False
    assert dim_official["percentage"] is None
    assert dim_official["status"] == "unavailable"

    dim_test = report.dimensions["test_coverage"]
    assert dim_test["rules_passing_tests"] == 1
    assert dim_test["passing_tests_percentage"] == 33.33
    assert dim_test["authored_test_cases_percentage"] == 66.67

    by_prof = {p.profile_id: p for p in report.profile_coverage}
    assert by_prof["level-1-server"].direct_rules == 2
    assert by_prof["level-1-server"].effective_rules == 2
    assert by_prof["level-1-server"].automated_rules == 1
    assert by_prof["level-1-server"].manual_rules == 1
    assert by_prof["level-2-server"].direct_rules == 1
    assert by_prof["level-2-server"].effective_rules == 3
    assert by_prof["level-2-server"].inheritance_chain == ["level-1-server", "level-2-server"]

    parsed_json = json.loads(report.to_json())
    assert parsed_json["total_official_recommendations"] is None
    assert parsed_json["dimensions"]["official_benchmark_coverage"]["percentage"] is None

    md = report.to_markdown()
    assert "**Official Benchmark Coverage**: N/A" in md
    assert "official_total_recommendations is null" in md
    assert "1.1.1.2" not in md or "SOURCE_CONFLICT" in md

    prof_md = report.profile_coverage_markdown()
    assert "level1-server" in prof_md or "level-1-server" in prof_md
    assert "level-2-server" in prof_md

    missing_md = report.missing_rules_markdown()
    assert "cis.ubuntu.24.04.v2_0_0.9_9_9_9" in missing_md
    assert "1.1.1.3" in missing_md
    assert "1.1.1.2" in missing_md


def test_coverage_analyzer_with_confirmed_official_total_and_duplicates(tmp_path: Path) -> None:
    r1_dict = make_valid_rule_dict(cis_id="1.1.1.1", verification_status="OFFICIALLY_VERIFIED")
    r1 = Rule.model_validate(r1_dict)
    r2_dict = make_valid_rule_dict(cis_id="1.1.1.2", verification_status="OFFICIALLY_VERIFIED")
    r2 = Rule.model_validate(r2_dict)

    loaded = LoadedBenchmark(
        root_dir=tmp_path,
        metadata=BenchmarkMetadata(
            benchmark_id="cis_ubuntu_24_04_lts",
            title="Test",
            os_distribution="ubuntu",
            os_version="24.04",
            benchmark_version="2.0.0",
            official_total_recommendations=4,
            profiles=["level-1-server"],
        ),
        rule_records=[
            RawRuleRecord(file_path=tmp_path / "r1.yaml", raw_data=r1_dict, rule=r1),
            RawRuleRecord(file_path=tmp_path / "r1_dup.yaml", raw_data=r1_dict, rule=r1),
            RawRuleRecord(file_path=tmp_path / "r2.yaml", raw_data=r2_dict, rule=r2),
        ],
    )

    # Without official_cis_ids, count-only official_total_recommendations must NOT fabricate %
    # and Markdown must NOT print contradictory "official_total_recommendations = null"
    report_no_ids = CoverageAnalyzer().analyze(loaded)
    assert report_no_ids.total_official_recommendations == 4
    assert report_no_ids.total_catalog_rules == 2
    assert report_no_ids.verified_rules == 2
    assert report_no_ids.duplicate_rules >= 2
    assert report_no_ids.dimensions["official_benchmark_coverage"]["available"] is False
    assert report_no_ids.dimensions["official_benchmark_coverage"]["percentage"] is None
    assert report_no_ids.rules_awaiting_official_verification == 0
    assert report_no_ids.rules_blocked_by_licensing == 0
    no_ids_md = report_no_ids.to_markdown()
    assert "**Total Official Recommendations**: 4" in no_ids_md
    assert "**Official Benchmark Coverage**: N/A" in no_ids_md
    assert "official_total_recommendations = null" not in no_ids_md

    # Build clean 3-rule catalog without duplicate IDs
    clean_loaded = LoadedBenchmark(
        root_dir=tmp_path,
        metadata=BenchmarkMetadata(
            benchmark_id="cis_ubuntu_24_04_lts",
            title="Test",
            os_distribution="ubuntu",
            os_version="24.04",
            benchmark_version="2.0.0",
            profiles=["level-1-server"],
        ),
        rule_records=[
            RawRuleRecord(file_path=tmp_path / "r1.yaml", raw_data=r1_dict, rule=r1),
            RawRuleRecord(file_path=tmp_path / "r2.yaml", raw_data=r2_dict, rule=r2),
        ],
    )
    r9_dict = make_valid_rule_dict(cis_id="1.1.1.9", verification_status="REFERENCE_VERIFIED")
    r9 = Rule.model_validate(r9_dict)
    clean_loaded.rule_records.append(
        RawRuleRecord(file_path=tmp_path / "r9.yaml", raw_data=r9_dict, rule=r9)
    )

    # Subset-only ID list (no source or completeness confirmation) MUST NOT report 100% official
    rep_subset = CoverageAnalyzer().analyze(
        clean_loaded,
        official_cis_ids=["1.1.1.1"],
        official_benchmark_version="2.0.0",
    )
    assert rep_subset.dimensions["official_benchmark_coverage"]["available"] is False
    assert rep_subset.dimensions["official_benchmark_coverage"]["percentage"] is None
    assert rep_subset.research_subset_comparison is not None
    assert rep_subset.research_subset_comparison["is_official_coverage"] is False
    assert rep_subset.research_subset_comparison["subset_ids_count"] == 1
    assert rep_subset.research_subset_comparison["subset_match_percentage"] == 100.0
    assert "**Official Benchmark Coverage**: N/A" in rep_subset.to_markdown()

    # Complete official ID set with source, version, and completeness confirmation:
    # Official {1.1.1.1, 1.1.1.2, 1.1.1.3} vs catalog {1.1.1.1, 1.1.1.2, 1.1.1.9} => 66.67%
    rep_set = CoverageAnalyzer().analyze(
        clean_loaded,
        official_cis_ids=["1.1.1.1", "1.1.1.2", "1.1.1.3"],
        official_benchmark_version="2.0.0",
        official_source="CIS Official Mock PDF v2.0.0",
        official_baseline_complete=True,
    )
    d1 = rep_set.dimensions["official_benchmark_coverage"]
    assert d1["available"] is True
    assert d1["percentage"] == 66.67
    assert d1["matched_rules"] == 2
    assert rep_set.missing_rules_details.official_missing_ids == ["1.1.1.3"]
    assert rep_set.missing_rules_details.official_extra_ids == ["1.1.1.9"]
    assert "66.67%" in rep_set.to_markdown()
    missing_md = rep_set.missing_rules_markdown()
    assert "66.67%" in missing_md
    assert "1.1.1.3" in missing_md
    assert "1.1.1.9" in missing_md

    # Negative official ID-set guards: empty, duplicates, wrong version/benchmark, total conflict
    assert (
        CoverageAnalyzer()
        .analyze(
            clean_loaded,
            official_cis_ids=[],
            official_benchmark_version="2.0.0",
            official_source="CIS Official Mock PDF v2.0.0",
            official_baseline_complete=True,
        )
        .dimensions["official_benchmark_coverage"]["available"]
        is False
    )
    assert (
        CoverageAnalyzer()
        .analyze(
            clean_loaded,
            official_cis_ids=["1.1.1.1", "1.1.1.1"],
            official_benchmark_version="2.0.0",
            official_source="CIS Official Mock PDF v2.0.0",
            official_baseline_complete=True,
        )
        .dimensions["official_benchmark_coverage"]["available"]
        is False
    )
    assert (
        CoverageAnalyzer()
        .analyze(
            clean_loaded,
            official_cis_ids=["1.1.1.1", "1.1.1.2"],
            official_benchmark_version="1.0.0",
            official_source="CIS Official Mock PDF v1.0.0",
            official_baseline_complete=True,
        )
        .dimensions["official_benchmark_coverage"]["available"]
        is False
    )
    assert (
        CoverageAnalyzer()
        .analyze(
            clean_loaded,
            official_cis_ids=["1.1.1.1", "1.1.1.2"],
            official_benchmark_id="other_benchmark",
            official_benchmark_version="2.0.0",
            official_source="CIS Official Mock PDF v2.0.0",
            official_baseline_complete=True,
        )
        .dimensions["official_benchmark_coverage"]["available"]
        is False
    )
    assert (
        CoverageAnalyzer()
        .analyze(
            loaded,
            official_cis_ids=["1.1.1.1", "1.1.1.2", "1.1.1.3", "1.1.1.4"],
            official_benchmark_version="2.0.0",
            official_source="CIS Official Mock PDF v2.0.0",
            official_baseline_complete=True,
        )
        .dimensions["official_benchmark_coverage"]["available"]
        is False
    )
    # Complete IDs matched (100.0%) even when content is REFERENCE_VERIFIED (verified_rules == 0)
    ref_entry = _make_benchmark_entry(
        rules=[
            Rule.model_validate(
                make_valid_rule_dict(cis_id="1.1.1.1", verification_status="REFERENCE_VERIFIED")
            ),
            Rule.model_validate(
                make_valid_rule_dict(cis_id="1.1.1.2", verification_status="REFERENCE_VERIFIED")
            ),
        ],
        official_total=2,
    )
    rep_id_only = CoverageAnalyzer().analyze(
        ref_entry,
        official_cis_ids=["1.1.1.1", "1.1.1.2"],
        official_benchmark_version="2.0.0",
        official_source="CIS Official Mock PDF v2.0.0",
        official_baseline_complete=True,
    )
    assert rep_id_only.dimensions["official_benchmark_coverage"]["percentage"] == 100.0
    assert rep_id_only.verified_rules == 0
    assert rep_id_only.rules_awaiting_official_verification == 2
    assert rep_id_only.rules_blocked_by_licensing == 0


def test_coverage_analyzer_with_valid_catalog_fixture(valid_catalog_dir: Path) -> None:
    bm = CatalogLoader().load_benchmark_dir(valid_catalog_dir / "ubuntu" / "24.04" / "2.0.0")
    val_report = CatalogValidator(schemas_dir=SCHEMAS_DIR).validate_benchmark(bm)
    cov = CoverageAnalyzer().analyze(bm, validation_report=val_report)
    assert cov.total_catalog_rules == 3
    assert cov.dimensions["schema_validation_coverage"]["catalog_valid"] is True
    assert cov.dimensions["schema_validation_coverage"]["percentage"] == 100.0


def test_statistics_analyzer_full_and_filtered() -> None:
    rules = [
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="1.1.1.1",
                section_id="1",
                profiles=["level1-server"],
                assessment_type="Automated",
                verification_status="REFERENCE_VERIFIED",
                implementation_status="VALIDATED",
                overrides={"severity": "High", "audit_method": "kernel_module"},
            )
        ),
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="2.1.1",
                section_id="2",
                profiles=["level1-server", "level2-server"],
                assessment_type="Manual",
                verification_status="SOURCE_CONFLICT",
                implementation_status="DEFINED",
                overrides={
                    "severity": "Medium",
                    "audit_method": "manual_verification",
                    "evaluation_operator": "manual",
                },
            )
        ),
    ]
    entry = _make_benchmark_entry(rules=rules)
    registry = BenchmarkRegistry()
    registry._benchmarks[(entry.benchmark_id, entry.benchmark_version)] = entry
    for rule in rules:
        registry._rules_by_uid[rule.rule_uid] = rule

    analyzer = StatisticsAnalyzer(registry)
    full = analyzer.analyze()
    assert full.total_benchmarks == 1
    assert full.total_rules == 2
    assert full.by_section == {"1": 1, "2": 1}
    assert full.by_profile == {"level1-server": 2, "level2-server": 1}
    assert full.by_severity == {"High": 1, "Medium": 1}
    assert full.by_severity_source == {"project_derived": 2}
    assert full.by_assessment_type == {"Automated": 1, "Manual": 1}
    assert full.by_verification_status == {"REFERENCE_VERIFIED": 1, "SOURCE_CONFLICT": 1}
    assert full.by_implementation_status == {"DEFINED": 1, "VALIDATED": 1}
    assert full.by_audit_method == {"kernel_module": 1, "manual_verification": 1}
    assert full.by_evaluation_operator == {"kernel_parameter": 1, "manual": 1}

    filtered = analyzer.analyze(
        os_distribution="ubuntu",
        os_version="24.04",
        benchmark_version="2.0.0",
        section_id="2",
        profile="level2-server",
        severity="Medium",
        assessment_type="Manual",
        verification_status="SOURCE_CONFLICT",
        implementation_status="DEFINED",
    )
    assert filtered.total_rules == 1
    assert filtered.by_section == {"2": 1}
    assert "section_id" in filtered.applied_filters

    assert json.loads(filtered.to_json())["total_rules"] == 1
    assert "Catalog Statistics Report" in filtered.to_markdown()

    with pytest.raises(ValueError, match="BenchmarkRegistry"):
        StatisticsAnalyzer().analyze()


def test_validation_reporter_json_and_markdown() -> None:
    reporter = ValidationReporter()

    clean = ValidationReport(valid=True, checked_files=5, checked_rules=3, issues=[])
    clean_json = json.loads(reporter.to_json(clean))
    assert clean_json["valid"] is True
    assert clean_json["error_count"] == 0
    clean_md = reporter.to_markdown(clean, title="Clean Report")
    assert "# Clean Report" in clean_md
    assert "`PASSED`" in clean_md
    assert "0 errors" in clean_md

    failing = ValidationReport(checked_files=2, checked_rules=1)
    failing.add_issue(
        ValidationIssue(
            code="DUPLICATE_CIS_ID",
            severity="error",
            message="Duplicate cis_id | pipe test",
            file_path="rules/1.1.1.1.yaml",
            field_path="cis_id",
            rule_uid="cis.ubuntu.24.04.v2_0_0.1_1_1_1",
        )
    )
    failing.add_issue(
        ValidationIssue(
            code="STYLE_WARNING",
            severity="warning",
            message="Minor note",
        )
    )
    fail_json = json.loads(reporter.to_json(failing))
    assert fail_json["valid"] is False
    assert fail_json["error_count"] == 1
    assert fail_json["warning_count"] == 1
    assert fail_json["issue_counts_by_code"] == {"DUPLICATE_CIS_ID": 1, "STYLE_WARNING": 1}

    fail_md = reporter.to_markdown(failing)
    assert "`FAILED`" in fail_md
    assert "DUPLICATE_CIS_ID" in fail_md
    assert "Duplicate cis_id \\| pipe test" in fail_md


def test_diff_reporter_compare_and_mapping_summary(tmp_path: Path) -> None:
    old_rule = Rule.model_validate(
        make_valid_rule_dict(cis_id="1.1.1.1", benchmark_version="1.0.0")
    )
    new_rule = Rule.model_validate(
        make_valid_rule_dict(
            cis_id="1.1.1.9",
            benchmark_version="2.0.0",
            overrides={"supersedes": [old_rule.rule_uid]},
        )
    )
    old_entry = _make_benchmark_entry(rules=[old_rule], benchmark_version="1.0.0")
    new_entry = _make_benchmark_entry(rules=[new_rule], benchmark_version="2.0.0")

    reporter = DiffReporter()
    diff = reporter.compare_benchmarks(old_entry, new_entry)
    assert len(diff.renumbered_rules) == 1
    assert json.loads(reporter.diff_to_json(diff))["renumbered_rules"][0]["cis_id_new"] == "1.1.1.9"
    assert "## Renumbered Rules" in reporter.diff_to_markdown(diff)

    mapping_file = tmp_path / "mapping.yaml"
    mapping_file.write_text(
        """
schema_version: 1.0.0
mapping_id: test-v1-to-v2
verification_status: REFERENCE_VERIFIED
source_benchmark:
  benchmark_id: cis-ubuntu-24.04-lts
  benchmark_version: 1.0.0
  total_controls: 2
target_benchmark:
  benchmark_id: cis-ubuntu-24.04-lts
  benchmark_version: 2.0.0
  total_controls: 2
summary:
  v1_total_controls: 2
  v2_total_controls: 2
  v2_new_rules_count: 0
  notes: Synthetic test mapping.
v1_to_v2_mappings:
  - v1_cis_id: "1.1.1.1"
    v1_title: "Test A"
    change_type: unchanged
    v2_cis_ids: ["1.1.1.1"]
    v2_titles: ["Test A"]
  - v1_cis_id: "1.1.1.9"
    v1_title: "Test B"
    change_type: renumbered
    v2_cis_ids: ["1.1.1.10"]
    v2_titles: ["Test B"]
    notes: Shifted by 1
""",
        encoding="utf-8",
    )

    summary = reporter.render_mapping_summary(mapping_file, base_dir=tmp_path)
    assert summary["total_mapping_entries"] == 2
    assert summary["change_type_counts"] == {"renumbered": 1, "unchanged": 1}
    assert len(summary["sample_renumbered"]) == 1

    md = reporter.mapping_to_markdown(summary)
    assert "test-v1-to-v2" in md
    assert "Shifted by 1" in md

    with pytest.raises(PathTraversalError):
        reporter.render_mapping_summary("../escape.yaml", base_dir=tmp_path)


def test_diff_reporter_real_mapping_file() -> None:
    mapping_path = (
        REPO_ROOT
        / "benchmarks"
        / "ubuntu"
        / "24.04"
        / "2.0.0"
        / "mappings"
        / "v1.0.0_to_v2.0.0.yaml"
    )
    reporter = DiffReporter()
    summary = reporter.render_mapping_summary(mapping_path, base_dir=REPO_ROOT)
    assert summary["mapping_id"] == "cis-ubuntu-24.04-v1.0.0-to-v2.0.0"
    assert summary["source_benchmark"]["total_controls"] == 312
    assert summary["target_benchmark"]["total_controls"] == 333
    assert summary["total_mapping_entries"] == 312
    md = reporter.mapping_to_markdown(summary)
    assert "cis-ubuntu-24.04-v1.0.0-to-v2.0.0" in md
