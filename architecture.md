# Kiến trúc hệ thống Multi-Agent E-commerce Dispute Resolution

## 1. Mục tiêu thiết kế

Hệ thống xử lý độc lập 50 yêu cầu trong `input/`, đối chiếu dữ liệu Olist và áp dụng `EC_POLICY_V2` để sinh đúng một JSON cho mỗi case. Các phép join, tính tiền, tính thời gian và phân loại policy được thực hiện deterministic nhằm bảo đảm có thể tái hiện và kiểm chứng.

Framework điều phối là LangGraph. Mỗi node agent có input/output contract riêng và chỉ xử lý domain được giao. Trace ghi lại tám sự kiện thật cho mỗi case, từ lúc coordinator nhận case đến khi verifier chấp nhận output.

## 2. Sơ đồ agent và handoff

```mermaid
flowchart LR
    I[Input JSON] --> C1[Coordinator: intake]
    C1 --> C[Customer Agent]
    C --> O[Order & Product Agent]
    O --> P[Payment Agent]
    P --> D[Delivery Agent]
    D --> R[Policy Agent]
    R --> C2[Coordinator: assembly]
    C2 --> V[Verifier Agent]
    V --> J[Output JSON]

    CSV[(Olist CSV)] --> C
    CSV --> O
    CSV --> P
    CSV --> D
    CSV --> V
    T[(trace.jsonl)] -. handoff events .-> C1
    T -. handoff events .-> C
    T -. handoff events .-> O
    T -. handoff events .-> P
    T -. handoff events .-> D
    T -. handoff events .-> R
    T -. handoff events .-> C2
    T -. handoff events .-> V
```

## 3. Vai trò và quyền truy cập

| Agent | Input contract | Quyền đọc | Output bàn giao |
|---|---|---|---|
| Coordinator Intake | Input case | Order index | Order đã xác thực và policy version |
| Customer Agent | Order | Customers, orders | Customer unique ID, related orders, repeat-customer flag |
| Order & Product Agent | Order | Items, products, sellers | Item, seller, product, category context |
| Payment Agent | Order và item handoff | Payments | Totals, difference, reconciliation, payment IDs/types |
| Delivery Agent | Order và item handoff | Order/item timestamps | Delivery variance và handoff analysis theo seller |
| Policy Agent | Handoff của bốn domain agent | Không đọc CSV trực tiếp | Issue taxonomy, responsibility, refund, actions |
| Coordinator Assembly | Toàn bộ structured handoff | Không truy vấn thêm dữ liệu | Output theo schema của README và evidence IDs |
| Verifier Agent | Output hoàn chỉnh | Source indexes và policy constants | Kết quả valid hoặc fail-closed với lỗi cụ thể |

Các agent không truyền prompt tự do cho nhau. Handoff là dictionary có cấu trúc trong `InvestigationState`, giúp trace được nguồn gốc của từng quyết định.

## 4. Luồng xử lý một case

1. Coordinator xác thực `case_id`, `claimed_order_id` và `EC_POLICY_V2`.
2. Customer Agent tìm identity và tối đa năm order lịch sử, không đưa order lịch sử vào affected entities.
3. Order & Product Agent giữ thứ tự nguồn, loại trùng ổn định và áp dụng giới hạn array.
4. Payment Agent dùng `Decimal` để cộng tiền, sau đó làm tròn hai chữ số bằng `ROUND_HALF_UP`.
5. Delivery Agent tính variance theo timestamp trong CSV và lấy `shipping_limit_date` sớm nhất của từng seller.
6. Policy Agent áp dụng sáu luật primary issue đúng thứ tự ưu tiên, sau đó mới thêm secondary issues và actions.
7. Coordinator dựng evidence chỉ từ ID có thể truy ngược về CSV.
8. Verifier áp dụng `schemas/output.schema.json` trước, sau đó kiểm tra chéo timestamp, số tiền, entity, root cause, evidence, responsibility, refund và action order. Nếu có lỗi, case không được coi là hoàn thành.

## 5. Model dưới 10B và deterministic guardrail

Policy Agent gọi thật `Gemma 2 9B Instruct` qua Ollama local. Ollama báo model có 9.2B tham số, tải miễn phí, chạy không cần API key và nhận sáu facts đã được các domain agent xác minh: order status, payment total, payment count, reconciliation, delivery variance và danh sách seller handoff trễ.

Do model dưới 10B có thể bỏ qua thứ tự ưu tiên khi nhiều rule cùng đúng, deterministic policy engine xác định rule khớp có rank thấp nhất trước. Gemma đóng vai trò LLM Policy Auditor: đọc toàn bộ facts và danh sách `priority_rule_matches`, sau đó xác nhận `required_primary_issue` bằng structured JSON gồm `primary_issue`, `confidence` và `reason`. Temperature bằng 0 và seed cố định để tăng tính tái hiện. Nếu model không xác nhận đúng taxonomy, pipeline fail-closed.

Các phép join, cộng tiền, tính giờ, evidence, refund và actions không giao cho LLM. Cách phân chia này cho model tham gia quyết định nghiệp vụ thật, đồng thời giữ các trường được chấm có thể kiểm chứng từ CSV.

## 6. Trace và artifact

- `output/EC_001.json` đến `output/EC_050.json`: kết quả cuối.
- `logging/trace.jsonl`: 400 sự kiện của lượt chạy mới nhất, tám sự kiện mỗi case; policy event chứa model ID, reason, token metrics và kết quả guardrail.
- `logging/metadata.json`: run ID, thời gian, model 9.2B, số model call, token usage, framework, runtime và phân bố primary issue.
- `tests/test_pipeline.py`: kiểm tra end-to-end và các hard gate quan trọng.

Trace luôn được mở ở chế độ ghi mới. Output `EC_*.json` cũ được thay thế trước mỗi lượt chạy để tránh trộn artifact giữa các run.

Batch runner hỗ trợ `--workers 1..8`. Mỗi case song song sở hữu graph và Ollama client riêng; data index chỉ được đọc, còn TraceWriter dùng lock để mỗi JSONL event được ghi nguyên vẹn. Output chỉ được ghi sau khi các worker hoàn tất và luôn theo thứ tự `EC_001` đến `EC_050`.

## 7. Xử lý lỗi

- Thiếu order/customer/product/seller: dừng case với lỗi nêu đúng ID.
- Policy version không hỗ trợ: từ chối trước khi điều tra.
- Không luật primary issue nào khớp: fail-closed thay vì tự tạo taxonomy.
- Order không có item: các tổng item/freight/expected/difference và `reconciled` là `null`.
- Evidence sai hoặc không tồn tại: Verifier từ chối output.
- Không đủ đúng 50 input: pipeline dừng trước khi chạy.
