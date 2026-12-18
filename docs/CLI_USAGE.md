# CLI Usage Reference (`cis-catalog`)

`cis-catalog` is the read-only command-line interface for querying, searching, validating, analyzing, comparing, and exporting the **CIS Benchmark Master Rule Catalog**.

> **Entry Point**: `cis-catalog` invokes `cis_catalog.cli.main:main` (defined in [pyproject.toml](../pyproject.toml) and implemented in [src/cis_catalog/cli/main.py](../src/cis_catalog/cli/main.py)).

---

## 1. Global Options & Environment Variables

### Synopsis

```bash
cis-catalog [GLOBAL_OPTIONS] COMMAND [COMMAND_OPTIONS] [ARGS]...
```

### Global Options

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `--catalog-root` | `DIRECTORY` | `$CIS_CATALOG_ROOT` or `./benchmarks` | Path to the root benchmarks directory. |
| `--schemas-dir` | `DIRECTORY` | `$CIS_SCHEMAS_DIR` or `./schemas` | Path to the JSON Schema directory. |
| `-h`, `--help` | Flag | — | Show help message and exit. |

> **Per-Command Availability**: Every subcommand also accepts `--catalog-root`, `--schemas-dir`, and `-h` / `--help` directly after the subcommand name. When specified on a subcommand, `--catalog-root` or `--schemas-dir` overrides the top-level option and environment variable.

### Environment Variables

| Variable | Fallback Default | Resolution Behavior |
| --- | --- | --- |
| `CIS_CATALOG_ROOT` | `benchmarks` | Used when `--catalog-root` is not provided on the CLI (empty string falls back to `benchmarks`). The resolved directory must exist (`exit code 2` if missing). |
| `CIS_SCHEMAS_DIR` | `schemas` | Used when `--schemas-dir` is not explicitly provided on the CLI (empty string falls back to `schemas`). If `--schemas-dir` is explicitly passed on the CLI, it **must** exist as a directory (`exit code 2` if missing); otherwise, an existing `./schemas` or `$CIS_SCHEMAS_DIR` directory is used automatically, or `None` if absent. |

---

## 2. Exit Codes

| Exit Code | Meaning | Trigger Conditions |
| ---: | --- | --- |
| `0` | **Success** | Command completed successfully (`validate` found 0 errors). |
| `1` | **Validation / Execution Failure** | `validate` reported `valid == False` (schema or semantic errors); catalog YAML loading raised `YAMLLoadError`, `ValueError`, or `OSError`; `compare-versions --mapping-file` failed to parse YAML; `export` failed (`PathTraversalError`, `ValueError`, or `OSError`); or execution was aborted (`Ctrl+C`). |
| `2` | **Usage / Not-Found / Ambiguity Error** | Missing `--catalog-root`, explicit `--schemas-dir`, `validate --path`, `--mapping-file`, `--old-path`, or `--new-path`; rule not found or multiple rules match `cis_id` in `show-rule`; no matching benchmarks found for `coverage` or `compare-versions --old-version/--new-version`; or Click CLI argument/option/choice validation errors (`UsageError` / `BadParameter`). |

---

## 3. Shared Rule Filtering Flags

The commands `list-rules`, `search`, `statistics`, and `export` share the following filtering flags:

| Flag | Example | Matching Behavior |
| --- | --- | --- |
| `--os TEXT` | `--os ubuntu` | Case-insensitive exact match against `os_distribution`. |
| `--os-version TEXT` | `--os-version 24.04` | Exact match against `os_version`. |
| `--benchmark-version TEXT` | `--benchmark-version 2.0.0` | Exact match against `benchmark_version`. |
| `--section TEXT` | `--section 1` | Exact match against `section_id`. |
| `--profile TEXT` | `--profile level1-server` | Resolves profile inheritance via `ProfileResolver` against matching benchmarks (`level2-server` includes inherited `level1-server` rules); falls back to direct `profiles` / `supported_profiles` token matching if profile definition resolution fails. |
| `--severity TEXT` | `--severity High` | Case-insensitive enum match: `Critical`, `High`, `Medium`, `Low`, `Informational`, `Unrated`. |
| `--assessment-type TEXT` | `--assessment-type Automated` | Case-insensitive enum match: `Automated`, `Manual`, `Hybrid`. |
| `--verification-status TEXT` | `--verification-status REFERENCE_VERIFIED` | Case-insensitive enum match: `UNVERIFIED`, `REFERENCE_VERIFIED`, `OFFICIALLY_VERIFIED`, `SOURCE_CONFLICT`, `NEEDS_REVIEW`. |
| `--implementation-status TEXT` | `--implementation-status VALIDATED` | Case-insensitive enum match: `DRAFT`, `DEFINED`, `VALIDATED`, `TESTED`, `APPROVED`, `DEPRECATED`. |
| `--tag TEXT` | `--tag filesystem` | Exact tag membership in `rule.tags`. |

