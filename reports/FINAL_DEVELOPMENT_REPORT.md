# Final Development Report — CIS Benchmark Master Rule Catalog

- **Project:** CIS Benchmark Master Rule Catalog (`cis-catalog`)
- **Initial Benchmark Target:** CIS Ubuntu Linux 24.04 LTS Benchmark (`cis-ubuntu-24.04-lts`, `v2.0.0`)
- **Report Date:** 2026-12-18
- **Status:** Phases 1–7 Complete & Verified Offline (`87 passed in 24.64s`, `98%` coverage, `ruff`: `0` errors, `mypy`: `0` issues in `28` source files; Official CIS PDF cross-check remains gated on `CIS-WORKBENCH-AUTH-GATE`)

---

## 1. Executive Summary & Project Scope

The **CIS Benchmark Master Rule Catalog** provides a layered, data-driven, framework-independent **Single Source of Truth (SSOT)** for Linux security compliance controls. Instead of hardcoding compliance checks into scanner scripts, the repository decouples declarative YAML rule definitions (`benchmarks/`) from JSON Schema Draft 2020-12 contracts (`schemas/`) and a hardened Python processing engine (`src/cis_catalog/`).

### Project Scope
- **Initial Benchmark Populated:** **CIS Ubuntu Linux 24.04 LTS Benchmark `v2.0.0`** (`benchmarks/ubuntu/24.04/2.0.0/`), containing **333** normalized rule YAML files across Sections 1–7, **4** profile definitions (`level1-server`, `level1-workstation`, `level2-server`, `level2-workstation`), `metadata.yaml`, `manifest.yaml` (with SHA-256 checksums), and a `312`-control historical migration mapping (`mappings/v1.0.0_to_v2.0.0.yaml`).
- **Multi-OS & Multi-Version Ready:** Directory isolation (`benchmarks/<os_distribution>/<os_version>/<benchmark_version>/`) and immutable global `rule_uid` keys (`cis.<distro>.<os_ver>.v<major>_<minor>_<patch>.<cis_id_underscored>`) support future distributions (`debian`, `rhel`, `rocky-linux`, `almalinux`, `amazon-linux`, `suse`) without placeholder data.
- **Read-Only Offline Boundary:** All validation, profile resolution, version comparison, coverage reporting, export, and testing run **100% offline** with synthetic fixtures—never inspecting live hosts, acquiring root privileges, executing arbitrary shell commands, or bypassing authentication gates.

---

## 2. Phase 1–7 Completion Summary

| Phase | Scope | Status | Key Outputs |
| --- | --- | --- | --- |
| **Phase 1** | Research & Discovery | **Complete** *(Official PDF gated)* | Verified `v2.0.0` release metadata (`2026-05-28T14:03:11Z`), Canonical USG profile names, and cross-checked MIT-licensed `UBUNTU24-CIS` + `UBUNTU24-CIS-Audit` (`333` rules) plus BSD-3-Clause `ComplianceAsCode/content` (`312` v1.0.0 controls). Recorded `CIS-WORKBENCH-AUTH-GATE` and 47 NIST tag conflicts in `docs/`. |
| **Phase 2** | Architecture & Schema Design | **Complete** | Defined 9-group Master Rule Data Model, 3 orthogonal status dimensions, `rule_uid` format, profile inheritance model, and 4 JSON Schema Draft 2020-12 contracts (`schemas/*.schema.json`). |
| **Phase 3** | Core Catalog Infrastructure | **Complete** | Implemented `cis_catalog` core: Pydantic v2 `models/`, hardened YAML `loaders/` (`StrictSafeLoader`, `resolve_safe_path`, `CatalogLoader`), two-tier `validators/` (`SchemaValidator`, `CatalogValidator`), and `registry/` (`BenchmarkRegistry`, `ProfileResolver`, `VersionManager`). |
| **Phase 4** | Rule Catalog Population | **Complete** | Populated all **333** rule YAML files (`rules/section_1/`–`section_7/`), 4 profile YAML files, `v1.0.0_to_v2.0.0.yaml`, and synchronized `manifest.yaml` (`manifest_status: COMPLETE`, SHA-256 checksums). |
| **Phase 5** | CLI, Importers, Exporters & Reporting | **Complete** | Implemented `exporters/` (JSON, YAML, CSV, Markdown), `importers/`, `reporting/` (`CoverageAnalyzer`, `StatisticsAnalyzer`, `ValidationReporter`, `DiffReporter`), 10-command `cis-catalog` CLI, and generated `reports/`. |
| **Phase 6** | Testing & Quality Assurance | **Complete** | Built and verified offline test suites under `tests/unit/`, `tests/schema/`, `tests/catalog/`, `tests/integration/`, and `tests/regression/` (`87 passed in 24.64s`, `98%` coverage across `2957` statements, `ruff` & `mypy` passing; see `reports/TEST_REPORT.md`). |
| **Phase 7** | Documentation & Final Review | **Complete** | Audited and updated `README.md`, `docs/`, `docs/vi/`, `CHANGELOG.md`, `PROJECT_STATUS.md`, and generated `reports/TEST_REPORT.md` and `reports/FINAL_DEVELOPMENT_REPORT.md`. |

