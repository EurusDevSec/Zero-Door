# ZER-17 — đối chiếu nghiệm thu issue cha

Ngày đối chiếu: **28/10/2026, Asia/Saigon**. [Issue và AC sống](https://linear.app/zero-door/issue/ZER-17/block-ip-va-ttl-cho-sqli-giu-traffic-lanh-tinh).

**AC-01 và AC-02 còn hiệu lực đã được nghiệm thu; Hoàng chấp nhận riêng ZER-17 và Linear đã đọc lại Done ngày28/10/2026.** Không phát sinh sửa mã hoặc lượt lab mới. Đây là đối chiếu từng AC của issue cha, không suy kết quả chỉ từ trạng thái Done của ZER-46.

## Revision, phạm vi và cách kiểm

Checkout: `C:/Users/ACER/.codex/worktrees/zer-46-publication/zero_door`; HEAD `73ebeadd9dac69808ce54e0958e698d4cb1cd16b`, branch `zer-46-containment-evidence`, tracked tree sạch trước phiên. [PR #31](https://github.com/EurusDevSec/Zero-Door/pull/31) được đọc lại là MERGED, commit `6bf7d558d569b75af8d85ab108984d1ecd96623d`; tree merge bằng tree HEAD đã review (`e03e57fcfa0fc53dd4d5c01b1983387269d92ffd`).

Hoàng giao tiếp tục issue kế tiếp sau ZER-46. Gói này chỉ tạo README/verification của ZER-17, thêm handoff vào ghi chú R3, cập nhật NOW và Linear ZER-17. Không sửa ứng dụng, test, AC hoặc evidence ZER-46; không runtime/model/build/pull/import/Git publication. Primary checkout `R:/_Projects/Eurus_Workspace/zero_door` chỉ được đọc, HEAD `9567830020954bf3f30fd5a74240747be0c8ec1c`, dirty work giữ nguyên. Scope/hash trước sửa ở `scratch/zer17/scope.json`.

Đối chiếu offline kiểm SHA-256 của **1.795 artifact** theo manifest đã merge và **12 source pin**; **324 raw command receipt** thành công, **29/29 HTTP response có join khớp access log raw**, correlation ID, nguồn A/B, peer proxy, enforcement point. Không chạy lại test không bị ảnh hưởng. [Receipt đối chiếu](verification.json) giữ kết quả và giới hạn; không ghi lại raw FILETIME qua JavaScript.

## AC → bằng chứng → kết luận

| Yêu cầu còn hiệu lực | Bằng chứng đã kiểm | Kết luận |
| --- | --- | --- |
| AC-01: enforcement point, sơ đồ đường request, nhãn/selector | [Sơ đồ runtime09](../ZER-46/runtime-09/README.md), [bootstrap](../ZER-46/runtime-09/bootstrap-static.yaml), [fixture config](../ZER-46/runtime-09/fixture.yaml), [Pod identities](../ZER-46/runtime-09/pods-latest.json). Source A/B → private proxy → fixture trusted-client gate; ConfigMap projected ngoài Pod. | Đạt. Chặn ở fixture theo client đã quy nguồn; NetworkPolicy giữ đường truy cập private. |
| AC-01: IP/NAT/header trust, không lấy 0.0.0.0 hoặc header tự khai | [Source addresses](../ZER-46/runtime-09/source-addresses.json); [HTTP007](../ZER-46/runtime-09/http-007.json)/[join007](../ZER-46/runtime-09/join-007.json) và các join001–029. A=`10.42.0.188`, B=`10.42.0.189`, peer proxy=`10.42.0.187`, trusted `/32`; XFF giả vẫn quy về A. | Đạt cho topology private đã đo. B cùng proxy vẫn được phép; không suy ra mọi topology/NAT khác. |
| AC-01: controller K3s/args thực tế và hiệu lực isolation | [raw0003](../ZER-46/runtime-09/raw/0003.json): hai node K3s `v1.31.5+k3s1`, node-args không tắt NetworkPolicy; [raw0037](../ZER-46/runtime-09/raw/0037.json), raw0060/0063 và raw0195/0199: FORWARD → KUBE-ROUTER, Pod firewall trước/sau replacement; [review raw](../ZER-46/runtime-09/independent-review.md): 4 direct TCP controls bị từ chối. | Đạt trên node agent đã dùng. Không suy Flannel bỏ policy; không thay CNI hay sửa shared infrastructure. Lỗi server node lịch sử không được báo đã sửa. |
| AC-02: block A, giữ benign B và CRUD | HTTP009 A403/HTTP015 A POST403; HTTP010–014 B catalog/create/read/delete/read-after-delete (`200/201/200/200/404`). Sau replacement: HTTP016 A403, HTTP017–021 B hoạt động tương tự, join từ Pod mới [raw0208](../ZER-46/runtime-09/raw/0208.json). | Đạt. Read-after-delete 404 là hậu điều kiện CRUD đúng, không phải lỗi availability. |
| AC-02: TTL/gỡ chặn kể cả sau restart, không lệ thuộc timer | [Original rule](../ZER-46/runtime-09/original-rule.json), [replay read-back](../ZER-46/runtime-09/replay-readback.json), [writer2 replay](../ZER-46/runtime-09/writer-2-block.json). Fixture UID thay đổi, writer restart; created `1793176744`, expires `1793176924`, TTL180s; replay giữ nguyên policy/CM UID/resourceVersion174913. [HTTP022](../ZER-46/runtime-09/http-022.json) A200 tại expiry+5,674971s, B CRUD tiếp tục đạt ở HTTP023–027. | Đạt. Mỗi request kiểm expiry tuyệt đối; expiry bỏ hiệu lực nhưng không xóa record. Không gia hạn khi replay. |
| AC-02: endpoint reset, runner cleanup và TTL là các thao tác riêng | Source đã merge: Hephaestus `main.py:632` trả409 cho `/experiment/reset`; fixture `app.py:346` chỉ reset order; writer `sqli_containment.py:150` cleanup ConfigMap theo UID/scope/CAS, không xóa ConfigMap. `test_sqli_containment.py:341` đã kiểm order reset/restart không làm mất block trong gói được review/CI PR31. | Đạt bằng source/test đã merge; không có phép thử HTTP reset production mới. Runner dọn đúng ownership/run labels và UID; không dùng endpoint reset như lệnh xóa policy. |
| AC-02: hậu điều kiện cleanup đo được | [API policy empty](../ZER-46/runtime-09/policy-cleanup-api.json), [mount raw0307](../ZER-46/runtime-09/raw/0307.json) có cùng digest, HTTP028/029 A200/B200; [namespace UID](../ZER-46/runtime-09/namespace-created.json), UID-precondition delete và [raw0322](../ZER-46/runtime-09/raw/0322.json) xác nhận absent. [Cleanup](../ZER-46/runtime-09/cleanup.json) và [review](../ZER-46/runtime-09/independent-review.md): hai actual writer EXITED, shared spec/UID/restarts/3PVC giữ nguyên. | Đạt: CLEAN tài nguyên do lượt kiểm sở hữu. |

## Review, merge và giới hạn

Source/raw đã qua [review độc lập runtime09](../ZER-46/runtime-09/independent-review.md) và [review publication](https://github.com/EurusDevSec/Zero-Door/pull/31#issuecomment-6465423100); PR31 có 18 CI job thành công trước merge. Phiên này kiểm lại mapping AC cha và tính toàn vẹn bằng chứng; không tự gọi đó là một review độc lập mới. Không cần commit/PR/lab thứ hai cho cùng mã đã merge. Báo cáo đối chiếu mới hiện ở local và được ghi nội dung chính lên Linear.

Boutique business vẫn **NOT_MET**; aggregate cleanup lịch sử **INCOMPLETE** được giữ nguyên, dù cleanup tài nguyên riêng CLEAN. Không chấp nhận production consumer/LLM, end-to-end recovery, KPI hay toàn lab khỏe. Chặn IP là containment, chưa vá SQLi. ZER-47/rollback và scale/HPA vẫn là phần bổ sung chưa nghiệm thu; ZER-16/18 và gate R3 còn riêng.

Không còn thiếu bằng chứng kỹ thuật cho AC-01/02 của ZER-17 trong phạm vi SQLi-only. Hoàng đã chấp nhận kết luận issue cha theo WORKFLOW; Linear đã chuyển và đọc lại Done lúc 2026-10-28T09:51:50.797Z. Không mở issue khác trong gói này.
