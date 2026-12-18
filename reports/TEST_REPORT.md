# Test & Quality Assurance Report: CIS Benchmark Master Rule Catalog

- **Benchmark**: `cis-ubuntu-24.04-lts` `v2.0.0` (`ubuntu 24.04`)
- **Test Environment**: Local workspace `.venv`, Linux, Python `3.14.10`, `pytest 9.2.0`, `ruff 0.17.8`, `mypy 2.5.0`
- **Overall Pytest Status**: **PASSED** (`93 passed`, `0 failed`, `0 skipped`)
- **Overall Code Coverage**: **97%** (`3310` statements, `102` missed)
- **Catalog Validation Status**: **PASSED** (`--release --strict-official`: `339` checked files, `333` checked rules, `0` errors, `0` warnings)
- **Ruff & Mypy Status**: `ruff check src tests`: `All checks passed!`; `mypy src/cis_catalog/reporting/coverage.py src/cis_catalog/cli/main.py`: `Success: no issues found in 2 source files` (Note: running `mypy src/cis_catalog` in workspace `.venv` encounters 1 pre-existing stub error on `src/cis_catalog/loaders/yaml_loader.py:216` due to inherited system `types-PyYAML 6.0`; GitHub Actions uses PyPI `types-PyYAML`)

---

## 1. Test Suite Executive Summary

Executed command in clean isolated virtual environment:

```bash
python -m pytest --cov=cis_catalog --cov-report=term-missing -q
```

| Metric | Observed Result |
| --- | --- |
| Total Collected Tests | `93` |
| Passed | `93` |
| Failed | `0` |
| Skipped | `0` |
| Total Source Statements (`cis_catalog`) | `3310` |
| Missed Statements | `102` |
| Total Coverage | `97%` |

> **Environment Note**: Pytest, Ruff, catalog validation, and CLI checks ran locally in workspace `.venv` (Python `3.14.10`). In `.venv`, `include-system-site-packages = true` inherits system `types-PyYAML 6.0`, so `mypy src/cis_catalog` reports a `no-untyped-call` error on pre-existing `src/cis_catalog/loaders/yaml_loader.py:216` (`dispose`), while modified files (`coverage.py`, `cli/main.py`) pass `mypy` with 0 errors. GitHub Actions CI for post-`54d8dfb` changes has not run yet (local changes uncommitted).

---

## 2. Breakdown by Test Directory & Marker

### 2.1 Breakdown by Test Directory and File

| Directory | File | Tests | Result | Scope |
| --- | --- | ---: | --- | --- |
| `tests/unit/` | `test_cli_and_exporters.py` | 18 | 18 passed | Exporters (JSON/YAML/CSV/Markdown), importers, traversal/symlink rejection, all 10 CLI commands & exit codes |
| `tests/unit/` | `test_loaders.py` | 10 | 10 passed | `StrictSafeLoader` limits/tags/duplicates, `resolve_safe_path`, `CatalogLoader` strict vs non-strict & symlink blocks |
| `tests/unit/` | `test_models.py` | 6 | 6 passed | Shared contract enums, `build_rule_uid`/`parse_rule_uid`, flat & grouped `Rule` models, extra-field rejection |
| `tests/unit/` | `test_profile_resolver.py` | 3 | 3 passed | Profile inheritance, exclusions, dependency inclusion, unknown/cyclic profile detection |
| `tests/unit/` | `test_registry.py` | 3 | 3 passed | `BenchmarkRegistry` multi-version indexing, filtering, search, non-numeric sort fallbacks |
| `tests/unit/` | `test_reporting.py` | 9 | 9 passed | `CoverageAnalyzer` (including shared `official_cis_ids` syntax/normalization, strict `benchmark_id`, and rejected total/duplicate isolation), `StatisticsAnalyzer`, `ValidationReporter`, `DiffReporter` & real `v1.0.0_to_v2.0.0.yaml` summary |
| `tests/unit/` | `test_security.py` | 6 | 6 passed | Security boundaries: YAML tags/bombs, path traversal, AST scan of `src/cis_catalog`, secret scan, zero-network guard |
| `tests/unit/` | `test_validators.py` | 21 | 21 passed | All 15 Section 8 validation rules, strict `APPROVED` policy, `PARTIAL` vs `COMPLETE` manifest parity, YAML load errors, grouped rules |
| `tests/unit/` | `test_version_manager.py` | 1 | 1 passed | `VersionManager` diff detection across added, removed, renumbered, modified, and unchanged rules |
| `tests/catalog/` | `test_ubuntu_24_04_catalog.py` | 8 | 8 passed | Full 333-rule validation, counts, SHA-256 parity, 47-conflict provenance, manifest copy mutation checks, release missing-data checks (`manifest.yaml`/`yml`, missing `sha256`, missing Section 7, missing profile), 4 profiles, 7-section simulated evidence |
| `tests/regression/` | `test_catalog_invariants.py` | 4 | 4 passed | AST no-exec/no-subprocess check, fixture secret scan, deterministic loading/resolution, full 333-rule regression invariants |
| `tests/integration/` | `test_end_to_end.py` | 2 | 2 passed | Multi-version registry + `VersionManager` diff against real catalog + synthetic `v2.1.0`; cross-benchmark `DUPLICATE_RULE_UID` detection |
| `tests/schema/` | `test_schemas.py` | 2 | 2 passed | `SchemaValidator` sample schema negative checks, Draft 2020-12 fixture catalog validation, and `rule.schema.json` `APPROVED` policy enforcement |
| **Total** | **13 test files** | **93** | **93 passed** | **100% pass rate** |

