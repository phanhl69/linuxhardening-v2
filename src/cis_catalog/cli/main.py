"""Command-line interface for managing the CIS Benchmark Master Rule Catalog (Section 11)."""

from __future__ import annotations

import json
import os
from enum import Enum
from pathlib import Path
from typing import Any

import click
from rich.console import Console
from rich.table import Table

from cis_catalog.exporters import SUPPORTED_EXPORT_FORMATS, export_payload, export_rules
from cis_catalog.loaders.catalog_loader import CatalogLoader
from cis_catalog.loaders.yaml_loader import PathTraversalError, YAMLLoadError, load_yaml_file
from cis_catalog.models.enums import (
    AssessmentType,
    ImplementationStatus,
    Severity,
    VerificationStatus,
)
from cis_catalog.models.rule import Rule
from cis_catalog.registry.benchmark_registry import BenchmarkEntry, BenchmarkRegistry
from cis_catalog.registry.profile_resolver import ProfileResolutionError, ProfileResolver
from cis_catalog.registry.version_manager import BenchmarkDiffReport
from cis_catalog.reporting import (
    CoverageAnalyzer,
    DiffReporter,
    OfficialBaselineInput,
    StatisticsAnalyzer,
    ValidationReporter,
)
from cis_catalog.validators.catalog_validator import CatalogValidator
from cis_catalog.validators.schema_validator import ValidationReport

_ALL_EXPORT_FORMATS = ("table", *SUPPORTED_EXPORT_FORMATS)


