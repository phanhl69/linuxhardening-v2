"""Benchmark metadata, section structure, and manifest models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from cis_catalog.models.enums import AssessmentType, ImplementationStatus, VerificationStatus


class SectionDefinition(BaseModel):
    """Definition of a Benchmark section and optional subsections."""

    model_config = ConfigDict(extra="allow")

    section_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    description: str = Field(default="")
    subsections: list[str | dict[str, Any]] = Field(default_factory=list)
    expected_rule_count: int | None = Field(default=None, ge=0)

    def subsection_ids(self) -> set[str]:
        ids: set[str] = set()
        for item in self.subsections:
            if isinstance(item, str):
                ids.add(item)
            elif isinstance(item, dict) and isinstance(item.get("subsection_id"), str):
                ids.add(item["subsection_id"])
        return ids


class AlternativeGroupDefinition(BaseModel):
    """Definition of a mutually alternative group of controls (Section 6.4)."""

    model_config = ConfigDict(extra="allow")

    group_id: str = Field(..., min_length=1)
    description: str = Field(default="")
    member_rule_uids: list[str] = Field(default_factory=list)
    selection_policy: str = Field(default="at_least_one")


class BenchmarkMetadata(BaseModel):
    """Top-level metadata for a single CIS Benchmark release (`metadata.yaml`)."""

    model_config = ConfigDict(extra="allow")

    _source_file: str | None = PrivateAttr(default=None)

    schema_version: str = Field(default="1.0.0")
    benchmark_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    os_family: str = Field(default="linux")
    os_distribution: str = Field(..., min_length=1)
    os_version: str = Field(..., min_length=1)
    benchmark_version: str = Field(..., min_length=1)
    release_date: date | datetime | str | None = Field(default=None)
    official_url: str = Field(default="")
    source_license: str = Field(default="CIS Benchmark Terms of Use")
    official_total_recommendations: int | None = Field(default=None, ge=0)
    profiles: list[str] = Field(default_factory=list)
    sections: list[SectionDefinition] = Field(default_factory=list)
    alternative_groups: list[AlternativeGroupDefinition | str] = Field(default_factory=list)
    verification_status: VerificationStatus = Field(default=VerificationStatus.UNVERIFIED)
    notes: str = Field(default="")

    @property
    def source_file(self) -> str | None:
        return self._source_file

    def set_source_file(self, path: str | None) -> None:
        self._source_file = path

    def section_ids(self) -> set[str]:
        return {s.section_id for s in self.sections}

    def alternative_group_ids(self) -> set[str]:
        ids: set[str] = set()
        for item in self.alternative_groups:
            if isinstance(item, str):
                ids.add(item)
            else:
                ids.add(item.group_id)
        return ids


class ManifestRuleEntry(BaseModel):
    """Single rule reference recorded in `manifest.yaml`."""

    model_config = ConfigDict(extra="allow")

    rule_uid: str = Field(..., min_length=1)
    cis_id: str = Field(..., min_length=1)
    title: str | None = Field(default=None)
    section_id: str = Field(..., min_length=1)
    subsection_id: str | None = Field(default=None)
    file_path: str = Field(..., min_length=1)
    sha256: str | None = Field(default=None)
    assessment_type: AssessmentType | None = Field(default=None)
    profiles: list[str] = Field(default_factory=list)
    verification_status: VerificationStatus | None = Field(default=None)
    implementation_status: ImplementationStatus | None = Field(default=None)


class BenchmarkManifest(BaseModel):
    """Manifest describing all rule files belonging to a Benchmark release."""

    model_config = ConfigDict(extra="allow")

    _source_file: str | None = PrivateAttr(default=None)

    schema_version: str = Field(default="1.0.0")
    benchmark_id: str = Field(..., min_length=1)
    benchmark_version: str = Field(..., min_length=1)
    os_distribution: str = Field(..., min_length=1)
    os_version: str = Field(..., min_length=1)
    generated_at: datetime | date | str | None = Field(default=None)
    manifest_status: str | None = Field(default=None)
    total_rules: int = Field(default=0, ge=0)
    catalog_total_rules: int | None = Field(default=None, ge=0)
    official_total_rules: int | None = Field(default=None, ge=0)
    profiles: list[str] = Field(default_factory=list)
    sections: list[dict[str, Any] | str] = Field(default_factory=list)
    rules: list[ManifestRuleEntry] = Field(default_factory=list)

    @property
    def source_file(self) -> str | None:
        return self._source_file

    def set_source_file(self, path: str | None) -> None:
        self._source_file = path
