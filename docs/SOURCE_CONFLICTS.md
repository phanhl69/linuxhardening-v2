# Source Conflicts and Discrepancies

## 1. Summary

Cross-verification between `ansible-lockdown/UBUNTU24-CIS` (`adabadb62e57fdeba26ba97f6a6eb32f621ce22e`) and `ansible-lockdown/UBUNTU24-CIS-Audit` (`2653bd66423fac301af4e79824c21a4193977e28`) across all 333 v2.0.0 controls yielded:

| Verification Dimension | Conflicts Found | Status |
|---|---:|---|
| Rule ID presence (`UBUNTU24-CIS` vs `UBUNTU24-CIS-Audit`) | 0 | Aligned (333 IDs; `2.1.6` split across 2 audit files) |
| Rule toggles (`defaults/main/main.yml` vs `vars/CIS.yml`) | 0 | Aligned (333 toggles, identical boolean defaults) |
| Rule titles | 0 | Aligned across all 333 rules |
| Effective profile applicability (`level1/2-server/workstation`) | 0 | Aligned (after separating 12 shared helper tasks) |
| Assessment type (`Automated` vs `Manual`) | 0 | Aligned (318 Automated, 15 Manual) |
| Secondary NIST 800-53 Rev 5 tag mappings | **47** | Documented below; does not affect CIS rule semantics |
| Official CIS v2.0.0 PDF vs Reference Repos | Pending | Blocked on CIS WorkBench auth gate (see `docs/UNVERIFIED_RULES.md`) |

```mermaid
flowchart LR
    C["UBUNTU24-CIS (333 rules)"] --> CMP["Cross-Comparison"]
    A["UBUNTU24-CIS-Audit (334 files / 333 IDs)"] --> CMP
    CMP --> OK["0 Title / Profile / Assessment Conflicts"]
    CMP --> NIST["47 NIST 800-53 R5 Tag Mismatches"]
    CMP --> HELPER["12 Shared Multi-Rule Helper Tasks<br/>(Tag Aggregation Caveat)"]
```

## 2. Structural Caveat: Shared Multi-Rule Helper Tasks in `UBUNTU24-CIS`

In `UBUNTU24-CIS`, 12 helper tasks carry multiple `rule_*` tags simultaneously. Specifically, `3.3.x | PATCH | Ensure network kernel parameters are not overridden` (`tasks/section_3/cis_3.3.x.yml`) is tagged with all 26 `rule_3.3.1.1`–`rule_3.3.2.8` tags plus `level1-server`, `level1-workstation`, and `level2-server`.

- **Impact if parsed naively**: `3.3.1.1` (`net.ipv4.ip_forward`) appears to inherit `level1-server`, whereas its dedicated task and `UBUNTU24-CIS-Audit` (`meta.server: 2, meta.workstation: 1`) confirm it is **Level 2 Server / Level 1 Workstation**.
- **Resolution in Catalog**: Profile applicability is extracted strictly from dedicated single-rule tasks and `UBUNTU24-CIS-Audit` metadata, never from multi-rule helper tasks.

## 3. NIST 800-53 Rev 5 Tag Discrepancies (47 Rules)

The following 47 rules have differing `NIST800-53R5` control tags between `UBUNTU24-CIS` (Ansible task tags) and `UBUNTU24-CIS-Audit` (`meta.NIST800-53R5` in `syver` YAML):

### 3.1 Mount Option Controls (`CM-7` present in Audit, omitted in Remediation) — 19 Rules

For the 19 mount-option rules below, `UBUNTU24-CIS` tags `['AC-3', 'MP-2']`, whereas `UBUNTU24-CIS-Audit` records `['AC-3', 'CM-7', 'MP-2']`:

- `/tmp`: `1.1.2.1.2`, `1.1.2.1.3`, `1.1.2.1.4`
- `/dev/shm`: `1.1.2.2.2`, `1.1.2.2.3`, `1.1.2.2.4`
- `/home`: `1.1.2.3.2`, `1.1.2.3.3`
- `/var`: `1.1.2.4.2`, `1.1.2.4.3`
- `/var/tmp`: `1.1.2.5.2`, `1.1.2.5.3`, `1.1.2.5.4`
- `/var/log`: `1.1.2.6.2`, `1.1.2.6.3`, `1.1.2.6.4`
- `/var/log/audit`: `1.1.2.7.2`, `1.1.2.7.3`, `1.1.2.7.4`

### 3.2 Banner File Access Controls (`AC-3/MP-2` vs `CM-1/CM-3/CM-6`) — 5 Rules

