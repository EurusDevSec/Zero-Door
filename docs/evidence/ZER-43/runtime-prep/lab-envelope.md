# ZER-43 lab envelope — đề xuất, CHƯA được thực thi

Đề xuất khởi đầu để reviewer đánh giá. **Không phải quyền chạy**: chưa build/import image, apply/scale/restart,
phát Kafka, chạy tải lab, model/cloud, Git publication hay đổi Linear. Không dùng lại quyền ZER-41/42; một bản xin
quyền riêng phải được duyệt sau review offline. Việc "làm tuần tự" không tự mở các quyền đó.

## Cửa sổ và trần đề xuất

- Tối đa **2 lượt tuần tự**; mỗi lượt: baseline 60s / load 30s / recovery 120s.
- Load ≤ **20 RPS**, concurrency **2**, ≤ **600 attempt** mỗi lượt. Tổng executor ≤ **1200 attempt**, probe/control
  ≤ **400 attempt**. Không retry ẩn, không auto-escalate RPS.
- Tổng cửa sổ ≤ **20 phút** gồm reserve cleanup **5 phút**.
- Đây là đề xuất, **không** là trần mới của policy chung. Policy executor giữ cap cũ (RPS≤100/duration≤600/
  concurrency≤50/request≤60000); envelope này thấp hơn nhiều và chỉ cho một lượt được duyệt.

## Preflight bắt buộc (trước khi xin quyền)

- Inventory/profile tài nguyên hiện tại (WSL/CPU/RAM, xem `docs/runbooks/local-resources.md`) và chứng minh
  probe/actor overhead nằm trong ngân sách; không đổi giới hạn frontend/WSL để tạo effect.
- Không enable healer/AI hay traffic khác cùng cửa sổ.
- Chốt **trước load**: ngưỡng latency (`latency_ms`), ngưỡng error (`error_rate`) và coverage tối thiểu
  (`min_coverage`), liên hệ SLO/measurement đã review. Không chọn ngưỡng sau khi nhìn kết quả.
- Backend kỳ vọng lấy từ manifest: `target-app-frontend-80@kubernetes` (Traefik `addServicesLabels: true`,
  `honorLabels: true`; buckets histogram theo `traefik-values.yaml`).

## Checker (đã chuẩn bị, offline-testable)

`http_route_reconciler.reconcile(...)` nhận raw đã thu (access log đã chuẩn hóa ts UTC, metric query_range raw,
probe samples, executor F summary) và trả `effect` ∈ {CONFIRMED, CONFIRMED_NO_EFFECT, UNKNOWN_EFFECT} cùng
`attribution`/`metric_delta`/`probe`. Hợp đồng (xem docstring + `tests/test_http_route.py`):

- Effect từ probe độc lập + Traefik raw trên ba cửa sổ; **không** từ status executor.
- Thiếu/mâu thuẫn ⇒ MISSING + lý do, giữ UNKNOWN; NaN/counter reset không thành 0.
- Chỉ đúng backend + đúng correlation prefix mới attribute; prefix trên backend khác ⇒ MISROUTED (UNKNOWN).
- Đếm ingress log rồi đối chiếu sent/matched/dropped; không ép bằng nhau khi thiếu log.
- `CONFIRMED_NO_EFFECT` cần full coverage ba cửa sổ + recovery về baseline.

## Stop conditions (bản xin quyền phải liệt kê)

target/route mismatch; thiếu telemetry; vượt budget/time; pod restart ngoài dự kiến; business baseline không đạt;
memory pressure vượt ngưỡng đã chốt; cleanup không xác minh. Không auto-retry effect đến xanh. Case không effect
hoặc thiếu metric/log phải báo trung thực và **không tăng tải** trong cùng quyền.

## Cleanup

Stop producer và actor/consumer thuộc run trước khi xóa topic, poll absence; giữ return code/error, không xóa
topic/shared resource chưa chứng minh ownership. Capture before/after deployment UID/replica/image, PVC3 UID/volume
và baseline traffic. Không reset toàn hệ thống, không restore theo phỏng đoán, không SUCCESS khi cleanup lỗi.

## Khoảng trống sau audit offline Codex — 27/10/2026

Envelope còn là draft, chưa READY_FOR_RUNTIME: cần inventory thật, định danh workload/image/topic/ownership,
ngưỡng latency/error/coverage/cadence và memory stop cụ thể, collector giữ query/raw nhãn backend đúng, cùng
đối chiếu baseline/cleanup. Hợp đồng metric input sau audit nằm trong runbook http-load mục 5; series thiếu
identity không còn được chấp nhận. Không suy test fixture đạt thành AC runtime hoặc quyền chạy.

## Lượt thực thi và trạng thái sau 27/10

Hoàng đã giao hoàn thành tiếp ZER-43; scope thực thi cụ thể được lưu ở runtime-01/02. Các dòng “chưa được thực thi” ở trên là lịch sử bản draft. Lượt đã chạy KHÔNG đạt AC: xem [receipt](../runtime-02/README.md), raw FAILED/UNKNOWN giữ nguyên. Không dùng draft làm quyền retry sau memory stop. Driver tương lai run_bounded.py/window_plan.py đã sửa timing theo F-clock, mới kiểm offline; cần review và scope/inventory mới trước khi dùng. Không giảm stop RAM1GiB hoặc thay ngưỡng sau xem dữ liệu.
