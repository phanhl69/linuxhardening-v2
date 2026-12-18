"""Full catalog verification tests for CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0."""

from __future__ import annotations

import hashlib
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml
from click.testing import CliRunner
from tests.conftest import REPO_ROOT, SCHEMAS_DIR

from cis_catalog.cli import cli
from cis_catalog.loaders import CatalogLoader
from cis_catalog.models import AssessmentType, ImplementationStatus, VerificationStatus
from cis_catalog.registry import BenchmarkRegistry, ProfileResolver
from cis_catalog.validators import CatalogValidator, SchemaValidator

pytestmark = [pytest.mark.regression, pytest.mark.schema]

UBUNTU_24_04_DIR = REPO_ROOT / "benchmarks" / "ubuntu" / "24.04" / "2.0.0"

EXPECTED_SECTION_COUNTS: dict[str, int] = {
    "1": 82,
    "2": 45,
    "3": 35,
    "4": 5,
    "5": 74,
    "6": 69,
    "7": 23,
}

EXPECTED_PROFILE_COUNTS: dict[str, int] = {
    "level1-server": 259,
    "level2-server": 333,
    "level1-workstation": 249,
    "level2-workstation": 331,
}


@pytest.fixture(scope="module")
def loaded_ubuntu_24_04():
    return CatalogLoader().load_benchmark_dir(UBUNTU_24_04_DIR, strict=True)


def test_ubuntu_24_04_loads_and_validates_cleanly(loaded_ubuntu_24_04) -> None:
    bm = loaded_ubuntu_24_04
    assert bm.load_errors == []
    assert len(bm.rule_records) == 333
    assert sum(1 for r in bm.rule_records if r.parse_error is not None) == 0
    assert len(bm.rules) == 333
    assert len(bm.profiles) == 4

    report = CatalogValidator(schemas_dir=SCHEMAS_DIR).validate_benchmark(bm)
    assert report.valid is True, f"Validation errors: {report.errors[:5]}"
    assert report.errors == []
    assert report.warnings == []
    assert report.checked_rules == 333


def test_ubuntu_24_04_exact_section_assessment_and_verification_counts(
    loaded_ubuntu_24_04,
) -> None:
    rules = loaded_ubuntu_24_04.rules

    section_counts = dict(sorted(Counter(r.section_id for r in rules).items()))
    assert section_counts == EXPECTED_SECTION_COUNTS
    assert sum(section_counts.values()) == 333

    assessment_counts = Counter(r.assessment_type for r in rules)
    assert assessment_counts[AssessmentType.AUTOMATED] == 318
    assert assessment_counts[AssessmentType.MANUAL] == 15
    assert assessment_counts[AssessmentType.HYBRID] == 0

    verification_counts = Counter(r.verification_status for r in rules)
    assert verification_counts[VerificationStatus.REFERENCE_VERIFIED] == 286
    assert verification_counts[VerificationStatus.SOURCE_CONFLICT] == 47
    assert verification_counts[VerificationStatus.OFFICIALLY_VERIFIED] == 0
    assert verification_counts[VerificationStatus.UNVERIFIED] == 0

    implementation_counts = Counter(r.implementation_status for r in rules)
    assert implementation_counts[ImplementationStatus.APPROVED] == 0


