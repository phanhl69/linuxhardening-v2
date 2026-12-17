"""Safe catalog rule and benchmark package importers (Sections 11, 13.5)."""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from cis_catalog.loaders.catalog_loader import CatalogLoader
from cis_catalog.loaders.yaml_loader import (
    PathTraversalError,
    YAMLLoadError,
    load_yaml_file,
    resolve_safe_path,
)
from cis_catalog.models.benchmark import BenchmarkMetadata
from cis_catalog.models.rule import Rule
from cis_catalog.validators.catalog_validator import CatalogValidator
from cis_catalog.validators.schema_validator import SchemaValidator, ValidationIssue

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class CatalogImportError(ValueError):
    """Raised when an imported rule or benchmark package fails safety or schema validation."""

    def __init__(self, message: str, *, issues: list[ValidationIssue] | None = None) -> None:
        self.issues: list[ValidationIssue] = issues or []
        super().__init__(message)


def _resolve_untrusted_source_path(
    source_path: str | Path,
    source_base_dir: str | Path | None = None,
) -> Path:
    """Resolve an input file or directory path while blocking traversal and symlink escapes."""
    raw_str = str(source_path)
    if "\x00" in raw_str:
        raise PathTraversalError("Null byte detected in import source path")

    if source_base_dir is not None:
        return resolve_safe_path(source_base_dir, source_path)

    candidate = Path(source_path)
    if candidate.is_absolute():
        if ".." in candidate.parts:
            raise PathTraversalError(
                f"Path traversal '..' is not allowed in source path: {raw_str}"
            )
        parent_resolved = candidate.parent.resolve(strict=False)
        return resolve_safe_path(parent_resolved, candidate.name)

    return resolve_safe_path(Path.cwd(), candidate)


