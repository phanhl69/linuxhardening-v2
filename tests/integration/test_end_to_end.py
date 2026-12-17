"""Integration tests for multi-version registry, filtering, diffing, and UID uniqueness."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml
from tests.conftest import REPO_ROOT, SCHEMAS_DIR, make_valid_rule_dict

from cis_catalog.loaders import CatalogLoader
from cis_catalog.models import AssessmentType, Severity, VerificationStatus
from cis_catalog.registry import BenchmarkRegistry, ProfileResolver, VersionManager
from cis_catalog.validators import CatalogValidator

pytestmark = pytest.mark.regression

UBUNTU_24_04_DIR = REPO_ROOT / "benchmarks" / "ubuntu" / "24.04" / "2.0.0"


def _write_yaml(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def _build_synthetic_benchmark(
    root: Path,
    *,
    benchmark_id: str,
    benchmark_version: str,
    os_distribution: str = "ubuntu",
    os_version: str = "24.04",
    rules: list[tuple[str, dict[str, Any]]],
    profiles: list[str] | None = None,
) -> Path:
    prof_list = profiles or ["level1-server", "level2-server"]
    bm_dir = root / os_distribution / os_version / benchmark_version
    metadata = {
        "schema_version": "1.0.0",
        "benchmark_id": benchmark_id,
        "title": f"CIS {os_distribution.title()} {os_version} Synthetic {benchmark_version}",
        "os_family": "linux",
        "os_distribution": os_distribution,
        "os_version": os_version,
        "benchmark_version": benchmark_version,
        "profiles": prof_list,
        "sections": [
            {"section_id": "1", "title": "Initial Setup", "subsections": ["1.1", "1.1.1"]},
            {"section_id": "2", "title": "Services", "subsections": ["2.1"]},
        ],
    }
    _write_yaml(bm_dir / "metadata.yaml", metadata)
    for prof_id in prof_list:
        _write_yaml(
            bm_dir / "profiles" / f"{prof_id}.yaml",
            {
                "schema_version": "1.0.0",
                "profile_id": prof_id,
                "name": prof_id,
                "title": prof_id,
                "benchmark_id": benchmark_id,
                "benchmark_version": benchmark_version,
                "level": 2 if "2" in prof_id else 1,
            },
        )
    for rel_path, rule_data in rules:
        _write_yaml(bm_dir / "rules" / rel_path, rule_data)
    return bm_dir


def test_multi_version_registry_filtering_and_version_manager_with_real_catalog(
    tmp_path: Path,
) -> None:
    loader = CatalogLoader()
    real_v2 = loader.load_benchmark_dir(UBUNTU_24_04_DIR, strict=True)

    # Create a synthetic v2.1.0 release sharing benchmark_id and testing all diff categories
    r_unchanged = copy.deepcopy(
        next(r for r in real_v2.rule_records if r.rule and r.rule.cis_id == "1.1.1.1").raw_data
    )
    r_unchanged["benchmark_version"] = "2.1.0"
    r_unchanged["rule_uid"] = "cis.ubuntu.24.04.v2_1_0.1_1_1_1"

    r_modified = copy.deepcopy(
        next(r for r in real_v2.rule_records if r.rule and r.rule.cis_id == "1.1.1.2").raw_data
    )
    r_modified["benchmark_version"] = "2.1.0"
    r_modified["rule_uid"] = "cis.ubuntu.24.04.v2_1_0.1_1_1_2"
    r_modified["profiles"] = ["level2-server"]
    r_modified["supported_profiles"] = ["level2-server"]
    r_modified["assessment_type"] = "Manual"
    r_modified["automation_supported"] = False
    r_modified["manual_review_requirements"] = {
        "required": True,
        "instructions": "Verify freevxfs status manually in v2.1.0.",
    }
    r_modified["expected_state"] = {"loaded": False, "disabled": True, "v21_hardened": True}
    r_modified["remediation_summary"] = "Updated v2.1.0 remediation guidance."

    r_renumbered = copy.deepcopy(
        next(r for r in real_v2.rule_records if r.rule and r.rule.cis_id == "1.1.1.3").raw_data
    )
    r_renumbered["benchmark_version"] = "2.1.0"
    r_renumbered["cis_id"] = "1.1.1.99"
    r_renumbered["rule_uid"] = "cis.ubuntu.24.04.v2_1_0.1_1_1_99"
    r_renumbered["supersedes"] = ["cis.ubuntu.24.04.v2_0_0.1_1_1_3"]

    r_added = make_valid_rule_dict(
        cis_id="2.1.99",
        title="Ensure synthetic new service is disabled",
        benchmark_id="cis-ubuntu-24.04-lts",
        benchmark_version="2.1.0",
        section_id="2",
        subsection_id="2.1",
        profiles=["level1-server", "level2-server"],
    )

    synth_dir = _build_synthetic_benchmark(
        tmp_path,
        benchmark_id="cis-ubuntu-24.04-lts",
        benchmark_version="2.1.0",
        rules=[
            ("section_1/1.1.1.1.yaml", r_unchanged),
            ("section_1/1.1.1.2.yaml", r_modified),
            ("section_1/1.1.1.99.yaml", r_renumbered),
            ("section_2/2.1.99.yaml", r_added),
        ],
    )
    synth_v2_1 = loader.load_benchmark_dir(synth_dir, strict=True)

    registry = BenchmarkRegistry()
    entry_200 = registry.register_benchmark(real_v2)
    entry_210 = registry.register_benchmark(synth_v2_1)

    # Multi-version lookup & ordering
    ubuntu_versions = [
        b.benchmark_version
        for b in registry.list_benchmarks(os_distribution="ubuntu", os_version="24.04")
    ]
    assert ubuntu_versions == ["2.0.0", "2.1.0"]
    latest = registry.get_benchmark_by_os("ubuntu", "24.04")
    assert latest is not None
    assert latest.benchmark_version == "2.1.0"
    assert registry.get_benchmark("cis-ubuntu-24.04-lts", "2.0.0") is entry_200

    # Filtering across OS, version, profile, severity, verification status, assessment type, search
    v2_manual = registry.list_rules(
        os_distribution="ubuntu",
        os_version="24.04",
        benchmark_version="2.0.0",
        assessment_type=AssessmentType.MANUAL,
    )
    assert len(v2_manual) == 15

    v2_conflicts = registry.list_rules(
        benchmark_version="2.0.0",
        verification_status=VerificationStatus.SOURCE_CONFLICT,
    )
    assert len(v2_conflicts) == 47

    v2_l1_server_high = registry.list_rules(
        benchmark_version="2.0.0",
        profile="level1-server",
        severity=Severity.HIGH,
    )
    assert len(v2_l1_server_high) > 0
    assert all(
        r.severity == Severity.HIGH and "level1-server" in r.profiles
        for r in v2_l1_server_high
    )

    cramfs_hits = registry.list_rules(search="cramfs")
    assert {r.benchmark_version for r in cramfs_hits} == {"2.0.0", "2.1.0"}

    # ProfileResolver works independently on each version
    resolver = ProfileResolver()
    assert len(resolver.resolve(entry_200, "level1-server").rule_uids) == 259
    assert len(resolver.resolve(entry_210, "level1-server").rule_uids) == 3

    # VersionManager comparison
    diff = VersionManager().compare_benchmarks(entry_200, entry_210)
    assert diff.old_version == "2.0.0"
    assert diff.new_version == "2.1.0"
    assert diff.unchanged_count == 1
    assert [e.cis_id_new for e in diff.added_rules] == ["2.1.99"]
    assert [e.cis_id_new for e in diff.modified_rules] == ["1.1.1.2"]
    assert [(e.cis_id_old, e.cis_id_new) for e in diff.renumbered_rules] == [
        ("1.1.1.3", "1.1.1.99")
    ]
    assert len(diff.removed_rules) == 330  # 333 - (1 unchanged + 1 modified + 1 renumbered)
    assert [e.cis_id_new for e in diff.changed_profiles] == ["1.1.1.2"]
    assert [e.cis_id_new for e in diff.changed_assessment_types] == ["1.1.1.2"]
    assert [e.cis_id_new for e in diff.changed_expected_configuration] == ["1.1.1.2"]
    assert [e.cis_id_new for e in diff.changed_remediation] == ["1.1.1.2"]
    md = diff.to_markdown()
    assert "# Benchmark Diff Report: cis-ubuntu-24.04-lts 2.0.0 -> cis-ubuntu-24.04-lts 2.1.0" in md


def test_cross_benchmark_duplicate_rule_uid_detection(tmp_path: Path) -> None:
    shared_rule = make_valid_rule_dict(
        cis_id="1.1.1.1",
        benchmark_id="cis-ubuntu-24.04-lts",
        benchmark_version="1.0.0",
        subsection_id="1.1",
    )
    _build_synthetic_benchmark(
        tmp_path,
        benchmark_id="cis-ubuntu-24.04-lts",
        benchmark_version="1.0.0",
        rules=[("section_1/1.1.1.1.yaml", shared_rule)],
    )
    # Second benchmark directory reuses the exact same rule_uid
    dup_rule = copy.deepcopy(shared_rule)
    dup_rule["benchmark_id"] = "cis-ubuntu-24.04-alt"
    _build_synthetic_benchmark(
        tmp_path,
        benchmark_id="cis-ubuntu-24.04-alt",
        benchmark_version="1.0.0",
        os_distribution="debian",
        os_version="12",
        rules=[("section_1/1.1.1.1.yaml", dup_rule)],
    )

    catalog = CatalogLoader().load_catalog(tmp_path, strict=False)
    assert len(catalog.benchmarks) == 2

    report = CatalogValidator(schemas_dir=SCHEMAS_DIR).validate_catalog(catalog)
    assert report.valid is False
    assert "DUPLICATE_RULE_UID" in report.error_codes
