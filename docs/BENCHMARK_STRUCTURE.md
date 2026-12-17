# CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 Structure

## 1. Benchmark Identification

- **Benchmark ID**: `cis-ubuntu-24.04-lts`
- **Title**: CIS Ubuntu Linux 24.04 LTS Benchmark
- **Target Version**: `2.0.0`
- **Official Release Date**: `2026-05-28T14:03:11Z` (confirmed on `cisecurity.org`)
- **OS Target**: Ubuntu Linux `24.04` LTS (`noble`, `os_family: linux`)
- **Discovered Total Rules (Reference Inventory)**: **333** (`318` Automated, `15` Manual; `286` `REFERENCE_VERIFIED`, `47` `SOURCE_CONFLICT`, `0` `OFFICIALLY_VERIFIED`)
- **Official Total Rules**: `null` (pending verification against authorized CIS v2.0.0 PDF)

## 2. Section Hierarchy & Rule Counts

```mermaid
flowchart TD
    B["CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0<br/>333 Reference-Checked Rules<br/>(286 REFERENCE_VERIFIED, 47 SOURCE_CONFLICT)"] --> S1["1. Initial Setup (82)"]
    B --> S2["2. Services (45)"]
    B --> S3["3. Network Configuration (35)"]
    B --> S4["4. Host-Based Firewall (5)"]
    B --> S5["5. Access, Auth & Authz (74)"]
    B --> S6["6. Logging and Auditing (69)"]
    B --> S7["7. System Maintenance (23)"]
```

| Section ID | Section Title | Subsections | Rules (Reference) | Automated | Manual |
|---|---|---|---:|---:|---:|
| `1` | Initial Setup | `1.1` Filesystems (37), `1.2` Package Management (10), `1.3` Mandatory Access Control (4), `1.4` Configure Bootloader (2), `1.5` Configure Additional Process Hardening (12), `1.6` Command Line Warning Banners (10), `1.7` Configure GNOME Display Manager (7) | 82 | 79 | 3 |
| `2` | Services | `2.1` Configure Server Services (23), `2.2` Configure Client Services (6), `2.3` Configure Time Synchronization (6), `2.4` Job Schedulers (10) | 45 | 44 | 1 |
| `3` | Network Configuration | `3.1` Configure Network Devices (3), `3.2` Configure Network Kernel Modules (6), `3.3` Configure Network Kernel Parameters (26) | 35 | 34 | 1 |
| `4` | Host-Based Firewall | `4.1` Configure Uncomplicated Firewall (5) | 5 | 5 | 0 |
| `5` | Access, Authentication and Authorization | `5.1` Configure SSH Server (24), `5.2` Configure Privilege Escalation (7), `5.3` Configure Pluggable Authentication Modules (26), `5.4` User Accounts and Environment (17) | 74 | 72 | 2 |
| `6` | Logging and Auditing | `6.1` Configure System Logging (18), `6.2` Configure System Auditing (48), `6.3` Configure Filesystem Integrity Checking (3) | 69 | 62 | 7 |
| `7` | System Maintenance | `7.1` System File Permissions (13), `7.2` Local User and Group Settings (10) | 23 | 22 | 1 |
| **Total** | **7 Sections** | **24 Subsections** | **333** | **318** | **15** |

## 3. Profile Architecture

Four profiles exist in the benchmark, with Level 2 profiles inheriting Level 1 profiles:

```mermaid
flowchart LR
    L1S["level1-server<br/>(259 rules)"] --> L2S["level2-server<br/>(259 + 74 = 333 effective rules)"]
    L1W["level1-workstation<br/>(249 rules)"] --> L2W["level2-workstation<br/>(249 + 82 = 331 effective rules)"]
```

| Profile ID | Title | Level | Inherits From | Direct Rules | Effective Rules |
|---|---|---:|---|---:|---:|
| `level1-server` | Level 1 - Server | 1 | None | 259 | 259 |
| `level2-server` | Level 2 - Server | 2 | `level1-server` | 74 | 333 |
| `level1-workstation` | Level 1 - Workstation | 1 | None | 249 | 249 |
| `level2-workstation` | Level 2 - Workstation | 2 | `level1-workstation` | 82 | 331 |

### Server vs. Workstation Applicability Differences (17 Rules)

- **Server-only (not applicable to Workstation)**:
  - `2.1.23` Ensure X window server services are not in use (`L2 Server` only; `NA` for Workstation)
  - `3.1.2` Ensure wireless interfaces are not available (`L1 Server` only; `NA` for Workstation)
- **Level 1 Server vs. Level 2 Workstation (12 rules)**:
  - `1.1.1.9`, `1.1.1.10`, `1.2.1.4`, `1.2.1.5`, `1.2.1.7`, `1.2.1.8`, `1.2.1.9`, `1.7.4`, `2.1.1`, `2.1.3`, `2.1.14`, `3.1.3`
- **Level 2 Server vs. Level 1 Workstation (3 rules)**:
  - `3.3.1.1` (`net.ipv4.ip_forward`), `5.1.8` (`sshd DisableForwarding`), `5.1.9` (`sshd GSSAPIAuthentication`)

## 4. Major Structural Changes from v1.0.0 to v2.0.0

Detailed per-rule mappings live in `benchmarks/ubuntu/24.04/2.0.0/mappings/v1.0.0_to_v2.0.0.yaml`:

- **Section 1**: `1.1.1.9` (`firewire-core`) inserted, shifting `usb-storage` and `unused filesystems`; `1.2.1` expanded to 9 rules covering `Signed-By`, weak dependencies, and APT key/source directory permissions; `1.5` expanded to 12 per-parameter process hardening controls; `1.6` expanded to 10 banner/access controls; `1.7` GDM override checks merged and `1.7.7` (`Xwayland`) added.
- **Section 2**: `2.1` renumbered (`2.1.2` MTA local-only, `2.1.4` approved services, `2.1.19` telnet added, `2.1.23` X window); `2.4.1.7` (`/etc/cron.yearly`) inserted.
- **Section 3**: `3.2.1` (`atm`) and `3.2.2` (`can`) inserted; `3.3` split from 11 combined rules into 18 IPv4 (`3.3.1.1`–`3.3.1.18`) and 8 IPv6 (`3.3.2.1`–`3.3.2.8`) per-sysctl rules.
- **Section 4**: Reduced from 29 rules (UFW, nftables, iptables/ip6tables) to 5 UFW-only rules (`4.1.1`–`4.1.5`).
- **Section 5**: `5.1.17` (`MaxStartups`) and `5.1.18` (`MaxSessions`) swapped; `5.1.23`, `5.1.24`, and `5.3.1.4` (`cracklib-runtime`) added.
- **Section 6**: `6.1` re-nested (`6.1.1.1.x` journald, `6.1.2.x` rsyslog including TLS/CA rules `6.1.2.8`–`6.1.2.10`, `6.1.3.1` logfiles; `systemd-journal-remote/upload` retired); `6.2.3` network/user-group audit rules split into individual rules (`6.2.3.5`–`6.2.3.30`); `6.2.4.1`–`6.2.4.4` shifted.
- **Section 7**: `7.1.1`–`7.1.10` titles normalized from `permissions on` to `access to`.
