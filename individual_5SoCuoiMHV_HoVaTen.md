# Member Role Report — Day 9: Multi Agent A2A

## 1. Thông tin cá nhân

| Thông tin | Nội dung |
| --- | --- |
| Họ và tên | `[CẦN ĐIỀN HỌ VÀ TÊN]` |
| MSSV | `[CẦN ĐIỀN MSSV]` |
| Khóa/Lớp | K4 |
| Vai trò chính | Multi-Agent Pipeline & Verification Engineer |
| Ngày hoàn thành | 2026-08-05 |

Hai trường nhận diện cá nhân được giữ trống có chủ đích vì không có trong đề bài; cần đổi tên file theo 5 số cuối MSSV và họ tên trước khi nộp nếu giảng viên yêu cầu.

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Module/deliverable | File/hàm phụ trách | Input nhận vào | Output bàn giao | Trạng thái |
| --- | --- | --- | --- | --- |
| Orchestration và handoff | `src/agents/coordinator_agent.js` | Case JSON + order bundle | Output case đã xác minh | Hoàn thành |
| Policy và tính toán domain | `src/agents/*_agent.js` | Các row CSV theo domain | Handoff có cấu trúc | Hoàn thành |
| Data access | `src/data_repository.js`, `src/lib/csv.js` | 6 CSV Olist cần thiết | Index/order bundle | Hoàn thành |
| Verification và test | `src/agents/verifier_agent.js`, `src/validate.js`, `tests/` | Input + output + index CSV | Kết quả validation 50/50 | Hoàn thành |
| Artifact và audit | `output/`, `logging/`, `output.zip` | 50 input | 50 JSON, trace, metadata, zip | Hoàn thành |

### Việc hỗ trợ ngoài phạm vi chính

| Hoạt động | Thành viên/module được hỗ trợ | Kết quả |
| --- | --- | --- |
| Tài liệu hóa | Nhóm tích hợp/nộp bài | Hoàn thiện `README.md` và `architecture.md` với lệnh tái lập |
| Bảo mật cấu hình | Nhóm vận hành | `.env` bị ignore, có `.env.example`, không log secret |

## 3. Kết quả theo vai trò

| Nhiệm vụ đã thực hiện | File/hàm/artifact liên quan | Kết quả bàn giao | Cách xác minh |
| --- | --- | --- | --- |
| Điều tra toàn bộ case | `output/EC_001.json` … `EC_050.json` | Đủ 50 output theo schema | `node src/validate.js` |
| Ghi trace A2A | `logging/trace.jsonl` | 400 event của lượt chạy mới nhất | Đếm số dòng trace |
| Tổng hợp runtime/model | `logging/metadata.json` | Model 8B, record count, phân bố issue | Đọc metadata JSON |
| Đóng gói bài nộp | `output.zip` | Chỉ chứa 50 JSON | Liệt kê entry trong zip |

Output cụ thể: 50 case được xác minh; phân bố gồm 8 `unsupported_late_claim`, 10 `late_delivery_seller`, 10 `late_delivery_logistics`, 8 `canceled_order_paid`, 8 `valid_split_payment`, 6 `unavailable_order_paid`.

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết

Một complaint không đủ để kết luận. Pipeline phải join order với customer, item, seller, product và payment; tính chênh lệch delivery/handoff/payment; sau đó áp policy theo priority mà không tạo ra refund, tracking hay evidence không tồn tại.

### Cách triển khai

`DataRepository` parse CSV có hỗ trợ quoted comma/newline và tạo index một-nhiều. Coordinator lấy một bundle rồi giao cho bốn agent domain. Policy Agent chỉ nhận các handoff đã chuẩn hóa và áp `EC_POLICY_V2` theo thứ tự. Verifier đối chiếu evidence trực tiếp với repository, kiểm tra array limit, null handling, taxonomy, root cause và quan hệ status/refund trước khi Coordinator ghi file.

Số tiền được cộng trên toàn bộ row rồi làm tròn hai chữ số. Delivery variance là delivered customer trừ estimated; handoff variance là carrier date trừ shipping limit sớm nhất của từng seller. Lịch sử dùng `customer_unique_id`, không dùng `customer_id` và luôn loại claimed order.

