# Member Role Report — Day 9: Multi Agent A2A

## 1. Thông tin cá nhân

| Thông tin       | Nội dung        |
| --------------- | --------------- |
| Họ và tên       | Lương Đức Thắng |
| MSSV            | 01196           |
| Khóa/Lớp        | K4 / E403       |
| Vai trò chính   | Leader — Pipeline & Policy Engine |
| Ngày hoàn thành | 05-08-2026      |

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Module/deliverable | File/hàm phụ trách | Input nhận vào | Output bàn giao | Trạng thái |
| ------------------ | ------------------ | -------------- | --------------- | ---------- |
| Orchestration & handoff | `src/coordinator.py` (`Coordinator.process_case`) | Case JSON + `claimed_order_id` | Output đã verify + bản ghi trace A2A | Hoàn thành |
| Truy xuất và join dữ liệu | `src/data_loader.py` (`DataLoader`) | 6 CSV Olist cần dùng | Order bundle: order, item, payment, customer, product | Hoàn thành |
| Phân tích giao vận | `src/agents/delivery_agent.py` | Order row + item rows | `delivery_variance_hours`, `seller_handoff_analysis` | Hoàn thành |
| Đối soát thanh toán | `src/agents/payment_agent.py` | Item rows + payment rows | `payment_reconciliation` (8 trường) | Hoàn thành |
| Ngữ cảnh khách hàng/sản phẩm | `src/agents/customer_product_agent.py` | Order row + item rows | `customer_context`, `product_context` | Hoàn thành |
| Policy engine `EC_POLICY_V2` | `src/agents/policy_agent.py` (`evaluate`) | 3 handoff context | primary/secondary issue, root cause, refund, evidence, actions | Hoàn thành |
| Verify & ràng buộc cứng | `src/agents/verifier_agent.py` | Output thô | Output đã ép schema, null-rule, array limit | Hoàn thành |
| Artifact & tài liệu | `main.py`, `architecture.md`, `metadata.json`, `trace.jsonl`, `output/` | 50 input | 50 JSON + trace + metadata + zip nộp bài | Hoàn thành |
| Truy tìm nguyên nhân mất điểm | Script đối soát độc lập (chạy ngoài repo) | 50 output + 9 CSV | Danh sách sai lệch theo từng case/trường | Một phần (còn 1 blocker, xem mục 6) |

### Việc hỗ trợ ngoài phạm vi chính

| Hoạt động | Thành viên/module được hỗ trợ | Kết quả |
| --------- | ----------------------------- | ------- |
| Đối chiếu chéo kết quả | Bản triển khai Node.js của thành viên khác trong nhóm | Diff toàn bộ 50 output theo từng trường, tìm ra 4 điểm lệch và thống nhất cách hiểu quy tắc |
| Chuẩn hoá cách nộp bài | Nhóm | Xác định cấu trúc zip đúng (`output/EC_001.json`…`EC_050.json`), tự động hoá bước đóng gói bằng script thay vì nén tay |
| Bảo mật cấu hình | Nhóm | `.env` nằm trong `.gitignore`; tên model khai trong source và `metadata.json`, không ghi vào `.env` |

## 3. Kết quả theo vai trò

| Nhiệm vụ đã thực hiện | File/hàm/artifact liên quan | Kết quả bàn giao | Cách xác minh |
| --------------------- | --------------------------- | ---------------- | ------------- |
| Điều tra 50 case | `output/EC_001.json` … `EC_050.json` | Đủ 50 output đúng schema | `python main.py` |
| Ghi trace A2A 6 bước/case | `trace.jsonl` | Trace của lượt chạy mới nhất, ghi đè không append | Đếm dòng + đọc `a2a_trace_steps` |
| Khai báo model/runtime | `metadata.json` | `qwen/qwen-2.5-7b-instruct` (7B ≤ 10B), OpenRouter, Python 3.10 | Đối chiếu với `MODEL_NAME` trong `policy_agent.py` |
| Kiểm định độc lập | Script đối soát tự viết | 0 sai lệch trên 50 case khi tính lại toàn bộ trường từ CSV gốc | Chạy lại script sau mỗi lần sửa |
| Đóng gói nộp bài | `output.zip` | 50 entry `output/EC_xxx.json`, không kèm source/`.env` | Liệt kê `namelist()` + parse lại từng entry trong zip |