Invalid values for `--severity`, `--assessment-type`, `--verification-status`, or `--implementation-status` fail immediately with exit code `2` and display the allowed enum values.

---

## 4. Command Reference (All 10 Commands)

### 4.1 `list-benchmarks`

List indexed CIS Benchmark releases in the catalog.

```bash
cis-catalog list-benchmarks [OPTIONS]
```

**Options**:
- `--os TEXT` — Filter by OS distribution.
- `--os-version TEXT` — Filter by OS version.
- `--format [table|json|yaml|csv|markdown]` — Output format (default: `table`).
- `--catalog-root DIRECTORY`, `--schemas-dir DIRECTORY`, `-h, --help`

**Examples**:

```bash
cis-catalog list-benchmarks
cis-catalog list-benchmarks --os ubuntu --format json
```

---

### 4.2 `list-profiles`

List profiles and resolved rule counts (including inherited rules via `ProfileResolver`) across benchmarks.

```bash
cis-catalog list-profiles [OPTIONS]
```

**Options**:
- `--os TEXT` — Filter by OS distribution.
- `--os-version TEXT` — Filter by OS version.
- `--benchmark-version TEXT` — Filter by Benchmark version.
- `--format [table|json|yaml|csv|markdown]` — Output format (default: `table`).
- `--catalog-root DIRECTORY`, `--schemas-dir DIRECTORY`, `-h, --help`

**Examples**:

```bash
cis-catalog list-profiles
cis-catalog list-profiles --os ubuntu --os-version 24.04 --format yaml
```

---

### 4.3 `list-rules`

List catalog rules matching optional filters.

```bash
cis-catalog list-rules [OPTIONS]
```

