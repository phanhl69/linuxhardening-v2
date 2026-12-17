# Architecture and Research Decision Log

This log records key research, schema, and architectural decisions made during the construction of the **CIS Benchmark Master Rule Catalog**.

---

## ADR-001: Pinning Reference Sources and Separating v1.0.0 from v2.0.0

- **Date**: 2026-12-17
- **Status**: Accepted
- **Context**:
  - Public metadata from `cisecurity.org` confirms CIS Ubuntu Linux 24.04 LTS Benchmark `v2.0.0` was published on `2026-05-28T14:03:11Z`, while the PDF (`CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0.pdf`) is behind a CIS WorkBench login gate.
  - `ComplianceAsCode/content` (`controls/cis_ubuntu2404.yml`, 312 controls) targets **v1.0.0**, whereas `ansible-lockdown/UBUNTU24-CIS` and `ansible-lockdown/UBUNTU24-CIS-Audit` target **v2.0.0** (333 controls).
- **Decision**:
  - Use `UBUNTU24-CIS` (`adabadb62e57fdeba26ba97f6a6eb32f621ce22e`) and `UBUNTU24-CIS-Audit` (`2653bd66423fac301af4e79824c21a4193977e28`) as the pinned v2.0.0 reference sources, setting `verification_status: REFERENCE_VERIFIED` and `official_total_rules: null` until an authorized official CIS v2.0.0 PDF/XML is supplied.
  - Keep `ComplianceAsCode/content` (`80de6f3d1ee9eddfa83858d0631e5f0f0d959573`) strictly isolated in `mappings/v1.0.0_to_v2.0.0.yaml` for version-diff traceability.
- **Consequences**:
  - Prevents version contamination (111 shared CIS IDs between v1.0.0 and v2.0.0 have modified or completely reassigned requirements).
  - Maintains honest verification reporting (`REFERENCE_VERIFIED` rather than `OFFICIALLY_VERIFIED`).

---

## ADR-002: Immutable Global Rule UID Format

- **Date**: 2026-12-17
- **Status**: Accepted
- **Context**:
  - Comparing v1.0.0 (312 controls) against v2.0.0 (333 controls) proves that CIS IDs are renumbered, swapped (`5.1.17` <-> `5.1.18`), split (`3.3.1`–`3.3.11` -> 26 controls), and reassigned (`1.5.1` ASLR -> `fs.protected_hardlinks`).
- **Decision**:
  - Use `rule_uid` format `cis.<os_distribution>.<os_version>.v<major>_<minor>_<patch>.<cis_id_with_underscores>`, specifically `cis.ubuntu.24.04.v2_0_0.<cis_id_with_underscores>` (e.g., `cis.ubuntu.24.04.v2_0_0.1_1_1_1`).
- **Consequences**:
  - Every rule has a globally unique primary key across OS distributions and benchmark versions while preserving deterministic lookup from `cis_id`.

---

## ADR-003: Profile Inheritance Model and Dedicated-Task Tag Extraction

- **Date**: 2026-12-17
- **Status**: Accepted
- **Context**:
  - In CIS Benchmarks and `UBUNTU24-CIS-Audit` (`meta.server` / `meta.workstation`), Level 2 profiles inherit Level 1 profiles (`level2-server` inherits `level1-server`; `level2-workstation` inherits `level1-workstation`).
  - In `UBUNTU24-CIS`, 12 shared helper tasks (notably `3.3.x` spanning all 26 sysctl rules) carry combined profile tags across multiple `rule_*` tags.
- **Decision**:
  - Model 4 canonical profile IDs (`level1-server`, `level2-server`, `level1-workstation`, `level2-workstation`) with explicit `inherits_from` chains in `profiles/*.yaml`.
  - Extract base profile applicability from dedicated single-rule tasks and `UBUNTU24-CIS-Audit` `meta.server`/`meta.workstation`, then resolve effective membership via inheritance (`level1-server`: 259, `level2-server`: 333, `level1-workstation`: 249, `level2-workstation`: 331).
- **Consequences**:
  - Eliminates false-positive profile mismatches caused by multi-rule Ansible helper tasks while keeping profile definitions DRY.

---

## ADR-004: Honest Severity Attribution Without Official CIS Severity

- **Date**: 2026-12-17
- **Status**: Accepted
- **Context**:
  - CIS Benchmarks do not publish standardized CVSS/Critical/High/Medium/Low severity labels in the reference implementations.
- **Decision**:
  - Require `severity_source` and `severity_rationale` on every rule. Project-assigned severities are explicitly marked `severity_source: project_derived` (or `unrated`) and are never represented as official CIS severities.
- **Consequences**:
  - Preserves strict transparency for compliance and risk consumers.

---

## ADR-005: Declarative Audit Specifications Without Arbitrary Shell Execution

- **Date**: 2026-12-17
- **Status**: Accepted
- **Context**:
  - Reference audit checks in `UBUNTU24-CIS-Audit` mix typed `syver` checks (`file`, `package`, `service`, `kernel-param`, `mount`) with shell `command` checks.
- **Decision**:
  - Normalize all rule audit specifications into declarative collector types (`file_content`, `file_permissions`, `kernel_parameter`, `mount_options`, `package_state`, `service_state`, `command_probe`, `manual_review`, etc.) with explicit `evaluation_operator` and `evaluation_logic` covering `PASS`, `FAIL`, `NOT_APPLICABLE`, `MANUAL_REVIEW`, `ERROR`, and `UNKNOWN`.
  - Never execute arbitrary shell code from rule files inside the catalog validator or CLI.
- **Consequences**:
  - Enables cross-platform catalog validation (even on non-Ubuntu hosts) and safe future integration with an isolated evidence collector.
