"""Semantic and structural catalog validator covering all 15 Section 8 checks."""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from cis_catalog.loaders.catalog_loader import (
    CatalogLoader,
    LoadedBenchmark,
    LoadedCatalog,
    RawRuleRecord,
)
from cis_catalog.loaders.yaml_loader import PathTraversalError, resolve_safe_path
from cis_catalog.models.benchmark import BenchmarkMetadata
from cis_catalog.models.enums import (
    AssessmentType,
    ChangeRisk,
    ContentOrigin,
    DistributionPolicy,
    EvaluationOperator,
    ImplementationStatus,
    ReviewStatus,
    Severity,
    SeveritySource,
    TestStatus,
    VerificationStatus,
)
from cis_catalog.models.rule import SEMVER_REGEX, parse_rule_uid
from cis_catalog.validators.schema_validator import (
    SchemaValidator,
    ValidationIssue,
    ValidationReport,
)

_GROUP_KEYS = (
    "identification",
    "documentation",
    "classification",
    "applicability",
    "audit_specification",
    "remediation_metadata",
    "testing_metadata",
    "lifecycle_management",
)

_REQUIRED_RULE_FIELDS: tuple[str, ...] = (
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
    "description",
    "rationale",
    "security_objective",
    "impact",
    "source_location",
    "source_version",
    "source_license",
    "content_origin",
    "assessment_type",
    "severity",
    "severity_source",
    "severity_rationale",
    "control_family",
    "automation_supported",
    "verification_status",
    "implementation_status",
    "audit_method",
    "collector_type",
    "expected_state",
    "evaluation_operator",
    "privilege_requirements",
    "error_handling",
    "evaluation_logic",
    "remediation_summary",
    "recommended_state",
    "remediation_type",
    "remediation_impact",
    "change_risk",
    "created_at",
    "updated_at",
    "introduced_in",
    "maintainer",
)

_ENUM_FIELD_SPECS: dict[str, set[str]] = {
    "assessment_type": {e.value for e in AssessmentType},
    "severity": {e.value for e in Severity},
    "severity_source": {e.value for e in SeveritySource},
    "verification_status": {e.value for e in VerificationStatus},
    "implementation_status": {e.value for e in ImplementationStatus},
    "change_risk": {e.value for e in ChangeRisk},
    "test_status": {e.value for e in TestStatus},
    "review_status": {e.value for e in ReviewStatus},
    "license_restriction": {e.value for e in DistributionPolicy},
}

_SUPPORTED_OPERATORS = {e.value for e in EvaluationOperator}
_UNVERIFIED_STATUSES = {
    VerificationStatus.UNVERIFIED.value,
    VerificationStatus.SOURCE_CONFLICT.value,
    VerificationStatus.NEEDS_REVIEW.value,
}
_RESTRICTED_LICENSE_KEYWORDS = (
    "cis_proprietary",
    "cis_restricted",
    "non-distributable",
    "non_distributable",
    "no redistribution",
    "no_redistribution",
    "restricted_no_redistribute",
    "all rights reserved",
    "proprietary",
)