### 2.2 Breakdown by Registered Pytest Marker (`--strict-markers`)

Markers registered in [pyproject.toml](../pyproject.toml) (`unit`, `schema`, `security`, `regression`) can overlap on the same test item:

| Marker | Collected Count | Files / Scope |
| --- | ---: | --- |
| `unit` | `77` | All 9 files under `tests/unit/` |
| `security` | `22` | `tests/unit/test_loaders.py` (10), `tests/unit/test_security.py` (6), `tests/regression/test_catalog_invariants.py` (4), `tests/unit/test_cli_and_exporters.py` (2) |
| `regression` | `14` | `tests/catalog/test_ubuntu_24_04_catalog.py` (8), `tests/regression/test_catalog_invariants.py` (4), `tests/integration/test_end_to_end.py` (2) |
| `schema` | `10` | `tests/catalog/test_ubuntu_24_04_catalog.py` (8), `tests/schema/test_schemas.py` (2) |

### 2.3 Coverage Across Required Test Categories (Section 13)

- **Unit Tests (`77`)**: Full coverage of models, hardened YAML/catalog loaders, semantic/schema validators, registry, profile resolver, version manager, exporters, importers, reporters, and all 10 CLI commands.
- **Integration Tests (`2`)**: End-to-end real-catalog + synthetic `v2.1.0` multi-version filtering, `ProfileResolver`, `VersionManager` diffing, and cross-benchmark `DUPLICATE_RULE_UID` detection.
- **Regression Tests (`14`)**: Locks in `333` total rules, `>= 286` `REFERENCE_VERIFIED` rules, `0` `UNVERIFIED` rules, `0` `APPROVED` unverified/conflicted rules, exact section/profile counts, SHA-256 manifest parity, release missing-data rejection, 47-conflict dual-repo traceability, and `content_origin`/`distributable` invariants.
- **Negative Tests**: Covered across `test_validators.py` (all 15 error codes plus strict `APPROVED` and `COMPLETE`/`PARTIAL` manifest checks), `test_models.py`, `test_loaders.py`, `test_profile_resolver.py`, `test_cli_and_exporters.py`, `test_reporting.py` (official ID-set invalid guards & subset-only separation), `test_schemas.py`, and `test_ubuntu_24_04_catalog.py`.
- **Security Tests (`22`)**: Rejects `!!python/...` and custom YAML tags, duplicate keys, size/depth/node-count bombs, `..`/null-byte/symlink path traversals; verifies AST absence of `eval`/`exec`/`os.system`/`os.popen`/`subprocess` in `src/cis_catalog/`, absence of private keys/cloud/API tokens in `tests/fixtures/` and `benchmarks/`, and zero network calls (`socket`, `urllib.request` monkeypatched).
- **Schema Tests (`10`)**: Validates JSON Schema Draft 2020-12 contracts (`rule.schema.json`, `benchmark.schema.json`, `profile.schema.json`, `evidence.schema.json`) against fixture catalogs, all 333 real catalog rules, manifest mutations, and simulated 7-section evidence payloads.

