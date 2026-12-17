"""Unit tests for ProfileResolver inheritance, exclusions, and cycle handling."""

from __future__ import annotations

from pathlib import Path

import pytest

from cis_catalog.models import ProfileDefinition
from cis_catalog.registry import BenchmarkRegistry, ProfileResolutionError, ProfileResolver

pytestmark = pytest.mark.unit


def test_profile_resolver_handles_inheritance_and_dependencies(
    valid_catalog_dir: Path,
) -> None:
    registry = BenchmarkRegistry.from_directory(valid_catalog_dir)
    bm = registry.get_benchmark("cis-ubuntu-24.04-lts", "2.0.0")
    assert bm is not None

    resolver = ProfileResolver()
    l1 = resolver.resolve(bm, "level-1-server")
    assert l1.inheritance_chain == ["level-1-server"]
    assert [r.cis_id for r in l1.rules] == ["1.1.1.1", "2.1.1"]

    l2 = resolver.resolve(bm, "level-2-server")
    assert l2.inheritance_chain == ["level-1-server", "level-2-server"]
    assert [r.cis_id for r in l2.rules] == ["1.1.1.1", "1.1.1.2", "2.1.1"]
    assert l2.warnings == []


def test_profile_resolver_exclusions_and_dependency_inclusion(
    valid_catalog_dir: Path,
) -> None:
    registry = BenchmarkRegistry.from_directory(valid_catalog_dir)
    bm = registry.get_benchmark("cis-ubuntu-24.04-lts", "2.0.0")
    assert bm is not None

    # Create a custom profile including 1.1.1.2 (which depends on 1.1.1.1)
    bm.profiles["custom"] = ProfileDefinition(
        profile_id="custom",
        name="Custom",
        included_rules=["cis.ubuntu.24.04.v2_0_0.1_1_1_2"],
        excluded_rules=["cis.ubuntu.24.04.v2_0_0.2_1_1"],
    )
    resolver = ProfileResolver()
    without_deps = resolver.resolve(bm, "custom", include_dependencies=False)
    assert [r.cis_id for r in without_deps.rules] == ["1.1.1.2"]
    assert len(without_deps.warnings) == 1

    with_deps = resolver.resolve(bm, "custom", include_dependencies=True)
    assert [r.cis_id for r in with_deps.rules] == ["1.1.1.1", "1.1.1.2"]


def test_profile_resolver_detects_unknown_and_cyclic_profiles(
    valid_catalog_dir: Path,
) -> None:
    registry = BenchmarkRegistry.from_directory(valid_catalog_dir)
    bm = registry.get_benchmark("cis-ubuntu-24.04-lts", "2.0.0")
    assert bm is not None

    resolver = ProfileResolver()
    with pytest.raises(ProfileResolutionError):
        resolver.resolve(bm, "does-not-exist")

    bm.profiles["a"] = ProfileDefinition(profile_id="a", name="A", inherits_from=["b"])
    bm.profiles["b"] = ProfileDefinition(profile_id="b", name="B", inherits_from=["a"])
    with pytest.raises(ProfileResolutionError, match="Circular"):
        resolver.resolve(bm, "a")
