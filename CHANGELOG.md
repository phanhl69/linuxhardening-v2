# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **Phase 1 & 2 — Research, Contracts, and Schemas**:
  - Verified reference sources and licensing boundaries (`docs/SOURCE_REGISTRY.md`, `docs/RESEARCH_NOTES.md`, `docs/SOURCE_CONFLICTS.md`, `docs/UNVERIFIED_RULES.md`, `docs/DECISION_LOG.md`), recording the `CIS-WORKBENCH-AUTH-GATE` blocker (`official_total_rules: null`).
  - Published four JSON Schema Draft 2020-12 contracts under `schemas/` (`rule.schema.json`, `benchmark.schema.json`, `profile.schema.json`, `evidence.schema.json`) with `schema_version: "1.0.0"`.
  - Authored `benchmarks/ubuntu/24.04/2.0.0/metadata.yaml`, `manifest.yaml`, four profile definitions (`level1-server`, `level1-workstation`, `level2-server`, `level2-workstation`), and `mappings/v1.0.0_to_v2.0.0.yaml` (`312` v1.0.0 controls mapped against v2.0.0).
- **Phase 3 — Core Python Package (`src/cis_catalog/`)**:
  - Pydantic v2 data models (`enums`, `rule`, `benchmark`, `profile`, `evidence`) covering Master Rule Data Model Sections 6.1–6.9 and Rule Status Model Section 7.
  - Security-hardened YAML loader (`StrictSafeLoader`) with duplicate key detection, tag rejection, file size/depth/node limits, and path traversal protection (`resolve_safe_path`).
  - `CatalogLoader` for benchmark metadata, manifests, profiles, and rule YAML files.
  - `SchemaValidator` and semantic `CatalogValidator` enforcing cross-file invariants, DAG checks, manifest parity, and `RESTRICTED_CONTENT_LICENSE` safeguards.
  - Multi-version `BenchmarkRegistry`, `ProfileResolver` with inheritance and cycle detection, and `VersionManager` producing structured `BenchmarkDiffReport` comparisons.
- **Phase 4 — Rule Catalog Population (`benchmarks/ubuntu/24.04/2.0.0/rules/`)**:
  - Populated all **333** rule YAML files across `rules/section_1/` through `rules/section_7/` (`82`, `45`, `35`, `5`, `74`, `69`, `23`; `318` Automated, `15` Manual; `286` `REFERENCE_VERIFIED`, `47` `SOURCE_CONFLICT`, `0` `OFFICIALLY_VERIFIED`; `333` `VALIDATED`, `0` `APPROVED`).
  - Synchronized `manifest.yaml` (`manifest_status: COMPLETE`, SHA-256 checksums for all 333 rule files) and verified profile resolution (`level1-server`: `259`, `level1-workstation`: `249`, `level2-server`: `333`, `level2-workstation`: `331`).
- **Phase 5 — CLI, Importers, Exporters, and Reporting**:
  - `exporters` (`export_rules`, `export_payload`) supporting JSON, YAML, CSV (25 columns), and Markdown formats with safe output path validation.
  - `importers` (`import_rule_file`, `import_benchmark_package`, `CatalogImportError`) with hardened YAML loading, path traversal checks, and validation enforcement.
  - `reporting` (`CoverageAnalyzer`, `StatisticsAnalyzer`, `ValidationReporter`, `DiffReporter`) generating 7-dimension coverage metrics, statistical breakdowns, validation reports, and version diff reports.
  - `cis-catalog` Click + Rich CLI (`cis_catalog.cli.main:main`) providing 10 read-only commands (`list-benchmarks`, `list-profiles`, `list-rules`, `show-rule`, `search`, `validate`, `coverage`, `statistics`, `compare-versions`, `export`).
  - Generated catalog reports under `reports/` (`BENCHMARK_COVERAGE.md`, `BENCHMARK_COVERAGE.json`, `PROFILE_COVERAGE.md`, `VALIDATION_REPORT.md`, `MISSING_RULES.md`).
- **Phase 6 — Testing and Quality Assurance**:
  - Comprehensive offline test suites under `tests/unit/`, `tests/schema/`, `tests/catalog/`, `tests/integration/`, and `tests/regression/` (including security boundary tests in `tests/unit/test_security.py` and CLI/exporter/reporting unit tests).
- **Phase 7 — Documentation and Final Review**:
  - Complete English technical documentation (`docs/*.md`, `README.md`, `docs/CLI_USAGE.md`), Vietnamese documentation (`docs/vi/PROJECT_OVERVIEW.md`, `docs/vi/ARCHITECTURE.md`, `docs/vi/DEVELOPER_GUIDE.md`), `PROJECT_STATUS.md`, and `reports/FINAL_DEVELOPMENT_REPORT.md`.
- Project root scaffolding (`pyproject.toml`, `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, `.gitignore`, `.github/workflows/ci.yml`).