---

## 3. Per-Module Code Coverage (`pytest --cov=cis_catalog --cov-report=term-missing`)

| Module | Stmts | Miss | Cover | Missing Lines |
| --- | ---: | ---: | ---: | --- |
| `src/cis_catalog/__init__.py` | 7 | 0 | 100% | — |
| `src/cis_catalog/cli/__init__.py` | 3 | 0 | 100% | — |
| `src/cis_catalog/cli/main.py` | 546 | 12 | 98% | 100-101, 156-157, 820, 822-823, 1284, 1288-1290, 1294 |
| `src/cis_catalog/exporters/__init__.py` | 3 | 0 | 100% | — |
| `src/cis_catalog/exporters/exporter.py` | 198 | 3 | 98% | 124, 126, 274 |
| `src/cis_catalog/importers/__init__.py` | 3 | 0 | 100% | — |
| `src/cis_catalog/importers/importer.py` | 135 | 2 | 99% | 220-221 |
| `src/cis_catalog/loaders/__init__.py` | 3 | 0 | 100% | — |
| `src/cis_catalog/loaders/catalog_loader.py` | 173 | 8 | 95% | 309-318, 326-335 |
| `src/cis_catalog/loaders/yaml_loader.py` | 107 | 1 | 99% | 195 |
| `src/cis_catalog/models/__init__.py` | 6 | 0 | 100% | — |
| `src/cis_catalog/models/benchmark.py` | 93 | 2 | 98% | 83, 130 |
| `src/cis_catalog/models/enums.py` | 141 | 0 | 100% | — |
| `src/cis_catalog/models/evidence.py` | 33 | 0 | 100% | — |
| `src/cis_catalog/models/profile.py` | 43 | 1 | 98% | 44 |
| `src/cis_catalog/models/rule.py` | 212 | 5 | 98% | 75, 114, 162, 322, 343 |
| `src/cis_catalog/registry/__init__.py` | 4 | 0 | 100% | — |
| `src/cis_catalog/registry/benchmark_registry.py` | 148 | 0 | 100% | — |
| `src/cis_catalog/registry/profile_resolver.py` | 85 | 6 | 93% | 87-90, 97, 111-112, 145 |
| `src/cis_catalog/registry/version_manager.py` | 160 | 11 | 93% | 131-132, 161, 242, 285-302 |
| `src/cis_catalog/reporting/__init__.py` | 5 | 0 | 100% | — |
| `src/cis_catalog/reporting/coverage.py` | 410 | 18 | 96% | 54, 91, 99, 479-483, 579-581, 677, 726, 877, 891-896, 901-906 |
| `src/cis_catalog/reporting/diff_report.py` | 72 | 6 | 92% | 67, 73-74, 80, 116-117 |
| `src/cis_catalog/reporting/statistics.py` | 77 | 1 | 99% | 85 |
| `src/cis_catalog/reporting/validation_report.py` | 28 | 0 | 100% | — |
| `src/cis_catalog/validators/__init__.py` | 3 | 0 | 100% | — |
| `src/cis_catalog/validators/catalog_validator.py` | 505 | 23 | 95% | 529, 578, 888, 1265, 1345, 1362, 1380-1391, 1394, 1413-1426, 1500, 1524-1525, 1529, 1554, 1604, 1641, 1660, 1679, 1705, 1732 |
| `src/cis_catalog/validators/schema_validator.py` | 107 | 3 | 97% | 71, 73, 138 |
| **TOTAL** | **3310** | **102** | **97%** | — |

---

## 4. Catalog Validation & Integrity Summary

Executed command:

```bash
.venv/bin/python -m cis_catalog.cli.main validate --path benchmarks/ubuntu/24.04/2.0.0 --strict-official --format json
```

