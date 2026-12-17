# System Architecture

## 1. Architectural Overview

The CIS Benchmark Master Rule Catalog is designed as a **layered, data-driven, framework-independent pipeline**. Human-authored YAML files represent benchmark metadata, manifests, profiles, and individual security rules. JSON Schema (Draft 2020-12) enforces structural and conditional contracts, while the Python `cis_catalog` package performs loading, cross-file semantic validation, profile resolution, version diffing, coverage measurement, and safe export.

## 2. End-to-End Catalog Processing Pipeline

```mermaid
flowchart TD
    A[Official CIS Benchmark Sources] --> B[Source Verification & Licensing Check]
    C[Reference Implementations - Ansible Lockdown / CAC / USG] --> B
    B --> D[Benchmark Registry - metadata.yaml & manifest.yaml]
    D --> E[Rule Normalization - Declarative YAML]
    E --> F[Master Rule Catalog - benchmarks/distro/os_ver/bench_ver/rules]
    G[JSON Schema Draft 2020-12 - schemas/*.schema.json] --> H[Catalog Validator - Structural + Semantic]
    F --> H
    H --> I[Profile Resolver]
    H --> J[Coverage Analyzer]
    H --> K[Simulated Test Framework]
    I --> L[Validated Rule Package - JSON / YAML / CSV / MD]
    J --> M[Coverage Reports - reports/*]
    K --> N[Validation & Test Reports]
    L --> O[Future Assessment Engine & Compliance Platform]
```

## 3. Repository & Component Architecture

```mermaid
flowchart LR
    subgraph DataLayer["Catalog Data Layer (YAML)"]
        B["benchmarks/<distro>/<os_ver>/<bench_ver>/"]
        B1["metadata.yaml & manifest.yaml"]
        B2["profiles/*.yaml"]
        B3["rules/section_1..7/*.yaml"]
        B4["mappings/"]
        B --> B1
        B --> B2
        B --> B3
        B --> B4
    end

    subgraph SchemaLayer["Contract Layer (JSON Schema 2020-12)"]
        S1["schemas/rule.schema.json"]
        S2["schemas/benchmark.schema.json"]
        S3["schemas/profile.schema.json"]
        S4["schemas/evidence.schema.json"]
    end

    subgraph EngineLayer["Python Core (src/cis_catalog/)"]
        M["models/"]
        LD["loaders/"]
        V["validators/"]
        RG["registry/"]
        IM["importers/"]
        EX["exporters/"]
        RP["reporting/"]
        CL["cli/"]
        LD --> M
        V --> M
        RG --> LD
        EX --> RG
        RP --> V
        CL --> RG
        CL --> V
        CL --> EX
        CL --> RP
    end

    DataLayer --> LD
    SchemaLayer --> V
```

## 4. Architectural Principles

### 4.1. Separation of Concerns
- **Data vs. Logic**: Security controls are stored purely as declarative YAML data, completely decoupled from Python loader/validator code and future assessment engines.
- **One Rule Per File**: Each recommendation lives in its own YAML file under `rules/section_<N>/`, simplifying Git diffs, peer review, and targeted validation.
- **Structural vs. Semantic Validation**: JSON Schema validates field types, formats, enums, and single-document conditionals; Python semantic validators enforce cross-rule invariants (UID uniqueness, dependency DAGs, profile resolution, manifest consistency).

### 4.2. Security-by-Design
- **Safe Parsing**: YAML loading uses `yaml.safe_load` exclusively; no arbitrary object instantiation or `eval()` is permitted.
- **Declarative Audit Model**: Rules describe *what* evidence is required and *how* to compare values using a fixed `evaluation_operator` vocabulary—never arbitrary shell commands executed by the catalog.
- **Path Safety**: Importers and exporters canonicalize and constrain output paths to prevent path traversal.
- **Offline Determinism**: Unit, schema, and integration tests run entirely offline using simulated evidence payloads (`schemas/evidence.schema.json`).

### 4.3. Multi-Distribution & Multi-Version Extensibility
The directory hierarchy `benchmarks/<os_distribution>/<os_version>/<benchmark_version>/` isolates each OS release and benchmark version cleanly. Global uniqueness across benchmarks is guaranteed by `rule_uid` rather than `cis_id`.

```mermaid
flowchart TD
    Root["benchmarks/"] --> U["ubuntu/"]
    Root --> D["debian/"]
    Root --> R["rhel/"]
    Root --> O["rocky-linux / almalinux / amazon-linux / suse"]
    U --> U24["24.04/"]
    U --> U22["22.04/ (future)"]
    U24 --> V2["2.0.0/"]
    V2 --> Meta["metadata.yaml"]
    V2 --> Man["manifest.yaml"]
    V2 --> Prof["profiles/*.yaml"]
    V2 --> Rules["rules/section_1..7/*.yaml"]
```

## 5. Evaluation Data Flow (Simulated & Future Runtime)

```mermaid
sequenceDiagram
    participant Engine as Evaluation Engine
    participant Rule as Catalog Rule (YAML)
    participant Ev as Evidence Payload (evidence.schema.json)

    Engine->>Rule: Load applicability & not_applicable_conditions
    Engine->>Ev: Inspect target_context & observations
    alt Collection error present
        Engine->>Rule: Check error_handling policy
        Engine-->>Engine: Return ERROR or UNKNOWN (never PASS)
    else Not applicable condition matches
        Engine-->>Engine: Return NOT_APPLICABLE
    else Manual or Hybrid without full automation
        Engine-->>Engine: Return MANUAL_REVIEW
    else Automated evaluation
        Engine->>Rule: Evaluate evaluation_conditions using evaluation_operator
        alt All pass_when satisfied
            Engine-->>Engine: Return PASS
        else Condition violated
            Engine-->>Engine: Return FAIL
        end
    end
```
