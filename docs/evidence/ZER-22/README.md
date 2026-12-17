# ZER-22 — Quyết định không giữ claim ưu thế chia vai trò

Ngày đối chiếu: 30/10/2026 (Asia/Saigon); ghi UTC 2026-10-29T17:19:31.142437+00:00.
Base: a593885e15dc474b83590c4dcf1b214395492fcf; branch zer-22-rq2-scope-decision; writer ZD4-CODEX.
[Issue/AC sống](https://linear.app/zero-door/issue/ZER-22/djoi-chung-single-agent-cho-claim-chia-vai-tro) được đọc trong phiên này; snapshot nội dung AC nằm trong bảng dưới, không là bản sao trạng thái board.

## Quyết định và căn cứ

Áp dụng quyết định của Hoàng ngày 28/10/2026: **không giữ RQ2 như một claim kiểm chứng ưu thế chia vai trò; không triển khai hoặc chạy B3/SINGLE_LLM trong đợt SQLi-only**. Giữ kiến trúc Nemesis–Gaia–Hephaestus và mô tả chức năng phối hợp bằng evidence tương ứng. Đây là lựa chọn phạm vi có trước formal run, vì mục tiêu kỹ thuật 31/10/bộ bàn giao 01/11 và ưu tiên Zero-D-Rift; chưa phải dự báo chắc chắn hoàn thành.

Nguồn quyết định hiện hành là [SCOPE primary](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/SCOPE.md), mục “Quyết định hiện hành — SQLi-only, Hoàng xác nhận 28/10/2026”, phần bắt buộc và dòng ZER-22. SCOPE ghi: “Không B3; bỏ claim RQ2 ‘chia vai trò tốt hơn single-agent’”. Live ZER-22 cũng ghi chọn nhánh không giữ claim và chờ review, không tự Done từ đổi scope. Revision/hash nguồn ở [scope.json](scope.json); đường dẫn primary không phải bằng chứng đã xuất bản.

[ZER-8](https://linear.app/zero-door/issue/ZER-8/khoa-cau-hoi-nghien-cuu-va-thiet-ke-djoi-chung) đã đọc lại Done. Thiết kế được nghiệm thu tại merge 250d385c7361cc83e8f3b6364061455949a20899 cho phép bỏ B3 nếu bỏ claim ưu thế nhiều tác tử; quyết định giữ B3 có điều kiện trước đây được thay bằng quyết định 28/10 ở phạm vi này. Không sửa hoặc hồi tố evidence/receipt ZER-8.

## Thời lượng và call budget

Phân bổ thêm cho **nhánh B3 bị loại**: **0 trial, 0 giờ lab, 0 call model, 0 token, 0 USD**. Thời gian soạn/review tài liệu trong phiên không phải thời lượng pilot. Không có pilot B2/B3 mới và không có dữ liệu chứng minh “B3 thua”, “B3 tốn hơn” hoặc một mức tiết kiệm đo được. Lý do loại là ưu tiên/thời hạn do chủ dự án quyết định, không phải kết luận benchmark hoặc số liệu thiếu nguồn lực được đo.

Trần kế hoạch pilot được nghiệm thu trước ở ZER-8 là **tối đa 5 USD API, 2 giờ/phiên, 8 giờ lab tổng**. Đây là trần kế hoạch lịch sử cho pilot, không phải nguồn lực còn dư đã xác minh hoặc quyền chạy mới; không cộng thêm, tái cấp hay phân hết trần đó cho B3. Formal budget/số lặp/thứ tự vẫn chờ pilot và ZER-53. Không có quỹ giờ mới hoặc số dư credit được xác minh trong phiên này.

## AC → kiểm → kết quả đề nghị

| AC sống | Expected / cách kiểm | Actual và verdict kỹ thuật |
| --- | --- | --- |
| AC-01 / R4-T04-S01 | Quyết định giữ RQ2 hay giới hạn claim; có thời lượng/call budget | Quyết định 28/10 chọn loại claim; B3 budget 0 như trên; căn cứ deadline/ưu tiên có nguồn. Đủ nhánh quyết định, chờ review/Hoàng nghiệm thu kết quả. |
| AC-02 / R4-T04-S02 | Giữ RQ2 thì cấu hình SINGLE_LLM cùng điều kiện; không giữ thì đóng bằng quyết định loại claim | Chọn nhánh loại claim. Không build SINGLE_LLM; triển khai/config/so sánh B3 N/A có điều kiện, không ghi PASS triển khai. |
| AC-03 / R4-T04-S03 | Chỉ pilot B2/B3 nếu giữ claim; nếu loại thì nêu phạm vi còn lại | Không phát sinh điều kiện pilot/sub-issue B3. Phạm vi SQLi+C0, B0/B1/B2 và BM theo cam kết/protocol; giới hạn bên dưới. Không chấm pilot B2/B3 là PASS. |

Không sửa AC/status Linear trong gói này. Các nhãn kỹ thuật trên chỉ là đề nghị nghiệm thu tài liệu sau kiểm và review; không tự công bố Done.

## Phạm vi còn lại và câu chữ dùng trong báo cáo

- RQ1 chỉ đánh giá kết quả/đánh đổi của cấu hình LLM B2 so với B1 RULES và B0 trong **SQLi fixture + C0** khi có pilot/formal hợp lệ. B2–B1 thay đổi cả cấu hình xử lý; không cô lập được tác động riêng của việc chia vai trò. Không suy năng lực chẩn đoán nhiều loại sự cố từ một fixture.
- RQ3 giữ guard/schema/timeout/fallback, missing/UNKNOWN, can thiệp thừa, đúng nguồn bị chặn và traffic lành; phân biệt inference, guard, action và postcondition. Fallback/refusal không nhận nhãn quyết định LLM thành công.
- Giữ B0/B1/B2 và BM theo protocol/cam kết, cùng workload/evidence/guard/probe/profile phù hợp đã khóa. Pilot ZER-51, integrated trace ZER-21, formal protocol ZER-53 và formal dataset chưa được nghiệm thu từ tài liệu này.
- Giữ nguyên ngưỡng/KPI và cam kết gốc để đối chiếu. Phần ngoài SQLi được ghi chưa đáp ứng trong phạm vi thu hẹp; quyết định nội bộ không là xác nhận trường đã sửa/miễn thuyết minh. [Bản trích đăng ký](../../handoff/2026-10-17-registration-requirements-excerpt.md) P100/P105/P106/P107/P108 giữ nguyên; phiên này đọc bản trích có attribution, không mở DOCX gốc.

**Câu dùng được:** “Hệ thống tổ chức ba tác tử với chức năng lập kế hoạch, quan sát và lựa chọn hành động có giới hạn. Nghiên cứu hiện tại đánh giá cấu hình này trong phạm vi SQLi và đối chứng được báo cáo; không có đối chứng single-agent B3 nên không kết luận việc chia vai trò tạo ưu thế so với một tác tử.”

**Câu không có bằng chứng để dùng:** “Multi-agent tốt hơn single-agent”, “chia vai trò tăng độ chính xác/giảm chi phí”, hoặc coi B2 thắng B1/B0 là bằng chứng riêng cho RQ2. Không diễn đạt thiếu kiểm chứng thành hai cấu hình tương đương.

Reference nghiên cứu được nối quyết định hiện hành ở đầu, giữ phần thiết kế rộng bên dưới làm nguồn lịch sử. Báo cáo Word/paper tương lai nhận giới hạn này khi làm ZER-26/28/30; chưa tuyên bố các sản phẩm đó đã được sửa hoặc nghiệm thu.

## Kiểm chứng, review và giới hạn phiên

Kiểm trực tiếp nguồn quyết định, AC và prerequisite, hash/revision, bảo toàn dirty và diff whitespace; review tính nhất quán claim/budget/nhánh điều kiện. Không có thay đổi hành vi sản phẩm: product test, build, browser, CI và merge **N/A cho nghiệm thu tài liệu**, không phải các kiểm đã PASS. Không tạo test chỉ lặp nội dung văn bản.

Kết quả kiểm ở [verification.json](verification.json), review ở [independent-review.md](independent-review.md). Không runtime, inference, model/cloud cost, deploy hoặc thay dataset; không đóng G3/G4, không công bố KPI hay integrated loop đã đạt. Git publication/Linear closure cần quyền riêng nếu Hoàng muốn thực hiện; issue tài liệu có thể nghiệm thu theo WORKFLOW, không bắt một lượt lab hoặc PR chỉ để có checkpoint.

## Nghiệm thu và đóng issue — 30/10/2026

Hoàng đã nghiệm thu gói sau review độc lập READY và cấp quyền chuyển riêng ZER-22 sang Done. Linear read-back xác nhận Done/AC01–03 checked lúc completedAt UTC 2026-10-29T17:25:49.733Z. Đóng theo nhánh không giữ claim có sẵn trong AC; không ghi B3 implementation/pilot đã PASS. Description issue giữ quyết định, budget, AC và giới hạn để chia sẻ; artifact hiện còn local, chưa Git publication. Mọi nhãn chờ nghiệm thu/quyền ở các checkpoint phía trên là lịch sử trước xác nhận này. Không thêm model/lab/chi phí, không sửa issue khác hoặc nghiệm thu G3/G4/KPI.
