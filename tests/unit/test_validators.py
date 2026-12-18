"""Tests for all 15 Section 8 validation rules and structured error reporting."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from tests.conftest import SCHEMAS_DIR, make_valid_rule_dict

from cis_catalog.loaders import CatalogLoader
from cis_catalog.loaders.catalog_loader import CatalogLoadErrorRecord, LoadedCatalog
from cis_catalog.validators import CatalogValidator

pytestmark = pytest.mark.unit


def _write_yaml(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def _make_benchmark_dir(
    root: Path,
    rules: list[tuple[str, dict[str, Any]]],
    *,
    metadata_overrides: dict[str, Any] | None = None,
) -> Path:
    bm_dir = root / "ubuntu" / "24.04" / "2.0.0"
    metadata: dict[str, Any] = {
        "schema_version": "1.0.0",
        "benchmark_id": "cis_ubuntu_24_04_lts",
        "title": "CIS Ubuntu 24.04 LTS",
        "os_family": "linux",
        "os_distribution": "ubuntu",
        "os_version": "24.04",
        "benchmark_version": "2.0.0",
        "profiles": ["level-1-server", "level-2-server"],
        "sections": [
            {"section_id": "1", "title": "Initial Setup", "subsections": ["1.1.1"]},
            {"section_id": "2", "title": "Services", "subsections": ["2.1"]},
        ],
        "alternative_groups": [{"group_id": "time_sync_group"}],
    }
    if metadata_overrides:
        metadata.update(metadata_overrides)
    _write_yaml(bm_dir / "metadata.yaml", metadata)
    for rel_path, rule_data in rules:
        _write_yaml(bm_dir / "rules" / rel_path, rule_data)
    return bm_dir


def test_valid_catalog_passes_validation(valid_catalog_dir: Path) -> None:
    validator = CatalogValidator(schemas_dir=SCHEMAS_DIR)
    report = validator.validate_path(valid_catalog_dir)
    assert report.valid, f"Unexpected validation errors: {report.errors}"
    assert report.checked_rules == 3


def test_1_duplicate_rule_uid(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(cis_id="1.1.1.1")
    r2 = make_valid_rule_dict(cis_id="1.1.1.1")
    bm_dir = _make_benchmark_dir(
        tmp_path, [("section_1/a.yaml", r1), ("section_1/b.yaml", r2)]
    )
    report = CatalogValidator().validate_path(bm_dir)
    assert not report.valid
    assert "DUPLICATE_RULE_UID" in report.error_codes
    dup_err = next(e for e in report.errors if e.code == "DUPLICATE_RULE_UID")
    assert dup_err.file_path.endswith("b.yaml")
    assert dup_err.field_path == "rule_uid"


def test_2_duplicate_cis_id_within_same_benchmark(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(cis_id="1.1.1.1")
    r2 = make_valid_rule_dict(cis_id="1.1.1.1")
    r2["rule_uid"] = "cis.ubuntu.24_04.v2_0_0.1_1_1_1"
    bm_dir = _make_benchmark_dir(
        tmp_path, [("section_1/a.yaml", r1), ("section_1/b.yaml", r2)]
    )
    report = CatalogValidator().validate_path(bm_dir)
    assert "DUPLICATE_CIS_ID" in report.error_codes


def test_3_invalid_profile(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(profiles=["nonexistent-profile"])
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "INVALID_PROFILE" in report.error_codes
    err = next(e for e in report.errors if e.code == "INVALID_PROFILE")
    assert err.field_path == "profiles[0]"


def test_4_invalid_section_and_subsection(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(cis_id="9.1.1", section_id="9", subsection_id="9.1")
    bm_dir = _make_benchmark_dir(tmp_path, [("section_9/9_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "INVALID_SECTION" in report.error_codes


def test_5_invalid_enum(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(overrides={"severity": "Catastrophic"})
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "INVALID_ENUM" in report.error_codes
    err = next(e for e in report.errors if e.code == "INVALID_ENUM")
    assert err.field_path == "severity"


def test_6_missing_required_metadata(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict()
    del r1["rationale"]
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "MISSING_REQUIRED_METADATA" in report.error_codes
    err = next(e for e in report.errors if e.code == "MISSING_REQUIRED_METADATA")
    assert err.field_path == "rationale"


def test_7_missing_source_references(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(overrides={"references": []})
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "MISSING_SOURCE_REFERENCES" in report.error_codes


def test_8_invalid_dependencies(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(
        overrides={"dependencies": ["cis.ubuntu.24.04.v2_0_0.9_9_9_9"]}
    )
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "INVALID_DEPENDENCY" in report.error_codes
    err = next(e for e in report.errors if e.code == "INVALID_DEPENDENCY")
    assert err.field_path == "dependencies[0]"


def test_9_circular_dependencies(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(
        cis_id="1.1.1.1",
        overrides={"dependencies": ["cis.ubuntu.24.04.v2_0_0.1_1_1_2"]},
    )
    r2 = make_valid_rule_dict(
        cis_id="1.1.1.2",
        overrides={"dependencies": ["cis.ubuntu.24.04.v2_0_0.1_1_1_1"]},
    )
    bm_dir = _make_benchmark_dir(
        tmp_path, [("section_1/1_1_1_1.yaml", r1), ("section_1/1_1_1_2.yaml", r2)]
    )
    report = CatalogValidator().validate_path(bm_dir)
    assert "CIRCULAR_DEPENDENCY" in report.error_codes


def test_10_invalid_alternative_groups(tmp_path: Path) -> None:
    # Singleton and undeclared alternative group
    r1 = make_valid_rule_dict(
        cis_id="1.1.1.1",
        overrides={"alternative_group": "undeclared_group"},
    )
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "INVALID_ALTERNATIVE_GROUP" in report.error_codes


def test_11_missing_test_cases(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(overrides={"test_cases": [], "pass_fixtures": []})
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "MISSING_TEST_CASES" in report.error_codes


def test_12_unsupported_evaluation_operator(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(
        overrides={
            "evaluation_operator": "arbitrary_shell_exec",
            "evaluation_conditions": [{"operator": "eval_python", "expr": "1+1"}],
        }
    )
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    op_errors = [e for e in report.errors if e.code == "UNSUPPORTED_EVALUATION_OPERATOR"]
    assert len(op_errors) == 2


def test_13_inconsistent_benchmark_version(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(benchmark_version="1.0.0")
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "INCONSISTENT_BENCHMARK_VERSION" in report.error_codes


def test_14_unverified_rule_marked_approved(tmp_path: Path) -> None:
    # UNVERIFIED + APPROVED is rejected under all modes
    r1 = make_valid_rule_dict(
        verification_status="UNVERIFIED",
        implementation_status="APPROVED",
    )
    bm_dir = _make_benchmark_dir(tmp_path / "unverified", [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "UNVERIFIED_APPROVED_RULE" in report.error_codes
    err = next(e for e in report.errors if e.code == "UNVERIFIED_APPROVED_RULE")
    assert err.field_path == "implementation_status"

    # REFERENCE_VERIFIED + APPROVED is rejected by default unified policy
    r_ref = make_valid_rule_dict(
        verification_status="REFERENCE_VERIFIED",
        implementation_status="APPROVED",
    )
    bm_ref = _make_benchmark_dir(tmp_path / "ref", [("section_1/1_1_1_1.yaml", r_ref)])
    rep_ref = CatalogValidator().validate_path(bm_ref)
    assert not rep_ref.valid
    assert "UNVERIFIED_APPROVED_RULE" in rep_ref.error_codes

    # Legacy compatibility mode permits REFERENCE_VERIFIED + APPROVED
    rep_compat = CatalogValidator(
        require_official_verification_for_approved=False
    ).validate_path(bm_ref)
    assert rep_compat.valid

    # OFFICIALLY_VERIFIED + APPROVED requires review_status == APPROVED
    r_unreviewed = make_valid_rule_dict(
        verification_status="OFFICIALLY_VERIFIED",
        implementation_status="APPROVED",
        overrides={"review_status": "IN_REVIEW"},
    )
    rep_unrev = CatalogValidator().validate_rule_dict(r_unreviewed)
    assert "UNVERIFIED_APPROVED_RULE" in rep_unrev.error_codes

    r_official = make_valid_rule_dict(
        verification_status="OFFICIALLY_VERIFIED",
        implementation_status="APPROVED",
        overrides={"review_status": "APPROVED"},
    )
    rep_ok = CatalogValidator().validate_rule_dict(r_official)
    assert rep_ok.valid, rep_ok.errors


def test_15_non_distributable_license_content(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(
        overrides={
            "content_origin": "official_verbatim",
            "source_license": "CIS Proprietary - No Redistribution",
        }
    )
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/1_1_1_1.yaml", r1)])
    report = CatalogValidator().validate_path(bm_dir)
    assert "NON_DISTRIBUTABLE_CONTENT" in report.error_codes


def test_validator_captures_yaml_load_errors_in_report(
    tmp_path: Path,
    security_fixtures_dir: Path,
) -> None:
    bm_dir = tmp_path / "bad_bm"
    (bm_dir / "rules").mkdir(parents=True)
    (bm_dir / "rules" / "dup.yaml").write_text(
        (security_fixtures_dir / "duplicate_keys.yaml").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    loaded = CatalogLoader().load_benchmark_dir(bm_dir, strict=False)
    report = CatalogValidator().validate_benchmark(loaded)
    assert not report.valid
    assert "YAML_LOAD_ERROR" in report.error_codes


def test_validator_grouped_dict_and_single_rule_edge_cases() -> None:
    validator = CatalogValidator()

    # Grouped structure flattening + evaluation_logic missing PASS & FAIL
    grouped_rule = {
        "identification": {
            "schema_version": "1.0.0",
            "rule_uid": "cis.ubuntu.24.04.v2_0_0.1_1_1_1",
            "cis_id": "1.1.1.1",
            "title": "Grouped rule",
            "benchmark_id": "cis_ubuntu_24_04_lts",
            "benchmark_version": "2.0.0",
        },
        "audit_specification": {
            "evaluation_logic": {"PASS": "", "FAIL": ""},
        },
    }
    rep_grouped = validator.validate_rule_dict(grouped_rule, file_path="grouped.yaml")
    field_paths = {e.field_path for e in rep_grouped.errors}
    assert "audit_specification.evaluation_logic.PASS" in field_paths
    assert "audit_specification.evaluation_logic.FAIL" in field_paths

    # Non-dict evaluation_logic + dict content_origin invalid enum/policy + bad references
    bad_rule = make_valid_rule_dict(
        overrides={
            "evaluation_logic": "not-a-dict",
            "content_origin": {
                "origin": "invalid_origin",
                "distributable": False,
                "distribution_policy": "invalid_policy",
            },
            "references": ["", {"name": "No locator"}, 123],
            "fail_fixtures": [],
        }
    )
    rep_bad = validator.validate_rule_dict(bad_rule, file_path="bad_rule.yaml")
    codes = rep_bad.error_codes
    assert "MISSING_REQUIRED_METADATA" in codes
    assert "INVALID_ENUM" in codes
    assert "NON_DISTRIBUTABLE_CONTENT" in codes
    assert "MISSING_SOURCE_REFERENCES" in codes
    assert "MISSING_TEST_CASES" in codes

    # Manual rule missing manual_review_requirements
    manual_missing = make_valid_rule_dict(
        assessment_type="Manual",
        overrides={"manual_review_requirements": None},
    )
    rep_manual = validator.validate_rule_dict(manual_missing, file_path="manual.yaml")
    assert "MISSING_REQUIRED_METADATA" in rep_manual.error_codes


def test_validator_rule_uid_and_section_cross_checks(tmp_path: Path) -> None:
    validator = CatalogValidator()

    for bad_uid in (
        "cis.rhel.24.04.v2_0_0.1_1_1_1",
        "cis.ubuntu.22.04.v2_0_0.1_1_1_1",
        "cis.ubuntu.24.04.v1_0_0.1_1_1_1",
        "cis.ubuntu.24.04.v2_0_0.1_1_1_9",
        "malformed-uid",
    ):
        r = make_valid_rule_dict(overrides={"rule_uid": bad_uid})
        rep = validator.validate_rule_dict(r, file_path="uid.yaml")
        assert "INCONSISTENT_BENCHMARK_VERSION" in rep.error_codes

    r_bad_semver = make_valid_rule_dict(overrides={"benchmark_version": "not-semver"})
    rep_semver = validator.validate_rule_dict(r_bad_semver)
    assert "INCONSISTENT_BENCHMARK_VERSION" in rep_semver.error_codes

    # Section mismatch with cis_id and unknown subsection_id against metadata
    r_sec_conflict = make_valid_rule_dict(cis_id="1.1.1.1", section_id="2", subsection_id="1.9.9")
    bm_dir = _make_benchmark_dir(tmp_path, [("section_1/conflict.yaml", r_sec_conflict)])
    rep_sec = validator.validate_path(bm_dir)
    assert "INVALID_SECTION" in rep_sec.error_codes

    r_bad_sub = make_valid_rule_dict(cis_id="1.9.9", section_id="1", subsection_id="1.9.9")
    bm_dir2 = _make_benchmark_dir(tmp_path / "sub", [("section_1/bad_sub.yaml", r_bad_sub)])
    rep_sub = validator.validate_path(bm_dir2)
    assert "INVALID_SECTION" in rep_sub.error_codes


def test_validator_manifest_profiles_conflicts_and_catalog_errors(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(
        cis_id="1.1.1.1",
        overrides={
            "dependencies": ["cis.ubuntu.24.04.v2_0_0.1_1_1_1"],
            "conflicts": [
                "cis.ubuntu.24.04.v2_0_0.1_1_1_1",
                "cis.ubuntu.24.04.v2_0_0.9_9_9_9",
            ],
            "alternative_group": "time_sync_group",
        },
    )
    r2 = make_valid_rule_dict(
        cis_id="1.1.1.2",
        overrides={
            "dependencies": ["cis.ubuntu.24.04.v2_0_0.1_1_1_1"],
            "alternative_group": "time_sync_group",
        },
    )
    r_no_uid = make_valid_rule_dict(cis_id="1.1.1.3")
    del r_no_uid["rule_uid"]

    bm_dir = _make_benchmark_dir(
        tmp_path,
        [
            ("section_1/1_1_1_1.yaml", r1),
            ("section_1/1_1_1_2.yaml", r2),
            ("section_1/no_uid.yaml", r_no_uid),
        ],
    )
    # Mismatched manifest.yaml
    _write_yaml(
        bm_dir / "manifest.yaml",
        {
            "benchmark_id": "cis_ubuntu_24_04_lts",
            "title": "Mismatched manifest",
            "os_distribution": "ubuntu",
            "os_version": "24.04",
            "benchmark_version": "9.9.9",
        },
    )
    # Invalid profile references + unparseable profile
    _write_yaml(
        bm_dir / "profiles" / "custom.yaml",
        {
            "profile_id": "custom-prof",
            "name": "Custom",
            "inherits_from": ["missing-parent"],
            "included_rules": ["cis.ubuntu.24.04.v2_0_0.8_8_8_8"],
        },
    )
    _write_yaml(bm_dir / "profiles" / "broken_prof.yaml", {"title": "Missing ID"})

    report = CatalogValidator().validate_path(bm_dir)
    codes = report.error_codes
    assert "INCONSISTENT_BENCHMARK_VERSION" in codes
    assert "INVALID_PROFILE" in codes
    assert "INVALID_DEPENDENCY" in codes
    assert "INVALID_ALTERNATIVE_GROUP" in codes

    # validate_catalog captures catalog-level load_errors
    cat = LoadedCatalog(
        root_dir=tmp_path,
        load_errors=[
            CatalogLoadErrorRecord(
                file_path=str(tmp_path / "escaped"),
                message="Traversal blocked",
                error_type="PathTraversalError",
            )
        ],
    )
    cat_report = CatalogValidator().validate_catalog(cat)
    assert not cat_report.valid
    assert "YAML_LOAD_ERROR" in cat_report.error_codes


def test_validator_partial_vs_complete_manifest_parity(tmp_path: Path) -> None:
    r1 = make_valid_rule_dict(cis_id="1.1.1.1")
    r2 = make_valid_rule_dict(cis_id="1.1.1.2")
    bm_dir = _make_benchmark_dir(
        tmp_path / "mtest",
        [("section_1/1_1_1_1.yaml", r1), ("section_1/1_1_1_2.yaml", r2)],
    )
    base_manifest = {
        "schema_version": "1.0.0",
        "document_type": "benchmark_manifest",
        "benchmark_id": "cis_ubuntu_24_04_lts",
        "benchmark_version": "2.0.0",
        "os_family": "linux",
        "os_distribution": "ubuntu",
        "os_version": "24.04",
        "manifest_status": "PARTIAL",
        "verification_status": "REFERENCE_VERIFIED",
        "official_total_rules": None,
        "catalog_total_rules": 1,
        "profiles": ["level-1-server", "level-2-server"],
        "sections": [
            {
                "section_id": "1",
                "title": "Initial Setup",
                "official_rule_count": None,
                "catalog_rule_count": 1,
            }
        ],
        "rules": [
            {
                "rule_uid": r1["rule_uid"],
                "cis_id": "1.1.1.1",
                "title": r1["title"],
                "section_id": "1",
                "subsection_id": "1.1.1",
                "file_path": "rules/section_1/1_1_1_1.yaml",
                "profiles": ["level-1-server", "level-2-server"],
                "assessment_type": "Automated",
                "verification_status": "REFERENCE_VERIFIED",
                "implementation_status": "VALIDATED",
            }
        ],
        "generated_at": "2026-12-18T00:00:00Z",
    }
    _write_yaml(bm_dir / "manifest.yaml", base_manifest)
    # PARTIAL allows extra unindexed rules on disk when indexed slice matches
    rep_partial = CatalogValidator().validate_path(bm_dir)
    assert rep_partial.valid, rep_partial.errors

    # COMPLETE rejects missing unindexed rule on disk + section mismatch
    base_manifest["manifest_status"] = "COMPLETE"
    _write_yaml(bm_dir / "manifest.yaml", base_manifest)
    rep_complete = CatalogValidator().validate_path(bm_dir)
    assert not rep_complete.valid
    assert "MANIFEST_DRIFT" in rep_complete.error_codes

    # Inheritance-only profile (0 direct rules) is valid when declared consistently
    inh_dir = _make_benchmark_dir(
        tmp_path / "inh",
        [("section_1/1_1_1_1.yaml", r1)],
        metadata_overrides={
            "sections": [{"section_id": "1", "title": "Initial Setup", "subsections": ["1.1.1"]}],
            "profiles": ["level-1-server", "level-2-server"],
        },
    )
    _write_yaml(
        inh_dir / "profiles" / "level1_server.yaml",
        {
            "profile_id": "level-1-server",
            "name": "Level 1 - Server",
            "level": 1,
            "target_environment": "server",
        },
    )
    _write_yaml(
        inh_dir / "profiles" / "level2_server.yaml",
        {
            "profile_id": "level-2-server",
            "name": "Level 2 - Server",
            "level": 2,
            "target_environment": "server",
            "inherits_from": ["level-1-server"],
        },
    )
    import hashlib

    r1_sha = hashlib.sha256(
        (inh_dir / "rules" / "section_1" / "1_1_1_1.yaml").read_bytes()
    ).hexdigest()
    _write_yaml(
        inh_dir / "manifest.yaml",
        {
            "schema_version": "1.0.0",
            "document_type": "benchmark_manifest",
            "benchmark_id": "cis_ubuntu_24_04_lts",
            "benchmark_version": "2.0.0",
            "os_family": "linux",
            "os_distribution": "ubuntu",
            "os_version": "24.04",
            "manifest_status": "COMPLETE",
            "verification_status": "REFERENCE_VERIFIED",
            "official_total_rules": None,
            "catalog_total_rules": 1,
            "profiles": ["level-1-server", "level-2-server"],
            "sections": [
                {
                    "section_id": "1",
                    "title": "Initial Setup",
                    "official_rule_count": None,
                    "catalog_rule_count": 1,
                }
            ],
            "rules": [
                {
                    "rule_uid": r1["rule_uid"],
                    "cis_id": "1.1.1.1",
                    "title": r1["title"],
                    "section_id": "1",
                    "subsection_id": "1.1.1",
                    "file_path": "rules/section_1/1_1_1_1.yaml",
                    "profiles": ["level-1-server", "level-2-server"],
                    "assessment_type": "Automated",
                    "verification_status": "REFERENCE_VERIFIED",
                    "implementation_status": "VALIDATED",
                    "sha256": r1_sha,
                }
            ],
            "generated_at": "2026-12-18T00:00:00Z",
        },
    )
    rep_inh = CatalogValidator(require_complete_manifest=True).validate_path(inh_dir)
    assert rep_inh.valid, rep_inh.errors

    # Release mode requires manifest.yaml/yml when absent
    (inh_dir / "manifest.yaml").unlink()
    rep_no_man = CatalogValidator(require_complete_manifest=True).validate_path(inh_dir)
    assert not rep_no_man.valid
    assert "MISSING_MANIFEST" in rep_no_man.error_codes
