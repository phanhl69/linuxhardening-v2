"""Unit and security tests for hardened YAML and catalog loaders."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError
from tests.conftest import make_valid_rule_dict

from cis_catalog.loaders import (
    CatalogLoader,
    DuplicateYAMLKeyError,
    PathTraversalError,
    StrictSafeLoader,
    UnsafeYAMLTagError,
    YAMLLoadError,
    YAMLResourceLimitError,
    load_yaml_file,
    load_yaml_string,
    resolve_safe_path,
)
from cis_catalog.loaders.yaml_loader import _construct_mapping_no_duplicates

pytestmark = [pytest.mark.unit, pytest.mark.security]


def test_rejects_duplicate_keys_at_top_and_nested_levels(
    security_fixtures_dir: Path,
) -> None:
    with pytest.raises(DuplicateYAMLKeyError) as exc_info:
        load_yaml_file(security_fixtures_dir / "duplicate_keys.yaml")
    assert "Duplicate YAML key" in str(exc_info.value)

    nested_dup = "outer:\n  a: 1\n  a: 2\n"
    with pytest.raises(DuplicateYAMLKeyError):
        load_yaml_string(nested_dup)


def test_rejects_python_and_custom_yaml_tags(
    security_fixtures_dir: Path,
) -> None:
    with pytest.raises(UnsafeYAMLTagError):
        load_yaml_file(security_fixtures_dir / "python_tag.yaml")

    with pytest.raises(UnsafeYAMLTagError):
        load_yaml_string("value: !custom_exec something\n")


def test_rejects_oversized_and_deeply_nested_yaml() -> None:
    with pytest.raises(YAMLResourceLimitError):
        load_yaml_string("a: " + ("x" * 200), max_bytes=100)

    deep_yaml = "a:\n" + "".join("  " * i + "b:\n" for i in range(1, 20)) + "  " * 20 + "1\n"
    with pytest.raises(YAMLResourceLimitError):
        load_yaml_string(deep_yaml, max_depth=10)


def test_path_traversal_blocked_dotdot_and_symlink(tmp_path: Path) -> None:
    root = tmp_path / "catalog_root"
    root.mkdir()
    outside = tmp_path / "secret.yaml"
    outside.write_text("secret: value\n", encoding="utf-8")

    with pytest.raises(PathTraversalError):
        resolve_safe_path(root, "../secret.yaml")

    with pytest.raises(PathTraversalError):
        resolve_safe_path(root, "a\x00b.yaml")

    symlink_escape = root / "escape.yaml"
    symlink_escape.symlink_to(outside)
    with pytest.raises(PathTraversalError):
        load_yaml_file(symlink_escape, base_dir=root)


def test_catalog_loader_loads_valid_catalog(valid_catalog_dir: Path) -> None:
    loader = CatalogLoader()
    catalog = loader.load_catalog(valid_catalog_dir, strict=True)
    assert len(catalog.benchmarks) == 1
    bm = catalog.benchmarks[0]
    assert bm.metadata is not None
    assert bm.metadata.benchmark_version == "2.0.0"
    assert len(bm.profiles) == 2
    assert len(bm.rules) == 3
    assert all(r.source_file is not None for r in bm.rules)
    assert len(catalog.all_rules) == 3


def test_yaml_loader_rejects_unhashable_keys_syntax_constructor_and_node_limit() -> None:
    # Unhashable mapping key
    with pytest.raises(YAMLLoadError, match="Unhashable YAML mapping key"):
        load_yaml_string("{[1, 2]: value}\n")

    # Non-MappingNode passed directly to _construct_mapping_no_duplicates
    loader = StrictSafeLoader("scalar")
    try:
        scalar_node = yaml.ScalarNode("tag:yaml.org,2002:str", "scalar")
        with pytest.raises(YAMLLoadError, match="Expected a YAML mapping node"):
            _construct_mapping_no_duplicates(loader, scalar_node)
    finally:
        loader.dispose()

    # Built-in YAML constructor failure (e.g. invalid !!omap payload) -> ConstructorError
    with pytest.raises(YAMLLoadError, match="YAML construction error"):
        load_yaml_string("items: !!omap 123\n")

    # Syntax error -> yaml.YAMLError wrapped in YAMLLoadError
    with pytest.raises(YAMLLoadError, match="YAML syntax error"):
        load_yaml_string("broken: [1, 2\n")

    # Expanded node count limit
    with pytest.raises(YAMLResourceLimitError, match="node count"):
        load_yaml_string("a: [1, 2, 3, 4, 5, 6]\n", max_nodes=4)


def test_load_yaml_file_missing_directory_and_size_limit(tmp_path: Path) -> None:
    missing = tmp_path / "missing.yaml"
    with pytest.raises(FileNotFoundError):
        load_yaml_file(missing)

    subdir = tmp_path / "subdir"
    subdir.mkdir()
    with pytest.raises(YAMLLoadError, match="not a regular file"):
        load_yaml_file(subdir)

    big_file = tmp_path / "big.yaml"
    big_file.write_text("key: " + ("a" * 200) + "\n", encoding="utf-8")
    with pytest.raises(YAMLResourceLimitError, match="file size"):
        load_yaml_file(big_file, max_bytes=50)


def test_catalog_loader_strict_vs_non_strict_errors_and_missing_dirs(tmp_path: Path) -> None:
    loader = CatalogLoader()

    with pytest.raises(FileNotFoundError):
        loader.load_benchmark_dir(tmp_path / "missing_bm")
    with pytest.raises(FileNotFoundError):
        loader.load_catalog(tmp_path / "missing_catalog")

    # Non-mapping YAML file
    list_yaml = tmp_path / "list.yaml"
    list_yaml.write_text("- item1\n- item2\n", encoding="utf-8")
    with pytest.raises(YAMLLoadError, match="top-level YAML mapping"):
        loader.load_rule_file(list_yaml)

    # Invalid rule & profile strict=True vs strict=False
    bad_rule = tmp_path / "bad_rule.yaml"
    bad_rule.write_text("cis_id: '1.1'\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        loader.load_rule_file(bad_rule, strict=True)
    rec_rule = loader.load_rule_file(bad_rule, strict=False)
    assert rec_rule.rule is None
    assert rec_rule.parse_error is not None

    bad_prof = tmp_path / "bad_prof.yaml"
    bad_prof.write_text("title: Missing profile_id\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        loader.load_profile_file(bad_prof, strict=True)
    rec_prof = loader.load_profile_file(bad_prof, strict=False)
    assert rec_prof.profile is None
    assert rec_prof.parse_error is not None


def test_catalog_loader_benchmark_dir_records_errors_across_artifacts(tmp_path: Path) -> None:
    loader = CatalogLoader()

    # Invalid metadata.yaml
    bm_bad_meta = tmp_path / "bm_bad_meta"
    bm_bad_meta.mkdir()
    (bm_bad_meta / "metadata.yaml").write_text("benchmark_id: 123\n", encoding="utf-8")
    loaded_meta_err = loader.load_benchmark_dir(bm_bad_meta, strict=False)
    assert len(loaded_meta_err.load_errors) == 1
    with pytest.raises(ValidationError):
        loader.load_benchmark_dir(bm_bad_meta, strict=True)

    # Invalid manifest.yaml
    bm_bad_man = tmp_path / "bm_bad_man"
    bm_bad_man.mkdir()
    (bm_bad_man / "manifest.yaml").write_text("bad: [unclosed\n", encoding="utf-8")
    loaded_man_err = loader.load_benchmark_dir(bm_bad_man, strict=False)
    assert len(loaded_man_err.load_errors) == 1
    with pytest.raises(YAMLLoadError):
        loader.load_benchmark_dir(bm_bad_man, strict=True)

    # Invalid profile YAML (syntax error) and invalid rule YAML (syntax error)
    bm_bad_sub = tmp_path / "bm_bad_sub"
    (bm_bad_sub / "profiles").mkdir(parents=True)
    (bm_bad_sub / "rules" / "section_1").mkdir(parents=True)
    (bm_bad_sub / "profiles" / "broken.yaml").write_text("profile_id: [1\n", encoding="utf-8")
    (bm_bad_sub / "rules" / "section_1" / "bad.yaml").write_text(
        yaml.safe_dump({"cis_id": "1.1"}), encoding="utf-8"
    )
    loaded_sub = loader.load_benchmark_dir(bm_bad_sub, strict=False)
    assert len(loaded_sub.load_errors) == 1
    with pytest.raises(YAMLLoadError):
        loader.load_benchmark_dir(bm_bad_sub, strict=True)

    # Strict failure on bad rule when profile is valid
    (bm_bad_sub / "profiles" / "broken.yaml").write_text(
        yaml.safe_dump({"profile_id": "level-1", "name": "Level 1"}), encoding="utf-8"
    )
    with pytest.raises(ValidationError):
        loader.load_benchmark_dir(bm_bad_sub, strict=True)


def test_catalog_loader_blocks_symlink_escape_during_discovery(tmp_path: Path) -> None:
    outside = tmp_path / "outside_bm"
    outside.mkdir(parents=True)
    outside_meta = outside / "metadata.yaml"
    outside_meta.write_text(
        yaml.safe_dump(
            {
                "benchmark_id": "cis_ubuntu",
                "title": "Outside",
                "os_distribution": "ubuntu",
                "os_version": "24.04",
                "benchmark_version": "1.0.0",
                "profiles": ["level-1-server"],
            }
        ),
        encoding="utf-8",
    )
    outside_rule = outside / "escape_rule.yaml"
    outside_rule.write_text(yaml.safe_dump(make_valid_rule_dict()), encoding="utf-8")

    cat_root = tmp_path / "catalog"
    bm_dir = cat_root / "ubuntu" / "24.04" / "1.0.0"
    (bm_dir / "rules" / "section_1").mkdir(parents=True)
    (bm_dir / "metadata.yaml").symlink_to(outside_meta)
    (bm_dir / "rules" / "section_1" / "escape.yaml").symlink_to(outside_rule)

    loader = CatalogLoader()
    cat = loader.load_catalog(cat_root, strict=False)
    assert len(cat.benchmarks) == 1
    assert any(err.error_type == "PathTraversalError" for err in cat.benchmarks[0].load_errors)

    with pytest.raises(PathTraversalError):
        loader.load_catalog(cat_root, strict=True)
