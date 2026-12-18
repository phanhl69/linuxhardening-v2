# Profile Coverage Report: cis-ubuntu-24.04-lts v2.0.0

- **Operating System**: `ubuntu 24.04`
- **Total Catalog Rules**: 333
- **Generated At**: `2026-12-17T20:31:30Z`

```mermaid
flowchart LR
    L1S["level1-server"] --> L2S["level2-server"]
    L1W["level1-workstation"] --> L2W["level2-workstation"]
```

## Resolved Profile Summary

| Profile ID | Title | Level | Target Env | Inheritance Chain | Direct Rules | Effective Rules | Automated | Manual | % of Catalog |
|---|---|---:|---|---|---:|---:|---:|---:|---:|
| `level1-server` | Level 1 - Server | 1 | server | `level1-server` | 259 | 259 | 247 | 12 | 77.78% |
| `level1-workstation` | Level 1 - Workstation | 1 | workstation | `level1-workstation` | 249 | 249 | 237 | 12 | 74.77% |
| `level2-server` | Level 2 - Server | 2 | server | `level1-server -> level2-server` | 74 | 333 | 318 | 15 | 100.0% |
| `level2-workstation` | Level 2 - Workstation | 2 | workstation | `level1-workstation -> level2-workstation` | 82 | 331 | 316 | 15 | 99.4% |

## Profile Notes & Dependency Warnings

All profiles resolved cleanly with 0 dependency or conflict warnings.
