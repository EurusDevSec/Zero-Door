# Milestone R5 — Tích hợp và pilot

## Scope28/10 — end-to-end và pilot SQLi

Theo [SCOPE](../../SCOPE.md), ZER-23 chỉ SQLi/C0, benign/failure/stop/cancel/cleanup; ZER-24 giữ pilot, protocol và tái tính, không War Game4h (ZER-54 bổ sung). Giữ B0/B1/B2/BM theo protocol, bỏ B3/claim RQ2, khóa số lặp trước formal. G5 vẫn yêu cầu core/phép đo hợp lệ và bàn giao dataset/runbook; không lấy run ngắn thay uptime99.9% hoặc PASS4h.

[Tổng quan](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/README.md) · [Checkpoint](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/NOW.md)

## Điều kiện nghiệm thu tích hợp

**Gate G5:** Core/phép đo qua kiểm chứng; có dataset pilot/runbook và protocol đối chứng đã khóa. KPI chưa đạt phải giữ kết quả và mở issue sửa; chưa coi nghiên cứu hoàn tất.

Milestone **R5** đã được tạo trong [project P-ZER-1](https://linear.app/zero-door/project/zero-door-nghien-cuu-va-nghiem-thu-d14f8467a039); ID thật lưu trong mapping. Lịch và kết luận nghiệm thu delivery đọc Linear.

## Issues

- [Chạy đầy đủ đường tấn công–phát hiện–hồi phục](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R5-integration/end-to-end-pipeline.md) — [ZER-23](https://linear.app/zero-door/issue/ZER-23/chay-djay-dju-djuong-tan-cong-phat-hien-hoi-phuc) (nguồn `R5-T01`).
- [Pilot, khóa protocol và War Game](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R5-integration/pilot-and-war-game.md) — [ZER-24](https://linear.app/zero-door/issue/ZER-24/pilot-khoa-protocol-va-war-game) (nguồn `R5-T02`).
- [Chốt kỹ thuật và bàn giao cho Hòa](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R5-integration/technical-handoff.md) — [ZER-25](https://linear.app/zero-door/issue/ZER-25/chot-ky-thuat-va-ban-giao-cho-hoa) (nguồn `R5-T03`).

Đối chiếu evidence của các issue với gate, ghi kết quả kiểm chứng có revision và giới hạn rồi liên kết từ Linear. Tất cả issue Done không tự chứng minh milestone đạt; gate đạt không thay bằng chứng KPI hoặc chấp nhận bài báo.
