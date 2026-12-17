"""Public registry exports for `cis_catalog.registry`."""

from cis_catalog.registry.benchmark_registry import (
    BenchmarkEntry,
    BenchmarkRegistry,
    cis_id_sort_key,
)
from cis_catalog.registry.profile_resolver import ProfileResolutionError, ProfileResolver
from cis_catalog.registry.version_manager import (
    BenchmarkDiffReport,
    RuleDiffEntry,
    VersionManager,
)

__all__ = [
    "BenchmarkDiffReport",
    "BenchmarkEntry",
    "BenchmarkRegistry",
    "ProfileResolutionError",
    "ProfileResolver",
    "RuleDiffEntry",
    "VersionManager",
    "cis_id_sort_key",
]
