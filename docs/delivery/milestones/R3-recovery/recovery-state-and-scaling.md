# Issue — Trạng thái hồi phục và scale

[Milestone R3](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R3-recovery/README.md) · [Checkpoint](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/NOW.md)

**Issue Linear:** [ZER-16](https://linear.app/zero-door/issue/ZER-16/trang-thai-hoi-phuc-va-scale). Nguồn đối chiếu: `R3-T01`. Ghi chú này giữ yêu cầu kỹ thuật và bàn giao; AC/trạng thái/lịch hiện hành đọc issue Linear.

## Phạm vi kỹ thuật

Chưa mở bước sửa mã. Khi giao bước cụ thể, ghi danh sách đường dẫn được sửa (kể cả test/probe/schema), owner và base HEAD trong mục Phạm vi phiên này. Bản kế hoạch không tự cấp quyền sửa mọi file liên quan.

## Đầu ra và cách chia issue

| Nguồn | Đầu ra / bước nghiệm thu | Liên kết Linear / checklist |
| --- | --- | --- |
| R3-T01-S01 | Tách API_ACCEPTED, ACTION_COMPLETED và RECOVERY_VERIFIED. | AC của [ZER-16](https://linear.app/zero-door/issue/ZER-16/trang-thai-hoi-phuc-va-scale) |
| R3-T01-S02 | Kiểm chứng scale up tăng capacity và sức khỏe dịch vụ. | AC của [ZER-16](https://linear.app/zero-door/issue/ZER-16/trang-thai-hoi-phuc-va-scale) |
| R3-T01-S03 | Kiểm chứng scale down có hysteresis và quyền điều khiển rõ với HPA. | AC của [ZER-16](https://linear.app/zero-door/issue/ZER-16/trang-thai-hoi-phuc-va-scale) |

## Yêu cầu kiểm chứng từ kế hoạch nguồn

### R3-T01-S01

State machine/timeout và log đối chiếu probe; API nhận lệnh hoặc terminal FAILED/PARTIAL không đóng recovery. Phân biệt hồi phục nhờ controller/hết fault với bằng chứng tác động healer; restart phải xác minh pod thay thế và nghiệp vụ.

### R3-T01-S02

Replica ready, metric capacity và probe trước/sau.

### R3-T01-S03

Không dao động; phục hồi replica baseline không bị tính thành heal nếu dịch vụ chưa khỏe.

## Phụ thuộc cần đối chiếu

[R1-T02](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R1-measurement/probes-and-metrics.md).

Đây là prerequisite candidate; đọc contract/evidence trước khi tạo relation, không chặn theo thứ tự thư mục.

## Bàn giao kỹ thuật

Chưa có bàn giao thực thi mới. Khi thực hiện, ghi issue Linear và thời điểm đọc AC, HEAD/dirty, phạm vi file/thao tác, kiểm tra/kết quả, evidence, giới hạn và bước tiếp theo. Theo [WORKFLOW](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/WORKFLOW.md); trạng thái, lịch và phân công cập nhật trên Linear.


## Phiên ZER-16 — component state đã review, 28/10/2026

Hoàng giao chốt ZER17 và làm riêng ZER16. AC01 sống đã đọc cùng prerequisite ZER10 Done, gateR3 SQLi-only; scale/HPA nguồn giữ ngoài đợt và chưa nghiệm thu. Intake HEAD73ebead/dirtyZER17; tạo branch codex/zer-16-recovery-state từ PR31 merge6bf7d55 có cùng tree, giữ dirty. Phạm vi/hash tại scratch/zer16/scope.json; chỉ state module/test, Docker/CI, evidenceZER16, note này và NOW. PrimaryR/writer/fixture/raw09/guard giữ nguyên; không lab/model/build/pull/import/Gitpublication.

Đã bổ sung SqliActionState: API ack riêng; ACTION_COMPLETED/SUCCESS sau joined blockA403 và Bcatalog+CRUD content/identity/timestamp/Pod UID. Deadline giới hạn TTL, FAILED/PARTIAL/TIMEOUT không bị late proof đổi thành SUCCESS; replacement đòi newUID+oldabsence+fresh probes. Healer không phát RECOVERY_VERIFIED, giữ evaluator/scorer H độc lập và attributionUNPROVEN. Docker/CI copy/import component nhưng không bật production executor. Consumer integration thuộcZER18/R5.

[Evidence và AC map](../../../evidence/ZER-16/README.md):14state+24containment trên mỗi productionpin, 12recovery+37scorer+6CIguard=131lượt đạt; packaged import simulation đạt, chưa Dockerbuild. Replay45hash-verified raw09inputs phân biệt API-only/completion/restart và giữ Boutique false/noformalrecovery. APIack chỉ cận trên từ raw0116, derived assessment không là event lịch sử/KPI. Review độc lập READY trên5sourcehash; Bandit high/high không finding. GitNexus incomplete/FTSmissing/oldprimary index, không graph/PDGcoverage.

Kết luận READY_FOR_PUBLICATION_REVIEW ở mức component, chưa commit/push/remoteCI/merge/Hoàngacceptance/Done. [Gói publication](../../../evidence/ZER-16/publication-package.md) đã cụ thể; cần quyền riêng vì quyềnZER46 đã dùng. Không thêm runtime hoặc mởZER18. BoutiqueNOT_MET, production/LLM/end-to-end/KPI và gateR3 chưaPASS.


### ZER-16 — publication/owner acceptance đã khép — 28/10/2026

PR32 merge 2f489e61c38a33c2d5cce03580e0462df84dd206 lúc2026-10-28T10:28:37Z; headreviewb60cc55/tree khớp,18CIjobs đạt. Review độc lập đã kiểm5sourcehash/20evidenceblobs/26pathscope/proposalhash, no blocker; Copilot quota unavailable không được tính approval. Hoàng duyệt publication và Done khi đủ gate, Linear đã read-back Done tại2026-10-28T10:29:25.198Z/AC01checked. [Receipt](../../../evidence/ZER-16/publication.json) và [ACmap](../../../evidence/ZER-16/README.md) giữ source/offline component acceptance, raw09 replay không là historical events. Không thêm lab/deployment; originalwriter/fixture/raw09, dirtyZER17/primaryR giữ nguyên. Production observer/consumer/LLM/end-to-end/KPI/G3 khôngPASS/BoutiqueNOT_MET. ZER18 và gateR3 chưa khép, không tự bắt đầu issue tiếp theo.
