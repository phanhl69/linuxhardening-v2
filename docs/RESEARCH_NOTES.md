# Phase 1 Research Notes

## 1. Research Summary

Phase 1 (Research and Discovery) verified the existence, release metadata, structural hierarchy, and implementation details of **CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0** using publicly accessible official metadata and pinned open-source reference repositories.

```mermaid
flowchart TD
    CIS["cisecurity.org/benchmark/ubuntu_linux<br/>(Public Page)"] -->|"Confirms v2.0.0<br/>2026-05-28T14:03:11Z"| META["Benchmark Metadata"]
    WB["workbench.cisecurity.org<br/>(Gated PDF & Build Kit)"] -->|"HTTP 404 / Auth Gate<br/>Not Bypassed"| BLOCKER["Recorded Blocker:<br/>official_total_rules = null"]
    AL1["UBUNTU24-CIS<br/>SHA: adabadb62e57..."] -->|"333 tasks & defaults"| XVER["Cross-Verification"]
    AL2["UBUNTU24-CIS-Audit<br/>SHA: 2653bd66423f..."] -->|"334 syver files (333 IDs)"| XVER
    XVER -->|"0 profile/title conflicts<br/>47 NIST tag diffs"| CAT["Extracted v2.0.0 Catalog<br/>(333 Rules: 286 REFERENCE_VERIFIED, 47 SOURCE_CONFLICT)"]
    CAC["ComplianceAsCode v1.0.0<br/>SHA: 80de6f3d1ee9..."] -->|"312 controls"| DIFF["v1.0.0 -> v2.0.0 Mapping<br/>(mappings/v1.0.0_to_v2.0.0.yaml)"]
```

## 2. Official CIS Source Findings

