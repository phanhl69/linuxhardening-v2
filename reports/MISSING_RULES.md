# Missing Rules & Gap Report: cis-ubuntu-24.04-lts v2.0.0

- **Generated At**: `2026-12-18T05:29:45Z`
- **Official Total Recommendations**: `null` (unavailable)
- **Official Benchmark Coverage**: N/A (official_total_recommendations is null: official CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 PDF/XML is gated behind CIS WorkBench authentication (CIS-WORKBENCH-AUTH-GATE). Percentage is intentionally omitted.)
- **Official ID Diff (Match / Missing / Extra)**: N/A / N/A / N/A
- **Manifest Total Rules**: 333
- **Catalog Total Rules**: 333
- **Missing From Catalog vs Manifest**: 0
- **Extra in Catalog vs Manifest**: 0
- **Duplicate Rules Detected**: 0

## 1. Official Benchmark Coverage & Verification Status

official_total_recommendations is null: official CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 PDF/XML is gated behind CIS WorkBench authentication (CIS-WORKBENCH-AUTH-GATE). Percentage is intentionally omitted.

- Official Benchmark Coverage Percentage: **N/A (official_total_recommendations is null: official CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 PDF/XML is gated behind CIS WorkBench authentication (CIS-WORKBENCH-AUTH-GATE). Percentage is intentionally omitted.)**.
- Official ID Diff (Matched / Missing / Extra): **N/A / N/A / N/A**.
- Rules awaiting official CIS v2.0.0 verification (`verification_status != OFFICIALLY_VERIFIED`): **333**.
- Rules blocked by licensing / non-distributable content restrictions: **0**.

## 2. Manifest vs Catalog Consistency

All **333** rules listed in `manifest.yaml` are present in the catalog (**0** missing).

## 3. Rules Without Authored Test Cases (3)

- `1.1.1.11`
- `1.2.1.1`
- `1.2.2.1`

## 4. Rules With Secondary Source Conflicts (`SOURCE_CONFLICT`: 47)

The following CIS IDs carry `verification_status: SOURCE_CONFLICT` due to secondary NIST 800-53 Rev 5 tag discrepancies between `UBUNTU24-CIS` and `UBUNTU24-CIS-Audit`:

`1.1.2.1.2`, `1.1.2.1.3`, `1.1.2.1.4`, `1.1.2.2.2`, `1.1.2.2.3`, `1.1.2.2.4`, `1.1.2.3.2`, `1.1.2.3.3`, `1.1.2.4.2`, `1.1.2.4.3`, `1.1.2.5.2`, `1.1.2.5.3`, `1.1.2.5.4`, `1.1.2.6.2`, `1.1.2.6.3`, `1.1.2.6.4`, `1.1.2.7.2`, `1.1.2.7.3`, `1.1.2.7.4`, `1.2.1.2`, `1.6.6`, `1.6.7`, `1.6.8`, `1.6.9`, `1.6.10`, `2.1.16`, `2.1.21`, `4.1.1`, `5.1.9`, `5.1.14`, `5.2.1`, `5.2.7`, `5.3.3.4.1`, `5.3.3.4.3`, `5.4.2.7`, `5.4.2.8`, `6.1.1.1.6`, `6.1.1.1.7`, `6.1.2.2`, `6.2.1.2`, `6.2.2.3`, `6.2.2.4`, `6.2.3.3`, `6.2.3.8`, `6.2.3.10`, `6.3.1`, `6.3.2`
