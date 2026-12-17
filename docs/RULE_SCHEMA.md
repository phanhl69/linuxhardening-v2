# Rule JSON Schema Reference (`rule.schema.json`)

## 1. Schema Overview

The catalog defines four **JSON Schema Draft 2020-12** contracts under `schemas/`:

1. [rule.schema.json](file:///home/hlp0609/Documents/do_an/schemas/rule.schema.json) — Individual rule YAML files (`rules/section_*/<cis_id>.yaml`).
2. [benchmark.schema.json](file:///home/hlp0609/Documents/do_an/schemas/benchmark.schema.json) — Both `metadata.yaml` and `manifest.yaml` via mutually exclusive `oneOf` branches.
3. [profile.schema.json](file:///home/hlp0609/Documents/do_an/schemas/profile.schema.json) — Profile definitions under `profiles/*.yaml`.
4. [evidence.schema.json](file:///home/hlp0609/Documents/do_an/schemas/evidence.schema.json) — Simulated evidence payloads and test fixtures.

All schemas currently use `schema_version: "1.0.0"` (`^\d+\.\d+\.\d+$`) and enforce `additionalProperties: false` on top-level objects so typos and undocumented fields fail immediately.

## 2. Core Identifiers and Formats

| Field | Pattern / Enum | Example |
|---|---|---|
| `schema_version` | `^\d+\.\d+\.\d+$` | `"1.0.0"` |
| `benchmark_id` | `^[a-z0-9][a-z0-9.-]*$` | `"cis-ubuntu-24.04-lts"` |
| `benchmark_version` | `^\d+\.\d+\.\d+$` | `"2.0.0"` |
| `rule_uid` | `^cis\.[a-z0-9_-]+\.[a-z0-9_.-]+\.v\d+_\d+_\d+\.[0-9]+(?:_[0-9]+)*$` | `"cis.ubuntu.24.04.v2_0_0.1_1_1_1"` |
| `cis_id` | `^\d+(?:\.\d+)+$` | `"1.1.1.1"` |
| `os_family` | `["linux"]` | `"linux"` |
| `os_distribution` | `["ubuntu", "debian", "rhel", "rocky-linux", "almalinux", "amazon-linux", "suse"]` | `"ubuntu"` |
| `section_id` | `^\d+$` | `"1"` |
| `subsection_id` | `^\d+(?:\.\d+)+$` | `"1.1.1"` |
| `profiles` | non-empty unique array, `^[a-z0-9][a-z0-9-]*$` | `["level1-server", "level2-server"]` |

## 3. Enumerations

### 3.1. Provenance & Classification
- **`content_origin`**: `official_metadata_only`, `paraphrased_from_reference`, `project_authored`
- **`assessment_type`**: `Automated`, `Manual`, `Hybrid`
- **`severity`**: `Critical`, `High`, `Medium`, `Low`, `Informational`, `Unrated`
- **`severity_source`**: `cis_official`, `project_derived`, `nvd_cvss`, `vendor_advisory`, `unrated`
- **`verification_status`**: `UNVERIFIED`, `REFERENCE_VERIFIED`, `OFFICIALLY_VERIFIED`, `SOURCE_CONFLICT`, `NEEDS_REVIEW`
- **`implementation_status`**: `DRAFT`, `DEFINED`, `VALIDATED`, `TESTED`, `APPROVED`, `DEPRECATED`

### 3.2. Declarative Audit & Evaluation Vocabulary
- **`audit_method`**:
  `file_existence`, `file_permissions`, `file_ownership`, `package_state`, `service_state`, `kernel_parameter`, `kernel_module`, `mount_configuration`, `configuration_value`, `user_group_attributes`, `command_output_declarative`, `composite_logic`, `manual_verification`
- **`evaluation_operator`**:
  `equals`, `not_equals`, `matches_regex`, `not_matches_regex`, `contains`, `not_contains`, `in_set`, `not_in_set`, `subset_of`, `superset_of`, `gt`, `gte`, `lt`, `lte`, `is_true`, `is_false`, `exists`, `not_exists`, `mode_max_permissive`, `and`, `or`, `not`, `manual`

### 3.3. Remediation, Testing & Lifecycle
- **`change_risk`**: `Low`, `Medium`, `High`, `Critical`
- **`test_status`**: `NOT_TESTED`, `PASSING`, `FAILING`, `PARTIAL`, `SKIPPED`
- **`review_status`**: `PENDING`, `IN_REVIEW`, `APPROVED`, `CHANGES_REQUESTED`

## 4. Conditional Schema Rules (`allOf` / `if` / `then`)

`rule.schema.json` enforces the following conditional invariants directly at the schema level:

1. **Approval requires verification**:
   - **If** `implementation_status == "APPROVED"`
   - **Then** `verification_status` MUST NOT be `"UNVERIFIED"`.
2. **Automated rules require automation support and tests**:
   - **If** `assessment_type == "Automated"`
   - **Then** `automation_supported` MUST be `true` AND `test_cases` MUST contain at least 1 item (`minItems: 1`).
3. **Manual rules require reviewer instructions**:
   - **If** `assessment_type == "Manual"`
   - **Then** `manual_review_requirements` MUST be present and non-empty (non-empty string, array with `minItems: 1`, or object with `minProperties: 1`).

## 5. Companion Schemas

### 5.1. `benchmark.schema.json`
Validates two distinct document types using `oneOf`:
- **`benchmark_metadata` (`metadata.yaml`)**: Benchmark identity, supported architectures, `source_verification` flags and references, `profiles`, and hierarchical `sections`.
- **`benchmark_manifest` (`manifest.yaml`)**: Inventory of rule files (`rules[]`), `manifest_status` (`COMPLETE`, `PARTIAL`, `DRAFT`, `UNVERIFIED`), `official_total_rules` (integer or `null` when official count is unverified), `catalog_total_rules`, section-level counts, and `blockers`.

### 5.2. `profile.schema.json`
Validates profile files (`profiles/*.yaml`), capturing `profile_id`, `level`, `target_environment`, `inherits_from`, `included_rules`, `excluded_rules`, and optional `rule_overrides`.

### 5.3. `evidence.schema.json`
Validates simulated evidence payloads and fixtures, capturing `evidence_id`, `rule_uid`, `simulated`, `collector_type`, `collected_at`, `target_context`, `state_layers`, `observations`, `collection_errors`, and `expected_assessment.assessment_result` (`PASS`, `FAIL`, `NOT_APPLICABLE`, `MANUAL_REVIEW`, `ERROR`, `UNKNOWN`).
