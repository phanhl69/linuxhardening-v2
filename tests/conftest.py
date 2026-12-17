"""Shared pytest fixtures and synthetic rule builders (no secrets, no network)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
VALID_CATALOG_DIR = FIXTURES_DIR / "valid_catalog"
SECURITY_FIXTURES_DIR = FIXTURES_DIR / "security"
SCHEMAS_DIR = REPO_ROOT / "schemas"


def make_valid_rule_dict(
    *,
    cis_id: str = "1.1.1.1",
    title: str = "Ensure cramfs kernel module is not available",
    benchmark_id: str = "cis_ubuntu_24_04_lts",
    benchmark_version: str = "2.0.0",
    os_distribution: str = "ubuntu",
    os_version: str = "24.04",
    section_id: str = "1",
    subsection_id: str = "1.1.1",
    profiles: list[str] | None = None,
    assessment_type: str = "Automated",
    verification_status: str = "REFERENCE_VERIFIED",
    implementation_status: str = "VALIDATED",
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a minimal valid Rule YAML dict matching Sections 6.1-6.9."""
    cis_underscored = cis_id.replace(".", "_")
    ver_underscored = benchmark_version.replace(".", "_")
    rule_uid = f"cis.{os_distribution}.{os_version}.v{ver_underscored}.{cis_underscored}"
    is_manual = assessment_type == "Manual"
    prof_list = profiles if profiles is not None else ["level-1-server", "level-2-server"]

    data: dict[str, Any] = {
        "schema_version": "1.0.0",
        "rule_uid": rule_uid,
        "cis_id": cis_id,
        "title": title,
        "benchmark_id": benchmark_id,
        "benchmark_version": benchmark_version,
        "os_family": "linux",
        "os_distribution": os_distribution,
        "os_version": os_version,
        "section_id": section_id,
        "subsection_id": subsection_id,
        "category": "filesystem_kernel_modules",
        "profiles": list(prof_list),
        "tags": ["filesystem", "kernel-module"],
        "description": "Project-authored technical description of filesystem module restriction.",
        "rationale": "Disabling unused legacy filesystem modules reduces kernel attack surface.",
        "security_objective": "Prevent loading unnecessary kernel filesystem drivers.",
        "impact": "Systems relying on the target legacy filesystem will lose mount support.",
        "references": [
            {
                "name": "Ubuntu 24.04 CIS Reference",
                "source_type": "reference",
                "url": "https://documentation.ubuntu.com/security/",
                "version": benchmark_version,
                "section_ref": cis_id,
            }
        ],
        "source_location": "https://documentation.ubuntu.com/security/",
        "source_version": benchmark_version,
        "source_checksum": None,
        "source_license": "Project-Authored Metadata (CC-BY-4.0 / MIT)",
        "last_verified_at": "2026-01-15",
        "content_origin": "project_authored",
        "assessment_type": assessment_type,
        "severity": "Medium",
        "severity_source": "project_derived",
        "severity_rationale": "Derived from kernel attack-surface exposure assessment.",
        "control_family": "system_integrity",
        "automation_supported": not is_manual,
        "verification_status": verification_status,
        "implementation_status": implementation_status,
        "supported_operating_systems": ["ubuntu"],
        "supported_os_versions": [os_version],
        "supported_profiles": list(prof_list),
        "required_packages": [],
        "required_services": [],
        "required_capabilities": [],
        "applicability_conditions": [],
        "dependencies": [],
        "conflicts": [],
        "alternative_group": None,
        "not_applicable_conditions": [],
        "audit_method": "manual_inspection" if is_manual else "declarative_kernel_module_check",
        "collector_type": "manual" if is_manual else "kernel_module",
        "required_evidence": [
            {
                "evidence_id": "modprobe_cfg",
                "collector": "file_content" if not is_manual else "manual",
                "target": "/etc/modprobe.d/",
            }
        ],
        "evidence_schema": None,
        "expected_state": {"loaded": False, "disabled": True},
        "evaluation_operator": "manual_verification" if is_manual else "kernel_parameter",
        "evaluation_conditions": [
            {
                "operator": "manual_verification" if is_manual else "equals",
                "field": "disabled",
                "expected": True,
            }
        ],
        "configuration_precedence": ["/etc/modprobe.d/*.conf", "/lib/modprobe.d/*.conf"],
        "privilege_requirements": "read_only_root_or_audit",
        "timeout": 15,
        "error_handling": {"on_missing_evidence": "UNKNOWN", "on_collector_error": "ERROR"},
        "manual_review_requirements": (
            {"instructions": "Verify site policy exception documentation."} if is_manual else None
        ),
        "evaluation_logic": {
            "PASS": "Module is neither loaded nor loadable via modprobe configuration",
            "FAIL": "Module is loaded or lacks install /bin/false and blacklist entries",
            "NOT_APPLICABLE": "Kernel does not support loadable modules",
            "MANUAL_REVIEW": "Requires administrator review" if is_manual else None,
            "ERROR": "Collector failed to inspect modprobe configuration",
            "UNKNOWN": "Required evidence could not be collected",
            "effective_state": "Runtime lsmod state",
            "declared_config": "/etc/modprobe.d/*.conf",
            "persistent_config": "/etc/modprobe.d/*.conf",
        },
        "remediation_summary": "Add install /bin/false and blacklist directives in modprobe.d.",
        "recommended_state": {"modprobe_install": "/bin/false", "blacklisted": True},
        "remediation_type": "kernel_sysctl",
        "remediation_impact": "Low impact unless legacy filesystem is explicitly required.",
        "change_risk": "low",
        "approval_required": True,
        "backup_required": True,
        "restart_required": False,
        "reboot_required": False,
        "rollback_supported": True,
        "rollback_notes": "Remove custom modprobe.d drop-in file.",
        "post_remediation_validation": "Re-run declarative modprobe check.",
        "test_cases": (
            [{"name": "module_disabled_passes", "expected_result": "PASS"}]
            if not is_manual
            else [{"name": "manual_evidence_present", "expected_result": "MANUAL_REVIEW"}]
        ),
        "pass_fixtures": [] if is_manual else [{"loaded": False, "disabled": True}],
        "fail_fixtures": [] if is_manual else [{"loaded": True, "disabled": False}],
        "not_applicable_fixtures": [],
        "error_fixtures": [],
        "edge_cases": [],
        "regression_cases": [],
        "test_status": "passing",
        "last_tested_at": "2026-01-16",
        "created_at": "2026-01-10",
        "updated_at": "2026-01-16",
        "introduced_in": benchmark_version,
        "modified_in": None,
        "deprecated_in": None,
        "supersedes": [],
        "superseded_by": [],
        "maintainer": "security-catalog-team",
        "review_status": "APPROVED" if implementation_status == "APPROVED" else "IN_REVIEW",
        "change_history": [
            {
                "date": "2026-01-16",
                "version": benchmark_version,
                "author": "security-catalog-team",
                "summary": "Initial rule definition",
            }
        ],
    }
    if overrides:
        data = copy.deepcopy(data)
        data.update(overrides)
    return data


@pytest.fixture
def valid_rule_dict() -> dict[str, Any]:
    return make_valid_rule_dict()


@pytest.fixture
def valid_catalog_dir() -> Path:
    return VALID_CATALOG_DIR


@pytest.fixture
def security_fixtures_dir() -> Path:
    return SECURITY_FIXTURES_DIR
