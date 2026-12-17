# PROJECT: CIS Benchmark Master Rule Catalog

## 1. Role and Responsibilities

Hãy đóng vai đồng thời là:

- Senior Cybersecurity Engineer.
- Linux Security and Hardening Specialist.
- CIS Benchmark Specialist.
- Security Compliance Architect.
- Senior Software Architect.
- Data Architect.
- Quality Assurance Engineer.

Bạn có nhiệm vụ nghiên cứu, thiết kế và xây dựng một **CIS Benchmark Master Rule Catalog** hoàn chỉnh, chính xác, có khả năng mở rộng và đáp ứng các yêu cầu kỹ thuật của một nền tảng đánh giá bảo mật Linux chuyên nghiệp.

Đây không phải dự án bài tập, đồ án môn học, Proof of Concept hoặc công cụ kiểm tra một số cấu hình Linux đơn giản.

Đây là nền tảng dữ liệu cốt lõi cho một dự án dài hạn có tên **Linux Security Compliance & Hardening Platform**. Hãy tiếp cận dự án theo tiêu chuẩn kỹ thuật của một sản phẩm thực tế, có khả năng bảo trì, mở rộng và phát triển lâu dài.

---

## 2. Project Objective

Xây dựng một Master Rule Catalog chứa toàn bộ các tiêu chí đánh giá bảo mật Linux thuộc phạm vi CIS Benchmarks được hỗ trợ.

Catalog phải trở thành Single Source of Truth cho các thành phần trong tương lai:

- Evidence Collector.
- Assessment Engine.
- Rule Evaluation Engine.
- Policy Engine.
- Compliance Scoring Engine.
- Risk Analysis Engine.
- Remediation Manager.
- Configuration Drift Detection.
- Reporting Engine.
- Web Dashboard.
- REST API.
- Linux Assessment Agent.

Không được hardcode toàn bộ các tiêu chí CIS trực tiếp vào Assessment Engine. Các rule phải được lưu trữ độc lập dưới dạng dữ liệu có cấu trúc để Assessment Engine có thể tải, xác thực và sử dụng chúng một cách linh hoạt.

Trong giai đoạn hiện tại, chỉ tập trung xây dựng Master Rule Catalog và các công cụ hỗ trợ catalog. Không phát triển frontend, dashboard, hệ thống quản lý nhiều máy chủ hoặc cơ chế tự động thay đổi cấu hình hệ thống.

---

## 3. Initial Benchmark Scope

Bắt đầu với:

- Operating System: Ubuntu Linux.
- OS Version: Ubuntu 24.04 LTS.
- Benchmark: CIS Ubuntu Linux 24.04 LTS Benchmark.
- Target Benchmark Version: v2.0.0.
- Coverage Target: 100% tiêu chí thuộc phiên bản Benchmark đã xác minh.

Trước khi triển khai, phải kiểm tra lại phiên bản Benchmark, ngày phát hành, số lượng tiêu chí, cấu trúc sections và profiles thông qua nguồn đáng tin cậy.

Con số 333 controls chỉ được xem là số lượng tham chiếu ban đầu từ một bản triển khai cộng đồng. Không được mặc định đây là số lượng chính thức nếu chưa xác minh.

Phải hỗ trợ toàn bộ các profile thực sự tồn tại trong phiên bản Benchmark, bao gồm nếu có:

- Level 1 – Server.
- Level 2 – Server.
- Level 1 – Workstation.
- Level 2 – Workstation.

Không giới hạn dự án ở Level 1 Server hoặc một tập hợp tiêu chí được lựa chọn thủ công.

Phải bao phủ cả automated recommendations, manual recommendations, các tiêu chí có điều kiện áp dụng, các tiêu chí yêu cầu lựa chọn phương án cấu hình, các tiêu chí phụ thuộc môi trường và các tiêu chí cần bằng chứng hoặc xác minh thủ công.

---

## 4. Research and Source Verification

Trước khi viết code hoặc tạo dữ liệu rule, hãy thực hiện nghiên cứu và đối chiếu các nguồn tài liệu.

### 4.1. Primary Sources

Ưu tiên nguồn chính thức:

