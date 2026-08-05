# Kiến trúc hệ thống multi-agent

```mermaid
flowchart TD
    I[Case input] --> C[Coordinator Agent]
    C --> CA[Customer Agent]
    C --> OA[Order Product Agent]
    C --> PA[Payment Agent]
    C --> DA[Delivery Agent]
    CA --> PO[Policy Agent]
    OA --> PO
    PA --> PO
    DA --> PO
    PO --> V[Verifier Agent]
    V --> G[Google Advisory Agent]
    G --> O[Output JSON]
    C --> T[trace.jsonl]
```

## Vai trò

| Agent | Quyền đọc | Handoff |
|---|---|---|
| Coordinator | Input case | Điều phối, ghép `CaseOutput`, ghi output |
| Customer Agent | Orders, customers | `customer_unique_id`, related orders |
| Order Product Agent | Orders, items, products | Items, sellers, products, categories |
| Payment Agent | Items, payments | Tổng item, freight, payment và đối soát |
| Delivery Agent | Orders, items | Delivery variance và seller handoff |
| Policy Agent | Handoff từ domain agents | Issue, responsibility, refund, actions |
| Verifier Agent | Output và repository | Xác nhận schema, ID, giới hạn và trạng thái |
| Google Advisory Agent | Output đã verify | Nhận xét ngắn; không sửa facts hoặc số tiền |

## Luồng handoff

Coordinator nhận `claimed_order_id`, gọi bốn domain agents và ghi mỗi handoff vào `trace.jsonl`. Policy Agent áp dụng `EC_POLICY_V2` theo thứ tự ưu tiên. Coordinator dựng output, Verifier kiểm tra trước khi ghi file. Google Advisory Agent chạy cuối cùng và chỉ tạo nhận xét trace; output chấm điểm luôn đến từ phép tính deterministic.

## Data contract

Input được parse bằng Pydantic. CSV được load một lần bằng Polars. Mỗi agent trả Pydantic model bất biến. Không truyền raw CSV hoặc text tự do giữa agents.

## Model

Google AI model `gemini-3-flash-preview`. Google không công bố parameter size, vì vậy cần xác nhận với giảng viên nếu điều kiện `≤10B` được kiểm tra nghiêm. API key đọc từ `GOOGLE_API_KEY`. Khi chưa có key, pipeline vẫn chạy deterministic và bỏ qua advisory.

## Artifact

- `output/EC_001.json` đến `output/EC_050.json`: kết quả cuối.
- `trace.jsonl`: lượt chạy mới nhất, truncate trước khi chạy.
- `metadata.json`: model, framework, runtime và số case.

## Chạy

```bash
uv sync
cp .env.example .env
uv run olist-agents run
```

Chạy một case:

```bash
uv run olist-agents run --case EC_001
```