**Options**:
- All [Shared Rule Filtering Flags](#3-shared-rule-filtering-flags) (`--os`, `--os-version`, `--benchmark-version`, `--section`, `--profile`, `--severity`, `--assessment-type`, `--verification-status`, `--implementation-status`, `--tag`).
- `--format [table|json|yaml|csv|markdown]` — Output format (default: `table`).
- `--catalog-root DIRECTORY`, `--schemas-dir DIRECTORY`, `-h, --help`

**Examples**:

```bash
cis-catalog list-rules --section 4 --format table
cis-catalog list-rules --profile level1-server --verification-status SOURCE_CONFLICT --format markdown
```

---

### 4.4 `show-rule`

Show detailed metadata for a single rule by `rule_uid` or `cis_id`.

```bash
cis-catalog show-rule [OPTIONS] RULE_UID_OR_CIS_ID
```

**Arguments**:
- `RULE_UID_OR_CIS_ID` (required) — Exact `rule_uid` (checked first) or `cis_id`. If multiple rules across versions share a `cis_id`, exits with code `2` and prompts to specify `--benchmark-version` or the exact `rule_uid`.

**Options**:
- `--os TEXT` — Filter candidate rules by OS distribution.
- `--os-version TEXT` — Filter candidate rules by OS version.
- `--benchmark-version TEXT` — Filter candidate rules by Benchmark version.
- `--format [table|json|yaml|markdown]` — Output format (default: `table`). *Note: `csv` is not supported for `show-rule`.*
- `--catalog-root DIRECTORY`, `--schemas-dir DIRECTORY`, `-h, --help`

**Examples**:

```bash
cis-catalog show-rule 1.1.1.1
cis-catalog show-rule cis.ubuntu.24.04.v2_0_0.1_1_1_1 --format yaml
cis-catalog show-rule 5.1.1 --benchmark-version 2.0.0 --format json
```

---

### 4.5 `search`

Search rules by case-insensitive substring keyword across `rule_uid`, `cis_id`, `title`, `description`, and `tags`.

```bash
cis-catalog search [OPTIONS] QUERY
```

**Arguments**:
- `QUERY` (required) — Search keyword string.

**Options**:
- All [Shared Rule Filtering Flags](#3-shared-rule-filtering-flags).
- `--format [table|json|yaml|csv|markdown]` — Output format (default: `table`).
- `--catalog-root DIRECTORY`, `--schemas-dir DIRECTORY`, `-h, --help`

**Examples**:

```bash
cis-catalog search sshd
cis-catalog search auditd --profile level2-server --assessment-type Automated --format json
```

---

### 4.6 `validate`

Validate JSON schemas, benchmark metadata, manifests, profiles, dependencies, licensing policies, and catalog invariants using `CatalogValidator`.

```bash
cis-catalog validate [OPTIONS]
```

**Options**:
- `--path PATH` — Path to a specific benchmark directory or catalog root (defaults to `--catalog-root`).
- `--release` — Flag; enforce full release acceptance (`manifest.yaml`/`manifest.yml` required with `manifest_status: COMPLETE`, 64-hex `sha256` per rule, two-way section/profile parity, and official approval policy).
- `--strict-official` — Flag; explicitly assert `OFFICIALLY_VERIFIED` and `review_status: APPROVED` for any rule marked `APPROVED` (enforced by default per catalog policy).
- `--allow-reference-approved` — Flag; legacy compatibility mode permitting `REFERENCE_VERIFIED` rules to carry `APPROVED` when schemas are omitted (cannot be combined with `--strict-official` or `--release`).
- `--format [table|json|markdown]` — Output format (default: `table`). *Note: `table` prints up to 50 issue rows in the summary table; `json` and `markdown` emit the full report.*
- `--catalog-root DIRECTORY`, `--schemas-dir DIRECTORY`, `-h, --help`

**Examples**:

```bash
cis-catalog validate
cis-catalog validate --path benchmarks/ubuntu/24.04/2.0.0 --strict-official --format markdown
```

---

### 4.7 `coverage`

Analyze multi-dimensional catalog and profile coverage (official coverage status, verification breakdown, schema validity, automated/manual completeness, test coverage, and per-profile coverage).

```bash
cis-catalog coverage [OPTIONS]
```

**Options**:
- `--os TEXT` — Filter by OS distribution.
- `--os-version TEXT` — Filter by OS version.
- `--benchmark-version TEXT` — Filter by Benchmark version.
- `--official-baseline PATH` — Optional path to a local YAML/JSON file with user-supplied official baseline metadata (`source`, non-empty matching `benchmark_id`, matching `benchmark_version`, `complete_benchmark_coverage: true`, non-empty duplicate-free `official_cis_ids`, and optional consistent `official_total_recommendations`). Every item in `official_cis_ids` must be a `str`; outer whitespace is stripped, and the normalized value must match the schema `cis_id` pattern `^\d+(?:\.\d+)+$` (no blank elements, invalid syntax, or duplicates after whitespace trimming). When omitted or rejected, official benchmark coverage remains `N/A`, official totals preserve only verified catalog/manifest values (or `null`), catalog `duplicate_rules` stays unaffected by external baseline mistakes, and rejected external totals are never adopted into official metrics.
- `--format [table|markdown|json]` — Output format (default: `table`).
- `--catalog-root DIRECTORY`, `--schemas-dir DIRECTORY`, `-h, --help`

**Examples**:

```bash
cis-catalog coverage
cis-catalog coverage --os ubuntu --os-version 24.04 --benchmark-version 2.0.0 --format json
cis-catalog coverage --os ubuntu --os-version 24.04 --benchmark-version 2.0.0 \
  --official-baseline /tmp/official_baseline.yaml --format markdown
```

Example **synthetic** local `--official-baseline` YAML structure (synthetic sample IDs for format illustration only — **not** real official CIS benchmark data; keep any authorized CIS baseline files local and out of Git):

```yaml
source: "Synthetic example only (replace locally with authorized CIS source)"
benchmark_id: "cis-ubuntu-24.04-lts"
benchmark_version: "2.0.0"
complete_benchmark_coverage: true
official_total_recommendations: 3
official_cis_ids:
  - "1.1.1.1"
  - "1.1.1.2"
  - "9.9.9.9"
```

---

### 4.8 `statistics`

Compute statistical breakdowns across the catalog or filtered rules (by section, assessment type, verification status, implementation status, and severity).

```bash
cis-catalog statistics [OPTIONS]
```

**Options**:
- All [Shared Rule Filtering Flags](#3-shared-rule-filtering-flags).
- `--format [table|json|yaml|csv|markdown]` — Output format (default: `table`).
- `--catalog-root DIRECTORY`, `--schemas-dir DIRECTORY`, `-h, --help`

**Examples**:

```bash
cis-catalog statistics
cis-catalog statistics --profile level1-server --format json
```

---

### 4.9 `compare-versions`

Compare two benchmark versions (either registered in the catalog or from arbitrary directories) or summarize a YAML version-mapping file.

```bash
cis-catalog compare-versions [OPTIONS]
```

**Mode Selection** (provide one of the three modes):
1. `--mapping-file PATH` — Summarize a YAML version-mapping file (e.g., `benchmarks/ubuntu/24.04/2.0.0/mappings/v1.0.0_to_v2.0.0.yaml`).
2. `--old-path PATH` and `--new-path PATH` — Compare two benchmark directories directly on disk (must provide both).
3. `--old-version TEXT` and `--new-version TEXT` — Compare two benchmark versions registered under `--catalog-root` (optionally scoped with `--os` and `--os-version`).

**Options**:
- `--old-version TEXT` — Old benchmark version in catalog.
- `--new-version TEXT` — New benchmark version in catalog.
- `--old-path PATH` — Path to old benchmark directory.
- `--new-path PATH` — Path to new benchmark directory.
- `--mapping-file PATH` — Path to a YAML version-mapping file.
- `--os TEXT` — OS distribution when comparing catalog versions.
- `--os-version TEXT` — OS version when comparing catalog versions.
- `--format [table|json|yaml|markdown]` — Output format (default: `table`).
- `--catalog-root DIRECTORY`, `--schemas-dir DIRECTORY`, `-h, --help`

**Examples**:

```bash
cis-catalog compare-versions --mapping-file benchmarks/ubuntu/24.04/2.0.0/mappings/v1.0.0_to_v2.0.0.yaml
cis-catalog compare-versions --old-path /path/to/v1 --new-path /path/to/v2 --format markdown
cis-catalog compare-versions --old-version 1.0.0 --new-version 2.0.0 --os ubuntu --os-version 24.04
```

---

### 4.10 `export`

Export filtered catalog rules to JSON, YAML, CSV, or Markdown, either to `stdout` or securely to a file.

```bash
cis-catalog export [OPTIONS]
```

**Options**:
- All [Shared Rule Filtering Flags](#3-shared-rule-filtering-flags).
- `--search TEXT` — Optional search keyword filter (same fields as `search`).
- `--format [json|yaml|csv|markdown]` — Export format (default: `json`). *Note: `table` is not supported on `export`.*
- `-o, --output PATH` — Optional output file path (writes to `stdout` if omitted). Relative paths are confined to the current working directory via `resolve_safe_path`; `..` traversal and symlink escapes are rejected with exit code `1`.
- `--catalog-root DIRECTORY`, `--schemas-dir DIRECTORY`, `-h, --help`

**Export Format Details**:
- `json`: Pretty-printed JSON array of serialized `Rule` objects.
- `yaml`: YAML sequence of serialized `Rule` objects (`sort_keys=False`, `allow_unicode=True`).
- `csv`: Fixed 25-column CSV (`rule_uid`, `cis_id`, `title`, `benchmark_id`, `benchmark_version`, `os_distribution`, `os_version`, `section_id`, `subsection_id`, `category`, `profiles`, `severity`, `assessment_type`, `verification_status`, `implementation_status`, `audit_method`, `collector_type`, `evaluation_operator`, `remediation_type`, `change_risk`, `test_status`, `tags`, `source_location`, `source_license`, `distributable`), with list cells joined by `"; "`.
- `markdown`: Markdown document with summary count and a 9-column rule table.

**Examples**:

```bash
cis-catalog export --profile level1-workstation --format json -o l1_workstation.json
cis-catalog export --search firewall --format markdown
```

---

## 5. Command & Format Matrix

| Command | `table` | `json` | `yaml` | `csv` | `markdown` | Default |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| `list-benchmarks` | Yes | Yes | Yes | Yes | Yes | `table` |
| `list-profiles` | Yes | Yes | Yes | Yes | Yes | `table` |
| `list-rules` | Yes | Yes | Yes | Yes | Yes | `table` |
| `show-rule` | Yes | Yes | Yes | No | Yes | `table` |
| `search` | Yes | Yes | Yes | Yes | Yes | `table` |
| `validate` | Yes | Yes | No | No | Yes | `table` |
| `coverage` | Yes | Yes | No | No | Yes | `table` |
| `statistics` | Yes | Yes | Yes | Yes | Yes | `table` |
| `compare-versions` | Yes | Yes | Yes | No | Yes | `table` |
| `export` | No | Yes | Yes | Yes | Yes | `json` |