def test_ubuntu_24_04_manifest_parity_and_sha256_checksums(loaded_ubuntu_24_04) -> None:
    bm = loaded_ubuntu_24_04
    manifest = bm.manifest
    assert manifest is not None
    assert manifest.catalog_total_rules == 333
    assert manifest.official_total_rules is None
    assert len(manifest.rules) == 333

    disk_files = sorted(
        p.relative_to(UBUNTU_24_04_DIR).as_posix()
        for p in (UBUNTU_24_04_DIR / "rules").rglob("*.yaml")
    )
    manifest_files = sorted(entry.file_path for entry in manifest.rules)
    assert disk_files == manifest_files

    rules_by_uid = {r.rule_uid: r for r in bm.rules}
    for entry in manifest.rules:
        rule_path = UBUNTU_24_04_DIR / entry.file_path
        assert rule_path.is_file(), f"Missing rule file: {entry.file_path}"

        actual_sha256 = hashlib.sha256(rule_path.read_bytes()).hexdigest()
        assert entry.sha256 == actual_sha256, f"SHA-256 mismatch for {entry.file_path}"

        rule = rules_by_uid[entry.rule_uid]
        assert entry.cis_id == rule.cis_id
        assert entry.section_id == rule.section_id
        assert entry.assessment_type == rule.assessment_type
        assert entry.verification_status == rule.verification_status
        assert entry.implementation_status == rule.implementation_status
        assert sorted(entry.profiles) == sorted(rule.profiles)


def test_ubuntu_24_04_profile_resolver_exact_counts(loaded_ubuntu_24_04) -> None:
    registry = BenchmarkRegistry()
    entry = registry.register_benchmark(loaded_ubuntu_24_04)
    resolver = ProfileResolver()

    resolved_sets: dict[str, set[str]] = {}
    for profile_id, expected_count in EXPECTED_PROFILE_COUNTS.items():
        resolved = resolver.resolve(entry, profile_id)
        assert len(resolved.rule_uids) == expected_count
        assert len(resolved.rules) == expected_count
        assert resolved.warnings == []
        resolved_sets[profile_id] = set(resolved.rule_uids)

    assert resolved_sets["level1-server"].issubset(resolved_sets["level2-server"])
    assert resolved_sets["level1-workstation"].issubset(resolved_sets["level2-workstation"])


def _build_evidence_payload(
    *,
    rule: Any,
    scenario_suffix: str,
    assessment_result: str,
    reason: str,
    observations: dict[str, Any],
    collection_errors: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": "1.0.0",
        "evidence_id": f"ev_{rule.cis_id.replace('.', '_')}_{scenario_suffix}",
        "rule_uid": rule.rule_uid,
        "cis_id": rule.cis_id,
        "benchmark_id": rule.benchmark_id,
        "benchmark_version": rule.benchmark_version,
        "simulated": True,
        "scenario_name": f"CIS {rule.cis_id} {assessment_result} simulation",
        "collector_type": rule.collector_type,
        "collected_at": "2026-12-17T18:30:00Z",
        "target_context": {
            "os_family": "linux",
            "os_distribution": "ubuntu",
            "os_version": "24.04",
            "profile": rule.profiles[0],
            "privilege_level": "read_only_root",
        },
        "observations": observations,
        "expected_assessment": {
            "assessment_result": assessment_result,
            "reason": reason,
        },
    }
    if collection_errors is not None:
        payload["collection_errors"] = collection_errors
    return payload


