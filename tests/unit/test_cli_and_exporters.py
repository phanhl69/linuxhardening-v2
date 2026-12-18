"""Unit and CLI tests for exporters, importers, and all 10 cis-catalog CLI commands."""

from __future__ import annotations

import csv
import io
import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml
from click.testing import CliRunner
from tests.conftest import SCHEMAS_DIR, make_valid_rule_dict

from cis_catalog.cli import cli, main
from cis_catalog.exporters import SUPPORTED_EXPORT_FORMATS, export_payload, export_rules
from cis_catalog.importers import CatalogImportError, import_benchmark_package, import_rule_file
from cis_catalog.importers.importer import _validate_safe_segment
from cis_catalog.loaders.yaml_loader import (
    DuplicateYAMLKeyError,
    PathTraversalError,
    UnsafeYAMLTagError,
    load_yaml_string,
)
from cis_catalog.models import Rule, Severity
from cis_catalog.validators import CatalogValidator

pytestmark = pytest.mark.unit


def _write_yaml(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


def _build_two_version_catalog(root: Path) -> Path:
    for ver, title_2 in (("1.0.0", "Old title"), ("2.0.0", "New title")):
        bm_dir = root / "ubuntu" / "24.04" / ver
        _write_yaml(
            bm_dir / "metadata.yaml",
            {
                "schema_version": "1.0.0",
                "benchmark_id": "cis_ubuntu_24_04_lts",
                "title": f"CIS Ubuntu 24.04 {ver}",
                "os_family": "linux",
                "os_distribution": "ubuntu",
                "os_version": "24.04",
                "benchmark_version": ver,
                "profiles": ["level-1-server"],
                "sections": [
                    {"section_id": "1", "title": "Initial Setup", "subsections": ["1.1.1"]}
                ],
            },
        )
        r1 = make_valid_rule_dict(cis_id="1.1.1.1", benchmark_version=ver)
        _write_yaml(bm_dir / "rules" / "section_1" / "1_1_1_1.yaml", r1)

        if ver == "1.0.0":
            r_removed = make_valid_rule_dict(
                cis_id="1.1.1.3", title="Removed in v2", benchmark_version=ver
            )
            _write_yaml(bm_dir / "rules" / "section_1" / "1_1_1_3.yaml", r_removed)
        else:
            r_added = make_valid_rule_dict(
                cis_id="1.1.1.9", title="Added in v2", benchmark_version=ver
            )
            _write_yaml(bm_dir / "rules" / "section_1" / "1_1_1_9.yaml", r_added)

        r2 = make_valid_rule_dict(
            cis_id="1.1.1.2",
            title=title_2,
            benchmark_version=ver,
        )
        _write_yaml(bm_dir / "rules" / "section_1" / "1_1_1_2.yaml", r2)
    return root


# ---------------------------------------------------------------------------
# Exporter Tests
# ---------------------------------------------------------------------------


def test_supported_export_formats_constant() -> None:
    assert SUPPORTED_EXPORT_FORMATS == ("json", "yaml", "csv", "markdown")


def test_export_rules_all_formats_and_disk_write(tmp_path: Path) -> None:
    rules = [
        Rule.model_validate(make_valid_rule_dict(cis_id="1.1.1.1")),
        Rule.model_validate(
            make_valid_rule_dict(
                cis_id="2.1.1",
                title="Ensure manual | check",
                section_id="2",
                subsection_id="2.1",
                assessment_type="Manual",
            )
        ),
    ]

    json_out = export_rules(rules, "json", output_path="exports/rules.json", base_dir=tmp_path)
    parsed_json = json.loads(json_out)
    assert len(parsed_json) == 2
    assert parsed_json[0]["cis_id"] == "1.1.1.1"
    assert (tmp_path / "exports" / "rules.json").read_text(encoding="utf-8") == json_out

    yaml_out = export_rules(rules, "yaml", output_path="exports/rules.yaml", base_dir=tmp_path)
    parsed_yaml = load_yaml_string(yaml_out)
    assert len(parsed_yaml) == 2
    assert parsed_yaml[1]["assessment_type"] == "Manual"

    csv_out = export_rules(rules, "csv", output_path="exports/rules.csv", base_dir=tmp_path)
    csv_rows = list(csv.DictReader(io.StringIO(csv_out)))
    assert len(csv_rows) == 2
    assert csv_rows[0]["cis_id"] == "1.1.1.1"
    assert "level-1-server" in csv_rows[0]["profiles"]

    md_out = export_rules(rules, "markdown", output_path="exports/rules.md", base_dir=tmp_path)
    assert "# CIS Benchmark Rules Export" in md_out
    assert "Total rules: **2**" in md_out
    assert "Ensure manual \\| check" in md_out


def test_export_payload_and_invalid_format(tmp_path: Path) -> None:
    payload = {"benchmark_id": "cis_ubuntu", "counts": {"automated": 10, "manual": 2}}
    assert json.loads(export_payload(payload, "json"))["counts"]["automated"] == 10
    assert yaml.safe_load(export_payload(payload, "yaml"))["benchmark_id"] == "cis_ubuntu"
    csv_str = export_payload(payload, "csv")
    assert "counts.automated,10" in csv_str
    md_str = export_payload(payload, "markdown")
    assert "## counts" in md_str

    list_csv = export_payload([{"a": 1, "b": 2}, {"a": 3, "b": 4}], "csv")
    assert list_csv == "a,b\n1,2\n3,4\n"

    with pytest.raises(ValueError, match="Unsupported export format"):
        export_rules([], "xml", base_dir=tmp_path)


@pytest.mark.security
def test_export_rejects_path_traversal_and_symlink_escape(tmp_path: Path) -> None:
    base = tmp_path / "sandbox"
    base.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()

    with pytest.raises(PathTraversalError):
        export_rules([], "json", output_path="../escape.json", base_dir=base)

    with pytest.raises(PathTraversalError):
        export_payload({"k": "v"}, "json", output_path=outside / "evil.json", base_dir=base)

    with pytest.raises(PathTraversalError):
        export_rules([], "json", output_path="../escape.json")

    symlink_dir = base / "link_out"
    symlink_dir.symlink_to(outside)
    with pytest.raises(PathTraversalError):
        export_rules([], "json", output_path="link_out/evil.json", base_dir=base)

    with pytest.raises(PathTraversalError):
        export_rules([], "json", output_path="bad\x00.json", base_dir=base)


# ---------------------------------------------------------------------------
# Importer Tests
# ---------------------------------------------------------------------------


def test_import_rule_file_validates_and_writes(
    tmp_path: Path, valid_catalog_dir: Path
) -> None:
    src_dir = tmp_path / "incoming"
    src_dir.mkdir()
    bm_dir = tmp_path / "benchmark"
    (bm_dir / "rules").mkdir(parents=True)

    src_rule = (
        valid_catalog_dir / "ubuntu" / "24.04" / "2.0.0" / "rules" / "section_1" / "1_1_1_1.yaml"
    )
    src_file = src_dir / "rule.yaml"
    shutil.copy(src_rule, src_file)

    dest = import_rule_file(
        src_file,
        bm_dir,
        overwrite=False,
        schemas_dir=SCHEMAS_DIR,
        source_base_dir=src_dir,
    )
    assert dest == (bm_dir / "rules" / "section_1" / "1_1_1_1.yaml").resolve()
    assert dest.exists()

    with pytest.raises(FileExistsError):
        import_rule_file(src_file, bm_dir, overwrite=False, schemas_dir=SCHEMAS_DIR)

    dest_overwritten = import_rule_file(src_file, bm_dir, overwrite=True, schemas_dir=SCHEMAS_DIR)
    assert dest_overwritten == dest


@pytest.mark.security
def test_import_rule_file_rejects_unsafe_yaml_invalid_rule_and_traversal(
    tmp_path: Path, security_fixtures_dir: Path
) -> None:
    bm_dir = tmp_path / "benchmark"
    bm_dir.mkdir()

    # Unsafe !!python tag
    with pytest.raises(UnsafeYAMLTagError):
        import_rule_file(security_fixtures_dir / "python_tag.yaml", bm_dir, schemas_dir=SCHEMAS_DIR)

    # Duplicate keys
    with pytest.raises(DuplicateYAMLKeyError):
        import_rule_file(
            security_fixtures_dir / "duplicate_keys.yaml", bm_dir, schemas_dir=SCHEMAS_DIR
        )

    # Schema / model invalid rule writes nothing
    bad_rule = make_valid_rule_dict(cis_id="1.1.1.1", overrides={"distributable": False})
    bad_file = _write_yaml(tmp_path / "bad_rule.yaml", bad_rule)
    with pytest.raises(CatalogImportError):
        import_rule_file(bad_file, bm_dir, schemas_dir=SCHEMAS_DIR)
    assert not (bm_dir / "rules").exists()

    # Path traversal on source
    with pytest.raises(PathTraversalError):
        import_rule_file(
            "../bad_rule.yaml",
            bm_dir,
            schemas_dir=SCHEMAS_DIR,
            source_base_dir=tmp_path / "other",
        )


def test_import_benchmark_package_success_and_atomic_rejection(
    tmp_path: Path, valid_catalog_dir: Path, security_fixtures_dir: Path
) -> None:
    src_bm = valid_catalog_dir / "ubuntu" / "24.04" / "2.0.0"
    target_root = tmp_path / "dest_benchmarks"
    target_root.mkdir()

    imported_dir = import_benchmark_package(src_bm, target_root, schemas_dir=SCHEMAS_DIR)
    assert imported_dir == (target_root / "ubuntu" / "24.04" / "2.0.0").resolve()
    report = CatalogValidator(schemas_dir=SCHEMAS_DIR).validate_path(imported_dir)
    assert report.valid, f"Imported benchmark failed validation: {report.errors}"

    with pytest.raises(FileExistsError):
        import_benchmark_package(src_bm, target_root, schemas_dir=SCHEMAS_DIR)

    # Poisoned copy with unsafe YAML must write nothing to target_root_2
    bad_pkg = tmp_path / "bad_pkg"
    shutil.copytree(src_bm, bad_pkg)
    shutil.copy(
        security_fixtures_dir / "python_tag.yaml",
        bad_pkg / "rules" / "section_1" / "evil.yaml",
    )
    target_root_2 = tmp_path / "dest_benchmarks_2"
    target_root_2.mkdir()
    with pytest.raises((UnsafeYAMLTagError, CatalogImportError)):
        import_benchmark_package(bad_pkg, target_root_2, schemas_dir=SCHEMAS_DIR)
    assert not any(target_root_2.iterdir())

    # Symlink escape inside source package
    sym_pkg = tmp_path / "sym_pkg"
    shutil.copytree(src_bm, sym_pkg)
    outside_file = tmp_path / "outside_secret.yaml"
    outside_file.write_text("secret: true\n", encoding="utf-8")
    (sym_pkg / "rules" / "section_1" / "escape.yaml").symlink_to(outside_file)
    with pytest.raises(PathTraversalError):
        import_benchmark_package(sym_pkg, target_root_2, schemas_dir=SCHEMAS_DIR)


# ---------------------------------------------------------------------------
# CLI Tests (All 10 Commands + Exit Codes + Programmatic main())
# ---------------------------------------------------------------------------


def test_cli_programmatic_main_and_error_exit_codes(valid_catalog_dir: Path) -> None:
    assert main(["--help"]) == 0
    assert (
        main(["list-benchmarks", "--catalog-root", str(valid_catalog_dir), "--format", "json"])
        == 0
    )
    assert main(["nonexistent-command"]) == 2
    assert (
        main(["list-rules", "--catalog-root", str(valid_catalog_dir), "--severity", "Bogus"]) == 2
    )


def test_cli_list_benchmarks_and_list_profiles(valid_catalog_dir: Path) -> None:
    runner = CliRunner()

    res_bm = runner.invoke(
        cli,
        [
            "--catalog-root",
            str(valid_catalog_dir),
            "--schemas-dir",
            str(SCHEMAS_DIR),
            "list-benchmarks",
            "--os",
            "ubuntu",
            "--os-version",
            "24.04",
            "--format",
            "json",
        ],
    )
    assert res_bm.exit_code == 0, res_bm.output
    bms = json.loads(res_bm.output)
    assert len(bms) == 1
    assert bms[0]["benchmark_id"] == "cis-ubuntu-24.04-lts"
    assert bms[0]["total_rules"] == 3

    res_prof = runner.invoke(
        cli,
        [
            "list-profiles",
            "--catalog-root",
            str(valid_catalog_dir),
            "--benchmark-version",
            "2.0.0",
            "--format",
            "json",
        ],
    )
    assert res_prof.exit_code == 0, res_prof.output
    profs = {p["profile_id"]: p for p in json.loads(res_prof.output)}
    assert profs["level-1-server"]["rule_count"] == 2
    assert profs["level-2-server"]["rule_count"] == 3


def test_cli_list_rules_show_rule_and_search(valid_catalog_dir: Path) -> None:
    runner = CliRunner()

    res_list = runner.invoke(
        cli,
        [
            "list-rules",
            "--catalog-root",
            str(valid_catalog_dir),
            "--section",
            "1",
            "--profile",
            "level-2-server",
            "--severity",
            "medium",
            "--assessment-type",
            "automated",
            "--verification-status",
            "reference_verified",
            "--implementation-status",
            "validated",
            "--tag",
            "filesystem",
            "--format",
            "json",
        ],
    )
    assert res_list.exit_code == 0, res_list.output
    rules = json.loads(res_list.output)
    assert [r["cis_id"] for r in rules] == ["1.1.1.1"]

    res_l2 = runner.invoke(
        cli,
        [
            "list-rules",
            "--catalog-root",
            str(valid_catalog_dir),
            "--section",
            "1",
            "--profile",
            "level-2-server",
            "--tag",
            "filesystem",
            "--format",
            "json",
        ],
    )
    assert res_l2.exit_code == 0, res_l2.output
    assert [r["cis_id"] for r in json.loads(res_l2.output)] == ["1.1.1.1", "1.1.1.2"]

    res_show = runner.invoke(
        cli,
        [
            "show-rule",
            "2.1.1",
            "--catalog-root",
            str(valid_catalog_dir),
            "--format",
            "yaml",
        ],
    )
    assert res_show.exit_code == 0, res_show.output
    shown = yaml.safe_load(res_show.output)
    assert shown["cis_id"] == "2.1.1"
    assert shown["assessment_type"] == "Manual"

    res_missing = runner.invoke(
        cli, ["show-rule", "9.9.9.9", "--catalog-root", str(valid_catalog_dir)]
    )
    assert res_missing.exit_code == 2

    res_search = runner.invoke(
        cli,
        [
            "search",
            "cramfs",
            "--catalog-root",
            str(valid_catalog_dir),
            "--format",
            "csv",
        ],
    )
    assert res_search.exit_code == 0, res_search.output
    rows = list(csv.DictReader(io.StringIO(res_search.output)))
    assert [r["cis_id"] for r in rows] == ["1.1.1.1"]


def test_cli_validate_exit_codes_and_formats(tmp_path: Path, valid_catalog_dir: Path) -> None:
    runner = CliRunner()

    res_ok = runner.invoke(
        cli,
        [
            "validate",
            "--path",
            str(valid_catalog_dir),
            "--schemas-dir",
            str(SCHEMAS_DIR),
            "--format",
            "json",
        ],
    )
    assert res_ok.exit_code == 0, res_ok.output
    val_json = json.loads(res_ok.output)
    assert val_json["valid"] is True
    assert val_json["checked_rules"] == 3

    # Unified default policy: valid_catalog_dir passes; REFERENCE_VERIFIED+APPROVED fails
    ref_approved_dir = tmp_path / "ref_approved_cat"
    shutil.copytree(valid_catalog_dir, ref_approved_dir)
    r1_path = (
        ref_approved_dir
        / "ubuntu"
        / "24.04"
        / "2.0.0"
        / "rules"
        / "section_1"
        / "1_1_1_1.yaml"
    )
    r1_data = yaml.safe_load(r1_path.read_text(encoding="utf-8"))
    r1_data["implementation_status"] = "APPROVED"
    r1_path.write_text(yaml.safe_dump(r1_data, sort_keys=False), encoding="utf-8")
    m_path = ref_approved_dir / "ubuntu" / "24.04" / "2.0.0" / "manifest.yaml"
    m_data = yaml.safe_load(m_path.read_text(encoding="utf-8"))
    m_data["rules"][0]["implementation_status"] = "APPROVED"
    m_path.write_text(yaml.safe_dump(m_data, sort_keys=False), encoding="utf-8")

    # Default validate and --strict-official both reject REFERENCE_VERIFIED + APPROVED
    res_default_fail = runner.invoke(
        cli,
        ["validate", "--path", str(ref_approved_dir), "--schemas-dir", str(SCHEMAS_DIR)],
    )
    assert res_default_fail.exit_code == 1
    assert "FAILED" in res_default_fail.output

    res_strict = runner.invoke(
        cli,
        [
            "validate",
            "--path",
            str(ref_approved_dir),
            "--schemas-dir",
            str(SCHEMAS_DIR),
            "--strict-official",
            "--format",
            "markdown",
        ],
    )
    assert res_strict.exit_code == 1
    assert "FAILED" in res_strict.output

    # Legacy compatibility flag without schemas allows REFERENCE_VERIFIED + APPROVED
    empty_schemas = tmp_path / "empty_schemas"
    empty_schemas.mkdir()
    res_compat = runner.invoke(
        cli,
        [
            "validate",
            "--path",
            str(ref_approved_dir),
            "--schemas-dir",
            str(empty_schemas),
            "--allow-reference-approved",
            "--format",
            "json",
        ],
    )
    assert res_compat.exit_code == 0, res_compat.output

    # Combining --strict-official and --allow-reference-approved exits 2
    res_conflict = runner.invoke(
        cli,
        [
            "validate",
            "--path",
            str(valid_catalog_dir),
            "--strict-official",
            "--allow-reference-approved",
        ],
    )
    assert res_conflict.exit_code == 2

    # Invalid catalog exits 1
    bad_dir = tmp_path / "bad_catalog"
    _write_yaml(
        bad_dir / "rules" / "section_1" / "bad.yaml",
        make_valid_rule_dict(overrides={"distributable": False}),
    )
    res_bad = runner.invoke(cli, ["validate", "--path", str(bad_dir)])
    assert res_bad.exit_code == 1

    # Nonexistent path exits 2
    res_no = runner.invoke(cli, ["validate", "--path", str(tmp_path / "missing")])
    assert res_no.exit_code == 2


def test_cli_coverage_and_statistics(valid_catalog_dir: Path) -> None:
    runner = CliRunner()

    res_cov = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(valid_catalog_dir),
            "--schemas-dir",
            str(SCHEMAS_DIR),
            "--os",
            "ubuntu",
            "--format",
            "json",
        ],
    )
    assert res_cov.exit_code == 0, res_cov.output
    cov_data = json.loads(res_cov.output)
    assert cov_data["total_catalog_rules"] == 3
    assert cov_data["automated_rules"] == 2
    assert cov_data["manual_rules"] == 1

    res_cov_md = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(valid_catalog_dir),
            "--schemas-dir",
            str(SCHEMAS_DIR),
            "--format",
            "markdown",
        ],
    )
    assert res_cov_md.exit_code == 0
    assert "# Benchmark Coverage Report:" in res_cov_md.output

    res_cov_missing = runner.invoke(
        cli,
        ["coverage", "--catalog-root", str(valid_catalog_dir), "--os", "rhel"],
    )
    assert res_cov_missing.exit_code == 2

    res_stats = runner.invoke(
        cli,
        [
            "statistics",
            "--catalog-root",
            str(valid_catalog_dir),
            "--tag",
            "filesystem",
            "--format",
            "json",
        ],
    )
    assert res_stats.exit_code == 0, res_stats.output
    stats_data = json.loads(res_stats.output)
    assert stats_data["total_rules"] == 2
    assert stats_data["applied_filters"]["tag"] == "filesystem"


