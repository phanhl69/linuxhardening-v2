"""Profile definition and resolved profile models."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator

from cis_catalog.models.rule import Rule


class ProfileDefinition(BaseModel):
    """Definition of a CIS Benchmark profile (e.g. Level 1 Server)."""

    model_config = ConfigDict(extra="allow")

    _source_file: str | None = PrivateAttr(default=None)

    schema_version: str = Field(default="1.0.0")
    profile_id: str = Field(..., min_length=1)
    name: str = Field(default="")
    title: str = Field(default="")
    level: int | str = Field(default=1)
    target_type: str = Field(default="all")
    target_environment: str = Field(default="server")
    benchmark_id: str = Field(default="")
    benchmark_version: str = Field(default="")
    description: str = Field(default="")
    inherits_from: list[str] = Field(default_factory=list)
    included_rules: list[str] = Field(default_factory=list)
    excluded_rules: list[str] = Field(default_factory=list)
    conditional_rules: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _sync_name_and_title(self) -> ProfileDefinition:
        if not self.name and self.title:
            self.name = self.title
        elif not self.title and self.name:
            self.title = self.name
        return self

    @property
    def source_file(self) -> str | None:
        """Return the source file path if loaded from disk."""
        return self._source_file

    def set_source_file(self, path: str | None) -> None:
        """Attach source file provenance."""
        self._source_file = path


class ResolvedProfile(BaseModel):
    """Deterministic result of resolving a profile against a benchmark's rules."""

    model_config = ConfigDict(extra="forbid")

    profile_id: str
    benchmark_id: str
    benchmark_version: str
    inheritance_chain: list[str] = Field(default_factory=list)
    rule_uids: list[str] = Field(default_factory=list)
    rules: list[Rule] = Field(default_factory=list)
    excluded_rule_uids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
