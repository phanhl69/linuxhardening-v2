"""Unit tests for core catalog Pydantic models, enums, and Rule UID utilities."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from cis_catalog.models import (
    AssessmentResult,
    AssessmentType,
    BenchmarkManifest,
    BenchmarkMetadata,
    ImplementationStatus,
    ProfileDefinition,
    Rule,
    Severity,
    SeveritySource,
    VerificationStatus,
    build_rule_uid,
    parse_rule_uid,
)

pytestmark = pytest.mark.unit


def test_shared_contract_enum_values() -> None:
    assert [e.value for e in AssessmentResult] == [
        "PASS",
        "FAIL",
        "NOT_APPLICABLE",
        "MANUAL_REVIEW",
        "ERROR",
        "UNKNOWN",
    ]
    assert [e.value for e in VerificationStatus] == [
        "UNVERIFIED",
        "REFERENCE_VERIFIED",
        "OFFICIALLY_VERIFIED",
        "SOURCE_CONFLICT",
        "NEEDS_REVIEW",
    ]
    assert [e.value for e in ImplementationStatus] == [
        "DRAFT",
        "DEFINED",
        "VALIDATED",
        "TESTED",
        "APPROVED",
        "DEPRECATED",
    ]
    assert [e.value for e in Severity] == [
        "Critical",
        "High",
        "Medium",
        "Low",
        "Informational",
        "Unrated",
    ]
    assert [e.value for e in SeveritySource] == [
        "cis_official",
        "project_derived",
        "nvd_cvss",
        "vendor_advisory",
        "unrated",
    ]
    assert [e.value for e in AssessmentType] == ["Automated", "Manual", "Hybrid"]


def test_rule_uid_build_and_parse_roundtrip() -> None:
    uid = build_rule_uid("ubuntu", "24.04", "2.0.0", "1.1.1.1")
    assert uid == "cis.ubuntu.24.04.v2_0_0.1_1_1_1"
    parsed = parse_rule_uid(uid)
    assert parsed["distro"] == "ubuntu"
    assert parsed["os_version"] == "24.04"
    assert parsed["benchmark_version"] == "2.0.0"
    assert parsed["cis_id"] == "1.1.1.1"

    uid_underscored = build_rule_uid(
        "ubuntu", "24.04", "2.0.0", "5.2.1", normalize_os_dots=True
    )
    assert uid_underscored == "cis.ubuntu.24_04.v2_0_0.5_2_1"
    assert parse_rule_uid(uid_underscored)["cis_id"] == "5.2.1"


def test_rule_uid_rejects_invalid_format() -> None:
    with pytest.raises(ValueError):
        parse_rule_uid("ubuntu.24.04.1_1_1_1")
    with pytest.raises(ValueError):
        build_rule_uid("ubuntu", "24.04", "2.0", "1.1.1.1")


def test_rule_model_validates_flat_and_grouped_layouts(
    valid_rule_dict: dict[str, Any],
) -> None:
    flat_rule = Rule.model_validate(valid_rule_dict)
    assert flat_rule.rule_uid == "cis.ubuntu.24.04.v2_0_0.1_1_1_1"
    assert flat_rule.evaluation_logic.pass_condition

    grouped_payload = {
        "identification": {
            k: valid_rule_dict[k]
            for k in (
                "schema_version",
                "rule_uid",
                "cis_id",
                "title",
                "benchmark_id",
                "benchmark_version",
                "os_family",
                "os_distribution",
                "os_version",
                "section_id",
                "subsection_id",
                "category",
                "profiles",
                "tags",
            )
        },
        "documentation": {
            k: valid_rule_dict[k]
            for k in (
                "description",
                "rationale",
                "security_objective",
                "impact",
                "references",
                "source_location",
                "source_version",
                "source_checksum",
                "source_license",
                "last_verified_at",
                "content_origin",
            )
        },
        "classification": {
            k: valid_rule_dict[k]
            for k in (
                "assessment_type",
                "severity",
                "severity_source",
                "severity_rationale",
                "control_family",
                "automation_supported",
                "verification_status",
                "implementation_status",
            )
        },
        "applicability": {
            k: valid_rule_dict[k]
            for k in (
                "supported_operating_systems",
                "supported_os_versions",
                "supported_profiles",
                "dependencies",
                "conflicts",
                "alternative_group",
            )
        },
        "audit_specification": {
            k: valid_rule_dict[k]
            for k in (
                "audit_method",
                "collector_type",
                "required_evidence",
                "expected_state",
                "evaluation_operator",
                "evaluation_conditions",
                "privilege_requirements",
                "timeout",
                "error_handling",
            )
        },
        "evaluation_logic": valid_rule_dict["evaluation_logic"],
        "remediation_metadata": {
            k: valid_rule_dict[k]
            for k in (
                "remediation_summary",
                "recommended_state",
                "remediation_type",
                "remediation_impact",
                "change_risk",
            )
        },
        "testing_metadata": {
            k: valid_rule_dict[k]
            for k in ("test_cases", "pass_fixtures", "fail_fixtures", "test_status")
        },
        "lifecycle_management": {
            k: valid_rule_dict[k]
            for k in (
                "created_at",
                "updated_at",
                "introduced_in",
                "maintainer",
                "review_status",
                "change_history",
            )
        },
    }
    grouped_rule = Rule.model_validate(grouped_payload)
    assert grouped_rule.rule_uid == flat_rule.rule_uid


def test_rule_model_rejects_extra_unknown_fields(
    valid_rule_dict: dict[str, Any],
) -> None:
    valid_rule_dict["unexpected_field"] = "nope"
    with pytest.raises(ValidationError):
        Rule.model_validate(valid_rule_dict)


def test_benchmark_and_profile_models() -> None:
    meta = BenchmarkMetadata(
        benchmark_id="cis_ubuntu_24_04_lts",
        title="CIS Ubuntu 24.04",
        os_distribution="ubuntu",
        os_version="24.04",
        benchmark_version="2.0.0",
        profiles=["level-1-server"],
    )
    manifest = BenchmarkManifest(
        benchmark_id="cis_ubuntu_24_04_lts",
        benchmark_version="2.0.0",
        os_distribution="ubuntu",
        os_version="24.04",
        total_rules=0,
    )
    profile = ProfileDefinition(
        profile_id="level-1-server",
        name="Level 1 - Server",
    )
    assert meta.benchmark_version == "2.0.0"
    assert manifest.total_rules == 0
    assert profile.profile_id == "level-1-server"
