# Development Roadmap

## 1. Current Project Phase Status

The Master Rule Catalog framework, JSON Schemas, complete Python core library (`models`, `loaders`, `validators`, `registry`, `importers`, `exporters`, `reporting`, `cli`), 333-rule `cis-ubuntu-24.04-lts` (`v2.0.0`) reference-verified catalog, offline test suite, and English/Vietnamese documentation are implemented and verified.

```mermaid
flowchart LR
    P1["Phase 1-2: Source Research & Schemas<br/>(Done: 333 rules, 4 JSON schemas)"] --> P2["Phase 3-4: Core Python Engine & Catalog<br/>(Done: models, loaders, validators, registry, 333 YAML rules)"]
    P2 --> P3["Phase 5-6: CLI, Exporters, Coverage & QA<br/>(Done: cis-catalog CLI, reports, tests)"]
    P3 --> P4["Phase 7: Documentation & Final Review<br/>(Done; Official CIS Cross-Check Blocked on Auth Gate)"]
    P4 --> P5["Phase 8: Multi-Distro Expansion & Runtime Engine<br/>(Planned: Ubuntu 22.04, Debian, RHEL, Collectors)"]
```

## 2. Milestone Breakdown

### Completed Foundations
- **Source Verification & Licensing**: Cross-verified 333 rules (`318` Automated, `15` Manual; `286` `REFERENCE_VERIFIED`, `47` `SOURCE_CONFLICT`) across pinned MIT-licensed `UBUNTU24-CIS` and `UBUNTU24-CIS-Audit` repositories, plus `v1.0.0 -> v2.0.0` mapping (`312` v1.0.0 controls mapped, including `101` structural/renumbering entries).
- **JSON Schema Contracts**: Published Draft 2020-12 schemas in [schemas/](file:///home/hlp0609/Documents/do_an/schemas): `rule.schema.json`, `benchmark.schema.json`, `profile.schema.json`, and `evidence.schema.json`.
- **Hardened Python Core (`src/cis_catalog/`)**:
  - `models/`: Pydantic v2 models and orthogonal status enums (`AssessmentResult`, `VerificationStatus`, `ImplementationStatus`).
  - `loaders/`: `StrictSafeLoader` (rejects custom/Python tags, duplicate keys, size/depth/node bombs) and `resolve_safe_path` traversal protection.
  - `validators/`: `SchemaValidator` and 15-check `CatalogValidator`.
  - `registry/`: `BenchmarkRegistry`, `ProfileResolver`, and `VersionManager`.
  - `importers/` & `exporters/`: Safe package/rule ingestion and JSON, YAML, CSV, and Markdown export utilities.
  - `reporting/` & `cli/`: `CoverageAnalyzer`, `StatisticsAnalyzer`, `ValidationReporter`, `DiffReporter`, and the 10-command read-only `cis-catalog` CLI.
- **Reports, Tests & Documentation**: Generated coverage, profile, validation, missing-rules, and final development reports under `reports/`; built offline unit, schema, catalog, integration, regression, and security tests under `tests/`; and authored English (`docs/`) and Vietnamese (`docs/vi/`) documentation.

### Near-Term Priorities
1. **Official CIS v2.0.0 Cross-Verification** (once an authorized PDF/XML is provided):
   - Confirm `official_total_rules` in `manifest.yaml`.
   - Resolve the 47 `SOURCE_CONFLICT` NIST 800-53 Rev 5 tag discrepancies and 15 manual audit wordings.
   - Promote eligible rules from `REFERENCE_VERIFIED` to `OFFICIALLY_VERIFIED` and `APPROVED`.
2. **Rule Evaluation Engine Integration**:
   - Build a standalone evaluator consuming exported JSON/YAML rule packages and `evidence.schema.json` payloads.
   - Execute all 318 automated rules' `pass_fixtures`, `fail_fixtures`, and `error_fixtures` end-to-end to promote rules from `VALIDATED` to `TESTED`.

### Long-Term Expansion (Multi-OS & Platform Integration)
1. **Additional Benchmarks**:
   - Ubuntu `22.04` LTS and `20.04` LTS (historical compliance & diff testing).
   - Debian, Red Hat Enterprise Linux (RHEL 9), Rocky Linux, AlmaLinux, Amazon Linux, and SUSE Linux Enterprise Server.
2. **Downstream Platform Services**:
   - Read-only Evidence Collector daemon/agent with privilege isolation.
   - Compliance Scoring Engine, Drift Detection, and Audit Reporting Dashboard.
