# Milestone R1 — Sự kiện và phép đo

[Tổng quan](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/README.md) · [Checkpoint](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/NOW.md)

## Điều kiện nghiệm thu tích hợp

**Gate G1:** Một sự cố có ID xuyên suốt, metric hồi phục/quyết định tái tính được; evidence không lộ đáp án, B0/MANUAL không auto-heal và guard hoạt động.

Milestone **R1** đã được tạo trong [project P-ZER-1](https://linear.app/zero-door/project/zero-door-nghien-cuu-va-nghiem-thu-d14f8467a039); ID thật lưu trong mapping. Lịch và kết luận nghiệm thu delivery đọc Linear.

## Trình tự triển khai theo phụ thuộc

Audit điều phối 19/10/2026: đã đọc AC/relations trên Linear Zero Door của ZER-9–12 và ZER-37–40, đối chiếu receipt G0 cùng thiết kế ZER-32/ZER-8 đã nghiệm thu. Đây là hướng triển khai kỹ thuật, không phải bản sao trạng thái, lịch hay quyền thực thi. Trước mỗi gói, đọc lại issue cha/con và ghi HEAD/dirty, file/action scope trong ghi chú issue.

**Điểm bắt đầu: ZER-37, thuộc ZER-9.** Khóa ID, mốc thời gian, trạng thái và ranh giới evidence theo KPI/ground truth đã chấp nhận; không đồng nhất action SUCCESS với RECOVERY_VERIFIED. Sub-issue có blockedBy rỗng không bỏ qua prerequisite của cha ZER-9 (ZER-32 và ZER-8).

| Thứ tự gói | Issue / phần việc | Điều kiện và đầu ra cần giữ |
| --- | --- | --- |
| 1 | ZER-37 trong ZER-9 | Review và nghiệm thu contract có version, ví dụ và semantics trước sửa producer/consumer. Bản nháp không tự là contract đã khóa. |
| 2 | Phần còn lại ZER-9 | AC-02: truyền ID qua Kafka/HTTP, lưu raw events bền vững; AC-03: tách ground truth/control khỏi evidence của bên chữa lỗi và kiểm rò đáp án. ZER-37 Done mới phủ AC-01, không tự đóng cha. |
| 3 | Nhánh guard của ZER-12; đưa kiểm đã có vào ZER-40 | Kiểm allowlist/budget/access/schema/duplicate liên quan trước mọi thử nghiệm có tác động. Chuẩn bị offline được độc lập khi contract đã đủ; chưa đánh dấu ZER-12/40 hoàn tất nếu mode checks còn chờ ZER-11. |
| 4 | ZER-38 trong ZER-10, rồi AC-02–04 của ZER-10 | Probe độc lập, rồi tái tính từ raw và xử lý missing/timeout/failure/cost. ZER-38 chỉ phủ AC-01; cần contract ZER-37 và lab ZER-6. Đối chiếu cả đường lưu event của ZER-9 để kiểm chứng tích hợp. |
| 5 | ZER-11, gồm ZER-39 | Sau nguồn đo ZER-10: dashboard dùng cùng KPI, bỏ số giả, tách MANUAL/RULES/AI; ZER-39 kiểm B0/controller không có lệnh heal ZERO DOOR nhưng vẫn đo độc lập. Child ZER-39 chỉ phủ AC-04; AC-01–03 vẫn cần nghiệm thu. |
| 6 | Hoàn tất ZER-40 và các AC còn lại ZER-12; đối chiếu G1 | CI bảo vệ contract, guard và mode thực đã có, khóa dependency/image phù hợp; ZER-40 chỉ phủ AC-03 của ZER-12. Review bằng chứng tích hợp trước chuyển trọng tâm R2. |

Bảng trên là trình tự ưu tiên cho một writer, không thêm quan hệ blocked-by giả. Linear hiện ghi ZER-10/38 chờ ZER-37 và ZER-6; ZER-11/39 chờ ZER-10; ZER-40 chờ ZER-37; ZER-12 không có blockedBy. Chuẩn bị guard độc lập có thể sớm hơn bước 3, hoặc làm phần không bị chặn khi nhánh đo chờ lab/fixture. Phần tách MANUAL/RULES/AI và kiểm không phát lệnh của ZER-11 có thể chuẩn bị/kiểm độc lập sớm cho ZER-40, trước khi ZER-10 hoàn tất; dashboard dùng KPI và nghiệm thu tích hợp vẫn chờ nguồn đo thật. Không buộc cả ZER-12 đợi ZER-11 Done rồi buộc ZER-11 đợi probe fixture: sẽ thành vòng 12 → 11 → 10 → fixture 41/cha 13 → 12. Không cần nghiệm thu cả cha để bắt đầu phần độc lập, nhưng chưa đủ AC thì không đóng cha. Mỗi gói hoàn thành xuyên suốt trong quyền đã giao; không xin phép sau từng component và không tự đổi relations/AC.

### Điểm cần giải quyết trước khi khóa scope probe

ZER-38/ZER-10 AC-01 yêu cầu giao dịch Boutique **và fixture**, nhưng triển khai fixture thuộc ZER-41 trong ZER-13 ở R2; ZER-13 chờ ZER-9/ZER-12/ZER-6. Riêng child ZER-41 chỉ có relation chờ ZER-6; vẫn phải đọc yêu cầu cha. Đây là khoảng trống cần xử lý khi lập gói, không phải lý do tuyên bố mọi việc R1 bị chặn. Xác minh fixture hiện có trước; nếu chưa có, vẫn có thể làm contract, guard, probe Boutique và kiểm offline phần giao tiếp fixture. Phần runtime fixture phải giữ PARTIAL/UNKNOWN. Báo Hoàng để thống nhất phạm vi bổ sung fixture tối thiểu hoặc cách nghiệm thu theo giai đoạn nếu cần; không tự kéo toàn bộ SQLi/R2 vào R1, bỏ AC, hay nhận mock là runtime. Chưa giải quyết phần bắt buộc thì không đóng ZER-38/ZER-10 hoặc tuyên bố G1 đã đạt.

### Bằng chứng để chốt G1

Một incident có ID xuyên pipeline và raw events xuất được; phép đo tái tính đúng semantics ZER-32/ZER-8; recovery do probe nghiệp vụ xác nhận; thiếu dữ liệu/failure không thành PASS. Chứng minh ground truth không lọt tới bên chữa lỗi, MANUAL/B0 không phát heal tự động, guard từ chối đúng và CI bảo vệ các hành vi liên quan. Ghi revision/config, expected/actual, giới hạn và nghiệm thu tích hợp; số issue Done hoặc CI xanh riêng lẻ không thay gate. Không chạy kịch bản tấn công/LLM/pilot từ hướng dẫn này.

## Issues

- [Thống nhất hợp đồng sự kiện và lưu dấu vết](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R1-measurement/event-contract.md) — [ZER-9](https://linear.app/zero-door/issue/ZER-9/thong-nhat-hop-djong-su-kien-va-luu-dau-vet) (nguồn `R1-T01`).
- [Đo sức khỏe và thời gian độc lập](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R1-measurement/probes-and-metrics.md) — [ZER-10](https://linear.app/zero-door/issue/ZER-10/djo-suc-khoe-va-thoi-gian-djoc-lap) (nguồn `R1-T02`).
- [Sửa dashboard và các chế độ đối chứng](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R1-measurement/dashboard-and-baselines.md) — [ZER-11](https://linear.app/zero-door/issue/ZER-11/sua-dashboard-va-cac-che-djo-djoi-chung) (nguồn `R1-T03`).
- [Giới hạn tác động, kiểm soát lệnh và CI](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R1-measurement/guards-and-ci.md) — [ZER-12](https://linear.app/zero-door/issue/ZER-12/gioi-han-tac-djong-kiem-soat-lenh-va-ci) (nguồn `R1-T04`).

Đối chiếu evidence của các issue với gate, ghi kết quả kiểm chứng có revision và giới hạn rồi liên kết từ Linear. Tất cả issue Done không tự chứng minh milestone đạt; gate đạt không thay bằng chứng KPI hoặc chấp nhận bài báo.

## Bàn giao điều phối — 19/10/2026

Hoàng yêu cầu ZD1 audit thứ tự trước khi ZD2 chuyển R1. Baseline local zer-36-g0-receipt HEAD 42af1c1; AGENTS, NOW và các quy ước delivery đã dirty trước lượt này. ZD1 chỉ sửa README R1 và con trỏ NOW; giữ hash nguồn G0, ZER-32 và ZER-8. ZD2 audit độc lập/read-back trong chat ZD2-CODEX xác nhận điểm bắt đầu và các AC cha còn lại; cảnh báo fixture/mode đã được đưa vào hướng dẫn trên. Kiểm git diff --check đạt; không sửa code, lab/API, Linear hoặc publication. Bước kế: ZD2 lập scope ZER-37 từ contract nguồn đã nghiệm thu và AC sống; chưa mở producer/consumer từ bản draft.


## Đối chiếu tích hợp G1 — 22/10/2026

Hoàng yêu cầu kiểm G1 từ bằng chứng đã merge. [Receipt G1](../../../evidence/R1/g1-acceptance.md) kết luận PASS kỹ thuật trong phạm vi nền tảng R1; [JSON](../../../evidence/R1/g1-verification.json): 444/444 predicate, source/evidence 329 file khớp main 5d55ac3; R9 reconcile 68/68, probe raw PASS, RT1 score/CSV tái tính khớp, E01 30/60/90/19, mode 7/7+3/3. Read-back 8 issue Done không được dùng thay gate. Giữ HPA NO_EFFECT/quota, PROBE_GAP/FAIL/UNKNOWN/cleanup cart, profile cô lập hạn chế, RT2 scripted MANUAL/không LLM và dữ liệu synthetic. Không tuyên bố một vòng fault-Gaia-LLM-heal thực hoặc KPI formal đạt.

Writer Codex; baseline HEAD 7d095fd, origin/main 5d55ac3 cùng tree; chỉ thêm receipt/JSON, nối README này và thêm pointer NOW, giữ dirty trước đó. Không sửa mã/lab/model/Git publication/Linear. Receipt đang local, chờ Hoàng nghiệm thu G1 và quyền publication/cập nhật milestone trước khép delivery R1. R2 đã đọc AC cha ZER-13/con ZER-41/42; ưu tiên chốt thiết kế và dựng fixture, chưa triển khai hoặc đổi status.


## G1 đã nghiệm thu và publication hoàn tất — 22/10/2026

Hoàng nghiệm thu G1 và cho phép chốt Git/Linear qua call_14679eef95074e0cb7e1f1e98d21556a. Commit 4ccd6c324f0e1dbde8bff351ea808efe5361bb00 trên zer-11-g1-acceptance chỉ gồm hai file receipt/JSON; [PR #28](https://github.com/EurusDevSec/Zero-Door/pull/28) đã merge lúc03:56:38UTC/10:56:38+07, main5a87e1c487cb64ea030e17e3817321091357c607. [CI39718727556](https://github.com/EurusDevSec/Zero-Door/actions/runs/39718727556) có16SUCCESS/1SKIPPED. Main/tree và hai blob khớp head đã kiểm,11file dirty riêng giữhash trước chốt.

Đã ghi receipt G1 PASS vào đúng milestone R1 của Linear Zero Door và đọc lại xác nhận progress100,8issueDone và18AC giữ nguyên. [Receipt công khai](https://github.com/EurusDevSec/Zero-Door/blob/5a87e1c487cb64ea030e17e3817321091357c607/docs/evidence/R1/g1-acceptance.md), [JSON](https://github.com/EurusDevSec/Zero-Door/blob/5a87e1c487cb64ea030e17e3817321091357c607/docs/evidence/R1/g1-verification.json). Các mô tả publicationPENDING trong artifact là snapshot lúc đóng gói; receipt delivery cuối trên Linear đã thay thế. Giữ đầy đủ giới hạn gate, không AI/KPIformal/HPArecoveryclaim; không lab/model/R2execution hoặc đổi lịch/assignment. Local checkpoint này chỉ nối README và thêm pointer NOW; không tạo commit bổ sung hoặc gom dirty quy ước. Bước kế ưu tiên: thiết kế ZER-13 AC-01 và ZER-41; chưa triển khai/đổi status R2.
