# Kiến Trúc Hệ Thống (`cis_catalog`)

## 1. Tổng quan kiến trúc phân lớp

Hệ thống **CIS Benchmark Master Rule Catalog** được thiết kế theo kiến trúc **dựa trên dữ liệu (data-driven), độc lập nền tảng (framework-independent)** và tách biệt hoàn toàn giữa **lớp dữ liệu YAML**, **lớp hợp đồng JSON Schema**, và **lớp xử lý Python (`src/cis_catalog/`)**.

```mermaid
flowchart LR
    subgraph Data["Lớp dữ liệu Catalog (benchmarks/)"]
        META["metadata.yaml & manifest.yaml"]
        PROF["profiles/*.yaml"]
        RULES["rules/section_1..7/*.yaml (333 files)"]
        MAP["mappings/v1.0.0_to_v2.0.0.yaml"]
    end

    subgraph Contracts["Lớp JSON Schema Draft 2020-12 (schemas/)"]
        SR["rule.schema.json"]
        SB["benchmark.schema.json"]
        SP["profile.schema.json"]
        SE["evidence.schema.json"]
    end

    subgraph Core["Lớp xử lý Python (src/cis_catalog/)"]
        MOD["models/ (Pydantic v2 + Enums)"]
        LOAD["loaders/ (StrictSafeLoader + resolve_safe_path)"]
        VAL["validators/ (SchemaValidator + CatalogValidator)"]
        REG["registry/ (BenchmarkRegistry + ProfileResolver + VersionManager)"]
        IMP["importers/ & exporters/"]
        REP["reporting/"]
        CLI["cli/ (lệnh cis-catalog)"]
    end

    Data --> LOAD
    LOAD --> MOD
    Contracts --> VAL
    MOD --> VAL
    LOAD --> REG
    REG --> IMP
    REG --> EX["exporters/"]
    VAL --> REP
    REG --> CLI
    VAL --> CLI
    REP --> CLI
```

## 2. Luồng nạp, kiểm định và giải quyết Profile

```mermaid
flowchart TD
    Y["Tệp YAML trên đĩa"] --> S1["StrictSafeLoader<br/>Chặn !!python tag, trùng khóa, YAML bomb"]
    S1 --> P1["resolve_safe_path<br/>Chặn .. traversal, null byte, symlink thoát root"]
    P1 --> M1["CatalogLoader<br/>Nạp metadata, manifest, profiles, rules"]
    M1 --> T1["Tầng 1: SchemaValidator<br/>Kiểm tra kiểu, regex, enum, điều kiện JSON Schema"]
    T1 --> T2["Tầng 2: CatalogValidator (15 quy tắc ngữ nghĩa)<br/>Trùng rule_uid/cis_id, DAG phụ thuộc, profile, bản quyền"]
    T2 --> IDX["BenchmarkRegistry<br/>Lập chỉ mục đa OS & đa phiên bản"]
    IDX --> PR["ProfileResolver<br/>Kế thừa Level 1 -> Level 2 & kiểm tra xung đột"]
    IDX --> VM["VersionManager<br/>So sánh phiên bản qua supersedes & diff"]
```

## 3. Cấu trúc khóa chính và Đa phiên bản

Mỗi rule được định danh toàn cục bằng `rule_uid` thay vì `cis_id` (vì `cis_id` có thể thay đổi hoặc trùng giữa các OS/phiên bản):

```text
cis.<os_distribution>.<os_version>.v<major>_<minor>_<patch>.<cis_id_underscored>
Ví dụ: cis.ubuntu.24.04.v2_0_0.1_1_1_1
```

Thư mục dữ liệu được cô lập theo bộ ba `(os_distribution, os_version, benchmark_version)`:

```mermaid
flowchart TD
    Root["benchmarks/"] --> U["ubuntu/"]
    Root --> Fut["debian / rhel / rocky-linux / almalinux / amazon-linux / suse (tương lai)"]
    U --> U24["24.04/"]
    U24 --> V2["2.0.0/ (333 rules)"]
    V2 --> M["metadata.yaml & manifest.yaml (SHA-256)"]
    V2 --> P["profiles/ (4 profiles)"]
    V2 --> R["rules/section_1 .. section_7"]
    V2 --> MP["mappings/v1.0.0_to_v2.0.0.yaml"]
```

## 4. Ranh giới bảo mật trong thiết kế

- **YAML an toàn tuyệt đối**: `StrictSafeLoader` kế thừa `yaml.SafeLoader`, từ chối mọi custom/Python YAML tag (`UnsafeYAMLTagError`), từ chối trùng khóa (`DuplicateYAMLKeyError`) và giới hạn kích thước/độ sâu/số node (`YAMLResourceLimitError`).
- **Chống Path Traversal**: `resolve_safe_path` chuẩn hóa đường dẫn và kiểm tra `is_relative_to(base_resolved)` sau khi giải quyết symlink.
- **Đặc tả kiểm tra dạng khai báo (Declarative)**: Rule chỉ mô tả `required_evidence`, `expected_state`, `evaluation_operator` và `evaluation_logic`; không lưu hay thực thi lệnh shell tùy ý.
- **Fail-closed khi lỗi thu thập**: `error_handling` không bao giờ mặc định lỗi thu thập hoặc thiếu bằng chứng thành `PASS` (phải trả về `ERROR` hoặc `UNKNOWN`).