1. **Product Page Inspection (`https://www.cisecurity.org/benchmark/ubuntu_linux`, accessed `2026-12-18`)**:
   - Benchmark Product: `CIS Ubuntu Linux 24.04 LTS Benchmark` (`technologyVersion.value: "24.04"`, `benchmarkVersion.value: "2.0.0"`), distinct from `CIS Ubuntu Linux 24.04 LTS STIG Benchmark (1.0.0)`, Build Kit `v2.0.1`, and historical `v1.0.0`.
   - Metadata Timestamp (`published.value` in embedded page JSON, alongside `discussionTitle.value: "*** PUBLISHED CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 ***"`): `2026-05-28T14:03:11Z`.
   - Public Release Announcement: [CIS Benchmarks June 2026 Update](https://www.cisecurity.org/insights/blog/cis-benchmarks-june-2026-update) (accessed `2026-12-18`, HTTP 200) confirms publication of `CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0` in PDF and notes that CIS SecureSuite Members visit CIS WorkBench for other formats and related resources.
   - Document Asset: `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0.pdf` (`https://workbench.cisecurity.org/cis/api/v1/file/7482/download`)
   - Remediation Kit Asset: `CIS_Ubuntu_Linux_24.04_LTS_Benchmark_v2.0.0_Build_Kit_v2.0.1.tar.gz` (`https://workbench.cisecurity.org/files/7518`)
2. **Access Gate Confirmation (accessed `2026-12-17` / `2026-12-18`)**:
   - An unauthenticated `HEAD` request to `https://workbench.cisecurity.org/cis/api/v1/file/7482/download` returned `HTTP/2 404` (which describes only that unauthenticated request attempt and does not imply the asset is absent for authenticated WorkBench users).
   - Per project operational rules, no login, registration, or download gate was bypassed. Consequently, the official CIS v2.0.0 PDF prose, official section totals, and `official_total_rules` remain unverified directly from CIS (`null`). Note that a full authorized CIS v2.0.0 PDF/XML is sufficient for catalog/ID reconciliation without requiring Build Kit `v2.0.1`.

## 3. Canonical Ubuntu Documentation Findings

- `https://ubuntu.com/security/cis` and `https://documentation.ubuntu.com/security/compliance/usg/cis-benchmarks/` confirm Canonical's Ubuntu Security Guide (USG) naming convention for the four CIS profiles (`cis_level1_server`, `cis_level2_server`, `cis_level1_workstation`, `cis_level2_workstation`), aligning with our canonical profile IDs (`level1-server`, `level2-server`, `level1-workstation`, `level2-workstation`).

## 4. Reference Implementation Cross-Verification (`UBUNTU24-CIS` & `UBUNTU24-CIS-Audit`)

Automated extraction across both pinned Ansible Lockdown repositories produced exact, reproducible counts:

- **Total Rules**: `333` unique `cis_id`s in `UBUNTU24-CIS` (`tasks/section_1`–`section_7` and `defaults/main/main.yml` `ubtu24cis_rule_*` switches) and `334` audit files in `UBUNTU24-CIS-Audit` covering all `333` unique `cis_id`s (`2.1.6` is split into `cis_2.1.6_apache2.yml` and `cis_2.1.6_nginx.yml`).
- **Rule Toggle Parity**: All 333 `ubtu24cis_rule_*` switches in `UBUNTU24-CIS/defaults/main/main.yml` match `UBUNTU24-CIS-Audit/vars/CIS.yml` with identical default boolean values (`0` missing, `0` extra, `0` boolean mismatches).
- **Assessment Type Breakdown**: `318` `Automated`, `15` `Manual` (`1.1.1.11`, `1.2.1.1`, `1.2.2.1`, `2.1.4`, `3.1.1`, `5.3.3.2.3`, `5.4.1.2`, `6.1.1.1.4`, `6.1.1.1.5`, `6.1.2.4`, `6.1.2.5`, `6.1.2.7`, `6.1.2.10`, `6.2.3.30`, `7.1.13`).
- **Shared Helper Tasks Pitfall**: `UBUNTU24-CIS` contains 12 multi-rule helper tasks (e.g., `3.3.x | PATCH | Ensure network kernel parameters are not overridden` tagged with all 26 `rule_3.3.*` tags and `level1-server`/`level2-server`/`level1-workstation`). Separating dedicated single-rule tasks from shared helper tasks confirmed **zero** profile mismatches and **zero** title mismatches between `UBUNTU24-CIS` and `UBUNTU24-CIS-Audit`.

## 5. Conditional Applicability & Environment-Dependent Rules

Inspection of `UBUNTU24-CIS` `when` guards and `UBUNTU24-CIS-Audit` `syver` `skip` / `discovery` rules identified key applicability gates that the Master Rule Catalog must model declaratively:

- **Container Exclusion (`system_is_container`)**: `118` rules reference container exclusions (kernel modules, mount options, bootloader, sysctl, AppArmor, PAM/shadow in container images).
- **Mount-Point Existence (`syver.yml` discovery)**: `/tmp`, `/home`, `/var`, `/var/tmp`, `/var/log`, and `/var/log/audit` mount-option rules (`1.1.2.1.2`–`1.1.2.7.4`) skip with a reason when the mount does not exist (except `/tmp` `1.1.2.1.1` and `/dev/shm` `1.1.2.2.1` partition existence checks).
- **Alternative Groups (Mutually Exclusive Choices)**:
  - Time synchronization (`2.3.1.1`, `2.3.2.x`, `2.3.3.x`): `systemd-timesyncd` vs. `chrony` (5 rules gated by `ubtu24cis_time_sync_tool`).
  - Logging backend (`6.1.1.1.x` vs. `6.1.2.x`): `journald` vs. `rsyslog` (11 rules gated by `ubtu24cis_syslog_service`).
  - `/tmp` mount mechanism (`1.1.2.1.x`): `tmp.mount` systemd unit vs. `/etc/fstab` (`ubtu24cis_tmp_svc`).
- **Environment / Role Toggles**:
  - `ubtu24cis_ipv6_required`: `9` rules (`3.1.1` + `3.3.2.1`–`3.3.2.8`).
  - `ubtu24cis_is_router`: `9` rules (forwarding/redirect sysctls in `3.3.1.x` and `3.3.2.x`).
  - `ubtu24cis_desktop_required`: `7` rules (`1.7.1`–`1.7.7` GDM/Xwayland).
  - `ubtu24cis_disruption_high`: `11` rules (e.g., PAM `pam-auth-update`, password aging on existing accounts, locking non-shell accounts, dot-file scanning).
- **Package-Conditional Rules**: `1.5.7` (`apport` installed), `7.1.10` (`/etc/security/opasswd` and `opasswd.old` existence).

## 6. v1.0.0 vs. v2.0.0 Comparison (`ComplianceAsCode/content`)

Cross-comparing `ComplianceAsCode/content` (`cac_cis_ubuntu2404_v1.yml`, 312 controls) against v2.0.0 (333 controls) proves why `cis_id` cannot serve as a global primary key:

- Only `143` controls share the exact same `cis_id` and normalized title.
- `111` shared `cis_id`s have modified titles or completely different requirements (e.g., `1.5.1` changed from ASLR to `fs.protected_hardlinks`; `5.1.17` and `5.1.18` swapped `MaxSessions` and `MaxStartups`; `1.1.1.9` shifted from `usb-storage` to `firewire-core`).
- `58` v1.0.0 IDs no longer appear in v2.0.0 (combination of renumbered rules and `31` retired rules including all `nftables` `4.3.x` and `iptables`/`ip6tables` `4.4.x` controls).
- `79` v2.0.0 IDs did not exist in v1.0.0 (`28` newly introduced controls plus splits from `3.3.x`, `1.5.3`, `4.2.7`, and `6.2.3.x`).

## 7. Minor Reference Comment Drift Noted

- `UBUNTU24-CIS/defaults/main/main.yml` retains two stale v1.0.0 section header comments under Section 6 (`# 6.1.2.1 Configure systemd-journal-remote` and `# 6.1.3 Configure rsyslog`), whereas the actual v2.0.0 tasks in `tasks/section_6/main.yml` and `cis_6.1.x.yml` implement `6.1.1.1` (journald), `6.1.2` (rsyslog), and `6.1.3` (logfiles).
