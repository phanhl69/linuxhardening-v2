# Hướng Dẫn Dành Cho Nhà Phát Triển (`cis_catalog`)

## 1. Thiết lập môi trường phát triển

Dự án yêu cầu **Python >= 3.11** (môi trường ảo `.venv` đặt tại thư mục gốc dự án).

```bash
# Kích hoạt virtualenv hoặc gọi trực tiếp .venv/bin/python
source .venv/bin/activate

# Cài đặt package ở chế độ editable cùng các công cụ kiểm thử
pip install -e ".[dev]"
```

Các thư viện cốt lõi khai báo trong [pyproject.toml](file:///home/hlp0609/Documents/do_an/pyproject.toml): `pydantic>=2.5`, `PyYAML>=6.0.1`, `jsonschema>=4.20`, `click>=8.1`, `rich>=13.7`, `packaging>=23.0`.

## 2. Cấu trúc thư mục làm việc chính

- `schemas/`: 4 JSON Schema Draft 2020-12 (`rule.schema.json`, `benchmark.schema.json`, `profile.schema.json`, `evidence.schema.json`).
- `benchmarks/ubuntu/24.04/2.0.0/`: Catalog CIS Ubuntu 24.04 LTS v2.0.0 gồm `metadata.yaml`, `manifest.yaml`, `profiles/*.yaml`, `rules/section_1..7/*.yaml` và `mappings/v1.0.0_to_v2.0.0.yaml`.
- `src/cis_catalog/`: Mã nguồn Python (`models`, `loaders`, `validators`, `registry`, `importers`, `exporters`, `reporting`, `cli`).
- `tests/`: Bộ kiểm thử `unit/`, `schema/`, `catalog/`, `integration/`, `regression/`.
- `docs/`: Tài liệu kỹ thuật tiếng Anh và thư mục `docs/vi/` bằng tiếng Việt.

## 3. Sử dụng CLI `cis-catalog`

Entry point `cis-catalog` được cấu hình qua `cis_catalog.cli:main`:

```bash
cis-catalog --help
cis-catalog list-benchmarks
cis-catalog list-profiles --os ubuntu --os-version 24.04 --benchmark-version 2.0.0
cis-catalog list-rules --profile level1-server --severity High
cis-catalog show-rule cis.ubuntu.24.04.v2_0_0.1_1_1_1
cis-catalog search "cramfs"
cis-catalog validate
cis-catalog coverage
cis-catalog statistics
cis-catalog compare-versions --mapping-file benchmarks/ubuntu/24.04/2.0.0/mappings/v1.0.0_to_v2.0.0.yaml
cis-catalog export --profile level1-server --format json -o export.json
```

## 4. Chạy kiểm thử và kiểm tra chất lượng mã nguồn

```bash
# Chạy toàn bộ test suite
.venv/bin/python -m pytest

# Chạy từng nhóm test quan trọng
.venv/bin/python -m pytest tests/catalog/test_ubuntu_24_04_catalog.py -v
.venv/bin/python -m pytest tests/integration/test_end_to_end.py -v
.venv/bin/python -m pytest tests/regression/test_catalog_invariants.py -v
.venv/bin/python -m pytest tests/unit/test_security.py -v

# Lọc theo marker đã đăng ký trong pyproject.toml
.venv/bin/python -m pytest -m security
.venv/bin/python -m pytest -m regression
```

> Lưu ý: [pyproject.toml](file:///home/hlp0609/Documents/do_an/pyproject.toml) bật `--strict-markers`; chỉ sử dụng 4 marker đã khai báo là `unit`, `schema`, `security`, `regression`.

## 5. Quy trình thêm Rule hoặc Benchmark mới

1. Đọc kỹ [ADDING_NEW_RULES.md](file:///home/hlp0609/Documents/do_an/docs/ADDING_NEW_RULES.md) và [ADDING_NEW_BENCHMARKS.md](file:///home/hlp0609/Documents/do_an/docs/ADDING_NEW_BENCHMARKS.md).
2. Chỉ sử dụng nguồn đã xác minh hoặc nguồn tham chiếu MIT/BSD được ghim theo `commit_sha` / release tag. Tuyệt đối không sao chép văn bản bản quyền CIS hoặc tự suy đoán giá trị cấu hình.
3. Nếu nguồn chính thức bị chặn bởi xác thực (`CIS-WORKBENCH-AUTH-GATE`), giữ `official_total_rules: null` và gán `verification_status: REFERENCE_VERIFIED` (hoặc `SOURCE_CONFLICT` nếu có sai lệch giữa các nguồn tham chiếu).
4. Cập nhật `manifest.yaml` (kèm checksum SHA-256), chạy `cis-catalog validate` và `.venv/bin/python -m pytest` trước khi commit.
