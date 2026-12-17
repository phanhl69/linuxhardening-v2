# Profile Management

## 1. Overview

CIS Benchmarks define hardening **Profiles** tailored to system roles and operational risk tolerance. For Ubuntu Linux 24.04 LTS (`v2.0.0`), the catalog supports all four standard CIS profiles:

- `level1-server` (**Level 1 - Server**)
- `level2-server` (**Level 2 - Server**)
- `level1-workstation` (**Level 1 - Workstation**)
- `level2-workstation` (**Level 2 - Workstation**)

Profiles are stored as YAML documents under `benchmarks/<distro>/<os_version>/<benchmark_version>/profiles/<profile_id>.yaml` and validated against [profile.schema.json](file:///home/hlp0609/Documents/do_an/schemas/profile.schema.json).

## 2. Profile Inheritance and Resolution Flow

Level 2 profiles typically extend Level 1 profiles. The **Profile Resolver** computes the effective rule set deterministically without modifying rule files:

```mermaid
flowchart TD
    L1S["level1-server.yaml (Base Server Controls)"] --> L2S["level2-server.yaml (inherits_from: level1-server)"]
    L1W["level1-workstation.yaml (Base Workstation Controls)"] --> L2W["level2-workstation.yaml (inherits_from: level1-workstation)"]
    L2S --> Resolve["Profile Resolver"]
    L2W --> Resolve
    Rules["Rule Catalog (profiles[] + supported_profiles[])"] --> Resolve
    Resolve --> Check["Cycle Detection & Override Application"]
    Check --> Out["Resolved Effective Rule Set + Rule Overrides"]
```

### Resolution Precedence
1. **Inherited Rules**: Recursively resolve every parent in `inherits_from` (detecting and rejecting inheritance cycles).
2. **Explicit Inclusions**: Union with `included_rules` and any rule whose `profiles` array lists the target `profile_id`.
3. **Explicit Exclusions**: Subtract any `rule_uid` listed in `excluded_rules`.
4. **Profile Overrides**: Apply any `rule_overrides` (`expected_state_override`) specific to the target profile (e.g., stricter thresholds on Level 2 or server-specific exceptions).

## 3. Consistency Rules

To guarantee that profile declarations and rule metadata never drift out of sync, the semantic validator verifies:

1. **Valid Profile References**: Every profile ID listed in a rule's `profiles` or `supported_profiles` MUST exist in the benchmark's `profiles/*.yaml` and `metadata.yaml`.
2. **Bidirectional Consistency**: Rules listed in `included_rules` MUST exist in the benchmark and belong to the resolved profile set unless explicitly overridden.
3. **No Inheritance Cycles**: `inherits_from` MUST form a Directed Acyclic Graph (DAG).
4. **No Fake Profiles**: Only profiles verified from the target benchmark (or explicitly marked custom extensions) may appear in `profiles/`.

## 4. Profile Schema Fields Summary

| Field | Purpose |
|---|---|
| `profile_id` | Kebab-case identifier (`level1-server`, `level2-server`, etc.) |
| `title` | Human-readable CIS profile title |
| `level` | `1`, `2`, `"Level 1"`, `"Level 2"`, or `"custom"` |
| `target_environment` | `server`, `workstation`, `container`, `cloud`, or `general` |
| `inherits_from` | Parent `profile_id` list for Level 2 / derived profiles |
| `included_rules` | Explicit `rule_uid` inclusions |
| `excluded_rules` | Explicit `rule_uid` exclusions |
| `rule_overrides` | Per-rule `expected_state_override` with documented `reason` |
| `verification_status` | Source verification state of the profile mapping |
