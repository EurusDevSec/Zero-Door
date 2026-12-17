## G3 — đối chiếu hoàn tất, chưa đủ bằng chứng tích hợp — 28/10/2026

[Ma trận và kết luận](../../../evidence/R3-G3/README.md): ZER-16/17/18 giữ Done trong scope component được chấp nhận. 1.845 artifact và31 source pin tại đúng merge khớp. Consumer hiện chỉ ghi proposal, executor vẫn tắt; chưa có proof tới containment/state/probe cùng execution. **G3 NOT_VERIFIED**, không lặp fixture hoặc mở issue mới. Phần nối action đã có ở ZER-50, pipeline ở ZER-23; chưa thực thi. SQLi-only theo SCOPE primary28/10 giữ nguyên; scale/HPA/rollback là bổ sung chưa đạt. Gate nguồn bên dưới và mô tả Linear còn phạm vi lịch sử; progress100% không là acceptance. Không tự sửa Linear/AC hoặc coi G3 PASS.

# Milestone R3 — Phục hồi và block IP

## Scope28/10 — containment SQLi

Theo [SCOPE](../../SCOPE.md), giữ block IP/TTL/gỡ chặn/benign ZER-17/46, state và probe độc lập ZER-16, bounded consumer/retry/restart/missing ZER-18. Scale/HPA/multi-replica/PodKill và bad-release rollback ZER-47 chuyển bổ sung. G3 hiện hành cần bằng chứng đúng toàn bộ phần còn giữ; API_ACCEPTED không là RECOVERY_VERIFIED. Gate tổng nguồn bên dưới là lịch sử, không được báo đã đạt.

[Tổng quan](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/README.md) · [Checkpoint](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/NOW.md)

## Điều kiện nghiệm thu tích hợp

**Gate G3:** Scale up/down, block IP và rollback có tác động thật; phân biệt API chấp nhận với hồi phục; có kiểm tra restart, HPA và trạng thái thất bại.

Milestone **R3** đã được tạo trong [project P-ZER-1](https://linear.app/zero-door/project/zero-door-nghien-cuu-va-nghiem-thu-d14f8467a039); ID thật lưu trong mapping. Lịch và kết luận nghiệm thu delivery đọc Linear.

## Issues

- [Trạng thái hồi phục và scale](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R3-recovery/recovery-state-and-scaling.md) — [ZER-16](https://linear.app/zero-door/issue/ZER-16/trang-thai-hoi-phuc-va-scale) (nguồn `R3-T01`).
- [Block IP thực thi được và rollback đúng phiên bản](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R3-recovery/block-ip-and-rollback.md) — [ZER-17](https://linear.app/zero-door/issue/ZER-17/block-ip-thuc-thi-djuoc-va-rollback-djung-phien-ban) (nguồn `R3-T02`).
- [Consumer, retry và tương tác controller](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R3-recovery/consumer-and-controller.md) — [ZER-18](https://linear.app/zero-door/issue/ZER-18/consumer-retry-va-tuong-tac-controller) (nguồn `R3-T03`).

Đối chiếu evidence của các issue với gate, ghi kết quả kiểm chứng có revision và giới hạn rồi liên kết từ Linear. Tất cả issue Done không tự chứng minh milestone đạt; gate đạt không thay bằng chứng KPI hoặc chấp nhận bài báo.
