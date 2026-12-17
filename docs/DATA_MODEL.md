# Master Rule Data Model

## 1. Overview

The **Master Rule Data Model** defines a canonical, OS-agnostic structure for representing CIS Benchmark recommendations. Every rule is uniquely keyed by `rule_uid` and organized into **9 logical field groups** (Sections 6.1–6.9 of the project specification) plus **3 orthogonal status dimensions** (Section 7).

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    BENCHMARK_METADATA ||--|| BENCHMARK_MANIFEST : "inventories"
    BENCHMARK_METADATA ||--o{ PROFILE : "defines"
    BENCHMARK_METADATA ||--o{ RULE : "contains"
    PROFILE }o--o{ RULE : "selects / excludes"
    RULE ||--o{ EVIDENCE_FIXTURE : "verified by"
    RULE }o--o{ RULE : "depends on / conflicts / supersedes"

    BENCHMARK_METADATA {
        string benchmark_id
        string benchmark_version
        string os_distribution
        string os_version
        string verification_status
    }
    PROFILE {
        string profile_id
        string title
        int_or_str level
        string target_environment
    }
    RULE {
        string rule_uid PK
        string cis_id
        string title
        string section_id
        string subsection_id
        string assessment_type
        string severity
        string verification_status
        string implementation_status
    }
    EVIDENCE_FIXTURE {
        string evidence_id PK
        string rule_uid FK
        boolean simulated
        string expected_assessment_result
    }
```

## 3. Global Primary Key: `rule_uid` vs `cis_id`

`cis_id` (e.g., `1.1.1.1`) is **not** globally unique—different CIS Benchmarks (Ubuntu 22.04 vs. 24.04, or v1.0.0 vs. v2.0.0, or Ubuntu vs. RHEL) reuse or renumber CIS IDs. Therefore:

- **`rule_uid`** is the mandatory global primary key across the entire catalog:
  - Format: `cis.<os_distribution>.<os_version>.v<major>_<minor>_<patch>.<cis_id_underscored>`
  - Regex: `^cis\.[a-z0-9_-]+\.[a-z0-9_.-]+\.v\d+_\d+_\d+\.[0-9]+(?:_[0-9]+)*$` (see [rule.schema.json](file:///home/hlp0609/Documents/do_an/schemas/rule.schema.json))
  - Example: `cis.ubuntu.24.04.v2_0_0.1_1_1_1`
- **`cis_id`** is unique *within* a single `(benchmark_id, benchmark_version)` pair and preserves the official CIS numbering (e.g., `1.1.1.1`).

## 4. Field Groups (Sections 6.1–6.9)

| Group | Purpose | Key Fields |
|---|---|---|
| **6.1 Identification** | Unique identity, taxonomy, and profile membership | `schema_version`, `rule_uid`, `cis_id`, `title`, `benchmark_id`, `benchmark_version`, `os_family`, `os_distribution`, `os_version`, `section_id`, `subsection_id`, `category`, `profiles`, `tags` |
| **6.2 Documentation** | Technical context, source provenance, and licensing | `description`, `rationale`, `security_objective`, `impact`, `references`, `source_location`, `source_version`, `source_checksum`, `source_license`, `last_verified_at`, `content_origin` |
| **6.3 Classification** | Risk, automation, and maturity metadata | `assessment_type`, `severity`, `severity_source`, `severity_rationale`, `control_family`, `automation_supported`, `verification_status`, `implementation_status` |
| **6.4 Applicability** | Pre-assessment eligibility & inter-rule relations | `supported_operating_systems`, `supported_os_versions`, `supported_profiles`, `required_packages`, `required_services`, `required_capabilities`, `applicability_conditions`, `dependencies`, `conflicts`, `alternative_group`, `not_applicable_conditions` |
| **6.5 Audit Specification** | Declarative evidence collection and comparison | `audit_method`, `collector_type`, `required_evidence`, `evidence_schema`, `expected_state`, `evaluation_operator`, `evaluation_conditions`, `configuration_precedence`, `privilege_requirements`, `timeout`, `error_handling`, `manual_review_requirements` |
| **6.6 Evaluation Logic** | Outcome conditions and configuration state layers | `evaluation_logic` (`pass_when`, `fail_when`, `not_applicable_when`, `manual_review_when`, `error_when`, `unknown_when`, `state_layers`) |
| **6.7 Remediation Metadata** | Safe, non-executed change guidance | `remediation_summary`, `recommended_state`, `remediation_type`, `remediation_impact`, `change_risk`, `approval_required`, `backup_required`, `restart_required`, `reboot_required`, `rollback_supported`, `rollback_notes`, `post_remediation_validation` |
| **6.8 Testing Metadata** | Simulated verification fixtures and test status | `test_cases`, `pass_fixtures`, `fail_fixtures`, `not_applicable_fixtures`, `error_fixtures`, `edge_cases`, `regression_cases`, `test_status`, `last_tested_at` |
| **6.9 Lifecycle Management** | Audit trail, versioning, and supersession | `created_at`, `updated_at`, `introduced_in`, `modified_in`, `deprecated_in`, `supersedes`, `superseded_by`, `maintainer`, `review_status`, `change_history` |

## 5. Independent Status Models (Section 7)

The catalog enforces strict separation between three orthogonal status enums:

1. **`assessment_result`** (in `evidence.schema.json` / runtime results):
   `PASS`, `FAIL`, `NOT_APPLICABLE`, `MANUAL_REVIEW`, `ERROR`, `UNKNOWN`
2. **`verification_status`** (source accuracy of the rule definition):
   `UNVERIFIED`, `REFERENCE_VERIFIED`, `OFFICIALLY_VERIFIED`, `SOURCE_CONFLICT`, `NEEDS_REVIEW`
3. **`implementation_status`** (catalog authoring & QA completeness):
   `DRAFT`, `DEFINED`, `VALIDATED`, `TESTED`, `APPROVED`, `DEPRECATED`

> **Invariant**: A rule with `implementation_status: APPROVED` can never have `verification_status: UNVERIFIED`. Equally, an `APPROVED` rule does not imply any real host has `PASS`ed the check.

## 6. State Layers (Section 6.6)

To avoid naive file-only checks that miss runtime overrides or reboot persistence bugs, every rule models six explicit state layers under `evaluation_logic.state_layers`:

- `effective_runtime`: Live kernel/daemon/process state currently active on the host.
- `declared_config`: Primary configuration file values (e.g., `/etc/ssh/sshd_config`).
- `persistent_reboot`: Whether configuration persists across reboots (e.g., `/etc/sysctl.d/*.conf` vs. transient `sysctl -w`).
- `os_default`: Distribution default behavior when no explicit configuration exists.
- `override_files`: Drop-in or higher-precedence override files (e.g., `*.d/*.conf`).
- `environment_conditions`: Container/VM/cloud/desktop conditions affecting applicability or evaluation.
