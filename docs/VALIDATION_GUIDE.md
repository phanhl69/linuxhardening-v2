# Validation Guide

## 1. Two-Tier Validation Architecture

The catalog enforces data integrity through a two-tier validation pipeline combining **JSON Schema Draft 2020-12** structural checks with **Python semantic validation** across the full repository:

```mermaid
flowchart TD
    Files["YAML Files (metadata, manifest, profiles, rules, evidence)"] --> SafeLoad["yaml.safe_load (No Arbitrary Code Execution)"]
    SafeLoad --> Tier1["Tier 1: JSON Schema Validation (Draft 2020-12)"]
    Tier1 --> S1["rule.schema.json"]
    Tier1 --> S2["benchmark.schema.json"]
    Tier1 --> S3["profile.schema.json"]
    Tier1 --> S4["evidence.schema.json"]
    Tier1 --> Tier2["Tier 2: Semantic & Cross-File Validation"]
    Tier2 --> C1["Unique rule_uid & per-benchmark cis_id"]
    Tier2 --> C2["Profile & Section existence checks"]
    Tier2 --> C3["Dependency & Supersedes DAG cycle check"]
    Tier2 --> C4["Manifest <-> Rule file consistency"]
    Tier2 --> C5["Licensing & Content Provenance checks"]
    Tier2 --> Report["Structured Validation Report (File Path + Field + Error)"]
```

## 2. Tier 1: JSON Schema Checks

All four schemas live in `schemas/` and are validated against the Draft 2020-12 meta-schema (`Draft202012Validator.check_schema`):

- [rule.schema.json](../schemas/rule.schema.json):
  - Enforces all required fields across Sections 6.1–6.9.
  - Rejects unknown top-level keys (`additionalProperties: false`) to catch typos immediately.
  - Validates regex formats (`rule_uid`, `cis_id`, `benchmark_id`, `schema_version`, `benchmark_version`) and ISO 8601 `date-time` fields.
  - Enforces strict enums (`os_distribution`, `assessment_type`, `severity`, `severity_source`, `verification_status`, `implementation_status`, `audit_method`, `evaluation_operator`, `content_origin`).
  - Enforces conditional invariants:
    1. `implementation_status == "APPROVED"` requires `verification_status == "OFFICIALLY_VERIFIED"` and `review_status == "APPROVED"` (`VALIDATED` rules remain valid without an official CIS PDF).
    2. `assessment_type == "Automated"` requires `automation_supported == true` and `len(test_cases) >= 1`.
    3. `assessment_type == "Manual"` requires non-empty `manual_review_requirements`.
- [benchmark.schema.json](../schemas/benchmark.schema.json):
  - Validates both `metadata.yaml` and `manifest.yaml` via mutually exclusive `oneOf` definitions.
  - Allows `official_total_rules: null` when official totals are not yet verified, preventing fabricated coverage percentages.
- [profile.schema.json](../schemas/profile.schema.json):
  - Validates profile metadata, inheritance lists, explicit rule inclusions/exclusions, and profile overrides.
- [evidence.schema.json](../schemas/evidence.schema.json):
  - Validates simulated evidence fixtures, multi-layer state snapshots, collection error records, and `expected_assessment.assessment_result`.

## 3. Tier 2: Semantic & Cross-File Validation Rules

The Python validator (`cis-catalog validate`) checks invariants that single-document JSON Schema cannot express alone:

| Check | Failure Condition Detected |
|---|---|
| **Duplicate `rule_uid`** | Two rule files anywhere in the catalog share the same `rule_uid`. |
| **Duplicate `cis_id`** | Two rules in the same `(benchmark_id, benchmark_version)` share a `cis_id`. |
| **Invalid Profile** | A rule references a profile in `profiles` or `supported_profiles` not defined in `profiles/*.yaml` or `metadata.yaml`. |
| **Invalid Section** | A rule's `section_id` or `subsection_id` does not match the benchmark's declared sections, or its directory path mismatches `section_id`. |
| **Invalid / Circular Dependencies** | `dependencies` or `conflicts` point to non-existent `rule_uid`s, or `dependencies` / `inherits_from` form a cycle. |
| **Invalid Alternative Groups** | An `alternative_group` has inconsistent or dangling member references. |
| **Inconsistent Benchmark Metadata** | A rule's `benchmark_id`, `benchmark_version`, `os_distribution`, or `os_version` disagrees with its parent `metadata.yaml`. |
| **Manifest Drift / Missing Manifest** | Missing `manifest.yaml`/`manifest.yml` (under `--release` release acceptance), `manifest.yaml` schema errors, missing or mismatched `sha256` checksums (`MANIFEST_MISSING_CHECKSUM`, `MANIFEST_CHECKSUM_MISMATCH`), `catalog_total_rules` / section count mismatches, or two-way section/profile/file/UID/CIS ID/status parity drift (`COMPLETE` enforces full two-way parity; `PARTIAL` validates indexed subset parity). |
| **Unverified Approved Rule** | Any rule marked `implementation_status: APPROVED` without `verification_status: OFFICIALLY_VERIFIED` and `review_status: APPROVED` (`--allow-reference-approved` is available only for legacy compatibility). |
| **Missing Source References / Restricted Content** | Missing `references`, empty `source_license`, or unpermitted verbatim content flags. |
| **Error-Handling Safety** | Automated rules whose `error_handling` defaults missing/inaccessible evidence to `PASS` are rejected. |

## 4. Error Reporting Standard

Every validation error MUST report:
- **File path** (relative to the repository root, e.g., `benchmarks/ubuntu/24.04/2.0.0/rules/section_1/1.1.1.1.yaml`)
- **JSON/YAML field path** (e.g., `evaluation_logic.state_layers.effective_runtime` or `verification_status`)
- **Rule / Document identifier** (`rule_uid` / `profile_id` / `benchmark_id`)
- **Clear remediation message** explaining why validation failed.

## 5. Running Validation

```bash
# Validate the entire catalog via CLI
cis-catalog validate

# Validate schemas directly with Python jsonschema
python3 -c "
import json
from pathlib import Path
from jsonschema import Draft202012Validator
for p in sorted(Path('schemas').glob('*.schema.json')):
    Draft202012Validator.check_schema(json.loads(p.read_text()))
    print('VALID SCHEMA:', p)
"
```