### Input, output và contract

| Thành phần | Mô tả |
| --- | --- |
| Input | `input/EC_nnn.json`, `policy_version = EC_POLICY_V2`, 6 CSV Olist |
| Output | Một JSON đúng schema cho mỗi input; trace JSONL và metadata JSON |
| Module phụ thuộc | `DataRepository`, các domain agent, `PolicyAgent` |
| Module sử dụng output | `VerifierAgent`, CLI đóng gói/chấm điểm |
| Điều kiện lỗi cần xử lý | Thiếu order/customer/seller, numeric lỗi, policy không khớp, evidence giả, vượt limit, no-item null handling |

### Cách xác minh

```bash
node --test tests/*.test.js
node src/run.js
node src/validate.js
```

- **Kết quả mong đợi:** unit test pass, xử lý và xác minh đúng 50 case.
- **Kết quả thực tế:** 3/3 unit test pass; `Processed and verified 50 cases`; `Validation passed for 50 output files`.
- **Artifact/log:** `output/`, `logging/trace.jsonl`, `logging/metadata.json`; không chứa secret.

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** LLM có thể diễn giải tốt nhưng phép join, tiền và evidence cần chính xác tuyệt đối.
- **Các phương án đã cân nhắc:** cho một LLM sinh toàn bộ JSON; hoặc dùng agent deterministic theo domain và LLM audit tùy chọn.
- **Phương án đã chọn:** domain agent + policy/verifier deterministic; model 8B chỉ audit output đã khóa.
- **Lý do:** tái lập được, không cần key để chạy, giảm hallucination, dễ truy vết và vẫn thể hiện handoff multi-agent thật.
- **Bằng chứng quyết định phù hợp:** 50/50 case qua verifier, evidence chỉ thuộc các tập ID dựng trực tiếp từ CSV, kết quả không đổi khi không có API key.

## 6. Một lỗi hoặc blocker đã xử lý

- **Triệu chứng/lỗi nguyên văn:** `python : The term 'python' is not recognized as the name of a cmdlet...`
- **Lệnh hoặc bước tái hiện:** chạy kiểm tra dữ liệu với `python -` trong PowerShell.
- **Nguyên nhân gốc:** runtime hiện tại không cài/không expose Python trong `PATH`.
- **Cách xử lý:** triển khai toàn bộ pipeline bằng Node.js standard library, gồm cả CSV parser RFC-4180-style; không thêm dependency.
- **Cách xác minh sau khi sửa:** `node --test tests/*.test.js`, `node src/run.js`, `node src/validate.js` đều exit code 0.
- **Điều học được:** kiểm tra runtime sớm và giảm dependency giúp pipeline dễ tái lập trong môi trường thi.

## 7. Hiểu biết về luồng end-to-end

Các câu hỏi Crossref/vector index trong mẫu gốc không thuộc bài Olist này. Luồng tương ứng của bài là: input chỉ định order; repository join CSV; bốn agent tạo context; policy xếp issue/root cause và refund; verifier đối chiếu lại dữ liệu; coordinator mới ghi output và trace. Ground truth để kiểm chất lượng là chính các row Olist cùng công thức `EC_POLICY_V2`, không phải document ID hay vector retrieval. Quality check kiểm correctness của từng artifact; metadata/trace của mỗi lượt chạy giúp theo dõi freshness và reproducibility. Mọi lần baseline hoặc sửa lỗi phải dùng cùng 50 input để so sánh công bằng. Repair chỉ thành công khi 50 file đều qua validator, trace/metadata khớp lượt chạy và zip có đúng tập entry yêu cầu.

## 8. Cam kết của thành viên

- [x] Nội dung báo cáo phản ánh đúng phần việc và mức hiểu của tôi.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ module mình phụ trách.
- [x] Tôi không ghi “đã chạy thành công” cho phần chưa được kiểm chứng.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo này không phải bản sao nguyên văn của báo cáo nhóm hoặc báo cáo thành viên khác.

**Họ và tên:** `[CẦN ĐIỀN HỌ VÀ TÊN]`

**Ngày xác nhận:** 2026-08-05
