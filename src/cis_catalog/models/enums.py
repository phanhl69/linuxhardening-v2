"""Core enumerations for the CIS Benchmark Master Rule Catalog.

Defines the three independent status models (Section 7) and classification,
provenance, licensing, evaluation, and lifecycle enumerations (Section 6).
"""

from __future__ import annotations

from enum import StrEnum


class AssessmentResult(StrEnum):
    """System compliance assessment outcomes (Section 7.1)."""

    PASS = "PASS"  # noqa: S105
    FAIL = "FAIL"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    MANUAL_REVIEW = "MANUAL_REVIEW"
    ERROR = "ERROR"
    UNKNOWN = "UNKNOWN"


class VerificationStatus(StrEnum):
    """Rule content source verification status (Section 7.2)."""

    UNVERIFIED = "UNVERIFIED"
    REFERENCE_VERIFIED = "REFERENCE_VERIFIED"
    OFFICIALLY_VERIFIED = "OFFICIALLY_VERIFIED"
    SOURCE_CONFLICT = "SOURCE_CONFLICT"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class ImplementationStatus(StrEnum):
    """Catalog authoring and readiness lifecycle status (Section 7.3)."""

    DRAFT = "DRAFT"
    DEFINED = "DEFINED"
    VALIDATED = "VALIDATED"
    TESTED = "TESTED"
    APPROVED = "APPROVED"
    DEPRECATED = "DEPRECATED"


class Severity(StrEnum):
    """Rule severity levels (Section 6.3)."""

    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    INFORMATIONAL = "Informational"
    UNRATED = "Unrated"


class SeveritySource(StrEnum):
    """Provenance of a rule's severity rating (Section 6.3)."""

    CIS_OFFICIAL = "cis_official"
    PROJECT_DERIVED = "project_derived"
    NVD_CVSS = "nvd_cvss"
    VENDOR_ADVISORY = "vendor_advisory"
    UNRATED = "unrated"


class AssessmentType(StrEnum):
    """Assessment automation classification."""

    AUTOMATED = "Automated"
    MANUAL = "Manual"
    HYBRID = "Hybrid"


class ContentOrigin(StrEnum):
    """Origin classification for rule documentation/content (Sections 4.4, 6.2)."""

    OFFICIAL_METADATA_ONLY = "official_metadata_only"
    PARAPHRASED_FROM_REFERENCE = "paraphrased_from_reference"
    PROJECT_AUTHORED = "project_authored"
    OFFICIAL_VERBATIM = "official_verbatim"
    OFFICIAL_PARAPHRASED = "official_paraphrased"
    REFERENCE_DERIVED = "reference_derived"
    MIXED = "mixed"


class DistributionPolicy(StrEnum):
    """Redistribution policy for rule source content (Sections 4.4, 8)."""

    DISTRIBUTABLE = "distributable"
    METADATA_ONLY = "metadata_only"
    RESTRICTED_NO_REDISTRIBUTE = "restricted_no_redistribute"
    USER_SUPPLIED_ONLY = "user_supplied_only"


class EvaluationOperator(StrEnum):
    """Supported declarative evaluation operators (Sections 6.5, 8)."""

    # Core comparison & logical operators (aligned with rule.schema.json)
    EQUALS = "equals"
    NOT_EQUALS = "not_equals"
    MATCHES_REGEX = "matches_regex"
    NOT_MATCHES_REGEX = "not_matches_regex"
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    IN_SET = "in_set"
    NOT_IN_SET = "not_in_set"
    SUBSET_OF = "subset_of"
    SUPERSET_OF = "superset_of"
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    IS_TRUE = "is_true"
    IS_FALSE = "is_false"
    EXISTS = "exists"
    NOT_EXISTS = "not_exists"
    MODE_MAX_PERMISSIVE = "mode_max_permissive"
    AND = "and"
    OR = "or"
    NOT = "not"
    MANUAL = "manual"

    # Domain-specific declarative aliases
    FILE_EXISTS = "file_exists"
    FILE_NOT_EXISTS = "file_not_exists"
    FILE_PERMISSIONS = "file_permissions"
    FILE_OWNERSHIP = "file_ownership"
    PACKAGE_INSTALLED = "package_installed"
    PACKAGE_NOT_INSTALLED = "package_not_installed"
    SERVICE_ENABLED = "service_enabled"
    SERVICE_DISABLED = "service_disabled"
    SERVICE_ACTIVE = "service_active"
    SERVICE_INACTIVE = "service_inactive"
    KERNEL_PARAMETER = "kernel_parameter"
    MOUNT_OPTION = "mount_option"
    CONFIG_VALUE = "config_value"
    NUMERIC_COMPARE = "numeric_compare"
    BOOLEAN_COMPARE = "boolean_compare"
    SET_COMPARE = "set_compare"
    USER_ATTRIBUTE = "user_attribute"
    GROUP_ATTRIBUTE = "group_attribute"
    REGEX_MATCH = "regex_match"
    MANUAL_VERIFICATION = "manual_verification"


class RemediationType(StrEnum):
    """Declarative remediation category (Section 6.7)."""

    MANUAL = "manual"
    CONFIGURATION = "configuration"
    CONFIGURATION_CHANGE = "configuration_change"
    PACKAGE_MANAGEMENT = "package_management"
    PACKAGE_REMOVAL = "package_removal"
    SERVICE_MANAGEMENT = "service_management"
    SERVICE_DISABLE = "service_disable"
    KERNEL_SYSCTL = "kernel_sysctl"
    KERNEL_MODULE_DISABLE = "kernel_module_disable"
    FIREWALL = "firewall"
    FILESYSTEM_MOUNT = "filesystem_mount"
    ACCESS_CONTROL = "access_control"
    NONE = "none"


class ChangeRisk(StrEnum):
    """Operational risk level of applying a remediation (Section 6.7)."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"
    LOW_LOWER = "low"
    MEDIUM_LOWER = "medium"
    HIGH_LOWER = "high"
    CRITICAL_LOWER = "critical"


class TestStatus(StrEnum):
    """Verification status of rule test fixtures (Section 6.8)."""

    NOT_TESTED = "NOT_TESTED"
    PASSING_UPPER = "PASSING"
    FAILING_UPPER = "FAILING"
    PARTIAL = "PARTIAL"
    SKIPPED_UPPER = "SKIPPED"
    UNTESTED = "untested"
    PASSING = "passing"
    FAILING = "failing"
    INCOMPLETE = "incomplete"
    SKIPPED = "skipped"


class ReviewStatus(StrEnum):
    """Editorial review status for lifecycle governance (Section 6.9)."""

    PENDING_UPPER = "PENDING"
    IN_REVIEW_UPPER = "IN_REVIEW"
    APPROVED_UPPER = "APPROVED"
    CHANGES_REQUESTED_UPPER = "CHANGES_REQUESTED"
    REJECTED_UPPER = "REJECTED"
    PENDING = "pending"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    CHANGES_REQUESTED = "changes_requested"
    REJECTED = "rejected"
