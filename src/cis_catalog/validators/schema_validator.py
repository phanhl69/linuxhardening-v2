"""JSON Schema validation and structured validation reporting models."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, ClassVar, Literal

import jsonschema
from jsonschema import Draft202012Validator, validators
from pydantic import BaseModel, ConfigDict, Field

from cis_catalog.loaders.yaml_loader import resolve_safe_path


class ValidationIssue(BaseModel):
    """Structured validation error or warning with exact file and field location."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., min_length=1)
    severity: Literal["error", "warning"] = "error"
    message: str = Field(..., min_length=1)
    file_path: str = Field(default="")
    field_path: str = Field(default="")
    rule_uid: str | None = Field(default=None)
    details: dict[str, Any] = Field(default_factory=dict)


class ValidationReport(BaseModel):
    """Aggregated validation results across a rule, benchmark, or catalog."""

    model_config = ConfigDict(extra="forbid")

    valid: bool = True
    checked_files: int = 0
    checked_rules: int = 0
    issues: list[ValidationIssue] = Field(default_factory=list)

    def add_issue(self, issue: ValidationIssue) -> None:
        self.issues.append(issue)
        if issue.severity == "error":
            self.valid = False

    def extend(self, issues: list[ValidationIssue]) -> None:
        for issue in issues:
            self.add_issue(issue)

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def error_codes(self) -> set[str]:
        return {i.code for i in self.errors}

    def merge(self, other: ValidationReport) -> None:
        self.checked_files += other.checked_files
        self.checked_rules += other.checked_rules
        self.extend(other.issues)


def _to_json_compatible(value: Any) -> Any:
    """Convert YAML-loaded Python types (e.g., ``date``/``datetime``) for JSON Schema."""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _to_json_compatible(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_json_compatible(item) for item in value]
    return value


def _format_error_field_path(error: jsonschema.ValidationError) -> str:
    parts = [str(part) for part in error.absolute_path]
    if error.validator == "required" and isinstance(error.message, str):
        # Extract missing property name from "'field' is a required property"
        quote_start = error.message.find("'")
        quote_end = error.message.find("'", quote_start + 1)
        if quote_start != -1 and quote_end != -1:
            missing = error.message[quote_start + 1 : quote_end]
            parts.append(missing)
    return ".".join(parts) if parts else "<root>"


class SchemaValidator:
    """Validates catalog payloads against JSON Schema files when available."""

    SCHEMA_FILES: ClassVar[dict[str, str]] = {
        "rule": "rule.schema.json",
        "benchmark": "benchmark.schema.json",
        "profile": "profile.schema.json",
        "evidence": "evidence.schema.json",
    }

    def __init__(self, schemas_dir: str | Path | None = None) -> None:
        self.schemas_dir = Path(schemas_dir).resolve(strict=False) if schemas_dir else None
        self._schemas: dict[str, dict[str, Any]] = {}
        self._validators: dict[str, jsonschema.Validator] = {}
        if self.schemas_dir and self.schemas_dir.is_dir():
            self._load_schemas(self.schemas_dir)

    def _load_schemas(self, schemas_dir: Path) -> None:
        for schema_kind, filename in self.SCHEMA_FILES.items():
            candidate = resolve_safe_path(schemas_dir, filename)
            if candidate.exists() and candidate.is_file():
                raw = json.loads(candidate.read_text(encoding="utf-8"))
                self._schemas[schema_kind] = raw
                validator_cls = validators.validator_for(raw, default=Draft202012Validator)
                validator_cls.check_schema(raw)
                self._validators[schema_kind] = validator_cls(raw)

    @property
    def available_schemas(self) -> set[str]:
        return set(self._validators.keys())

    def has_schema(self, schema_kind: str) -> bool:
        return schema_kind in self._validators

    def validate_data(
        self,
        data: dict[str, Any],
        *,
        schema_kind: str,
        file_path: str = "",
        rule_uid: str | None = None,
    ) -> list[ValidationIssue]:
        """Validate a dictionary against the requested JSON Schema."""
        validator = self._validators.get(schema_kind)
        if validator is None:
            return []

        normalized = _to_json_compatible(data)
        issues: list[ValidationIssue] = []
        for err in sorted(validator.iter_errors(normalized), key=lambda e: list(e.absolute_path)):
            target_errors: list[jsonschema.ValidationError] = [err]
            if err.validator == "oneOf" and err.context and isinstance(normalized, dict):
                branch_idx: int | None = None
                if schema_kind == "benchmark":
                    if (
                        normalized.get("document_type") == "benchmark_manifest"
                        or "rules" in normalized
                        or "manifest_status" in normalized
                    ):
                        branch_idx = 1
                    elif (
                        normalized.get("document_type") == "benchmark_metadata"
                        or "source_verification" in normalized
                    ):
                        branch_idx = 0
                if branch_idx is not None:
                    branch_errs = [
                        sub
                        for sub in err.context
                        if sub.schema_path and sub.schema_path[0] == branch_idx
                    ]
                    if branch_errs:
                        target_errors = sorted(branch_errs, key=lambda e: list(e.absolute_path))

            for sub_err in target_errors:
                issues.append(
                    ValidationIssue(
                        code="SCHEMA_VALIDATION_ERROR",
                        severity="error",
                        message=sub_err.message,
                        file_path=file_path,
                        field_path=_format_error_field_path(sub_err),
                        rule_uid=rule_uid,
                        details={"schema": schema_kind, "validator": sub_err.validator},
                    )
                )
        return issues
