# Benchmark Coverage Report: cis-ubuntu-24.04-lts v2.0.0

- **Operating System**: `ubuntu 24.04`
- **Generated At**: `2026-12-18T05:29:45Z`
- **Total Official Recommendations**: `null` (unavailable)
- **Official Benchmark Coverage**: N/A

> **Honesty & Licensing Note**: official_total_recommendations is null: official CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 PDF/XML is gated behind CIS WorkBench authentication (CIS-WORKBENCH-AUTH-GATE). Percentage is intentionally omitted.

## Executive Summary Metrics (Section 14)

| Metric | Value | Notes |
|---|---:|---|
| Total Official Recommendations | `null` (unavailable) | Official coverage unavailable: Official Benchmark coverage percentage is unavailable because official_total_recommendations is null (CIS WorkBench PDF requires authentication). |
| Total Catalog Rules | 333 | Unique rules in catalog |
| Officially Verified Rules (`OFFICIALLY_VERIFIED`) | 0 | Requires licensed CIS v2.0.0 PDF/XML |
| Reference Verified Rules (`REFERENCE_VERIFIED`) | 286 | Cross-verified across MIT reference sources |
| Source Conflict Rules (`SOURCE_CONFLICT`) | 47 | Secondary NIST 800-53 R5 tag discrepancies |
| Unverified / Needs Review Rules | 0 | `UNVERIFIED` + `NEEDS_REVIEW` |
| Missing Rules (Manifest vs Catalog) | 0 | Official missing: N/A |
| Duplicate Rules | 0 | Duplicate `rule_uid` or `cis_id` |
| Automated Rules | 318 | Declarative machine-evaluable checks |
| Manual Rules | 15 | Administrator review required |
| Rules With Authored Test Cases | 330 | Non-empty `test_cases` |
| Rules Without Authored Test Cases | 3 | Empty `test_cases` |
| Rules Passing Tests (`test_status == PASSING`) | 0 | Execution pending test runner |
| Rules Awaiting Official Verification | 333 | Missing `OFFICIALLY_VERIFIED` status |
| Rules Blocked by Licensing / Distribution | 0 | 333 rules awaiting official CIS v2.0.0 PDF verification; 0 rules blocked by licensing/distribution restrictions. |

## 7 Coverage Dimensions

### 1. Official Benchmark Coverage
- **Status**: `unavailable`
- **Official Total**: `null` (unavailable)
- **Catalog Rules**: 333
- **Matched Official IDs**: N/A
- **Missing Official IDs**: N/A
- **Extra Catalog IDs**: N/A
- **Coverage Percentage**: N/A
- **Notes**: Official Benchmark coverage percentage is unavailable because official_total_recommendations is null (CIS WorkBench PDF requires authentication).

### 2. Verified Rule Coverage
| Verification Status | Count | % of Catalog |
|---|---:|---:|
| `OFFICIALLY_VERIFIED` | 0 | 0.0% |
| `REFERENCE_VERIFIED` | 286 | 85.89% |
| `SOURCE_CONFLICT` | 47 | 14.11% |
| `UNVERIFIED` + `NEEDS_REVIEW` | 0 | 0.0% |

### 3. Schema Validation Coverage
- **Catalog Valid**: `True`
- **Checked Files**: 339
- **Checked Rules**: 333
- **Valid Rules**: 333 (100.0%)
- **Errors / Warnings**: 0 errors, 0 warnings

### 4. Automated Specification Coverage
- **Total Automated Rules**: 318
- **Complete Declarative Specifications**: 318 (100.0%)
- **Incomplete Specifications**: 0

### 5. Manual Recommendation Coverage
- **Total Manual Rules**: 15
- **With Verification Guidance**: 15 (100.0%)
- **Without Verification Guidance**: 0

### 6. Test Coverage
- **Rules With Authored `test_cases`**: 330 / 333 (99.1%)
- **Rules Passing Tests (`test_status == PASSING`)**: 0 / 333 (0.0%)
- **Test Status Breakdown**: `NOT_TESTED`: 333

### 7. Profile Coverage

| Profile ID | Title | Inheritance Chain | Direct | Effective | Automated | Manual | % of Catalog |
|---|---|---|---:|---:|---:|---:|---:|
| `level1-server` | Level 1 - Server | `level1-server` | 259 | 259 | 247 | 12 | 77.78% |
| `level1-workstation` | Level 1 - Workstation | `level1-workstation` | 249 | 249 | 237 | 12 | 74.77% |
| `level2-server` | Level 2 - Server | `level1-server -> level2-server` | 74 | 333 | 318 | 15 | 100.0% |
| `level2-workstation` | Level 2 - Workstation | `level1-workstation -> level2-workstation` | 82 | 331 | 316 | 15 | 99.4% |

## Section Breakdown

| Section | Title | Rules | Automated | Manual | `REFERENCE_VERIFIED` | `SOURCE_CONFLICT` |
|---|---|---:|---:|---:|---:|---:|
| 1 | Initial Setup | 82 | 79 | 3 | 57 | 25 |
| 2 | Services | 45 | 44 | 1 | 43 | 2 |
| 3 | Network Configuration | 35 | 34 | 1 | 35 | 0 |
| 4 | Host-Based Firewall | 5 | 5 | 0 | 4 | 1 |
| 5 | Access, Authentication and Authorization | 74 | 72 | 2 | 66 | 8 |
| 6 | Logging and Auditing | 69 | 62 | 7 | 58 | 11 |
| 7 | System Maintenance | 23 | 22 | 1 | 23 | 0 |
