# Contributing to CIS Benchmark Master Rule Catalog

Thank you for contributing to the CIS Benchmark Master Rule Catalog. Because this repository serves as a Single Source of Truth for security compliance tooling, accuracy, source traceability, and licensing discipline are mandatory.

## Core Principles

1. **Never fabricate CIS data**: Do not invent Rule IDs, benchmark versions, profile mappings, or PASS/FAIL thresholds without verified evidence.
2. **Preserve source traceability**: Every rule must include valid `references`, `source_location`, `source_version`, `source_license`, and an accurate `verification_status`.
3. **Respect copyright & licensing**: Do not commit verbatim proprietary CIS text where redistribution is not permitted. Prefer project-authored technical descriptions, rule identifiers, and declarative audit specifications.
4. **Never mark unverified rules as `APPROVED`**: Rules with `UNVERIFIED`, `SOURCE_CONFLICT`, or `NEEDS_REVIEW` status will fail catalog validation if marked `APPROVED`.
5. **Keep versions isolated**: Never delete older benchmark versions or mix Rule IDs across benchmark releases.

## Development Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Validation and Testing Checklist

Before submitting any change, ensure all checks pass locally:

```bash
pytest
```

For rule additions or modifications:
- Validate against JSON Schemas and the Python `CatalogValidator`.
- Ensure automated rules include `test_cases`, `pass_fixtures`, and `fail_fixtures`.
- Ensure manual rules include `manual_review_requirements`.
- Do not include credentials, secrets, or live environment captures containing sensitive host details.
- Follow existing Python type annotations and modular structure under `src/cis_catalog/`.
