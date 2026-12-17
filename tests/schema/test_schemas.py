"""JSON Schema validation tests (handles both sample and repo schemas)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests.conftest import SCHEMAS_DIR, make_valid_rule_dict

from cis_catalog.loaders import CatalogLoader
from cis_catalog.validators import SchemaValidator

pytestmark = pytest.mark.schema


def test_schema_validator_with_sample_json_schema(tmp_path: Path) -> None:
    sample_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "required": ["rule_uid", "cis_id", "title"],
        "properties": {
            "rule_uid": {"type": "string", "minLength": 5},
            "cis_id": {"type": "string"},
            "title": {"type": "string"},
        },
    }
    (tmp_path / "rule.schema.json").write_text(
        json.dumps(sample_schema), encoding="utf-8"
    )
    validator = SchemaValidator(tmp_path)
    assert validator.has_schema("rule")

    valid_issues = validator.validate_data(
        make_valid_rule_dict(), schema_kind="rule", file_path="ok.yaml"
    )
    assert valid_issues == []

    bad = make_valid_rule_dict()
    del bad["title"]
    bad["rule_uid"] = "x"
    invalid_issues = validator.validate_data(
        bad, schema_kind="rule", file_path="bad.yaml"
    )
    assert len(invalid_issues) == 2
    assert {i.field_path for i in invalid_issues} == {"rule_uid", "title"}


def test_repository_schemas_validate_fixture_catalog(valid_catalog_dir: Path) -> None:
    if not SCHEMAS_DIR.exists() or not any(SCHEMAS_DIR.glob("*.schema.json")):
        pytest.skip("Repository schemas/ directory not yet populated by schema designer")

    validator = SchemaValidator(SCHEMAS_DIR)
    catalog = CatalogLoader().load_catalog(valid_catalog_dir, strict=False)
    for bm in catalog.benchmarks:
        if validator.has_schema("benchmark") and bm.metadata_raw is not None:
            issues = validator.validate_data(
                bm.metadata_raw,
                schema_kind="benchmark",
                file_path=str(bm.metadata_path),
            )
            assert issues == []
        if validator.has_schema("profile"):
            for prof in bm.profile_records:
                issues = validator.validate_data(
                    prof.raw_data,
                    schema_kind="profile",
                    file_path=str(prof.file_path),
                )
                assert issues == []
        if validator.has_schema("rule"):
            for rec in bm.rule_records:
                issues = validator.validate_data(
                    rec.raw_data,
                    schema_kind="rule",
                    file_path=str(rec.file_path),
                )
                assert issues == []

            # Negative check: rule.schema.json enforces OFFICIALLY_VERIFIED + review APPROVED
            r_ref_approved = dict(bm.rule_records[0].raw_data)
            r_ref_approved["verification_status"] = "REFERENCE_VERIFIED"
            r_ref_approved["implementation_status"] = "APPROVED"
            ref_issues = validator.validate_data(r_ref_approved, schema_kind="rule")
            assert any(i.field_path == "verification_status" for i in ref_issues)
