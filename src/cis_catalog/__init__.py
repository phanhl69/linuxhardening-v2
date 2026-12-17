"""CIS Benchmark Master Rule Catalog core Python package."""

from __future__ import annotations

from cis_catalog.loaders import (
    CatalogLoader,
    LoadedBenchmark,
    LoadedCatalog,
    load_yaml_file,
    load_yaml_string,
    resolve_safe_path,
)
from cis_catalog.models import (
    AssessmentResult,
    AssessmentType,
    BenchmarkManifest,
    BenchmarkMetadata,
    ImplementationStatus,
    ProfileDefinition,
    ResolvedProfile,
    Rule,
    Severity,
    SeveritySource,
    VerificationStatus,
    build_rule_uid,
    parse_rule_uid,
)
from cis_catalog.registry import (
    BenchmarkDiffReport,
    BenchmarkEntry,
    BenchmarkRegistry,
    ProfileResolver,
    VersionManager,
)
from cis_catalog.validators import (
    CatalogValidator,
    SchemaValidator,
    ValidationIssue,
    ValidationReport,
)

__version__ = "0.1.0"

__all__ = [
    "AssessmentResult",
    "AssessmentType",
    "BenchmarkDiffReport",
    "BenchmarkEntry",
    "BenchmarkManifest",
    "BenchmarkMetadata",
    "BenchmarkRegistry",
    "CatalogLoader",
    "CatalogValidator",
    "ImplementationStatus",
    "LoadedBenchmark",
    "LoadedCatalog",
    "ProfileDefinition",
    "ProfileResolver",
    "ResolvedProfile",
    "Rule",
    "SchemaValidator",
    "Severity",
    "SeveritySource",
    "ValidationIssue",
    "ValidationReport",
    "VerificationStatus",
    "VersionManager",
    "__version__",
    "build_rule_uid",
    "load_yaml_file",
    "load_yaml_string",
    "parse_rule_uid",
    "resolve_safe_path",
]
