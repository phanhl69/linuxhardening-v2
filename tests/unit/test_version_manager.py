"""Unit tests for VersionManager benchmark diff detection (Section 12)."""

from __future__ import annotations

import pytest
from tests.conftest import make_valid_rule_dict

from cis_catalog.models import Rule
from cis_catalog.registry import BenchmarkEntry, VersionManager

pytestmark = pytest.mark.unit


def _entry_from_rules(version: str, rules: list[Rule]) -> BenchmarkEntry:
    return BenchmarkEntry(
        benchmark_id="cis_ubuntu_24_04_lts",
        benchmark_version=version,
        os_distribution="ubuntu",
        os_version="24.04",
        rules_by_uid={r.rule_uid: r for r in rules},
        rules_by_cis_id={r.cis_id: r for r in rules},
    )


def test_version_manager_detects_all_change_categories() -> None:
    old_rules = [
        Rule.model_validate(make_valid_rule_dict(cis_id="1.1.1.1", benchmark_version="1.0.0")),
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="1.1.1.2",
                title="Ensure freevxfs kernel module is not available",
                benchmark_version="1.0.0",
            )
        ),
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="1.1.1.3",
                title="Legacy rule to be removed",
                benchmark_version="1.0.0",
            )
        ),
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="1.1.1.4",
                title="Rule to be renumbered",
                benchmark_version="1.0.0",
            )
        ),
    ]

    new_rules = [
        # Unchanged
        Rule.model_validate(make_valid_rule_dict(cis_id="1.1.1.1", benchmark_version="2.0.0")),
        # Modified across profiles, assessment_type, expected_state, applicability, remediation
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="1.1.1.2",
                title="Ensure freevxfs kernel module is not available",
                benchmark_version="2.0.0",
                profiles=["level-1-server"],
                assessment_type="Manual",
                overrides={
                    "required_packages": ["kmod"],
                    "expected_state": {"loaded": False, "enforced": True},
                    "remediation_summary": "Updated remediation instructions.",
                },
            )
        ),
        # Renumbered from 1.1.1.4 -> 1.1.1.9 via supersedes
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="1.1.1.9",
                title="Rule to be renumbered",
                benchmark_version="2.0.0",
                overrides={"supersedes": ["cis.ubuntu.24.04.v1_0_0.1_1_1_4"]},
            )
        ),
        # Added
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="1.1.2.1",
                title="Ensure /tmp is a separate partition",
                benchmark_version="2.0.0",
            )
        ),
    ]

    diff = VersionManager().compare_benchmarks(
        _entry_from_rules("1.0.0", old_rules),
        _entry_from_rules("2.0.0", new_rules),
    )

    assert diff.unchanged_count == 1
    assert [r.cis_id_new for r in diff.added_rules] == ["1.1.2.1"]
    assert [r.cis_id_old for r in diff.removed_rules] == ["1.1.1.3"]
    assert [r.cis_id_new for r in diff.renumbered_rules] == ["1.1.1.9"]
    assert [r.cis_id_new for r in diff.modified_rules] == ["1.1.1.2"]

    assert len(diff.changed_profiles) == 1
    assert len(diff.changed_assessment_types) == 1
    assert len(diff.changed_applicability) == 1
    assert len(diff.changed_expected_configuration) == 1
    assert len(diff.changed_remediation) == 1

    md = diff.to_markdown()
    assert "Added rules: 1" in md
    assert "Renumbered rules: 1" in md