- **Valid**: `true`
- **Checked Files**: `339` (`metadata.yaml`, `manifest.yaml`, 4 profile YAML files, `333` rule YAML files)
- **Checked Rules**: `333`
- **Error Count**: `0`
- **Warning Count**: `0`
- **Section Distribution** (`333` total):
  - Section 1 (Initial Setup): `82` (`79` Automated, `3` Manual; `57` `REFERENCE_VERIFIED`, `25` `SOURCE_CONFLICT`)
  - Section 2 (Services): `45` (`44` Automated, `1` Manual; `43` `REFERENCE_VERIFIED`, `2` `SOURCE_CONFLICT`)
  - Section 3 (Network Configuration): `35` (`34` Automated, `1` Manual; `35` `REFERENCE_VERIFIED`, `0` `SOURCE_CONFLICT`)
  - Section 4 (Host-Based Firewall): `5` (`5` Automated, `0` Manual; `4` `REFERENCE_VERIFIED`, `1` `SOURCE_CONFLICT`)
  - Section 5 (Access, Authentication and Authorization): `74` (`72` Automated, `2` Manual; `66` `REFERENCE_VERIFIED`, `8` `SOURCE_CONFLICT`)
  - Section 6 (Logging and Auditing): `69` (`62` Automated, `7` Manual; `58` `REFERENCE_VERIFIED`, `11` `SOURCE_CONFLICT`)
  - Section 7 (System Maintenance): `23` (`22` Automated, `1` Manual; `23` `REFERENCE_VERIFIED`, `0` `SOURCE_CONFLICT`)
- **Profile Resolution** (`ProfileResolver`):
  - `level1-server`: `259` effective rules (`259` direct, `0` warnings)
  - `level1-workstation`: `249` effective rules (`249` direct, `0` warnings)
  - `level2-server`: `333` effective rules (`74` direct + `level1-server`, `0` warnings)
  - `level2-workstation`: `331` effective rules (`82` direct + `level1-workstation`, `0` warnings)
- **Licensing & Provenance**:
  - All `333` rules have `distributable: true`, `content_origin: paraphrased_from_reference`, non-empty `references`, `source_location`, and MIT reference `source_license`.
  - `0` rules use `official_verbatim` or restricted proprietary markers; `0` credentials or private keys exist in `benchmarks/` or `tests/fixtures/`.

---

## 5. Honest Scope Notes: Rule `test_status: NOT_TESTED` & Simulated Fixtures

1. **Rule-Level `test_status` (`333 / 333` `NOT_TESTED`)**:
   - All `333` rules in `benchmarks/ubuntu/24.04/2.0.0/rules/` report `test_status: NOT_TESTED` (`rules_passing_tests: 0`).
   - By architectural boundary, this repository is an offline declarative rule catalog and validation framework; it does **not** execute compliance collectors or evaluators against live Ubuntu 24.04 hosts.
2. **Authored `test_cases` vs Live Assessment**:
   - `330 / 333` rules (`99.1%`) contain authored `test_cases`, `pass_fixtures`, and `fail_fixtures` (all `318` Automated rules and `12` of `15` Manual rules).
   - `3` Manual rules (`1.1.1.11`, `1.2.1.1`, `1.2.2.1`) have empty `test_cases` (`[]`) and carry `manual_review_requirements` guidance.
   - `test_simulated_evidence_fixtures_across_all_seven_sections` verifies offline schema conformance against [schemas/evidence.schema.json](../schemas/evidence.schema.json) using synthetic payloads across all 7 sections and 5 outcomes (`PASS`/`MANUAL_REVIEW`, `FAIL`, `NOT_APPLICABLE`, `ERROR`, `UNKNOWN`). Promotion of rule `test_status` to `PASSING` and `implementation_status` to `APPROVED` requires downstream runtime evaluation plus verification against the gated official CIS v2.0.0 PDF.

---

## 6. Additional Static Check Observations (Outside Pytest)

- **Ruff (`.venv/bin/ruff check src tests`)**: Exited with code `0` (`All checks passed!`).
- **Mypy (`.venv/bin/mypy`)**: Targeted check on modified modules (`src/cis_catalog/reporting/coverage.py`, `src/cis_catalog/cli/main.py`) exited with code `0` (`Success: no issues found in 2 source files`). Running `.venv/bin/mypy src/cis_catalog` in the local `.venv` reports 1 pre-existing `no-untyped-call` error on `src/cis_catalog/loaders/yaml_loader.py:216` because `.venv` inherits older system `types-PyYAML 6.0` (while CI uses PyPI `types-PyYAML`).
