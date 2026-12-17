"""Unit tests for BenchmarkRegistry multi-version indexing and filtering."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from tests.conftest import make_valid_rule_dict

from cis_catalog.loaders.catalog_loader import LoadedBenchmark, RawRuleRecord
from cis_catalog.models import (
    AssessmentType,
    BenchmarkManifest,
    ImplementationStatus,
    Rule,
    Severity,
    VerificationStatus,
)
from cis_catalog.registry import BenchmarkRegistry
from cis_catalog.registry.benchmark_registry import cis_id_sort_key

pytestmark = pytest.mark.unit


def test_registry_loads_and_filters_rules(valid_catalog_dir: Path) -> None:
    registry = BenchmarkRegistry.from_directory(valid_catalog_dir)
    benchmarks = registry.list_benchmarks()
    assert len(benchmarks) == 1
    assert benchmarks[0].benchmark_version == "2.0.0"

    l1_rules = registry.list_rules(profile="level-1-server")
    assert [r.cis_id for r in l1_rules] == ["1.1.1.1", "2.1.1"]

    manual_rules = registry.list_rules(assessment_type=AssessmentType.MANUAL)
    assert [r.cis_id for r in manual_rules] == ["2.1.1"]

    med_rules = registry.list_rules(severity=Severity.MEDIUM)
    assert len(med_rules) == 2

    approved = registry.list_rules(implementation_status=ImplementationStatus.APPROVED)
    assert [r.cis_id for r in approved] == ["2.1.1"]

    official = registry.list_rules(verification_status=VerificationStatus.OFFICIALLY_VERIFIED)
    assert [r.cis_id for r in official] == ["2.1.1"]

    search_hits = registry.list_rules(search="cramfs")
    assert [r.cis_id for r in search_hits] == ["1.1.1.1"]

    stats = registry.statistics()
    assert stats["total_benchmarks"] == 1
    assert stats["total_rules"] == 3


def test_registry_supports_multiple_benchmark_versions(tmp_path: Path) -> None:
    for ver in ("1.0.0", "2.0.0"):
        bm_dir = tmp_path / "ubuntu" / "24.04" / ver
        (bm_dir / "rules" / "section_1").mkdir(parents=True)
        (bm_dir / "metadata.yaml").write_text(
            yaml.safe_dump(
                {
                    "benchmark_id": "cis_ubuntu_24_04_lts",
                    "title": f"CIS Ubuntu 24.04 {ver}",
                    "os_distribution": "ubuntu",
                    "os_version": "24.04",
                    "benchmark_version": ver,
                    "profiles": ["level-1-server"],
                }
            ),
            encoding="utf-8",
        )
        rule = make_valid_rule_dict(cis_id="1.1.1.1", benchmark_version=ver)
        (bm_dir / "rules" / "section_1" / "1_1_1_1.yaml").write_text(
            yaml.safe_dump(rule), encoding="utf-8"
        )

    registry = BenchmarkRegistry.from_directory(tmp_path)
    versions = [b.benchmark_version for b in registry.list_benchmarks(os_distribution="ubuntu")]
    assert versions == ["1.0.0", "2.0.0"]
    latest = registry.get_benchmark_by_os("ubuntu", "24.04")
    assert latest is not None
    assert latest.benchmark_version == "2.0.0"
    assert len(registry.list_rules()) == 2

    # Specific version lookup & missing OS/version lookups
    v1 = registry.get_benchmark_by_os("ubuntu", "24.04", benchmark_version="1.0.0")
    assert v1 is not None
    assert v1.benchmark_version == "1.0.0"
    assert registry.get_benchmark_by_os("ubuntu", "24.04", benchmark_version="9.9.9") is None
    assert registry.get_benchmark_by_os("rhel", "9") is None

    # get_benchmark and get_rule
    assert registry.get_benchmark("cis_ubuntu_24_04_lts", "1.0.0") is v1
    uid = v1.rules[0].rule_uid
    assert registry.get_rule(uid) is not None
    assert registry.get_rule("nonexistent.uid") is None

    # list_rules filtering by os_distribution, os_version, benchmark_id (including non-matches)
    assert len(registry.list_rules(os_distribution="ubuntu", os_version="24.04")) == 2
    assert registry.list_rules(os_distribution="debian") == []
    assert registry.list_rules(os_version="22.04") == []
    assert registry.list_rules(benchmark_id="other_bm") == []


def test_registry_fallbacks_and_non_numeric_sorting(tmp_path: Path) -> None:
    registry = BenchmarkRegistry()

    # 1. Manifest-only benchmark (metadata is None)
    manifest = BenchmarkManifest(
        benchmark_id="cis_debian_12",
        title="CIS Debian 12",
        os_distribution="debian",
        os_version="12",
        benchmark_version="custom-alpha",
    )
    bm_manifest = LoadedBenchmark(root_dir=tmp_path / "m", manifest=manifest)
    entry_m = registry.register_benchmark(bm_manifest)
    assert entry_m.benchmark_id == "cis_debian_12"

    # 2. Rules-only benchmark (metadata and manifest are None)
    rule_dict = make_valid_rule_dict(cis_id="1.1.a", benchmark_version="1.0.0")
    rule = Rule.model_validate(rule_dict)
    bm_rules_only = LoadedBenchmark(
        root_dir=tmp_path / "r",
        rule_records=[RawRuleRecord(file_path=tmp_path / "r.yaml", raw_data=rule_dict, rule=rule)],
    )
    entry_r = registry.register_benchmark(bm_rules_only)
    assert entry_r.benchmark_id == rule.benchmark_id
    assert entry_r.rules[0].cis_id == "1.1.a"

    # 3. Empty benchmark (no metadata, manifest, or rules)
    bm_empty = LoadedBenchmark(root_dir=tmp_path / "empty_dir")
    entry_e = registry.register_benchmark(bm_empty)
    assert entry_e.benchmark_id == "empty_dir"
    assert entry_e.benchmark_version == "0.0.0"

    # Sorting works across non-PEP440 version and non-digit CIS ID segments
    sorted_bms = registry.list_benchmarks()
    assert len(sorted_bms) == 3
    assert cis_id_sort_key("1.1.2") < cis_id_sort_key("1.1.a")
