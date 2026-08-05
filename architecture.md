# Multi-Agent E-commerce Dispute Resolution Architecture

## 1. Sơ đồ Kiến trúc Hệ thống (System Architecture Diagram)

```mermaid
graph TD
    Input[Input Case JSON: EC_001..EC_050] --> Coordinator[Coordinator Agent]
    
    subgraph Data Domain Agents (Python Data Engine)
        Coordinator --> DeliveryAgent[Delivery Agent]
        Coordinator --> PaymentAgent[Payment Agent]
        Coordinator --> CustProdAgent[Customer & Product Agent]
        
        DataLoader[(Olist CSV Datasets)]
        DeliveryAgent <--> DataLoader
        PaymentAgent <--> DataLoader
        CustProdAgent <--> DataLoader
    end

    subgraph Decision & Policy Engine
        DeliveryAgent --> Handoff1[Delivery Analysis Context]
        PaymentAgent --> Handoff2[Payment Reconciliation Context]
        CustProdAgent --> Handoff3[Customer & Product Context]
        
        Handoff1 --> PolicyAgent[Policy Agent EC_POLICY_V2 / Qwen 2.5 7B]
        Handoff2 --> PolicyAgent
        Handoff3 --> PolicyAgent
    end

    subgraph Quality Assurance & Verification
        PolicyAgent --> VerifierAgent[Verifier Agent]
        VerifierAgent --> HardConstraints[Schema & Array Limits Validation]
        HardConstraints --> OutputJSON[Output JSON: output/EC_xxx.json]
        HardConstraints --> TraceLog[Trace Log: trace.jsonl]
    end
```

---

## 2. Vai trò và Trách nhiệm của các Agent (Agent Roles & Responsibilities)

### 🔹 Coordinator Agent (`src/coordinator.py`)
- **Vai trò:** Trụ cột điều phối hệ thống.
- **Nhiệm vụ:** Nhận `case_id` và `claimed_order_id`, gọi lần lượt các Data Domain Agent để thu thập bằng chứng, sau đó chuyển giao (handoff) gói thông tin sang Policy Agent để ra quyết định và ghi log `trace.jsonl`.

### 🔹 Delivery Agent (`src/agents/delivery_agent.py`)
- **Vai trò:** Phân tích thời gian và tiến độ giao hàng.
- **Nhiệm vụ:**
  - Tính `delivery_variance_hours` giữa thời gian giao thực tế (`delivered_at`) và thời gian dự kiến (`estimated_delivery_at`).
  - Phân tích hạn chót bàn giao của từng người bán (`shipping_limit_at`) so với thời gian bàn giao cho bên vận chuyển (`carrier_handoff_at`) để xác định `late_handoff`.

### 🔹 Payment Agent (`src/agents/payment_agent.py`)
- **Vai trò:** Đối soát hạch toán tài chính.
- **Nhiệm vụ:**
  - Tính tổng giá trị sản phẩm (`item_total_brl`), phí vận chuyển (`freight_total_brl`), tổng tiền kỳ vọng (`expected_total_brl`) và tổng tiền đã thanh toán (`payment_total_brl`).
  - Xác định cờ đối soát `reconciled` (chấp nhận sai số $\le 0.10$ BRL).
  - Xử lý các đơn không có sản phẩm (gán `null` cho các trường tài chính).

### 🔹 Customer & Product Agent (`src/agents/customer_product_agent.py`)
- **Vai trò:** Thu thập bối cảnh khách hàng và thông tin sản phẩm.
- **Nhiệm vụ:** Tra cứu `customer_unique_id`, các đơn hàng lặp lại (`related_order_ids`), danh mục sản phẩm giữ nguyên giá trị gốc trong `products.product_category_name` (`category_names`) — không dùng bản dịch tiếng Anh, vì giá trị xuất ra phải tồn tại nguyên văn trong nguồn.

### 🔹 Policy Agent (`src/agents/policy_agent.py`)
- **Vai trò:** Áp dụng bộ quy tắc `EC_POLICY_V2`; mô hình Qwen 2.5 7B (OpenRouter) sinh phần diễn giải quyết định, mọi con số và phân loại do luật tất định quyết.
- **Nhiệm vụ:**
  - Phân loại `primary_issue` theo thứ tự ưu tiên nghiệp vụ.
  - Áp dụng danh sách `secondary_issues` theo thứ tự quy định.
  - Xác định bên chịu trách nhiệm (`responsible_parties`), số tiền hoàn (`recommended_refund_brl`), các hành động giải quyết (`resolution_actions`) và xây dựng danh sách `evidence_ids`.

### 踏 Verifier Agent (`src/agents/verifier_agent.py`)
- **Vai trò:** Kiểm định chất lượng và kiểm soát ràng buộc cứng.
- **Nhiệm vụ:** Ép giới hạn mảng (max limits), kiểm tra tính hợp lệ của `confidence` và `case_status`, bảo vệ định dạng output JSON trước khi lưu.

---

## 3. Luồng Chuyển giao Thông tin (Handoff Flow)

1. **Step 1:** `Coordinator` đọc `claimed_order_id` từ `input/input/EC_xxx.json`.
2. **Step 2:** `Coordinator` kích hoạt song song `DeliveryAgent`, `PaymentAgent`, `CustomerProductAgent` để lấy thông tin từ `data/`.
3. **Step 3:** Gói thông tin tổng hợp được Handoff tới `PolicyAgent`.
4. **Step 4:** `PolicyAgent` trả về đánh giá quyết định, đưa qua `VerifierAgent` để validate schema.
5. **Step 5:** `Coordinator` ghi kết quả ra `output/EC_xxx.json` và log lại vào `trace.jsonl`.
