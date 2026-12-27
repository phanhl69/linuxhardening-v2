# Prompt giao việc cho Codex — Đánh giá đúng 100% theo CIS Benchmark (không bịa mức đánh giá)

BỐI CẢNH DỰ ÁN
Repo: /home/hlp0609/Documents/do_an — nền tảng đánh giá tuân thủ CIS Ubuntu Linux 24.04 LTS Benchmark v2.0.0 (cis-catalog / cis-evidence / cis-assess).
Hiện trạng đã biết (đọc PROJECT_STATUS.md, docs/KNOWN_LIMITATIONS.md, reports/PHASE_PROGRESS.md trước khi làm):
- Catalog: 333 rule (318 Automated, 15 Manual), 0 Hybrid.
- Nguồn: 286 REFERENCE_VERIFIED, 47 SOURCE_CONFLICT, 0 OFFICIALLY_VERIFIED, official_total_rules = null.
- Severity đang là project-derived; catalog test_status = NOT_TESTED; 15 rule Manual chưa có kết luận người thật.
- Kết quả live Level 2 Server gần nhất: 273 COLLECTED / 36 PARTIAL / 9 ERROR / 15 MANUAL; assessment 134 PASS / 162 FAIL / 16 N/A / 6 UNKNOWN / 15 MANUAL_REVIEW.

VẤN ĐỀ PHẢI LOẠI BỎ
Nguy cơ đánh giá sai logic: tự suy diễn, tự đặt ngưỡng, tự bịa mức độ/severity/điểm/trọng số/điều kiện N/A/profile membership không có trong CIS Benchmark chính thức; biến "interpretation hợp lý" thành kết luận chính thức; ép UNKNOWN/PARTIAL thành PASS/FAIL; dùng kết quả test của dự án để tuyên bố đạt chuẩn CIS.

MỤC TIÊU
Đưa toàn bộ 333 rule của CIS Ubuntu 24.04 v2.0.0 về trạng thái truy nguyên được 100% từ nguồn CIS chính thức (PDF/XML chính thức hoặc tài liệu CIS được cấp phép), sao cho:
1. Mỗi rule có mapping 1-1 tới ID, title, rationale, audit procedure, remediation, severity, Scored/Not Scored, profile membership và điều kiện N/A của CIS — kèm trích dẫn trang/mục/số hiệu nguồn.
2. Không tồn tại bất kỳ mức đánh giá, ngưỡng, trọng số hay severity nào do dự án tự đặt mà không được ghi nguồn là "project-derived" và bị chặn khỏi kết luận chính thức.
3. Mọi criterion trong collector/evaluator truy ngược được về đúng câu chữ audit procedure của CIS; nếu chưa truy ngược được thì rule phải ở trạng thái UNRESOLVED/NEEDS_REVIEW, không được PASS/FAIL.

NGUYÊN TẮC BẤT DI BẤT DỊCH (NO-FABRICATION RULE)
- Chỉ nguồn CIS chính thức mới là authority. ansible-lockdown, ComplianceAsCode, NIST mapping, kinh nghiệm cá nhân chỉ là tham chiếu, không được nâng lên OFFICIALLY_VERIFIED.
- Không tự đoán: nếu nguồn chính thức thiếu/không rõ/không truy cập được thì ghi rõ BLOCKED_BY_OFFICIAL_SOURCE hoặc UNRESOLVED kèm lý do; tuyệt đối không điền giá trị "cho đủ".
- Severity, Scored/Not Scored, weight, profile membership, N/A condition: chỉ copy từ CIS. Nếu CIS không quy định → ghi "NOT_SPECIFIED_BY_CIS", không tự sáng tạo.
- Kết quả dự án (test count, coverage %, fixture, lab replay) không bao giờ được dùng để suy ra độ đúng chuẩn CIS.
- Mọi thay đổi phải kèm bằng chứng (file nguồn, hash, trích dẫn, test case positive/negative). Không có bằng chứng = không được kết luận.
- Không hạ cấp hay nâng cấp kết luận UNKNOWN/PARTIAL/ERROR thành PASS/FAIL để "cho đẹp báo cáo".

ĐỊNH NGHĨA "ĐÚNG 100% THEO CIS" (tiêu chí nghiệm thu)
- 333/333 rule có nguồn chính thức được khai báo bởi operator (digest + declaration theo cơ chế source tooling hiện có) và được đối chiếu từng trường.
- 0 rule còn tự suy diễn; danh sách residual gaps phải rỗng hoặc được liệt kê minh bạch kèm lý do (ví dụ: 15 rule Manual luôn cần người thật kết luận — không tính là tự động hóa).
- Mỗi criterion evaluator có ánh xạ tới audit procedure chính thức; test positive/negative chứng minh đúng/sai theo đúng câu chữ CIS.
- Scoring/profile/N/A khớp với CIS ở mức từng rule, không lệch.
- Cross-validation với OpenSCAP+SSG (profile CIS Ubuntu 24.04) và ansible-lockdown audit trên cùng VM lab; mọi chênh lệch phải được giải thích bằng nguồn CIS, không bỏ qua.