def _flatten_rule_dict(raw: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Flatten grouped rule dict and keep map of flat_field -> original_field_path."""
    flat: dict[str, Any] = {}
    field_paths: dict[str, str] = {}
    for key, value in raw.items():
        if key in _GROUP_KEYS and isinstance(value, dict):
            for sub_key, sub_val in value.items():
                flat[sub_key] = sub_val
                field_paths[sub_key] = f"{key}.{sub_key}"
        else:
            flat[key] = value
            field_paths[key] = key
    return flat, field_paths


def _is_non_empty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict, set, tuple)):
        return len(value) > 0
    return True


class CatalogValidator:
    """Validates single rules, benchmarks, and multi-benchmark catalogs (Section 8)."""

    def __init__(
        self,
        *,
        schemas_dir: str | Path | None = None,
        require_official_verification_for_approved: bool = True,
        require_complete_manifest: bool = False,
    ) -> None:
        self.schema_validator = SchemaValidator(schemas_dir)
        self.require_official_verification_for_approved = (
            require_official_verification_for_approved
        )
        self.require_complete_manifest = require_complete_manifest

    def _validate_single_rule_data(
        self,
        raw_data: dict[str, Any],
        *,
        file_path: str,
        metadata: BenchmarkMetadata | None = None,
        known_profiles: set[str] | None = None,
    ) -> tuple[dict[str, Any], dict[str, str], list[ValidationIssue]]:
        flat, field_paths = _flatten_rule_dict(raw_data)
        rule_uid = flat.get("rule_uid") if isinstance(flat.get("rule_uid"), str) else None
        issues: list[ValidationIssue] = []

        def fpath(name: str) -> str:
            return field_paths.get(name, name)

        # 0. Optional JSON Schema validation
        if self.schema_validator.has_schema("rule"):
            issues.extend(
                self.schema_validator.validate_data(
                    raw_data,
                    schema_kind="rule",
                    file_path=file_path,
                    rule_uid=rule_uid,
                )
            )

        # 6. Missing required metadata
        for req_field in _REQUIRED_RULE_FIELDS:
            if req_field not in flat or not _is_non_empty(flat.get(req_field)):
                issues.append(
                    ValidationIssue(
                        code="MISSING_REQUIRED_METADATA",
                        severity="error",
                        message=f"Missing or empty required metadata field {req_field!r}",
                        file_path=file_path,
                        field_path=fpath(req_field),
                        rule_uid=rule_uid,
                    )
                )

        # Check evaluation_logic PASS/FAIL clauses
        eval_logic = flat.get("evaluation_logic")
        if isinstance(eval_logic, dict):
            has_pass = any(
                k in eval_logic and _is_non_empty(eval_logic[k])
                for k in ("PASS", "pass", "pass_when", "pass_condition")
            )
            has_fail = any(
                k in eval_logic and _is_non_empty(eval_logic[k])
                for k in ("FAIL", "fail", "fail_when", "fail_condition")
            )
            if not has_pass:
                issues.append(
                    ValidationIssue(
                        code="MISSING_REQUIRED_METADATA",
                        severity="error",
                        message=(
                            "evaluation_logic must define a non-empty PASS / pass_when condition"
                        ),
                        file_path=file_path,
                        field_path=f"{fpath('evaluation_logic')}.PASS",
                        rule_uid=rule_uid,
                    )
                )
            if not has_fail:
                issues.append(
                    ValidationIssue(
                        code="MISSING_REQUIRED_METADATA",
                        severity="error",
                        message=(
                            "evaluation_logic must define a non-empty FAIL / fail_when condition"
                        ),
                        file_path=file_path,
                        field_path=f"{fpath('evaluation_logic')}.FAIL",
                        rule_uid=rule_uid,
                    )
                )
        elif eval_logic is not None:
            issues.append(
                ValidationIssue(
                    code="MISSING_REQUIRED_METADATA",
                    severity="error",
                    message="evaluation_logic must be a mapping defining PASS/FAIL conditions",
                    file_path=file_path,
                    field_path=fpath("evaluation_logic"),
                    rule_uid=rule_uid,
                )
            )

        # 5. Invalid enum values
        for enum_field, allowed in _ENUM_FIELD_SPECS.items():
            if enum_field in flat and flat[enum_field] is not None:
                val = flat[enum_field]
                if not isinstance(val, str) or val not in allowed:
                    issues.append(
                        ValidationIssue(
                            code="INVALID_ENUM",
                            severity="error",
                            message=(
                                f"Invalid value {val!r} for {enum_field}; "
                                f"allowed: {sorted(allowed)}"
                            ),
                            file_path=file_path,
                            field_path=fpath(enum_field),
                            rule_uid=rule_uid,
                        )
                    )

        # Validate content_origin enum + 15. Non-distributable license content
        content_origin_raw = flat.get("content_origin")
        origin_value: str | None = None
        origin_distributable: bool = True
        origin_policy: str | None = None
        if isinstance(content_origin_raw, str):
            origin_value = content_origin_raw
        elif isinstance(content_origin_raw, dict):
            origin_value = content_origin_raw.get("origin")
            if "distributable" in content_origin_raw:
                origin_distributable = bool(content_origin_raw["distributable"])
            origin_policy = content_origin_raw.get("distribution_policy")

        allowed_origins = {e.value for e in ContentOrigin}
        if origin_value is not None and origin_value not in allowed_origins:
            issues.append(
                ValidationIssue(
                    code="INVALID_ENUM",
                    severity="error",
                    message=(
                        f"Invalid content_origin {origin_value!r}; "
                        f"allowed: {sorted(allowed_origins)}"
                    ),
                    file_path=file_path,
                    field_path=fpath("content_origin"),
                    rule_uid=rule_uid,
                )
            )

        if origin_policy is not None:
            allowed_policies = {e.value for e in DistributionPolicy}
            if origin_policy not in allowed_policies:
                issues.append(
                    ValidationIssue(
                        code="INVALID_ENUM",
                        severity="error",
                        message=(
                            f"Invalid distribution_policy {origin_policy!r}; "
                            f"allowed: {sorted(allowed_policies)}"
                        ),
                        file_path=file_path,
                        field_path=f"{fpath('content_origin')}.distribution_policy",
                        rule_uid=rule_uid,
                    )
                )

        # 15. Non-distributable / restricted license content
        source_license = str(flat.get("source_license") or "")
        license_lower = source_license.lower()
        explicit_not_distributable = flat.get("distributable") is False or not origin_distributable
        restricted_policy = (
            flat.get("license_restriction")
            in {
                DistributionPolicy.RESTRICTED_NO_REDISTRIBUTE.value,
                DistributionPolicy.USER_SUPPLIED_ONLY.value,
            }
            or origin_policy
            in {
                DistributionPolicy.RESTRICTED_NO_REDISTRIBUTE.value,
                DistributionPolicy.USER_SUPPLIED_ONLY.value,
            }
        )
        restricted_verbatim = (
            origin_value == ContentOrigin.OFFICIAL_VERBATIM.value
            and any(kw in license_lower for kw in _RESTRICTED_LICENSE_KEYWORDS)
        )
        restricted_license_only = any(
            kw in license_lower
            for kw in (
                "non-distributable",
                "non_distributable",
                "no redistribution",
                "no_redistribution",
                "restricted_no_redistribute",
                "cis_restricted",
            )
        )
        if (
            explicit_not_distributable
            or restricted_policy
            or restricted_verbatim
            or restricted_license_only
        ):
            issues.append(
                ValidationIssue(
                    code="NON_DISTRIBUTABLE_CONTENT",
                    severity="error",
                    message=(
                        "Rule contains restricted or non-distributable licensed content "
                        f"(content_origin={origin_value!r}, source_license={source_license!r})"
                    ),
                    file_path=file_path,
                    field_path=(
                        fpath("source_license")
                        if restricted_license_only
                        else fpath("content_origin")
                    ),
                    rule_uid=rule_uid,
                )
            )

        # 7. Missing source references
        refs = flat.get("references")
        if not isinstance(refs, list) or len(refs) == 0:
            issues.append(
                ValidationIssue(
                    code="MISSING_SOURCE_REFERENCES",
                    severity="error",
                    message="Rule must declare at least one traceable entry in references",
                    file_path=file_path,
                    field_path=fpath("references"),
                    rule_uid=rule_uid,
                )
            )
        else:
            for idx, ref in enumerate(refs):
                if isinstance(ref, str):
                    if not ref.strip():
                        issues.append(
                            ValidationIssue(
                                code="MISSING_SOURCE_REFERENCES",
                                severity="error",
                                message="Empty string in references",
                                file_path=file_path,
                                field_path=f"{fpath('references')}[{idx}]",
                                rule_uid=rule_uid,
                            )
                        )
                elif isinstance(ref, dict):
                    has_name = _is_non_empty(ref.get("name")) or _is_non_empty(ref.get("title"))
                    has_locator = any(
                        _is_non_empty(ref.get(k))
                        for k in (
                            "url",
                            "section",
                            "section_ref",
                            "commit_sha",
                            "version",
                            "source_id",
                        )
                    )
                    if not has_name or not has_locator:
                        issues.append(
                            ValidationIssue(
                                code="MISSING_SOURCE_REFERENCES",
                                severity="error",
                                message=(
                                    "Source reference must include 'name'/'title' and a locator "
                                    "(url/section/section_ref/commit_sha/version/source_id)"
                                ),
                                file_path=file_path,
                                field_path=f"{fpath('references')}[{idx}]",
                                rule_uid=rule_uid,
                            )
                        )
                else:
                    issues.append(
                        ValidationIssue(
                            code="MISSING_SOURCE_REFERENCES",
                            severity="error",
                            message="Invalid reference entry type",
                            file_path=file_path,
                            field_path=f"{fpath('references')}[{idx}]",
                            rule_uid=rule_uid,
                        )
                    )

        # 12. Unsupported evaluation operator
        eval_op = flat.get("evaluation_operator")
        if eval_op is not None and (
            not isinstance(eval_op, str) or eval_op not in _SUPPORTED_OPERATORS
        ):
            issues.append(
                ValidationIssue(
                    code="UNSUPPORTED_EVALUATION_OPERATOR",
                    severity="error",
                    message=f"Unsupported evaluation_operator {eval_op!r}",
                    file_path=file_path,
                    field_path=fpath("evaluation_operator"),
                    rule_uid=rule_uid,
                )
            )
        issues.extend(
            self._check_nested_operators(
                flat.get("evaluation_conditions"),
                base_field_path=fpath("evaluation_conditions"),
                file_path=file_path,
                rule_uid=rule_uid,
            )
        )

        # 11. Missing test cases
        assessment_type = flat.get("assessment_type")
        automation_supported = flat.get("automation_supported")
        test_cases = flat.get("test_cases")
        pass_fixtures = flat.get("pass_fixtures")
        fail_fixtures = flat.get("fail_fixtures")
        impl_status = flat.get("implementation_status")

        is_automated = (
            assessment_type in {AssessmentType.AUTOMATED.value, AssessmentType.HYBRID.value}
            or automation_supported is True
        )
        if is_automated:
            if not isinstance(test_cases, list) or len(test_cases) == 0:
                issues.append(
                    ValidationIssue(
                        code="MISSING_TEST_CASES",
                        severity="error",
                        message="Automated/Hybrid rule must include at least one test_cases entry",
                        file_path=file_path,
                        field_path=fpath("test_cases"),
                        rule_uid=rule_uid,
                    )
                )
            if not isinstance(pass_fixtures, list) or len(pass_fixtures) == 0:
                issues.append(
                    ValidationIssue(
                        code="MISSING_TEST_CASES",
                        severity="error",
                        message="Automated/Hybrid rule must include pass_fixtures",
                        file_path=file_path,
                        field_path=fpath("pass_fixtures"),
                        rule_uid=rule_uid,
                    )
                )
            if not isinstance(fail_fixtures, list) or len(fail_fixtures) == 0:
                issues.append(
                    ValidationIssue(
                        code="MISSING_TEST_CASES",
                        severity="error",
                        message="Automated/Hybrid rule must include fail_fixtures",
                        file_path=file_path,
                        field_path=fpath("fail_fixtures"),
                        rule_uid=rule_uid,
                    )
                )
        elif assessment_type == AssessmentType.MANUAL.value:
            if not _is_non_empty(flat.get("manual_review_requirements")):
                issues.append(
                    ValidationIssue(
                        code="MISSING_REQUIRED_METADATA",
                        severity="error",
                        message="Manual rule must define manual_review_requirements",
                        file_path=file_path,
                        field_path=fpath("manual_review_requirements"),
                        rule_uid=rule_uid,
                    )
                )
            if impl_status in {
                ImplementationStatus.TESTED.value,
                ImplementationStatus.APPROVED.value,
            } and (not isinstance(test_cases, list) or len(test_cases) == 0):
                issues.append(
                    ValidationIssue(
                        code="MISSING_TEST_CASES",
                        severity="error",
                        message="Manual rule marked TESTED/APPROVED must document test_cases",
                        file_path=file_path,
                        field_path=fpath("test_cases"),
                        rule_uid=rule_uid,
                    )
                )

        # 14. Unverified or unreviewed rule marked APPROVED
        verif_status = flat.get("verification_status")
        review_status = flat.get("review_status")
        if impl_status == ImplementationStatus.APPROVED.value:
            if self.require_official_verification_for_approved:
                if verif_status != VerificationStatus.OFFICIALLY_VERIFIED.value:
                    issues.append(
                        ValidationIssue(
                            code="UNVERIFIED_APPROVED_RULE",
                            severity="error",
                            message=(
                                "Rule cannot have implementation_status='APPROVED' without "
                                "verification_status='OFFICIALLY_VERIFIED' "
                                f"(found {verif_status!r})"
                            ),
                            file_path=file_path,
                            field_path=fpath("implementation_status"),
                            rule_uid=rule_uid,
                        )
                    )
                if review_status not in {
                    ReviewStatus.APPROVED_UPPER.value,
                    ReviewStatus.APPROVED.value,
                }:
                    issues.append(
                        ValidationIssue(
                            code="UNVERIFIED_APPROVED_RULE",
                            severity="error",
                            message=(
                                "Rule cannot have implementation_status='APPROVED' without "
                                f"review_status='APPROVED' (found {review_status!r})"
                            ),
                            file_path=file_path,
                            field_path=fpath("review_status"),
                            rule_uid=rule_uid,
                        )
                    )
            elif verif_status in _UNVERIFIED_STATUSES:
                issues.append(
                    ValidationIssue(
                        code="UNVERIFIED_APPROVED_RULE",
                        severity="error",
                        message=(
                            f"Rule cannot have implementation_status='APPROVED' while "
                            f"verification_status={verif_status!r}"
                        ),
                        file_path=file_path,
                        field_path=fpath("implementation_status"),
                        rule_uid=rule_uid,
                    )
                )

        # 13. Inconsistent benchmark version & Rule UID cross-check
        bm_version = flat.get("benchmark_version")
        if isinstance(bm_version, str) and not SEMVER_REGEX.match(bm_version):
            issues.append(
                ValidationIssue(
                    code="INCONSISTENT_BENCHMARK_VERSION",
                    severity="error",
                    message=f"benchmark_version {bm_version!r} is not semantic version X.Y.Z",
                    file_path=file_path,
                    field_path=fpath("benchmark_version"),
                    rule_uid=rule_uid,
                )
            )

        if rule_uid:
            try:
                parsed_uid = parse_rule_uid(rule_uid)
                distro = str(flat.get("os_distribution") or "").strip().lower()
                os_ver = str(flat.get("os_version") or "").strip().lower()
                cis_id = str(flat.get("cis_id") or "").strip().lower()

                if distro and parsed_uid["distro"] != distro:
                    issues.append(
                        ValidationIssue(
                            code="INCONSISTENT_BENCHMARK_VERSION",
                            severity="error",
                            message=(
                                f"rule_uid distro {parsed_uid['distro']!r} does not match "
                                f"os_distribution {distro!r}"
                            ),
                            file_path=file_path,
                            field_path=fpath("rule_uid"),
                            rule_uid=rule_uid,
                        )
                    )
                if os_ver and parsed_uid["os_version"] not in {os_ver, os_ver.replace(".", "_")}:
                    issues.append(
                        ValidationIssue(
                            code="INCONSISTENT_BENCHMARK_VERSION",
                            severity="error",
                            message=(
                                f"rule_uid os_version {parsed_uid['os_version']!r} does not match "
                                f"os_version {os_ver!r}"
                            ),
                            file_path=file_path,
                            field_path=fpath("rule_uid"),
                            rule_uid=rule_uid,
                        )
                    )
                if isinstance(bm_version, str) and parsed_uid["benchmark_version"] != bm_version:
                    issues.append(
                        ValidationIssue(
                            code="INCONSISTENT_BENCHMARK_VERSION",
                            severity="error",
                            message=(
                                f"rule_uid version {parsed_uid['benchmark_version']!r} does not "
                                f"match benchmark_version {bm_version!r}"
                            ),
                            file_path=file_path,
                            field_path=fpath("benchmark_version"),
                            rule_uid=rule_uid,
                        )
                    )
                if cis_id and parsed_uid["cis_id"] != cis_id:
                    issues.append(
                        ValidationIssue(
                            code="INCONSISTENT_BENCHMARK_VERSION",
                            severity="error",
                            message=(
                                f"rule_uid CIS ID {parsed_uid['cis_id']!r} does not match "
                                f"cis_id {cis_id!r}"
                            ),
                            file_path=file_path,
                            field_path=fpath("cis_id"),
                            rule_uid=rule_uid,
                        )
                    )
            except ValueError as exc:
                issues.append(
                    ValidationIssue(
                        code="INCONSISTENT_BENCHMARK_VERSION",
                        severity="error",
                        message=str(exc),
                        file_path=file_path,
                        field_path=fpath("rule_uid"),
                        rule_uid=rule_uid,
                    )
                )

        if metadata is not None:
            checks = (
                ("benchmark_id", metadata.benchmark_id),
                ("benchmark_version", metadata.benchmark_version),
                ("os_distribution", metadata.os_distribution),
                ("os_version", metadata.os_version),
            )
            for key, expected_val in checks:
                actual_val = flat.get(key)
                if isinstance(actual_val, str) and actual_val != expected_val:
                    issues.append(
                        ValidationIssue(
                            code="INCONSISTENT_BENCHMARK_VERSION",
                            severity="error",
                            message=(
                                f"Rule {key}={actual_val!r} does not match benchmark metadata "
                                f"{key}={expected_val!r}"
                            ),
                            file_path=file_path,
                            field_path=fpath(key),
                            rule_uid=rule_uid,
                        )
                    )

        # 3. Invalid profile
        if known_profiles is not None and len(known_profiles) > 0:
            for prof_field in ("profiles", "supported_profiles"):
                prof_list = flat.get(prof_field)
                if isinstance(prof_list, list):
                    for idx, prof in enumerate(prof_list):
                        if prof not in known_profiles:
                            issues.append(
                                ValidationIssue(
                                    code="INVALID_PROFILE",
                                    severity="error",
                                    message=(
                                        f"Unknown profile {prof!r}; known profiles: "
                                        f"{sorted(known_profiles)}"
                                    ),
                                    file_path=file_path,
                                    field_path=f"{fpath(prof_field)}[{idx}]",
                                    rule_uid=rule_uid,
                                )
                            )

        # 4. Invalid section
        section_id = flat.get("section_id")
        subsection_id = flat.get("subsection_id")
        cis_id_val = flat.get("cis_id")
        if (
            isinstance(section_id, str)
            and isinstance(cis_id_val, str)
            and section_id.strip()
            and cis_id_val.strip()
            and cis_id_val.split(".")[0] != section_id
        ):
            issues.append(
                ValidationIssue(
                    code="INVALID_SECTION",
                    severity="error",
                    message=(
                        f"Rule section_id {section_id!r} conflicts with cis_id {cis_id_val!r}"
                    ),
                    file_path=file_path,
                    field_path=fpath("section_id"),
                    rule_uid=rule_uid,
                )
            )
        if metadata is not None and metadata.sections:
            valid_sections = {s.section_id: s for s in metadata.sections}
            if isinstance(section_id, str) and section_id not in valid_sections:
                issues.append(
                    ValidationIssue(
                        code="INVALID_SECTION",
                        severity="error",
                        message=(
                            f"Unknown section_id {section_id!r}; valid sections: "
                            f"{sorted(valid_sections.keys())}"
                        ),
                        file_path=file_path,
                        field_path=fpath("section_id"),
                        rule_uid=rule_uid,
                    )
                )
            elif isinstance(section_id, str) and section_id in valid_sections:
                sec_def = valid_sections[section_id]
                valid_subsections = sec_def.subsection_ids()
                if (
                    valid_subsections
                    and isinstance(subsection_id, str)
                    and subsection_id not in valid_subsections
                ):
                    issues.append(
                        ValidationIssue(
                            code="INVALID_SECTION",
                            severity="error",
                            message=(
                                f"Unknown subsection_id {subsection_id!r} "
                                f"for section {section_id!r}"
                            ),
                            file_path=file_path,
                            field_path=fpath("subsection_id"),
                            rule_uid=rule_uid,
                        )
                    )

        return flat, field_paths, issues

    def _check_nested_operators(
        self,
        node: Any,
        *,
        base_field_path: str,
        file_path: str,
        rule_uid: str | None,
    ) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        if isinstance(node, list):
            for idx, item in enumerate(node):
                issues.extend(
                    self._check_nested_operators(
                        item,
                        base_field_path=f"{base_field_path}[{idx}]",
                        file_path=file_path,
                        rule_uid=rule_uid,
                    )
                )
        elif isinstance(node, dict):
            for op_key in ("operator", "op", "evaluation_operator"):
                if op_key in node:
                    op_val = node[op_key]
                    if not isinstance(op_val, str) or op_val not in _SUPPORTED_OPERATORS:
                        issues.append(
                            ValidationIssue(
                                code="UNSUPPORTED_EVALUATION_OPERATOR",
                                severity="error",
                                message=f"Unsupported evaluation operator {op_val!r}",
                                file_path=file_path,
                                field_path=f"{base_field_path}.{op_key}",
                                rule_uid=rule_uid,
                            )
                        )
            for key, value in node.items():
                if isinstance(value, (dict, list)):
                    issues.extend(
                        self._check_nested_operators(
                            value,
                            base_field_path=f"{base_field_path}.{key}",
                            file_path=file_path,
                            rule_uid=rule_uid,
                        )
                    )
        return issues

    def validate_rule_dict(
        self,
        raw_data: dict[str, Any],
        *,
        file_path: str = "",
        metadata: BenchmarkMetadata | None = None,
        known_profiles: set[str] | None = None,
    ) -> ValidationReport:
        """Validate a single rule dictionary."""
        report = ValidationReport(checked_files=1, checked_rules=1)
        _, _, issues = self._validate_single_rule_data(
            raw_data,
            file_path=file_path,
            metadata=metadata,
            known_profiles=known_profiles,
        )
        report.extend(issues)
        return report

    def validate_benchmark(
        self,
        benchmark: LoadedBenchmark,
        *,
        global_rule_uids: dict[str, str] | None = None,
    ) -> ValidationReport:
        """Validate a loaded benchmark including cross-rule constraints."""
        report = ValidationReport()

        # Include loader/parser errors (duplicate YAML keys, unsafe tags, path traversal)
        for err in benchmark.load_errors:
            report.checked_files += 1
            report.add_issue(
                ValidationIssue(
                    code="YAML_LOAD_ERROR",
                    severity="error",
                    message=f"{err.error_type}: {err.message}",
                    file_path=err.file_path,
                    field_path="<yaml>",
                )
            )

        # Schema-validate metadata and manifest if JSON schemas are present
        if benchmark.metadata_raw is not None and benchmark.metadata_path is not None:
            report.checked_files += 1
            if self.schema_validator.has_schema("benchmark"):
                report.extend(
                    self.schema_validator.validate_data(
                        benchmark.metadata_raw,
                        schema_kind="benchmark",
                        file_path=str(benchmark.metadata_path),
                    )
                )
        elif self.require_complete_manifest:
            report.add_issue(
                ValidationIssue(
                    code="MISSING_REQUIRED_METADATA",
                    severity="error",
                    message="Release acceptance requires metadata.yaml (or metadata.yml)",
                    file_path=str(benchmark.root_dir / "metadata.yaml"),
                    field_path="<metadata>",
                )
            )

        if benchmark.manifest_raw is not None and benchmark.manifest_path is not None:
            report.checked_files += 1
            if self.schema_validator.has_schema("benchmark"):
                report.extend(
                    self.schema_validator.validate_data(
                        benchmark.manifest_raw,
                        schema_kind="benchmark",
                        file_path=str(benchmark.manifest_path),
                    )
                )
            if (
                self.require_complete_manifest
                and benchmark.manifest is not None
                and benchmark.manifest.manifest_status != "COMPLETE"
            ):
                report.add_issue(
                    ValidationIssue(
                        code="MANIFEST_DRIFT",
                        severity="error",
                        message=(
                            "Release acceptance requires manifest_status='COMPLETE' "
                            f"(found {benchmark.manifest.manifest_status!r})"
                        ),
                        file_path=str(benchmark.manifest_path),
                        field_path="manifest_status",
                    )
                )
            if (
                benchmark.metadata is not None
                and benchmark.manifest is not None
                and (
                    benchmark.manifest.benchmark_id != benchmark.metadata.benchmark_id
                    or benchmark.manifest.benchmark_version != benchmark.metadata.benchmark_version
                    or benchmark.manifest.os_distribution != benchmark.metadata.os_distribution
                    or benchmark.manifest.os_version != benchmark.metadata.os_version
                )
            ):
                report.add_issue(
                    ValidationIssue(
                        code="INCONSISTENT_BENCHMARK_VERSION",
                        severity="error",
                        message=(
                            "Manifest benchmark_id/version/os does not match metadata.yaml"
                        ),
                        file_path=str(benchmark.manifest_path),
                        field_path="benchmark_version",
                    )
                )
            report.extend(self._validate_manifest_consistency(benchmark))
        elif self.require_complete_manifest:
            report.add_issue(
                ValidationIssue(
                    code="MISSING_MANIFEST",
                    severity="error",
                    message=(
                        "Release acceptance requires manifest.yaml (or manifest.yml) "
                        "in benchmark directory"
                    ),
                    file_path=str(benchmark.root_dir / "manifest.yaml"),
                    field_path="<manifest>",
                )
            )

        # Gather known profiles from metadata, manifest, and profile files
        known_profiles: set[str] = set()
        if benchmark.metadata is not None:
            known_profiles.update(benchmark.metadata.profiles)
        if benchmark.manifest is not None:
            known_profiles.update(benchmark.manifest.profiles)
        for prof_rec in benchmark.profile_records:
            report.checked_files += 1
            if self.schema_validator.has_schema("profile"):
                report.extend(
                    self.schema_validator.validate_data(
                        prof_rec.raw_data,
                        schema_kind="profile",
                        file_path=str(prof_rec.file_path),
                    )
                )
            if prof_rec.profile is not None:
                known_profiles.add(prof_rec.profile.profile_id)
                known_profiles.add(prof_rec.profile.name)

        # Validate profile definitions' internal references
        profile_ids = {
            p.profile.profile_id for p in benchmark.profile_records if p.profile is not None
        }
        profile_names = {p.profile.name for p in benchmark.profile_records if p.profile is not None}
        all_profile_tokens = profile_ids | profile_names | known_profiles

        # Validate every rule individually and index for cross-rule checks
        local_uid_map: dict[str, str] = {}
        cis_map: dict[tuple[str, str, str], str] = {}
        flat_records: list[tuple[RawRuleRecord, dict[str, Any], dict[str, str]]] = []

        for rec in benchmark.rule_records:
            report.checked_files += 1
            report.checked_rules += 1
            file_str = str(rec.file_path)
            flat, field_paths, issues = self._validate_single_rule_data(
                rec.raw_data,
                file_path=file_str,
                metadata=benchmark.metadata,
                known_profiles=known_profiles if known_profiles else None,
            )
            report.extend(issues)
            flat_records.append((rec, flat, field_paths))

            uid = flat.get("rule_uid")
            cis_id = flat.get("cis_id")
            bm_id = flat.get("benchmark_id") or (
                benchmark.metadata.benchmark_id if benchmark.metadata else str(benchmark.root_dir)
            )
            bm_ver = flat.get("benchmark_version") or (
                benchmark.metadata.benchmark_version if benchmark.metadata else ""
            )

            # 1. Duplicate Rule UID
            if isinstance(uid, str) and uid:
                if uid in local_uid_map:
                    report.add_issue(
                        ValidationIssue(
                            code="DUPLICATE_RULE_UID",
                            severity="error",
                            message=(
                                f"Duplicate rule_uid {uid!r} (first seen in {local_uid_map[uid]})"
                            ),
                            file_path=file_str,
                            field_path=field_paths.get("rule_uid", "rule_uid"),
                            rule_uid=uid,
                            details={"first_file": local_uid_map[uid]},
                        )
                    )
                elif global_rule_uids is not None and uid in global_rule_uids:
                    report.add_issue(
                        ValidationIssue(
                            code="DUPLICATE_RULE_UID",
                            severity="error",
                            message=(
                                f"Duplicate rule_uid {uid!r} across catalog "
                                f"(first seen in {global_rule_uids[uid]})"
                            ),
                            file_path=file_str,
                            field_path=field_paths.get("rule_uid", "rule_uid"),
                            rule_uid=uid,
                            details={"first_file": global_rule_uids[uid]},
                        )
                    )
                else:
                    local_uid_map[uid] = file_str
                    if global_rule_uids is not None:
                        global_rule_uids[uid] = file_str

            # 2. Duplicate CIS ID within same benchmark
            if isinstance(cis_id, str) and cis_id:
                cis_key = (str(bm_id), str(bm_ver), cis_id)
                if cis_key in cis_map:
                    report.add_issue(
                        ValidationIssue(
                            code="DUPLICATE_CIS_ID",
                            severity="error",
                            message=(
                                f"Duplicate cis_id {cis_id!r} in benchmark {bm_id} {bm_ver} "
                                f"(first seen in {cis_map[cis_key]})"
                            ),
                            file_path=file_str,
                            field_path=field_paths.get("cis_id", "cis_id"),
                            rule_uid=uid if isinstance(uid, str) else None,
                            details={"first_file": cis_map[cis_key]},
                        )
                    )
                else:
                    cis_map[cis_key] = file_str

        # Validate profile definitions (inherits_from & included/excluded rule references)
        for prof_rec in benchmark.profile_records:
            if prof_rec.profile is None:
                continue
            prof = prof_rec.profile
            for idx, parent in enumerate(prof.inherits_from):
                if parent not in all_profile_tokens:
                    report.add_issue(
                        ValidationIssue(
                            code="INVALID_PROFILE",
                            severity="error",
                            message=(
                                f"Profile {prof.profile_id!r} inherits from unknown profile "
                                f"{parent!r}"
                            ),
                            file_path=str(prof_rec.file_path),
                            field_path=f"inherits_from[{idx}]",
                        )
                    )
            for field_name in ("included_rules", "excluded_rules"):
                for idx, target_uid in enumerate(getattr(prof, field_name)):
                    if target_uid not in local_uid_map:
                        report.add_issue(
                            ValidationIssue(
                                code="INVALID_PROFILE",
                                severity="error",
                                message=(
                                f"Profile {prof.profile_id!r} references unknown rule "
                                f"{target_uid!r}"
                            ),
                                file_path=str(prof_rec.file_path),
                                field_path=f"{field_name}[{idx}]",
                            )
                        )

        # 8. Invalid dependencies & conflicts + 9. Circular dependencies
        dep_graph: dict[str, list[str]] = {}
        uid_to_file: dict[str, str] = dict(local_uid_map)
        uid_to_field_paths: dict[str, dict[str, str]] = {}
        alt_groups: dict[str, list[tuple[str, str]]] = defaultdict(list)

        for rec, flat, field_paths in flat_records:
            uid = flat.get("rule_uid")
            if not isinstance(uid, str) or not uid:
                continue
            uid_to_field_paths[uid] = field_paths
            file_str = str(rec.file_path)

            deps = flat.get("dependencies") or []
            valid_deps: list[str] = []
            if isinstance(deps, list):
                for idx, dep in enumerate(deps):
                    if dep == uid:
                        report.add_issue(
                            ValidationIssue(
                                code="INVALID_DEPENDENCY",
                                severity="error",
                                message=f"Rule {uid!r} cannot depend on itself",
                                file_path=file_str,
                                field_path=(
                                    f"{field_paths.get('dependencies', 'dependencies')}[{idx}]"
                                ),
                                rule_uid=uid,
                            )
                        )
                    elif dep not in local_uid_map:
                        report.add_issue(
                            ValidationIssue(
                                code="INVALID_DEPENDENCY",
                                severity="error",
                                message=f"Rule {uid!r} depends on unknown rule {dep!r}",
                                file_path=file_str,
                                field_path=(
                                    f"{field_paths.get('dependencies', 'dependencies')}[{idx}]"
                                ),
                                rule_uid=uid,
                            )
                        )
                    else:
                        valid_deps.append(dep)
            dep_graph[uid] = valid_deps

            conflicts = flat.get("conflicts") or []
            if isinstance(conflicts, list):
                for idx, conflict_uid in enumerate(conflicts):
                    if conflict_uid == uid:
                        report.add_issue(
                            ValidationIssue(
                                code="INVALID_DEPENDENCY",
                                severity="error",
                                message=f"Rule {uid!r} cannot conflict with itself",
                                file_path=file_str,
                                field_path=f"{field_paths.get('conflicts', 'conflicts')}[{idx}]",
                                rule_uid=uid,
                            )
                        )
                    elif conflict_uid not in local_uid_map:
                        report.add_issue(
                            ValidationIssue(
                                code="INVALID_DEPENDENCY",
                                severity="error",
                                message=(
                                f"Rule {uid!r} conflicts with unknown rule {conflict_uid!r}"
                            ),
                                file_path=file_str,
                                field_path=f"{field_paths.get('conflicts', 'conflicts')}[{idx}]",
                                rule_uid=uid,
                            )
                        )

            alt_group = flat.get("alternative_group")
            if isinstance(alt_group, str) and alt_group.strip():
                alt_groups[alt_group].append((uid, file_str))

        # 9. Detect circular dependencies via DFS
        report.extend(
            self._detect_dependency_cycles(dep_graph, uid_to_file, uid_to_field_paths)
        )

        # 10. Invalid alternative groups
        declared_alt_groups = (
            benchmark.metadata.alternative_group_ids() if benchmark.metadata else set()
        )
        rule_alt_lookup = {
            uid: group_id
            for group_id, members in alt_groups.items()
            for uid, _ in members
        }
        for group_id, members in alt_groups.items():
            if declared_alt_groups and group_id not in declared_alt_groups:
                for uid, file_str in members:
                    report.add_issue(
                        ValidationIssue(
                            code="INVALID_ALTERNATIVE_GROUP",
                            severity="error",
                            message=(
                                f"alternative_group {group_id!r} is not declared "
                                "in benchmark metadata"
                            ),
                            file_path=file_str,
                            field_path=uid_to_field_paths[uid].get(
                                "alternative_group", "alternative_group"
                            ),
                            rule_uid=uid,
                        )
                    )
            if len(members) < 2:
                uid, file_str = members[0]
                report.add_issue(
                    ValidationIssue(
                        code="INVALID_ALTERNATIVE_GROUP",
                        severity="error",
                        message=(
                            f"alternative_group {group_id!r} must contain at least 2 member rules; "
                            f"found only {uid!r}"
                        ),
                        file_path=file_str,
                        field_path=uid_to_field_paths[uid].get(
                            "alternative_group", "alternative_group"
                        ),
                        rule_uid=uid,
                    )
                )
            for uid, file_str in members:
                for dep_uid in dep_graph.get(uid, []):
                    if rule_alt_lookup.get(dep_uid) == group_id:
                        report.add_issue(
                            ValidationIssue(
                                code="INVALID_ALTERNATIVE_GROUP",
                                severity="error",
                                message=(
                                    f"Rule {uid!r} depends on {dep_uid!r} within the same "
                                    f"alternative_group {group_id!r}"
                                ),
                                file_path=file_str,
                                field_path=uid_to_field_paths[uid].get(
                                    "dependencies", "dependencies"
                                ),
                                rule_uid=uid,
                            )
                        )

        return report

    def _validate_manifest_consistency(
        self, benchmark: LoadedBenchmark
    ) -> list[ValidationIssue]:
        """Verify manifest status, rule counts, section counts, two-way parity, and SHA-256."""
        issues: list[ValidationIssue] = []
        manifest = benchmark.manifest
        manifest_raw = benchmark.manifest_raw
        manifest_path = benchmark.manifest_path
        if manifest is None or manifest_raw is None or manifest_path is None:
            return issues

        is_structured = (
            isinstance(manifest_raw, dict)
            and (
                "rules" in manifest_raw
                or manifest.manifest_status is not None
                or manifest.catalog_total_rules is not None
            )
        )
        if not is_structured:
            return issues

        manifest_file_str = str(manifest_path)
        allowed_statuses = {"COMPLETE", "PARTIAL", "DRAFT", "UNVERIFIED"}
        if (
            manifest.manifest_status is not None
            and manifest.manifest_status not in allowed_statuses
        ):
            issues.append(
                ValidationIssue(
                    code="INVALID_ENUM",
                    severity="error",
                    message=(
                        f"Invalid manifest_status {manifest.manifest_status!r}; "
                        f"allowed: {sorted(allowed_statuses)}"
                    ),
                    file_path=manifest_file_str,
                    field_path="manifest_status",
                )
            )

        is_complete = manifest.manifest_status == "COMPLETE"
        disk_count = len(benchmark.rule_records)
        manifest_count = len(manifest.rules)

        if (
            manifest.catalog_total_rules is not None
            and manifest.catalog_total_rules != manifest_count
        ):
            issues.append(
                ValidationIssue(
                    code="MANIFEST_DRIFT",
                    severity="error",
                    message=(
                        f"Manifest declares catalog_total_rules={manifest.catalog_total_rules}, "
                        f"but manifest.rules contains {manifest_count} entries"
                    ),
                    file_path=manifest_file_str,
                    field_path="catalog_total_rules",
                )
            )
        if (
            is_complete
            and manifest.catalog_total_rules is not None
            and manifest.catalog_total_rules != disk_count
        ):
            issues.append(
                ValidationIssue(
                    code="MANIFEST_DRIFT",
                    severity="error",
                    message=(
                        f"Manifest declares catalog_total_rules={manifest.catalog_total_rules}, "
                        f"but actual rule files on disk={disk_count}"
                    ),
                    file_path=manifest_file_str,
                    field_path="catalog_total_rules",
                )
            )

        disk_by_path: dict[Path, RawRuleRecord] = {
            rec.file_path.resolve(strict=False): rec for rec in benchmark.rule_records
        }
        seen_uids: dict[str, int] = {}
        seen_cis: dict[str, int] = {}
        seen_paths: dict[Path, int] = {}
        manifest_resolved_paths: set[Path] = set()

        for idx, m_entry in enumerate(manifest.rules):
            if m_entry.rule_uid in seen_uids:
                issues.append(
                    ValidationIssue(
                        code="MANIFEST_DRIFT",
                        severity="error",
                        message=(
                            f"Duplicate rule_uid {m_entry.rule_uid!r} in manifest.rules "
                            f"(first at index {seen_uids[m_entry.rule_uid]})"
                        ),
                        file_path=manifest_file_str,
                        field_path=f"rules[{idx}].rule_uid",
                        rule_uid=m_entry.rule_uid,
                    )
                )
            else:
                seen_uids[m_entry.rule_uid] = idx

            if m_entry.cis_id in seen_cis:
                issues.append(
                    ValidationIssue(
                        code="MANIFEST_DRIFT",
                        severity="error",
                        message=(
                            f"Duplicate cis_id {m_entry.cis_id!r} in manifest.rules "
                            f"(first at index {seen_cis[m_entry.cis_id]})"
                        ),
                        file_path=manifest_file_str,
                        field_path=f"rules[{idx}].cis_id",
                        rule_uid=m_entry.rule_uid,
                    )
                )
            else:
                seen_cis[m_entry.cis_id] = idx

            try:
                resolved_path = resolve_safe_path(benchmark.root_dir, m_entry.file_path)
            except PathTraversalError as exc:
                issues.append(
                    ValidationIssue(
                        code="YAML_LOAD_ERROR",
                        severity="error",
                        message=f"Unsafe manifest rule file_path {m_entry.file_path!r}: {exc}",
                        file_path=manifest_file_str,
                        field_path=f"rules[{idx}].file_path",
                        rule_uid=m_entry.rule_uid,
                    )
                )
                continue

            if resolved_path in seen_paths:
                issues.append(
                    ValidationIssue(
                        code="MANIFEST_DRIFT",
                        severity="error",
                        message=(
                            f"Duplicate file_path {m_entry.file_path!r} in manifest.rules "
                            f"(first at index {seen_paths[resolved_path]})"
                        ),
                        file_path=manifest_file_str,
                        field_path=f"rules[{idx}].file_path",
                        rule_uid=m_entry.rule_uid,
                    )
                )
            else:
                seen_paths[resolved_path] = idx

            manifest_resolved_paths.add(resolved_path)

            if not resolved_path.is_file():
                issues.append(
                    ValidationIssue(
                        code="MANIFEST_DRIFT",
                        severity="error",
                        message=(
                            f"Manifest rule {m_entry.rule_uid!r} points to missing file "
                            f"{m_entry.file_path!r}"
                        ),
                        file_path=m_entry.file_path,
                        field_path=f"rules[{idx}].file_path",
                        rule_uid=m_entry.rule_uid,
                    )
                )
                continue

            if m_entry.sha256 is not None:
                actual_sha = hashlib.sha256(resolved_path.read_bytes()).hexdigest()
                if actual_sha != m_entry.sha256:
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_CHECKSUM_MISMATCH",
                            severity="error",
                            message=(
                                f"SHA-256 checksum mismatch for {m_entry.file_path} "
                                f"(rule_uid={m_entry.rule_uid}): "
                                f"manifest={m_entry.sha256}, actual={actual_sha}"
                            ),
                            file_path=m_entry.file_path,
                            field_path=f"rules[{idx}].sha256",
                            rule_uid=m_entry.rule_uid,
                        )
                    )
            elif is_complete or self.require_complete_manifest:
                issues.append(
                    ValidationIssue(
                        code="MANIFEST_MISSING_CHECKSUM",
                        severity="error",
                        message=(
                            f"Missing required sha256 checksum for {m_entry.file_path} "
                            f"(rule_uid={m_entry.rule_uid}) in COMPLETE manifest"
                        ),
                        file_path=m_entry.file_path,
                        field_path=f"rules[{idx}].sha256",
                        rule_uid=m_entry.rule_uid,
                    )
                )

            disk_rec = disk_by_path.get(resolved_path)
            if disk_rec is not None and disk_rec.rule is not None:
                rule = disk_rec.rule
                parity_checks: list[tuple[str, Any, Any]] = [
                    ("rule_uid", m_entry.rule_uid, rule.rule_uid),
                    ("cis_id", m_entry.cis_id, rule.cis_id),
                    ("section_id", m_entry.section_id, rule.section_id),
                ]
                if m_entry.subsection_id is not None:
                    parity_checks.append(
                        ("subsection_id", m_entry.subsection_id, rule.subsection_id)
                    )
                if m_entry.title is not None:
                    parity_checks.append(("title", m_entry.title, rule.title))
                if m_entry.profiles:
                    parity_checks.append(
                        ("profiles", sorted(m_entry.profiles), sorted(rule.profiles))
                    )
                if m_entry.assessment_type is not None:
                    parity_checks.append(
                        ("assessment_type", m_entry.assessment_type, rule.assessment_type)
                    )
                if m_entry.verification_status is not None:
                    parity_checks.append(
                        (
                            "verification_status",
                            m_entry.verification_status,
                            rule.verification_status,
                        )
                    )
                if m_entry.implementation_status is not None:
                    parity_checks.append(
                        (
                            "implementation_status",
                            m_entry.implementation_status,
                            rule.implementation_status,
                        )
                    )
                for field_name, m_val, r_val in parity_checks:
                    if m_val != r_val:
                        issues.append(
                            ValidationIssue(
                                code="MANIFEST_DRIFT",
                                severity="error",
                                message=(
                                    f"Manifest {field_name}={m_val!r} does not match rule "
                                    f"{field_name}={r_val!r} for {m_entry.file_path}"
                                ),
                                file_path=m_entry.file_path,
                                field_path=f"rules[{idx}].{field_name}",
                                rule_uid=rule.rule_uid,
                            )
                        )

        manifest_sec_counts = Counter(m.section_id for m in manifest.rules)
        disk_sec_counts = Counter(
            r.rule.section_id for r in benchmark.rule_records if r.rule is not None
        )
        manifest_sec_ids: set[str] = set()
        seen_manifest_secs: dict[str, int] = {}
        for s_idx, sec_item in enumerate(manifest.sections):
            sec_id_val: str | None = None
            if isinstance(sec_item, dict) and "section_id" in sec_item:
                sec_id_val = str(sec_item["section_id"])
            elif isinstance(sec_item, str) and sec_item.strip():
                sec_id_val = sec_item.strip()

            if sec_id_val is not None:
                if sec_id_val in seen_manifest_secs:
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_DRIFT",
                            severity="error",
                            message=(
                                f"Duplicate section_id {sec_id_val!r} in manifest.sections "
                                f"(first at index {seen_manifest_secs[sec_id_val]})"
                            ),
                            file_path=manifest_file_str,
                            field_path=f"sections[{s_idx}].section_id",
                        )
                    )
                else:
                    seen_manifest_secs[sec_id_val] = s_idx
                    manifest_sec_ids.add(sec_id_val)

            if (
                isinstance(sec_item, dict)
                and "section_id" in sec_item
                and "catalog_rule_count" in sec_item
            ):
                sec_id = str(sec_item["section_id"])
                declared_sec_count = sec_item["catalog_rule_count"]
                actual_manifest_sec = manifest_sec_counts.get(sec_id, 0)
                if declared_sec_count != actual_manifest_sec:
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_DRIFT",
                            severity="error",
                            message=(
                                f"Manifest section {sec_id!r} declares "
                                f"catalog_rule_count={declared_sec_count}, "
                                f"but manifest.rules has {actual_manifest_sec}"
                            ),
                            file_path=manifest_file_str,
                            field_path=f"sections[{s_idx}].catalog_rule_count",
                        )
                    )
                if is_complete and declared_sec_count != disk_sec_counts.get(sec_id, 0):
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_DRIFT",
                            severity="error",
                            message=(
                                f"Manifest section {sec_id!r} declares "
                                f"catalog_rule_count={declared_sec_count}, "
                                f"but actual disk rules={disk_sec_counts.get(sec_id, 0)}"
                            ),
                            file_path=manifest_file_str,
                            field_path=f"sections[{s_idx}].catalog_rule_count",
                        )
                    )

        # Two-way section ID parity (manifest.sections vs manifest.rules / metadata / disk)
        for sec in sorted(set(manifest_sec_counts.keys()) - manifest_sec_ids):
            issues.append(
                ValidationIssue(
                    code="MANIFEST_DRIFT",
                    severity="error",
                    message=(
                        f"Section {sec!r} is referenced in manifest.rules "
                        "but missing from manifest.sections"
                    ),
                    file_path=manifest_file_str,
                    field_path="sections",
                )
            )
        if is_complete or self.require_complete_manifest:
            meta_sec_ids = (
                benchmark.metadata.section_ids() if benchmark.metadata is not None else set()
            )
            if benchmark.metadata is not None:
                sec_counts = Counter(s.section_id for s in benchmark.metadata.sections)
                dup_meta_secs = [sid for sid, cnt in sec_counts.items() if cnt > 1]
                for dup_sid in sorted(dup_meta_secs):
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_DRIFT",
                            severity="error",
                            message=f"Duplicate section_id {dup_sid!r} in metadata.yaml",
                            file_path=str(benchmark.metadata_path or ""),
                            field_path="sections",
                        )
                    )
            for sec in sorted(meta_sec_ids - manifest_sec_ids):
                issues.append(
                    ValidationIssue(
                        code="MANIFEST_DRIFT",
                        severity="error",
                        message=(
                            f"Section {sec!r} declared in metadata.yaml is missing from "
                            "manifest.sections"
                        ),
                        file_path=manifest_file_str,
                        field_path="sections",
                    )
                )
            for sec in sorted(set(disk_sec_counts.keys()) - manifest_sec_ids):
                issues.append(
                    ValidationIssue(
                        code="MANIFEST_DRIFT",
                        severity="error",
                        message=(
                            f"Section {sec!r} has rules on disk but is missing from "
                            "manifest.sections"
                        ),
                        file_path=manifest_file_str,
                        field_path="sections",
                    )
                )
            if meta_sec_ids:
                for sec in sorted(manifest_sec_ids - meta_sec_ids):
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_DRIFT",
                            severity="error",
                            message=(
                                f"Section {sec!r} in manifest.sections is absent from "
                                "metadata.yaml"
                            ),
                            file_path=manifest_file_str,
                            field_path="sections",
                        )
                    )

        # Two-way profile parity (manifest.profiles vs metadata.profiles & profile files)
        if is_complete or self.require_complete_manifest or "profiles" in manifest_raw:
            dup_man_profs = sorted(
                pid for pid, cnt in Counter(manifest.profiles).items() if cnt > 1
            )
            for dup_pid in dup_man_profs:
                issues.append(
                    ValidationIssue(
                        code="MANIFEST_DRIFT",
                        severity="error",
                        message=f"Duplicate profile {dup_pid!r} in manifest.profiles",
                        file_path=manifest_file_str,
                        field_path="profiles",
                    )
                )
            manifest_prof_set = set(manifest.profiles)
            meta_prof_set = (
                set(benchmark.metadata.profiles) if benchmark.metadata is not None else set()
            )
            file_prof_counts = Counter(
                p.profile.profile_id
                for p in benchmark.profile_records
                if p.profile is not None
            )
            for dup_fpid in sorted(pid for pid, cnt in file_prof_counts.items() if cnt > 1):
                issues.append(
                    ValidationIssue(
                        code="INVALID_PROFILE",
                        severity="error",
                        message=f"Duplicate profile_id {dup_fpid!r} across profiles/*.yaml",
                        file_path=manifest_file_str,
                        field_path="profiles",
                    )
                )
            file_prof_set = set(file_prof_counts.keys())

            if meta_prof_set:
                for pid in sorted(meta_prof_set - manifest_prof_set):
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_DRIFT",
                            severity="error",
                            message=(
                                f"Profile {pid!r} in metadata.yaml is missing from "
                                "manifest.profiles"
                            ),
                            file_path=manifest_file_str,
                            field_path="profiles",
                        )
                    )
                for pid in sorted(manifest_prof_set - meta_prof_set):
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_DRIFT",
                            severity="error",
                            message=(
                                f"Profile {pid!r} in manifest.profiles is absent from "
                                "metadata.yaml"
                            ),
                            file_path=manifest_file_str,
                            field_path="profiles",
                        )
                    )
            if file_prof_set:
                for pid in sorted(file_prof_set - manifest_prof_set):
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_DRIFT",
                            severity="error",
                            message=(
                                f"Profile {pid!r} in profiles/ is missing from "
                                "manifest.profiles"
                            ),
                            file_path=manifest_file_str,
                            field_path="profiles",
                        )
                    )
                for pid in sorted(manifest_prof_set - file_prof_set):
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_DRIFT",
                            severity="error",
                            message=(
                                f"Profile {pid!r} in manifest.profiles has no matching "
                                "definition file in profiles/"
                            ),
                            file_path=manifest_file_str,
                            field_path="profiles",
                        )
                    )

        if is_complete:
            for rec in benchmark.rule_records:
                resolved_disk = rec.file_path.resolve(strict=False)
                if resolved_disk not in manifest_resolved_paths:
                    rel_or_abs = str(rec.file_path)
                    issues.append(
                        ValidationIssue(
                            code="MANIFEST_DRIFT",
                            severity="error",
                            message=(
                                f"Rule file {rel_or_abs!r} exists on disk but is missing "
                                "from COMPLETE manifest.rules"
                            ),
                            file_path=rel_or_abs,
                            field_path="rules",
                            rule_uid=rec.rule.rule_uid if rec.rule else None,
                        )
                    )

        return issues

    def _detect_dependency_cycles(
        self,
        dep_graph: dict[str, list[str]],
        uid_to_file: dict[str, str],
        uid_to_field_paths: dict[str, dict[str, str]],
    ) -> list[ValidationIssue]:
        UNVISITED, VISITING, VISITED = 0, 1, 2
        state: dict[str, int] = {uid: UNVISITED for uid in dep_graph}
        stack: list[str] = []
        reported_cycles: set[tuple[str, ...]] = set()
        issues: list[ValidationIssue] = []

        def dfs(node: str) -> None:
            state[node] = VISITING
            stack.append(node)
            for neighbor in dep_graph.get(node, []):
                if state.get(neighbor, UNVISITED) == VISITING:
                    idx = stack.index(neighbor)
                    cycle = [*stack[idx:], neighbor]
                    canonical = tuple(sorted(set(cycle[:-1])))
                    if canonical not in reported_cycles:
                        reported_cycles.add(canonical)
                        issues.append(
                            ValidationIssue(
                                code="CIRCULAR_DEPENDENCY",
                                severity="error",
                                message=f"Circular dependency detected: {' -> '.join(cycle)}",
                                file_path=uid_to_file.get(node, ""),
                                field_path=uid_to_field_paths.get(node, {}).get(
                                    "dependencies", "dependencies"
                                ),
                                rule_uid=node,
                                details={"cycle": cycle},
                            )
                        )
                elif state.get(neighbor, UNVISITED) == UNVISITED:
                    dfs(neighbor)
            stack.pop()
            state[node] = VISITED

        for uid in sorted(dep_graph):
            if state[uid] == UNVISITED:
                dfs(uid)
        return issues

    def validate_catalog(self, catalog: LoadedCatalog) -> ValidationReport:
        """Validate an entire multi-benchmark catalog."""
        report = ValidationReport()
        for err in catalog.load_errors:
            report.checked_files += 1
            report.add_issue(
                ValidationIssue(
                    code="YAML_LOAD_ERROR",
                    severity="error",
                    message=f"{err.error_type}: {err.message}",
                    file_path=err.file_path,
                    field_path="<yaml>",
                )
            )

        global_rule_uids: dict[str, str] = {}
        for bm in catalog.benchmarks:
            bm_report = self.validate_benchmark(bm, global_rule_uids=global_rule_uids)
            report.merge(bm_report)
        return report

    def validate_path(self, path: str | Path) -> ValidationReport:
        """Convenience helper to load and validate a benchmark dir or catalog root."""
        target = Path(path).resolve(strict=False)
        loader = CatalogLoader()
        if (target / "rules").is_dir() or (target / "metadata.yaml").is_file():
            bm = loader.load_benchmark_dir(target, strict=False)
            return self.validate_benchmark(bm)
        catalog = loader.load_catalog(target, strict=False)
        return self.validate_catalog(catalog)