class _ExitCodeError(click.ClickException):
    """ClickException carrying a specific non-zero exit code."""

    def __init__(self, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.exit_code = exit_code  # type: ignore[misc]


def _default_catalog_root() -> str:
    return os.environ.get("CIS_CATALOG_ROOT") or "benchmarks"


def _default_schemas_dir() -> str:
    return os.environ.get("CIS_SCHEMAS_DIR") or "schemas"


def _resolve_paths(
    ctx: click.Context,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> tuple[Path, Path | None]:
    obj = ctx.obj or {}
    raw_catalog = (
        catalog_root
        if catalog_root is not None
        else obj.get("catalog_root", _default_catalog_root())
    )
    catalog_path = Path(raw_catalog).resolve(strict=False)

    explicit_schemas = schemas_dir if schemas_dir is not None else obj.get("explicit_schemas_dir")
    if explicit_schemas is not None:
        schemas_path = Path(explicit_schemas).resolve(strict=False)
        if not schemas_path.exists() or not schemas_path.is_dir():
            raise _ExitCodeError(f"Schemas directory not found: {schemas_path}", exit_code=2)
        return catalog_path, schemas_path

    default_schemas = Path(_default_schemas_dir()).resolve(strict=False)
    return catalog_path, (default_schemas if default_schemas.is_dir() else None)


def _normalize_enum(value: str | None, enum_cls: type[Enum], option_name: str) -> str | None:
    if value is None:
        return None
    val_clean = value.strip()
    for member in enum_cls:
        if member.value.lower() == val_clean.lower():
            return str(member.value)
    allowed = ", ".join(member.value for member in enum_cls)
    raise click.BadParameter(
        f"Invalid value {value!r} for {option_name}. Allowed: {allowed}",
        param_hint=option_name,
    )


def _load_registry(catalog_root: Path) -> BenchmarkRegistry:
    if not catalog_root.exists() or not catalog_root.is_dir():
        raise _ExitCodeError(f"Catalog root directory not found: {catalog_root}", exit_code=2)
    try:
        return BenchmarkRegistry.from_directory(catalog_root)
    except (YAMLLoadError, ValueError, OSError) as exc:
        raise _ExitCodeError(
            f"Failed to load catalog from {catalog_root}: {exc}", exit_code=1
        ) from exc


def _select_benchmarks(
    registry: BenchmarkRegistry,
    *,
    os_distribution: str | None = None,
    os_version: str | None = None,
    benchmark_version: str | None = None,
) -> list[BenchmarkEntry]:
    entries = registry.list_benchmarks(os_distribution=os_distribution, os_version=os_version)
    if benchmark_version is not None:
        entries = [e for e in entries if e.benchmark_version == benchmark_version]
    return entries


def _filter_rules(
    registry: BenchmarkRegistry,
    *,
    os_distribution: str | None = None,
    os_version: str | None = None,
    benchmark_version: str | None = None,
    section_id: str | None = None,
    profile: str | None = None,
    severity: str | None = None,
    assessment_type: str | None = None,
    verification_status: str | None = None,
    implementation_status: str | None = None,
    tag: str | None = None,
    search: str | None = None,
) -> list[Rule]:
    sev = _normalize_enum(severity, Severity, "--severity")
    assess = _normalize_enum(assessment_type, AssessmentType, "--assessment-type")
    verif = _normalize_enum(verification_status, VerificationStatus, "--verification-status")
    impl = _normalize_enum(implementation_status, ImplementationStatus, "--implementation-status")

    resolved_profile_uids: set[str] | None = None
    fallback_profile_token: str | None = profile
    if profile is not None:
        resolver = ProfileResolver()
        matching_entries = _select_benchmarks(
            registry,
            os_distribution=os_distribution,
            os_version=os_version,
            benchmark_version=benchmark_version,
        )
        matched_uids: set[str] = set()
        any_resolved = False
        for entry in matching_entries:
            try:
                resolved = resolver.resolve(entry, profile)
                matched_uids.update(resolved.rule_uids)
                any_resolved = True
            except ProfileResolutionError:
                continue
        if any_resolved:
            resolved_profile_uids = matched_uids
            fallback_profile_token = None

    rules = registry.list_rules(
        os_distribution=os_distribution,
        os_version=os_version,
        benchmark_version=benchmark_version,
        section_id=section_id,
        profile=fallback_profile_token,
        severity=sev,
        assessment_type=assess,
        verification_status=verif,
        implementation_status=impl,
        tag=tag,
        search=search,
    )
    if resolved_profile_uids is not None:
        rules = [r for r in rules if r.rule_uid in resolved_profile_uids]
    return rules


def _make_console() -> Console:
    return Console(soft_wrap=True)


def _echo_text(text: str) -> None:
    click.echo(text, nl=not text.endswith("\n"))


def _common_catalog_options(fn: Any) -> Any:
    fn = click.option(
        "--schemas-dir",
        type=click.Path(file_okay=False, resolve_path=False),
        default=None,
        help="Path to JSON Schema directory (default: ./schemas or CIS_SCHEMAS_DIR).",
    )(fn)
    fn = click.option(
        "--catalog-root",
        type=click.Path(file_okay=False, resolve_path=False),
        default=None,
        help="Path to benchmarks root directory (default: ./benchmarks or CIS_CATALOG_ROOT).",
    )(fn)
    return fn


def _rule_filter_options(fn: Any) -> Any:
    options = [
        click.option(
            "--os",
            "os_distribution",
            default=None,
            help="Filter by OS distribution (e.g. ubuntu).",
        ),
        click.option("--os-version", default=None, help="Filter by OS version (e.g. 24.04)."),
        click.option(
            "--benchmark-version",
            default=None,
            help="Filter by Benchmark version (e.g. 2.0.0).",
        ),
        click.option(
            "--section",
            "section_id",
            default=None,
            help="Filter by section ID (e.g. 1).",
        ),
        click.option("--profile", default=None, help="Filter by profile ID or name."),
        click.option(
            "--severity",
            default=None,
            help="Filter by severity (Critical, High, Medium, Low, Informational, Unrated).",
        ),
        click.option(
            "--assessment-type",
            default=None,
            help="Filter by assessment type (Automated, Manual, Hybrid).",
        ),
        click.option("--verification-status", default=None, help="Filter by verification status."),
        click.option(
            "--implementation-status",
            default=None,
            help="Filter by implementation status.",
        ),
        click.option("--tag", default=None, help="Filter by rule tag."),
    ]
    for opt in reversed(options):
        fn = opt(fn)
    return fn


def _render_rules_table(rules: list[Rule]) -> None:
    console = _make_console()
    if not rules:
        console.print("No rules matched the specified criteria.")
        return
    table = Table(title=f"CIS Benchmark Rules ({len(rules)})")
    table.add_column("CIS ID", style="bold cyan", no_wrap=True)
    table.add_column("Rule UID", style="dim")
    table.add_column("Title")
    table.add_column("Severity", no_wrap=True)
    table.add_column("Assessment", no_wrap=True)
    table.add_column("Verification", no_wrap=True)
    table.add_column("Implementation", no_wrap=True)
    for r in rules:
        table.add_row(
            r.cis_id,
            r.rule_uid,
            r.title,
            r.severity.value,
            r.assessment_type.value,
            r.verification_status.value,
            r.implementation_status.value,
        )
    console.print(table)


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "--catalog-root",
    type=click.Path(file_okay=False, resolve_path=False),
    default=_default_catalog_root,
    show_default=True,
    help="Path to benchmarks root directory (or set CIS_CATALOG_ROOT).",
)
@click.option(
    "--schemas-dir",
    type=click.Path(file_okay=False, resolve_path=False),
    default=None,
    help="Path to JSON Schema directory (default: ./schemas or CIS_SCHEMAS_DIR).",
)
@click.pass_context
def cli(ctx: click.Context, catalog_root: str, schemas_dir: str | None) -> None:
    """CIS Benchmark Master Rule Catalog management CLI (read-only catalog operations)."""
    ctx.ensure_object(dict)
    ctx.obj["catalog_root"] = catalog_root
    ctx.obj["explicit_schemas_dir"] = schemas_dir


@cli.command("list-benchmarks")
@click.option("--os", "os_distribution", default=None, help="Filter by OS distribution.")
@click.option("--os-version", default=None, help="Filter by OS version.")
@click.option(
    "--format",
    "fmt",
    type=click.Choice(_ALL_EXPORT_FORMATS, case_sensitive=False),
    default="table",
    show_default=True,
    help="Output format.",
)
@_common_catalog_options
@click.pass_context
def list_benchmarks_cmd(
    ctx: click.Context,
    os_distribution: str | None,
    os_version: str | None,
    fmt: str,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> None:
    """List indexed CIS Benchmark releases in the catalog."""
    cat_root, _ = _resolve_paths(ctx, catalog_root, schemas_dir)
    registry = _load_registry(cat_root)
    entries = _select_benchmarks(
        registry, os_distribution=os_distribution, os_version=os_version
    )
    rows: list[dict[str, Any]] = [
        {
            "benchmark_id": e.benchmark_id,
            "benchmark_version": e.benchmark_version,
            "os_distribution": e.os_distribution,
            "os_version": e.os_version,
            "title": e.metadata.title if e.metadata else e.benchmark_id,
            "total_rules": len(e.rules),
            "profiles": sorted(e.profiles.keys())
            or (list(e.metadata.profiles) if e.metadata else []),
            "verification_status": (
                e.metadata.verification_status.value if e.metadata else "UNVERIFIED"
            ),
        }
        for e in entries
    ]

    fmt_lower = fmt.lower()
    if fmt_lower != "table":
        _echo_text(export_payload(rows, fmt_lower))
        return

    console = _make_console()
    if not rows:
        console.print("No benchmarks found.")
        return
    table = Table(title=f"CIS Benchmarks ({len(rows)})")
    table.add_column("Benchmark ID", style="bold cyan")
    table.add_column("Version", no_wrap=True)
    table.add_column("OS", no_wrap=True)
    table.add_column("Rules", justify="right")
    table.add_column("Verification", no_wrap=True)
    table.add_column("Profiles")
    for row in rows:
        table.add_row(
            str(row["benchmark_id"]),
            str(row["benchmark_version"]),
            f"{row['os_distribution']} {row['os_version']}",
            str(row["total_rules"]),
            str(row["verification_status"]),
            ", ".join(row["profiles"]),
        )
    console.print(table)


@cli.command("list-profiles")
@click.option("--os", "os_distribution", default=None, help="Filter by OS distribution.")
@click.option("--os-version", default=None, help="Filter by OS version.")
@click.option("--benchmark-version", default=None, help="Filter by Benchmark version.")
@click.option(
    "--format",
    "fmt",
    type=click.Choice(_ALL_EXPORT_FORMATS, case_sensitive=False),
    default="table",
    show_default=True,
    help="Output format.",
)
@_common_catalog_options
@click.pass_context
def list_profiles_cmd(
    ctx: click.Context,
    os_distribution: str | None,
    os_version: str | None,
    benchmark_version: str | None,
    fmt: str,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> None:
    """List profiles and resolved rule counts across benchmarks."""
    cat_root, _ = _resolve_paths(ctx, catalog_root, schemas_dir)
    registry = _load_registry(cat_root)
    entries = _select_benchmarks(
        registry,
        os_distribution=os_distribution,
        os_version=os_version,
        benchmark_version=benchmark_version,
    )
    resolver = ProfileResolver()
    rows: list[dict[str, Any]] = []
    for entry in entries:
        profile_ids = list(entry.profiles.keys())
        if not profile_ids and entry.metadata:
            profile_ids = list(entry.metadata.profiles)
        for pid in profile_ids:
            prof_def = entry.profiles.get(pid)
            try:
                resolved = resolver.resolve(entry, pid)
                rule_count = len(resolved.rule_uids)
                chain = resolved.inheritance_chain
            except ProfileResolutionError:
                rule_count = 0
                chain = []
            rows.append(
                {
                    "benchmark_id": entry.benchmark_id,
                    "benchmark_version": entry.benchmark_version,
                    "os": f"{entry.os_distribution} {entry.os_version}",
                    "profile_id": pid,
                    "title": prof_def.title if prof_def and prof_def.title else pid,
                    "level": prof_def.level if prof_def else "",
                    "target_environment": prof_def.target_environment if prof_def else "",
                    "inherits_from": chain,
                    "rule_count": rule_count,
                }
            )

    fmt_lower = fmt.lower()
    if fmt_lower != "table":
        _echo_text(export_payload(rows, fmt_lower))
        return

    console = _make_console()
    if not rows:
        console.print("No profiles found.")
        return
    table = Table(title=f"Benchmark Profiles ({len(rows)})")
    table.add_column("Benchmark", style="bold cyan")
    table.add_column("Version", no_wrap=True)
    table.add_column("Profile ID", style="green")
    table.add_column("Title")
    table.add_column("Level", justify="right")
    table.add_column("Rules", justify="right")
    for row in rows:
        table.add_row(
            str(row["benchmark_id"]),
            str(row["benchmark_version"]),
            str(row["profile_id"]),
            str(row["title"]),
            str(row["level"]),
            str(row["rule_count"]),
        )
    console.print(table)


@cli.command("list-rules")
@_rule_filter_options
@click.option(
    "--format",
    "fmt",
    type=click.Choice(_ALL_EXPORT_FORMATS, case_sensitive=False),
    default="table",
    show_default=True,
    help="Output format.",
)
@_common_catalog_options
@click.pass_context
def list_rules_cmd(
    ctx: click.Context,
    os_distribution: str | None,
    os_version: str | None,
    benchmark_version: str | None,
    section_id: str | None,
    profile: str | None,
    severity: str | None,
    assessment_type: str | None,
    verification_status: str | None,
    implementation_status: str | None,
    tag: str | None,
    fmt: str,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> None:
    """List catalog rules matching optional filters."""
    cat_root, _ = _resolve_paths(ctx, catalog_root, schemas_dir)
    registry = _load_registry(cat_root)
    rules = _filter_rules(
        registry,
        os_distribution=os_distribution,
        os_version=os_version,
        benchmark_version=benchmark_version,
        section_id=section_id,
        profile=profile,
        severity=severity,
        assessment_type=assessment_type,
        verification_status=verification_status,
        implementation_status=implementation_status,
        tag=tag,
    )
    fmt_lower = fmt.lower()
    if fmt_lower != "table":
        _echo_text(export_rules(rules, fmt_lower))
        return
    _render_rules_table(rules)


@cli.command("show-rule")
@click.argument("rule_uid_or_cis_id")
@click.option("--os", "os_distribution", default=None, help="Filter by OS distribution.")
@click.option("--os-version", default=None, help="Filter by OS version.")
@click.option("--benchmark-version", default=None, help="Filter by Benchmark version.")
@click.option(
    "--format",
    "fmt",
    type=click.Choice(["table", "json", "yaml", "markdown"], case_sensitive=False),
    default="table",
    show_default=True,
    help="Output format.",
)
@_common_catalog_options
@click.pass_context
def show_rule_cmd(
    ctx: click.Context,
    rule_uid_or_cis_id: str,
    os_distribution: str | None,
    os_version: str | None,
    benchmark_version: str | None,
    fmt: str,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> None:
    """Show detailed metadata for a rule by ``rule_uid`` or ``cis_id``."""
    cat_root, _ = _resolve_paths(ctx, catalog_root, schemas_dir)
    registry = _load_registry(cat_root)
    candidates = registry.list_rules(
        os_distribution=os_distribution,
        os_version=os_version,
        benchmark_version=benchmark_version,
    )
    exact_uid = [r for r in candidates if r.rule_uid == rule_uid_or_cis_id]
    matches = exact_uid if exact_uid else [r for r in candidates if r.cis_id == rule_uid_or_cis_id]

    if not matches:
        raise _ExitCodeError(
            f"Rule {rule_uid_or_cis_id!r} not found in catalog.",
            exit_code=2,
        )
    if len(matches) > 1:
        uids = ", ".join(r.rule_uid for r in matches)
        raise _ExitCodeError(
            f"Multiple rules match {rule_uid_or_cis_id!r} ({uids}); "
            "specify --benchmark-version or the exact rule_uid.",
            exit_code=2,
        )

    rule = matches[0]
    fmt_lower = fmt.lower()
    if fmt_lower != "table":
        _echo_text(export_payload(rule, fmt_lower))
        return

    console = _make_console()
    table = Table(title=f"Rule {rule.cis_id}: {rule.title}", show_header=True)
    table.add_column("Field", style="bold cyan", no_wrap=True)
    table.add_column("Value")
    details = [
        ("rule_uid", rule.rule_uid),
        ("cis_id", rule.cis_id),
        ("benchmark", f"{rule.benchmark_id} v{rule.benchmark_version}"),
        ("os", f"{rule.os_distribution} {rule.os_version}"),
        ("section / subsection", f"{rule.section_id} / {rule.subsection_id}"),
        ("profiles", ", ".join(rule.profiles)),
        ("severity", f"{rule.severity.value} ({rule.severity_source.value})"),
        ("assessment_type", rule.assessment_type.value),
        ("verification_status", rule.verification_status.value),
        ("implementation_status", rule.implementation_status.value),
        ("audit_method", rule.audit_method),
        ("collector_type", rule.collector_type),
        ("evaluation_operator", rule.evaluation_operator.value),
        ("remediation_type", str(rule.remediation_type)),
        ("change_risk", rule.change_risk.value),
        ("tags", ", ".join(rule.tags)),
        ("description", rule.description),
        ("rationale", rule.rationale),
        ("remediation_summary", rule.remediation_summary),
        ("source_location", rule.source_location),
        ("source_license", rule.source_license),
    ]
    for field_name, val in details:
        table.add_row(field_name, val)
    console.print(table)


@cli.command("search")
@click.argument("query")
@_rule_filter_options
@click.option(
    "--format",
    "fmt",
    type=click.Choice(_ALL_EXPORT_FORMATS, case_sensitive=False),
    default="table",
    show_default=True,
    help="Output format.",
)
@_common_catalog_options
@click.pass_context
def search_cmd(
    ctx: click.Context,
    query: str,
    os_distribution: str | None,
    os_version: str | None,
    benchmark_version: str | None,
    section_id: str | None,
    profile: str | None,
    severity: str | None,
    assessment_type: str | None,
    verification_status: str | None,
    implementation_status: str | None,
    tag: str | None,
    fmt: str,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> None:
    """Search rules by keyword across UID, CIS ID, title, description, and tags."""
    cat_root, _ = _resolve_paths(ctx, catalog_root, schemas_dir)
    registry = _load_registry(cat_root)
    rules = _filter_rules(
        registry,
        os_distribution=os_distribution,
        os_version=os_version,
        benchmark_version=benchmark_version,
        section_id=section_id,
        profile=profile,
        severity=severity,
        assessment_type=assessment_type,
        verification_status=verification_status,
        implementation_status=implementation_status,
        tag=tag,
        search=query,
    )
    fmt_lower = fmt.lower()
    if fmt_lower != "table":
        _echo_text(export_rules(rules, fmt_lower))
        return
    _render_rules_table(rules)


@cli.command("validate")
@click.option(
    "--path",
    "target_path",
    type=click.Path(resolve_path=False),
    default=None,
    help="Path to benchmark directory or catalog root (defaults to --catalog-root).",
)
@click.option(
    "--release",
    is_flag=True,
    default=False,
    help=(
        "Enforce full release acceptance: require manifest.yaml/yml with COMPLETE status, "
        "SHA-256 checksums, two-way section/profile parity, and official approval rules."
    ),
)
@click.option(
    "--strict-official",
    is_flag=True,
    default=False,
    help=(
        "Explicitly assert strict official verification for APPROVED rules "
        "(enforced by default per catalog policy)."
    ),
)
@click.option(
    "--allow-reference-approved",
    is_flag=True,
    default=False,
    help=(
        "Legacy compatibility mode: allow REFERENCE_VERIFIED rules to carry "
        "implementation_status=APPROVED without OFFICIALLY_VERIFIED."
    ),
)
@click.option(
    "--format",
    "fmt",
    type=click.Choice(["table", "json", "markdown"], case_sensitive=False),
    default="table",
    show_default=True,
    help="Output format.",
)
@_common_catalog_options
@click.pass_context
def validate_cmd(
    ctx: click.Context,
    target_path: str | None,
    release: bool,
    strict_official: bool,
    allow_reference_approved: bool,
    fmt: str,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> None:
    """Validate JSON schemas, metadata, profiles, dependencies, and catalog invariants."""
    if (strict_official or release) and allow_reference_approved:
        raise _ExitCodeError(
            "Cannot combine --strict-official/--release with --allow-reference-approved.",
            exit_code=2,
        )
    cat_root, schemas_path = _resolve_paths(ctx, catalog_root, schemas_dir)
    target = Path(target_path).resolve(strict=False) if target_path is not None else cat_root
    if not target.exists():
        raise _ExitCodeError(f"Validation target path not found: {target}", exit_code=2)

    require_official = True if (strict_official or release) else not allow_reference_approved
    validator = CatalogValidator(
        schemas_dir=schemas_path,
        require_official_verification_for_approved=require_official,
        require_complete_manifest=release,
    )
    try:
        report: ValidationReport = validator.validate_path(target)
    except (YAMLLoadError, ValueError, OSError) as exc:
        raise _ExitCodeError(f"Validation execution failed: {exc}", exit_code=1) from exc

    reporter = ValidationReporter()
    fmt_lower = fmt.lower()
    if fmt_lower == "json":
        _echo_text(reporter.to_json(report) + "\n")
    elif fmt_lower == "markdown":
        _echo_text(reporter.to_markdown(report, title=f"Validation Report: {target.name}"))
    else:
        console = _make_console()
        status_text = "[green]PASSED[/green]" if report.valid else "[red]FAILED[/red]"
        console.print(
            f"Validation: {status_text} | Files: {report.checked_files} | "
            f"Rules: {report.checked_rules} | Errors: {len(report.errors)} | "
            f"Warnings: {len(report.warnings)}"
        )
        if report.issues:
            table = Table(title="Validation Issues")
            table.add_column("Severity", no_wrap=True)
            table.add_column("Code", no_wrap=True)
            table.add_column("Rule UID")
            table.add_column("File / Field")
            table.add_column("Message")
            for issue in report.issues[:50]:
                loc = issue.file_path
                if issue.field_path:
                    loc = f"{loc}:{issue.field_path}" if loc else issue.field_path
                table.add_row(
                    issue.severity,
                    issue.code,
                    issue.rule_uid or "-",
                    loc or "-",
                    issue.message,
                )
            console.print(table)

    if not report.valid:
        ctx.exit(1)


@cli.command("coverage")
@click.option("--os", "os_distribution", default=None, help="Filter by OS distribution.")
@click.option("--os-version", default=None, help="Filter by OS version.")
@click.option("--benchmark-version", default=None, help="Filter by Benchmark version.")
@click.option(
    "--official-baseline",
    "official_baseline_path",
    type=click.Path(exists=False, resolve_path=False),
    default=None,
    help=(
        "Optional local YAML/JSON file containing user-supplied official CIS baseline "
        "metadata and ID list."
    ),
)
@click.option(
    "--format",
    "fmt",
    type=click.Choice(["table", "markdown", "json"], case_sensitive=False),
    default="table",
    show_default=True,
    help="Output format.",
)
@_common_catalog_options
@click.pass_context
def coverage_cmd(
    ctx: click.Context,
    os_distribution: str | None,
    os_version: str | None,
    benchmark_version: str | None,
    official_baseline_path: str | None,
    fmt: str,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> None:
    """Analyze multi-dimensional catalog and profile coverage (Section 14)."""
    cat_root, schemas_path = _resolve_paths(ctx, catalog_root, schemas_dir)
    registry = _load_registry(cat_root)
    entries = _select_benchmarks(
        registry,
        os_distribution=os_distribution,
        os_version=os_version,
        benchmark_version=benchmark_version,
    )
    if not entries:
        raise _ExitCodeError("No matching benchmarks found for coverage analysis.", exit_code=2)

    baseline_obj: OfficialBaselineInput | None = None
    if official_baseline_path is not None:
        base_p = Path(official_baseline_path).resolve(strict=False)
        if not base_p.exists() or not base_p.is_file():
            raise _ExitCodeError(
                f"Official baseline file not found: {official_baseline_path}", exit_code=2
            )
        try:
            raw_baseline = load_yaml_file(base_p)
            if not isinstance(raw_baseline, dict):
                raise ValueError("Official baseline file must contain a YAML/JSON mapping")
            baseline_obj = OfficialBaselineInput.model_validate(raw_baseline)
        except (YAMLLoadError, ValueError, OSError) as exc:
            raise _ExitCodeError(f"Failed to load official baseline: {exc}", exit_code=1) from exc

    analyzer = CoverageAnalyzer()
    reports = [
        analyzer.analyze(entry, schemas_dir=schemas_path, official_baseline=baseline_obj)
        for entry in entries
    ]

    fmt_lower = fmt.lower()
    if fmt_lower == "json":
        if len(reports) == 1:
            _echo_text(reports[0].to_json() + "\n")
        else:
            _echo_text(json.dumps([r.to_dict() for r in reports], indent=2) + "\n")
        return

    if fmt_lower == "markdown":
        _echo_text("\n---\n\n".join(r.to_markdown().rstrip() for r in reports) + "\n")
        return

    console = _make_console()
    for rep in reports:
        d1 = rep.dimensions["official_benchmark_coverage"]
        details = rep.missing_rules_details
        official_str = (
            str(rep.total_official_recommendations)
            if rep.total_official_recommendations is not None
            else ("null (unavailable)" if baseline_obj is not None else "null (gated)")
        )
        official_cov_str = (
            f"{d1['percentage']}%"
            if d1["available"] and d1["percentage"] is not None
            else "N/A"
        )
        matched_str = (
            str(details.official_matched_count)
            if d1["available"] and details.official_matched_count is not None
            else "N/A"
        )
        missing_off_str = (
            str(details.missing_count_vs_official)
            if d1["available"] and details.missing_count_vs_official is not None
            else "N/A"
        )
        extra_off_str = str(len(details.official_extra_ids)) if d1["available"] else "N/A"
        summary_table = Table(
            title=(
                f"Coverage: {rep.benchmark_id} v{rep.benchmark_version} "
                f"({rep.os_distribution} {rep.os_version})"
            )
        )
        summary_table.add_column("Metric", style="bold cyan")
        summary_table.add_column("Value", justify="right")
        summary_table.add_row("Official Recommendations", official_str)
        summary_table.add_row("Official Benchmark Coverage", official_cov_str)
        summary_table.add_row(
            "Official ID Diff (Match / Miss / Extra)",
            f"{matched_str} / {missing_off_str} / {extra_off_str}",
        )
        summary_table.add_row("Official Coverage Reason", str(d1["notes"]))
        summary_table.add_row("Catalog Rules", str(rep.total_catalog_rules))
        summary_table.add_row("Officially Verified", str(rep.verified_rules))
        summary_table.add_row("Reference Verified", str(rep.reference_verified_rules))
        summary_table.add_row("Source Conflict", str(rep.rules_with_source_conflicts))
        summary_table.add_row("Unverified", str(rep.unverified_rules))
        summary_table.add_row(
            "Automated / Manual / Hybrid",
            f"{rep.automated_rules} / {rep.manual_rules} / {rep.hybrid_rules}",
        )
        summary_table.add_row("Rules With Tests", str(rep.rules_with_tests))
        summary_table.add_row("Rules Passing Tests", str(rep.rules_passing_tests))
        summary_table.add_row(
            "Awaiting Official Verification",
            str(rep.rules_awaiting_official_verification),
        )
        summary_table.add_row("Blocked by Licensing", str(rep.rules_blocked_by_licensing))
        console.print(summary_table)

        if rep.profile_coverage:
            prof_table = Table(title="Profile Coverage")
            prof_table.add_column("Profile ID", style="green")
            prof_table.add_column("Effective Rules", justify="right")
            prof_table.add_column("Automated", justify="right")
            prof_table.add_column("Manual", justify="right")
            prof_table.add_column("% of Catalog", justify="right")
            for p in rep.profile_coverage:
                prof_table.add_row(
                    p.profile_id,
                    str(p.effective_rules),
                    str(p.automated_rules),
                    str(p.manual_rules),
                    f"{p.percentage_of_catalog}%",
                )
            console.print(prof_table)


@cli.command("statistics")
@_rule_filter_options
@click.option(
    "--format",
    "fmt",
    type=click.Choice(_ALL_EXPORT_FORMATS, case_sensitive=False),
    default="table",
    show_default=True,
    help="Output format.",
)
@_common_catalog_options
@click.pass_context
def statistics_cmd(
    ctx: click.Context,
    os_distribution: str | None,
    os_version: str | None,
    benchmark_version: str | None,
    section_id: str | None,
    profile: str | None,
    severity: str | None,
    assessment_type: str | None,
    verification_status: str | None,
    implementation_status: str | None,
    tag: str | None,
    fmt: str,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> None:
    """Compute statistical breakdowns across the catalog or filtered rules."""
    cat_root, _ = _resolve_paths(ctx, catalog_root, schemas_dir)
    registry = _load_registry(cat_root)

    sev = _normalize_enum(severity, Severity, "--severity")
    assess = _normalize_enum(assessment_type, AssessmentType, "--assessment-type")
    verif = _normalize_enum(verification_status, VerificationStatus, "--verification-status")
    impl = _normalize_enum(implementation_status, ImplementationStatus, "--implementation-status")

    analyzer = StatisticsAnalyzer()
    if tag is not None:
        # Filter into an in-memory view when --tag is supplied alongside other filters
        matched_rules = _filter_rules(
            registry,
            os_distribution=os_distribution,
            os_version=os_version,
            benchmark_version=benchmark_version,
            section_id=section_id,
            profile=profile,
            severity=sev,
            assessment_type=assess,
            verification_status=verif,
            implementation_status=impl,
            tag=tag,
        )
        filtered_reg = BenchmarkRegistry()
        for entry in _select_benchmarks(
            registry,
            os_distribution=os_distribution,
            os_version=os_version,
            benchmark_version=benchmark_version,
        ):
            sub_rules = [
                r
                for r in matched_rules
                if (
                    r.benchmark_id == entry.benchmark_id
                    and r.benchmark_version == entry.benchmark_version
                )
            ]
            sub_entry = BenchmarkEntry(
                benchmark_id=entry.benchmark_id,
                benchmark_version=entry.benchmark_version,
                os_distribution=entry.os_distribution,
                os_version=entry.os_version,
                metadata=entry.metadata,
                manifest=entry.manifest,
                profiles=entry.profiles,
                rules_by_uid={r.rule_uid: r for r in sub_rules},
                rules_by_cis_id={r.cis_id: r for r in sub_rules},
            )
            filtered_reg._benchmarks[(entry.benchmark_id, entry.benchmark_version)] = sub_entry
            for r in sub_rules:
                filtered_reg._rules_by_uid[r.rule_uid] = r
        stats = analyzer.analyze(filtered_reg)
        stats.applied_filters["tag"] = tag
    else:
        stats = analyzer.analyze(
            registry,
            os_distribution=os_distribution,
            os_version=os_version,
            benchmark_version=benchmark_version,
            section_id=section_id,
            profile=profile,
            severity=sev,
            assessment_type=assess,
            verification_status=verif,
            implementation_status=impl,
        )

    fmt_lower = fmt.lower()
    if fmt_lower == "json":
        _echo_text(stats.to_json() + "\n")
        return
    if fmt_lower == "markdown":
        _echo_text(stats.to_markdown())
        return
    if fmt_lower in {"yaml", "csv"}:
        _echo_text(export_payload(stats.to_dict(), fmt_lower))
        return

    console = _make_console()
    summary = Table(title="Catalog Statistics Summary")
    summary.add_column("Metric", style="bold cyan")
    summary.add_column("Count", justify="right")
    summary.add_row("Total Benchmarks", str(stats.total_benchmarks))
    summary.add_row("Matching Rules", str(stats.total_rules))
    console.print(summary)

    for heading, mapping in (
        ("By Section", stats.by_section),
        ("By Assessment Type", stats.by_assessment_type),
        ("By Verification Status", stats.by_verification_status),
        ("By Implementation Status", stats.by_implementation_status),
        ("By Severity", stats.by_severity),
    ):
        if mapping:
            sub = Table(title=heading)
            sub.add_column("Category", style="cyan")
            sub.add_column("Count", justify="right")
            for k, v in mapping.items():
                sub.add_row(k, str(v))
            console.print(sub)


@cli.command("compare-versions")
@click.option("--old-version", default=None, help="Old benchmark version in catalog.")
@click.option("--new-version", default=None, help="New benchmark version in catalog.")
@click.option(
    "--old-path",
    type=click.Path(resolve_path=False),
    default=None,
    help="Path to old benchmark directory.",
)
@click.option(
    "--new-path",
    type=click.Path(resolve_path=False),
    default=None,
    help="Path to new benchmark directory.",
)
@click.option(
    "--mapping-file",
    type=click.Path(resolve_path=False),
    default=None,
    help="Path to a YAML version-mapping file (e.g. v1.0.0_to_v2.0.0.yaml).",
)
@click.option(
    "--os",
    "os_distribution",
    default=None,
    help="OS distribution when comparing catalog versions.",
)
@click.option("--os-version", default=None, help="OS version when comparing catalog versions.")
@click.option(
    "--format",
    "fmt",
    type=click.Choice(["table", "json", "yaml", "markdown"], case_sensitive=False),
    default="table",
    show_default=True,
    help="Output format.",
)
@_common_catalog_options
@click.pass_context
def compare_versions_cmd(
    ctx: click.Context,
    old_version: str | None,
    new_version: str | None,
    old_path: str | None,
    new_path: str | None,
    mapping_file: str | None,
    os_distribution: str | None,
    os_version: str | None,
    fmt: str,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> None:
    """Compare two benchmark versions or summarize a version-mapping YAML file."""
    reporter = DiffReporter()
    fmt_lower = fmt.lower()

    if mapping_file is not None:
        mp = Path(mapping_file).resolve(strict=False)
        if not mp.exists() or not mp.is_file():
            raise _ExitCodeError(f"Mapping file not found: {mp}", exit_code=2)
        try:
            summary_data = reporter.render_mapping_summary(mp)
        except (YAMLLoadError, ValueError) as exc:
            raise _ExitCodeError(f"Failed to read mapping file: {exc}", exit_code=1) from exc

        if fmt_lower == "markdown":
            _echo_text(reporter.mapping_to_markdown(summary_data))
        elif fmt_lower in {"json", "yaml"}:
            _echo_text(export_payload(summary_data, fmt_lower))
        else:
            console = _make_console()
            table = Table(title=f"Mapping Summary: {summary_data.get('mapping_id', mp.name)}")
            table.add_column("Change Type", style="bold cyan")
            table.add_column("Count", justify="right")
            for ctype, count in summary_data.get("change_type_counts", {}).items():
                table.add_row(str(ctype), str(count))
            console.print(table)
        return

    if old_path is not None or new_path is not None:
        if not old_path or not new_path:
            raise click.UsageError("Both --old-path and --new-path must be provided together.")
        p_old = Path(old_path).resolve(strict=False)
        p_new = Path(new_path).resolve(strict=False)
        if not p_old.exists() or not p_old.is_dir():
            raise _ExitCodeError(f"Old benchmark directory not found: {p_old}", exit_code=2)
        if not p_new.exists() or not p_new.is_dir():
            raise _ExitCodeError(f"New benchmark directory not found: {p_new}", exit_code=2)
        loader = CatalogLoader()
        tmp_reg = BenchmarkRegistry()
        old_entry = tmp_reg.register_benchmark(loader.load_benchmark_dir(p_old, strict=False))
        new_entry = tmp_reg.register_benchmark(loader.load_benchmark_dir(p_new, strict=False))
    elif old_version is not None and new_version is not None:
        cat_root, _ = _resolve_paths(ctx, catalog_root, schemas_dir)
        registry = _load_registry(cat_root)
        old_matches = _select_benchmarks(
            registry,
            os_distribution=os_distribution,
            os_version=os_version,
            benchmark_version=old_version,
        )
        new_matches = _select_benchmarks(
            registry,
            os_distribution=os_distribution,
            os_version=os_version,
            benchmark_version=new_version,
        )
        if not old_matches:
            raise _ExitCodeError(f"Old benchmark version {old_version!r} not found.", exit_code=2)
        if not new_matches:
            raise _ExitCodeError(f"New benchmark version {new_version!r} not found.", exit_code=2)
        old_entry = old_matches[0]
        new_entry = new_matches[0]
    else:
        raise click.UsageError(
            "Provide either --mapping-file, --old-path/--new-path, or --old-version/--new-version."
        )

    diff_report: BenchmarkDiffReport = reporter.compare_benchmarks(old_entry, new_entry)
    if fmt_lower == "json":
        _echo_text(reporter.diff_to_json(diff_report) + "\n")
    elif fmt_lower == "markdown":
        _echo_text(reporter.diff_to_markdown(diff_report))
    elif fmt_lower == "yaml":
        _echo_text(export_payload(diff_report.model_dump(mode="json"), "yaml"))
    else:
        console = _make_console()
        table = Table(
            title=(
                f"Benchmark Diff: {diff_report.old_benchmark_id} {diff_report.old_version} -> "
                f"{diff_report.new_benchmark_id} {diff_report.new_version}"
            )
        )
        table.add_column("Metric", style="bold cyan")
        table.add_column("Count", justify="right")
        table.add_row("Added rules", str(len(diff_report.added_rules)))
        table.add_row("Removed rules", str(len(diff_report.removed_rules)))
        table.add_row("Modified rules", str(len(diff_report.modified_rules)))
        table.add_row("Renumbered rules", str(len(diff_report.renumbered_rules)))
        table.add_row("Unchanged rules", str(diff_report.unchanged_count))
        table.add_row("Changed profiles", str(len(diff_report.changed_profiles)))
        table.add_row("Changed assessment types", str(len(diff_report.changed_assessment_types)))
        table.add_row("Changed applicability", str(len(diff_report.changed_applicability)))
        table.add_row(
            "Changed expected config", str(len(diff_report.changed_expected_configuration))
        )
        table.add_row("Changed remediation", str(len(diff_report.changed_remediation)))
        console.print(table)


@cli.command("export")
@_rule_filter_options
@click.option("--search", default=None, help="Optional search keyword filter.")
@click.option(
    "--format",
    "fmt",
    type=click.Choice(SUPPORTED_EXPORT_FORMATS, case_sensitive=False),
    default="json",
    show_default=True,
    help="Export format.",
)
@click.option(
    "-o",
    "--output",
    "output_path",
    type=click.Path(resolve_path=False),
    default=None,
    help="Optional output file path (writes to stdout if omitted).",
)
@_common_catalog_options
@click.pass_context
def export_cmd(
    ctx: click.Context,
    os_distribution: str | None,
    os_version: str | None,
    benchmark_version: str | None,
    section_id: str | None,
    profile: str | None,
    severity: str | None,
    assessment_type: str | None,
    verification_status: str | None,
    implementation_status: str | None,
    tag: str | None,
    search: str | None,
    fmt: str,
    output_path: str | None,
    catalog_root: str | None,
    schemas_dir: str | None,
) -> None:
    """Export filtered catalog rules to JSON, YAML, CSV, or Markdown."""
    cat_root, _ = _resolve_paths(ctx, catalog_root, schemas_dir)
    registry = _load_registry(cat_root)
    rules = _filter_rules(
        registry,
        os_distribution=os_distribution,
        os_version=os_version,
        benchmark_version=benchmark_version,
        section_id=section_id,
        profile=profile,
        severity=severity,
        assessment_type=assessment_type,
        verification_status=verification_status,
        implementation_status=implementation_status,
        tag=tag,
        search=search,
    )

    try:
        rendered = export_rules(
            rules,
            fmt,
            output_path=output_path,
            base_dir=Path.cwd() if (output_path and not Path(output_path).is_absolute()) else None,
        )
    except PathTraversalError as exc:
        raise _ExitCodeError(f"Unsafe export path rejected: {exc}", exit_code=1) from exc
    except (ValueError, OSError) as exc:
        raise _ExitCodeError(f"Export failed: {exc}", exit_code=1) from exc

    if output_path is not None:
        click.echo(f"Exported {len(rules)} rule(s) as {fmt.lower()} to {output_path}")
    else:
        _echo_text(rendered)


def main(argv: list[str] | None = None) -> int:
    """Entry point for ``cis-catalog`` console script and programmatic invocation."""
    try:
        result = cli.main(args=argv, prog_name="cis-catalog", standalone_mode=False)
        if isinstance(result, int):
            return result
        return 0
    except click.exceptions.Exit as exc:
        return int(exc.exit_code)
    except click.ClickException as exc:
        exc.show()
        return int(exc.exit_code)
    except click.Abort:
        click.echo("Aborted.", err=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