def test_cli_compare_versions_all_modes(tmp_path: Path) -> None:
    runner = CliRunner()
    cat_root = _build_two_version_catalog(tmp_path / "catalog")

    # Mode 1: --old-version / --new-version
    res_ver = runner.invoke(
        cli,
        [
            "compare-versions",
            "--catalog-root",
            str(cat_root),
            "--old-version",
            "1.0.0",
            "--new-version",
            "2.0.0",
            "--format",
            "json",
        ],
    )
    assert res_ver.exit_code == 0, res_ver.output
    diff_json = json.loads(res_ver.output)
    assert diff_json["unchanged_count"] == 1
    assert len(diff_json["added_rules"]) == 1
    assert len(diff_json["removed_rules"]) == 1
    assert len(diff_json["modified_rules"]) == 1

    # Mode 2: --old-path / --new-path
    res_path = runner.invoke(
        cli,
        [
            "compare-versions",
            "--old-path",
            str(cat_root / "ubuntu" / "24.04" / "1.0.0"),
            "--new-path",
            str(cat_root / "ubuntu" / "24.04" / "2.0.0"),
            "--format",
            "markdown",
        ],
    )
    assert res_path.exit_code == 0, res_path.output
    assert "# Benchmark Diff Report:" in res_path.output

    # Mode 3: --mapping-file
    mapping_file = _write_yaml(
        tmp_path / "mapping.yaml",
        {
            "schema_version": "1.0.0",
            "mapping_id": "test-v1-to-v2",
            "verification_status": "REFERENCE_VERIFIED",
            "source_benchmark": {"benchmark_id": "cis_ubuntu", "benchmark_version": "1.0.0"},
            "target_benchmark": {"benchmark_id": "cis_ubuntu", "benchmark_version": "2.0.0"},
            "summary": {"v1_total_controls": 2, "v2_total_controls": 2},
            "v1_to_v2_mappings": [
                {"v1_cis_id": "1.1.1.1", "v2_cis_ids": ["1.1.1.1"], "change_type": "unchanged"},
                {"v1_cis_id": "1.1.1.2", "v2_cis_ids": ["1.1.1.9"], "change_type": "renumbered"},
            ],
        },
    )
    res_map = runner.invoke(
        cli,
        ["compare-versions", "--mapping-file", str(mapping_file), "--format", "markdown"],
    )
    assert res_map.exit_code == 0, res_map.output
    assert "Benchmark Migration Summary" in res_map.output
    assert "`renumbered`" in res_map.output


