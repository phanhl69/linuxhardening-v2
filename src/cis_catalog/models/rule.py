"""Master Rule Data Model covering Sections 6.1-6.9 and Rule UID utilities."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator, model_validator

from cis_catalog.models.enums import (
    AssessmentType,
    ChangeRisk,
    ContentOrigin,
    DistributionPolicy,
    EvaluationOperator,
    ImplementationStatus,
    RemediationType,
    ReviewStatus,
    Severity,
    SeveritySource,
    TestStatus,
    VerificationStatus,
)

RULE_UID_REGEX = re.compile(
    r"^cis\.(?P<distro>[a-z0-9_-]+)\.(?P<os_version>[a-z0-9._-]+)"
    r"\.v(?P<major>\d+)_(?P<minor>\d+)_(?P<patch>\d+)"
    r"\.(?P<cis_id_underscored>[a-z0-9]+(?:_[a-z0-9]+)*)$"
)

SEMVER_REGEX = re.compile(r"^(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)$")

_GROUP_KEYS = frozenset(
    {
        "identification",
        "documentation",
        "classification",
        "applicability",
        "audit_specification",
        "remediation_metadata",
        "testing_metadata",
        "lifecycle_management",
    }
)


def build_rule_uid(
    os_distribution: str,
    os_version: str,
    benchmark_version: str,
    cis_id: str,
    *,
    normalize_os_dots: bool = False,
) -> str:
    """Construct a canonical Rule UID matching the shared catalog contract.

    Format: ``cis.<distro>.<os_version>.v<major>_<minor>_<patch>.<cis_id_underscored>``
    """
    distro_norm = os_distribution.strip().lower().replace(" ", "-")
    os_ver_norm = os_version.strip().lower().replace(" ", "_")
    if normalize_os_dots:
        os_ver_norm = os_ver_norm.replace(".", "_")

    ver_clean = benchmark_version.strip().lstrip("vV")
    ver_match = SEMVER_REGEX.match(ver_clean)
    if not ver_match:
        raise ValueError(
            f"benchmark_version must be semantic version X.Y.Z, got {benchmark_version!r}"
        )
    ver_part = f"v{ver_match.group('major')}_{ver_match.group('minor')}_{ver_match.group('patch')}"
    cis_part = cis_id.strip().lower().replace(".", "_")
    uid = f"cis.{distro_norm}.{os_ver_norm}.{ver_part}.{cis_part}"
    if not RULE_UID_REGEX.match(uid):
        raise ValueError(f"Constructed rule_uid {uid!r} does not match canonical pattern")
    return uid


def parse_rule_uid(rule_uid: str) -> dict[str, str]:
    """Parse a canonical Rule UID into its constituent fields."""
    match = RULE_UID_REGEX.match(rule_uid)
    if not match:
        raise ValueError(
            f"Invalid rule_uid {rule_uid!r}: expected "
            "'cis.<distro>.<os_version>.v<major>_<minor>_<patch>.<cis_id_underscored>'"
        )
    groups = match.groupdict()
    groups["benchmark_version"] = f"{groups['major']}.{groups['minor']}.{groups['patch']}"
    groups["cis_id"] = groups["cis_id_underscored"].replace("_", ".")
    return groups


class SourceReference(BaseModel):
    """Traceable reference supporting a rule definition (Section 4.3, 6.2)."""

    model_config = ConfigDict(extra="allow")

    name: str | None = Field(default=None)
    title: str | None = Field(default=None)
    source_id: str | None = Field(default=None)
    source_type: str = Field(default="reference")
    type: str | None = Field(default=None)
    url: str | None = Field(default=None)
    version: str | None = Field(default=None)
    commit_sha: str | None = Field(default=None)
    section: str | None = Field(default=None)
    section_ref: str | None = Field(default=None)
    license: str | None = Field(default=None)
    notes: str | None = Field(default=None)

    @model_validator(mode="after")
    def _ensure_label(self) -> SourceReference:
        if not (self.name and self.name.strip()) and not (self.title and self.title.strip()):
            raise ValueError("SourceReference must define non-empty 'name' or 'title'")
        return self


class ContentOriginInfo(BaseModel):
    """Tracks provenance of rule text to enforce CIS copyright boundaries."""

    model_config = ConfigDict(extra="allow")

    origin: ContentOrigin
    distributable: bool = Field(default=True)
    distribution_policy: DistributionPolicy = Field(default=DistributionPolicy.DISTRIBUTABLE)
    notes: str | None = Field(default=None)


class EvaluationLogic(BaseModel):
    """Explicit state conditions and configuration-layer semantics (Section 6.6)."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    pass_condition: str | dict[str, Any] | list[str] = Field(..., alias="PASS")
    fail_condition: str | dict[str, Any] | list[str] = Field(..., alias="FAIL")
    not_applicable_condition: str | dict[str, Any] | list[str] | None = Field(
        default=None, alias="NOT_APPLICABLE"
    )
    manual_review_condition: str | dict[str, Any] | list[str] | None = Field(
        default=None, alias="MANUAL_REVIEW"
    )
    error_condition: str | dict[str, Any] | list[str] = Field(
        default="Evidence collection failed or collector returned an error",
        alias="ERROR",
    )
    unknown_condition: str | dict[str, Any] | list[str] = Field(
        default="Required evidence missing or inconclusive; never default to PASS",
        alias="UNKNOWN",
    )
    state_layers: dict[str, Any] | None = Field(default=None)
    effective_state: str | dict[str, Any] | None = Field(default=None)
    declared_config: str | dict[str, Any] | None = Field(default=None)
    persistent_config: str | dict[str, Any] | None = Field(default=None)
    os_default: str | dict[str, Any] | None = Field(default=None)
    override_files: list[str] = Field(default_factory=list)
    environment_conditions: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _normalize_condition_keys(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        alias_map = {
            "pass": "PASS",
            "pass_when": "PASS",
            "pass_condition": "PASS",
            "fail": "FAIL",
            "fail_when": "FAIL",
            "fail_condition": "FAIL",
            "not_applicable": "NOT_APPLICABLE",
            "not_applicable_when": "NOT_APPLICABLE",
            "not_applicable_condition": "NOT_APPLICABLE",
            "manual_review": "MANUAL_REVIEW",
            "manual_review_when": "MANUAL_REVIEW",
            "manual_review_condition": "MANUAL_REVIEW",
            "error": "ERROR",
            "error_when": "ERROR",
            "error_condition": "ERROR",
            "unknown": "UNKNOWN",
            "unknown_when": "UNKNOWN",
            "unknown_condition": "UNKNOWN",
        }
        for src, dst in alias_map.items():
            if src in normalized and dst not in normalized:
                normalized[dst] = normalized.pop(src)
        return normalized


class ChangeHistoryEntry(BaseModel):
    """Single lifecycle modification entry (Section 6.9)."""

    model_config = ConfigDict(extra="allow")

    date: date | datetime | str
    version: str = Field(default="")
    author: str = Field(..., min_length=1)
    change_type: str | None = Field(default=None)
    summary: str = Field(..., min_length=1)


class Rule(BaseModel):
    """Master Rule Data Model covering Sections 6.1 through 6.9."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    _source_file: str | None = PrivateAttr(default=None)

    # 6.1 Identification
    schema_version: str = Field(..., min_length=1)
    rule_uid: str = Field(..., min_length=1)
    cis_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    benchmark_id: str = Field(..., min_length=1)
    benchmark_version: str = Field(..., min_length=1)
    os_family: str = Field(..., min_length=1)
    os_distribution: str = Field(..., min_length=1)
    os_version: str = Field(..., min_length=1)
    section_id: str = Field(..., min_length=1)
    subsection_id: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    profiles: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)

    # 6.2 Documentation
    description: str = Field(..., min_length=1)
    rationale: str = Field(..., min_length=1)
    security_objective: str = Field(..., min_length=1)
    impact: str = Field(default="")
    references: list[SourceReference | str] = Field(default_factory=list)
    source_location: str = Field(..., min_length=1)
    source_version: str = Field(..., min_length=1)
    source_checksum: str | None = Field(default=None)
    source_license: str = Field(..., min_length=1)
    last_verified_at: datetime | date | str | None = Field(default=None)
    content_origin: ContentOrigin | ContentOriginInfo
    distributable: bool = Field(default=True)
    license_restriction: DistributionPolicy = Field(default=DistributionPolicy.DISTRIBUTABLE)

    # 6.3 Classification
    assessment_type: AssessmentType
    severity: Severity
    severity_source: SeveritySource
    severity_rationale: str = Field(..., min_length=1)
    control_family: str = Field(..., min_length=1)
    automation_supported: bool
    verification_status: VerificationStatus
    implementation_status: ImplementationStatus

    # 6.4 Applicability
    supported_operating_systems: list[str] = Field(default_factory=list)
    supported_os_versions: list[str] = Field(default_factory=list)
    supported_profiles: list[str] = Field(default_factory=list)
    required_packages: list[str] = Field(default_factory=list)
    required_services: list[str] = Field(default_factory=list)
    required_capabilities: list[str] = Field(default_factory=list)
    applicability_conditions: list[dict[str, Any] | str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    alternative_group: str | None = Field(default=None)
    not_applicable_conditions: list[dict[str, Any] | str] = Field(default_factory=list)

    # 6.5 Audit Specification
    audit_method: str = Field(..., min_length=1)
    collector_type: str = Field(..., min_length=1)
    required_evidence: list[dict[str, Any] | str] = Field(default_factory=list)
    evidence_schema: str | dict[str, Any] | None = Field(default=None)
    expected_state: dict[str, Any] | list[Any] | str | bool | int | float
    evaluation_operator: EvaluationOperator
    evaluation_conditions: list[dict[str, Any]] | dict[str, Any] = Field(default_factory=list)
    configuration_precedence: list[str] = Field(default_factory=list)
    privilege_requirements: str | dict[str, Any]
    timeout: int | float = Field(default=30, gt=0)
    error_handling: dict[str, Any] | str
    manual_review_requirements: dict[str, Any] | list[str] | str | None = Field(default=None)

    # 6.6 Evaluation Logic
    evaluation_logic: EvaluationLogic

    # 6.7 Remediation Metadata
    remediation_summary: str = Field(..., min_length=1)
    recommended_state: dict[str, Any] | str
    remediation_type: RemediationType | str
    remediation_impact: str = Field(default="")
    change_risk: ChangeRisk
    approval_required: bool = Field(default=True)
    backup_required: bool = Field(default=True)
    restart_required: bool = Field(default=False)
    reboot_required: bool = Field(default=False)
    rollback_supported: bool = Field(default=True)
    rollback_notes: str = Field(default="")
    post_remediation_validation: str | list[str] | dict[str, Any] = Field(default="")

    # 6.8 Testing Metadata
    test_cases: list[dict[str, Any] | str] = Field(default_factory=list)
    pass_fixtures: list[dict[str, Any] | str] = Field(default_factory=list)
    fail_fixtures: list[dict[str, Any] | str] = Field(default_factory=list)
    not_applicable_fixtures: list[dict[str, Any] | str] = Field(default_factory=list)
    error_fixtures: list[dict[str, Any] | str] = Field(default_factory=list)
    edge_cases: list[dict[str, Any] | str] = Field(default_factory=list)
    regression_cases: list[dict[str, Any] | str] = Field(default_factory=list)
    test_status: TestStatus = Field(default=TestStatus.NOT_TESTED)
    last_tested_at: datetime | date | str | None = Field(default=None)

    # 6.9 Lifecycle Management
    created_at: datetime | date | str
    updated_at: datetime | date | str
    introduced_in: str = Field(..., min_length=1)
    modified_in: list[str] | str | None = Field(default=None)
    deprecated_in: str | None = Field(default=None)
    supersedes: list[str] = Field(default_factory=list)
    superseded_by: str | list[str] | None = Field(default=None)
    maintainer: str = Field(..., min_length=1)
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING_UPPER)
    change_history: list[ChangeHistoryEntry | dict[str, Any]] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _flatten_grouped_sections(cls, data: Any) -> Any:
        """Accept either flat fields or Section 6.1-6.9 grouped sub-objects."""
        if not isinstance(data, dict):
            return data
        if not any(k in data for k in _GROUP_KEYS):
            return data
        flattened: dict[str, Any] = {}
        for key, value in data.items():
            if key in _GROUP_KEYS and isinstance(value, dict):
                flattened.update(value)
            else:
                flattened[key] = value
        return flattened

    @field_validator("rule_uid")
    @classmethod
    def _validate_rule_uid_format(cls, value: str) -> str:
        parse_rule_uid(value)
        return value

    @field_validator("benchmark_version")
    @classmethod
    def _validate_benchmark_version_format(cls, value: str) -> str:
        if not SEMVER_REGEX.match(value):
            raise ValueError(f"benchmark_version must be semantic version X.Y.Z, got {value!r}")
        return value

    @property
    def source_file(self) -> str | None:
        """Return the file path this rule was loaded from, if known."""
        return self._source_file

    def set_source_file(self, path: str | None) -> None:
        """Attach source file provenance after construction."""
        self._source_file = path