def test_simulated_evidence_fixtures_across_all_seven_sections(loaded_ubuntu_24_04) -> None:
    schema_validator = SchemaValidator(SCHEMAS_DIR)
    assert schema_validator.has_schema("evidence")

    # Sample one rule from each of the 7 sections
    sampled_by_section: dict[str, Any] = {}
    for rule in loaded_ubuntu_24_04.rules:
        if rule.section_id not in sampled_by_section:
            sampled_by_section[rule.section_id] = rule
    assert set(sampled_by_section.keys()) == {"1", "2", "3", "4", "5", "6", "7"}

    for sec_id, rule in sorted(sampled_by_section.items()):
        pass_case = next(
            (
                tc
                for tc in rule.test_cases
                if tc.get("expected_result") in {"PASS", "MANUAL_REVIEW"}
            ),
            rule.test_cases[0],
        )
        fail_case = next(
            (tc for tc in rule.test_cases if tc.get("expected_result") == "FAIL"),
            rule.test_cases[-1],
        )

        scenarios = [
            (
                "pass",
                pass_case.get("expected_result", "PASS"),
                pass_case.get("description", f"Section {sec_id} compliant simulated evidence"),
                pass_case.get("evidence") or {"compliant": True},
                None,
            ),
            (
                "fail",
                fail_case.get("expected_result", "FAIL"),
                fail_case.get("description", f"Section {sec_id} non-compliant simulated evidence"),
                fail_case.get("evidence") or {"compliant": False},
                None,
            ),
            (
                "not_applicable",
                "NOT_APPLICABLE",
                f"Section {sec_id} target context not applicable",
                {"system_is_container": True},
                None,
            ),
            (
                "error",
                "ERROR",
                f"Section {sec_id} collector failed closed on missing evidence",
                {},
                [
                    {
                        "error_code": "MISSING_EVIDENCE",
                        "message": "Simulated unreadable configuration target",
                        "recoverable": False,
                    }
                ],
            ),
            (
                "unknown",
                "UNKNOWN",
                f"Section {sec_id} inconclusive evidence yields UNKNOWN",
                {},
                [
                    {
                        "error_code": "PERMISSION_DENIED",
                        "message": "Simulated insufficient read privileges",
                        "recoverable": True,
                    }
                ],
            ),
        ]

        for suffix, result, reason, obs, errs in scenarios:
            payload = _build_evidence_payload(
                rule=rule,
                scenario_suffix=suffix,
                assessment_result=result,
                reason=reason,
                observations=obs,
                collection_errors=errs,
            )
            issues = schema_validator.validate_data(
                payload,
                schema_kind="evidence",
                file_path=f"simulated/{rule.cis_id}_{suffix}.json",
                rule_uid=rule.rule_uid,
            )
            assert issues == [], (
                f"Evidence schema failure for {rule.cis_id} ({suffix}): {issues}"
            )

    # Negative check: invalid assessment_result & missing required fields fail evidence schema
    invalid_payload = {
        "schema_version": "1.0.0",
        "evidence_id": "invalid_ev",
        "rule_uid": "not-a-valid-uid",
        "simulated": True,
        "collector_type": "kernel_module",
        "collected_at": "2026-12-17T18:30:00Z",
        "observations": {},
        "expected_assessment": {"assessment_result": "SKIPPED", "reason": "invalid"},
    }
    bad_issues = schema_validator.validate_data(invalid_payload, schema_kind="evidence")
    assert len(bad_issues) >= 2


def test_ubuntu_24_04_source_conflicts_trace_both_repos(loaded_ubuntu_24_04) -> None:
    conflicts = [
        r
        for r in loaded_ubuntu_24_04.rules
        if r.verification_status == VerificationStatus.SOURCE_CONFLICT
    ]
    assert len(conflicts) == 47
    for rule in conflicts:
        notes_blob = " ".join(
            ref.get("notes", "") if isinstance(ref, dict) else str(ref)
            for ref in rule.references
        )
        assert "UBUNTU24-CIS" in notes_blob, f"Missing UBUNTU24-CIS note in {rule.cis_id}"
        assert "UBUNTU24-CIS-Audit" in notes_blob, (
            f"Missing UBUNTU24-CIS-Audit note in {rule.cis_id}"
        )
        assert "NIST" in notes_blob, f"Missing NIST conflict detail in {rule.cis_id}"

    # Verify reported conflict IDs match docs/SOURCE_CONFLICTS.md
    doc_text = (REPO_ROOT / "docs" / "SOURCE_CONFLICTS.md").read_text(encoding="utf-8")
    for rule in conflicts:
        assert f"`{rule.cis_id}`" in doc_text, (
            f"Conflict rule {rule.cis_id} missing from docs/SOURCE_CONFLICTS.md"
        )


