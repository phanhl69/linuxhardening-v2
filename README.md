# CIS Benchmark Master Rule Catalog

A layered, data-driven, framework-independent **Single Source of Truth (SSOT)** for normalized CIS Benchmark security rules, JSON Schema contracts, profile inheritance, version mappings, validation, and offline reporting (`cis-catalog`).

> **Operational Boundary**: This repository is a **read-only data catalog and validation framework**. It does **not** inspect live Linux hosts, require root privileges, apply system remediations, connect to remote servers, or execute arbitrary shell commands.

---

## Architecture Overview

Security controls are stored as declarative one-rule-per-file YAML documents, decoupled from the JSON Schema Draft 2020-12 contracts and the Python `cis_catalog` engine:

```mermaid
flowchart TD
    S1["Primary Metadata & Vendor Guidance (cisecurity.org, Canonical Ubuntu USG)"] --> VER["Source Verification & Licensing Gate"]
    S2["MIT / BSD-3-Clause References (ansible-lockdown, ComplianceAsCode)"] --> VER
    VER --> CAT["Catalog Data Layer - YAML (benchmarks/distro/os_ver/bench_ver/)"]
    SCH["Contract Layer - JSON Schema 2020-12 (schemas/*.schema.json)"] --> VAL["CatalogValidator & SchemaValidator"]
    CAT --> LOAD["Hardened YAML Loader (StrictSafeLoader + resolve_safe_path)"]
    LOAD --> VAL
    VAL --> REG["BenchmarkRegistry & ProfileResolver"]
    VAL --> COV["CoverageAnalyzer & StatisticsAnalyzer"]
    REG --> VERM["VersionManager & DiffReporter"]
    REG --> EXP["Exporters (JSON / YAML / CSV / Markdown)"]
    REG --> CLI["cis-catalog CLI (10 read-only commands)"]
    COV --> CLI
    VERM --> CLI
    EXP --> CLI
```

---

## Project Scope & Honest Status

Currently, the catalog indexes **1 benchmark release**: **CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0** (`cis-ubuntu-24.04-lts`, `ubuntu 24.04`). Directories for additional Linux distributions or Ubuntu LTS releases are intentionally omitted until verified sources are researched.

### Verified Catalog Metrics (`cis-ubuntu-24.04-lts` v2.0.0)

All numbers below come directly from [reports/BENCHMARK_COVERAGE.md](reports/BENCHMARK_COVERAGE.md), [reports/VALIDATION_REPORT.md](reports/VALIDATION_REPORT.md), and [reports/PROFILE_COVERAGE.md](reports/PROFILE_COVERAGE.md):

| Metric | Value | Status / Notes |
| --- | ---: | --- |
| Official Total Recommendations | `null` | **Gated**: Official CIS v2.0.0 PDF & Build Kit require CIS WorkBench authentication (`CIS-WORKBENCH-AUTH-GATE`); percentage intentionally omitted |
| Total Catalog Rules | **333** | Populated across Sections 1–7 (`82`, `45`, `35`, `5`, `74`, `69`, `23`) |
| `OFFICIALLY_VERIFIED` Rules | **0** | Blocked pending authorized CIS v2.0.0 PDF/XML |
| `REFERENCE_VERIFIED` Rules | **286** | Cross-verified between `ansible-lockdown/UBUNTU24-CIS` and `UBUNTU24-CIS-Audit` (MIT) |
| `SOURCE_CONFLICT` Rules | **47** | Secondary `NIST800-53R5` tag discrepancies documented in [docs/SOURCE_CONFLICTS.md](docs/SOURCE_CONFLICTS.md) |
| `UNVERIFIED` / `NEEDS_REVIEW` Rules | **0** | — |
| `implementation_status == VALIDATED` | **333** | **0** rules marked `APPROVED` (promotion blocked without official CIS verification) |
| Automated / Manual / Hybrid Split | **318** / **15** / **0** | All 318 automated specs complete; all 15 manual rules include verification guidance |
| Rules With Authored `test_cases` | **330** | 3 rules (`1.1.1.11`, `1.2.1.1`, `1.2.2.1`) have empty `test_cases` |
| Rules Passing Tests (`test_status == PASSING`) | **0** | All 333 rules remain `NOT_TESTED` pending downstream runtime execution |
| Catalog Validation | **PASSED** | `339` checked files, `333` checked rules, `0` errors, `0` warnings |
| `v1.0.0` → `v2.0.0` Mapping Entries | **312** | Reference `ComplianceAsCode/content` (`BSD-3-Clause`) v1.0.0 controls mapped in `mappings/v1.0.0_to_v2.0.0.yaml` |

