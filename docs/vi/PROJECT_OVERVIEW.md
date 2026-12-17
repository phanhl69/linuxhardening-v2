# Tổng Quan Dự Án — CIS Benchmark Master Rule Catalog

## 1. Mục tiêu và Vai trò

**CIS Benchmark Master Rule Catalog** là cơ sở tri thức bảo mật chuẩn hóa (Single Source of Truth — SSOT) phục vụ nền tảng đánh giá cấu hình, kiểm toán tuân thủ và tăng cường bảo mật hệ thống Linux (**Linux Security Compliance & Hardening Platform**).

Thay vì nhúng cứng (hardcode) các kiểm tra bảo mật vào trong mã nguồn script hay công cụ quét, dự án tách biệt hoàn toàn **dữ liệu đặc tả rule khai báo (YAML)** khỏi **bộ nạp, kiểm định, quản lý phiên bản và engine đánh giá (Python `cis_catalog`)**.

Các thành phần hệ thống sau này sẽ tiêu thụ dữ liệu đã chuẩn hóa từ catalog:
- **Evidence Collector**: Thu thập trạng thái hệ thống đích dựa trên `required_evidence` và `privilege_requirements` khai báo trong từng rule.
- **Rule Evaluation Engine**: Đối chiếu dữ liệu quan sát với `expected_state`, `evaluation_operator`, `evaluation_conditions` và `evaluation_logic`.
- **Profile & Policy Engine**: Giải quyết kế thừa profile (`level1-server`, `level2-server`, `level1-workstation`, `level2-workstation`).
- **Reporting & Compliance Scoring**: Tổng hợp kết quả `PASS` / `FAIL` / `NOT_APPLICABLE` / `MANUAL_REVIEW` / `ERROR` / `UNKNOWN`.

## 2. Phạm vi hiện tại: CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0

Catalog ban đầu tập trung hoàn toàn vào **CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0** tại [benchmarks/ubuntu/24.04/2.0.0/](file:///home/hlp0609/Documents/do_an/benchmarks/ubuntu/24.04/2.0.0):

| Chỉ số | Giá trị thực tế | Ghi chú |
|---|---:|---|
| Tổng số rule trong catalog | **333** | Phân bố qua 7 sections (`82, 45, 35, 5, 74, 69, 23`) |
| Automated / Manual | **318** / **15** | 0 rule Hybrid |
| `REFERENCE_VERIFIED` | **286** | Đối chiếu chéo giữa `UBUNTU24-CIS` và `UBUNTU24-CIS-Audit` (MIT) |
| `SOURCE_CONFLICT` | **47** | Khác biệt ở tag phụ `NIST800-53R5` (xem [SOURCE_CONFLICTS.md](file:///home/hlp0609/Documents/do_an/docs/SOURCE_CONFLICTS.md)) |
| `OFFICIALLY_VERIFIED` | **0** | Bị chặn bởi cổng xác thực CIS WorkBench (`CIS-WORKBENCH-AUTH-GATE`) |
| `implementation_status == APPROVED` | **0** | Tất cả 333 rule hiện ở trạng thái `VALIDATED` |
| `official_total_rules` | `null` | Không tự suy đoán hay khai báo 100% khi chưa có PDF/XML chính thức |

### Số lượng rule theo từng Profile (`ProfileResolver`)
- `level1-server`: **259** rule
- `level2-server`: **333** rule (kế thừa `level1-server`)
- `level1-workstation`: **249** rule
- `level2-workstation`: **331** rule (kế thừa `level1-workstation`)

## 3. Nguyên tắc cốt lõi và Ranh giới an toàn

1. **Trung thực về nguồn và bản quyền**: Không sao chép nguyên văn (verbatim) tài liệu bản quyền CIS; phân loại rõ `content_origin` (`official_metadata_only`, `paraphrased_from_reference`, `project_authored`) và `source_license`.
2. **Tách biệt 3 trục trạng thái**:
   - `verification_status`: Độ tin cậy đối chiếu nguồn (`UNVERIFIED`, `REFERENCE_VERIFIED`, `OFFICIALLY_VERIFIED`, `SOURCE_CONFLICT`, `NEEDS_REVIEW`).
   - `implementation_status`: Mức độ hoàn thiện trong catalog (`DRAFT`, `DEFINED`, `VALIDATED`, `TESTED`, `APPROVED`, `DEPRECATED`).
   - `assessment_result`: Kết quả đánh giá khi chạy kiểm tra (`PASS`, `FAIL`, `NOT_APPLICABLE`, `MANUAL_REVIEW`, `ERROR`, `UNKNOWN`).
3. **Không quét hệ thống thật và không thực thi mã tùy ý**: Giai đoạn catalog chỉ làm việc với metadata, YAML, JSON Schema và dữ liệu giả lập (`schemas/evidence.schema.json`); nghiêm cấm `eval()`, `exec()`, `subprocess(..., shell=True)` hay vượt qua cổng đăng nhập bên thứ ba.

## 4. Tài liệu liên quan

- [Kiến trúc hệ thống (Tiếng Việt)](file:///home/hlp0609/Documents/do_an/docs/vi/ARCHITECTURE.md)
- [Hướng dẫn cho nhà phát triển (Tiếng Việt)](file:///home/hlp0609/Documents/do_an/docs/vi/DEVELOPER_GUIDE.md)
- [System Architecture (English)](file:///home/hlp0609/Documents/do_an/docs/ARCHITECTURE.md)
- [Known Limitations & Blockers](file:///home/hlp0609/Documents/do_an/docs/KNOWN_LIMITATIONS.md)
