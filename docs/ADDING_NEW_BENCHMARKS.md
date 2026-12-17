# Adding New Benchmarks

## 1. Multi-Distribution Directory Convention

The catalog isolates each `(os_distribution, os_version, benchmark_version)` release under `benchmarks/`:

```text
benchmarks/<os_distribution>/<os_version>/<benchmark_version>/
├── metadata.yaml
├── manifest.yaml
├── profiles/
│   └── <profile_id>.yaml
├── rules/
│   └── section_<N>/
│       └── <cis_id>_<slug>.yaml
└── mappings/                  # Optional cross-version mappings (e.g. v1.0.0_to_v2.0.0.yaml)
```

Supported `os_distribution` values in [rule.schema.json](file:///home/hlp0609/Documents/do_an/schemas/rule.schema.json) and [benchmark.schema.json](file:///home/hlp0609/Documents/do_an/schemas/benchmark.schema.json):
`ubuntu`, `debian`, `rhel`, `rocky-linux`, `almalinux`, `amazon-linux`, `suse`.

> **Zero-Placeholder Policy**: Never create empty or fabricated benchmark directories for unresearched OS versions. Only onboard a benchmark when verified primary or pinned reference sources exist.

## 2. Step-by-Step Onboarding Process

1. **Source Research & Licensing Review**:
   - Confirm exact benchmark ID, version (`X.Y.Z`), release date, official URL, and available profiles.
   - Pin reference repositories by commit SHA or release tag and verify license compatibility.
   - Record any official document access gates (`CIS-WORKBENCH-AUTH-GATE`) transparently—leave `official_total_rules: null` if the official document is inaccessible.
2. **Create `metadata.yaml`**:
   - Conform to the `benchmark_metadata` branch of [benchmark.schema.json](file:///home/hlp0609/Documents/do_an/schemas/benchmark.schema.json).
   - Declare `benchmark_id`, `benchmark_version`, `os_family`, `os_distribution`, `os_version`, `profiles`, `sections` (with `subsections`), and `source_verification`.
3. **Create `profiles/*.yaml`**:
   - Conform to [profile.schema.json](file:///home/hlp0609/Documents/do_an/schemas/profile.schema.json).
   - Define inheritance (`inherits_from`, e.g., `level2-server` inheriting `level1-server`) and explicit inclusions/exclusions if needed.
4. **Author Rule Files Under `rules/section_<N>/`**:
   - Follow [ADDING_NEW_RULES.md](file:///home/hlp0609/Documents/do_an/docs/ADDING_NEW_RULES.md).
   - Ensure every `rule_uid` embeds the new OS, OS version, and benchmark version so no UID collides with existing benchmarks.
5. **Generate `manifest.yaml`**:
   - Conform to the `benchmark_manifest` branch of [benchmark.schema.json](file:///home/hlp0609/Documents/do_an/schemas/benchmark.schema.json).
   - Inventory all rule files with exact relative `file_path` and `sha256` checksums.
6. **Optional Version Migration Mapping (`mappings/`)**:
   - When onboarding a newer version of an existing OS benchmark (e.g., Ubuntu 24.04 `v2.1.0`), document renumbered/split/replaced rules via `supersedes`/`superseded_by` and a mapping file so `VersionManager` (`cis-catalog compare-versions`) tracks continuity accurately.
7. **Verify**:
   - Validate the entire catalog (`cis-catalog validate`) so `CatalogValidator` checks schema compliance, cross-benchmark `rule_uid` uniqueness, profile resolution, and manifest parity.
   - Add dedicated catalog tests under `tests/catalog/` and run `.venv/bin/python -m pytest`.
