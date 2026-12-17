# Source Registry

## 1. Purpose

This registry records every authoritative and reference source consulted during Phase 1 (Research and Discovery) for the **CIS Benchmark Master Rule Catalog**, including exact URLs, versions, commit SHAs, verification status, licensing terms, and access constraints.

## 2. Authority Hierarchy

```mermaid
flowchart TD
    P1["Tier 1: Official CIS Benchmark Artifacts<br/>(CIS WorkBench / CISecurity.org)"] --> V["Master Rule Catalog Verification"]
    P2["Tier 1: Distribution Vendor Guidance<br/>(Canonical Ubuntu Security / USG Docs)"] --> V
    S1["Tier 2: Open-Source Reference Implementations<br/>(Ansible Lockdown UBUNTU24-CIS & Audit)"] --> V
    S2["Tier 2: OpenSCAP / ComplianceAsCode<br/>(v1.0.0 Baseline & Cross-Check)"] --> V
    S3["Tier 3: OS & Tooling Manuals<br/>(Ubuntu 24.04 man pages, syver)"] --> V
```

## 3. Primary Sources

| Source ID | Name | URL | Target Version | Access Status | Verification Role |
|---|---|---|---|---|---|
| `SRC-CIS-WEB` | CIS Ubuntu Linux Benchmarks Product Page | https://www.cisecurity.org/benchmark/ubuntu_linux | CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 | Publicly Accessible (Metadata Only; accessed `2026-12-18`, HTTP 200) | Confirms official benchmark title, `benchmarkVersion.value: 2.0.0`, embedded JSON `published.value: 2026-05-28T14:03:11Z` (`discussionTitle.value`), PDF filename `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0.pdf`, and Build Kit `v2.0.1` (distinct from Ubuntu 24.04 STIG `1.0.0` and `v1.0.0`). |
| `SRC-CIS-BLOG` | CIS Benchmarks June 2026 Update | https://www.cisecurity.org/insights/blog/cis-benchmarks-june-2026-update | CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 | Publicly Accessible (accessed `2026-12-18`, HTTP 200) | Public release announcement confirming publication of CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 in PDF and referencing CIS WorkBench for SecureSuite Member formats. |
| `SRC-CIS-TERMS` | CIS Terms of Use for Non-Member CIS Products | https://www.cisecurity.org/terms-of-use-for-non-member-cis-products | CIS Benchmark Products | Publicly Accessible (accessed `2026-12-18`, HTTP 200) | Governs non-member use of CIS Benchmark products separately from CIS SecureSuite Member Build Kits. |
| `SRC-CIS-PDF` | Official CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 PDF | https://workbench.cisecurity.org/cis/api/v1/file/7482/download | v2.0.0 | **Access-Gated** (CIS WorkBench login required; unauthenticated `HEAD` on `2026-12-17` returned `HTTP/2 404` for that unauthenticated attempt) | Authoritative text for official rule count, prose descriptions, official rationales, and scoring. Not directly readable without authorized CIS account. |
| `SRC-CIS-KIT` | CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 Build Kit | https://workbench.cisecurity.org/files/7518 | v2.0.0 (Build Kit v2.0.1) | **Access-Gated** (CIS SecureSuite / WorkBench Pro membership required) | Official CIS remediation kit reference. Not accessed and not required for Phase 1 ID/profile catalog reconciliation when an authorized PDF/XML is supplied. |
| `SRC-UBUNTU-CIS` | Canonical Ubuntu CIS Overview | https://ubuntu.com/security/cis | Ubuntu LTS | Publicly Accessible | Documents Ubuntu Security Guide (USG) and Ubuntu Pro CIS automation context. |
| `SRC-UBUNTU-USG` | Canonical Ubuntu Security Guide CIS Benchmarks Docs | https://documentation.ubuntu.com/security/compliance/usg/cis-benchmarks/ | Ubuntu LTS | Publicly Accessible | Confirms canonical CIS profile naming (`cis_level1_server`, `cis_level2_server`, `cis_level1_workstation`, `cis_level2_workstation`). |

## 4. Secondary and Reference Sources

| Source ID | Repository / Artifact | URL | Pinned Version / Commit SHA | License | Rules / Coverage |
|---|---|---|---|---|---|
| `SRC-AL-CIS` | `ansible-lockdown/UBUNTU24-CIS` | https://github.com/ansible-lockdown/UBUNTU24-CIS | `devel` branch, commit `adabadb62e57fdeba26ba97f6a6eb32f621ce22e` (2026-12-10) | MIT | 333 remediation controls targeting CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 across Sections 1–7 (`defaults/main/main.yml`, `tasks/section_1`–`section_7`). |
| `SRC-AL-AUDIT` | `ansible-lockdown/UBUNTU24-CIS-Audit` | https://github.com/ansible-lockdown/UBUNTU24-CIS-Audit | `devel` branch, commit `2653bd66423fac301af4e79824c21a4193977e28` (2026-12-10) | MIT | 334 `syver` audit files covering all 333 unique CIS v2.0.0 control IDs (`2.1.6` split into `cis_2.1.6_apache2.yml` and `cis_2.1.6_nginx.yml`). |
| `SRC-CAC-V1` | `ComplianceAsCode/content` (`controls/cis_ubuntu2404.yml`) | https://github.com/ComplianceAsCode/content/blob/master/controls/cis_ubuntu2404.yml | `master` HEAD `80de6f3d1ee9eddfa83858d0631e5f0f0d959573`; file last modified `77fe8589571f354924ce292329cc88d83357094f` (2026-12-15) | BSD-3-Clause | 312 controls targeting CIS Ubuntu Linux 24.04 LTS Benchmark **v1.0.0**. Used strictly for historical v1.0.0 -> v2.0.0 version mapping and migration verification, never mixed into v2.0.0 rule definitions. |

## 5. Verification Status Rules Applied

1. **No Version Mixing**: Controls from `SRC-CAC-V1` (v1.0.0) are tracked exclusively in `benchmarks/ubuntu/24.04/2.0.0/mappings/v1.0.0_to_v2.0.0.yaml` and are never merged into v2.0.0 rules.
2. **Access Boundary Compliance**: No authentication walls, logins, or download gates on `workbench.cisecurity.org` were bypassed.
3. **Status Assignment**: Because `SRC-CIS-PDF` is gated, the 333 v2.0.0 catalog entries are classified as `REFERENCE_VERIFIED` (`286` rules) or `SOURCE_CONFLICT` (`47` rules with secondary NIST 800-53 Rev 5 tag discrepancies between `SRC-AL-CIS` and `SRC-AL-AUDIT`), with `0` marked `OFFICIALLY_VERIFIED`.