### Resolved Profile Coverage (`ubuntu 24.04` v2.0.0)

| Profile ID | Title | Inheritance Chain | Direct | Effective | Automated | Manual | % of Catalog |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `level1-server` | Level 1 - Server | `level1-server` | 259 | 259 | 247 | 12 | 77.78% |
| `level1-workstation` | Level 1 - Workstation | `level1-workstation` | 249 | 249 | 237 | 12 | 74.77% |
| `level2-server` | Level 2 - Server | `level1-server -> level2-server` | 74 | 333 | 318 | 15 | 100.0% |
| `level2-workstation` | Level 2 - Workstation | `level1-workstation -> level2-workstation` | 82 | 331 | 316 | 15 | 99.4% |

### Known Limitations

- **CIS WorkBench Access Gate**: `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0.pdf` and Build Kit `v2.0.1` require CIS WorkBench authentication. No authentication gate was bypassed, and no proprietary CIS prose is stored in this repository.
- **Project-Derived Severity**: All 333 rules use `severity_source: project_derived` (`Critical`: 10, `High`: 68, `Medium`: 216, `Low`: 39) because official CIS Benchmarks assign Level 1/Level 2 profiles rather than CVSS severity labels.
- **Simulated Fixtures Only**: Test cases and fixtures represent synthetic evidence validated offline against [schemas/evidence.schema.json](schemas/evidence.schema.json), not live host captures.

See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) and [docs/SOURCE_REGISTRY.md](docs/SOURCE_REGISTRY.md) for full provenance and caveats.

---

## Repository Structure

```text
.
├── benchmarks/
│   └── ubuntu/24.04/2.0.0/
│       ├── manifest.yaml                 # Rule inventory, SHA-256 checksums, verification summary
│       ├── metadata.yaml                 # Benchmark release & section metadata
│       ├── mappings/
│       │   └── v1.0.0_to_v2.0.0.yaml     # Historical v1.0.0 -> v2.0.0 migration mapping (312 entries)
│       ├── profiles/                     # level1-server, level1-workstation, level2-server, level2-workstation
│       └── rules/section_1/ ... section_7/  # 333 individual declarative rule YAML files
├── docs/                                 # English technical documentation & CLI reference
│   └── vi/                               # Vietnamese overview, architecture, and developer guides
├── reports/                              # Generated validation, coverage, profile, and gap reports
├── schemas/                              # JSON Schema Draft 2020-12 contracts
│   ├── benchmark.schema.json
│   ├── evidence.schema.json
│   ├── profile.schema.json
│   └── rule.schema.json
├── src/cis_catalog/                      # Python core package (requires Python >= 3.11)
│   ├── cli/                              # Click + Rich CLI (`cis-catalog`)
│   ├── exporters/                        # JSON, YAML, CSV, Markdown exporters
│   ├── importers/                        # Safe rule/package importers
│   ├── loaders/                          # StrictSafeLoader, path safety, CatalogLoader
│   ├── models/                           # Pydantic v2 models and enums
│   ├── registry/                         # BenchmarkRegistry, ProfileResolver, VersionManager
│   ├── reporting/                        # CoverageAnalyzer, StatisticsAnalyzer, DiffReporter, ValidationReporter
│   └── validators/                       # SchemaValidator & CatalogValidator
├── tests/                                # Offline test suites (unit, schema, catalog, integration, regression, security)
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE
├── PROJECT_STATUS.md
├── SECURITY.md
└── pyproject.toml
```

---

## Installation

Requires **Python 3.11+** (`>=3.11`).

### Using `uv`

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

### Using `pip`

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Verify the CLI installation:

```bash
cis-catalog --help
```

---

## Quickstart CLI Examples

All commands default to `--catalog-root ./benchmarks` (or `$CIS_CATALOG_ROOT`) and `--schemas-dir ./schemas` (or `$CIS_SCHEMAS_DIR`):

