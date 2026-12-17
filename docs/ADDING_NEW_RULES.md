# Adding New Rules

## 1. Prerequisites and Policy

Before authoring a new rule YAML file:

1. **Verify the Control Exists**: Confirm the CIS ID, title, section, and profile applicability against an authoritative or pinned MIT/BSD reference source (see [VERIFICATION_PROCESS.md](file:///home/hlp0609/Documents/do_an/docs/VERIFICATION_PROCESS.md)). Never invent CIS IDs or thresholds.
2. **Respect Licensing Boundaries**: Never paste verbatim proprietary CIS Benchmark prose. Set `content_origin` accurately (`official_metadata_only`, `paraphrased_from_reference`, or `project_authored`) and record `source_license`. See [LICENSING.md](file:///home/hlp0609/Documents/do_an/docs/LICENSING.md).
3. **Use Declarative Audit Specs**: Express checks using the supported `audit_method` and `evaluation_operator` vocabulary defined in [rule.schema.json](file:///home/hlp0609/Documents/do_an/schemas/rule.schema.json).

## 2. File Naming and Placement

Place each rule in its section directory under the target benchmark release:

```text
benchmarks/<os_distribution>/<os_version>/<benchmark_version>/rules/section_<N>/<cis_id>_<slug>.yaml
```

Example: `benchmarks/ubuntu/24.04/2.0.0/rules/section_1/1.1.1.1_ensure_cramfs_kernel_module_is_not_available.yaml`.

The `rule_uid` must follow the canonical format:

```text
cis.<os_distribution>.<os_version>.v<major>_<minor>_<patch>.<cis_id_underscored>
```

Example: `cis.ubuntu.24.04.v2_0_0.1_1_1_1`.

## 3. Authoring Workflow

```mermaid
flowchart TD
    S1["1. Verify Control & Source Provenance"] --> S2["2. Author Rule YAML in rules/section_<N>/"]
    S2 --> S3{"Assessment Type?"}
    S3 -- Automated --> S4["Add evaluation_conditions, test_cases, pass_fixtures, fail_fixtures"]
    S3 -- Manual --> S5["Add manual_review_requirements & test_cases"]
    S4 --> S6["3. Update profiles/*.yaml if needed & manifest.yaml (sha256 + counts)"]
    S5 --> S6
    S6 --> S7["4. Run cis-catalog validate & pytest"]
```

### Required Checklist per Rule

- **Identification & Classification**: `schema_version`, `rule_uid`, `cis_id`, `title`, `benchmark_id`, `benchmark_version`, `os_family`, `os_distribution`, `os_version`, `section_id`, `subsection_id`, `category`, `profiles`, `assessment_type`, `severity`, `severity_source`, `severity_rationale`, `verification_status`, `implementation_status`.
- **Source Traceability**: At least one entry in `references` with `title`/`name` and a locator (`url`, `commit_sha`, `version`, `section`), plus `source_location`, `source_version`, `source_license`, and `content_origin`.
- **Audit & Error Handling**: `audit_method`, `collector_type`, `required_evidence`, `expected_state`, `evaluation_operator`, `evaluation_logic` (`pass_when`/`PASS` and `fail_when`/`FAIL`), and `error_handling` (never default missing or unreadable evidence to `PASS`).
- **Automated vs. Manual**:
  - `Automated` rules require `automation_supported: true`, `test_cases` (`>= 1`), `pass_fixtures` (`>= 1`), and `fail_fixtures` (`>= 1`).
  - `Manual` rules require non-empty `manual_review_requirements`.
- **Manifest Synchronization**: Add the rule entry to `manifest.yaml` (including `file_path` and SHA-256 checksum) and update `catalog_total_rules` and section counts.

## 4. Validate Before Committing

Run both schema/semantic validation and the test suite:

```bash
.venv/bin/python -m pytest tests/catalog/ tests/regression/
cis-catalog validate
```
