# Project Overview — CIS Benchmark Master Rule Catalog

## 1. Purpose and Vision

The **CIS Benchmark Master Rule Catalog** is the foundational, data-driven compliance knowledge base for the **Linux Security Compliance & Hardening Platform**. Rather than hardcoding security checks inside an assessment binary or script, the catalog serves as the **Single Source of Truth (SSOT)** for structured CIS Benchmark security controls across multiple Linux distributions and benchmark versions.

Downstream platform components consume validated, versioned rule packages exported from this catalog:

- **Evidence Collector**: Inspects target host state according to each rule's declarative `required_evidence` and `privilege_requirements`.
- **Rule Evaluation Engine & Assessment Engine**: Evaluates collected or simulated evidence against `expected_state`, `evaluation_operator`, `evaluation_conditions`, and `evaluation_logic`.
- **Profile & Policy Engine**: Resolves profile inheritance and organizational rule selections.
- **Compliance Scoring & Risk Analysis Engines**: Aggregates `assessment_result` outcomes weighted by `severity` and `severity_source`.
- **Remediation Manager & Drift Detection**: Uses remediation metadata (`recommended_state`, `change_risk`, `rollback_supported`) to guide safe, auditable change workflows.
- **Reporting Engine, REST API, & Web Dashboard**: Publishes coverage, audit, and historical compliance reports.

## 2. Current Scope and Boundaries

### In Scope (Catalog Phase)
- Authoritative benchmark discovery, source verification, and licensing compliance tracking.
- Declarative rule definitions in human-readable YAML validated by JSON Schema (Draft 2020-12).
- Initial target benchmark: **CIS Ubuntu Linux 24.04 LTS Benchmark (`v2.0.0`)** across all supported sections (Sections 1–7) and profiles (`level1-server`, `level2-server`, `level1-workstation`, `level2-workstation`).
- Multi-distribution and multi-version repository layout (`ubuntu`, `debian`, `rhel`, `rocky-linux`, `almalinux`, `amazon-linux`, `suse`).
- Python catalog infrastructure (`cis_catalog`): models, loaders, schema + semantic validators, profile resolver, version comparator, coverage analyzer, exporters, and CLI.
- Simulated evidence payloads and comprehensive unit, integration, schema, negative, regression, and security tests.

### Explicitly Out of Scope (Safety & Operational Boundaries)
- **No live target scanning or remote host access**: Evaluation tests run strictly against simulated evidence fixtures.
- **No arbitrary shell execution from rule content**: Rules are declarative specifications; `eval` and arbitrary code execution are prohibited.
- **No automatic system modification or root execution**: Remediation fields are metadata-only (`remediation_summary`, `recommended_state`, `change_risk`). No automated firewall, SSH, PAM, bootloader, or service changes are executed.
- **No frontend, database server, or multi-host agent**: The catalog is framework-independent and operates purely on version-controlled files on any development OS.

## 3. Core Design Principles

1. **Correctness over Quantity**: Unverified controls or inaccessible official sources are explicitly tracked as `UNVERIFIED` or documented as blockers rather than fabricated.
2. **Source Traceability & Licensing Integrity**: Every rule records `references`, `source_location`, `source_version`, `source_license`, and `content_origin` (`official_metadata_only`, `paraphrased_from_reference`, `project_authored`) to respect CIS copyright and open-source licenses.
3. **Independent Status Dimensions**: A rule's *verification status* (source accuracy), *implementation status* (catalog QA maturity), and *assessment result* (runtime host evaluation outcome) are strictly separated.
4. **OS-Independent Execution**: Catalog validation, profile resolution, coverage reporting, and export work on any host without requiring Ubuntu 24.04 or root privileges.
5. **Multi-Version Coexistence**: Older benchmark versions are retained alongside newer releases so historical compliance audits remain reproducible.

## 4. Related Documentation

- [System Architecture](ARCHITECTURE.md)
- [Master Rule Data Model](DATA_MODEL.md)
- [Rule JSON Schema Reference](RULE_SCHEMA.md)
- [Rule Lifecycle](RULE_LIFECYCLE.md)
- [Profile Management](PROFILE_MANAGEMENT.md)
- [Version Management](VERSION_MANAGEMENT.md)
- [Source Verification Process](VERIFICATION_PROCESS.md)
- [Validation Guide](VALIDATION_GUIDE.md)
