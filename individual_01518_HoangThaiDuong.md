# Member Role Report — Day 9: Multi Agent A2A

## 1. Thông tin cá nhân

| Thông tin       | Nội dung                                      |
| --------------- | --------------------------------------------- |
| Họ và tên       | Hoàng Thái Dương                              |
| MSSV            | 2a202601518                                   |
| Ngày sinh       | 24-08-2005                                    |
| Khóa/Lớp        | K4                                            |
| Vai trò chính   | Multi-Agent Pipeline & Verification Engineer |
| Ngày hoàn thành | 2026-08-05                                    |

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Module/deliverable | File/hàm phụ trách | Input nhận vào | Output bàn giao | Trạng thái |
| ------------------ | ------------------ | -------------- | ----------------- | ---------- |
| Điều phối multi-agent và batch runner | `src/ec_dispute/graph.py`, `src/ec_dispute/cli.py`, `src/ec_dispute/trace.py` | 50 case JSON và Olist CSV indexes | 50 output JSON, 400 trace events, metadata của lượt chạy | Hoàn thành |
| Policy audit bằng model local dưới 10B | `src/ec_dispute/ollama_client.py`, `src/ec_dispute/agents/policy.py`, `src/ec_dispute/constants.py` | Structured facts và kết quả rule deterministic | Quyết định model có guardrail, token metrics và model metadata | Hoàn thành |
| Schema hard gate và đóng gói bài nộp | `schemas/output.schema.json`, `src/ec_dispute/schema_validation.py`, `src/ec_dispute/agents/verifier.py`, `package_output.py` | Output đã assembly và source indexes | Output hợp lệ theo README và ZIP đúng 50 file | Hoàn thành |

### Việc hỗ trợ ngoài phạm vi chính

| Hoạt động | Thành viên/module được hỗ trợ | Kết quả |
| --------- | ----------------------------- | ------- |
| Tài liệu hóa và tích hợp | Nhóm phát triển/pipeline | Cập nhật `README.md` và `architecture.md` với cách chạy, agent contract, model, concurrency và quy trình kiểm thử |
| Kiểm thử và phát hành artifact | Toàn bộ hệ thống | Bổ sung 12 test, chạy lại 50 case, tạo `output.zip` và push branch `duonghoangs` |

## 3. Kết quả theo vai trò

| Nhiệm vụ đã thực hiện | File/hàm/artifact liên quan | Kết quả bàn giao | Cách xác minh |
| --------------------- | --------------------------- | ---------------- | ------------- |
| Xây dựng luồng điều tra tám bước | `src/ec_dispute/graph.py`, `logging/trace.jsonl` | 8 event/case, tổng cộng 400 event của cùng một run | `wc -l logging/trace.jsonl` |
| Tích hợp Gemma 2 9B làm Policy Auditor | `src/ec_dispute/ollama_client.py`, `logging/metadata.json` | 50 model call, guardrail khớp 50/50, model 9.2B và không cần API key | Đọc `logging/metadata.json` và policy events trong trace |
| Áp dụng schema và cross-field hard gate | `schemas/output.schema.json`, `src/ec_dispute/agents/verifier.py` | 50/50 output hợp lệ; output sai field, ID, precision hoặc action order bị từ chối | `python3 -m unittest discover -s tests -v` |
| Tạo artifact nộp bài | `output/`, `output.zip`, `package_output.py` | 50 JSON ở root ZIP, không có file lạ, khớp byte 50/50 với nguồn | `python3 package_output.py` |

Output cụ thể được bàn giao là `output.zip`, chứa đúng `EC_001.json` đến `EC_050.json`. Lượt chạy cuối có run ID `5eaefe93-639d-422f-97b6-f7561911c4c4`; SHA-256 của ZIP chuẩn là `466e5a24dc210b960018e314a97fb68d3e04dcb44e1350945f5a8fe262ede7da`.

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết

Pipeline phải điều tra 50 dispute case từ nhiều bảng Olist, phân biệt đúng nguyên nhân giao hàng/thanh toán, tạo evidence truy ngược được và xuất JSON khớp chính xác schema README. Model phải dưới hoặc bằng 10B, chạy thật và không được tự tạo ID, tiền hoặc taxonomy.

### Cách triển khai

Mỗi case được đưa qua LangGraph theo chuỗi Coordinator Intake → Customer → Order & Product → Payment → Delivery → Policy → Coordinator Assembly → Verifier. Các domain agent chỉ đọc phần dữ liệu cần thiết và bàn giao dictionary có cấu trúc. Join dữ liệu, tính tiền và thời gian dùng code deterministic với `Decimal` và timestamp từ CSV.

Policy engine đánh giá sáu rule theo đúng thứ tự `EC_POLICY_V2`. Gemma 2 9B nhận structured facts cùng danh sách `priority_rule_matches` và xác nhận `required_primary_issue` bằng JSON có schema. Nếu model trả sai issue, pipeline fail-closed. Batch runner dùng bốn worker; mỗi case có graph/model client riêng, data store chỉ đọc và TraceWriter có lock để tránh các dòng JSONL bị xen lẫn.

Sau khi Coordinator assembly output, Verifier chạy JSON Schema Draft 2020-12 rồi kiểm tra chéo entity, payment arithmetic, delivery variance, root cause, responsible parties, refund, evidence và action order. Chỉ output vượt toàn bộ hard gate mới được ghi và đóng gói.

### Input, output và contract