def test_cli_export_to_file_and_traversal_block(tmp_path: Path, valid_catalog_dir: Path) -> None:
    runner = CliRunner()
    out_file = tmp_path / "out.csv"

    res_ok = runner.invoke(
        cli,
        [
            "export",
            "--catalog-root",
            str(valid_catalog_dir),
            "--assessment-type",
            "Automated",
            "--format",
            "csv",
            "--output",
            str(out_file),
        ],
    )
    assert res_ok.exit_code == 0, res_ok.output
    assert out_file.exists()
    rows = list(csv.DictReader(io.StringIO(out_file.read_text(encoding="utf-8"))))
    assert len(rows) == 2

    res_traversal = runner.invoke(
        cli,
        [
            "export",
            "--catalog-root",
            str(valid_catalog_dir),
            "--format",
            "json",
            "--output",
            "../../outside_escape.json",
        ],
    )
    assert res_traversal.exit_code == 1
    assert "Unsafe export path rejected" in res_traversal.output


# ---------------------------------------------------------------------------
# Additional Exporter, Importer, and CLI Coverage Tests
# ---------------------------------------------------------------------------


def test_exporter_edge_cases_and_payload_formats(tmp_path: Path) -> None:
    class _ToDictObj:
        def to_dict(self) -> dict[str, Any]:
            return {
                "sev": Severity.HIGH,
                "when": date(2026, 1, 15),
                "loc": tmp_path / "sample.yaml",
                "none_val": None,
                "nested_list": [{"k": 1}],
                "nested_dict": {"a": 2},
                "empty_dict": {},
            }

    # Empty rules exports
    assert export_rules([], "csv") == ""
    assert "_No rules matched._" in export_rules([], "markdown")

    # Object with .to_dict(), Enum, date, Path, None, list-of-dicts, empty dict
    obj_json = json.loads(export_payload(_ToDictObj(), "json"))
    assert obj_json["sev"] == "High"
    assert obj_json["when"] == "2026-01-15"
    assert obj_json["loc"] == str(tmp_path / "sample.yaml")

    obj_md = export_payload(_ToDictObj(), "markdown")
    assert "## nested_list" in obj_md
    assert "## empty_dict" in obj_md
    assert "_Empty._" in obj_md

    # CSV and Markdown for empty list, list of dicts, list of scalars, and scalar
    assert export_payload([], "csv") == ""
    assert "_No records._" in export_payload([], "markdown")
    assert export_payload(["a", "b"], "csv") == "value\na\nb\n"
    assert "- a\n- b\n" in export_payload(["a", "b"], "markdown")
    assert export_payload("scalar_val", "csv") == "value\nscalar_val\n"
    assert "scalar_val" in export_payload("scalar_val", "markdown")

    md_records = export_payload([{"col1": "x"}, {"col1": "y", "col2": None}], "markdown")
    assert "Total records: **2**" in md_records

    # Absolute path containing '..' without base_dir is rejected
    abs_traversal = Path(str(tmp_path) + "/../evil.json")
    with pytest.raises(PathTraversalError):
        export_payload({"k": "v"}, "json", output_path=abs_traversal)


