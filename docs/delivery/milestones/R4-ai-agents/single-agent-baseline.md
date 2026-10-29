# Issue — Đối chứng single-agent cho claim chia vai trò

[Milestone R4](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R4-ai-agents/README.md) · [Checkpoint](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/NOW.md)

**Issue Linear:** [ZER-22](https://linear.app/zero-door/issue/ZER-22/djoi-chung-single-agent-cho-claim-chia-vai-tro). Nguồn đối chiếu: `R4-T04`. Ghi chú này giữ yêu cầu kỹ thuật và bàn giao; AC/trạng thái/lịch hiện hành đọc issue Linear.

## Phạm vi kỹ thuật

Chưa mở bước sửa mã. Khi giao bước cụ thể, ghi danh sách đường dẫn được sửa (kể cả test/probe/schema), owner và base HEAD trong mục Phạm vi phiên này. Bản kế hoạch không tự cấp quyền sửa mọi file liên quan.

## Đầu ra và cách chia issue

| Nguồn | Đầu ra / bước nghiệm thu | Liên kết Linear / checklist |
| --- | --- | --- |
| R4-T04-S01 | Xác nhận giữ RQ2 hay giới hạn claim theo budget pilot. | AC của [ZER-22](https://linear.app/zero-door/issue/ZER-22/djoi-chung-single-agent-cho-claim-chia-vai-tro) |
| R4-T04-S02 | Nếu giữ RQ2, cấu hình SINGLE_LLM gộp phân tích và chọn action. | AC của [ZER-22](https://linear.app/zero-door/issue/ZER-22/djoi-chung-single-agent-cho-claim-chia-vai-tro) |
| R4-T04-S03 | Nếu giữ RQ2, pilot B2/B3 sau khi R4-T02-S02 hoàn tất, trên cùng case và kiểm tra dữ liệu. | Chưa tách; chỉ tạo khi điều kiện phát sinh |

## Yêu cầu kiểm chứng từ kế hoạch nguồn

### R4-T04-S01

Quyết định ghi rõ thời lượng/call budget; không đủ nguồn lực thì bỏ claim ưu thế chia vai trò.

### R4-T04-S02

Cùng model/evidence/tools/guard với B2; harness tấn công giống nhau. Không giữ claim thì đóng bằng quyết định loại claim.

### R4-T04-S03

Trace/cost/action/recovery đối chiếu; nếu B3 chưa chạy thì chưa đủ bằng chứng claim RQ2. Nếu loại claim, ghi rõ phạm vi còn lại.

## Phụ thuộc cần đối chiếu

[R0-T04](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R0-foundations/research-questions.md), [R4-T01-S01](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R4-ai-agents/llm-adapter-and-nemesis.md) (mục nguồn trong ghi chú), [R3-T03](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R3-recovery/consumer-and-controller.md).

Đây là prerequisite candidate; đọc contract/evidence trước khi tạo relation, không chặn theo thứ tự thư mục.

## Bàn giao kỹ thuật

Chưa có bàn giao thực thi mới. Khi thực hiện, ghi issue Linear và thời điểm đọc AC, HEAD/dirty, phạm vi file/thao tác, kiểm tra/kết quả, evidence, giới hạn và bước tiếp theo. Theo [WORKFLOW](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/WORKFLOW.md); trạng thái, lịch và phân công cập nhật trên Linear.


## Phạm vi phiên và bàn giao ZER-22 — 30/10/2026

Outcome: review và cụ thể hóa nhánh **không giữ claim RQ2**, theo quyết định Hoàng 28/10 và AC sống đọc ngày 30/10 qua linear_zero_door; ZER-8 đã đọc lại Done. Writer ZD4-CODEX, checkout C:/Users/ACER/.codex/worktrees/zer-46-publication/zero_door; HEAD/base a593885e15dc474b83590c4dcf1b214395492fcf, branch zer-22-rq2-scope-decision. HEAD cũ 26d8c2926fc4042111d3823a8c0b148216b110fb có cùng tree với base; staged rỗng trước khi làm, mọi dirty cũ có SHA-256 trong [scope](../../../evidence/ZER-22/scope.json).

Allowlist: nối mục này vào ghi chú; prefix NOW; prefix quyết định hiện hành vào reference/research-design.md; docs/evidence/ZER-22/{README.md,scope.json,verification.json,independent-review.md}. Không sửa mã/test/config, SCOPE, artifact đã nghiệm thu hoặc dirty ngoài phạm vi. Không có test/probe sản phẩm mới; chỉ nguồn/AC/hash/diff và review tài liệu. Không lab/model/cloud, chi phí, publication/Git merge, Linear write hoặc gửi tin.

[Quyết định/AC matrix](../../../evidence/ZER-22/README.md) ghi lý do, B3 allocation 0 trial/0 giờ lab/0 call/0 token/0 USD, phân biệt trần pilot kế hoạch cũ với quyền chạy và số dư; AC02/03 chọn nhánh loại claim, không coi N/A có điều kiện thành PASS triển khai/pilot. Giữ B0/B1/B2/BM, giới hạn SQLi+C0, RQ1/RQ3 và không claim ưu thế chia vai trò. Nguồn đăng ký đọc qua bản trích có attribution, không mở DOCX.

Kết quả kiểm và review: xem verification.json / independent-review.md trong cùng gói. Product tests/build/browser/CI/merge N/A có lý do vì chỉ tài liệu. Tài liệu này không nghiệm thu integrated loop/pilot/KPI/G3/G4 hoặc xác nhận trường đã điều chỉnh hồ sơ. Bước tiếp theo: Hoàng nghiệm thu kết quả tài liệu và cấp quyền đóng riêng ZER-22 trên Linear nếu chấp nhận; chưa publication hoặc Done từ việc đổi scope.

**Kết quả review và kiểm cuối:** review độc lập /root/zer50_review READY, không finding/blocker. 47 dirty hash, 3 vùng bảo toàn, 6 source pins, index rỗng và diff/link check đạt; report và hash cuối ở gói evidence. Chỉ còn Hoàng nghiệm thu tài liệu và cấp quyền cập nhật riêng ZER-22 trên Linear; chưa sửa Linear, chưa publication, không mở issue khác.

## Receipt nghiệm thu tài liệu — 30/10/2026

Hoàng trả lời “được” cho nghiệm thu gói và quyền chuyển riêng ZER-22 Done. Đã cập nhật/check AC01–03 theo nhánh bỏ claim và đọc lại Done qua linear_zero_door; completedAt UTC 2026-10-29T17:25:49.733Z. Quyết định/AC/giới hạn đầy đủ đã ghi trong description Linear, không suy đường dẫn local thành artifact remote. Không Git publication, model/lab hoặc issue khác. Gói tài liệu được nghiệm thu theo WORKFLOW; product tests/build/browser/CI/merge N/A có lý do. 47 dirty hash cũ, 3 vùng bảo toàn và source pins kiểm lại sau receipt; không đóng G3/G4/pilot/KPI.