def test_ubuntu_24_04_manifest_mutations_caught_without_modifying_files(tmp_path: Path) -> None:
    validator = CatalogValidator(schemas_dir=SCHEMAS_DIR)

    def _copy_catalog(name: str) -> Path:
        dst = tmp_path / name / "ubuntu" / "24.04" / "2.0.0"
        shutil.copytree(UBUNTU_24_04_DIR, dst)
        return dst

    # 1. Corrupt first SHA-256 to 64 'a's -> checksum error naming path and UID, file unchanged
    dst_sha = _copy_catalog("bad_sha")
    m_sha_path = dst_sha / "manifest.yaml"
    m_sha = yaml.safe_load(m_sha_path.read_text(encoding="utf-8"))
    first_entry = m_sha["rules"][0]
    first_file = first_entry["file_path"]
    first_uid = first_entry["rule_uid"]
    first_entry["sha256"] = "a" * 64
    m_sha_path.write_text(yaml.safe_dump(m_sha, sort_keys=False), encoding="utf-8")
    before_bytes = m_sha_path.read_bytes()

    rep_sha = validator.validate_path(dst_sha)
    assert not rep_sha.valid
    assert "MANIFEST_CHECKSUM_MISMATCH" in rep_sha.error_codes
    sha_err = next(e for e in rep_sha.errors if e.code == "MANIFEST_CHECKSUM_MISMATCH")
    assert first_file in sha_err.file_path or first_file in sha_err.message
    assert sha_err.rule_uid == first_uid
    assert m_sha_path.read_bytes() == before_bytes

    # 2. Change catalog_total_rules from 333 to 332 -> count error naming 332 and 333
    dst_cnt = _copy_catalog("bad_count")
    m_cnt_path = dst_cnt / "manifest.yaml"
    m_cnt = yaml.safe_load(m_cnt_path.read_text(encoding="utf-8"))
    m_cnt["catalog_total_rules"] = 332
    m_cnt_path.write_text(yaml.safe_dump(m_cnt, sort_keys=False), encoding="utf-8")

    rep_cnt = validator.validate_path(dst_cnt)
    assert not rep_cnt.valid
    assert "MANIFEST_DRIFT" in rep_cnt.error_codes
    cnt_msgs = " ".join(e.message for e in rep_cnt.errors if e.code == "MANIFEST_DRIFT")
    assert "332" in cnt_msgs and "333" in cnt_msgs

    # 3. Change manifest_status to BAD_STATUS -> schema error naming manifest_status
    dst_stat = _copy_catalog("bad_status")
    m_stat_path = dst_stat / "manifest.yaml"
    m_stat = yaml.safe_load(m_stat_path.read_text(encoding="utf-8"))
    m_stat["manifest_status"] = "BAD_STATUS"
    m_stat_path.write_text(yaml.safe_dump(m_stat, sort_keys=False), encoding="utf-8")

    rep_stat = validator.validate_path(dst_stat)
    assert not rep_stat.valid
    assert any(
        "manifest_status" in e.field_path or "manifest_status" in e.message
        for e in rep_stat.errors
    )


