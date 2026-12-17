"""Multi-version benchmark and rule registry (Sections 10, 11, 12)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from packaging.version import InvalidVersion, Version

from cis_catalog.loaders.catalog_loader import CatalogLoader, LoadedBenchmark, LoadedCatalog
from cis_catalog.models.benchmark import BenchmarkManifest, BenchmarkMetadata
from cis_catalog.models.enums import (
    AssessmentType,
    ImplementationStatus,
    Severity,
    VerificationStatus,
)
from cis_catalog.models.profile import ProfileDefinition
from cis_catalog.models.rule import Rule


def _parse_version_key(version_str: str) -> tuple[int, Any]:
    try:
        return (1, Version(version_str))
    except InvalidVersion:
        return (0, version_str)


def cis_id_sort_key(cis_id: str) -> tuple[tuple[int, int | str], ...]:
    """Sort CIS IDs naturally (e.g., ``1.1.2`` before ``1.1.10``)."""
    parts: list[tuple[int, int | str]] = []
    for part in cis_id.split("."):
        if part.isdigit():
            parts.append((0, int(part)))
        else:
            parts.append((1, part))
    return tuple(parts)


@dataclass
class BenchmarkEntry:
    """Indexed representation of one verified or partial Benchmark release."""

    benchmark_id: str
    benchmark_version: str
    os_distribution: str
    os_version: str
    metadata: BenchmarkMetadata | None = None
    manifest: BenchmarkManifest | None = None
    profiles: dict[str, ProfileDefinition] = field(default_factory=dict)
    rules_by_uid: dict[str, Rule] = field(default_factory=dict)
    rules_by_cis_id: dict[str, Rule] = field(default_factory=dict)

    @property
    def rules(self) -> list[Rule]:
        return sorted(self.rules_by_uid.values(), key=lambda r: cis_id_sort_key(r.cis_id))


class BenchmarkRegistry:
    """In-memory, OS-independent index over multiple CIS Benchmark versions."""

    def __init__(self) -> None:
        self._benchmarks: dict[tuple[str, str], BenchmarkEntry] = {}
        self._rules_by_uid: dict[str, Rule] = {}

    @classmethod
    def from_catalog(cls, catalog: LoadedCatalog) -> BenchmarkRegistry:
        registry = cls()
        for loaded_bm in catalog.benchmarks:
            registry.register_benchmark(loaded_bm)
        return registry

    @classmethod
    def from_directory(cls, benchmarks_root: str | Path) -> BenchmarkRegistry:
        loader = CatalogLoader()
        catalog = loader.load_catalog(benchmarks_root, strict=False)
        return cls.from_catalog(catalog)

    def register_benchmark(self, loaded_bm: LoadedBenchmark) -> BenchmarkEntry:
        """Register a loaded benchmark and index its profiles and rules."""
        rules = loaded_bm.rules
        if loaded_bm.metadata is not None:
            bm_id = loaded_bm.metadata.benchmark_id
            bm_ver = loaded_bm.metadata.benchmark_version
            distro = loaded_bm.metadata.os_distribution
            os_ver = loaded_bm.metadata.os_version
        elif loaded_bm.manifest is not None:
            bm_id = loaded_bm.manifest.benchmark_id
            bm_ver = loaded_bm.manifest.benchmark_version
            distro = loaded_bm.manifest.os_distribution
            os_ver = loaded_bm.manifest.os_version
        elif rules:
            bm_id = rules[0].benchmark_id
            bm_ver = rules[0].benchmark_version
            distro = rules[0].os_distribution
            os_ver = rules[0].os_version
        else:
            bm_id = loaded_bm.root_dir.name
            bm_ver = "0.0.0"
            distro = "unknown"
            os_ver = "unknown"

        entry = BenchmarkEntry(
            benchmark_id=bm_id,
            benchmark_version=bm_ver,
            os_distribution=distro,
            os_version=os_ver,
            metadata=loaded_bm.metadata,
            manifest=loaded_bm.manifest,
        )
        for prof in loaded_bm.profiles:
            entry.profiles[prof.profile_id] = prof

        for rule in rules:
            entry.rules_by_uid[rule.rule_uid] = rule
            entry.rules_by_cis_id[rule.cis_id] = rule
            self._rules_by_uid[rule.rule_uid] = rule

        self._benchmarks[(bm_id, bm_ver)] = entry
        return entry

    def list_benchmarks(
        self,
        *,
        os_distribution: str | None = None,
        os_version: str | None = None,
    ) -> list[BenchmarkEntry]:
        """List registered benchmark versions optionally filtered by OS."""
        items = list(self._benchmarks.values())
        if os_distribution is not None:
            items = [b for b in items if b.os_distribution.lower() == os_distribution.lower()]
        if os_version is not None:
            items = [b for b in items if b.os_version == os_version]
        return sorted(
            items,
            key=lambda b: (
                b.os_distribution,
                b.os_version,
                _parse_version_key(b.benchmark_version),
            ),
        )

    def get_benchmark(
        self,
        benchmark_id: str,
        benchmark_version: str,
    ) -> BenchmarkEntry | None:
        return self._benchmarks.get((benchmark_id, benchmark_version))

    def get_benchmark_by_os(
        self,
        os_distribution: str,
        os_version: str,
        benchmark_version: str | None = None,
    ) -> BenchmarkEntry | None:
        matches = self.list_benchmarks(os_distribution=os_distribution, os_version=os_version)
        if not matches:
            return None
        if benchmark_version is None:
            return matches[-1]
        for entry in matches:
            if entry.benchmark_version == benchmark_version:
                return entry
        return None

    def get_rule(self, rule_uid: str) -> Rule | None:
        return self._rules_by_uid.get(rule_uid)

    def list_rules(
        self,
        *,
        os_distribution: str | None = None,
        os_version: str | None = None,
        benchmark_id: str | None = None,
        benchmark_version: str | None = None,
        section_id: str | None = None,
        profile: str | None = None,
        severity: Severity | str | None = None,
        assessment_type: AssessmentType | str | None = None,
        verification_status: VerificationStatus | str | None = None,
        implementation_status: ImplementationStatus | str | None = None,
        tag: str | None = None,
        search: str | None = None,
    ) -> list[Rule]:
        """Filter and return rules across registered benchmarks (Section 11)."""
        results: list[Rule] = []
        severity_val = severity.value if isinstance(severity, Severity) else severity
        assess_val = (
            assessment_type.value
            if isinstance(assessment_type, AssessmentType)
            else assessment_type
        )
        verif_val = (
            verification_status.value
            if isinstance(verification_status, VerificationStatus)
            else verification_status
        )
        impl_val = (
            implementation_status.value
            if isinstance(implementation_status, ImplementationStatus)
            else implementation_status
        )
        search_lower = search.lower() if search else None

        for rule in self._rules_by_uid.values():
            if os_distribution and rule.os_distribution.lower() != os_distribution.lower():
                continue
            if os_version and rule.os_version != os_version:
                continue
            if benchmark_id and rule.benchmark_id != benchmark_id:
                continue
            if benchmark_version and rule.benchmark_version != benchmark_version:
                continue
            if section_id and rule.section_id != section_id:
                continue
            if profile and profile not in rule.profiles and profile not in rule.supported_profiles:
                continue
            if severity_val and rule.severity.value != severity_val:
                continue
            if assess_val and rule.assessment_type.value != assess_val:
                continue
            if verif_val and rule.verification_status.value != verif_val:
                continue
            if impl_val and rule.implementation_status.value != impl_val:
                continue
            if tag and tag not in rule.tags:
                continue
            if search_lower:
                haystack = " ".join(
                    [rule.rule_uid, rule.cis_id, rule.title, rule.description, *rule.tags]
                ).lower()
                if search_lower not in haystack:
                    continue
            results.append(rule)

        return sorted(
            results,
            key=lambda r: (
                r.benchmark_id,
                _parse_version_key(r.benchmark_version),
                cis_id_sort_key(r.cis_id),
            ),
        )

    def statistics(self) -> dict[str, Any]:
        """Compute summary counts across all registered benchmarks and rules."""
        rules = list(self._rules_by_uid.values())
        by_verification: dict[str, int] = {}
        by_implementation: dict[str, int] = {}
        by_assessment: dict[str, int] = {}
        for rule in rules:
            by_verification[rule.verification_status.value] = (
                by_verification.get(rule.verification_status.value, 0) + 1
            )
            by_implementation[rule.implementation_status.value] = (
                by_implementation.get(rule.implementation_status.value, 0) + 1
            )
            by_assessment[rule.assessment_type.value] = (
                by_assessment.get(rule.assessment_type.value, 0) + 1
            )

        return {
            "total_benchmarks": len(self._benchmarks),
            "total_rules": len(rules),
            "by_verification_status": by_verification,
            "by_implementation_status": by_implementation,
            "by_assessment_type": by_assessment,
        }
