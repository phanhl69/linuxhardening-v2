# Rule Lifecycle Management

## 1. Overview

Every rule in the Master Rule Catalog progresses through two **independent** status tracks—**Implementation Status** (authoring and QA maturity) and **Verification Status** (source accuracy)—before it is eligible for production compliance reporting. Lifecycle transitions are tracked via `created_at`, `updated_at`, `introduced_in`, `modified_in`, `deprecated_in`, `supersedes`, `superseded_by`, `review_status`, and `change_history`.

## 2. Implementation Status State Machine

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Rule stub created
    DRAFT --> DEFINED: All 9 field groups populated
    DEFINED --> VALIDATED: Passes JSON Schema & semantic validation
    VALIDATED --> TESTED: Simulated test fixtures pass
    TESTED --> APPROVED: Review APPROVED & OFFICIALLY_VERIFIED
    APPROVED --> DEPRECATED: Superseded or retired in newer benchmark
    DEFINED --> DEPRECATED: Obsolete before approval
    VALIDATED --> DEFINED: Schema or logic revision needed
    TESTED --> DEFINED: Test failure or spec update
```

### Stage Definitions
- **`DRAFT`**: Initial placeholder or partial metadata; not ready for evaluation.
- **`DEFINED`**: Complete declarative specification (`evaluation_logic`, `expected_state`, `remediation_summary`, etc.).
- **`VALIDATED`**: Passes structural validation ([rule.schema.json](../schemas/rule.schema.json)) and cross-rule semantic validation. Valid without an official CIS PDF.
- **`TESTED`**: Has verified simulated fixtures (`pass_fixtures`, `fail_fixtures`, etc.) and `test_status: PASSING`.
- **`APPROVED`**: Peer-reviewed (`review_status: APPROVED`) and officially verified against CIS (`verification_status: OFFICIALLY_VERIFIED`). Ready for downstream Assessment Engine consumption. Rules without official CIS reconciliation remain `VALIDATED` (never `APPROVED`).
- **`DEPRECATED`**: Retained for historical audit reproducibility; never deleted from the repository. Uses `deprecated_in` and `superseded_by`.

## 3. Verification Status State Machine

```mermaid
stateDiagram-v2
    [*] --> UNVERIFIED: Initial entry without verified source
    UNVERIFIED --> REFERENCE_VERIFIED: Confirmed against vetted secondary sources
    UNVERIFIED --> OFFICIALLY_VERIFIED: Confirmed against official CIS Benchmark
    REFERENCE_VERIFIED --> OFFICIALLY_VERIFIED: Official CIS document reconciled
    REFERENCE_VERIFIED --> SOURCE_CONFLICT: Secondary sources disagree
    OFFICIALLY_VERIFIED --> NEEDS_REVIEW: New errata or benchmark update
    SOURCE_CONFLICT --> OFFICIALLY_VERIFIED: Resolved via official CIS source
    SOURCE_CONFLICT --> NEEDS_REVIEW: Escalated for maintainer adjudication
    NEEDS_REVIEW --> REFERENCE_VERIFIED: Re-verified against reference
    NEEDS_REVIEW --> OFFICIALLY_VERIFIED: Re-verified against official source
```

## 4. Separation from Runtime `assessment_result`

Catalog lifecycle states must never be confused with runtime host compliance results:

| Dimension | Values | Answered Question |
|---|---|---|
| `implementation_status` | `DRAFT`, `DEFINED`, `VALIDATED`, `TESTED`, `APPROVED`, `DEPRECATED` | Is the rule complete, validated, tested, and approved in the catalog? |
| `verification_status` | `UNVERIFIED`, `REFERENCE_VERIFIED`, `OFFICIALLY_VERIFIED`, `SOURCE_CONFLICT`, `NEEDS_REVIEW` | How thoroughly has the rule been verified against CIS and reference sources? |
| `assessment_result` | `PASS`, `FAIL`, `NOT_APPLICABLE`, `MANUAL_REVIEW`, `ERROR`, `UNKNOWN` | What was the outcome when evaluating a target (or simulated) system's evidence? |

## 5. Deprecation and Supersession Policy

Rules from older benchmarks are **never deleted** when a new benchmark version is released:
1. Keep the older rule file intact under its original benchmark directory (`benchmarks/<distro>/<os_ver>/<old_ver>/rules/...`).
2. Mark `implementation_status: DEPRECATED` and populate `deprecated_in` when retiring a rule within an active lifecycle.
3. Link `supersedes` (on the new rule) and `superseded_by` (on the old rule) using exact `rule_uid` values.
4. Record every lifecycle change in `change_history` with `date`, `author`, `change_type`, and `summary`.