| Thành phần              | Mô tả |
| ----------------------- | ----- |
| Input                   | `input/EC_001.json` đến `input/EC_050.json`, `policy_version=EC_POLICY_V2`, cùng các CSV trong `data/` |
| Output                  | Một JSON/case theo `schemas/output.schema.json`, trace JSONL, metadata JSON và `output.zip` |
| Module phụ thuộc        | `OlistDataStore`, các domain agent, LangGraph, Ollama client và `jsonschema` |
| Module sử dụng output   | Verifier Agent, `package_output.py` và hệ thống chấm điểm |
| Điều kiện lỗi cần xử lý | Thiếu ID nguồn, policy không hỗ trợ, không có rule khớp, model sai taxonomy, sai schema/cross-field hoặc không đủ 50 case |

### Cách xác minh

```bash
python3 -m unittest discover -s tests -v
python3 package_output.py
wc -l logging/trace.jsonl
git status --short --branch
```

- **Kết quả mong đợi:** 12 test `OK`, ZIP có đúng 50 JSON, trace có 400 dòng và working tree sạch sau commit.
- **Kết quả thực tế:** 12/12 test đạt; 50/50 model call khớp guardrail; 50/50 entry trong ZIP khớp byte với file nguồn; trace có 400 event.
- **Artifact/log:** `output.zip`, `logging/trace.jsonl`, `logging/metadata.json`; không chứa API key hoặc secret.

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** Model dưới 10B có thể tính sai tiền, tạo evidence không tồn tại hoặc bỏ qua thứ tự ưu tiên khi nhiều policy rule cùng đúng.
- **Các phương án đã cân nhắc:** Giao toàn bộ quyết định cho một LLM; dùng thuần rule-based; hoặc dùng kiến trúc lai deterministic engine + LLM auditor.
- **Phương án đã chọn:** Kiến trúc lai: code xác minh facts và chọn rule bắt buộc, Gemma 2 9B audit quyết định qua structured output, Verifier kiểm tra lại trước khi ghi file.
- **Lý do:** Giữ được model call thật và vai trò reasoning/audit, đồng thời bảo đảm correctness, khả năng tái hiện và không phát sinh false-positive evidence.
- **Bằng chứng quyết định phù hợp:** Lượt chạy cuối có 50 model call, `guardrail_matches=50`, 12/12 test đạt và toàn bộ 50 output qua schema/cross-field verifier.

## 6. Một lỗi hoặc blocker đã xử lý

- **Triệu chứng/lỗi nguyên văn:** ZIP sau khi nén bằng Finder có 102 entry, gồm prefix `output/` và metadata `__MACOSX`, thay vì đúng 50 JSON ở root.
- **Lệnh hoặc bước tái hiện:** Chọn “Compress output” trong Finder rồi chạy `unzip -Z1 output.zip`.
- **Nguyên nhân gốc:** Finder nén cả thư mục và sinh AppleDouble metadata, không tuân thủ yêu cầu ZIP chỉ chứa 50 file JSON trực tiếp.
- **Cách xử lý:** Viết và dùng `package_output.py`; script xác minh đủ tên file, chạy schema/cross-field verifier, tạo archive với `arcname=path.name`, kiểm tra CRC và so sánh byte từng entry.
- **Cách xác minh sau khi sửa:** `python3 package_output.py` báo `50 schema-valid, byte-matched JSON files`; ZIP không còn `output/` hoặc `__MACOSX`.
- **Điều học được:** Artifact nộp bài cần được tạo bằng quy trình có thể tái hiện và kiểm tra nội dung, không chỉ dựa vào thao tác nén thủ công của hệ điều hành.

## 7. Hiểu biết về luồng end-to-end

1. Coordinator đọc input case, xác thực order và policy version. Customer Agent tìm identity/lịch sử; Order & Product Agent thu thập item, seller, product/category; Payment Agent đối soát tiền; Delivery Agent tính delivery và seller handoff variance; Policy Agent áp dụng rule và gọi model audit; Coordinator lắp output/evidence; Verifier chỉ chấp nhận output qua schema và kiểm tra chéo trước khi ghi JSON.
2. `customer_id` gắn với một order/customer record cụ thể, còn `customer_unique_id` biểu diễn cùng khách hàng xuyên suốt nhiều order. Vì vậy muốn tìm lịch sử mua hàng và repeat-customer chính xác phải join qua `customer_unique_id`.
3. Payment Agent cung cấp payment IDs/types, item total, freight total, expected total, payment total, difference và trạng thái reconciled. Delivery Agent cung cấp delivered/estimated/carrier-handoff timestamps, delivery variance, seller shipping limit, handoff variance và danh sách seller giao carrier trễ.
4. Trước hết delivery bị trễ khi `delivered_at > estimated_delivery_at`. Nếu đồng thời có seller với `carrier_handoff_at > shipping_limit_at`, issue là `late_delivery_seller`; nếu delivery trễ nhưng không seller nào handoff trễ, issue là `late_delivery_logistics`.
5. Verifier cấm field dư, yêu cầu đủ field, kiểm tra enum/type/pattern/array limit và tối đa hai chữ số thập phân. Sau đó nó đối chiếu ID với source indexes, kiểm tra phép tính payment, timestamp/variance, root cause, responsible parties, refund, action order và yêu cầu `evidence_ids` khớp chính xác affected entities cùng policy cause.

## 8. Cam kết của thành viên

- [x] Nội dung báo cáo phản ánh đúng phần việc và mức hiểu của tôi.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ module mình phụ trách.
- [x] Tôi không ghi “đã chạy thành công” cho phần chưa được kiểm chứng.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo này không phải bản sao nguyên văn của báo cáo nhóm hoặc báo cáo thành viên khác.

**Họ và tên:** Hoàng Thái Dương  
**Ngày xác nhận:** 2026-08-05
