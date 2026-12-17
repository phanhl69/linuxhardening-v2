"""Benchmark version diff and migration mapping reporting (Section 12)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from cis_catalog.loaders.yaml_loader import load_yaml_file
from cis_catalog.registry.benchmark_registry import BenchmarkEntry
from cis_catalog.registry.version_manager import BenchmarkDiffReport, VersionManager


class DiffReporter:
    """Generates Benchmark Diff Reports and renders version-mapping summaries."""

    def __init__(self, *, version_manager: VersionManager | None = None) -> None:
        self.version_manager = version_manager or VersionManager()

    def compare_benchmarks(
        self,
        old_entry: BenchmarkEntry,
        new_entry: BenchmarkEntry,
    ) -> BenchmarkDiffReport:
        """Compare two benchmark releases using ``VersionManager``."""
        return self.version_manager.compare_benchmarks(old_entry, new_entry)

    def diff_to_json(self, report: BenchmarkDiffReport, indent: int = 2) -> str:
        """Serialize a ``BenchmarkDiffReport`` to formatted JSON."""
        return json.dumps(report.model_dump(mode="json"), indent=indent)

    def diff_to_markdown(self, report: BenchmarkDiffReport) -> str:
        """Render a detailed Markdown report for a ``BenchmarkDiffReport``."""
        lines = [report.to_markdown().rstrip()]

        sections = [
            ("Added Rules", report.added_rules),
            ("Removed Rules", report.removed_rules),
            ("Renumbered Rules", report.renumbered_rules),
            ("Modified Rules", report.modified_rules),
        ]
        for heading, entries in sections:
            if not entries:
                continue
            lines.extend(["", f"## {heading}", ""])
            for item in entries:
                old_id = item.cis_id_old or "-"
                new_id = item.cis_id_new or "-"
                title = item.title_new or item.title_old or ""
                cats = ", ".join(item.changed_categories) if item.changed_categories else "-"
                lines.append(
                    f"- `{old_id}` -> `{new_id}`: {title} (categories: `{cats}`)"
                )

        return "\n".join(lines) + "\n"

    def render_mapping_summary(
        self,
        mapping_path: str | Path,
        *,
        base_dir: str | Path | None = None,
    ) -> dict[str, Any]:
        """Safely load a YAML version-mapping file and build a structured summary."""
        raw = load_yaml_file(mapping_path, base_dir=base_dir)
        if not isinstance(raw, dict):
            raise ValueError(f"Expected YAML mapping in {mapping_path}, got {type(raw).__name__}")

        raw_mappings = raw.get("v1_to_v2_mappings")
        if isinstance(raw_mappings, list):
            mappings_list: list[Any] = raw_mappings
        else:
            fallback_mappings = raw.get("mappings")
            mappings_list = fallback_mappings if isinstance(fallback_mappings, list) else []

        change_counts: Counter[str] = Counter()
        renumbered_samples: list[dict[str, Any]] = []
        for entry in mappings_list:
            if not isinstance(entry, dict):
                continue
            ctype = str(entry.get("change_type") or "unknown")
            change_counts[ctype] += 1
            if "renumbered" in ctype and len(renumbered_samples) < 15:
                renumbered_samples.append(
                    {
                        "v1_cis_id": entry.get("v1_cis_id"),
                        "v2_cis_ids": entry.get("v2_cis_ids", []),
                        "v1_title": entry.get("v1_title"),
                        "v2_titles": entry.get("v2_titles", []),
                        "change_type": ctype,
                        "notes": entry.get("notes", ""),
                    }
                )

        summary_block = raw.get("summary") if isinstance(raw.get("summary"), dict) else {}
        return {
            "mapping_id": raw.get("mapping_id", ""),
            "schema_version": raw.get("schema_version", ""),
            "verification_status": raw.get("verification_status", ""),
            "source_benchmark": raw.get("source_benchmark", {}),
            "target_benchmark": raw.get("target_benchmark", {}),
            "summary": summary_block,
            "total_mapping_entries": len(mappings_list),
            "change_type_counts": dict(sorted(change_counts.items())),
            "sample_renumbered": renumbered_samples,
        }

    def mapping_to_markdown(self, mapping_data: dict[str, Any]) -> str:
        """Render a version-mapping summary dict (or raw mapping YAML dict) to Markdown."""
        source_bm = mapping_data.get("source_benchmark") or {}
        target_bm = mapping_data.get("target_benchmark") or {}
        summary = mapping_data.get("summary") or {}

        change_counts = mapping_data.get("change_type_counts")
        if not isinstance(change_counts, dict):
            breakdown = summary.get("v1_change_breakdown")
            change_counts = breakdown if isinstance(breakdown, dict) else {}

        src_ver = source_bm.get("benchmark_version", "unknown")
        tgt_ver = target_bm.get("benchmark_version", "unknown")
        bm_id = target_bm.get("benchmark_id") or source_bm.get("benchmark_id") or "benchmark"

        lines = [
            f"# Benchmark Migration Summary: {bm_id} (v{src_ver} -> v{tgt_ver})",
            "",
            f"- **Mapping ID**: `{mapping_data.get('mapping_id', '')}`",
            f"- **Verification Status**: `{mapping_data.get('verification_status', '')}`",
            f"- **Source Controls (v{src_ver})**: "
            f"{source_bm.get('total_controls', summary.get('v1_total_controls', 'N/A'))}",
            f"- **Target Controls (v{tgt_ver})**: "
            f"{target_bm.get('total_controls', summary.get('v2_total_controls', 'N/A'))}",
            f"- **New Controls in Target**: {summary.get('v2_new_rules_count', 'N/A')}",
            "",
            "## Change Type Breakdown",
            "",
            "| Change Type | Count |",
            "|---|---:|",
        ]
        for key in sorted(change_counts):
            lines.append(f"| `{key}` | {change_counts[key]} |")

        if summary.get("notes"):
            lines.extend(["", f"> **Notes**: {summary['notes']}"])

        samples = mapping_data.get("sample_renumbered") or []
        if samples:
            lines.extend(
                [
                    "",
                    "## Sample Renumbered Controls",
                    "",
                    "| v1 CIS ID | v2 CIS ID(s) | Change Type | Notes |",
                    "|---|---|---|---|",
                ]
            )
            for item in samples:
                v2_ids = ", ".join(str(x) for x in item.get("v2_cis_ids", []))
                lines.append(
                    f"| `{item.get('v1_cis_id', '')}` | `{v2_ids}` | "
                    f"`{item.get('change_type', '')}` | {item.get('notes', '')} |"
                )

        return "\n".join(lines) + "\n"
