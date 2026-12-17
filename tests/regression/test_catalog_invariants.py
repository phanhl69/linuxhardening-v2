"""Regression and static security-boundary invariants (Sections 13.3, 13.5)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest
from tests.conftest import FIXTURES_DIR, REPO_ROOT, SCHEMAS_DIR

from cis_catalog.loaders import CatalogLoader
from cis_catalog.models import (
    AssessmentType,
    ContentOrigin,
    DistributionPolicy,
    ImplementationStatus,
    VerificationStatus,
)
from cis_catalog.registry import BenchmarkRegistry, ProfileResolver
from cis_catalog.validators import CatalogValidator, SchemaValidator

pytestmark = [pytest.mark.regression, pytest.mark.security]

UBUNTU_24_04_DIR = REPO_ROOT / "benchmarks" / "ubuntu" / "24.04" / "2.0.0"

_FORBIDDEN_CALLS = {"eval", "exec", "system", "popen"}
_SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA|EC|OPENSSH|PRIVATE) KEY-----"),
    re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
)
_RESTRICTED_LICENSE_MARKERS = (
    "non-distributable",
    "non_distributable",
    "cis_restricted",
    "cis_proprietary",
    "no redistribution",
    "all rights reserved",
)


def test_source_package_contains_no_dynamic_code_or_shell_execution() -> None:
    src_dir = REPO_ROOT / "src" / "cis_catalog"
    for py_file in src_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name != "subprocess", f"subprocess import in {py_file}"
            elif isinstance(node, ast.ImportFrom):
                assert node.module != "subprocess", f"subprocess import in {py_file}"
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in _FORBIDDEN_CALLS:
                    raise AssertionError(
                        f"Forbidden call {node.func.id}() in {py_file}:{node.lineno}"
                    )
                if isinstance(node.func, ast.Attribute) and node.func.attr in {
                    "system",
                    "popen",
                    "UnsafeLoader",
                    "FullLoader",
                }:
                    raise AssertionError(
                        f"Forbidden attribute {node.func.attr} in {py_file}:{node.lineno}"
                    )


def test_fixtures_contain_no_credentials_or_private_keys() -> None:
    for path in FIXTURES_DIR.rglob("*"):
        if path.is_file():
            content = path.read_text(encoding="utf-8")
            for pattern in _SECRET_PATTERNS:
                assert not pattern.search(content), f"Sensitive pattern found in {path}"


def test_catalog_load_validate_and_profile_resolution_are_deterministic(
    valid_catalog_dir: Path,
) -> None:
    catalog = CatalogLoader().load_catalog(valid_catalog_dir, strict=True)
    report = CatalogValidator().validate_catalog(catalog)
    assert report.valid

    registry = BenchmarkRegistry.from_catalog(catalog)
    bm = registry.get_benchmark("cis-ubuntu-24.04-lts", "2.0.0")
    assert bm is not None

    resolver = ProfileResolver()
    res1 = resolver.resolve(bm, "level-2-server")
    res2 = resolver.resolve(bm, "level-2-server")
    assert res1.rule_uids == res2.rule_uids == [
        "cis.ubuntu.24.04.v2_0_0.1_1_1_1",
        "cis.ubuntu.24.04.v2_0_0.1_1_1_2",
        "cis.ubuntu.24.04.v2_0_0.2_1_1",
    ]
    for rule in bm.rules:
        assert len(rule.references) >= 1
        assert rule.source_location


def test_ubuntu_24_04_catalog_regression_invariants() -> None:
    """Lock in Section 13.3 invariants on the full 333-rule Ubuntu 24.04 v2.0.0 catalog."""
    bm = CatalogLoader().load_benchmark_dir(UBUNTU_24_04_DIR, strict=True)
    rules = bm.rules

    # 1. Total and minimum verified rule counts
    assert len(rules) == 333
    verified_count = sum(
        1 for r in rules if r.verification_status == VerificationStatus.REFERENCE_VERIFIED
    )
    assert verified_count >= 286
    assert sum(1 for r in rules if r.verification_status == VerificationStatus.UNVERIFIED) == 0

    # 2. No UNVERIFIED / SOURCE_CONFLICT / NEEDS_REVIEW rule marked APPROVED
    unapproved_statuses = {
        VerificationStatus.UNVERIFIED,
        VerificationStatus.SOURCE_CONFLICT,
        VerificationStatus.NEEDS_REVIEW,
    }
    for rule in rules:
        if rule.verification_status in unapproved_statuses:
            assert rule.implementation_status != ImplementationStatus.APPROVED, (
                f"{rule.rule_uid} is {rule.verification_status} but marked APPROVED"
            )

    # 3. Licensing and provenance invariants (no non-distributable / official_verbatim content)
    for rule in rules:
        origin = (
            rule.content_origin.origin
            if hasattr(rule.content_origin, "origin")
            else rule.content_origin
        )
        assert origin != ContentOrigin.OFFICIAL_VERBATIM
        if hasattr(rule.content_origin, "distributable"):
            assert rule.content_origin.distributable is True
            assert rule.content_origin.distribution_policy not in {
                DistributionPolicy.RESTRICTED_NO_REDISTRIBUTE,
                DistributionPolicy.USER_SUPPLIED_ONLY,
            }
        license_lower = rule.source_license.lower()
        for marker in _RESTRICTED_LICENSE_MARKERS:
            assert marker not in license_lower, (
                f"Restricted license marker {marker!r} in {rule.rule_uid}"
            )

    # 4. Source references, automated test fixtures, and manual review requirements
    for rule in rules:
        assert len(rule.references) >= 1, f"{rule.rule_uid} missing references"
        assert rule.source_location.strip(), f"{rule.rule_uid} missing source_location"

        if rule.assessment_type == AssessmentType.AUTOMATED:
            assert rule.automation_supported is True
            assert len(rule.test_cases) >= 1, f"{rule.rule_uid} missing test_cases"
            assert len(rule.pass_fixtures) >= 1, f"{rule.rule_uid} missing pass_fixtures"
            assert len(rule.fail_fixtures) >= 1, f"{rule.rule_uid} missing fail_fixtures"
            assert rule.error_handling.get("on_missing_evidence") != "PASS"
        elif rule.assessment_type == AssessmentType.MANUAL:
            assert rule.manual_review_requirements, (
                f"{rule.rule_uid} missing manual_review_requirements"
            )

    # 5. Schema compatibility across metadata, profiles, and all 333 rules
    schema_validator = SchemaValidator(SCHEMAS_DIR)
    assert schema_validator.available_schemas >= {"rule", "benchmark", "profile", "evidence"}
    report = CatalogValidator(schemas_dir=SCHEMAS_DIR).validate_benchmark(bm)
    assert report.valid is True
    assert report.errors == []

    # 6. Profile mappings invariant
    registry = BenchmarkRegistry()
    entry = registry.register_benchmark(bm)
    resolver = ProfileResolver()
    l1_server = set(resolver.resolve(entry, "level1-server").rule_uids)
    l2_server = set(resolver.resolve(entry, "level2-server").rule_uids)
    l1_ws = set(resolver.resolve(entry, "level1-workstation").rule_uids)
    l2_ws = set(resolver.resolve(entry, "level2-workstation").rule_uids)
    assert len(l1_server) == 259
    assert len(l2_server) == 333
    assert len(l1_ws) == 249
    assert len(l2_ws) == 331
    assert l1_server.issubset(l2_server)
    assert l1_ws.issubset(l2_ws)