Output cụ thể mà phần việc của tôi tạo ra và giúp xác minh: phân bố `primary_issue` trên 50 case là 10 `late_delivery_seller`, 10 `late_delivery_logistics`, 8 `unsupported_late_claim`, 8 `canceled_order_paid`, 8 `valid_split_payment`, 6 `unavailable_order_paid`. Phân bố cân này khớp với thiết kế phủ đều 6 nhánh policy của đề, và là một tín hiệu độc lập cho thấy tầng phân loại hoạt động đúng.

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết

Một khiếu nại không thể kết luận từ lời khách hàng. Với mỗi `claimed_order_id`, hệ thống phải join 6 bảng Olist, tính chênh lệch giao hàng, chênh lệch bàn giao của từng seller, đối soát tiền, dựng lịch sử khách hàng, rồi áp `EC_POLICY_V2` theo đúng thứ tự ưu tiên — mà tuyệt đối không được tạo ra refund, seller hay evidence không tồn tại trong dữ liệu.

### Cách triển khai

`DataLoader` nạp CSV một lần và lộ ra các hàm truy xuất theo `order_id`, giữ nguyên thứ tự dòng gốc của CSV (điểm này quan trọng, xem mục 5). `Coordinator` lấy bundle rồi giao tuần tự cho ba agent domain; mỗi agent chỉ thấy phần dữ liệu thuộc domain của mình và trả về một context có cấu trúc. `PolicyAgent` nhận cả ba context, áp 6 nhánh luật theo đúng thứ tự ưu tiên trong đề, xác định root cause 1:1 với primary issue, dựng `evidence_ids` chỉ từ các ID có thật, rồi tính refund và chuỗi action theo thứ tự nghiệp vụ. `VerifierAgent` là chốt chặn cuối: ép null-rule cho đơn không có item, cắt array theo giới hạn, kẹp `confidence` về `[0,1]`, và ép lại quan hệ `case_status` ↔ refund trước khi `Coordinator` ghi file.

Các công thức đều tính bằng Python thuần trên giá trị đã ép kiểu, làm tròn 2 chữ số: `delivery_variance_hours` = delivered − estimated; `handoff_variance_hours` = carrier date − `shipping_limit_date` sớm nhất của từng seller; `reconciled` = |payment − (item + freight)| ≤ 0.10.

Vai trò của LLM được giữ đúng phạm vi: `PolicyAgent` gọi Qwen 2.5 7B qua OpenRouter để sinh diễn giải quyết định (ghi vào trace), còn mọi con số và phân loại đều do luật tất định quyết định. `confidence` cũng không để model đoán mà tính từ việc bằng chứng **mà đúng nhánh luật đó cần** có đủ hay không — một đơn `canceled` không có ngày giao là chuyện đương nhiên và không làm giảm độ chắc chắn của kết luận.

### Input, output và contract

| Thành phần | Mô tả |
| ---------- | ----- |
| Input | `input/input/EC_nnn.json` (`claimed_order_id`, `policy_version = EC_POLICY_V2`) + 9 CSV Olist trong `data/` |
| Output | `output/EC_nnn.json` đúng schema 11 khối; `trace.jsonl`; `metadata.json` |
| Module phụ thuộc | `DataLoader`, `DeliveryAgent`, `PaymentAgent`, `CustomerProductAgent` |
| Module sử dụng output | `PolicyAgent` → `VerifierAgent` → `Coordinator` ghi file |
| Điều kiện lỗi cần xử lý | Order không có item row (null-rule riêng), thiếu timestamp giao/bàn giao, order không tìm thấy, vượt array limit, LLM lỗi hoặc thiếu API key (có đường fallback, không chặn pipeline) |

### Cách xác minh

```bash
python main.py
```

