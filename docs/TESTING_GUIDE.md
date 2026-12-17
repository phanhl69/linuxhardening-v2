# Testing Guide

## 1. Testing Strategy Overview

The `cis-catalog` test suite verifies data correctness, schema integrity, cross-benchmark invariants, and security boundaries entirely offline without touching live Linux hosts or external servers.

All test suites are managed via `pytest` (configured in [pyproject.toml](file:///home/hlp0609/Documents/do_an/pyproject.toml) with `addopts = "-ra --strict-markers"`).

## 2. Test Layers and Directory Layout

| Test Layer | Location | Registered Marker(s) | Purpose |
|---|---|---|---|
| **Unit Tests** | `tests/unit/` | `unit`, `security` | Validates Pydantic models, `StrictSafeLoader`, path safety, `CatalogValidator` rules, `BenchmarkRegistry`, `ProfileResolver`, `VersionManager`, `exporters`, `importers`, `reporting` analyzers, and the `cis-catalog` CLI using synthetic fixtures. |
| **Schema Tests** | `tests/schema/` | `schema` | Validates JSON Schema Draft 2020-12 definitions in `schemas/` and verifies schema checks against fixtures. |
| **Full Catalog Tests** | `tests/catalog/` | `regression`, `schema` | Loads all 333 rules in [benchmarks/ubuntu/24.04/2.0.0/](file:///home/hlp0609/Documents/do_an/benchmarks/ubuntu/24.04/2.0.0), verifies section/profile/assessment/verification counts, checks manifest SHA-256 parity, and validates simulated evidence payloads against [evidence.schema.json](file:///home/hlp0609/Documents/do_an/schemas/evidence.schema.json). |
| **Integration Tests** | `tests/integration/` | `regression` | Exercises multi-version `BenchmarkRegistry`, filtering/search, `ProfileResolver`, `VersionManager.compare_benchmarks()`, and cross-benchmark duplicate `rule_uid` detection. |
| **Regression Tests** | `tests/regression/` | `regression`, `security` | Locks in minimum verified counts (`>= 286`), zero `APPROVED` unverified/conflicted rules, licensing provenance, test fixture presence, and schema compatibility. |
| **Security Tests** | `tests/unit/test_security.py` | `unit`, `security` | Tests YAML tag rejection, duplicate key rejection, depth/size/node limits, path traversal protection, AST scanning of `src/cis_catalog/`, credential pattern scanning, and zero-network execution. |

## 3. Running Tests

```bash
# Run the full test suite
.venv/bin/python -m pytest

# Run by directory or file
.venv/bin/python -m pytest tests/catalog/test_ubuntu_24_04_catalog.py -v
.venv/bin/python -m pytest tests/integration/test_end_to_end.py -v
.venv/bin/python -m pytest tests/regression/test_catalog_invariants.py -v
.venv/bin/python -m pytest tests/unit/test_security.py -v

# Run by registered pytest marker
.venv/bin/python -m pytest -m security
.venv/bin/python -m pytest -m schema
.venv/bin/python -m pytest -m regression
.venv/bin/python -m pytest -m unit

# Measure code coverage (if pytest-cov is installed)
.venv/bin/python -m pytest --cov=cis_catalog --cov-report=term-missing
```

## 4. Security & Operational Rules for Tests

1. **Zero Network Calls**: Unit, schema, integration, and catalog tests must run completely offline. Never call external URLs during test execution.
2. **No Privileged or Live Host Inspection**: Tests must never execute `sudo`, modify system configuration, or scan the host running `pytest`.
3. **Simulated Evidence Only**: All evaluation scenarios use synthetic payloads validated against [evidence.schema.json](file:///home/hlp0609/Documents/do_an/schemas/evidence.schema.json).
4. **No Secrets in Fixtures**: `tests/fixtures/` and `benchmarks/` are scanned for private keys, cloud access keys, and tokens.
5. **Strict Marker Discipline**: Only use registered markers (`unit`, `schema`, `security`, `regression`) declared in [pyproject.toml](file:///home/hlp0609/Documents/do_an/pyproject.toml).