---

## 3. Architecture Overview

The repository enforces strict separation between **Catalog Data (YAML)**, **Contracts (JSON Schema Draft 2020-12)**, and the **Python Engine (`src/cis_catalog/`)**:

```mermaid
flowchart TD
    subgraph Data["Catalog Data Layer (benchmarks/ubuntu/24.04/2.0.0/)"]
        META["metadata.yaml & manifest.yaml"]
        PROF["profiles/*.yaml (4 profiles)"]
        RULES["rules/section_1..7/*.yaml (333 rules)"]
        MAP["mappings/v1.0.0_to_v2.0.0.yaml (312 v1 controls)"]
    end

    subgraph Contracts["Contract Layer (schemas/)"]
        RS["rule.schema.json"]
        BS["benchmark.schema.json"]
        PS["profile.schema.json"]
        ES["evidence.schema.json"]
    end

    subgraph Engine["Python Core Engine (src/cis_catalog/)"]
        LOAD["loaders/ (StrictSafeLoader, resolve_safe_path, CatalogLoader)"]
        MOD["models/ (Pydantic v2 + Enums)"]
        VAL["validators/ (SchemaValidator + CatalogValidator)"]
        REG["registry/ (BenchmarkRegistry, ProfileResolver, VersionManager)"]
        IMP["importers/ (import_rule_file, import_benchmark_package)"]
        EXP["exporters/ (export_rules, export_payload)"]
        REP["reporting/ (Coverage, Statistics, Validation, Diff)"]
        CLI["cli/ (cis-catalog: 10 read-only commands)"]
    end

    Data --> LOAD
    LOAD --> MOD
    Contracts --> VAL
    MOD --> VAL
    LOAD --> REG
    VAL --> REG
    REG --> EXP
    REG --> REP
    VAL --> REP
    IMP --> VAL
    REG --> CLI
    VAL --> CLI
    EXP --> CLI
    REP --> CLI
```

---

## 4. Verified Catalog & Profile Metrics