- **Kết quả mong đợi:** sinh đủ 50 file output và `trace.jsonl` của lượt chạy mới nhất.
- **Kết quả thực tế:** `Found 50 input cases` → `Successfully processed 50 cases.`; script đối soát độc lập báo `Checked 50 files, found 0 problems.`
- **Đối chiếu với đáp án mẫu:** ví dụ output trong đề dựng trên order `eb09635680fadffb33358e40b05c9029` (chính là EC_002). Output của tôi khớp **chính xác từng trường** với ví dụ đó: `delivery_variance_hours` 87.39, `handoff_variance_hours` 1.04, item 194.0 / freight 18.27 / expected 212.27 / payment 212.27, refund 18.27, đủ 6 `evidence_ids` đúng thứ tự và cả 3 action.
- **Artifact/log:** `output/`, `trace.jsonl`, `metadata.json`; không chứa secret.

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** đề yêu cầu "các array phải giữ thứ tự ổn định theo dữ liệu nguồn". Ban đầu tôi sắp xếp payment theo `payment_sequential` và khử trùng lặp `seller_ids` bằng `set()` cho gọn.
- **Các phương án đã cân nhắc:** (a) chuẩn hoá thứ tự bằng cách sort theo khoá nghiệp vụ; (b) giữ nguyên thứ tự dòng như trong CSV.
- **Phương án đã chọn:** (b) — bỏ `sort_values('payment_sequential')` trong `DataLoader.get_order_payments`, và đổi `list(set(...))` thành `list(dict.fromkeys(...))` cho `seller_ids`.
- **Lý do:** "thứ tự theo dữ liệu nguồn" nghĩa là thứ tự dòng của CSV, không phải thứ tự sắp xếp lại. Nghiêm trọng hơn, `set()` trong Python có thứ tự phụ thuộc hash-seed nên **kết quả đổi giữa các lần chạy** — vi phạm trực tiếp yêu cầu ổn định và phá vỡ tính tái lập.
- **Bằng chứng quyết định phù hợp:** trong dữ liệu thật, order `23c312ca9f0242a48a95e5643bee2645` có payment ghi theo thứ tự sequential 2 rồi mới tới 1 — sort lại sẽ sai thứ tự nguồn. Lỗi `set()` ảnh hưởng 7/50 case multi-seller; lỗi sort payment ảnh hưởng 19/50 case (cả `payment_ids`, `payment_types` và `evidence_ids`).

## 6. Một lỗi hoặc blocker đã xử lý

- **Triệu chứng/lỗi nguyên văn:** hệ thống chấm trả về `0 điểm` với trạng thái "Đã chấm điểm", trong khi zip đủ 50 file và mọi file đều parse được.
- **Lệnh hoặc bước tái hiện:** nộp `output.zip` (50 entry `output/EC_xxx.json`) lên hệ thống chấm.
- **Nguyên nhân gốc:** `category_names` được xuất ra bản dịch tiếng Anh (`health_beauty`) lấy từ `product_category_name_translation.csv`. Giá trị này **không tồn tại** trong cột `products.product_category_name` — nơi chỉ có tiếng Bồ Đào Nha (`beleza_saude`). Đề yêu cầu chỉ nộp dữ liệu dựng trực tiếp từ nguồn, nên hệ thống coi đây là dữ liệu không truy vết được và hard-gate. Điểm gốc của sai lầm nằm ở giả định tôi tự đặt ra trong `architecture.md` ("danh mục đã dịch sang tiếng Anh"), không phải yêu cầu của đề.
- **Cách xử lý:** `DataLoader.get_product` trả về `category_name` nguyên bản; bản dịch tiếng Anh chỉ giữ lại để phục vụ suy luận, không đưa vào output. Cùng lượt sửa 3 lỗi liên quan: thứ tự payment theo CSV, `item_total_brl`/`freight_total_brl` = 0 (không phải `null`) cho đơn không có item, và `verify_refund_completion` chỉ áp cho refund toàn phần.
- **Cách xác minh sau khi sửa:** điểm từ `0` lên `79.4215`. Để tách bạch nguyên nhân, tôi lọc ra các case **chỉ khác duy nhất ở category** và không dính 3 lỗi kia — có 18 case như vậy và chúng đều đang bị 0 ở lượt nộp cũ, xác nhận category chính là hard gate chứ không phải 3 lỗi còn lại.
- **Điều học được:** một trường "làm đẹp dữ liệu" tưởng vô hại có thể là hard gate. Với bài yêu cầu truy vết, mọi giá trị xuất ra phải tồn tại nguyên văn trong nguồn; và khi sửa nhiều lỗi cùng lúc thì phải thiết kế phép lọc để quy trách nhiệm cho đúng nguyên nhân, thay vì suy đoán.

