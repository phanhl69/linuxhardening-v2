"""Declarative evidence specification and simulated evaluation outcome models."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from cis_catalog.models.enums import AssessmentResult


class EvidenceSpec(BaseModel):
    """Declarative specification of a piece of evidence required to evaluate a rule."""

    model_config = ConfigDict(extra="allow")

    evidence_id: str = Field(..., min_length=1, description="Unique identifier within rule")
    collector: str = Field(..., min_length=1, description="Declarative collector type")
    target: str = Field(..., min_length=1, description="Target path, unit, package, or sysctl")
    description: str = Field(default="", description="Human-readable evidence description")
    required: bool = Field(default=True, description="Whether evidence is mandatory")
    schema_ref: str | None = Field(default=None, description="Optional JSON schema reference")


class EvidenceItem(BaseModel):
    """Simulated or fixture evidence payload used for offline rule testing."""

    model_config = ConfigDict(extra="allow")

    evidence_id: str = Field(..., min_length=1)
    collector: str = Field(..., min_length=1)
    collected: bool = Field(default=True)
    value: Any = Field(default=None)
    effective_value: Any = Field(default=None)
    declared_value: Any = Field(default=None)
    persistent_value: Any = Field(default=None)
    os_default: Any = Field(default=None)
    override_sources: list[str] = Field(default_factory=list)
    error: str | None = Field(default=None)
    collected_at: datetime | None = Field(default=None)


class EvaluationOutcome(BaseModel):
    """Outcome produced when testing a rule against simulated evidence fixtures."""

    model_config = ConfigDict(extra="forbid")

    rule_uid: str = Field(..., min_length=1)
    result: AssessmentResult
    reasons: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    evaluated_at: datetime | None = Field(default=None)