def test_importer_edge_cases_and_target_context(
    tmp_path: Path,
    valid_catalog_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bm_dir = tmp_path / "bm"
    bm_dir.mkdir()

    # Null byte and '..' in absolute source path
    with pytest.raises(PathTraversalError):
        import_rule_file("bad\x00.yaml", bm_dir)
    with pytest.raises(PathTraversalError):
        import_rule_file(Path(str(tmp_path) + "/../rule.yaml"), bm_dir)

    # Missing file, directory instead of file, non-mapping YAML
    with pytest.raises(FileNotFoundError):
        import_rule_file(tmp_path / "does_not_exist.yaml", bm_dir)
    sub_dir = tmp_path / "a_dir"
    sub_dir.mkdir()
    with pytest.raises(CatalogImportError, match="not a regular file"):
        import_rule_file(sub_dir, bm_dir)
    list_file = tmp_path / "list.yaml"
    list_file.write_text("- 1\n- 2\n", encoding="utf-8")
    with pytest.raises(CatalogImportError, match="top-level YAML mapping"):
        import_rule_file(list_file, bm_dir)

    # Pydantic validation error when schemas_dir is omitted
    invalid_model = make_valid_rule_dict(overrides={"severity": "InvalidSeverity"})
    invalid_model_file = _write_yaml(tmp_path / "invalid_model.yaml", invalid_model)
    with pytest.raises(CatalogImportError, match="model validation failed"):
        import_rule_file(invalid_model_file, bm_dir, schemas_dir=None)

    # Target benchmark context with metadata.yaml and profiles/*.yaml
    src_bm = valid_catalog_dir / "ubuntu" / "24.04" / "2.0.0"
    _write_yaml(
        bm_dir / "metadata.yaml",
        {
            "benchmark_id": "cis-ubuntu-24.04-lts",
            "title": "CIS Ubuntu 24.04",
            "os_distribution": "ubuntu",
            "os_version": "24.04",
            "benchmark_version": "2.0.0",
            "profiles": ["level-1-server"],
        },
    )
    _write_yaml(
        bm_dir / "profiles" / "custom.yaml",
        {
            "profile_id": "custom-id",
            "name": "custom-name",
            "title": "Custom Title",
        },
    )
    # Semantic error against target context (unknown profile) using schema-valid fixture rule
    valid_rule_raw = load_yaml_string(
        (src_bm / "rules" / "section_1" / "1_1_1_1.yaml").read_text(encoding="utf-8")
    )
    valid_rule_raw["profiles"] = ["unknown-profile"]
    bad_prof_file = _write_yaml(tmp_path / "bad_prof.yaml", valid_rule_raw)
    with pytest.raises(CatalogImportError, match="semantic validation failed"):
        import_rule_file(bad_prof_file, bm_dir, schemas_dir=SCHEMAS_DIR)

    # Relative source path resolved against cwd + defensive _validate_safe_segment check
    empty_bm = tmp_path / "empty_bm"
    empty_bm.mkdir()
    monkeypatch.chdir(tmp_path)
    _write_yaml(tmp_path / "rel_rule.yaml", make_valid_rule_dict())
    rel_dest = import_rule_file("rel_rule.yaml", empty_bm, schemas_dir=None)
    assert rel_dest.exists()

    with pytest.raises(CatalogImportError, match="Unsafe path component"):
        _validate_safe_segment("../escape", "section_id")

    # Package import edge cases
    target_root = tmp_path / "target_root"
    target_root.mkdir()
    with pytest.raises(FileNotFoundError):
        import_benchmark_package(tmp_path / "missing_pkg", target_root)

    # Package with non-mapping YAML
    pkg_list = tmp_path / "pkg_list"
    pkg_list.mkdir()
    (pkg_list / "list.yaml").write_text("- a\n", encoding="utf-8")
    with pytest.raises(CatalogImportError, match="top-level mapping"):
        import_benchmark_package(pkg_list, target_root)

    # Package missing metadata.yaml
    pkg_no_meta = tmp_path / "pkg_no_meta"
    (pkg_no_meta / "rules" / "section_1").mkdir(parents=True)
    _write_yaml(pkg_no_meta / "rules" / "section_1" / "1_1_1_1.yaml", make_valid_rule_dict())
    with pytest.raises(CatalogImportError, match=r"metadata\.yaml"):
        import_benchmark_package(pkg_no_meta, target_root)

    # Package with metadata validation error (load_errors)
    pkg_bad_meta = tmp_path / "pkg_bad_meta"
    pkg_bad_meta.mkdir()
    _write_yaml(pkg_bad_meta / "metadata.yaml", {"benchmark_id": 123})
    with pytest.raises(CatalogImportError, match="load errors"):
        import_benchmark_package(pkg_bad_meta, target_root)

    # Package failing CatalogValidator (semantic error)
    pkg_sem_err = tmp_path / "pkg_sem_err"
    shutil.copytree(src_bm, pkg_sem_err)
    _write_yaml(
        pkg_sem_err / "rules" / "section_1" / "bad_unverified.yaml",
        make_valid_rule_dict(
            cis_id="1.1.1.9",
            verification_status="UNVERIFIED",
            implementation_status="APPROVED",
        ),
    )
    with pytest.raises(CatalogImportError, match="validation failed"):
        import_benchmark_package(pkg_sem_err, target_root, schemas_dir=SCHEMAS_DIR)


def test_cli_table_outputs_and_error_branches(
    tmp_path: Path, valid_catalog_dir: Path
) -> None:
    runner = CliRunner()
    empty_cat = tmp_path / "empty_cat"
    empty_cat.mkdir()

    # Invalid --schemas-dir and --catalog-root
    res_bad_schema = runner.invoke(
        cli,
        [
            "list-benchmarks",
            "--catalog-root",
            str(valid_catalog_dir),
            "--schemas-dir",
            str(tmp_path / "no_schemas"),
        ],
    )
    assert res_bad_schema.exit_code == 2

    res_bad_root = runner.invoke(
        cli, ["list-benchmarks", "--catalog-root", str(tmp_path / "no_root")]
    )
    assert res_bad_root.exit_code == 2

    # Table output for list-benchmarks, list-profiles, list-rules, show-rule, search
    for args in (
        ["list-benchmarks", "--catalog-root", str(valid_catalog_dir)],
        ["list-benchmarks", "--catalog-root", str(empty_cat)],
        ["list-profiles", "--catalog-root", str(valid_catalog_dir)],
        ["list-profiles", "--catalog-root", str(empty_cat)],
        ["list-rules", "--catalog-root", str(valid_catalog_dir)],
        ["list-rules", "--catalog-root", str(empty_cat), "--profile", "nonexistent-prof"],
        ["show-rule", "1.1.1.1", "--catalog-root", str(valid_catalog_dir)],
        ["search", "cramfs", "--catalog-root", str(valid_catalog_dir)],
        ["coverage", "--catalog-root", str(valid_catalog_dir)],
        ["statistics", "--catalog-root", str(valid_catalog_dir)],
        ["statistics", "--catalog-root", str(valid_catalog_dir), "--format", "markdown"],
        ["statistics", "--catalog-root", str(valid_catalog_dir), "--format", "yaml"],
    ):
        res = runner.invoke(cli, args)
        assert res.exit_code == 0, f"Command {args} failed: {res.output}"

    # list-profiles when benchmark only has metadata.profiles (no profiles/ dir)
    # and when profile inheritance is broken
    meta_only_cat = tmp_path / "meta_only_cat"
    _write_yaml(
        meta_only_cat / "ubuntu" / "24.04" / "1.0.0" / "metadata.yaml",
        {
            "benchmark_id": "cis_ubuntu",
            "title": "Ubuntu",
            "os_distribution": "ubuntu",
            "os_version": "24.04",
            "benchmark_version": "1.0.0",
            "profiles": ["level-1-server"],
        },
    )
    res_meta_prof = runner.invoke(
        cli, ["list-profiles", "--catalog-root", str(meta_only_cat), "--format", "json"]
    )
    assert res_meta_prof.exit_code == 0
    assert json.loads(res_meta_prof.output)[0]["profile_id"] == "level-1-server"

    broken_prof_cat = tmp_path / "broken_prof_cat"
    (broken_prof_cat / "ubuntu" / "24.04" / "1.0.0" / "rules").mkdir(parents=True)
    _write_yaml(
        broken_prof_cat / "ubuntu" / "24.04" / "1.0.0" / "profiles" / "p.yaml",
        {
            "profile_id": "p1",
            "name": "P1",
            "inherits_from": ["missing-parent"],
        },
    )
    res_broken_prof = runner.invoke(
        cli, ["list-profiles", "--catalog-root", str(broken_prof_cat), "--format", "json"]
    )
    assert res_broken_prof.exit_code == 0
    assert json.loads(res_broken_prof.output)[0]["rule_count"] == 0

    # show-rule ambiguous across two benchmark versions
    two_ver = _build_two_version_catalog(tmp_path / "two_ver")
    res_ambig = runner.invoke(cli, ["show-rule", "1.1.1.1", "--catalog-root", str(two_ver)])
    assert res_ambig.exit_code == 2

    # coverage --format json with multiple benchmark versions -> JSON array
    res_cov_multi = runner.invoke(
        cli, ["coverage", "--catalog-root", str(two_ver), "--format", "json"]
    )
    assert res_cov_multi.exit_code == 0
    assert len(json.loads(res_cov_multi.output)) == 2

    # validate catches OSError/ValueError when --path is a regular file
    reg_file = tmp_path / "not_a_dir.yaml"
    reg_file.write_text("a: 1\n", encoding="utf-8")
    res_val_file = runner.invoke(cli, ["validate", "--path", str(reg_file)])
    assert res_val_file.exit_code == 1

    # export to stdout and export failing OSError (output path is a directory)
    res_exp_stdout = runner.invoke(
        cli, ["export", "--catalog-root", str(valid_catalog_dir), "--format", "json"]
    )
    assert res_exp_stdout.exit_code == 0
    assert len(json.loads(res_exp_stdout.output)) == 3

    out_is_dir = tmp_path / "existing_dir"
    out_is_dir.mkdir()
    res_exp_err = runner.invoke(
        cli,
        ["export", "--catalog-root", str(valid_catalog_dir), "--output", str(out_is_dir)],
    )
    assert res_exp_err.exit_code == 1

    # programmatic main() catching click.exceptions.Exit from validate failure
    assert main(["validate", "--path", str(reg_file), "--strict-official"]) == 1

    # --release rejects PARTIAL valid_catalog_dir (exit 1) and conflicts with legacy flag (exit 2)
    res_rel_partial = runner.invoke(
        cli,
        [
            "validate",
            "--path",
            str(valid_catalog_dir),
            "--schemas-dir",
            str(SCHEMAS_DIR),
            "--release",
        ],
    )
    assert res_rel_partial.exit_code == 1
    assert (
        runner.invoke(
            cli,
            [
                "validate",
                "--path",
                str(valid_catalog_dir),
                "--release",
                "--allow-reference-approved",
            ],
        ).exit_code
        == 2
    )

    # coverage --official-baseline with valid, empty, missing, and malformed files
    base_ok = tmp_path / "official_ok.yaml"
    base_ok.write_text(
        yaml.safe_dump(
            {
                "source": "Synthetic Official Baseline v2.0.0",
                "benchmark_id": "cis-ubuntu-24.04-lts",
                "benchmark_version": "2.0.0",
                "complete_benchmark_coverage": True,
                "official_cis_ids": ["1.1.1.1", "1.1.1.2", "2.1.1"],
            }
        ),
        encoding="utf-8",
    )
    res_cov_ok = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(valid_catalog_dir),
            "--official-baseline",
            str(base_ok),
            "--format",
            "json",
        ],
    )
    assert res_cov_ok.exit_code == 0, res_cov_ok.output
    cov_ok_json = json.loads(res_cov_ok.output)
    assert cov_ok_json["dimensions"]["official_benchmark_coverage"]["available"] is True
    assert cov_ok_json["dimensions"]["official_benchmark_coverage"]["percentage"] == 100.0

    base_empty = tmp_path / "official_empty.yaml"
    base_empty.write_text(
        yaml.safe_dump(
            {
                "source": "Synthetic Official Baseline v2.0.0",
                "benchmark_id": "cis-ubuntu-24.04-lts",
                "benchmark_version": "2.0.0",
                "complete_benchmark_coverage": True,
                "official_cis_ids": [],
            }
        ),
        encoding="utf-8",
    )
    res_cov_empty = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(valid_catalog_dir),
            "--official-baseline",
            str(base_empty),
            "--format",
            "json",
        ],
    )
    assert res_cov_empty.exit_code == 0
    cov_empty_json = json.loads(res_cov_empty.output)
    assert cov_empty_json["dimensions"]["official_benchmark_coverage"]["available"] is False
    assert "empty" in cov_empty_json["dimensions"]["official_benchmark_coverage"]["notes"]

    # Missing/whitespace benchmark_id MUST be rejected across JSON, Markdown, and CLI table
    for bad_id_payload in (
        {
            "source": "Synthetic fixture only",
            "benchmark_version": "2.0.0",
            "complete_benchmark_coverage": True,
            "official_total_recommendations": 1,
            "official_cis_ids": ["1.1.1.1"],
        },
        {
            "source": "Synthetic fixture only",
            "benchmark_id": "   ",
            "benchmark_version": "2.0.0",
            "complete_benchmark_coverage": True,
            "official_total_recommendations": 1,
            "official_cis_ids": ["1.1.1.1"],
        },
    ):
        bad_id_file = tmp_path / "official_bad_id.yaml"
        bad_id_file.write_text(yaml.safe_dump(bad_id_payload), encoding="utf-8")
        res_bad_id_json = runner.invoke(
            cli,
            [
                "coverage",
                "--catalog-root",
                str(valid_catalog_dir),
                "--official-baseline",
                str(bad_id_file),
                "--format",
                "json",
            ],
        )
        assert res_bad_id_json.exit_code == 0
        bad_id_data = json.loads(res_bad_id_json.output)
        assert bad_id_data["total_official_recommendations"] is None
        assert (
            bad_id_data["dimensions"]["official_benchmark_coverage"][
                "official_total_recommendations"
            ]
            is None
        )
        assert bad_id_data["missing_rules_details"]["official_total_recommendations"] is None
        assert bad_id_data["dimensions"]["official_benchmark_coverage"]["available"] is False
        assert bad_id_data["dimensions"]["official_benchmark_coverage"]["percentage"] is None
        assert bad_id_data["missing_rules_details"]["official_extra_ids"] == []

        res_bad_id_md = runner.invoke(
            cli,
            [
                "coverage",
                "--catalog-root",
                str(valid_catalog_dir),
                "--official-baseline",
                str(bad_id_file),
                "--format",
                "markdown",
            ],
        )
        assert res_bad_id_md.exit_code == 0
        assert "**Total Official Recommendations**: `null` (unavailable)" in res_bad_id_md.output
        assert "**Official Benchmark Coverage**: N/A" in res_bad_id_md.output

        res_bad_id_tbl = runner.invoke(
            cli,
            [
                "coverage",
                "--catalog-root",
                str(valid_catalog_dir),
                "--official-baseline",
                str(bad_id_file),
                "--format",
                "table",
            ],
        )
        assert res_bad_id_tbl.exit_code == 0
        assert "N/A" in res_bad_id_tbl.output
        assert "benchmark_id" in res_bad_id_tbl.output

    # Rejected wrong-version baseline declaring 3 MUST NOT leak 3 in JSON, Markdown, or CLI table
    base_wrong_ver = tmp_path / "official_wrong_ver.yaml"
    base_wrong_ver.write_text(
        yaml.safe_dump(
            {
                "source": "Synthetic fixture only",
                "benchmark_id": "cis-ubuntu-24.04-lts",
                "benchmark_version": "1.0.0",
                "complete_benchmark_coverage": True,
                "official_total_recommendations": 3,
                "official_cis_ids": ["1.1.1.1", "1.1.1.2", "9.9.9.9"],
            }
        ),
        encoding="utf-8",
    )
    res_wv_json = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(valid_catalog_dir),
            "--official-baseline",
            str(base_wrong_ver),
            "--format",
            "json",
        ],
    )
    assert res_wv_json.exit_code == 0
    wv_data = json.loads(res_wv_json.output)
    assert wv_data["total_official_recommendations"] is None
    assert (
        wv_data["dimensions"]["official_benchmark_coverage"]["official_total_recommendations"]
        is None
    )
    assert wv_data["missing_rules_details"]["official_total_recommendations"] is None
    assert wv_data["dimensions"]["official_benchmark_coverage"]["percentage"] is None

    res_wv_md = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(valid_catalog_dir),
            "--official-baseline",
            str(base_wrong_ver),
            "--format",
            "markdown",
        ],
    )
    assert res_wv_md.exit_code == 0
    assert "**Total Official Recommendations**: `null` (unavailable)" in res_wv_md.output
    assert "**Official Benchmark Coverage**: N/A" in res_wv_md.output

    # Multi-benchmark catalog with same version and different IDs: only matching ID adopts file
    multi_cat = tmp_path / "multi_id_cat"
    shutil.copytree(
        valid_catalog_dir / "ubuntu" / "24.04" / "2.0.0",
        multi_cat / "ubuntu" / "24.04" / "2.0.0",
    )
    deb_dir = multi_cat / "debian" / "12" / "2.0.0"
    _write_yaml(
        deb_dir / "metadata.yaml",
        {
            "schema_version": "1.0.0",
            "benchmark_id": "cis-debian-12",
            "title": "CIS Debian 12 Benchmark",
            "os_family": "linux",
            "os_distribution": "debian",
            "os_version": "12",
            "benchmark_version": "2.0.0",
            "profiles": ["level-1-server"],
            "sections": [{"section_id": "1", "title": "Initial Setup", "subsections": ["1.1.1"]}],
        },
    )
    _write_yaml(
        deb_dir / "rules" / "section_1" / "1_1_1_1.yaml",
        make_valid_rule_dict(
            cis_id="1.1.1.1",
            benchmark_id="cis-debian-12",
            os_distribution="debian",
            os_version="12",
            profiles=["level-1-server"],
        ),
    )
    res_multi_base = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(multi_cat),
            "--official-baseline",
            str(base_ok),
            "--format",
            "json",
        ],
    )
    assert res_multi_base.exit_code == 0, res_multi_base.output
    multi_by_id = {r["benchmark_id"]: r for r in json.loads(res_multi_base.output)}
    assert multi_by_id["cis-ubuntu-24.04-lts"]["total_official_recommendations"] == 3
    assert (
        multi_by_id["cis-ubuntu-24.04-lts"]["dimensions"]["official_benchmark_coverage"][
            "percentage"
        ]
        == 100.0
    )
    assert multi_by_id["cis-debian-12"]["total_official_recommendations"] is None
    assert (
        multi_by_id["cis-debian-12"]["dimensions"]["official_benchmark_coverage"]["available"]
        is False
    )

    # Valid 66.67% baseline reflected cleanly across CLI table and Markdown
    base_partial = tmp_path / "official_partial.yaml"
    base_partial.write_text(
        yaml.safe_dump(
            {
                "source": "Synthetic fixture only",
                "benchmark_id": "cis-ubuntu-24.04-lts",
                "benchmark_version": "2.0.0",
                "complete_benchmark_coverage": True,
                "official_total_recommendations": 3,
                "official_cis_ids": ["1.1.1.1", "1.1.1.2", "9.9.9.9"],
            }
        ),
        encoding="utf-8",
    )
    res_part_tbl = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(valid_catalog_dir),
            "--official-baseline",
            str(base_partial),
            "--format",
            "table",
        ],
    )
    assert res_part_tbl.exit_code == 0, res_part_tbl.output
    assert "66.67%" in res_part_tbl.output
    assert "2 / 1 / 1" in res_part_tbl.output

    # Metadata fixture with official_total=5 keeps 5 in JSON, Markdown, and CLI table
    # when baseline file for wrong benchmark declares 3
    cat_total5 = tmp_path / "cat_total5"
    shutil.copytree(valid_catalog_dir, cat_total5)
    meta5_path = cat_total5 / "ubuntu" / "24.04" / "2.0.0" / "metadata.yaml"
    meta5_data = yaml.safe_load(meta5_path.read_text(encoding="utf-8"))
    meta5_data["official_total_recommendations"] = 5
    meta5_path.write_text(yaml.safe_dump(meta5_data, sort_keys=False), encoding="utf-8")
    man5_path = cat_total5 / "ubuntu" / "24.04" / "2.0.0" / "manifest.yaml"
    man5_data = yaml.safe_load(man5_path.read_text(encoding="utf-8"))
    man5_data["official_total_rules"] = 5
    man5_path.write_text(yaml.safe_dump(man5_data, sort_keys=False), encoding="utf-8")
    base_wrong_bm = tmp_path / "official_wrong_bm.yaml"
    base_wrong_bm.write_text(
        yaml.safe_dump(
            {
                "source": "Synthetic fixture only",
                "benchmark_id": "other_benchmark",
                "benchmark_version": "2.0.0",
                "complete_benchmark_coverage": True,
                "official_total_recommendations": 3,
                "official_cis_ids": ["1.1.1.1", "1.1.1.2", "9.9.9.9"],
            }
        ),
        encoding="utf-8",
    )
    res_keep5_json = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(cat_total5),
            "--official-baseline",
            str(base_wrong_bm),
            "--format",
            "json",
        ],
    )
    assert res_keep5_json.exit_code == 0
    keep5_data = json.loads(res_keep5_json.output)
    assert keep5_data["total_official_recommendations"] == 5
    assert (
        keep5_data["dimensions"]["official_benchmark_coverage"][
            "official_total_recommendations"
        ]
        == 5
    )
    assert keep5_data["missing_rules_details"]["official_total_recommendations"] == 5
    assert keep5_data["dimensions"]["official_benchmark_coverage"]["available"] is False
    assert keep5_data["dimensions"]["official_benchmark_coverage"]["percentage"] is None

    res_keep5_tbl = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(cat_total5),
            "--official-baseline",
            str(base_wrong_bm),
            "--format",
            "table",
        ],
    )
    assert res_keep5_tbl.exit_code == 0
    assert "N/A / N/A / N/A" in res_keep5_tbl.output
    assert "other_benchmark" in res_keep5_tbl.output

    # Invalid ID formats & whitespace-normalized duplicates in --official-baseline YAML/JSON
    for bad_ids, note_token in (
        (["1.1.1.1", "1..2"], "1..2"),
        (["1.1.1.1", "not-a-cis-id"], "not-a-cis-id"),
        ([123, "1.1.1.1"], "index 0"),
        (["1.1.1.1", "1.1.1.1 "], "[0, 1]"),
        (["1.1.1.1", "1.1.1.1"], "[0, 1]"),
    ):
        bad_ids_file = tmp_path / "bad_ids_baseline.yaml"
        bad_ids_file.write_text(
            yaml.safe_dump(
                {
                    "source": "Synthetic fixture only",
                    "benchmark_id": "cis-ubuntu-24.04-lts",
                    "benchmark_version": "2.0.0",
                    "complete_benchmark_coverage": True,
                    "official_total_recommendations": 2,
                    "official_cis_ids": bad_ids,
                }
            ),
            encoding="utf-8",
        )
        res_bad_json = runner.invoke(
            cli,
            [
                "coverage",
                "--catalog-root",
                str(valid_catalog_dir),
                "--official-baseline",
                str(bad_ids_file),
                "--format",
                "json",
            ],
        )
        assert res_bad_json.exit_code == 0, res_bad_json.output
        bad_j = json.loads(res_bad_json.output)
        assert bad_j["duplicate_rules"] == 0
        assert bad_j["duplicate_rule_ids"] == []
        assert bad_j["total_official_recommendations"] is None
        assert bad_j["dimensions"]["official_benchmark_coverage"]["available"] is False
        assert bad_j["dimensions"]["official_benchmark_coverage"]["percentage"] is None
        assert bad_j["dimensions"]["official_benchmark_coverage"]["matched_rules"] is None
        assert (
            bad_j["dimensions"]["official_benchmark_coverage"]["missing_official_ids_count"]
            is None
        )
        assert (
            bad_j["dimensions"]["official_benchmark_coverage"]["extra_catalog_ids_count"] is None
        )
        assert bad_j["missing_rules_details"]["official_missing_ids"] == []
        assert bad_j["missing_rules_details"]["official_extra_ids"] == []
        assert note_token in bad_j["dimensions"]["official_benchmark_coverage"]["notes"]

        res_bad_md = runner.invoke(
            cli,
            [
                "coverage",
                "--catalog-root",
                str(valid_catalog_dir),
                "--official-baseline",
                str(bad_ids_file),
                "--format",
                "markdown",
            ],
        )
        assert res_bad_md.exit_code == 0
        assert "**Official Benchmark Coverage**: N/A" in res_bad_md.output

        res_bad_tbl = runner.invoke(
            cli,
            [
                "coverage",
                "--catalog-root",
                str(valid_catalog_dir),
                "--official-baseline",
                str(bad_ids_file),
                "--format",
                "table",
            ],
        )
        assert res_bad_tbl.exit_code == 0
        assert "N/A / N/A / N/A" in res_bad_tbl.output

        # Catalog with trusted total=5 keeps 5 when rejecting invalid ID baseline
        res_bad_keep5 = runner.invoke(
            cli,
            [
                "coverage",
                "--catalog-root",
                str(cat_total5),
                "--official-baseline",
                str(bad_ids_file),
                "--format",
                "json",
            ],
        )
        assert res_bad_keep5.exit_code == 0
        keep5_bad = json.loads(res_bad_keep5.output)
        assert keep5_bad["total_official_recommendations"] == 5
        assert keep5_bad["dimensions"]["official_benchmark_coverage"]["available"] is False
        assert keep5_bad["dimensions"]["official_benchmark_coverage"]["percentage"] is None
        assert keep5_bad["duplicate_rules"] == 0

    # Valid ID not in catalog stays 50.0%
    valid_half_file = tmp_path / "valid_half_baseline.json"
    valid_half_file.write_text(
        json.dumps(
            {
                "source": "Synthetic fixture only",
                "benchmark_id": "cis-ubuntu-24.04-lts",
                "benchmark_version": "2.0.0",
                "complete_benchmark_coverage": True,
                "official_total_recommendations": 2,
                "official_cis_ids": ["1.1.1.1", "9.9.9.9"],
            }
        ),
        encoding="utf-8",
    )
    res_half_json = runner.invoke(
        cli,
        [
            "coverage",
            "--catalog-root",
            str(valid_catalog_dir),
            "--official-baseline",
            str(valid_half_file),
            "--format",
            "json",
        ],
    )
    assert res_half_json.exit_code == 0
    half_j = json.loads(res_half_json.output)
    assert half_j["dimensions"]["official_benchmark_coverage"]["percentage"] == 50.0
    assert half_j["missing_rules_details"]["official_missing_ids"] == ["9.9.9.9"]
    assert half_j["missing_rules_details"]["official_extra_ids"] == ["1.1.1.2", "2.1.1"]

    assert (
        runner.invoke(
            cli,
            [
                "coverage",
                "--catalog-root",
                str(valid_catalog_dir),
                "--official-baseline",
                str(tmp_path / "missing_baseline.yaml"),
            ],
        ).exit_code
        == 2
    )