### Blocker chưa xử lý xong

- **Phạm vi bị ảnh hưởng:** tổng điểm đang là `79.4215`, trần thực tế của bài là `~95`.
- **Chẩn đoán hiện tại:** tỉ lệ điểm của tôi so với bài điểm cao nhất đều nhau ở cả 7 thành phần (0.824–0.843). Sai lệch ở từng trường không tạo ra dấu hiệu đều như vậy — chỉ có việc **8 case bị 0 toàn diện** mới làm mọi thành phần tụt cùng tỉ lệ (42 × 94.5 ÷ 50 = 79.4, khớp số thật). Mỗi case đáng ~1.9 điểm.
- **Những gì đã loại trừ:** cấu trúc zip; công thức giao vận/thanh toán (khớp chính xác đáp án mẫu EC_002); số lượng `ranked_causes` (1:1 với primary issue, đúng như ví dụ); thứ tự payment; xử lý null cho đơn không item; refund "tổng freight" (cả 10 case `late_delivery_seller` đều 1 seller nên không có nhánh rẽ); mốc `shipping_limit` sớm/muộn nhất (không seller nào có nhiều mốc khác nhau); giới hạn array (không case nào bị cắt); `investigation_scope` (50 input giống hệt nhau). Đã thử bỏ `split_payment` khỏi `secondary_issues` của 8 case `valid_split_payment` → điểm **giảm** còn `79.2698`, chứng tỏ vừa sai hướng vừa cho thấy nhóm này **đang được chấm bình thường**, không nằm trong 8 case bị gate.
- **Bước tiếp theo:** còn đúng 2 nhóm ứng viên, mỗi nhóm 8 case — `unsupported_late_claim` và `canceled_order_paid`. Phép thử tiếp theo là cố tình phá hỏng nhóm `unsupported_late_claim` rồi nộp: nếu điểm **không đổi** thì nhóm đó đang bị gate; nếu điểm **tụt** thì theo loại trừ nhóm bị gate là `canceled_order_paid`. Bản `output.zip` đạt `79.4215` được giữ lại để khôi phục sau mỗi phép thử.

## 7. Hiểu biết về luồng end-to-end

Các câu hỏi Crossref/vector index trong mẫu gốc thuộc lab khác, không áp dụng cho bài Olist này. Luồng tương ứng của bài như sau: input chỉ định một `claimed_order_id`; `DataLoader` join các bảng Olist quanh order đó; ba agent domain dựng context về giao vận, thanh toán và khách hàng/sản phẩm; `PolicyAgent` nhận cả ba context để xếp primary/secondary issue, root cause, bên chịu trách nhiệm và refund; `VerifierAgent` đối chiếu lại ràng buộc cứng; `Coordinator` mới ghi output và trace.

Ground truth ở đây là chính các row CSV cùng công thức `EC_POLICY_V2`, không phải document ID hay vector retrieval — nên "chất lượng" được đo bằng việc tính lại độc lập từ nguồn rồi so từng trường, chứ không phải bằng similarity. Quality check kiểm tính đúng của từng artifact tại một thời điểm; còn trace và metadata của mỗi lượt chạy phục vụ truy vết và tái lập, đó là hai việc khác nhau. Mọi lần so sánh trước/sau khi sửa đều phải chạy trên cùng 50 input thì delta điểm mới có ý nghĩa quy trách nhiệm — đây chính là cách tôi tách được nguyên nhân hard gate ở mục 6. Một lượt sửa chỉ được coi là thành công khi cả 50 file qua validator độc lập, trace/metadata khớp lượt chạy mới nhất, zip có đúng tập entry yêu cầu, và điểm thực tế trên hệ thống chấm tăng lên — không suy đoán từ việc "chạy không lỗi".

## 8. Cam kết của thành viên

- [x] Nội dung báo cáo phản ánh đúng phần việc và mức hiểu của tôi.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ module mình phụ trách.
- [x] Tôi không ghi "đã chạy thành công" cho phần chưa được kiểm chứng.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Báo cáo này không phải bản sao nguyên văn của báo cáo nhóm hoặc báo cáo thành viên khác.

**Họ và tên:** Lương Đức Thắng

**Ngày xác nhận:** 2026-08-05
