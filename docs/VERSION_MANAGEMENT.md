# Benchmark Version Management

## 1. Multi-OS and Multi-Version Architecture

The catalog is structured to host multiple Linux distributions, OS releases, and CIS Benchmark versions simultaneously without collisions or data loss:

```text
benchmarks/
├── ubuntu/
│   ├── 20.04/           # Future verified benchmark
│   ├── 22.04/           # Future verified benchmark
│   ├── 24.04/
│   │   └── 2.0.0/       # Initial verified target
│   └── 26.04/           # Future verified benchmark
├── debian/
├── rhel/
├── rocky-linux/
├── almalinux/
├── amazon-linux/
└── suse/
```

Each `(os_distribution, os_version, benchmark_version)` tuple has its own isolated directory containing `metadata.yaml`, `manifest.yaml`, `profiles/`, `rules/`, and `mappings/`.

> **Zero-Placeholder Policy**: Directories or rules for unresearched distributions (e.g., Debian, RHEL) must never be populated with fabricated or placeholder rules. New benchmarks are added only when verified sources exist.

## 2. Versioning Rules

- **Schema Version (`schema_version`)**: Follows Semantic Versioning (`MAJOR.MINOR.PATCH`, currently `"1.0.0"`). Breaking schema changes increment `MAJOR`; backward-compatible additions increment `MINOR`; documentation/clarification fixes increment `PATCH`.
- **Benchmark Version (`benchmark_version`)**: Matches the official CIS Benchmark version (`^\d+\.\d+\.\d+$`, e.g., `"2.0.0"`).
- **Rule UID Immutability**: Once published, a `rule_uid` (e.g., `cis.ubuntu.24.04.v2_0_0.1_1_1_1`) embeds the distribution, OS version, benchmark version, and CIS ID. It is immutable across time.

## 3. Historical Preservation

Older benchmark versions are **never deleted** when a newer benchmark version is onboarded. Historical compliance reports must be able to resolve the exact rule criteria, expected state, and profile mappings that were in force at the time of an assessment.

## 4. Benchmark Comparison & Diff Pipeline

When comparing two benchmark versions (e.g., `cis-catalog compare-versions`), the engine **never assumes** two rules with the same `cis_id` represent identical security requirements. Instead, it compares `supersedes`/`superseded_by` links, titles, profiles, assessment types, applicability, expected state, and remediation metadata:

```mermaid
flowchart TD
    B1["Benchmark Version A (e.g. 1.0.0)"] --> Cmp["Version Comparator"]
    B2["Benchmark Version B (e.g. 2.0.0)"] --> Cmp
    Cmp --> Added["Added Rules (new rule_uid, no predecessor)"]
    Cmp --> Removed["Removed Rules (no successor in B)"]
    Cmp --> Renum["Renumbered Rules (cis_id changed, linked via supersedes)"]
    Cmp --> Mod["Modified Rules (profiles, assessment_type, applicability, expected_state, remediation)"]
    Added --> Report["Benchmark Diff Report (JSON / Markdown)"]
    Removed --> Report
    Renum --> Report
    Mod --> Report
```

### Diff Categories Tracked
1. **Added rules**: Present in target version with no `supersedes` link to the baseline.
2. **Removed rules**: Present in baseline with no `superseded_by` target in the new version.
3. **Renumbered rules**: `cis_id` changed across versions while preserving semantic continuity via `supersedes` / `superseded_by`.
4. **Modified rules**: Changes in `profiles`, `assessment_type`, `applicability_conditions`, `expected_state`, `evaluation_operator`, or `remediation_*` fields.
