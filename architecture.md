# Kiến trúc Multi-Agent — Olist Dispute Resolution

## 1. Mục tiêu thiết kế

Hệ thống điều tra 50 case theo `EC_POLICY_V2`, ưu tiên dữ liệu có thể kiểm chứng. Phép join, tính giờ, tính tiền và policy đều deterministic. LLM 8B chỉ là lớp audit tùy chọn, không có quyền thêm evidence hoặc sửa output; thiết kế này tránh hallucination và cho phép tái lập kết quả khi chưa có API key.

## 2. Sơ đồ agent và handoff

```mermaid
flowchart LR
    I[Input EC_nnn.json] --> C[Coordinator Agent]
    D[(Olist CSV)] --> R[Data Repository]
    R --> C
    C --> CA[Customer Agent]
    C --> OA[Order & Product Agent]
    C --> PA[Payment Agent]
    C --> DA[Delivery Agent]
    CA -->|customer_context| PO[Policy Agent]
    OA -->|entities + product_context| PO
    PA -->|payment_reconciliation| PO
    DA -->|delivery_analysis| PO
    PO -->|assessment + refund + actions| C
    C --> V[Verifier Agent]
    R --> V
    V -->|verified output| O[output/EC_nnn.json]
    O -. optional .-> L[LLM Auditor 8B]
    C --> T[(trace.jsonl)]
    L --> T
```

Coordinator gọi bốn agent domain độc lập, nhận handoff có cấu trúc, rồi gửi tổng hợp sang Policy Agent. Kết quả chỉ được ghi khi Verifier Agent trả `valid: true`. Mỗi lần chạy tạo `run_id` mới và ghi đè trace cũ.

## 3. Vai trò, quyền truy cập và contract

| Agent | File | Quyền đọc | Handoff đầu ra | Không được làm |
| --- | --- | --- | --- | --- |
| Coordinator | `src/agents/coordinator_agent.js` | Input và bundle do repository cấp | Output schema cuối | Tự suy diễn dữ liệu ngoài handoff |
| Customer | `customer_agent.js` | Orders, customers | `customer_unique_id`, related orders | Đưa order lịch sử vào affected entities |
| Order & Product | `order_product_agent.js` | Order items, products, sellers | Item/seller/product/category theo thứ tự nguồn | Tạo product hoặc seller không có trong CSV |
| Payment | `payment_agent.js` | Items, payments | Tổng item/freight/payment, difference, reconciled | Xem installment là payment row mới |
| Delivery | `delivery_agent.js` | Order timestamps, shipping limits | Delivery variance và handoff sớm nhất mỗi seller | Suy diễn tracking checkpoint |
| Policy | `policy_agent.js` | Bốn handoff domain | Taxonomy, responsibility, refund, actions | Thay đổi dữ liệu nguồn hoặc đảo priority |
| Verifier | `verifier_agent.js` | Input, output, repository | `valid`, evidence count | Ghi output khi invariant sai |
| LLM Auditor (tùy chọn) | `llm_auditor_agent.js` | Output đã xác minh | Advisory note chỉ vào trace | Sửa output hoặc tạo evidence |

`DataRepository` là lớp duy nhất đọc CSV và tạo index. Agent chỉ nhận đúng dữ liệu cần thiết. Các handoff là object JSON, không phải văn bản tự do, nên type/null/order có thể kiểm tra được.

## 4. Luồng xử lý một case

1. Coordinator đọc `claimed_order_id`, kiểm tra policy version và lấy order bundle.
2. Customer Agent tìm các order cùng `customer_unique_id`, loại claimed order.
3. Order & Product, Payment và Delivery Agent phân tích song song về mặt domain; implementation chạy tuần tự để trace ổn định và dễ tái lập.
4. Policy Agent áp dụng priority: canceled → unavailable → late seller → late logistics → valid split → unsupported claim.
5. Coordinator dựng schema, giới hạn array và evidence theo đúng định dạng.
6. Verifier đối chiếu evidence với index CSV, kiểm tra limit, null handling, policy/root cause và status/refund.
7. Output chỉ được ghi sau verification. Nếu bật `--llm-audit`, output đã khóa được gửi đến model để nhận advisory note trong trace.

## 5. Công thức và quyết định dữ liệu

- Timestamp được parse như giá trị UTC kỹ thuật chỉ để lấy hiệu số; không chuyển múi giờ và chuỗi gốc vẫn được giữ nguyên.
- `shipping_limit_at` của mỗi seller là giá trị sớm nhất trong các item của seller đó.
- Tổng tiền dùng toàn bộ row trước khi làm tròn 2 chữ số; `reconciled = abs(difference) <= 0.10`.
- Order không có item dùng `item_total_brl = 0`, `freight_total_brl = 0`; ba trường `expected_total_brl`, `difference_brl`, `reconciled` là `null`.
- Array đầu ra giữ thứ tự CSV, loại trùng theo lần xuất hiện đầu tiên, sau đó mới áp limit.
- Evidence gồm order, item, payment, seller chịu trách nhiệm (nếu có) và policy root cause; mọi evidence đều được kiểm tra tồn tại.

## 6. Model và bảo mật

Model khai báo cố định tại source là Groq `llama-3.1-8b-instant` (8B). Key chỉ đọc từ `GROQ_API_KEY` trong `.env`, `.env` bị ignore và không xuất hiện trong trace/metadata. Chế độ mặc định không gọi mạng; `node src/run.js --llm-audit` mới gọi API.

## 7. Artifact và kiểm chứng

- Chạy pipeline: `node src/run.js`
- Kiểm schema/invariant toàn bộ output: `node src/validate.js`
- Unit test parser, timestamp và policy priority: `node --test tests/*.test.js`
- Trace lượt cuối: `logging/trace.jsonl`
- Metadata lượt cuối: `logging/metadata.json`
- Artifact nộp: `output.zip`, chỉ chứa `EC_001.json` đến `EC_050.json`.