All figures below are taken directly from [BENCHMARK_COVERAGE.json](file:///home/hlp0609/Documents/do_an/reports/BENCHMARK_COVERAGE.json), [BENCHMARK_COVERAGE.md](file:///home/hlp0609/Documents/do_an/reports/BENCHMARK_COVERAGE.md), [PROFILE_COVERAGE.md](file:///home/hlp0609/Documents/do_an/reports/PROFILE_COVERAGE.md), [VALIDATION_REPORT.md](file:///home/hlp0609/Documents/do_an/reports/VALIDATION_REPORT.md), [MISSING_RULES.md](file:///home/hlp0609/Documents/do_an/reports/MISSING_RULES.md), and observed `cis-catalog validate` / `cis-catalog statistics` runs.

### 4.1 Catalog Inventory & 7-Dimension Coverage (`cis-ubuntu-24.04-lts` `v2.0.0`)

> **Honesty & Blocker Disclosure:** `official_total_recommendations` is `null` because the official CIS Ubuntu Linux 24.04 LTS Benchmark `v2.0.0` PDF/XML is gated behind CIS WorkBench authentication (`CIS-WORKBENCH-AUTH-GATE`). No official coverage percentage is fabricated.

| Coverage Dimension / Metric | Verified Value | Details / Notes |
| --- | ---: | --- |
| **1. Official Benchmark Coverage** | `unavailable` (`null`) | `official_total_recommendations: null`; percentage intentionally omitted |
| **Total Catalog Rules** | `333` | `0` missing vs. `manifest.yaml`; `0` duplicates (`rule_uid` or `cis_id`) |
| **2. Verified Rule Coverage (`OFFICIALLY_VERIFIED`)** | `0` (`0.0%`) | Blocked on `CIS-WORKBENCH-AUTH-GATE` |
| **2. Verified Rule Coverage (`REFERENCE_VERIFIED`)** | `286` (`85.89%`) | Cross-verified across `UBUNTU24-CIS` and `UBUNTU24-CIS-Audit` |
| **2. Verified Rule Coverage (`SOURCE_CONFLICT`)** | `47` (`14.11%`) | Secondary NIST 800-53 R5 tag mismatches (see [SOURCE_CONFLICTS.md](file:///home/hlp0609/Documents/do_an/docs/SOURCE_CONFLICTS.md)) |
| **2. Verified Rule Coverage (`UNVERIFIED` / `NEEDS_REVIEW`)** | `0` (`0.0%`) | — |
| **3. Schema & Semantic Validation Coverage** | `333 / 333` (`100.0%`) | `339` checked files, `333` checked rules, `0` errors, `0` warnings (`PASSED`) |
| **4. Automated Specification Coverage** | `318 / 318` (`100.0%`) | `0` hybrid rules; all `318` automated specs complete |
| **5. Manual Recommendation Coverage** | `15 / 15` (`100.0%`) | All `15` manual rules include `manual_review_requirements` |
| **6. Test Coverage (Authored `test_cases`)** | `330 / 333` (`99.1%`) | `3` Manual rules have empty `test_cases`: `1.1.1.11`, `1.2.1.1`, `1.2.2.1` |
| **6. Test Coverage (Runtime `test_status == PASSING`)** | `0 / 333` (`0.0%`) | All `333` rules have `test_status: NOT_TESTED` (offline catalog scope) |
| **Implementation Status (`VALIDATED` / `APPROVED`)** | `333` / `0` | Promotion to `APPROVED` blocked without official CIS source verification |
| **Rules Blocked by Licensing / Gated Source** | `333` / `0` verbatim | `333` awaiting official PDF for `OFFICIALLY_VERIFIED`; `0` restricted verbatim rules |

### 4.2 Section & Severity Breakdown

| Section | Title | Total | Automated | Manual | `REFERENCE_VERIFIED` | `SOURCE_CONFLICT` |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `1` | Initial Setup | `82` | `79` | `3` | `57` | `25` |
| `2` | Services | `45` | `44` | `1` | `43` | `2` |
| `3` | Network Configuration | `35` | `34` | `1` | `35` | `0` |
| `4` | Host-Based Firewall | `5` | `5` | `0` | `4` | `1` |
| `5` | Access, Authentication and Authorization | `74` | `72` | `2` | `66` | `8` |
| `6` | Logging and Auditing | `69` | `62` | `7` | `58` | `11` |
| `7` | System Maintenance | `23` | `22` | `1` | `23` | `0` |
| **Total** | **7 Sections** | **`333`** | **`318`** | **`15`** | **`286`** | **`47`** |

Project-derived severity distribution (`severity_source: project_derived`, verified via `cis-catalog statistics`):
- `Critical`: `10`
- `High`: `68`
- `Medium`: `216`
- `Low`: `39`

### 4.3 Resolved Profile Coverage (`ProfileResolver`)

| Profile ID | Title | Level | Env | Inheritance Chain | Direct | Effective | Automated | Manual | % of Catalog |
| --- | --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `level1-server` | Level 1 - Server | `1` | `server` | `level1-server` | `259` | `259` | `247` | `12` | `77.78%` |
| `level1-workstation` | Level 1 - Workstation | `1` | `workstation` | `level1-workstation` | `249` | `249` | `237` | `12` | `74.77%` |
| `level2-server` | Level 2 - Server | `2` | `server` | `level1-server -> level2-server` | `74` | `333` | `318` | `15` | `100.0%` |
| `level2-workstation` | Level 2 - Workstation | `2` | `workstation` | `level1-workstation -> level2-workstation` | `82` | `331` | `316` | `15` | `99.4%` |

All 4 profiles resolved cleanly with `0` dependency or conflict warnings.

---

## 5. Engineering Standards & Safety Boundaries Compliance (Sections 17 & 18)

### Section 17 — Engineering Standards
- **Single Source of Truth & Data-Driven Architecture:** Declarative YAML controls are stored one-rule-per-file under `benchmarks/`, validated by Draft 2020-12 JSON Schemas (`schemas/`) and Pydantic v2 models (`src/cis_catalog/models/`).
- **Modular Separation of Concerns:** Distinct packages for `models`, `loaders`, `validators`, `registry`, `importers`, `exporters`, `reporting`, and `cli`.
- **Type Safety & Tooling Configuration:** Python type annotations (`>=3.11`), `pyproject.toml` configured with `pytest` (`--strict-markers`), `ruff`, `mypy` (`strict = true`), and CI workflow `.github/workflows/ci.yml`.
- **No Machine-Specific Hardcoded Paths:** CLI defaults rely on relative `./benchmarks` and `./schemas` or environment variables `CIS_CATALOG_ROOT` / `CIS_SCHEMAS_DIR`.

### Section 18 — Safety & Operational Boundaries
- **Read-Only Offline Operation:** The catalog, CLI, validator, and tests never scan live hosts, modify system settings, elevate to `root`, or make outbound network connections.
- **Hardened YAML Parsing:** `StrictSafeLoader` subclasses `yaml.SafeLoader` to block custom tags (`!!python/...`), duplicate mapping keys, oversized files, and YAML depth/node bombs.
- **Path Traversal Protection:** `resolve_safe_path` enforces containment inside base directories and rejects `..` segments, null bytes, and symlink escapes across loaders, importers, and exporters.
- **No Arbitrary Code Execution or Secret Storage:** No `eval()`, `exec()`, or rule-driven shell execution; `tests/unit/test_security.py` performs AST and credential-pattern checks.
- **Copyright & Auth-Gate Compliance:** No CIS WorkBench login or download gate was bypassed; `0` proprietary CIS verbatim texts are stored, enforced by `CatalogValidator` (`NON_DISTRIBUTABLE_CONTENT`).

---

## 6. Acceptance Criteria Checklist (Section 19)

| # | Acceptance Criterion | Status | Evidence / Blocker Explanation |
| --- | --- | :---: | --- |
| 1 | Benchmark version verified | **Partial / Reference** | `v2.0.0` confirmed on public `cisecurity.org` (`2026-05-28T14:03:11Z`) and cross-verified in `UBUNTU24-CIS` / `UBUNTU24-CIS-Audit`; official PDF gated (`CIS-WORKBENCH-AUTH-GATE`). |
| 2 | Benchmark Manifest compared against official source | **Blocked (Gated)** | `manifest.yaml` is `COMPLETE` (`333` rules, SHA-256 checksums) against reference repos, but `official_total_rules` remains `null` until official CIS `v2.0.0` PDF/XML is supplied. |
| 3 | All verified controls in scope populated in catalog | **Passed (Reference)** | All `333` reference-verified `v2.0.0` rules populated across Sections 1–7 (`286` `REFERENCE_VERIFIED`, `47` `SOURCE_CONFLICT`). |
| 4 | Unverified or incomplete items clearly reported | **Passed** | `official_total_recommendations: null`, `47` `SOURCE_CONFLICT` IDs, and `3` rules without `test_cases` documented in `reports/MISSING_RULES.md`, `docs/UNVERIFIED_RULES.md`, and `docs/SOURCE_CONFLICTS.md`. |
| 5 | No duplicate `rule_uid` | **Passed** | Enforced by `CatalogValidator`; `duplicate_rules: 0`. |
| 6 | No fabricated Rule IDs | **Passed** | Every rule traces to pinned `UBUNTU24-CIS` (`adabadb6...`) and `UBUNTU24-CIS-Audit` (`2653bd66...`). |
| 7 | No fabricated profiles | **Passed** | Only the 4 canonical CIS profiles (`level1-server`, `level1-workstation`, `level2-server`, `level2-workstation`) exist. |
| 8 | No speculated desired configurations without source | **Passed** | All `expected_state` values trace to `UBUNTU24-CIS` / `UBUNTU24-CIS-Audit` (`severity_source: project_derived` explicitly disclosed). |
| 9 | All rule files pass schema validation | **Passed** | `cis-catalog validate`: `339` files, `333` rules, `0` errors, `0` warnings. |
| 10 | Dependencies and profile mappings valid | **Passed** | All 4 profiles resolve with `0` warnings; DAG dependency checks pass (`0` errors). |
| 11 | Automated rules have appropriate evaluation specifications | **Passed** | `318 / 318` (`100.0%`) automated rules have complete declarative specs and `error_handling`. |
| 12 | Manual rules have clear verification requirements | **Passed** | `15 / 15` (`100.0%`) manual rules have `manual_review_requirements`. |
| 13 | Source traceability present | **Passed** | Every rule records `references`, `source_location`, `source_version`, `source_license`, and `content_origin`. |
| 14 | Test suite present | **Passed** | `87 passed in 24.64s` (`98%` coverage across `2957` statements) verified offline across `tests/unit/`, `tests/schema/`, `tests/catalog/`, `tests/integration/`, `tests/regression/` (`ruff` & `mypy` passing). |
| 15 | Working CLI present | **Passed** | `cis-catalog` provides all 10 read-only commands (all 10 verified end-to-end with exit code `0`). |
| 16 | Coverage reports present | **Passed** | `reports/BENCHMARK_COVERAGE.md`, `BENCHMARK_COVERAGE.json`, `PROFILE_COVERAGE.md`, `MISSING_RULES.md`. |
| 17 | Complete documentation present | **Passed** | All 19 Section 15 English docs + 3 Vietnamese docs (`docs/vi/`) + `README.md`, `CHANGELOG.md`, `PROJECT_STATUS.md`. |
| 18 | Version management mechanism present | **Passed** | Multi-version directory isolation, `VersionManager`, `DiffReporter`, `compare-versions`, and `mappings/v1.0.0_to_v2.0.0.yaml`. |
| 19 | Architecture supports multiple Linux distributions | **Passed** | Schema and directory hierarchy support `ubuntu`, `debian`, `rhel`, `rocky-linux`, `almalinux`, `amazon-linux`, `suse`. |
| 20 | No known license violations | **Passed** | MIT/BSD attributions preserved; `0` restricted verbatim CIS prose; `NON_DISTRIBUTABLE_CONTENT` check passes. |

---

## 7. Final Deliverables Checklist (Section 20)

| # | Deliverable | Repository Artifact(s) |
| --- | --- | --- |
| 1 | Complete repository source code | [src/cis_catalog/](file:///home/hlp0609/Documents/do_an/src/cis_catalog), [pyproject.toml](file:///home/hlp0609/Documents/do_an/pyproject.toml), [.github/workflows/ci.yml](file:///home/hlp0609/Documents/do_an/.github/workflows/ci.yml) |
| 2 | CIS Benchmark Master Rule Catalog | [benchmarks/ubuntu/24.04/2.0.0/rules/](file:///home/hlp0609/Documents/do_an/benchmarks/ubuntu/24.04/2.0.0/rules) (`333` YAML files across `section_1`–`section_7`) |
| 3 | Benchmark Manifest | [benchmarks/ubuntu/24.04/2.0.0/manifest.yaml](file:///home/hlp0609/Documents/do_an/benchmarks/ubuntu/24.04/2.0.0/manifest.yaml), [metadata.yaml](file:///home/hlp0609/Documents/do_an/benchmarks/ubuntu/24.04/2.0.0/metadata.yaml) |
| 4 | JSON Schemas | [schemas/rule.schema.json](file:///home/hlp0609/Documents/do_an/schemas/rule.schema.json), [benchmark.schema.json](file:///home/hlp0609/Documents/do_an/schemas/benchmark.schema.json), [profile.schema.json](file:///home/hlp0609/Documents/do_an/schemas/profile.schema.json), [evidence.schema.json](file:///home/hlp0609/Documents/do_an/schemas/evidence.schema.json) |
| 5 | Catalog Management CLI | [src/cis_catalog/cli/main.py](file:///home/hlp0609/Documents/do_an/src/cis_catalog/cli/main.py), [docs/CLI_USAGE.md](file:///home/hlp0609/Documents/do_an/docs/CLI_USAGE.md) |
| 6 | Profile Management System | [src/cis_catalog/registry/profile_resolver.py](file:///home/hlp0609/Documents/do_an/src/cis_catalog/registry/profile_resolver.py), [benchmarks/ubuntu/24.04/2.0.0/profiles/](file:///home/hlp0609/Documents/do_an/benchmarks/ubuntu/24.04/2.0.0/profiles), [reports/PROFILE_COVERAGE.md](file:///home/hlp0609/Documents/do_an/reports/PROFILE_COVERAGE.md) |
| 7 | Benchmark Version Management | [src/cis_catalog/registry/version_manager.py](file:///home/hlp0609/Documents/do_an/src/cis_catalog/registry/version_manager.py), [mappings/v1.0.0_to_v2.0.0.yaml](file:///home/hlp0609/Documents/do_an/benchmarks/ubuntu/24.04/2.0.0/mappings/v1.0.0_to_v2.0.0.yaml), [docs/VERSION_MANAGEMENT.md](file:///home/hlp0609/Documents/do_an/docs/VERSION_MANAGEMENT.md) |
| 8 | Validation Engine | [src/cis_catalog/validators/schema_validator.py](file:///home/hlp0609/Documents/do_an/src/cis_catalog/validators/schema_validator.py), [catalog_validator.py](file:///home/hlp0609/Documents/do_an/src/cis_catalog/validators/catalog_validator.py) |
| 9 | Coverage Analysis Tool | [src/cis_catalog/reporting/coverage.py](file:///home/hlp0609/Documents/do_an/src/cis_catalog/reporting/coverage.py), [statistics.py](file:///home/hlp0609/Documents/do_an/src/cis_catalog/reporting/statistics.py) |
| 10 | Import and Export Tools | [src/cis_catalog/importers/importer.py](file:///home/hlp0609/Documents/do_an/src/cis_catalog/importers/importer.py), [src/cis_catalog/exporters/exporter.py](file:///home/hlp0609/Documents/do_an/src/cis_catalog/exporters/exporter.py) |
| 11 | Unit and Integration Tests | [tests/unit/](file:///home/hlp0609/Documents/do_an/tests/unit), [tests/schema/](file:///home/hlp0609/Documents/do_an/tests/schema), [tests/integration/](file:///home/hlp0609/Documents/do_an/tests/integration) |
| 12 | Regression Tests | [tests/catalog/test_ubuntu_24_04_catalog.py](file:///home/hlp0609/Documents/do_an/tests/catalog/test_ubuntu_24_04_catalog.py), [tests/regression/test_catalog_invariants.py](file:///home/hlp0609/Documents/do_an/tests/regression/test_catalog_invariants.py) |
| 13 | Source Registry | [docs/SOURCE_REGISTRY.md](file:///home/hlp0609/Documents/do_an/docs/SOURCE_REGISTRY.md), [docs/RESEARCH_NOTES.md](file:///home/hlp0609/Documents/do_an/docs/RESEARCH_NOTES.md) |
| 14 | Architecture Documentation | [docs/ARCHITECTURE.md](file:///home/hlp0609/Documents/do_an/docs/ARCHITECTURE.md), [docs/DATA_MODEL.md](file:///home/hlp0609/Documents/do_an/docs/DATA_MODEL.md), [docs/DECISION_LOG.md](file:///home/hlp0609/Documents/do_an/docs/DECISION_LOG.md) |
| 15 | English and Vietnamese Documentation | [README.md](file:///home/hlp0609/Documents/do_an/README.md), [docs/](file:///home/hlp0609/Documents/do_an/docs) (`22` docs), [docs/vi/](file:///home/hlp0609/Documents/do_an/docs/vi) (`3` docs) |
| 16 | Benchmark Coverage Report | [reports/BENCHMARK_COVERAGE.md](file:///home/hlp0609/Documents/do_an/reports/BENCHMARK_COVERAGE.md), [reports/BENCHMARK_COVERAGE.json](file:///home/hlp0609/Documents/do_an/reports/BENCHMARK_COVERAGE.json), [reports/MISSING_RULES.md](file:///home/hlp0609/Documents/do_an/reports/MISSING_RULES.md) |
| 17 | Validation Report | [reports/VALIDATION_REPORT.md](file:///home/hlp0609/Documents/do_an/reports/VALIDATION_REPORT.md) |
| 18 | Test Report | [reports/TEST_REPORT.md](file:///home/hlp0609/Documents/do_an/reports/TEST_REPORT.md) |
| 19 | Known Limitations | [docs/KNOWN_LIMITATIONS.md](file:///home/hlp0609/Documents/do_an/docs/KNOWN_LIMITATIONS.md), [docs/UNVERIFIED_RULES.md](file:///home/hlp0609/Documents/do_an/docs/UNVERIFIED_RULES.md), [docs/SOURCE_CONFLICTS.md](file:///home/hlp0609/Documents/do_an/docs/SOURCE_CONFLICTS.md) |
| 20 | Final Development Report | [reports/FINAL_DEVELOPMENT_REPORT.md](file:///home/hlp0609/Documents/do_an/reports/FINAL_DEVELOPMENT_REPORT.md) |

---

## 8. Known Limitations, Blockers & Next Steps

### Active Blockers & Caveats
1. **`CIS-WORKBENCH-AUTH-GATE`:** `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0.pdf` and Build Kit `v2.0.1` require CIS WorkBench authentication. As a result, `official_total_recommendations` is `null`, `OFFICIALLY_VERIFIED` is `0`, and `APPROVED` is `0`.
2. **47 `SOURCE_CONFLICT` Rules:** Secondary `NIST800-53R5` control tags differ between `UBUNTU24-CIS` and `UBUNTU24-CIS-Audit` on 47 rules (19 mount-option rules, 5 banner file access rules, and 23 individual rules). CIS rule titles, profiles, and assessment types have `0` conflicts.
3. **3 Manual Rules Without Authored `test_cases`:** `1.1.1.11`, `1.2.1.1`, and `1.2.2.1` currently have empty `test_cases` (`99.1%` authored test-case coverage; `0%` runtime `PASSING` because all `333` rules have `test_status: NOT_TESTED`).
4. **Project-Derived Severity:** All `333` rules carry `severity_source: project_derived` with explicit rationale.
5. **System Site-Packages Stubs (`mypy`):** `.venv/pyvenv.cfg` enables system site-packages where `/usr/lib/python3/dist-packages/PyQt6/QtGui.pyi` contains invalid stub syntax; `pyproject.toml` configures `[[tool.mypy.overrides]]` to skip transitive `IPython.*`/`PIL.*` imports so `mypy src/cis_catalog` runs with `strict = true` cleanly (`0` issues in `28` source files).

### Recommended Next Steps
1. **Official CIS PDF Cross-Check:** Once a lawfully obtained `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0.pdf` / XML is available locally, confirm `official_total_rules`, resolve the 47 NIST tag conflicts, verify the 15 manual audit procedures, and promote eligible rules to `OFFICIALLY_VERIFIED` and `APPROVED`.
2. **Downstream Runtime Evaluation Engine:** Integrate an isolated Evidence Collector and Rule Evaluation Engine consuming exported JSON/YAML packages and `schemas/evidence.schema.json` to transition automated rules to `test_status: PASSING` and `implementation_status: TESTED`.
3. **Multi-Distribution Expansion:** Onboard Ubuntu `22.04` LTS, Debian, and RHEL-family benchmarks once verified sources are researched.
