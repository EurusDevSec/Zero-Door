## Hàng đợi giao Claude — 28/10/2026

Đọc AC/relations qua connection linear_zero_door lúc 2026-10-28 13:02:31 UTC; xác minh project/team và URL thuộc linear.app/zero-door. Đây là thứ tự thực hiện đề nghị, không phải bản sao trạng thái board hoặc các dependency mới. **Chỉ giao làm ZER-48 trong lượt đầu; các dòng sau chờ bàn giao/nghiệm thu phần trước.** Không tự chuyển cả danh sách sang In Progress.

Theo quyết định SQLi-only của Hoàng tại [SCOPE primary](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/SCOPE.md), dùng một backend đã chọn, ba tác tử và B0/B1/B2 + C0. Không B3, vector/payload mới, scale/HPA/rollback bổ sung hoặc framework agent mới. Checkout này còn có tài liệu scope lịch sử; quyết định28/10 và AC sống được ưu tiên, không tự copy code dirty từ primary R.

| Thứ tự | Issue / gói kết quả | Điều kiện và giới hạn |
| --- | --- | --- |
| 1 | [ZER-48 — Dựng LLM adapter và trace dùng chung](https://linear.app/zero-door/issue/ZER-48/dung-llm-adapter-va-trace-dung-chung) | Bắt đầu tại [gói giao Claude](llm-adapter-and-nemesis.md#goi-giao-claude-zer-48). ZER-36/37 đã đọc lại Done. Code/test offline trước; inference thật cần gói budget/quyền cụ thể. |
| 2 | [ZER-19 — LLM adapter chung và Nemesis](https://linear.app/zero-door/issue/ZER-19/llm-adapter-chung-va-nemesis), phần còn lại AC02/03 | Dùng lại AC01 từ ZER-48; observation → kế hoạch SQLi trong registry → executor/result và start/stop/call/round budget. Không viết adapter lần hai hoặc tạo payload. ZER-7/13 đã đọc lại Done. |
| 3 | [ZER-49 — Nối evidence vào chẩn đoán LLM của Gaia](https://linear.app/zero-door/issue/ZER-49/noi-evidence-vao-chan-djoan-llm-cua-gaia) | Sau adapter: metric/log → diagnosis, giữ mốc detect trước inference, không định nghĩa lại MTTD. ZER-7/10 đã đọc lại Done. |
| 4 | [ZER-50 — Nối quyết định LLM của Hephaestus qua policy guard](https://linear.app/zero-door/issue/ZER-50/noi-quyet-djinh-llm-cua-hephaestus-qua-policy-guard) | Adapter + action/guard/probe; NO_ACTION/ABSTAIN khi phù hợp, benign không bị chữa thừa. ZER-7/17/18 đã Done; dùng [kết luận G3](../../../evidence/R3-G3/README.md) để nhận đúng khoảng trống kết nối. Không lặp fixture trước khi nối action. |
| 5 | [ZER-20 — Gaia và Hephaestus có quyết định LLM được giới hạn](https://linear.app/zero-door/issue/ZER-20/gaia-va-hephaestus-co-quyet-djinh-llm-djuoc-gioi-han) | Reuse ZER-49/50 cho AC01/02, hoàn tất/đối chiếu AC03 JSON sai, timeout,429, thiếu evidence và fallback; không triển khai hai child lần nữa. |
| 6 | [ZER-22 — Đối chứng single-agent cho claim chia vai trò](https://linear.app/zero-door/issue/ZER-22/djoi-chung-single-agent-cho-claim-chia-vai-tro) | Review quyết định bỏ claim RQ2 và ghi giới hạn theo nhánh AC có sẵn. Không xây/chạy B3. ZER-8 đã đọc lại Done; không tự Done chỉ từ đổi scope. |
| 7 | [ZER-21 — Chứng minh vòng multi-agent và đối chứng RULES](https://linear.app/zero-door/issue/ZER-21/chung-minh-vong-multi-agent-va-djoi-chung-rules), AC01 | Sau ZER-19/20: một vòng trace observation–decision–result của ba tác tử với backend/model thật, ID liên kết, rules và LLM phân biệt rõ. Chưa Done khi AC02/pilot còn thiếu. |
| 8 | [ZER-51 — Pilot đối chứng B0, B1 và B2 cùng điều kiện](https://linear.app/zero-door/issue/ZER-51/pilot-djoi-chung-b0-b1-va-b2-cung-djieu-kien) | Child cung cấp AC02 của ZER-21: cùng workload/evidence/guards/profile đã khóa, SQLi + C0, action/recovery/usage thật và mọi failure. Dùng lại trace phù hợp; không chạy pilot hai lần cho parent/child. ZER-11 đã đọc lại Done. |

Sau pilot mới đối chiếu đủ AC để đóng ZER-21 và gate G4; G3 vẫn cần proof đúng khoảng trống đã ghi, không tự PASS. ZER-23/R5 nhận kết quả tích hợp sau prerequisites thật, không mở đồng thời trong gói ZER-48. Không có thời lượng hứa chắc khi chưa khảo sát mã và quyền runtime/model.

# Milestone R4 — Tác tử và LLM

## Scope28/10 — LLM trên SQLi

Theo [SCOPE](../../SCOPE.md), giữ adapter/trace LLM thật cho ba tác tử, guard/fallback và B0/B1/B2 trên SQLi + C0; không vector khác. ZER-22 xử lý bằng quyết định không giữ claim RQ2, không xây B3. Không khẳng định ưu thế multi-agent hoặc chẩn đoán nhiều loại sự cố từ một fixture. Đọc AC sống đã thu hẹp, không suy Done từ việc đổi scope.

[Tổng quan](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/README.md) · [Checkpoint](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/NOW.md)

## Điều kiện nghiệm thu tích hợp

**Gate G4:** Ba agent có trace thật, guard/fallback hoạt động; pilot B0/B1/B2 hợp lệ và quyết định B3 có bằng chứng hoặc giới hạn claim; không yêu cầu AI thắng.

Milestone **R4** đã được tạo trong [project P-ZER-1](https://linear.app/zero-door/project/zero-door-nghien-cuu-va-nghiem-thu-d14f8467a039); ID thật lưu trong mapping. Lịch và kết luận nghiệm thu delivery đọc Linear.

## Issues

- [LLM adapter chung và Nemesis](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R4-ai-agents/llm-adapter-and-nemesis.md) — [ZER-19](https://linear.app/zero-door/issue/ZER-19/llm-adapter-chung-va-nemesis) (nguồn `R4-T01`).
- [Gaia và Hephaestus có quyết định LLM được giới hạn](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R4-ai-agents/gaia-and-hephaestus.md) — [ZER-20](https://linear.app/zero-door/issue/ZER-20/gaia-va-hephaestus-co-quyet-djinh-llm-djuoc-gioi-han) (nguồn `R4-T02`).
- [Chứng minh vòng multi-agent và đối chứng RULES](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R4-ai-agents/multi-agent-evidence.md) — [ZER-21](https://linear.app/zero-door/issue/ZER-21/chung-minh-vong-multi-agent-va-djoi-chung-rules) (nguồn `R4-T03`).
- [Đối chứng single-agent cho claim chia vai trò](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R4-ai-agents/single-agent-baseline.md) — [ZER-22](https://linear.app/zero-door/issue/ZER-22/djoi-chung-single-agent-cho-claim-chia-vai-tro) (nguồn `R4-T04`).

Đối chiếu evidence của các issue với gate, ghi kết quả kiểm chứng có revision và giới hạn rồi liên kết từ Linear. Tất cả issue Done không tự chứng minh milestone đạt; gate đạt không thay bằng chứng KPI hoặc chấp nhận bài báo.