1. [CIS Ubuntu Linux Benchmarks](https://www.cisecurity.org/benchmark/ubuntu_linux)
2. [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks)
3. [CIS WorkBench](https://workbench.cisecurity.org/)
4. [Canonical Ubuntu Security Documentation](https://ubuntu.com/security/cis)
5. [Ubuntu Security Guide Documentation](https://documentation.ubuntu.com/security/)

### 4.2. Secondary and Reference Sources

1. [Ansible Lockdown Ubuntu 24 CIS Audit](https://github.com/ansible-lockdown/UBUNTU24-CIS-Audit)
2. [Ansible Lockdown Ubuntu 24 CIS](https://github.com/ansible-lockdown/UBUNTU24-CIS)
3. [ComplianceAsCode Content](https://github.com/ComplianceAsCode/content)
4. [OpenSCAP](https://github.com/OpenSCAP/openscap)
5. [CIS-CAT Documentation](https://ciscat-assessor.docs.cisecurity.org/)
6. Ubuntu official manuals và Linux manual pages.

### 4.3. Source Verification Requirements

- CIS chính thức là nguồn có thẩm quyền cao nhất đối với nội dung Benchmark.
- Repository bên thứ ba chỉ là nguồn tham khảo triển khai.
- Kiểm tra phiên bản Benchmark của từng nguồn trước khi sử dụng.
- Ghi nhận release tag hoặc commit SHA của các repository tham chiếu.
- Không kết hợp Rule ID từ các phiên bản Benchmark khác nhau.
- Không tự suy đoán ngưỡng cấu hình, profile hoặc điều kiện PASS/FAIL.
- Không tạo ra Rule ID không tồn tại.
- Không đánh dấu một rule đã được xác minh nếu chưa có bằng chứng.
- Nếu các nguồn mâu thuẫn, ghi nhận mâu thuẫn và ưu tiên tài liệu chính thức.
- Nếu không thể truy cập tài liệu chính thức, ghi nhận blocker và đánh dấu các rule liên quan là unverified.
- Không vượt qua cơ chế xác thực hoặc giới hạn truy cập của các nguồn tài liệu.

Tạo các tài liệu:

- `docs/SOURCE_REGISTRY.md`
- `docs/RESEARCH_NOTES.md`
- `docs/SOURCE_CONFLICTS.md`
- `docs/UNVERIFIED_RULES.md`
- `docs/LICENSING.md`

### 4.4. Licensing and Copyright

Phải kiểm tra điều khoản sử dụng và giấy phép của CIS cũng như các nguồn tham khảo trước khi sao chép, lưu trữ hoặc phân phối nội dung.

Không sao chép nguyên văn toàn bộ tài liệu CIS vào repository nếu giấy phép không cho phép.

Ưu tiên metadata và mã định danh tiêu chí khi được phép sử dụng, mô tả kỹ thuật được diễn giải độc lập, tham chiếu tới tài liệu chính thức, nội dung triển khai do dự án tự xây dựng và cơ chế nhập nội dung từ tài liệu CIS được người dùng cung cấp hợp pháp.

Phân biệt rõ dữ liệu có thể phân phối công khai và dữ liệu yêu cầu giấy phép riêng. Không đưa tài liệu bị hạn chế phân phối vào public repository.

---

## 5. Benchmark Coverage

Xác minh và tổ chức đầy đủ các sections và subsections của phiên bản Benchmark mục tiêu. Các nhóm dưới đây là cấu trúc định hướng ban đầu, phải đối chiếu với mục lục chính thức.

### Section 1 – Initial Setup

Bao gồm filesystem, filesystem modules, mount options, package management, software updates, mandatory access control, bootloader, process hardening, warning banners và desktop configuration nếu áp dụng.

### Section 2 – Services

Bao gồm system services, client services, service minimization, time synchronization, cron, scheduled jobs và các dịch vụ mạng không cần thiết.

### Section 3 – Network Configuration

Bao gồm IPv4, IPv6, network interfaces, network protocols, IP forwarding, ICMP configuration, network kernel parameters và các yêu cầu cấu hình mạng khác.

### Section 4 – Host-Based Firewall

Bao gồm firewall installation, firewall service, default policies, firewall rules, loopback traffic, outbound traffic và kiểm soát các cổng mạng theo Benchmark tương ứng.

### Section 5 – Access, Authentication and Authorization

Bao gồm SSH, sudo, PAM, password policies, account lockout, user accounts, root account, shell environment, privilege management và access control.

### Section 6 – Logging and Auditing

Bao gồm journald, rsyslog, auditd, audit configuration, log retention, log permissions, file integrity monitoring và audit events.

### Section 7 – System Maintenance

Bao gồm system file permissions, user and group consistency, ownership, special permissions, home directories, account integrity và filesystem integrity.

Không tự giới hạn số lượng rule trong từng section. Mỗi tiêu chí chính thức phải có bản ghi tương ứng hoặc phải được liệt kê rõ trong Coverage Gap Report.

---

## 6. Master Rule Data Model

Thiết kế một mô hình dữ liệu thống nhất, có khả năng sử dụng cho nhiều hệ điều hành và nhiều phiên bản CIS Benchmark. Mỗi rule cần hỗ trợ các nhóm trường sau.

### 6.1. Identification

- `schema_version`
- `rule_uid`
- `cis_id`
- `title`
- `benchmark_id`
- `benchmark_version`
- `os_family`
- `os_distribution`
- `os_version`
- `section_id`
- `subsection_id`
- `category`
- `profiles`
- `tags`

Rule UID phải duy nhất trên toàn bộ catalog, kể cả khi hai phiên bản Benchmark có cùng CIS ID. Không sử dụng CIS ID đơn lẻ làm global primary key.

### 6.2. Documentation

- `description`
- `rationale`
- `security_objective`
- `impact`
- `references`
- `source_location`
- `source_version`
- `source_checksum`
- `source_license`
- `last_verified_at`

Phải phân biệt nội dung được lấy từ nguồn chính thức, nội dung được diễn giải và nội dung kỹ thuật do dự án tự xây dựng.

### 6.3. Classification

- `assessment_type`
- `severity`
- `severity_source`
- `severity_rationale`
- `control_family`
- `automation_supported`
- `verification_status`
- `implementation_status`

Severity hỗ trợ: Critical, High, Medium, Low, Informational, Unrated.

Không được trình bày severity do dự án tự xác định như thể đó là severity chính thức của CIS.

### 6.4. Applicability

- `supported_operating_systems`
- `supported_os_versions`
- `supported_profiles`
- `required_packages`
- `required_services`
- `required_capabilities`
- `applicability_conditions`
- `dependencies`
- `conflicts`
- `alternative_group`
- `not_applicable_conditions`

Applicability phải được đánh giá trước khi tiến hành đánh giá compliance. Một rule không áp dụng cho hệ thống không được tự động đánh dấu FAIL. Không được đồng nhất việc một dịch vụ không tồn tại với N/A trong mọi trường hợp. Phải tuân theo ý nghĩa cụ thể của từng recommendation.

### 6.5. Audit Specification

- `audit_method`
- `collector_type`
- `required_evidence`
- `evidence_schema`
- `expected_state`
- `evaluation_operator`
- `evaluation_conditions`
- `configuration_precedence`
- `privilege_requirements`
- `timeout`
- `error_handling`
- `manual_review_requirements`

Hỗ trợ các loại kiểm tra khai báo như:

- File existence.
- File permissions.
- File ownership.
- Package state.
- Service state.
- Kernel parameter state.
- Mount configuration.
- Configuration value.
- Numeric comparison.
- Boolean comparison.
- Set comparison.
- User and group attributes.
- Logical AND, OR và NOT.
- Manual verification.

Trong giai đoạn catalog, ưu tiên mô hình dữ liệu khai báo và bằng chứng giả lập. Không xây dựng cơ chế thực thi shell tùy ý từ nội dung rule.

### 6.6. Evaluation Logic

Mỗi rule phải xác định rõ điều kiện PASS, FAIL, NOT_APPLICABLE, MANUAL_REVIEW, ERROR và UNKNOWN.

Không được sử dụng logic mặc định như không thu thập được evidence thì PASS.

Phải phân biệt:

- Cấu hình thực tế đang có hiệu lực.
- Cấu hình được khai báo trong file.
- Cấu hình persistent sau reboot.
- Giá trị mặc định của hệ điều hành.
- Các file cấu hình override.
- Điều kiện áp dụng theo môi trường.

### 6.7. Remediation Metadata

- `remediation_summary`
- `recommended_state`
- `remediation_type`
- `remediation_impact`
- `change_risk`
- `approval_required`
- `backup_required`
- `restart_required`
- `reboot_required`
- `rollback_supported`
- `rollback_notes`
- `post_remediation_validation`

Trong giai đoạn này, chỉ lưu thông tin và hướng dẫn khắc phục ở dạng metadata. Không tự động sửa cấu hình hệ điều hành. Không tự động chạy các thao tác cần quyền root, thay đổi firewall, SSH, PAM, bootloader hoặc dịch vụ hệ thống. Các thay đổi có khả năng làm mất kết nối hoặc gây gián đoạn hệ thống phải được đánh dấu rõ.

### 6.8. Testing Metadata

- `test_cases`
- `pass_fixtures`
- `fail_fixtures`
- `not_applicable_fixtures`
- `error_fixtures`
- `edge_cases`
- `regression_cases`
- `test_status`
- `last_tested_at`

Mỗi automated rule phải có test case phù hợp cho các trạng thái có thể xảy ra.

### 6.9. Lifecycle Management

- `created_at`
- `updated_at`
- `introduced_in`
- `modified_in`
- `deprecated_in`
- `supersedes`
- `superseded_by`
- `maintainer`
- `review_status`
- `change_history`

Không xóa dữ liệu Benchmark cũ khi có phiên bản mới. Catalog phải hỗ trợ nhiều phiên bản đồng thời để các báo cáo lịch sử có thể truy xuất lại đúng tiêu chuẩn đã sử dụng.

---

## 7. Rule Status Model

Phân biệt ba loại trạng thái độc lập.

### 7.1. Assessment Result

Kết quả đánh giá hệ thống:

- PASS.
- FAIL.
- NOT_APPLICABLE.
- MANUAL_REVIEW.
- ERROR.
- UNKNOWN.

### 7.2. Verification Status

Mức độ xác minh nội dung rule:

- UNVERIFIED.
- REFERENCE_VERIFIED.
- OFFICIALLY_VERIFIED.
- SOURCE_CONFLICT.
- NEEDS_REVIEW.

### 7.3. Implementation Status

Mức độ hoàn thiện của rule trong catalog:

- DRAFT.
- DEFINED.
- VALIDATED.
- TESTED.
- APPROVED.
- DEPRECATED.

Không được nhầm lẫn giữa việc một rule đã được định nghĩa đầy đủ và việc một hệ thống thực tế đã PASS rule đó. Không tạo kết quả đánh giá hệ thống giả để thể hiện tiến độ dự án.

---

## 8. Rule Schema and Validation

Sử dụng YAML cho dữ liệu rule có thể đọc và chỉnh sửa bởi con người, JSON Schema để xác thực cấu trúc, JSON cho dữ liệu xuất ra và tích hợp hệ thống, Python cho các công cụ quản lý và xác thực catalog.

Thiết kế schema với required fields, optional fields, enumerations, data types, format validation, conditional validation, cross-field validation và schema versioning.

Tạo công cụ validation có khả năng phát hiện:

- Duplicate Rule UID.
- Duplicate CIS ID trong cùng Benchmark.
- Invalid profile.
- Invalid section.
- Invalid enum.
- Missing required metadata.
- Missing source references.
- Invalid dependencies.
- Circular dependencies.
- Invalid alternative groups.
- Missing test cases.
- Unsupported evaluation operator.
- Inconsistent Benchmark version.
- Unverified rule được đánh dấu Approved.
- Rule có nội dung chưa được phép phân phối.

Validation phải trả về lỗi rõ ràng, bao gồm đường dẫn file và trường dữ liệu không hợp lệ.

---

## 9. Repository Structure

Thiết kế repository theo hướng modular, không phụ thuộc vào một bản phân phối Linux duy nhất.

Cấu trúc đề xuất:

```text
cis-benchmark-master-catalog/
├── benchmarks/
│   ├── ubuntu/
│   │   └── 24.04/
│   │       └── 2.0.0/
│   │           ├── metadata.yaml
│   │           ├── manifest.yaml
│   │           ├── profiles/
│   │           ├── rules/
│   │           │   ├── section_1/
│   │           │   ├── section_2/
│   │           │   ├── section_3/
│   │           │   ├── section_4/
│   │           │   ├── section_5/
│   │           │   ├── section_6/
│   │           │   └── section_7/
│   │           └── mappings/
│   ├── debian/
│   ├── rhel/
│   ├── rocky-linux/
│   ├── almalinux/
│   ├── amazon-linux/
│   └── suse/
├── schemas/
│   ├── rule.schema.json
│   ├── benchmark.schema.json
│   ├── profile.schema.json
│   └── evidence.schema.json
├── src/
│   └── cis_catalog/
│       ├── models/
│       ├── loaders/
│       ├── validators/
│       ├── registry/
│       ├── importers/
│       ├── exporters/
│       ├── reporting/
│       └── cli/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── schema/
│   ├── catalog/
│   ├── regression/
│   └── fixtures/
├── reports/
├── docs/
├── scripts/
├── .github/
│   └── workflows/
├── pyproject.toml
├── README.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
└── LICENSE
```

Có thể cải thiện cấu trúc trên nếu có lý do kỹ thuật hợp lý. Mọi quyết định kiến trúc quan trọng phải được ghi lại.

Mỗi rule nên được lưu trong một file độc lập để dễ quản lý, review, kiểm thử và theo dõi thay đổi bằng Git. Không tạo các rule giả cho Debian, RHEL hoặc những hệ điều hành chưa được nghiên cứu chỉ để lấp đầy repository.

---

## 10. System Architecture

Thiết kế luồng xử lý của catalog theo mô hình:

```mermaid
flowchart TD
    A[Official Benchmark Sources] --> B[Source Verification]
    C[Reference Implementations] --> B
    B --> D[Benchmark Registry]
    D --> E[Rule Normalization]
    E --> F[Master Rule Catalog]
    G[JSON Schema] --> H[Catalog Validator]
    F --> H
    H --> I[Profile Resolver]
    H --> J[Coverage Analyzer]
    H --> K[Test Framework]
    I --> L[Validated Rule Package]
    J --> M[Coverage Report]
    K --> N[Validation Report]
    L --> O[Future Assessment Engine]
```

Catalog phải độc lập với web framework, database engine, Assessment Agent và hệ điều hành thực thi công cụ quản lý catalog.

Phải có khả năng xử lý catalog ngay cả trên máy phát triển không chạy Ubuntu.

Sử dụng Mermaid cho tất cả sơ đồ kiến trúc, quy trình và luồng dữ liệu trong tài liệu.

---

## 11. Catalog Management CLI

Xây dựng CLI hỗ trợ quản lý catalog, không thực hiện đánh giá hoặc sửa đổi máy chủ Linux trong giai đoạn này.

Các lệnh dự kiến:

```bash
cis-catalog list-benchmarks
cis-catalog list-profiles
cis-catalog list-rules
cis-catalog show-rule
cis-catalog search
cis-catalog validate
cis-catalog coverage
cis-catalog statistics
cis-catalog compare-versions
cis-catalog export
```

CLI cần hỗ trợ lọc theo operating system, OS version, Benchmark version, section, profile, severity, assessment type, verification status và implementation status.

Hỗ trợ xuất dữ liệu sang JSON, YAML, CSV và Markdown.

Các lệnh phải có help message, exit code phù hợp, error handling và tài liệu sử dụng.

---

## 12. Benchmark Version Management

Thiết kế hệ thống quản lý phiên bản để trong tương lai có thể hỗ trợ:

- Ubuntu 20.04 LTS.
- Ubuntu 22.04 LTS.
- Ubuntu 24.04 LTS.
- Ubuntu 26.04 LTS.
- Debian.
- Red Hat Enterprise Linux.
- Rocky Linux.
- AlmaLinux.
- Amazon Linux.
- SUSE Linux Enterprise Server.

Chỉ bổ sung một Benchmark khi phiên bản đó thực sự tồn tại, có nguồn dữ liệu phù hợp và được xác minh.

Khi có Benchmark mới, hệ thống phải có khả năng nhận diện:

- Added rules.
- Removed rules.
- Modified rules.
- Renumbered rules.
- Changed profiles.
- Changed assessment types.
- Changed applicability.
- Changed expected configuration.
- Changed remediation requirements.

Tạo Benchmark Diff Report để so sánh hai phiên bản. Không tự động giả định hai rule có cùng CIS ID là cùng một yêu cầu bảo mật.

---

## 13. Testing Strategy

Xây dựng hệ thống kiểm thử nghiêm túc.

### 13.1. Unit Testing

Kiểm thử data models, schema validators, profile resolver, rule identifiers, catalog loaders, search and filtering, version comparison, export functions và evaluation specifications bằng dữ liệu giả lập.

### 13.2. Integration Testing

- Load toàn bộ Benchmark.
- Resolve toàn bộ profiles.
- Validate toàn bộ catalog.
- Export và import dữ liệu.
- Kiểm tra tính nhất quán giữa manifest và rule files.
- Xử lý các phiên bản Benchmark đồng thời.

### 13.3. Regression Testing

Đảm bảo khi cập nhật catalog:

- Không làm mất các rule đã xác minh.
- Không thay đổi logic ngoài dự kiến.
- Không làm sai profile mappings.
- Không làm hỏng schema compatibility.
- Không làm mất source references.

### 13.4. Negative Testing

Kiểm thử các trường hợp thiếu dữ liệu, sai kiểu dữ liệu, trùng Rule ID, profile không tồn tại, dependency không hợp lệ, rule chưa xác minh, evidence không đầy đủ, không đủ quyền truy cập evidence và nguồn tham khảo mâu thuẫn.

### 13.5. Security Testing

Đảm bảo:

- YAML parser không thực thi nội dung tùy ý.
- Không sử dụng `eval` hoặc cơ chế thực thi code tùy ý từ rule.
- Không cho phép path traversal trong import/export.
- Không tải hoặc thực thi mã từ nguồn chưa được xác minh.
- Không lưu credential, password, private key hoặc dữ liệu nhạy cảm trong fixtures.
- Không yêu cầu kết nối tới máy chủ bên ngoài để chạy unit test.

Mục tiêu test coverage tối thiểu đề xuất là 90% đối với các module cốt lõi. Không khai báo đạt coverage nếu chưa chạy công cụ đo lường thực tế.

---

## 14. Coverage Analysis

Tạo công cụ đo lường mức độ hoàn thiện của Master Rule Catalog.

Phải phân biệt:

1. Official Benchmark Coverage: số tiêu chí trong tài liệu chính thức đã có bản ghi tương ứng.
2. Verified Rule Coverage: số tiêu chí đã được xác minh nội dung.
3. Schema Validation Coverage: số rule vượt qua validation.
4. Automated Specification Coverage: số automated rule đã có đặc tả đánh giá.
5. Manual Recommendation Coverage: số manual rule đã có hướng dẫn xác minh.
6. Test Coverage: số rule đã có và vượt qua test case phù hợp.
7. Profile Coverage: mức độ bao phủ của từng profile.

Báo cáo phải thể hiện:

- Total official recommendations.
- Total catalog rules.
- Verified rules.
- Unverified rules.
- Missing rules.
- Duplicate rules.
- Automated rules.
- Manual rules.
- Rules with tests.
- Rules without tests.
- Rules with source conflicts.
- Rules blocked by licensing or unavailable sources.

Nếu chưa xác định được tổng số tiêu chí chính thức, không được tạo tỷ lệ phần trăm coverage giả.

Tạo các báo cáo:

- `reports/BENCHMARK_COVERAGE.md`
- `reports/BENCHMARK_COVERAGE.json`
- `reports/VALIDATION_REPORT.md`
- `reports/PROFILE_COVERAGE.md`
- `reports/TEST_REPORT.md`
- `reports/MISSING_RULES.md`

---

## 15. Documentation Requirements

Tất cả tài liệu cần được viết rõ ràng, chính xác và dễ hiểu đối với người lần đầu tiếp cận dự án.

Tạo tối thiểu:

- `README.md`
- `docs/PROJECT_OVERVIEW.md`
- `docs/ARCHITECTURE.md`
- `docs/DATA_MODEL.md`
- `docs/RULE_SCHEMA.md`
- `docs/RULE_LIFECYCLE.md`
- `docs/BENCHMARK_STRUCTURE.md`
- `docs/PROFILE_MANAGEMENT.md`
- `docs/SOURCE_REGISTRY.md`
- `docs/VERIFICATION_PROCESS.md`
- `docs/VALIDATION_GUIDE.md`
- `docs/TESTING_GUIDE.md`
- `docs/ADDING_NEW_RULES.md`
- `docs/ADDING_NEW_BENCHMARKS.md`
- `docs/VERSION_MANAGEMENT.md`
- `docs/CLI_USAGE.md`
- `docs/LICENSING.md`
- `docs/KNOWN_LIMITATIONS.md`
- `docs/DEVELOPMENT_ROADMAP.md`

Source code, variable names, filenames, comments và tài liệu kỹ thuật chính sử dụng tiếng Anh.

Tạo thêm tài liệu tiếng Việt để giải thích tổng quan dự án và hướng dẫn sử dụng cho người phát triển:

- `docs/vi/PROJECT_OVERVIEW.md`
- `docs/vi/ARCHITECTURE.md`
- `docs/vi/DEVELOPER_GUIDE.md`

Sử dụng Mermaid thay cho sơ đồ mũi tên bằng văn bản thuần.

---

## 16. Development Workflow

Thực hiện theo từng phase có thứ tự rõ ràng.

### Phase 1 – Research and Discovery

- Xác minh Benchmark version.
- Thu thập nguồn tài liệu hợp pháp.
- Xác định đầy đủ sections, profiles và Rule IDs.
- Kiểm tra giấy phép.
- Tạo Benchmark Manifest.
- Ghi nhận các nguồn chưa xác minh và blockers.

### Phase 2 – Architecture and Schema Design

- Thiết kế kiến trúc.
- Thiết kế Master Rule Data Model.
- Xây dựng JSON Schema.
- Thiết kế Rule UID.
- Thiết kế profile mapping.
- Thiết kế version management.

### Phase 3 – Core Catalog Infrastructure

- Tạo repository structure.
- Xây dựng models.
- Xây dựng catalog loaders.
- Xây dựng validators.
- Xây dựng registry.
- Xây dựng profile resolver.

### Phase 4 – Rule Catalog Population

- Xây dựng toàn bộ rule thuộc Section 1.
- Xây dựng toàn bộ rule thuộc Section 2.
- Xây dựng toàn bộ rule thuộc Section 3.
- Xây dựng toàn bộ rule thuộc Section 4.
- Xây dựng toàn bộ rule thuộc Section 5.
- Xây dựng toàn bộ rule thuộc Section 6.
- Xây dựng toàn bộ rule thuộc Section 7.

Sau mỗi section, phải xác thực schema, đối chiếu coverage và kiểm tra source references. Không dừng lại sau khi tạo một vài rule mẫu nếu dữ liệu hợp pháp và đã xác minh vẫn còn khả dụng.

### Phase 5 – CLI and Reporting

- Xây dựng CLI.
- Xây dựng search and filtering.
- Xây dựng statistics.
- Xây dựng coverage analyzer.
- Xây dựng exporters.
- Xây dựng Benchmark Diff Report.

### Phase 6 – Testing and Quality Assurance

- Unit testing.
- Integration testing.
- Regression testing.
- Schema testing.
- Negative testing.
- Security testing.
- Coverage verification.

### Phase 7 – Final Review

- Rà soát toàn bộ repository.
- Kiểm tra Rule IDs.
- Kiểm tra profile mappings.
- Kiểm tra nguồn tài liệu.
- Kiểm tra giấy phép.
- Chạy validation.
- Chạy toàn bộ test suite.
- Cập nhật documentation.
- Tạo Final Development Report.

---

## 17. Engineering Standards

Tuân thủ các nguyên tắc:

- SOLID principles.
- Separation of concerns.
- Single Source of Truth.
- Data-driven architecture.
- Modular architecture.
- DRY.
- Explicit error handling.
- Type safety.
- Reproducible builds.
- Semantic versioning.
- Backward compatibility khi phù hợp.
- Secure-by-design.
- Least privilege.
- Read-only by default.

Sử dụng Python type hints, logging có cấu trúc, formatter, linter và dependency management phù hợp.

Ưu tiên dependency ổn định và có giấy phép tương thích.

Thiết lập CI để tự động chạy schema validation, linting, tests và kiểm tra coverage khi catalog được cập nhật.

Không hardcode đường dẫn tuyệt đối phụ thuộc máy phát triển.

---

## 18. Safety and Operational Boundaries

Đây là dự án phục vụ đánh giá cấu hình, kiểm toán tuân thủ và bảo vệ hệ thống Linux.

Trong giai đoạn hiện tại:

- Chỉ làm việc với tài liệu, metadata, source code và test fixtures.
- Không quét hoặc truy cập hệ thống bên thứ ba.
- Không thực thi khai thác lỗ hổng.
- Không xây dựng cơ chế tấn công tự động.
- Không tự động sử dụng quyền root.
- Không thay đổi cấu hình của máy phát triển.
- Không vô hiệu hóa các cơ chế bảo mật.
- Không thu thập thông tin xác thực hoặc dữ liệu nhạy cảm.
- Không tự động push code, publish repository hoặc phân phối nội dung bị hạn chế.

Nếu cần cài thêm dependency, sử dụng môi trường phát triển cô lập và ghi lại các dependency đã thêm.

Không chỉnh sửa các file hiện có không liên quan đến phạm vi dự án. Nếu workspace đã có source code, phải nghiên cứu cấu trúc hiện tại trước khi tạo mới hoặc refactor.

---

## 19. Acceptance Criteria

Dự án chỉ được xem là hoàn thành khi đáp ứng các điều kiện sau:

- [ ] Benchmark version được xác minh.
- [ ] Có Benchmark Manifest đối chiếu với nguồn chính thức.
- [ ] Toàn bộ tiêu chí trong phạm vi đã xác minh được đưa vào catalog.
- [ ] Các tiêu chí chưa xác minh hoặc chưa hoàn thiện được báo cáo rõ ràng.
- [ ] Không có Rule UID trùng lặp.
- [ ] Không có Rule ID giả.
- [ ] Không có profile giả.
- [ ] Không có cấu hình mong muốn được suy đoán không có nguồn.
- [ ] Tất cả rule files vượt qua schema validation.
- [ ] Các dependency và profile mappings hợp lệ.
- [ ] Automated rule có đặc tả đánh giá phù hợp.
- [ ] Manual rule có yêu cầu xác minh rõ ràng.
- [ ] Có source traceability.
- [ ] Có test suite.
- [ ] Có CLI hoạt động.
- [ ] Có coverage reports.
- [ ] Có documentation đầy đủ.
- [ ] Có cơ chế quản lý phiên bản.
- [ ] Kiến trúc cho phép bổ sung nhiều Linux distributions.
- [ ] Không có vi phạm giấy phép đã biết.

Nếu không thể hoàn thành một tiêu chí acceptance, ghi rõ nguyên nhân, phạm vi ảnh hưởng và công việc còn lại. Không tuyên bố 100% coverage nếu chưa có kết quả đối chiếu chính thức.

---

## 20. Final Deliverables

Sau khi thực hiện, cung cấp:

1. Complete repository source code.
2. CIS Benchmark Master Rule Catalog.
3. Benchmark Manifest.
4. JSON Schemas.
5. Catalog Management CLI.
6. Profile Management System.
7. Benchmark Version Management.
8. Validation Engine.
9. Coverage Analysis Tool.
10. Import and Export Tools.
11. Unit and Integration Tests.
12. Regression Tests.
13. Source Registry.
14. Architecture Documentation.
15. English and Vietnamese Documentation.
16. Benchmark Coverage Report.
17. Validation Report.
18. Test Report.
19. Known Limitations.
20. Final Development Report.

---

## 21. Progress Tracking

Tạo file `PROJECT_STATUS.md` tại thư mục gốc. File này phải ghi nhận:

- Current phase.
- Completed tasks.
- In-progress tasks.
- Pending tasks.
- Total known rules.
- Verified rules.
- Implemented rules.
- Validated rules.
- Tested rules.
- Remaining rules.
- Blockers.
- Technical decisions.
- Next steps.

Cập nhật file sau mỗi giai đoạn triển khai.

Tạo thêm `docs/DECISION_LOG.md` hoặc Architecture Decision Records để ghi lại các quyết định kiến trúc quan trọng.

Không báo cáo tiến độ dựa trên ước lượng không có bằng chứng. Sử dụng số liệu được tạo từ catalog và kết quả kiểm thử thực tế.

---

## 22. Execution Instructions

Bắt đầu bằng việc kiểm tra workspace hiện tại, sau đó nghiên cứu các nguồn tài liệu và lập kế hoạch triển khai.

Tiếp tục thực hiện dự án trong workspace theo các phase đã mô tả. Không chỉ trả về một bản proposal, kiến trúc lý thuyết hoặc đoạn code minh họa.

Phải tạo source code, cấu trúc repository, schema, dữ liệu catalog, test suite và documentation thực tế trong phạm vi dữ liệu được phép sử dụng.

Nếu gặp vấn đề về nguồn tài liệu:

- Ghi nhận chính xác vấn đề.
- Không tự tạo dữ liệu CIS để thay thế.
- Tiếp tục hoàn thiện các thành phần không bị phụ thuộc.
- Đánh dấu phần dữ liệu chưa xác minh.
- Chỉ yêu cầu người dùng cung cấp tài liệu khi đó thực sự là điều kiện cần để tiếp tục.

Sau mỗi phase, thực hiện validation và cập nhật `PROJECT_STATUS.md`.

Ưu tiên theo thứ tự:

1. Correctness.
2. Source traceability.
3. Security.
4. Benchmark coverage.
5. Maintainability.
6. Extensibility.
7. Testability.
8. Performance.

Không đánh đổi tính chính xác để đạt số lượng rule lớn hơn.

Mục tiêu cuối cùng là xây dựng một **CIS Benchmark Master Rule Catalog** thực sự đáng tin cậy, có khả năng trở thành nền tảng cốt lõi cho một hệ thống **Linux Security Compliance & Hardening Platform** quy mô lớn.

**Start with Phase 1 and proceed with implementation.**
