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

    # Complete official ID set with benchmark_id, source, version, and completeness confirmation:
    # Official {1.1.1.1, 1.1.1.2, 1.1.1.3} vs catalog {1.1.1.1, 1.1.1.2, 1.1.1.9} => 66.67%
    rep_set = CoverageAnalyzer().analyze(
        clean_loaded,
        official_cis_ids=["1.1.1.1", "1.1.1.2", "1.1.1.3"],
        official_benchmark_id="cis_ubuntu_24_04_lts",
        official_benchmark_version="2.0.0",
        official_source="CIS Official Mock PDF v2.0.0",
        official_baseline_complete=True,
    )
    d1 = rep_set.dimensions["official_benchmark_coverage"]
    assert d1["available"] is True
    assert d1["percentage"] == 66.67
    assert d1["matched_rules"] == 2
    assert d1["official_total_recommendations"] == 3
    assert d1["missing_official_ids_count"] == 1
    assert d1["extra_catalog_ids_count"] == 1
    assert rep_set.total_official_recommendations == 3
    assert rep_set.missing_rules_details.official_total_recommendations == 3
    assert rep_set.missing_rules_details.official_matched_count == 2
    assert rep_set.missing_rules_details.missing_count_vs_official == 1
    assert rep_set.missing_rules_details.official_missing_ids == ["1.1.1.3"]
    assert rep_set.missing_rules_details.official_extra_ids == ["1.1.1.9"]
    assert "66.67%" in rep_set.to_markdown()
    missing_md = rep_set.missing_rules_markdown()
    assert "66.67%" in missing_md
    assert "1.1.1.3" in missing_md
    assert "1.1.1.9" in missing_md

    # Negative official ID-set guards: empty, duplicates, wrong version/benchmark, duplicate catalog
    assert (
        CoverageAnalyzer()
        .analyze(
            clean_loaded,
            official_cis_ids=[],
            official_benchmark_id="cis_ubuntu_24_04_lts",
            official_benchmark_version="2.0.0",
            official_source="CIS Official Mock PDF v2.0.0",
            official_baseline_complete=True,
        )
        .dimensions["official_benchmark_coverage"]["available"]
        is False
    )
    rep_dup_ids = CoverageAnalyzer().analyze(
        clean_loaded,
        official_cis_ids=["1.1.1.1", "1.1.1.1"],
        official_benchmark_id="cis_ubuntu_24_04_lts",
        official_benchmark_version="2.0.0",
        official_source="CIS Official Mock PDF v2.0.0",
        official_baseline_complete=True,
    )
    assert rep_dup_ids.dimensions["official_benchmark_coverage"]["available"] is False
    assert rep_dup_ids.duplicate_rules == 0
    assert rep_dup_ids.duplicate_rule_ids == []
    assert (
        CoverageAnalyzer()
        .analyze(
            clean_loaded,
            official_cis_ids=["1.1.1.1", "1.1.1.2"],
            official_benchmark_id="cis_ubuntu_24_04_lts",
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
            official_benchmark_id="cis_ubuntu_24_04_lts",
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
        official_benchmark_id="cis_ubuntu_24_04_lts",
        official_benchmark_version="2.0.0",
        official_source="CIS Official Mock PDF v2.0.0",
        official_baseline_complete=True,
    )
    assert rep_id_only.dimensions["official_benchmark_coverage"]["percentage"] == 100.0
    assert rep_id_only.verified_rules == 0
    assert rep_id_only.rules_awaiting_official_verification == 2
    assert rep_id_only.rules_blocked_by_licensing == 0


def test_coverage_analyzer_official_baseline_identity_and_rejected_total_isolation() -> None:
    from cis_catalog.reporting import OfficialBaselineInput

    rules = [
        Rule.model_validate(
            make_valid_rule_dict(cis_id="1.1.1.1", verification_status="REFERENCE_VERIFIED")
        ),
        Rule.model_validate(
            make_valid_rule_dict(cis_id="1.1.1.2", verification_status="REFERENCE_VERIFIED")
        ),
        Rule.model_validate(
            make_valid_rule_dict(cis_id="1.1.1.3", verification_status="SOURCE_CONFLICT")
        ),
    ]
    entry_no_total = _make_benchmark_entry(rules=rules, official_total=None)
    entry_with_total_5 = _make_benchmark_entry(rules=rules, official_total=5)
    analyzer = CoverageAnalyzer()

    # 1. Missing, None, empty, whitespace, or wrong benchmark_id MUST NOT publish
    #    official % or total
    for bad_id in (None, "", "   ", "other_benchmark"):
        baseline = OfficialBaselineInput(
            source="Synthetic fixture only",
            benchmark_id=bad_id,
            benchmark_version="2.0.0",
            complete_benchmark_coverage=True,
            official_total_recommendations=1,
            official_cis_ids=["1.1.1.1"],
        )
        rep = analyzer.analyze(entry_no_total, official_baseline=baseline)
        dim = rep.dimensions["official_benchmark_coverage"]
        assert dim["available"] is False
        assert dim["percentage"] is None
        assert dim["official_total_recommendations"] is None
        assert dim["matched_rules"] is None
        assert dim["missing_official_ids_count"] is None
        assert dim["extra_catalog_ids_count"] is None
        assert rep.total_official_recommendations is None
        assert rep.missing_rules_details.official_total_recommendations is None
        assert rep.missing_rules_details.official_matched_count is None
        assert rep.missing_rules_details.missing_count_vs_official is None
        assert rep.missing_rules_details.official_missing_ids == []
        assert rep.missing_rules_details.official_extra_ids == []
        md = rep.to_markdown()
        assert "**Total Official Recommendations**: `null` (unavailable)" in md
        assert "**Official Benchmark Coverage**: N/A" in md
        assert "benchmark_id" in dim["notes"]
        missing_md = rep.missing_rules_markdown()
        assert "**Official Total Recommendations**: `null` (unavailable)" in missing_md
        assert "**Official Benchmark Coverage**: N/A" in missing_md
        if bad_id != "other_benchmark":
            assert rep.research_subset_comparison is not None
            assert rep.research_subset_comparison["is_official_coverage"] is False
        else:
            assert rep.research_subset_comparison is None

        # Direct keyword parameters MUST enforce the same benchmark_id check
        rep_direct = analyzer.analyze(
            entry_no_total,
            official_cis_ids=["1.1.1.1"],
            official_benchmark_id=bad_id,
            official_benchmark_version="2.0.0",
            official_source="Synthetic fixture only",
            official_baseline_complete=True,
        )
        assert rep_direct.dimensions["official_benchmark_coverage"]["available"] is False
        assert rep_direct.dimensions["official_benchmark_coverage"]["percentage"] is None

    # 2. Rejected baseline inputs (wrong version, missing source, incomplete, duplicate IDs,
    #    total-vs-list mismatch) MUST retain clear reasons and NEVER leak declared totals
    rejected_baselines = [
        (
            "1.0.0",
            OfficialBaselineInput(
                source="Synthetic fixture only",
                benchmark_id="cis_ubuntu_24_04_lts",
                benchmark_version="1.0.0",
                complete_benchmark_coverage=True,
                official_total_recommendations=3,
                official_cis_ids=["1.1.1.1", "1.1.1.2", "9.9.9.9"],
            ),
        ),
        (
            "source",
            OfficialBaselineInput(
                source="   ",
                benchmark_id="cis_ubuntu_24_04_lts",
                benchmark_version="2.0.0",
                complete_benchmark_coverage=True,
                official_total_recommendations=2,
                official_cis_ids=["1.1.1.1", "1.1.1.2"],
            ),
        ),
        (
            "complete-benchmark",
            OfficialBaselineInput(
                source="Synthetic fixture only",
                benchmark_id="cis_ubuntu_24_04_lts",
                benchmark_version="2.0.0",
                complete_benchmark_coverage=False,
                official_total_recommendations=2,
                official_cis_ids=["1.1.1.1", "1.1.1.2"],
            ),
        ),
        (
            "duplicate",
            OfficialBaselineInput(
                source="Synthetic fixture only",
                benchmark_id="cis_ubuntu_24_04_lts",
                benchmark_version="2.0.0",
                complete_benchmark_coverage=True,
                official_total_recommendations=2,
                official_cis_ids=["1.1.1.1", "1.1.1.1"],
            ),
        ),
        (
            "conflicts",
            OfficialBaselineInput(
                source="Synthetic fixture only",
                benchmark_id="cis_ubuntu_24_04_lts",
                benchmark_version="2.0.0",
                complete_benchmark_coverage=True,
                official_total_recommendations=5,
                official_cis_ids=["1.1.1.1", "1.1.1.2"],
            ),
        ),
    ]
    for expected_reason, bad_baseline in rejected_baselines:
        rep_bad = analyzer.analyze(entry_no_total, official_baseline=bad_baseline)
        dim_bad = rep_bad.dimensions["official_benchmark_coverage"]
        assert dim_bad["available"] is False
        assert dim_bad["percentage"] is None
        assert expected_reason in dim_bad["notes"]
        assert expected_reason in rep_bad.missing_rules_details.official_verification_blocker
        assert rep_bad.total_official_recommendations is None
        assert dim_bad["official_total_recommendations"] is None
        assert rep_bad.missing_rules_details.official_total_recommendations is None
        assert "**Total Official Recommendations**: `null` (unavailable)" in rep_bad.to_markdown()

    # 3. Trusted catalog metadata total=5 preserved when rejected file declares total=3
    wrong_bm_file = OfficialBaselineInput(
        source="Synthetic fixture only",
        benchmark_id="other_benchmark",
        benchmark_version="2.0.0",
        complete_benchmark_coverage=True,
        official_total_recommendations=3,
        official_cis_ids=["1.1.1.1", "1.1.1.2", "1.1.1.3"],
    )
    rep_keep_5 = analyzer.analyze(entry_with_total_5, official_baseline=wrong_bm_file)
    assert rep_keep_5.total_official_recommendations == 5
    assert (
        rep_keep_5.dimensions["official_benchmark_coverage"]["official_total_recommendations"] == 5
    )
    assert rep_keep_5.missing_rules_details.official_total_recommendations == 5
    assert rep_keep_5.dimensions["official_benchmark_coverage"]["available"] is False
    assert rep_keep_5.dimensions["official_benchmark_coverage"]["percentage"] is None
    assert "**Total Official Recommendations**: 5" in rep_keep_5.to_markdown()
    assert "**Official Benchmark Coverage**: N/A" in rep_keep_5.to_markdown()
    assert "3" in rep_keep_5.dimensions["official_benchmark_coverage"]["notes"]

    # 4. Same baseline file applied to two benchmarks with different IDs and same version:
    #    only the matching benchmark adopts total & percentage.
    other_meta = entry_no_total.metadata.model_copy(
        update={"benchmark_id": "cis_debian_12", "os_distribution": "debian", "os_version": "12"}
    )
    other_entry = BenchmarkEntry(
        benchmark_id="cis_debian_12",
        benchmark_version="2.0.0",
        os_distribution="debian",
        os_version="12",
        metadata=other_meta,
        manifest=None,
        profiles=entry_no_total.profiles,
        rules_by_uid=entry_no_total.rules_by_uid,
        rules_by_cis_id=entry_no_total.rules_by_cis_id,
    )
    shared_baseline = OfficialBaselineInput(
        source="Synthetic fixture only",
        benchmark_id="cis_ubuntu_24_04_lts",
        benchmark_version="2.0.0",
        complete_benchmark_coverage=True,
        official_total_recommendations=3,
        official_cis_ids=["1.1.1.1", "1.1.1.2", "9.9.9.9"],
    )
    rep_ubuntu = analyzer.analyze(entry_no_total, official_baseline=shared_baseline)
    rep_debian = analyzer.analyze(other_entry, official_baseline=shared_baseline)
    assert rep_ubuntu.dimensions["official_benchmark_coverage"]["available"] is True
    assert rep_ubuntu.dimensions["official_benchmark_coverage"]["percentage"] == 66.67
    assert rep_ubuntu.total_official_recommendations == 3
    assert rep_debian.dimensions["official_benchmark_coverage"]["available"] is False
    assert rep_debian.dimensions["official_benchmark_coverage"]["percentage"] is None
    assert rep_debian.total_official_recommendations is None


def test_coverage_analyzer_official_cis_id_format_and_duplicate_isolation(tmp_path: Path) -> None:
    from cis_catalog.reporting import OfficialBaselineInput

    r1_dict = make_valid_rule_dict(cis_id="1.1.1.1", verification_status="REFERENCE_VERIFIED")
    r2_dict = make_valid_rule_dict(cis_id="1.1.1.2", verification_status="REFERENCE_VERIFIED")
    r3_dict = make_valid_rule_dict(cis_id="1.1.1.3", verification_status="SOURCE_CONFLICT")
    rules = [
        Rule.model_validate(r1_dict),
        Rule.model_validate(r2_dict),
        Rule.model_validate(r3_dict),
    ]
    entry_no_total = _make_benchmark_entry(rules=rules, official_total=None)
    entry_with_total_5 = _make_benchmark_entry(rules=rules, official_total=5)
    loaded_with_catalog_dup = LoadedBenchmark(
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
            RawRuleRecord(file_path=tmp_path / "r1.yaml", raw_data=r1_dict, rule=rules[0]),
            RawRuleRecord(file_path=tmp_path / "r1_dup.yaml", raw_data=r1_dict, rule=rules[0]),
            RawRuleRecord(file_path=tmp_path / "r2.yaml", raw_data=r2_dict, rule=rules[1]),
        ],
    )
    analyzer = CoverageAnalyzer()

    # 1. Invalid format, non-string element, blank element, and whitespace-padded duplicate IDs
    bad_id_cases = [
        (["1.1.1.1", "1..2"], "index 1", "1..2"),
        (["1.1.1.1", "not-a-cis-id"], "index 1", "not-a-cis-id"),
        ([123, "1.1.1.1"], "index 0", "123"),
        (["1.1.1.1", "   "], "index 1", "blank"),
        (["1.1.1.1", "1.1.1.1 "], "1.1.1.1", "[0, 1]"),
        (["1.1.1.1", "1.1.1.1"], "1.1.1.1", "[0, 1]"),
    ]
    for bad_ids, expected_tok_a, expected_tok_b in bad_id_cases:
        baseline_obj = OfficialBaselineInput(
            source="Synthetic fixture only",
            benchmark_id="cis_ubuntu_24_04_lts",
            benchmark_version="2.0.0",
            complete_benchmark_coverage=True,
            official_total_recommendations=len(bad_ids),
            official_cis_ids=bad_ids,
        )
        baseline_dict = baseline_obj.model_dump()

        for rep in (
            analyzer.analyze(entry_no_total, official_baseline=baseline_obj),
            analyzer.analyze(entry_no_total, official_baseline=baseline_dict),
            analyzer.analyze(
                entry_no_total,
                official_cis_ids=bad_ids,
                official_benchmark_id="cis_ubuntu_24_04_lts",
                official_benchmark_version="2.0.0",
                official_source="Synthetic fixture only",
                official_baseline_complete=True,
            ),
        ):
            dim = rep.dimensions["official_benchmark_coverage"]
            assert dim["available"] is False
            assert dim["percentage"] is None
            assert dim["matched_rules"] is None
            assert dim["missing_official_ids_count"] is None
            assert dim["extra_catalog_ids_count"] is None
            assert rep.total_official_recommendations is None
            assert dim["official_total_recommendations"] is None
            assert rep.missing_rules_details.official_total_recommendations is None
            assert rep.missing_rules_details.official_matched_count is None
            assert rep.missing_rules_details.missing_count_vs_official is None
            assert rep.missing_rules_details.official_missing_ids == []
            assert rep.missing_rules_details.official_extra_ids == []
            assert rep.research_subset_comparison is None
            assert rep.duplicate_rules == 0
            assert rep.duplicate_rule_ids == []
            assert expected_tok_a in dim["notes"]
            assert expected_tok_b in dim["notes"]
            assert "**Official Benchmark Coverage**: N/A" in rep.to_markdown()
            assert "**Official Benchmark Coverage**: N/A" in rep.missing_rules_markdown()

        # Preserve trusted catalog official_total_recommendations=5 when rejecting invalid IDs
        rep_5 = analyzer.analyze(entry_with_total_5, official_baseline=baseline_obj)
        assert rep_5.total_official_recommendations == 5
        assert (
            rep_5.dimensions["official_benchmark_coverage"]["official_total_recommendations"] == 5
        )
        assert rep_5.missing_rules_details.official_total_recommendations == 5
        assert rep_5.dimensions["official_benchmark_coverage"]["available"] is False
        assert rep_5.dimensions["official_benchmark_coverage"]["percentage"] is None
        assert rep_5.duplicate_rules == 0
        assert "**Total Official Recommendations**: 5" in rep_5.to_markdown()
        assert "**Official Benchmark Coverage**: N/A" in rep_5.to_markdown()

    # 2. Genuine catalog duplicate is NOT masked or polluted by external official_cis_id markers
    rep_cat_dup = analyzer.analyze(
        loaded_with_catalog_dup,
        official_baseline=OfficialBaselineInput(
            source="Synthetic fixture only",
            benchmark_id="cis_ubuntu_24_04_lts",
            benchmark_version="2.0.0",
            complete_benchmark_coverage=True,
            official_total_recommendations=2,
            official_cis_ids=["1.1.1.1", "1.1.1.1"],
        ),
    )
    assert rep_cat_dup.duplicate_rules >= 2
    assert any(d.startswith("cis_id:1.1.1.1") for d in rep_cat_dup.duplicate_rule_ids)
    assert all(not d.startswith("official_cis_id:") for d in rep_cat_dup.duplicate_rule_ids)
    assert rep_cat_dup.dimensions["official_benchmark_coverage"]["available"] is False

    # 3. Syntactically valid IDs (even trimmed whitespace or ID absent from catalog) -> 50.0%
    rep_valid_half = analyzer.analyze(
        entry_no_total,
        official_baseline=OfficialBaselineInput(
            source="Synthetic fixture only",
            benchmark_id="cis_ubuntu_24_04_lts",
            benchmark_version="2.0.0",
            complete_benchmark_coverage=True,
            official_total_recommendations=2,
            official_cis_ids=[" 1.1.1.1 ", "9.9.9.9"],
        ),
    )
    d1_half = rep_valid_half.dimensions["official_benchmark_coverage"]
    assert d1_half["available"] is True
    assert d1_half["percentage"] == 50.0
    assert rep_valid_half.total_official_recommendations == 2
    assert rep_valid_half.missing_rules_details.official_missing_ids == ["9.9.9.9"]
    assert rep_valid_half.missing_rules_details.official_extra_ids == ["1.1.1.2", "1.1.1.3"]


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
