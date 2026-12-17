"""Catalog exporters supporting JSON, YAML, CSV, and Markdown (Sections 11, 13.5)."""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Sequence
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from cis_catalog.loaders.yaml_loader import PathTraversalError, resolve_safe_path
from cis_catalog.models.rule import Rule

SUPPORTED_EXPORT_FORMATS: tuple[str, ...] = ("json", "yaml", "csv", "markdown")

_RULE_CSV_COLUMNS: tuple[str, ...] = (
    "rule_uid",
    "cis_id",
    "title",
    "benchmark_id",
    "benchmark_version",
    "os_distribution",
    "os_version",
    "section_id",
    "subsection_id",
    "category",
    "profiles",
    "severity",
    "assessment_type",
    "verification_status",
    "implementation_status",
    "audit_method",
    "collector_type",
    "evaluation_operator",
    "remediation_type",
    "change_risk",
    "test_status",
    "tags",
    "source_location",
    "source_license",
    "distributable",
)


def _normalize_format(fmt: str) -> str:
    fmt_norm = fmt.strip().lower()
    if fmt_norm not in SUPPORTED_EXPORT_FORMATS:
        raise ValueError(
            f"Unsupported export format {fmt!r}; supported formats: "
            f"{', '.join(SUPPORTED_EXPORT_FORMATS)}"
        )
    return fmt_norm


def _to_json_clean(value: Any) -> Any:
    """Recursively convert models, enums, dates, and paths into JSON/YAML-safe primitives."""
    if isinstance(value, BaseModel):
        return _to_json_clean(value.model_dump(mode="json", by_alias=True))
    if hasattr(value, "to_dict") and callable(value.to_dict):
        return _to_json_clean(value.to_dict())
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _to_json_clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_to_json_clean(item) for item in value]
    return value


def _resolve_export_output_path(
    output_path: str | Path,
    base_dir: str | Path | None = None,
) -> Path:
    """Resolve output path securely, preventing ``..`` traversal and symlink escapes."""
    raw_str = str(output_path)
    if "\x00" in raw_str:
        raise PathTraversalError("Null byte detected in export output path")

    if base_dir is not None:
        return resolve_safe_path(base_dir, output_path)

    candidate = Path(output_path)
    if candidate.is_absolute():
        if ".." in candidate.parts:
            raise PathTraversalError(
                f"Path traversal '..' is not allowed in export path: {raw_str}"
            )
        parent_resolved = candidate.parent.resolve(strict=False)
        return resolve_safe_path(parent_resolved, candidate.name)

    return resolve_safe_path(Path.cwd(), candidate)