```bash
# 1. List indexed CIS Benchmark releases
cis-catalog list-benchmarks

# 2. List profiles with resolved inherited rule counts
cis-catalog list-profiles --os ubuntu --os-version 24.04

# 3. Validate JSON schemas, manifest checksums, profiles, and catalog invariants
cis-catalog validate

# 4. Inspect full metadata for a specific rule by CIS ID or rule_uid
cis-catalog show-rule 1.1.1.1

# 5. Filter rules by profile, section, severity, or assessment type
cis-catalog list-rules --profile level1-server --section 5 --severity High

# 6. Search across rule_uid, cis_id, title, description, and tags
cis-catalog search ssh --assessment-type Automated

# 7. Compute catalog statistics or 7-dimension coverage reports
cis-catalog statistics
cis-catalog coverage --format markdown

# 8. Summarize the v1.0.0 -> v2.0.0 migration mapping
cis-catalog compare-versions --mapping-file benchmarks/ubuntu/24.04/2.0.0/mappings/v1.0.0_to_v2.0.0.yaml

# 9. Export filtered rules to JSON, YAML, CSV, or Markdown
cis-catalog export --profile level1-server --format csv -o level1_server_rules.csv
```

See [docs/CLI_USAGE.md](docs/CLI_USAGE.md) for the complete reference of all 10 commands, flags, output formats, environment variables, and exit codes.

---

## Documentation Index

### CLI, Architecture & Core Guides (English)

| Document | Description |
| --- | --- |
| [docs/CLI_USAGE.md](docs/CLI_USAGE.md) | Complete CLI reference for all 10 `cis-catalog` commands, filters, formats, env vars, and exit codes |
| [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) | Project purpose, SSOT design goals, and platform integration overview |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Layered architecture, component dependencies, and data flow |
| [docs/DATA_MODEL.md](docs/DATA_MODEL.md) | Master Rule Data Model and 3-axis status model (`AssessmentResult`, `VerificationStatus`, `ImplementationStatus`) |
| [docs/RULE_SCHEMA.md](docs/RULE_SCHEMA.md) | Field-by-field reference for [schemas/rule.schema.json](schemas/rule.schema.json) |
| [docs/BENCHMARK_STRUCTURE.md](docs/BENCHMARK_STRUCTURE.md) | Directory layout and section taxonomy for CIS Ubuntu 24.04 LTS v2.0.0 |
| [docs/PROFILE_MANAGEMENT.md](docs/PROFILE_MANAGEMENT.md) | Profile definitions, inheritance resolution, and cycle detection |
| [docs/VERSION_MANAGEMENT.md](docs/VERSION_MANAGEMENT.md) | Multi-version isolation and benchmark diff / migration mapping workflows |
| [docs/VALIDATION_GUIDE.md](docs/VALIDATION_GUIDE.md) | Two-tier JSON Schema and semantic `CatalogValidator` checks |
| [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md) | Test layers, registered pytest markers, and offline verification rules |

### Provenance, Governance & Authoring Guides (English)

