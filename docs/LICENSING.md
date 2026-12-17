# Licensing and Copyright Policy

## 1. Overview

The **CIS Benchmark Master Rule Catalog** separates publicly distributable project-authored specifications and open-source-derived metadata from proprietary Center for Internet Security (CIS) benchmark prose. This policy governs what may be stored in and distributed from this repository.

## 2. Upstream License Inventory

| Asset / Source | License / Terms | Permitted Use | Restricted / Prohibited Use |
|---|---|---|---|
| This Repository (`cis-benchmark-master-catalog`) | MIT (see `LICENSE`) | Distribution of catalog schemas, Python tooling, normalized declarative specifications, test fixtures, and documentation. | Must not embed proprietary third-party benchmark prose. |
| Official CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 PDF & Build Kit | CIS Benchmark Terms of Use / CIS Copyright | Referencing official CIS Benchmark title, version, release date, CIS IDs, section hierarchy, and profile identifiers as factual interoperability metadata. | Reproducing verbatim CIS benchmark descriptions, rationales, audit prose, remediation prose, or full benchmark PDFs without CIS permission/membership. |
| `ansible-lockdown/UBUNTU24-CIS` | MIT License (Copyright 2026 MindPoint Group / Ansible Lockdown) | Inspecting control IDs, titles, profile tags, gating conditions, and implementation behavior; paraphrasing technical intent into independent declarative YAML specifications with attribution. | Must preserve MIT attribution in source references; avoid claiming MindPoint Group / Ansible Lockdown endorsement. |
| `ansible-lockdown/UBUNTU24-CIS-Audit` | MIT License (Copyright 2026 MindPoint Group / Ansible Lockdown) | Inspecting declarative `syver` checks, file/sysctl/service/package targets, and profile metadata (`meta.server`, `meta.workstation`) with attribution. | Must preserve MIT attribution in source references. |
| `ComplianceAsCode/content` (`controls/cis_ubuntu2404.yml`) | BSD-3-Clause License (Copyright Red Hat, Inc. and contributors) | Inspecting v1.0.0 control IDs and titles to construct the `v1.0.0` to `v2.0.0` migration mapping (`benchmarks/ubuntu/24.04/2.0.0/mappings/v1.0.0_to_v2.0.0.yaml`). | Must not imply Red Hat endorsement; retain BSD-3-Clause attribution in registry. |

## 3. Content Provenance Classification

Every rule in the catalog records both `content_origin` and `source_license`:

```mermaid
flowchart LR
    A["External Source"] --> B{"Origin Type"}
    B -- "ID, Title, Section, Profile" --> C["official_metadata_only"]
    B -- "Paraphrased Technical Behavior<br/>from MIT/BSD Reference" --> D["paraphrased_from_reference"]
    B -- "Original Declarative Audit Spec,<br/>Evaluation Logic, Fixtures" --> E["project_authored"]
    C --> F["Permitted in Public Catalog"]
    D --> F
    E --> F
```

- **`official_metadata_only`**: Factual identifiers (`cis_id`, `title`, `section_id`, `subsection_id`, `profiles`, `assessment_type`).
- **`paraphrased_from_reference`**: Independently written technical descriptions, rationales, and impact statements derived from MIT/BSD-3-Clause reference implementations and Linux/Ubuntu manuals (`man` pages).
- **`project_authored`**: Declarative `audit_specification`, `evaluation_logic`, `remediation_metadata`, and synthetic `testing_metadata` fixtures written specifically for this platform.

## 4. Safeguards Enforced by the Catalog Validator

The `CatalogValidator` explicitly blocks rules marked with restricted licensing keywords (`cis_proprietary`, `cis_restricted`, `non-distributable`, `no_redistribution`, `all rights reserved`, `proprietary`) from passing validation (`NON_DISTRIBUTABLE_CONTENT`), preventing accidental inclusion of restricted CIS document text in public repositories.
