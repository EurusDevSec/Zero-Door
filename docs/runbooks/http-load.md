# Runbook — L7 HTTP-load qua đúng route được giám sát (ZER-43)

Issue: [ZER-43](https://linear.app/zero-door/issue/ZER-43/djua-http-flood-qua-djung-route-djuoc-giam-sat) (ZER-14 AC-01).
Gói này **chỉ offline**: nguồn + guard + trace + kiểm thử + CI, chưa chạy lab/build/apply/publication. Lab envelope
đề xuất ở cuối phải được **duyệt riêng** trước khi xin quyền chạy (không dùng lại quyền ZER-41/42).

## 1. Route duy nhất được giám sát

Endpoint ZER-43 duy nhất: `http://traefik.kube-system.svc.cluster.local/` (HTTP, cổng mặc định 80, path gốc,
không credential/query/fragment/encoded path, chữ thường canonical). Đi qua Service DNS này để Traefik access log
và `traefik_service_*` metrics quan sát được đúng đường giao dịch; host port 8080 → k3d LB → Traefik :80, trong
cụm Service đạt trên :80. Backend sau route là logical target `target-app/frontend`
(`target-app-frontend-80@kubernetes`); **kube-system không bao giờ là target**.

Không mở generic proxy URL, host/path/port tùy ý, hay target kube-system. Legacy direct-route
`http://frontend.target-app.svc.cluster.local/` chỉ giữ cho regression compatibility, **không phải bằng chứng AC
ZER-43**.

## 2. Guard: pin route như một capability opt-in

- **Parser hai authority cố định.** `validation.ValidateHTTPRoute` (Go) và `nemesis.command_guard.http_route_valid`
  (Python) chỉ nhận đúng ingress route trên; parser legacy `parsed`/`url_valid` (chỉ frontend) giữ nguyên. Vector
  canonicalization (port80 tường minh, authority/case, URL trống, trailing colon, scheme, userinfo, escaped path,
  query/fragment rỗng, DNS suffix, cross-service) nằm trong `tests/fixtures/zer43/http-route-cases.json`, được cả
  Go và Python assert nên drift hai ngôn ngữ làm fail test.
- **Capability opt-in.** `Policy.HTTPRoute` (Go) / khối `httpRoute` (Python) vắng mặc định ⇒ lệnh ingress bị từ
  chối (`HTTP_ROUTE_DISABLED`). Khi bật, nó khóa đúng một endpoint; không mở rộng targets legacy. `Admit`/`command`
  nhận lệnh ingress trên nhánh additive riêng (`admitHTTPRoute` / `http_route_command`), giữ logical target
  `target-app/frontend`, customParams rỗng, một namespace `target-app`, và cap dùng chung
  (`maxDurationSec`/`maxConcurrency`/`rps`).
- **Executor recheck độc lập.** `HTTPFloodExecutor.ApprovedRoute` được wiring từ policy ở `cmd/main.go` khi
  capability bật; executor tự `ValidateHTTPRoute` lại target và so khớp `ApprovedRoute` **trước khi dựng request**.
  Rộng parser thôi không đủ route một tải: thiếu pin ⇒ `REJECTED`, zero send. URL ingress sai một ly (ví dụ
  `:8080`) không phải route giám sát nên không được admit như route đó, và rơi về legacy resolver rồi bị từ chối
  (không âm thầm quay về frontend trực tiếp).

## 3. Budget và vòng đời

Một budget toàn command (ticker + trần tổng attempt dùng chung giữa worker), redirect không follow, response đọc
≤64KiB, mỗi attempt (kể cả network error) tiêu budget. Cap kỹ thuật cũ giữ nguyên (RPS≤100/duration≤600/
concurrency≤50/request≤60000); ZER-43 **không tăng** trần, không retry ẩn, không auto-escalate RPS khi chưa thấy
effect. Cancel/deadline dừng và join mọi goroutine, đóng body/idle connection. `DisableKeepAlives` nên mỗi send
nối lại.

## 4. Trace: correlation trung lập + raw F summary

Mỗi request trên route giám sát mang User-Agent trung lập `zd-l7/<prefix>-<seq>`: `prefix` là 12 hex ngẫu nhiên
(crypto/rand) sinh một lần mỗi command, `seq` là số thứ tự attempt. Alphabet hex hạn chế nên không log-injection;
không nhận header tùy ý từ operator; không mang run/trial/variant id. Access log Traefik giữ User-Agent nên
reconciler map được từng dòng log về một attempt.

Raw F summary (`ResultDetails.HTTPLoad`, additive, `omitempty`) chỉ có: route, correlation prefix, attempt/failure
count hữu hạn, mốc startedAt/finishedAt. **Không** chứa effect verdict, variant, fault schedule, expected answer
hay H ground truth. `SUCCESS` chỉ mô tả việc gửi request, không phải fault-effect/recovery. Kết quả legacy giữ
nguyên byte (không UA, không HTTPLoad).

## 5. Reconciler/checker offline (`docs/evidence/ZER-43/runtime-prep/http_route_reconciler.py`)

Module **thuần, offline** (stdlib, không socket/file). Lab harness tương lai thu raw; reconciler biến raw thành
đánh giá effect reviewer tái tính được. Hợp đồng:

- Effect từ **probe nghiệp vụ độc lập + Traefik raw** trên cùng ba cửa sổ baseline/load/recovery; **không bao giờ**
  từ status executor. Dùng lại nhãn measurement contract: `CONFIRMED` / `CONFIRMED_NO_EFFECT` / `UNKNOWN_EFFECT`.
- Thiếu/mâu thuẫn ⇒ MISSING kèm lý do, giữ UNKNOWN. Mẫu metric thiếu/NaN **không** thành 0. Counter reset là
  UNKNOWN (không phải delta âm/0).
- Attribution: chỉ backend đúng (`ServiceName` từ manifest) + đúng correlation prefix mới được tính; prefix thấy
  trên backend khác là misrouting (UNKNOWN), không tính là đến đúng backend. Đếm log rồi đối chiếu sent/matched/
  dropped, **không ép bằng nhau** khi thiếu log.
- Ngưỡng latency/error và coverage tối thiểu là **input**, chốt trước load; module không tự chọn từ số đã quan
  sát. `CONFIRMED_NO_EFFECT` cần full coverage ba cửa sổ và recovery về baseline; thiếu ⇒ UNKNOWN.

### Hợp đồng input sau audit Codex (27/10/2026)

Mỗi `metrics[window]` là `{"service": "target-app-frontend-80@kubernetes", "metric": "traefik_service_requests_total", "samples": [[ts, value], ...]}`.
Collector phải lưu query/raw gốc và xác minh nhãn service trước khi chuẩn hóa; không tự gắn nhãn kỳ vọng vào series chưa kiểm.
Thiếu/sai identity, timestamp không tăng/ngoài cửa sổ, thiếu độ phủ, NaN, giá trị âm hoặc reset đều giữ UNKNOWN. Metric ở cả ba cửa sổ phải usable; counter load bằng 0 khi log có request là mâu thuẫn.
Probe cần timestamp hữu hạn, error boolean, latency hữu hạn không âm khi thành công; lỗi probe có thể thiếu latency.
Coverage tính theo các slot cadence khác nhau (ceil số slot); log cần sequence dương duy nhất và không vượt attempts.
Ngưỡng latency >0, error/coverage trong (0,1]; cửa sổ hữu hạn, có thứ tự và không chồng lấn.
`unobserved` là số attempt chưa thấy trong log; `dropped` giữ alias tương thích, không chứng minh network drop.
NO_EFFECT cần latency và error đều quan sát được, cùng coverage/recovery đã quy định.
Checker chỉ kiểm input đã cung cấp; collector và dữ liệu lab thật vẫn cần được review/kiểm riêng trước nghiệm thu.

## 6. Kiểm offline bắt buộc trước bàn giao

- Go `cd chaos-worker && go test ./... && go vet ./... && gofmt -l` (sạch). Race chỉ qua Linux CI (toolchain
  Windows thiếu cgo; không claim đã race trên Windows).
- Python hai production pin (`scratch/zer12/production-{nemesis,hephaestus}`):
  `tests/test_command_guards.py`, `tests/test_command_modes.py`, `tests/test_command_guard_integration.py`,
  `tests/test_sqli_executor.py` (regression), `tests/test_http_route.py`.
- Bandit `-lll -iii` trên reconciler: 0 finding.
- Fail-before trên bản nguồn committed (không mutant): xem [fail-before.md](../evidence/ZER-43/fail-before.md).
- CI: thêm `tests/test_http_route.py` (hai pin, job `r2-fixture`) và Bandit reconciler vào matrix hiện có.

## 7. Envelope lab đề xuất — CHƯA được thực thi

Đề xuất để reviewer đánh giá (xem [lab-envelope.md](../evidence/ZER-43/runtime-prep/lab-envelope.md)): tối đa 2
lượt tuần tự, mỗi lượt baseline 60s / load 30s / recovery 120s; load ≤20 RPS / concurrency 2 / ≤600 attempt; tổng
executor ≤1200 attempt, probe/control ≤400 attempt, không retry ẩn; tổng cửa sổ ≤20 phút gồm reserve cleanup 5
phút. Đây là **đề xuất chưa chốt runtime**, không là trần mới của policy chung. Phải inventory/profile tài nguyên
và chứng minh probe/actor overhead trong ngân sách trước khi xin quyền; không đổi giới hạn frontend/WSL để tạo
effect, không enable healer/AI hay traffic khác cùng cửa sổ.

Stop conditions (xin quyền phải nêu rõ): target/route mismatch, thiếu telemetry, vượt budget/time, pod restart
ngoài dự kiến, business baseline không đạt, memory pressure vượt ngưỡng đã chốt, cleanup không xác minh. Không
auto-retry effect đến xanh. Cleanup giữ return code/error, poll absence, capture before/after
deployment UID/replica/image và baseline traffic; không SUCCESS khi cleanup lỗi.
