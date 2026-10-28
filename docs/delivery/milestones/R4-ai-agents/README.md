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