For `1.6.6`, `1.6.7`, `1.6.8`, `1.6.9`, and `1.6.10`, `UBUNTU24-CIS` tags `['AC-3', 'MP-2']`, whereas `UBUNTU24-CIS-Audit` records `['CM-1', 'CM-3', 'CM-6']`.

### 3.3 Remaining Individual NIST 800-53 Rev 5 Discrepancies — 23 Rules

| CIS ID | `UBUNTU24-CIS` Tags | `UBUNTU24-CIS-Audit` `meta.NIST800-53R5` | Notes |
|---|---|---|---|
| `1.2.1.2` | `['SI-2']` | `['CM-7']` | Weak dependencies control |
| `2.1.16` | `['CM-7']` | `['CM-6', 'CM-7']` | `rsync` service disabled |
| `2.1.21` | `['CM-7']` | `['CM-6', 'CM-7']` | Web proxy server disabled |
| `4.1.1` | `['SC-7']` | `['CM-1', 'CM-2', 'CM-6', 'CM-7', 'IA-5']` | UFW installed |
| `5.1.9` | `['CM-1', 'CM-2', 'CM-6', 'CM-7', 'IA-5']` | `['CM-7']` | `sshd GSSAPIAuthentication` disabled |
| `5.1.14` | `['AU-12', 'AU-2', 'SI-5']` | `['AU-12', 'AU-3', 'SI-5']` | `sshd LogLevel` (`AU-2` vs `AU-3`) |
| `5.2.1` | `['AC-6']` | `['CM-1', 'CM-2', 'CM-6', 'CM-7', 'IA-5']` | `sudo` installed |
| `5.2.7` | `['AC-3', 'MP-2']` | `['AC-6']` | Access to `su` command |
| `5.3.3.4.1` | `['NA']` (`NIST800-53R5_NA`) | `['IA-5']` | `pam_unix` `nullok` |
| `5.3.3.4.3` | `['IA-5']` | `'NA'` (`NIST800-53R5: NA`) | `pam_unix` strong password hashing |
| `5.4.2.7` | `['AC-11', 'AC-2', 'AC-3', 'MP-2']` | `['AC-11', 'AC-2(5)', 'AC-3', 'MP-2']` | System accounts non-login |
| `5.4.2.8` | `['AC-11', 'AC-2', 'AC-3', 'MP-2']` | `['AC-11', 'AC-2(5)', 'AC-3', 'MP-2']` | Accounts without valid login shell locked |
| `6.1.1.1.6` | `[]` *(empty on dedicated task; shared `6.1.1.1.5/6/7` directory helper excluded)* | `['AU-12', 'AU-3']` | `journald Storage` |
| `6.1.1.1.7` | `[]` *(empty on dedicated task; shared `6.1.1.1.5/6/7` directory helper excluded)* | `['AU-4']` | `journald Compress` |
| `6.1.2.2` | `['AU-12', 'AU-2', 'AU-7']` | `['AU-12', 'AU-2', 'AU-3']` | `rsyslog` service |
| `6.2.1.2` | `['AU-12', 'AU-2', 'AU-3']` | `['AU-12', 'AU-2', 'SI-5']` | `auditd` service |
| `6.2.2.3` | `['AU-8']` | `['AU-12', 'AU-2', 'AU-8', 'SI-5']` | `max_log_file_action` (audit repo key collision history) |
| `6.2.2.4` | `['AU-12', 'AU-2', 'AU-3', 'SI-5']` | `['AU-12', 'AU-2', 'AU-8', 'SI-5']` | `space_left_action` / `admin_space_left_action` |
| `6.2.3.3` | `['AU-3']` | `'NA'` (`NIST800-53R5: NA`) | `sudo` log file modification events |
| `6.2.3.8` | `['AU-3']` | `['AU-3', 'CM-6']` | `/etc/network` and `/etc/networks` events |
| `6.2.3.10` | `['AU-3']` | `['AU-3', 'AU-3(1)']` | Privileged commands events |
| `6.3.1` | `[]` *(empty on dedicated task)* | `['AU-2']` | `aide` installed |
| `6.3.2` | `['AU-2']` | `'NA'` (`NIST800-53R5: NA`) | Filesystem integrity regularly checked |

### 3.4 Resolution Policy

- Because CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 official CIS Controls / NIST 800-53 R5 mappings require inspection of the official CIS v2.0.0 PDF or CIS WorkBench export, the catalog marks these 47 rules as `verification_status: SOURCE_CONFLICT` and documents both reference positions in `references[].notes`, preventing promotion to `implementation_status: APPROVED` until reconciled against the official CIS v2.0.0 source.
