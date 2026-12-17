"""Catalog loader for reading benchmark metadata, manifests, profiles, and rules."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from cis_catalog.loaders.yaml_loader import (
    DEFAULT_MAX_YAML_BYTES,
    DEFAULT_MAX_YAML_DEPTH,
    YAMLLoadError,
    load_yaml_file,
    resolve_safe_path,
)
from cis_catalog.models.benchmark import BenchmarkManifest, BenchmarkMetadata
from cis_catalog.models.profile import ProfileDefinition
from cis_catalog.models.rule import Rule


@dataclass
class CatalogLoadErrorRecord:
    """Structured error recorded while reading a catalog artifact."""

    file_path: str
    message: str
    error_type: str


@dataclass
class RawRuleRecord:
    """Loaded rule YAML payload paired with optional parsed ``Rule`` model."""

    file_path: Path
    raw_data: dict[str, Any]
    rule: Rule | None = None
    parse_error: str | None = None


@dataclass
class RawProfileRecord:
    """Loaded profile YAML payload paired with optional parsed ``ProfileDefinition``."""

    file_path: Path
    raw_data: dict[str, Any]
    profile: ProfileDefinition | None = None
    parse_error: str | None = None


@dataclass
class LoadedBenchmark:
    """In-memory representation of a single benchmark release directory."""

    root_dir: Path
    metadata: BenchmarkMetadata | None = None
    metadata_raw: dict[str, Any] | None = None
    metadata_path: Path | None = None
    manifest: BenchmarkManifest | None = None
    manifest_raw: dict[str, Any] | None = None
    manifest_path: Path | None = None
    profile_records: list[RawProfileRecord] = field(default_factory=list)
    rule_records: list[RawRuleRecord] = field(default_factory=list)
    load_errors: list[CatalogLoadErrorRecord] = field(default_factory=list)

    @property
    def rules(self) -> list[Rule]:
        return [r.rule for r in self.rule_records if r.rule is not None]

    @property
    def profiles(self) -> list[ProfileDefinition]:
        return [p.profile for p in self.profile_records if p.profile is not None]


@dataclass
class LoadedCatalog:
    """In-memory representation of all benchmarks under a catalog root."""

    root_dir: Path
    benchmarks: list[LoadedBenchmark] = field(default_factory=list)
    load_errors: list[CatalogLoadErrorRecord] = field(default_factory=list)

    @property
    def all_rules(self) -> list[Rule]:
        items: list[Rule] = []
        for bm in self.benchmarks:
            items.extend(bm.rules)
        return items


def _find_yaml_files(directory: Path, *, recursive: bool) -> list[Path]:
    if not directory.exists() or not directory.is_dir():
        return []
    pattern_iter = directory.rglob("*") if recursive else directory.iterdir()
    files = [
        p
        for p in pattern_iter
        if p.is_file() and p.suffix.lower() in {".yaml", ".yml"}
    ]
    return sorted(files)


class CatalogLoader:
    """Loads benchmark directories and individual YAML artifacts safely."""

    def __init__(
        self,
        *,
        max_bytes: int = DEFAULT_MAX_YAML_BYTES,
        max_depth: int = DEFAULT_MAX_YAML_DEPTH,
    ) -> None:
        self.max_bytes = max_bytes
        self.max_depth = max_depth

    def _load_mapping(
        self,
        file_path: str | Path,
        *,
        base_dir: str | Path | None = None,
    ) -> tuple[Path, dict[str, Any]]:
        safe_path = (
            resolve_safe_path(base_dir, file_path)
            if base_dir is not None
            else Path(file_path).resolve(strict=False)
        )
        data = load_yaml_file(
            safe_path,
            base_dir=base_dir,
            max_bytes=self.max_bytes,
            max_depth=self.max_depth,
        )
        if not isinstance(data, dict):
            raise YAMLLoadError(
                f"Expected top-level YAML mapping, got {type(data).__name__}",
                file_path=safe_path,
            )
        return safe_path, data

    def load_rule_file(
        self,
        file_path: str | Path,
        *,
        base_dir: str | Path | None = None,
        strict: bool = True,
    ) -> RawRuleRecord:
        """Load a single rule YAML file."""
        safe_path, raw_data = self._load_mapping(file_path, base_dir=base_dir)
        try:
            rule = Rule.model_validate(raw_data)
            rule.set_source_file(str(safe_path))
            return RawRuleRecord(file_path=safe_path, raw_data=raw_data, rule=rule)
        except ValidationError as exc:
            if strict:
                raise
            return RawRuleRecord(
                file_path=safe_path,
                raw_data=raw_data,
                rule=None,
                parse_error=str(exc),
            )

    def load_profile_file(
        self,
        file_path: str | Path,
        *,
        base_dir: str | Path | None = None,
        strict: bool = True,
    ) -> RawProfileRecord:
        """Load a single profile YAML file."""
        safe_path, raw_data = self._load_mapping(file_path, base_dir=base_dir)
        try:
            profile = ProfileDefinition.model_validate(raw_data)
            profile.set_source_file(str(safe_path))
            return RawProfileRecord(file_path=safe_path, raw_data=raw_data, profile=profile)
        except ValidationError as exc:
            if strict:
                raise
            return RawProfileRecord(
                file_path=safe_path,
                raw_data=raw_data,
                profile=None,
                parse_error=str(exc),
            )

    def load_benchmark_dir(
        self,
        benchmark_dir: str | Path,
        *,
        base_dir: str | Path | None = None,
        strict: bool = False,
    ) -> LoadedBenchmark:
        """Load metadata, manifest, profiles, and all rule files for a benchmark version."""
        safe_root = (
            resolve_safe_path(base_dir, benchmark_dir)
            if base_dir is not None
            else Path(benchmark_dir).resolve(strict=False)
        )
        if not safe_root.exists() or not safe_root.is_dir():
            raise FileNotFoundError(f"Benchmark directory not found: {safe_root}")

        loaded = LoadedBenchmark(root_dir=safe_root)

        # 1. Load metadata.yaml (optional during partial authoring, checked by validator)
        for candidate in ("metadata.yaml", "metadata.yml"):
            meta_path = safe_root / candidate
            if meta_path.exists():
                try:
                    resolved_meta, raw_meta = self._load_mapping(meta_path, base_dir=safe_root)
                    loaded.metadata_path = resolved_meta
                    loaded.metadata_raw = raw_meta
                    meta = BenchmarkMetadata.model_validate(raw_meta)
                    meta.set_source_file(str(resolved_meta))
                    loaded.metadata = meta
                except (YAMLLoadError, ValidationError, ValueError) as exc:
                    loaded.load_errors.append(
                        CatalogLoadErrorRecord(
                            file_path=str(meta_path),
                            message=str(exc),
                            error_type=type(exc).__name__,
                        )
                    )
                    if strict:
                        raise
                break

        # 2. Load manifest.yaml
        for candidate in ("manifest.yaml", "manifest.yml"):
            manifest_path = safe_root / candidate
            if manifest_path.exists():
                try:
                    resolved_man, raw_man = self._load_mapping(manifest_path, base_dir=safe_root)
                    loaded.manifest_path = resolved_man
                    loaded.manifest_raw = raw_man
                    manifest = BenchmarkManifest.model_validate(raw_man)
                    manifest.set_source_file(str(resolved_man))
                    loaded.manifest = manifest
                except (YAMLLoadError, ValidationError, ValueError) as exc:
                    loaded.load_errors.append(
                        CatalogLoadErrorRecord(
                            file_path=str(manifest_path),
                            message=str(exc),
                            error_type=type(exc).__name__,
                        )
                    )
                    if strict:
                        raise
                break

        # 3. Load profiles/*.yaml
        profiles_dir = safe_root / "profiles"
        for profile_path in _find_yaml_files(profiles_dir, recursive=False):
            try:
                resolve_safe_path(safe_root, profile_path)
                loaded.profile_records.append(
                    self.load_profile_file(profile_path, base_dir=safe_root, strict=strict)
                )
            except (YAMLLoadError, ValidationError, ValueError) as exc:
                loaded.load_errors.append(
                    CatalogLoadErrorRecord(
                        file_path=str(profile_path),
                        message=str(exc),
                        error_type=type(exc).__name__,
                    )
                )
                if strict:
                    raise

        # 4. Load rules/**/*.yaml
        rules_dir = safe_root / "rules"
        for rule_path in _find_yaml_files(rules_dir, recursive=True):
            try:
                resolve_safe_path(safe_root, rule_path)
                loaded.rule_records.append(
                    self.load_rule_file(rule_path, base_dir=safe_root, strict=strict)
                )
            except (YAMLLoadError, ValidationError, ValueError) as exc:
                loaded.load_errors.append(
                    CatalogLoadErrorRecord(
                        file_path=str(rule_path),
                        message=str(exc),
                        error_type=type(exc).__name__,
                    )
                )
                if strict:
                    raise

        return loaded

    def load_catalog(
        self,
        benchmarks_root: str | Path,
        *,
        strict: bool = False,
    ) -> LoadedCatalog:
        """Discover and load all benchmark release directories under ``benchmarks_root``."""
        root_resolved = Path(benchmarks_root).resolve(strict=False)
        if not root_resolved.exists() or not root_resolved.is_dir():
            raise FileNotFoundError(f"Benchmarks root directory not found: {root_resolved}")

        catalog = LoadedCatalog(root_dir=root_resolved)
        discovered_dirs: set[Path] = set()
        for marker in ("metadata.yaml", "metadata.yml", "manifest.yaml", "manifest.yml"):
            for path in root_resolved.rglob(marker):
                if path.is_file():
                    try:
                        safe_dir = resolve_safe_path(root_resolved, path.parent)
                        discovered_dirs.add(safe_dir)
                    except ValueError as exc:
                        catalog.load_errors.append(
                            CatalogLoadErrorRecord(
                                file_path=str(path),
                                message=str(exc),
                                error_type=type(exc).__name__,
                            )
                        )
                        if strict:
                            raise

        # Also support benchmark dirs that only have a rules/ folder (e.g., negative fixtures)
        for rules_dir in root_resolved.rglob("rules"):
            if rules_dir.is_dir():
                try:
                    safe_dir = resolve_safe_path(root_resolved, rules_dir.parent)
                    discovered_dirs.add(safe_dir)
                except ValueError as exc:
                    catalog.load_errors.append(
                        CatalogLoadErrorRecord(
                            file_path=str(rules_dir),
                            message=str(exc),
                            error_type=type(exc).__name__,
                        )
                    )
                    if strict:
                        raise

        for bm_dir in sorted(discovered_dirs):
            catalog.benchmarks.append(
                self.load_benchmark_dir(bm_dir, base_dir=root_resolved, strict=strict)
            )
        return catalog