QUY TRÌNH THỰC HIỆN (làm tuần tự, fail-fast)
Bước 1 — Source gate: kiểm tra nguồn CIS chính thức hiện có trong repo/tài liệu được cấp phép. Nếu chưa có: KHÔNG dừng toàn bộ; triển khai/hoàn thiện gate provenance (declaration + digest), phân loại lại rule theo trạng thái nguồn, tạo danh sách BLOCKED_BY_OFFICIAL_SOURCE chính xác.
Bước 2 — Reconciliation 333 rule: đối chiếu từng trường với CIS; đóng 47 SOURCE_CONFLICT bằng nguồn chính thức; cập nhật metadata theo đúng CIS (severity, Scored/Not Scored, profile membership, N/A).
Bước 3 — Traceability evaluator: với mỗi rule Automated, chứng minh criterion code tương đương audit procedure CIS; gắn citation (rule id + mục + câu chữ); sửa criterion lệch; đánh dấu UNRESOLVED nếu không chứng minh được.
Bước 4 — Scoring/severity parity: rà toàn bộ logic chấm điểm, trọng số, profile, N/A; loại bỏ mọi hằng số/ngưỡng tự đặt không có trong CIS; ghi rõ mọi thứ project-derived và chặn khỏi official conclusion.
Bước 5 — Negative/positive tests: bổ sung test case cho từng rule (bao gồm 3 rule đang trống test_cases: 1.1.1.11, 1.2.1.1, 1.2.2.1), gồm cả case thiếu dữ liệu phải ra UNKNOWN/ERROR chứ không PASS/FAIL.
Bước 6 — Cross-validation lab: chạy OpenSCAP+SSG và ansible-lockdown audit trên VM Ubuntu 24.04 lab, so sánh từng rule với kết quả dự án, ghi báo cáo chênh lệch.
Bước 7 — Báo cáo & khóa trạng thái: cập nhật PROJECT_STATUS.md, docs/KNOWN_LIMITATIONS.md, reports/PHASE_PROGRESS.md, matrix accuracy; mọi số liệu phải phân tách rõ: đã đối chiếu chính thức / tham chiếu / chưa xác minh / manual chưa có người ký.

PHÂN CÔNG
- Codex: chịu trách nhiệm thiết kế contract provenance/reconciliation, xử lý phần khó (traceability, scoring parity, cross-validation), và NGHIỆM THU TOÀN BỘ kết quả của cả Codex và AGY trước khi báo hoàn tất. Không tin báo cáo AGY mà không kiểm tra lại bằng test/lệnh độc lập.
- Antigravity: chỉ nhận việc đơn giản, phạm vi rõ ràng, chia thành các wave nhỏ (ví dụ: đối chiếu 1 nhóm section, bổ sung test case cho N rule, soạn bảng citation). Mỗi lần giao dùng `agy --dangerously-skip-permissions` trong cửa sổ terminal hiển thị để người dùng theo dõi; tối đa 3 AGY đồng thời, mỗi AGY conversation + terminal riêng; ghi trước nhiệm vụ, danh sách file được sửa, đầu ra bàn giao; MỘT FILE CHỈ MỘT AGENT ĐƯỢC GHI; không tự sinh thêm agent; phần phụ thuộc chạy tuần tự. Sau khi giao việc, không polling liên tục; chỉ can thiệp sớm khi agent báo lỗi/hết quota. Nếu AGY hết quota, báo ngay để người dùng đổi tài khoản.

RÀNG BUỘC VẬN HÀNH
- Không commit/push trừ khi người dùng yêu cầu.
- Không xóa lịch sử/evidence cũ; mọi snapshot cũ giữ nguyên digest và phạm vi.
- Không tuyên bố Phase 3 COMPLETE khi còn residual gap hoặc 15 rule Manual chưa có kết luận người thật.
- Mỗi lần bàn giao phải có: file nhiệm vụ trong tasks/, báo cáo handoff trong reports/ theo đúng naming hiện có, kết quả test thực tế, danh sách file đã sửa, và phần "residual gaps / blocked items" tách riêng.

ĐIỀU KIỆN DỪNG / BÁO CÁO NGAY
- Phát hiện bất kỳ chỗ nào đang tự đặt ngưỡng/severity/điểm không có trong CIS → dừng phần đó, ghi báo cáo, không tự "sửa cho hợp lý".
- Không truy được nguồn chính thức cho một rule → đánh dấu UNRESOLVED/BLOCKED_BY_OFFICIAL_SOURCE, không đoán.
- Xung đột giữa nguồn CIS và kết quả hiện có → ghi SOURCE_CONFLICT kèm trích dẫn cả hai phía, không tự chọn.
