# Source Verification Process

## 1. Authority Hierarchy

Every rule in the catalog must be traceable to documented sources. Sources are ranked strictly by authority:

1. **Primary Official Sources (Highest Authority)**:
   - Official CIS Benchmarks (e.g., CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 PDF / CIS WorkBench)
   - Canonical Ubuntu Security & Ubuntu Security Guide (USG) documentation
2. **Secondary / Reference Sources (Implementation Reference Only)**:
   - `ansible-lockdown/UBUNTU24-CIS-Audit` and `ansible-lockdown/UBUNTU24-CIS` (pinned by release tag or commit SHA)
   - `ComplianceAsCode/content` and `OpenSCAP`
   - CIS-CAT documentation and Linux/Ubuntu manual pages (`man`)

> **Never Trust Third-Party Repos Blindly**: Third-party repositories are implementation references only. They must be checked for target benchmark version alignment and pinned by commit SHA or release tag.

## 2. Verification Workflow

```mermaid
flowchart TD
    Start["Identify Candidate CIS Control"] --> CheckOfficial{"Official CIS Source Legally Accessible?"}
    CheckOfficial -- Yes --> VerifyOff["Cross-check CIS ID, Title, Profiles, Assessment Type, Audit & Remediation"]
    VerifyOff --> SetOff["Set verification_status = OFFICIALLY_VERIFIED"]
    CheckOfficial -- No --> LogBlocker["Record Access Blocker in manifest.yaml & UNVERIFIED_RULES"]
    LogBlocker --> CheckRef{"Vetted Reference Sources Available?"}
    CheckRef -- No --> SetUnv["Set verification_status = UNVERIFIED"]
    CheckRef -- Yes --> CompareRefs["Compare Reference Implementations (Pinned SHA/Tag)"]
    CompareRefs --> Agree{"Do References Agree?"}
    Agree -- Yes --> SetRef["Set verification_status = REFERENCE_VERIFIED"]
    Agree -- No --> LogConflict["Log Discrepancy in SOURCE_CONFLICTS"]
    LogConflict --> SetConf["Set verification_status = SOURCE_CONFLICT"]
```

## 3. Content Provenance & Licensing Rules

To comply with CIS copyright and third-party open-source licenses:

- **Never copy verbatim CIS benchmark prose** into a public repository unless explicitly permitted by license.
- Classify every rule's `content_origin`:
  - `official_metadata_only`: Official identifiers, titles, section structure, and profile assignments only, paired with independently written specifications.
  - `paraphrased_from_reference`: Technical behavior independently paraphrased and normalized from vetted open-source reference implementations.
  - `project_authored`: Original declarative audit specs, evaluation logic, and test fixtures authored by this project.
- Record `source_license` accurately (e.g., `CIS Terms of Use`, `MIT`, `Apache-2.0`, `Project-Authored`).
- Record `severity_source` explicitly (`cis_official` vs `project_derived` vs `unrated`)—never misrepresent project-derived severity ratings as official CIS severity.

## 4. Handling Blockers and Source Conflicts

1. **No Speculation**: Never invent non-existent CIS IDs, guess configuration thresholds, or fabricate `PASS`/`FAIL` conditions.
2. **Access Boundaries**: Never bypass login walls, paywalls, rate limits, or authentication controls on external sites. If an official PDF requires CIS membership, log the blocker cleanly and mark affected rules `UNVERIFIED` or `REFERENCE_VERIFIED` as appropriate.
3. **Conflict Resolution**: When secondary references disagree (e.g., conflicting profile membership or threshold), set `verification_status: SOURCE_CONFLICT`, document both positions, and prevent `implementation_status: APPROVED` until resolved.