def test_ubuntu_24_04_release_missing_data_mutations_rejected(tmp_path: Path) -> None:
    release_validator = CatalogValidator(
        schemas_dir=SCHEMAS_DIR,
        require_official_verification_for_approved=True,
        require_complete_manifest=True,
    )
    runner = CliRunner()

    # Original catalog passes release validation via API and CLI
    assert release_validator.validate_path(UBUNTU_24_04_DIR).valid is True
    res_orig = runner.invoke(
        cli,
        [
            "validate",
            "--path",
            str(UBUNTU_24_04_DIR),
            "--schemas-dir",
            str(SCHEMAS_DIR),
            "--release",
            "--strict-official",
        ],
    )
    assert res_orig.exit_code == 0, res_orig.output

    def _copy_fresh(name: str) -> Path:
        dst = tmp_path / name / "ubuntu" / "24.04" / "2.0.0"
        shutil.copytree(UBUNTU_24_04_DIR, dst)
        return dst

    # 1. Remove manifest.yaml completely -> rejected in release mode
    dst_nom = _copy_fresh("no_manifest")
    (dst_nom / "manifest.yaml").unlink()
    rep_nom = release_validator.validate_path(dst_nom)
    assert not rep_nom.valid
    assert "MISSING_MANIFEST" in rep_nom.error_codes
    res_nom = runner.invoke(
        cli,
        [
            "validate",
            "--path",
            str(dst_nom),
            "--schemas-dir",
            str(SCHEMAS_DIR),
            "--release",
            "--strict-official",
        ],
    )
    assert res_nom.exit_code == 1

    # Also verify manifest.yml is supported if manifest.yaml is renamed to manifest.yml
    dst_yml = _copy_fresh("manifest_yml")
    (dst_yml / "manifest.yaml").rename(dst_yml / "manifest.yml")
    assert release_validator.validate_path(dst_yml).valid is True

    # 2. Remove sha256 from first manifest entry -> missing checksum with UID and path
    dst_nosha = _copy_fresh("no_sha256")
    m_nosha_path = dst_nosha / "manifest.yaml"
    m_nosha = yaml.safe_load(m_nosha_path.read_text(encoding="utf-8"))
    removed_file = m_nosha["rules"][0]["file_path"]
    removed_uid = m_nosha["rules"][0]["rule_uid"]
    m_nosha["rules"][0].pop("sha256", None)
    m_nosha_path.write_text(yaml.safe_dump(m_nosha, sort_keys=False), encoding="utf-8")

    rep_nosha = release_validator.validate_path(dst_nosha)
    assert not rep_nosha.valid
    assert "MANIFEST_MISSING_CHECKSUM" in rep_nosha.error_codes
    chk_err = next(e for e in rep_nosha.errors if e.code == "MANIFEST_MISSING_CHECKSUM")
    assert removed_file in chk_err.file_path
    assert chk_err.rule_uid == removed_uid
    res_nosha = runner.invoke(
        cli,
        [
            "validate",
            "--path",
            str(dst_nosha),
            "--schemas-dir",
            str(SCHEMAS_DIR),
            "--release",
        ],
    )
    assert res_nosha.exit_code == 1

    # 3. Remove Section 7 from manifest.sections (keeping 23 rules) -> Section 7 missing
    dst_nosec = _copy_fresh("no_sec7")
    m_nosec_path = dst_nosec / "manifest.yaml"
    m_nosec = yaml.safe_load(m_nosec_path.read_text(encoding="utf-8"))
    m_nosec["sections"] = [s for s in m_nosec["sections"] if str(s["section_id"]) != "7"]
    m_nosec_path.write_text(yaml.safe_dump(m_nosec, sort_keys=False), encoding="utf-8")

    rep_nosec = release_validator.validate_path(dst_nosec)
    assert not rep_nosec.valid
    assert "MANIFEST_DRIFT" in rep_nosec.error_codes
    assert any(
        "Section '7'" in e.message and "manifest.sections" in e.message
        for e in rep_nosec.errors
    )

    # 4. Remove level2-workstation from manifest.profiles -> missing profile reported
    dst_noprof = _copy_fresh("no_prof")
    m_noprof_path = dst_noprof / "manifest.yaml"
    m_noprof = yaml.safe_load(m_noprof_path.read_text(encoding="utf-8"))
    m_noprof["profiles"] = [p for p in m_noprof["profiles"] if p != "level2-workstation"]
    m_noprof_path.write_text(yaml.safe_dump(m_noprof, sort_keys=False), encoding="utf-8")

    rep_noprof = release_validator.validate_path(dst_noprof)
    assert not rep_noprof.valid
    assert "MANIFEST_DRIFT" in rep_noprof.error_codes
    assert any(
        "level2-workstation" in e.message and "manifest.profiles" in e.message
        for e in rep_noprof.errors
    )