def _validate_safe_segment(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned or cleaned in {".", ".."} or not _SAFE_SEGMENT_RE.match(cleaned):
        raise CatalogImportError(
            f"Unsafe path component in {field_name}: {value!r}"
        )
    return cleaned


def _load_target_context(
    safe_target_root: Path,
) -> tuple[BenchmarkMetadata | None, set[str] | None]:
    """Load optional metadata and profile identifiers from an existing benchmark directory."""
    metadata: BenchmarkMetadata | None = None
    known_profiles: set[str] = set()

    for candidate in ("metadata.yaml", "metadata.yml"):
        meta_path = resolve_safe_path(safe_target_root, candidate)
        if meta_path.exists() and meta_path.is_file():
            raw_meta = load_yaml_file(meta_path, base_dir=safe_target_root)
            if isinstance(raw_meta, dict):
                metadata = BenchmarkMetadata.model_validate(raw_meta)
                known_profiles.update(metadata.profiles)
            break

    profiles_dir = resolve_safe_path(safe_target_root, "profiles")
    if profiles_dir.exists() and profiles_dir.is_dir():
        loader = CatalogLoader()
        for prof_file in sorted(profiles_dir.iterdir()):
            if prof_file.is_file() and prof_file.suffix.lower() in {".yaml", ".yml"}:
                rec = loader.load_profile_file(prof_file, base_dir=safe_target_root, strict=False)
                if rec.profile is not None:
                    known_profiles.add(rec.profile.profile_id)
                    if rec.profile.name:
                        known_profiles.add(rec.profile.name)
                    if rec.profile.title:
                        known_profiles.add(rec.profile.title)

    return metadata, (known_profiles if known_profiles else None)


def import_rule_file(
    source_path: str | Path,
    target_benchmark_dir: str | Path,
    overwrite: bool = False,
    schemas_dir: str | Path | None = None,
    *,
    source_base_dir: str | Path | None = None,
) -> Path:
    """Safely validate and import a single rule YAML file into ``target_benchmark_dir``.

    Validates with ``StrictSafeLoader``, ``SchemaValidator``, Pydantic ``Rule``, and
    ``CatalogValidator`` before writing any file to disk.
    """
    safe_source = _resolve_untrusted_source_path(source_path, source_base_dir=source_base_dir)
    if not safe_source.exists():
        raise FileNotFoundError(f"Source rule file not found: {safe_source}")
    if not safe_source.is_file():
        raise CatalogImportError(f"Source rule path is not a regular file: {safe_source}")

    raw_data = load_yaml_file(safe_source, base_dir=safe_source.parent)
    if not isinstance(raw_data, dict):
        raise CatalogImportError(
            f"Rule file must contain a top-level YAML mapping, got {type(raw_data).__name__}"
        )

    # 1. JSON Schema validation (if schemas_dir provides rule.schema.json)
    schema_validator = SchemaValidator(schemas_dir)
    if schema_validator.has_schema("rule"):
        schema_issues = schema_validator.validate_data(
            raw_data,
            schema_kind="rule",
            file_path=str(safe_source),
        )
        if schema_issues:
            summary = "; ".join(f"{i.field_path}: {i.message}" for i in schema_issues[:5])
            raise CatalogImportError(
                f"Rule schema validation failed: {summary}",
                issues=schema_issues,
            )

    # 2. Pydantic model validation
    try:
        rule = Rule.model_validate(raw_data)
    except ValidationError as exc:
        raise CatalogImportError(f"Rule model validation failed: {exc}") from exc

    # 3. Semantic catalog validation against target benchmark context (if present)
    safe_target_root = Path(target_benchmark_dir).resolve(strict=False)
    metadata, known_profiles = (
        _load_target_context(safe_target_root) if safe_target_root.exists() else (None, None)
    )
    catalog_validator = CatalogValidator(schemas_dir=schemas_dir)
    _, _, semantic_issues = catalog_validator._validate_single_rule_data(
        raw_data,
        file_path=str(safe_source),
        metadata=metadata,
        known_profiles=known_profiles,
    )
    semantic_errors = [i for i in semantic_issues if i.severity == "error"]
    if semantic_errors:
        summary = "; ".join(f"[{i.code}] {i.message}" for i in semantic_errors[:5])
        raise CatalogImportError(
            f"Rule semantic validation failed: {summary}",
            issues=semantic_errors,
        )

    # 4. Safe destination resolution inside target_benchmark_dir
    safe_section = _validate_safe_segment(rule.section_id, "section_id")
    safe_cis_slug = _validate_safe_segment(rule.cis_id.replace(".", "_"), "cis_id")
    rel_dest = Path("rules") / f"section_{safe_section}" / f"{safe_cis_slug}.yaml"
    dest_path = resolve_safe_path(safe_target_root, rel_dest)

    if dest_path.exists() and not overwrite:
        raise FileExistsError(
            f"Target rule file already exists (pass overwrite=True to replace): {dest_path}"
        )

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    rendered = yaml.safe_dump(raw_data, sort_keys=False, allow_unicode=True)
    dest_path.write_text(rendered, encoding="utf-8")
    return dest_path


def import_benchmark_package(
    source_dir: str | Path,
    target_benchmarks_root: str | Path,
    schemas_dir: str | Path | None = None,
    overwrite: bool = False,
    *,
    source_base_dir: str | Path | None = None,
) -> Path:
    """Safely validate and import an entire benchmark directory into ``target_benchmarks_root``.

    Validates all YAML inputs (``StrictSafeLoader``), schemas, ``BenchmarkMetadata``,
    profiles, and rules BEFORE creating or modifying any files in ``target_benchmarks_root``.
    """
    safe_source_dir = _resolve_untrusted_source_path(
        source_dir, source_base_dir=source_base_dir
    )
    if not safe_source_dir.exists() or not safe_source_dir.is_dir():
        raise FileNotFoundError(f"Source benchmark directory not found: {safe_source_dir}")

    # Verify all candidate files inside source_dir do not escape via symlinks, and parse YAML safely
    yaml_files: list[Path] = []
    for item in sorted(safe_source_dir.rglob("*")):
        safe_item = resolve_safe_path(safe_source_dir, item)
        if safe_item.is_file() and safe_item.suffix.lower() in {".yaml", ".yml"}:
            # StrictSafeLoader check on every YAML file (including mappings/, profiles/, etc.)
            parsed = load_yaml_file(safe_item, base_dir=safe_source_dir)
            if not isinstance(parsed, dict):
                raise CatalogImportError(
                    f"YAML artifact must have a top-level mapping: {safe_item}"
                )
            yaml_files.append(safe_item)

    # Load and validate benchmark structure, schemas, metadata, profiles, and rules
    loader = CatalogLoader()
    try:
        loaded = loader.load_benchmark_dir(
            safe_source_dir, base_dir=safe_source_dir.parent, strict=False
        )
    except YAMLLoadError as exc:
        raise CatalogImportError(f"Failed to load benchmark package safely: {exc}") from exc

    if loaded.load_errors:
        details = "; ".join(f"{e.file_path}: {e.message}" for e in loaded.load_errors[:5])
        raise CatalogImportError(f"Benchmark package has YAML/model load errors: {details}")

    if loaded.metadata is None:
        raise CatalogImportError(
            "Benchmark package must include a valid metadata.yaml file"
        )

    validator = CatalogValidator(schemas_dir=schemas_dir)
    report = validator.validate_benchmark(loaded)
    if not report.valid:
        summary = "; ".join(f"[{i.code}] {i.file_path}: {i.message}" for i in report.errors[:5])
        raise CatalogImportError(
            f"Benchmark package validation failed with {len(report.errors)} error(s): {summary}",
            issues=report.errors,
        )

    # Resolve safe target path under target_benchmarks_root
    safe_root = Path(target_benchmarks_root).resolve(strict=False)
    distro = _validate_safe_segment(loaded.metadata.os_distribution, "os_distribution")
    os_ver = _validate_safe_segment(loaded.metadata.os_version, "os_version")
    bm_ver = _validate_safe_segment(loaded.metadata.benchmark_version, "benchmark_version")
    target_bm_dir = resolve_safe_path(safe_root, Path(distro) / os_ver / bm_ver)

    if target_bm_dir.exists() and any(target_bm_dir.iterdir()) and not overwrite:
        raise FileExistsError(
            f"Target benchmark directory already exists and is non-empty: {target_bm_dir}"
        )

    # Write validated YAML artifacts after all checks pass
    for src_file in yaml_files:
        rel_path = src_file.relative_to(safe_source_dir)
        dest_file = resolve_safe_path(target_bm_dir, rel_path)
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        dest_file.write_text(src_file.read_text(encoding="utf-8"), encoding="utf-8")

    return target_bm_dir