def test_cli_compare_versions_formats_and_error_cases(tmp_path: Path) -> None:
    runner = CliRunner()
    cat_root = _build_two_version_catalog(tmp_path / "cat")

    # Diff table and yaml outputs
    for fmt in ("table", "yaml"):
        res = runner.invoke(
            cli,
            [
                "compare-versions",
                "--catalog-root",
                str(cat_root),
                "--old-version",
                "1.0.0",
                "--new-version",
                "2.0.0",
                "--format",
                fmt,
            ],
        )
        assert res.exit_code == 0, res.output

    # Mapping file table and json outputs + missing/invalid mapping files
    mapping_file = _write_yaml(
        tmp_path / "mapping.yaml",
        {
            "schema_version": "1.0.0",
            "mapping_id": "test-v1-to-v2",
            "verification_status": "REFERENCE_VERIFIED",
            "source_benchmark": {"benchmark_id": "cis_ubuntu", "benchmark_version": "1.0.0"},
            "target_benchmark": {"benchmark_id": "cis_ubuntu", "benchmark_version": "2.0.0"},
            "summary": {"v1_total_controls": 1, "v2_total_controls": 1},
            "v1_to_v2_mappings": [
                {"v1_cis_id": "1.1.1.1", "v2_cis_ids": ["1.1.1.1"], "change_type": "unchanged"},
            ],
        },
    )
    for fmt in ("table", "json"):
        res_m = runner.invoke(
            cli, ["compare-versions", "--mapping-file", str(mapping_file), "--format", fmt]
        )
        assert res_m.exit_code == 0, res_m.output

    assert (
        runner.invoke(
            cli, ["compare-versions", "--mapping-file", str(tmp_path / "missing.yaml")]
        ).exit_code
        == 2
    )
    bad_map = tmp_path / "bad_map.yaml"
    bad_map.write_text("bad: [1\n", encoding="utf-8")
    assert (
        runner.invoke(cli, ["compare-versions", "--mapping-file", str(bad_map)]).exit_code == 1
    )

    # Usage & missing path / version errors
    old_dir = cat_root / "ubuntu" / "24.04" / "1.0.0"
    new_dir = cat_root / "ubuntu" / "24.04" / "2.0.0"
    assert runner.invoke(cli, ["compare-versions"]).exit_code == 2
    assert runner.invoke(cli, ["compare-versions", "--old-path", str(old_dir)]).exit_code == 2
    assert (
        runner.invoke(
            cli,
            [
                "compare-versions",
                "--old-path",
                str(tmp_path / "no_old"),
                "--new-path",
                str(new_dir),
            ],
        ).exit_code
        == 2
    )
    assert (
        runner.invoke(
            cli,
            [
                "compare-versions",
                "--old-path",
                str(old_dir),
                "--new-path",
                str(tmp_path / "no_new"),
            ],
        ).exit_code
        == 2
    )
    assert (
        runner.invoke(
            cli,
            [
                "compare-versions",
                "--catalog-root",
                str(cat_root),
                "--old-version",
                "9.9.9",
                "--new-version",
                "2.0.0",
            ],
        ).exit_code
        == 2
    )
    assert (
        runner.invoke(
            cli,
            [
                "compare-versions",
                "--catalog-root",
                str(cat_root),
                "--old-version",
                "1.0.0",
                "--new-version",
                "9.9.9",
            ],
        ).exit_code
        == 2
    )