| Document | Description |
| --- | --- |
| [docs/SOURCE_REGISTRY.md](docs/SOURCE_REGISTRY.md) | Primary and secondary upstream sources, pinned commit SHAs, and access status |
| [docs/VERIFICATION_PROCESS.md](docs/VERIFICATION_PROCESS.md) | Authority hierarchy and cross-verification rules |
| [docs/SOURCE_CONFLICTS.md](docs/SOURCE_CONFLICTS.md) | Analysis of the 47 `SOURCE_CONFLICT` rules (NIST 800-53 Rev 5 tag mismatches) |
| [docs/UNVERIFIED_RULES.md](docs/UNVERIFIED_RULES.md) | Unverified fields, `CIS-WORKBENCH-AUTH-GATE` blockers, and `NIST800-53R5: NA` items |
| [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | Verification blockers, severity provenance, and scope boundaries |
| [docs/LICENSING.md](docs/LICENSING.md) | Copyright boundaries, content origin classification, and validator safeguards |
| [docs/RULE_LIFECYCLE.md](docs/RULE_LIFECYCLE.md) | Rule authoring and status promotion lifecycle (`DRAFT` → `APPROVED`) |
| [docs/ADDING_NEW_RULES.md](docs/ADDING_NEW_RULES.md) | Step-by-step guide to adding and validating new catalog rules |
| [docs/ADDING_NEW_BENCHMARKS.md](docs/ADDING_NEW_BENCHMARKS.md) | Conventions for onboarding new OS distributions or benchmark versions |
| [docs/RESEARCH_NOTES.md](docs/RESEARCH_NOTES.md) | Phase 1 research findings across CIS, Canonical USG, Ansible Lockdown, and CAC |
| [docs/DECISION_LOG.md](docs/DECISION_LOG.md) | Architecture and research decision log |
| [docs/DEVELOPMENT_ROADMAP.md](docs/DEVELOPMENT_ROADMAP.md) | Project phase status and downstream integration roadmap |

### Tài Liệu Tiếng Việt (Vietnamese Documentation)

| Tài liệu | Mô tả |
| --- | --- |
| [docs/vi/PROJECT_OVERVIEW.md](docs/vi/PROJECT_OVERVIEW.md) | Tổng quan dự án, vai trò SSOT và phạm vi CIS Ubuntu 24.04 LTS v2.0.0 |
| [docs/vi/ARCHITECTURE.md](docs/vi/ARCHITECTURE.md) | Kiến trúc phân lớp giữa dữ liệu YAML, JSON Schema và lõi Python `cis_catalog` |
| [docs/vi/DEVELOPER_GUIDE.md](docs/vi/DEVELOPER_GUIDE.md) | Hướng dẫn thiết lập môi trường phát triển, kiểm thử và sử dụng CLI |

### Reports & Project Governance

- [reports/BENCHMARK_COVERAGE.md](reports/BENCHMARK_COVERAGE.md) & [reports/BENCHMARK_COVERAGE.json](reports/BENCHMARK_COVERAGE.json) — 7-dimension coverage metrics
- [reports/VALIDATION_REPORT.md](reports/VALIDATION_REPORT.md) — Full catalog schema & semantic validation result
- [reports/PROFILE_COVERAGE.md](reports/PROFILE_COVERAGE.md) — Resolved profile inheritance and rule breakdown
- [reports/MISSING_RULES.md](reports/MISSING_RULES.md) — Manifest parity, missing test-case rules, and conflict IDs
- [reports/TEST_REPORT.md](reports/TEST_REPORT.md) — Offline test suite summary, marker breakdown, and per-module code coverage
- [reports/FINAL_DEVELOPMENT_REPORT.md](reports/FINAL_DEVELOPMENT_REPORT.md) — Phase 1–7 development summary, acceptance criteria, and deliverables
- [PROJECT_STATUS.md](PROJECT_STATUS.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [CHANGELOG.md](CHANGELOG.md) · [SECURITY.md](SECURITY.md)

---

## Testing Summary

The test suite runs **100% offline** using synthetic fixtures and the checked-in YAML catalog:

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=cis_catalog --cov-report=term-missing

# Run by registered pytest marker (unit, schema, security, regression)
pytest -m unit
pytest -m schema
pytest -m security
pytest -m regression
```

Latest verified run: **`91 passed`** (`97%` coverage across `3250` statements in clean Python `3.12.14` venv) across `tests/unit/`, `tests/schema/`, `tests/catalog/`, `tests/integration/`, and `tests/regression/` (`ruff` and `mypy --strict` are also configured in [pyproject.toml](pyproject.toml) and [`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

---

## Security Boundaries

As detailed in [SECURITY.md](SECURITY.md):

- **Hardened YAML Parsing**: `StrictSafeLoader` subclasses `yaml.SafeLoader` to reject custom tags (`!!python/...`), duplicate mapping keys, oversized inputs, and excessive nesting depth.
- **Path Traversal Prevention**: `resolve_safe_path` blocks `..` segments, null bytes, and symlink escapes across catalog loading, importing, and `cis-catalog export -o`.
- **No Code Execution or Privilege Escalation**: Never calls `eval()`, `exec()`, `subprocess`, or network clients on catalog inputs, and never inspects or modifies live hosts.
- **Secret Hygiene**: Credentials, private keys, and sensitive host captures are prohibited in rules and test fixtures.

---

## Licensing Notice

- **MIT License**: Applies to the `cis_catalog` Python software framework, JSON schemas, validation/reporting tooling, tests, documentation, and project-authored metadata (see [LICENSE](LICENSE)).
- **Third-Party CIS Benchmarks Notice**: CIS Benchmarks (including official CIS recommendation prose, rationales, and proprietary PDF/Build Kit materials) are the intellectual property of the **Center for Internet Security, Inc. (CIS)** and are governed by CIS Terms of Use. This repository stores zero proprietary CIS verbatim text and enforces `NON_DISTRIBUTABLE_CONTENT` checks in `CatalogValidator`.
- **Reference Attributions**: Cross-verified technical metadata references MIT-licensed `ansible-lockdown/UBUNTU24-CIS` and `ansible-lockdown/UBUNTU24-CIS-Audit`, and BSD-3-Clause-licensed `ComplianceAsCode/content` (`v1.0.0` mapping only). See [docs/LICENSING.md](docs/LICENSING.md) for full details.