def _write_output(
    rendered: str,
    output_path: str | Path,
    *,
    base_dir: str | Path | None = None,
) -> Path:
    target = _resolve_export_output_path(output_path, base_dir=base_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(rendered, encoding="utf-8")
    return target


def _format_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        if all(isinstance(x, (str, int, float, bool)) for x in value):
            return "; ".join(str(x) for x in value)
        return json.dumps(value, default=str)
    if isinstance(value, dict):
        return json.dumps(value, default=str)
    return str(value)


def _md_escape(value: Any) -> str:
    return _format_cell(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _dict_rows_to_csv(rows: list[dict[str, Any]], fieldnames: Sequence[str] | None = None) -> str:
    if not rows:
        return ""
    if fieldnames is None:
        ordered_keys: list[str] = []
        seen: set[str] = set()
        for row in rows:
            for key in row:
                if key not in seen:
                    seen.add(key)
                    ordered_keys.append(key)
        cols = ordered_keys
    else:
        cols = list(fieldnames)

    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({col: _format_cell(row.get(col)) for col in cols})
    return buf.getvalue()


def _flatten_dict_items(data: dict[str, Any], prefix: str = "") -> list[tuple[str, Any]]:
    items: list[tuple[str, Any]] = []
    for key, value in data.items():
        full_key = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict) and value:
            items.extend(_flatten_dict_items(value, prefix=full_key))
        else:
            items.append((full_key, value))
    return items


def _render_markdown_table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> list[str]:
    lines = [
        "| " + " | ".join(_md_escape(h) for h in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_md_escape(cell) for cell in row) + " |")
    return lines


def _render_rules_markdown(serialized_rules: list[dict[str, Any]]) -> str:
    lines = [
        "# CIS Benchmark Rules Export",
        "",
        f"Total rules: **{len(serialized_rules)}**",
        "",
    ]
    if not serialized_rules:
        lines.append("_No rules matched._")
        return "\n".join(lines) + "\n"

    headers = (
        "CIS ID",
        "Rule UID",
        "Title",
        "Section",
        "Profiles",
        "Severity",
        "Assessment",
        "Verification",
        "Implementation",
    )
    table_rows = [
        (
            r.get("cis_id", ""),
            r.get("rule_uid", ""),
            r.get("title", ""),
            r.get("section_id", ""),
            ", ".join(r.get("profiles", []) or []),
            r.get("severity", ""),
            r.get("assessment_type", ""),
            r.get("verification_status", ""),
            r.get("implementation_status", ""),
        )
        for r in serialized_rules
    ]
    lines.extend(_render_markdown_table(headers, table_rows))
    return "\n".join(lines) + "\n"


def _render_payload_markdown(normalized: Any) -> str:
    if isinstance(normalized, list):
        if not normalized:
            return "# Export Report\n\n_No records._\n"
        if all(isinstance(item, dict) for item in normalized):
            headers: list[str] = []
            seen: set[str] = set()
            for item in normalized:
                for k in item:
                    if k not in seen:
                        seen.add(k)
                        headers.append(k)
            rows = [[item.get(h) for h in headers] for item in normalized]
            lines = ["# Export Report", "", f"Total records: **{len(normalized)}**", ""]
            lines.extend(_render_markdown_table(headers, rows))
            return "\n".join(lines) + "\n"
        lines = ["# Export Report", ""]
        lines.extend(f"- {_md_escape(item)}" for item in normalized)
        return "\n".join(lines) + "\n"

    if isinstance(normalized, dict):
        lines = ["# Export Report", ""]
        scalar_rows: list[tuple[str, Any]] = []
        nested_sections: list[tuple[str, Any]] = []
        for k, v in normalized.items():
            if isinstance(v, dict) or (isinstance(v, list) and any(isinstance(x, dict) for x in v)):
                nested_sections.append((str(k), v))
            else:
                scalar_rows.append((str(k), v))

        if scalar_rows:
            lines.extend(_render_markdown_table(("Field", "Value"), scalar_rows))
            lines.append("")

        for key, val in nested_sections:
            lines.append(f"## {key}")
            lines.append("")
            if isinstance(val, dict):
                flat_rows = _flatten_dict_items(val)
                if flat_rows:
                    lines.extend(_render_markdown_table(("Field", "Value"), flat_rows))
                else:
                    lines.append("_Empty._")
            elif isinstance(val, list):
                dict_items = [x for x in val if isinstance(x, dict)]
                if dict_items:
                    headers_sub: list[str] = []
                    seen_sub: set[str] = set()
                    for item in dict_items:
                        for sub_k in item:
                            if sub_k not in seen_sub:
                                seen_sub.add(sub_k)
                                headers_sub.append(sub_k)
                    rows_sub = [[item.get(h) for h in headers_sub] for item in dict_items]
                    lines.extend(_render_markdown_table(headers_sub, rows_sub))
                else:
                    lines.append("_Empty._")
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"

    return f"# Export Report\n\n{_format_cell(normalized)}\n"


def export_rules(
    rules: Sequence[Rule | dict[str, Any]],
    fmt: str,
    output_path: str | Path | None = None,
    base_dir: str | Path | None = None,
) -> str:
    """Export a collection of ``Rule`` objects or rule dicts to JSON, YAML, CSV, or Markdown."""
    fmt_norm = _normalize_format(fmt)
    serialized = [_to_json_clean(rule) for rule in rules]

    if fmt_norm == "json":
        rendered = json.dumps(serialized, indent=2, default=str) + "\n"
    elif fmt_norm == "yaml":
        rendered = yaml.safe_dump(serialized, sort_keys=False, allow_unicode=True)
    elif fmt_norm == "csv":
        rendered = _dict_rows_to_csv(serialized, fieldnames=_RULE_CSV_COLUMNS)
    else:
        rendered = _render_rules_markdown(serialized)

    if output_path is not None:
        _write_output(rendered, output_path, base_dir=base_dir)
    return rendered


def export_payload(
    data: Any,
    fmt: str,
    output_path: str | Path | None = None,
    base_dir: str | Path | None = None,
) -> str:
    """Export an arbitrary structured payload (dict, list, or model) to JSON/YAML/CSV/Markdown."""
    fmt_norm = _normalize_format(fmt)
    normalized = _to_json_clean(data)

    if fmt_norm == "json":
        rendered = json.dumps(normalized, indent=2, default=str) + "\n"
    elif fmt_norm == "yaml":
        rendered = yaml.safe_dump(normalized, sort_keys=False, allow_unicode=True)
    elif fmt_norm == "csv":
        if isinstance(normalized, list):
            if not normalized:
                rendered = ""
            elif all(isinstance(item, dict) for item in normalized):
                rendered = _dict_rows_to_csv(normalized)
            else:
                rendered = _dict_rows_to_csv([{"value": item} for item in normalized], ("value",))
        elif isinstance(normalized, dict):
            flat_items = _flatten_dict_items(normalized)
            rendered = _dict_rows_to_csv(
                [{"field": k, "value": v} for k, v in flat_items],
                fieldnames=("field", "value"),
            )
        else:
            rendered = _dict_rows_to_csv([{"value": normalized}], ("value",))
    else:
        rendered = _render_payload_markdown(normalized)

    if output_path is not None:
        _write_output(rendered, output_path, base_dir=base_dir)
    return rendered
