# Unverified Rules and Verification Blockers

## 1. Current Verification Status

| Metric | Count | Status |
|---|---:|---|
| Total Rules Discovered in Reference Sources (`UBUNTU24-CIS` + `UBUNTU24-CIS-Audit`) | 333 | `286` `REFERENCE_VERIFIED`, `47` `SOURCE_CONFLICT` |
| Rules Verified Against Official CIS v2.0.0 PDF / XML | 0 | **Blocked** (`OFFICIALLY_VERIFIED` = 0) |
| Rules With Official Benchmark Total Confirmed | — | `official_total_rules: null` |

```mermaid
flowchart TD
    B["Blocker: CIS-WORKBENCH-AUTH-GATE<br/>Official v2.0.0 PDF & Build Kit require login"] --> S["333 Catalog Rules:<br/>286 REFERENCE_VERIFIED + 47 SOURCE_CONFLICT"]
    S --> G1["Cannot promote to OFFICIALLY_VERIFIED"]
    S --> G2["Cannot set official_total_rules to 333"]
    S --> G3["Approval gates enforcing OFFICIALLY_VERIFIED remain blocked"]
    USER["User supplies licensed CIS v2.0.0 PDF/XML"] --> RES["Re-verify 333 rules & promote to OFFICIALLY_VERIFIED"]
```

## 2. Active Access Blockers

### `CIS-WORKBENCH-AUTH-GATE`

- **Blocked Resource**:
  - `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0.pdf` (`https://workbench.cisecurity.org/cis/api/v1/file/7482/download`)
  - `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0_Build_Kit_v2.0.1.tar.gz` (`https://workbench.cisecurity.org/files/7518`)
- **Reason**: CIS WorkBench requires user registration/authentication (and CIS SecureSuite membership for Build Kits). An unauthenticated `HEAD` request to the PDF download endpoint returned `HTTP/2 404`.
- **Policy Compliance**: Per operational safety boundaries, authentication walls were not bypassed.
- **Impact**:
  1. `official_total_rules` in `benchmarks/ubuntu/24.04/2.0.0/manifest.yaml` is explicitly `null`.
  2. 286 rules are marked `REFERENCE_VERIFIED` and 47 rules are marked `SOURCE_CONFLICT` (cross-verified between two independent MIT-licensed v2.0.0 reference implementations: `UBUNTU24-CIS` and `UBUNTU24-CIS-Audit`, with secondary NIST 800-53 Rev 5 tag discrepancies documented in `docs/SOURCE_CONFLICTS.md`), rather than `OFFICIALLY_VERIFIED`.
  3. Coverage reports must not claim 100% *official* CIS coverage until an authorized official CIS v2.0.0 document is supplied and cross-checked.

## 3. Rules Requiring Special Review During Official Cross-Check

While all 333 rules are cross-verified across both pinned MIT reference implementations for CIS ID, title, profile applicability, and assessment type (`286` `REFERENCE_VERIFIED`, `47` `SOURCE_CONFLICT`; `0` `OFFICIALLY_VERIFIED`), the following subsets warrant priority inspection once an official CIS v2.0.0 PDF/XML is supplied:

1. **15 Manual Recommendations** (require human/evidence-based review steps and exact official CIS audit wording confirmation):
   - `1.1.1.11`, `1.2.1.1`, `1.2.2.1`, `2.1.4`, `3.1.1`, `5.3.3.2.3`, `5.4.1.2`, `6.1.1.1.4`, `6.1.1.1.5`, `6.1.2.4`, `6.1.2.5`, `6.1.2.7`, `6.1.2.10`, `6.2.3.30`, `7.1.13`.
2. **47 Rules With NIST 800-53 Rev 5 Tag Discrepancies** between `UBUNTU24-CIS` and `UBUNTU24-CIS-Audit` (listed in `docs/SOURCE_CONFLICTS.md`).
3. **17 Rules With Profile Differences Between Server and Workstation** (to confirm exact Level 1/Level 2/NA applicability in the official CIS v2.0.0 table).
4. **21 Rules Marked `NIST800-53R5: NA`** in both reference repositories (`1.5.7`, `1.7.3`, `5.3.1.1`–`5.3.1.4`, `5.3.2.2`–`5.3.2.4`, `5.3.3.1.1`–`5.3.3.1.3`, `5.3.3.4.2`, `5.4.1.2`, `5.4.1.3`, `5.4.1.5`, `5.4.1.6`, `5.4.2.4`, `5.4.3.2`, `6.3.3`, `7.2.9`).
5. **101 Rules With `v1.0.0 -> v2.0.0` Renumbering, Splits, or Replacements** (documented in `benchmarks/ubuntu/24.04/2.0.0/mappings/v1.0.0_to_v2.0.0.yaml`).

## 4. Resolution Path

To promote rules from `REFERENCE_VERIFIED` / `SOURCE_CONFLICT` to `OFFICIALLY_VERIFIED`:

1. Provide a lawfully obtained `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0.pdf` (or CIS-CAT XCCDF/XML) locally outside the public repository.
2. Run a deterministic cross-check verifying:
   - Total official recommendations (`official_total_rules`).
   - Exact section/subsection hierarchy and titles.
   - Exact profile applicability (`Level 1/2 Server` and `Level 1/2 Workstation`).
   - Exact `Automated` vs. `Manual` classification and threshold values.
3. Update `manifest.yaml`, `metadata.yaml`, and rule `verification_status` fields from `REFERENCE_VERIFIED` / `SOURCE_CONFLICT` to `OFFICIALLY_VERIFIED` (recording `last_verified_at` and non-redistributable source metadata only).
