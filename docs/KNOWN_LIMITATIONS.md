# Known Limitations and Verification Blockers

## 1. Official CIS Benchmark Access Gate (`CIS-WORKBENCH-AUTH-GATE`)

- **Affected Benchmark**: `cis-ubuntu-24.04-lts` (`v2.0.0`) under [benchmarks/ubuntu/24.04/2.0.0/](file:///home/hlp0609/Documents/do_an/benchmarks/ubuntu/24.04/2.0.0).
- **Blocked Resources**:
  - `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0.pdf` (CIS WorkBench authentication required)
  - `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0_Build_Kit_v2.0.1.tar.gz` (CIS SecureSuite membership required)
- **Current Impact**:
  - `official_total_rules` in [manifest.yaml](file:///home/hlp0609/Documents/do_an/benchmarks/ubuntu/24.04/2.0.0/manifest.yaml) is explicitly `null`.
  - Official CIS coverage percentage cannot be claimed as 100% until an authorized copy of the official v2.0.0 PDF/XML is supplied.
  - Verification status breakdown across the 333 catalog rules:
    - `REFERENCE_VERIFIED`: **286**
    - `SOURCE_CONFLICT`: **47** (secondary NIST 800-53 Rev 5 tag discrepancies between `UBUNTU24-CIS` and `UBUNTU24-CIS-Audit`; see [SOURCE_CONFLICTS.md](file:///home/hlp0609/Documents/do_an/docs/SOURCE_CONFLICTS.md))
    - `OFFICIALLY_VERIFIED`: **0**
    - `UNVERIFIED`: **0**
  - Implementation status breakdown: **333** `VALIDATED`, **0** `APPROVED` (promotion to `APPROVED` awaits official CIS source confirmation and runtime/test-harness verification).

## 2. Severity Ratings (`severity_source: project_derived`)

Official CIS Benchmarks assign profiles (Level 1 / Level 2) rather than standardized CVSS/Low/Medium/High severity labels in the base benchmark metadata. All 333 rules therefore record `severity_source: project_derived` with an explicit `severity_rationale` rather than claiming official CIS severity ratings.

## 3. Declarative Scope (No Live Host Assessment or Remediation)

Per the project's safety and operational boundaries:
- The catalog and `cis-catalog` CLI **do not** inspect live Linux servers, connect to remote hosts, acquire root privileges, or apply remediations.
- `test_cases`, `pass_fixtures`, `fail_fixtures`, and `evidence.schema.json` payloads represent **simulated** observations for offline specification verification (`330` rules include authored `test_cases`, while `3` Manual rules — `1.1.1.11`, `1.2.1.1`, `1.2.2.1` — have empty `test_cases`).
- All `333` rules carry `test_status: NOT_TESTED` because actual host collection and runtime evaluation belong to the downstream Evidence Collector and Rule Evaluation Engine.

## 4. Reference Repository Structural Caveats

- **Shared Multi-Rule Helper Tasks**: In `ansible-lockdown/UBUNTU24-CIS`, 12 helper tasks carry multiple `rule_*` tags simultaneously (e.g., `tasks/section_3/cis_3.3.x.yml`). Profile applicability in this catalog was verified against single-rule tasks and `UBUNTU24-CIS-Audit` metadata to avoid tag-aggregation errors.
- **21 Rules With `NIST800-53R5: NA`**: Documented in [UNVERIFIED_RULES.md](file:///home/hlp0609/Documents/do_an/docs/UNVERIFIED_RULES.md); awaits official CIS Controls / NIST mapping confirmation.

## 5. Single Benchmark Initially Populated

Only `ubuntu/24.04/2.0.0` is currently populated with verified rule definitions. Directories for future distributions (`debian`, `rhel`, `rocky-linux`, `almalinux`, `amazon-linux`, `suse`) and other Ubuntu LTS releases (`20.04`, `22.04`, `26.04`) are intentionally omitted until verified sources are researched.
