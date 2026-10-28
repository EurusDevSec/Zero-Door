# Issue — DDoS L7 và cạn tài nguyên đúng mục tiêu

## Handoff đổi phạm vi — 28/10/2026

Hoàng yêu cầu dừng ZER-43 và chuyển ZER-14/43/44/45 cùng ZER-15 sang bổ sung theo [SCOPE](../../SCOPE.md). Không thực hiện phiên chẩn đoán 60 phút từng đề xuất; mọi proposal/runtime phía dưới là lịch sử, không cấp quyền chạy mới. Giữ runtime07 AC NOT_MET, resource rollback đã kiểm nhưng overall cleanup INCOMPLETE do business0/3. Không thay raw evidence, không mở thêm DNS/CPU/load. Gói này chỉ sửa tài liệu và metadata Linear, chưa commit/push/merge.

[Milestone R2](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R2-chaos-scenarios/README.md) · [Checkpoint](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/NOW.md)

**Issue Linear:** [ZER-14](https://linear.app/zero-door/issue/ZER-14/ddos-l7-va-can-tai-nguyen-djung-muc-tieu). Nguồn đối chiếu: `R2-T02`. Ghi chú này giữ yêu cầu kỹ thuật và bàn giao; AC/trạng thái/lịch hiện hành đọc issue Linear.

## Phạm vi kỹ thuật

Chưa mở bước sửa mã. Khi giao bước cụ thể, ghi danh sách đường dẫn được sửa (kể cả test/probe/schema), owner và base HEAD trong mục Phạm vi phiên này. Bản kế hoạch không tự cấp quyền sửa mọi file liên quan.

## Đầu ra và cách chia issue

| Nguồn | Đầu ra / bước nghiệm thu | Liên kết Linear / checklist |
| --- | --- | --- |
| R2-T02-S01 | Cho HTTP flood đi qua route/cổng được giám sát, có RPS và thời lượng giới hạn. | [ZER-43](https://linear.app/zero-door/issue/ZER-43/djua-http-flood-qua-djung-route-djuoc-giam-sat) |
| R2-T02-S02 | Tạo CPU exhaustion trên workload mục tiêu, giới hạn tài nguyên rõ ràng. | [ZER-44](https://linear.app/zero-door/issue/ZER-44/gay-cpu-exhaustion-tren-djung-workload-muc-tieu) |
| R2-T02-S03 | Kiểm tra cleanup, traffic bình thường và memory variant nếu đưa vào protocol. | AC của [ZER-14](https://linear.app/zero-door/issue/ZER-14/ddos-l7-va-can-tai-nguyen-djung-muc-tieu) |
| R2-T02-S04 | Chuẩn bị tải C0/C1 cùng biến thể C2/C4 có triệu chứng chồng lấp. | [ZER-45](https://linear.app/zero-door/issue/ZER-45/dung-case-catalog-co-trieu-chung-chong-lap) |

## Yêu cầu kiểm chứng từ kế hoạch nguồn

### R2-T02-S01

Metric và log trên đúng đường giao dịch; tác động latency/error có thể tái hiện.

### R2-T02-S02

CPU/latency/error của chính dịch vụ bị tác động; KPI CPU target >80% (DOCX P179) có mẫu số, cửa sổ và attribution rõ; không suy từ pod stress riêng.

### R2-T02-S03

Target trở lại baseline; cleanup có return code và kiểm tra tài nguyên còn sót, không giữ SUCCESS khi cleanup lỗi mà giấu lỗi. Memory variant có bằng chứng hoặc quyết định loại khỏi protocol.

### R2-T02-S04

Case catalog, ground truth/action set và seed/tải tái lập; tách biến thể pilot với đánh giá, không giả lập metric.

## Phụ thuộc cần đối chiếu

[R0-T02](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R0-foundations/local-lab.md), [R1-T01](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R1-measurement/event-contract.md), [R1-T04-S01](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R1-measurement/guards-and-ci.md) (mục nguồn trong ghi chú), [R0-T04](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R0-foundations/research-questions.md).

Đây là prerequisite candidate; đọc contract/evidence trước khi tạo relation, không chặn theo thứ tự thư mục.

## Bàn giao kỹ thuật

Chưa có bàn giao thực thi mới. Khi thực hiện, ghi issue Linear và thời điểm đọc AC, HEAD/dirty, phạm vi file/thao tác, kiểm tra/kết quả, evidence, giới hạn và bước tiếp theo. Theo [WORKFLOW](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/WORKFLOW.md); trạng thái, lịch và phân công cập nhật trên Linear.

## Gói kế tiếp duy nhất — ZER-43 cho Claude triển khai offline — 27/10/2026

### Outcome, quyền và thứ tự

Hoàng yêu cầu lấy từng issue ra làm tuần tự, không làm nhiều issue cùng lúc. Gói đang chọn là
[ZER-43](https://linear.app/zero-door/issue/ZER-43/djua-http-flood-qua-djung-route-djuoc-giam-sat),
thuộc ZER-14 AC-01. Chưa mở ZER-44 (CPU), ZER-45 (catalog) hoặc ZER-15 (phối hợp).
Theo WORKFLOW: Claude thực hiện xuyên suốt, Codex review độc lập rồi retest phần sửa.
Không gửi tự động sang chat khác. Hoàng chuyển prompt ở cuối để bắt đầu writer Claude.

AC sống đã đọc qua linear_zero_door ngày 27/10: metric/log trên đúng đường giao dịch,
RPS và thời lượng giới hạn, tác động latency/error tái hiện được. ZER-43/14/15 Todo;
ZER-6/9/12 đã read-back Done trong phiên nghiệm thu trước. ZER-13 Done không đóng G2.
Không giảm AC thành “gửi được request”, “counter tăng”, SUCCESS executor hay chỉ offline test.

Quyền gói hiện tại: nguồn/test/docs và kiểm offline, chuẩn bị một lượt lab cụ thể sau review.
Chưa build/import image, apply/scale/restart, phát Kafka, chạy tải lab, gọi model/cloud, Git publication
hoặc đổi live Linear. Việc Hoàng nói làm tuần tự không tự mở các quyền đó.
Bản runtime đề xuất phải review được trước khi xin quyền chạy; không xin lại cho từng sửa nhỏ trong gói offline.

### Baseline và phát hiện đã xác minh trực tiếp

- HEAD `9567830020954bf3f30fd5a74240747be0c8ec1c`, nhánh `zer-42-bounded-sqli`;
  origin/main đã fetch ở `26872976813c83699973d9e42235c2e985175d76`, tree trùng HEAD.
  Dirty gồm các tài liệu R0/R1/resource/AGENTS, note SQLi/NOW và publication receipt; giữ nguyên.
  Claude phải ghi lại Git thật và hash trước sửa; không reset/stash/clean hoặc stage toàn bộ.
  Nhánh triển khai dùng mã issue `zer-43-monitored-http-route` từ main đã xác minh nếu chuyển nhánh giữ được dirty.
- Python `nemesis.command_guard.url_valid` chỉ nhận frontend Service DNS; `CommandGuard.command`
  lấy URL mặc định cũng trực tiếp frontend. Go `validation.parsed/Resolve` và
  `HTTPFloodExecutor.Execute` tái kiểm trực tiếp frontend. Chỉ đổi policy JSON sang Traefik hiện sẽ bị từ chối.
- `infrastructure/manifests/target-app-ingress.yaml`: class traefik, / → target-app/frontend:80.
  `verify-local-lab.sh` đã dùng `http://traefik.kube-system.svc.cluster.local/` để kiểm ingress nội bộ.
  Đi qua DNS Service này tránh dùng cổng host hoặc mục tiêu ngoài lab.
- `traefik-values.yaml` có JSON access log, giữ User-Agent, có service metrics/honorLabels và scrape15s.
  Gaia đọc `traefik_service_requests_total` và duration histogram theo backend
  `target-app-frontend-80@kubernetes`. Chưa kiểm runtime mới trong lượt chuẩn bị này.
- Executor đã có một shared ticker, cap RPS≤100/duration≤600/concurrency≤50/request≤60000,
  redirect không follow, response đọc≤64KiB, lỗi vẫn tiêu budget; dispatcher serialize/replay ledger.
  Đây là trần kỹ thuật cũ, không phải quyền dùng trần đó trong lab.
- HTTP result hiện chỉ đếm requestsSent/error tổng; chưa có mapping request trung lập nối command với access log.
  Không coi những guard có sẵn là bằng chứng traffic route/effect.
- GitNexus context/query/context đã dùng cho navigation. Index vẫn pin `7db9d9f`, thiếu ZER-42;
  refresh khởi chạy nhưng không hoàn tất và đã dừng session riêng. Không có claim graph-current hoặc zero-impact.
  Mọi kết luận ở đây đối chiếu nguồn trực tiếp; không dựa danh sách caller vắng trong graph.

### Phạm vi file cho writer, và nguồn chỉ đọc

Cho phép sửa tối thiểu các đường sau khi hydrate và ghi scope:
- `agent-orchestrator/nemesis/command_guard.py`
- `chaos-worker/internal/validation/target.go`, `target_test.go`
- `chaos-worker/internal/guard/policy.go`, `guard_test.go` và một `http_route_test.go` mới nếu cần
- `chaos-worker/internal/attack/http_flood.go`, `executor.go` (chỉ additive HTTP raw summary),
  `guards_test.go` và một `http_route_test.go` mới nếu cần
- `chaos-worker/cmd/main.go` (wiring endpoint đã được policy duyệt)
- `tests/test_command_guards.py`; `tests/test_http_route.py` và
  `tests/fixtures/zer43/http-route-cases.json` mới cho parity nếu cần
- `.github/workflows/ci.yml` chỉ thêm invocation test mới vào matrix đang có
- `docs/evidence/ZER-43/` (receipt, offline logs, fail-before, source hashes, runtime preparation/checker);
  `docs/runbooks/http-load.md` mới; nối note này và prepend NOW.

Đọc source/config/measurement cần thiết nhưng không sửa resource profile, WSL, Docker/k3d,
Traefik shared values/Ingress/NetworkPolicy, schema/scorer/probe definition để ép kết quả, nguồn SQLi
hoặc evidence ZER-41/42. Nếu thật sự cần sửa ngoài allowlist, gom lý do/ảnh hưởng trong handoff;
tiếp tục phần độc lập trước, không tự đổi thiết kế hoặc thêm target.
Codex lượt chuẩn bị này chỉ nối note/prepend NOW và scratch; không sửa code/CI.

### Thiết kế để triển khai và review

1. Giữ logical target `target-app/frontend`. Endpoint ZER-43 duy nhất:
   `http://traefik.kube-system.svc.cluster.local/` (HTTP80, root, không credential/query/fragment/encoded path).
   Không mở generic proxy URL, arbitrary host/path/port hoặc target kube-system. Policy khóa đúng route;
   thiếu/khác route phải từ chối hoặc lấy endpoint từ policy theo hợp đồng đã test, không âm thầm quay về Service trực tiếp.
2. Dùng pin URL trong allowlist policy làm opt-in, không đổi toàn bộ policy legacy sang ingress.
   Parser chỉ nhận hai authority cố định (legacy frontend và ingress chính xác); Policy.Admit/CommandGuard
   vẫn bắt URL bằng route của đúng frontend. Executor nhận endpoint được cấu hình từ policy và tự recheck
   độc lập trước gửi; không chỉ rộng parser rồi cho executor dùng cả hai đường bất kể policy.
   Đảm bảo không HTTP-load được cartservice hoặc route agent qua proxy. Legacy direct-route chỉ là regression
   compatibility; không dùng làm bằng chứng AC ZER-43.
3. Python/Go canonicalization phải parity, gồm port80 tường minh, authority/case, URL trống, trailing colon,
   scheme, userinfo, escaped path, query/fragment rỗng, redirect, suffix DNS và cross-service mismatch.
   Sai config/namespace/target phải fail trước transport. Giữ strict JSON/MAC/context/one-active/replay.
4. Giữ một budget toàn command, không chia lại cap theo worker/retry. Không tăng trần cũ, tự retry hoặc
   auto-escalate RPS khi effect chưa thấy. Cancel/deadline phải dừng và join mọi goroutine, đóng body/idle connection.
   Đếm attempt kể cả network error; không nhầm counter cap với “request đến backend”.
5. Bổ sung neutral per-request correlation (random prefix + sequence hoặc tương đương) mà access log hiện giữ được,
   ví dụ User-Agent trung lập. Không đưa variant, fault schedule, expected verdict, đáp án hay H ground truth vào O.
   Raw F summary có prefix/attempt count/timing/error count hữu hạn, không chứa effect verdict;
   tránh nhét tối đa60000 response vào Kafka. Không nhận header tùy ý từ operator hoặc để ID tạo log injection.
6. Effect được đánh giá từ probe nghiệp vụ độc lập + Traefik raw samples theo cùng cửa sổ baseline/load/recovery,
   không từ SUCCESS executor, mock latency hoặc nhãn attack. Reuse measurement contract; clock/missing/reset
   phải được phản ánh UNKNOWN/INVALID phù hợp. Không có latency/error effect thật thì chưa đạt AC.
7. Chuẩn bị collector/reconciler offline-testable: giữ request correlation/UA, RouterName/ServiceName/status/duration,
   histogram/count delta và query_range raw với exact label/timezone/window, no NaN-as-zero.
   Backend expected từ manifest; đếm ingress log rồi đối chiếu sent/errors/dropped, không ép bằng nhau nếu thiếu log.
   Lưu nguồn/backend, image/config hashes, build vs observed imageID và context.
8. Baseline/after dùng cùng route, cùng probe/cadence/config. Chốt ngưỡng latency/error và minimum coverage trước
   lần load; liên hệ SLO/measurement đã review, không chọn ngưỡng sau khi nhìn kết quả.
   Case không effect hoặc thiếu metric/log phải báo trung thực và không tăng tải trong cùng quyền.
   Chưa cần C0/C1/C2/C4 catalog, CPU stress, memory hoặc combined-run.

### Kiểm offline bắt buộc trước bàn giao

- Fail-before trên bản nguồn trước sửa chứng minh ingress bị từ chối và/hoặc thiếu correlation; không dùng mutant
  thay actual-before khi có bản nguồn thật. Giữ snapshot/hash; không sửa artifact cũ.
- Python→signed command→Go admission→fake transport chạy endpoint đã pin; test mismatch bị từ chối ở cả hai biên.
  Test fake transport không được gọi network lab. Các vector URL dùng cùng fixture hai ngôn ngữ.
- Verify shared RPS/attempt/concurrency/duration cap, cancel giữa in-flight, zero calls sau return, redirect denied,
  body/read/transport failure, malformed neutral ID, config invalid và policy pin không bị bypass.
- Offline metrics reconciliation phải phân biệt baseline/load/recovery, zero traffic/missing series/counter reset/
  wrong backend/partial log; giữ expected effect UNKNOWN khi thiếu proof.
- Chạy existing Python guards/integration/modes và SQLi regression trên hai production pin đã có;
  Go `go test ./...`, `go vet ./...`, `gofmt` sạch. Race bằng Linux CI; không claim Windows đã race nếu toolchain không hỗ trợ.
  Thêm test mới vào CI đang có; YAML/diff/secret check theo scope.
- Paths Python đã xác minh ở checkout:
  `scratch/zer12/production-nemesis/Scripts/python.exe`,
  `scratch/zer12/production-hephaestus/Scripts/python.exe`.
  Không cài dependency toàn máy hoặc dùng Python thiếu kubernetes rồi quy lỗi cho source.

### Envelope lab phải chuẩn bị sau offline, chưa được thực thi

Đề xuất khởi đầu để reviewer đánh giá: tối đa2 lượt tuần tự, mỗi lượt baseline60s/load30s/recovery120s;
load≤20RPS/concurrency2/600attempt; tổng executor≤1200attempt, probe/control≤400attempt, không retry ẩn.
Tổng cửa sổ≤20min gồm reserve cleanup5min. Đây là đề xuất chưa chốt runtime, không là trần mới của policy chung.
Phải inventory/profile tài nguyên hiện tại và chứng minh probe/actor overhead nằm trong ngân sách trước khi xin quyền.
Không đổi giới hạn frontend/WSL để tạo effect, không enable healer/AI hoặc traffic khác cùng cửa sổ.

Bản xin quyền sau review phải nêu chính xác workload/namespace/image/topic/ownership, command/request counts,
probe cadence/ngưỡng/coverage, expected metric labels, preflight và stop conditions:
target/route mismatch, thiếu telemetry, budget/time exceeded, pod restart ngoài dự kiến,
business baseline không đạt, memory pressure vượt ngưỡng đã chốt hoặc cleanup không xác minh.
Không auto-retry effect đến xanh.

Cleanup: stop producer và actor/consumer thuộc run trước xóa topic, poll absence; giữ return code/error,
không xóa topic/shared resources không chứng minh ownership. Capture before/after deployment UID/replica/image,
PVC3 UID/volume và baseline traffic. Không gọi reset toàn hệ thống, restore từ phỏng đoán hoặc SUCCESS khi cleanup lỗi.
Artifact collector/harness tự kiểm offline được; chưa apply/build/import/run trong gói offline.

### Đầu ra và prompt giao Claude

Claude trả một gói `READY_FOR_CODEX_REVIEW_OFFLINE` hoặc `PARTIAL` có lý do cụ thể:
HEAD/dirty/scope, changed-path/hash manifest, AC→test→result, actual-before/after, logs hai pin/Go,
giới hạn và một envelope lab review được. Source ready không đánh dấu AC runtime hoặc Done.
Codex đọc cả package + consumer trực tiếp, gom finding, Claude sửa gom rồi Codex retest.
Sau đó mới quyết định review/runtime/publication theo quyền thực sự.

```text
Tiếp nhận R:\_Projects\Eurus_Workspace\zero_door theo AGENTS và delivery entrypoint.
Chỉ làm ZER-43, theo mục “Gói kế tiếp duy nhất — ZER-43 cho Claude triển khai offline — 27/10/2026”
trong docs/delivery/milestones/R2-chaos-scenarios/ddos-and-resource-exhaustion.md.
Bạn là writer duy nhất: hydrate Git/live AC, triển khai xuyên suốt nguồn + guard + trace + kiểm offline + CI wiring,
tự review/sửa gom và chuẩn bị envelope lab cụ thể. Giữ nguyên dirty ngoài allowlist, ZER-41/42 và profile tài nguyên.
Không mở ZER-44/45/15, không chạy lab/build/import/model/cloud/Git publication/Linear.
Bàn giao toàn gói READY_FOR_CODEX_REVIEW_OFFLINE hoặc PARTIAL có evidence và giới hạn; Codex sẽ review độc lập.
```

### Bàn giao Claude — ZER-43 offline — READY_FOR_CODEX_REVIEW_OFFLINE / PARTIAL — 27/10/2026

Claude (writer) đã triển khai xuyên suốt gói offline ZER-43: nguồn + guard + trace + kiểm thử + CI wiring + runbook.
Base HEAD `9567830`, nhánh `zer-42-bounded-sqli`; dirty ngoài allowlist/ZER-41/42/profile tài nguyên giữ nguyên;
staged rỗng; scratch gitignore. Chưa lab/build/import/model/cloud/Git publication/Linear; ZER-44/45/15 không mở.

- **Guard/route:** thêm route ingress giám sát duy nhất `http://traefik.kube-system.svc.cluster.local/` như một
  capability opt-in (`validation.ValidateHTTPRoute` / `command_guard.http_route_valid`, `Policy.HTTPRoute` /
  khối `httpRoute`, nhánh admit additive). Parser hai authority cố định (frontend legacy + ingress), executor
  recheck pin độc lập (`ApprovedRoute`) trước gửi; near-miss không bypass về frontend trực tiếp. Logical target
  giữ `target-app/frontend`; kube-system không là target.
- **Trace:** correlation trung lập `zd-l7/<prefix>-<seq>` (crypto/rand, hex) trên User-Agent access log giữ; raw F
  summary `HTTPLoadObservation` additive (prefix/attempt/failure/timing, không verdict). Legacy byte-identical.
- **Checker:** reconciler offline thuần `docs/evidence/ZER-43/runtime-prep/http_route_reconciler.py` — effect từ
  probe độc lập + Traefik raw ba cửa sổ, không từ SUCCESS executor; thiếu/NaN/reset → UNKNOWN; misrouted/dropped
  báo trung thực.
- **Kiểm offline:** Go `go test ./...`/`vet`/`gofmt` sạch (race chỉ Linux CI); Python hai production pin
  `test_command_guards`/`modes`/`integration`/`sqli_executor`/`http_route` đạt; Bandit reconciler 0; fail-before
  trên bản committed (ingress bị từ chối, `ValidateHTTPRoute` chưa tồn tại). CI thêm invocation vào `r2-fixture`.
- **Evidence:** [receipt](../../../evidence/ZER-43/README.md), [fail-before](../../../evidence/ZER-43/fail-before.md),
  [source-hashes](../../../evidence/ZER-43/source-hashes.txt), [lab-envelope](../../../evidence/ZER-43/runtime-prep/lab-envelope.md),
  runbook [http-load](../../../runbooks/http-load.md).

PARTIAL: AC runtime chưa đạt (chưa lab); CI Linux/`-race`, image/topology, owner acceptance chưa có. ZER-43 và cha
ZER-14 giữ In Progress. Codex review độc lập cả package + consumer, gom finding; Claude sửa gom rồi Codex retest.

### Codex audit + sửa trực tiếp theo Hoàng — 27/10/2026

Đã review toàn gói offline ZER-43 và consumer trực tiếp; sửa các lỗi metric không chặn verdict/sai identity,
probe coverage và dữ liệu thiếu, log attribution trùng/sequence sai, cấu hình cửa sổ/ngưỡng, cùng parser Python
C0 khác Go. Regression thực trước sửa fail (44 subcase failures/2 errors); sau sửa Go6/vet/gofmt, năm suite
Python hai pin (8/3/13/24/18 mỗi pin), Bandit đều đạt. [Audit/evidence](../../../evidence/ZER-43/README.md).
Giữ HEAD 9567830/staged rỗng, dirty ngoài scope/ZER-41/42 nguyên. Chưa lab/publication/Linear.
OFFLINE_CORRECTIONS_VERIFIED / PARTIAL_RUNTIME: envelope còn phải chốt inventory/identity/ngưỡng/cadence/collector,
sau đó review/quyền lab riêng; CI Linux/race, runtime effect/cleanup, merge và Hoàng acceptance còn thiếu.
Không mở ZER-44/45/15. Startup safeguards đã thành bước bắt buộc của AGENTS/CLAUDE/delivery entrypoint.

Kiểm cuối sau resume: startup/import, CI wiring/YAML, source hashes, diff-check đều PASS; HEAD/staged và
hash dirty ngoài phạm vi giữ nguyên. Receipt chi tiết ở evidence ZER-43/audit-offline/checks.json.


### Bàn giao ZER-43 runtime — 27/10/2026

Hoàng giao hoàn thành tiếp; đã chạy bounded local với production worker source/binary parity + Python guard/signer/Kafka riêng. [Receipt](../../../evidence/ZER-43/runtime-02/README.md): warm-up đầu fail được giữ, sau3/3 healthy thì thực hiện493 attempt/30s,20RPS,concurrency2;492 ingress joins đúng backend,1 chưa thấy. Fixed-window harness Codex trễ Kafka13.43s khiến128 log ngoài window; memory guard host<1GiB dừng recovery. Primary INVALID/UNKNOWN_EFFECT, không coi SUCCESS/NO_EFFECT hoặc Done. Cleanup live CLEAN; toàn phiên128 probe/control, shared workload/PVC/restart/topic set nguyên.

Đã sửa future driver/window rule (F-clock, preregister trước publish; không đổi windows/verdict cũ), regression4×2 pin đạt. Future driver chưa runtime/review độc lập. HEAD9567830/staged rỗng; production source và dirty ngoài scope giữ nguyên. ZER-43 chưa sẵn sàng publication; cần RAM host ổn định, review/chốt scope chạy hợp lệ với driver sửa, effect tái hiện/cleanup, LinuxCI/race và review/merge/Hoàng acceptance. Không mở ZER-44/45/15, không model/healer/Linear/Git publication.


### Bàn giao ZER-43 — gói được Hoàng duyệt sau giải phóng RAM, 27/10/2026

Runtime03 xác nhận RAM giữ ổn định, F-clock đã sửa;20RPS load không crossing, recovery còn lỗi. Đã chuẩn bị manifest DNS exact-name và scope80RPS/concurrency10/30s; Hoàng trả “Duyệt toàn bộ gói”, authority ở [runtime04](../../../evidence/ZER-43/runtime-04/authorization.json).

Đã áp infrastructure/manifests/local-coredns-custom.yaml (chỉ metadata.google.internal. NXDOMAIN), auto-reload, DNS positive controls,baseline120s12/12; giữ làm baseline mới. Production Go/Python source không đổi,binary observed khớp. Lượt1 có2087attempt/30s,2086 log đúng backend,1unobserved; chưa crossing2000ms/error0.05. MemoryPSI8.06>5 dừng recovery khi RAM vẫn đủ; không tự lặp lượt2. Cleanup CLEAN,shared topic/deployment/PVC/restart nguyên,business3/3. [Receipt](../../../evidence/ZER-43/runtime-04/README.md) và derived normalization giữ UNKNOWN_EFFECT/AC NOT_MET; guard-cancelled mẫu không tính thành service failure, raw được giữ.

Đã đọc cgroup sau stop và idle120sPSI0, chưa đủ delta để chỉ ra nguồn stall. Chưa đổi WSL/RAM/CPU/guard hoặc chạy thêm tải. Bước tiếp theo là khoanh vùng pressure lúc worker/telemetry hoạt động với scope mới và phép đo phù hợp; không tăng tải đến xanh. Còn effect tái hiện/recovery đầy đủ,LinuxCI/race,review/merge/Hoàng acceptance; không publication/LinearDone hoặc mở ZER-44/45/15.


### ZER-43 — chẩn đoán baseline sau Hoàng yêu cầu tiếp tục, 27/10/2026

[Receipt](../../../evidence/ZER-43/pressure-diagnostic-03/README.md): không HTTP load;32mẫu VM/pod cgroup trong152s, một Kafka read heap128MiB và12historicalquery. Probe home đầu tiên timeout3008ms khi PSI kề0, không CPU-throttle delta của frontend/cart/Redis. Trace tới getCart bị contextcancel; DNS/NAT/endpoint đúng và hai TCP handshake từ frontendnamespace thành công sau đó. Chưa chứng minh root cause hoặc lý do PSI runtime04; không đổi RAM/CPU/DNS, không restart. Resource cleanupCLEAN nhưng business baseline NOT_HEALTHY, AC NOT_MET. Hai lỗi preflight launcher/parser trước đó giữ nguyên,0HTTP/0Kafka.

Đã chuẩn bị [gói đề xuất runtime05](../../../evidence/ZER-43/pressure-diagnostic-03/next-run-proposal.md): đúng1frontend restart kiểm giả thuyết gRPC client, baseline120s, conditional tối đa2×80RPS/30s/con10 cùngguard/cleanup20min; không tăng caps/ngưỡng. Source/scope9test×2pin/Bandit offline đạt, source40/binarypin và approval gate thêm; chưa review/runtime độc lập. NOT_APPROVED/NOT_RUN tại handoff, đã hỏi Hoàng vì scope trước loại frontend changes và runtime04 đã kết thúc. Chưa Git/Linear/publication, không mở issue khác.

### Tiếp nối ZER-43 runtime05 và proposal06 — 27/10/2026

Hoàng duyệt gói05; đã restart riêng frontend đúng1lần, DNS reuse nguyên, warmup timeout3015ms nên dừng trước baseline/load:0attempt. Actor/policy/topics/tunnel sạch, specs/PVC/sharedtopics nguyên, business0/3 nên overallcleanupINCOMPLETE. [Receipt](../../../evidence/ZER-43/runtime-05/README.md) giữ failure/raw và coverage gap watcher chưa chạy khi warmupfail. Không coi timeout không có load là effect.

CoreDNS và frontend product trace xác nhận hai tên bare optional adservice./recommendationservice. đang upstreamtimeout; chưa kết luận duy nhất cho cart/checkout/PSI. Đã chuẩn bị [proposal06](../../../evidence/ZER-43/runtime-05/next-run-proposal.md): thêm đúng1keyDNS/twoexactnames, auto-reload và rollback ownership/UID/resourceVersion,120s12/12baseline rồi conditional2×80RPS/30s/con10,≤4800attempts/20min/cùngguard.16offlinecase×2pin/Bandit đạt; watcher trước warmup, rollbackreload trước postcleanupbusiness. NOT_APPROVED/NOT_RUN; canonicalmanifest/liveDNS chưa đổi. HEAD9567830/stagedrỗng,40sourcepins và4265file cũ giữ nguyên. ACNOT_MET/publicationNOT_READY; LinuxCI/race, effect tái hiện/recovery, review/merge/Hoàng acceptance còn thiếu. Không mở issuekhác/Git/Linear/model/healer/cloud.

### Tiếp nối ZER-43 runtime06 — 28/10/2026 00:00–00:04 +07

Hoàng duyệt toàn gói exactoptionalDNS; đã thêmkeyatomic nhưng memoryPSI5.22>5 chặn khi chờreload, trướcbaseline/actor/topic/load:0attempt. Rollback chỉkey/ownerannotation mới. RawcleanupINCOMPLETE/exit2 vì khôngthấyreloadack; giữnguyên. Readback sauđóAPI/mountmetadata-only khớp,DNS4/4,business3/3/resources/spec/PVC/restart khôngđổi. [Evidence](../../../evidence/ZER-43/runtime-06/README.md). Canonicalmanifestcandidateahead-of-live, chưaclaimDNSfixdeployed.

Pressure4batches14.35s cóswap/directreclaim/compaction; PrometheusTSDBblockwrite/headGC/WALcheckpoint/compaction trùngcửa sổ, podPSI/directreclaim rõnhất; làhypothesiscontributor, chưarootcauseduynhất. TXT_grpc_config.recommendationservice. timeout cũngxuấthiện, ngoài2barenamecandidate; khôngtựmởDNSscope. Guard/ngưỡnggiữnguyên, khôngretrytronggóiđãdừng. ACNOT_MET/publicationNOT_READY. ChưaGit/Linear/model/healer/cloud/issuekhác. Bước kếtiếp chỉphântích/chuẩnbịscope giải quyếtbaseline/maintenance/reloadevidence; runtime mới cầnquyềnmới.

### Chuẩn bị baseline-only07 sau Hoàng đồng ý tiếp tục — 28/10/2026

Đã phân tích evidence06 và upstream CoreDNS1.12.0/gRPC; correction: thiếu reloadack không đủ kết luận rollback sai, phải xác minh API/mount/runninghash/reloadfailurecounter. TXT recommendationservice đã có trace thật; tagfrontend tuyên bố grpc1.78.0 và TXT conditional, chưa biết compiledimage; không suy version/hành vi từ1.67.1. Candidate riêng cho2barenames và2TXT-onlyserviceconfignames, giữmetadata/forwarder; canonical/live không đổi ở lượtprep.

[Baseline prep07](../../../evidence/ZER-43/baseline-prep-07/README.md) gồm19offlinecase×2pin/Bandit đạt, actual06PSI/maintenancefixture vẫn bịreject. [Gói đề xuất](../../../evidence/ZER-43/baseline-prep-07/next-run-proposal.md) chỉ baseline: fixed120spreflight/maintenanceadmission, DNSatomic/readback,120s12/12business, cleanup;0load/≤120HTTP/24DNS/15min/reserve4min. Khôngretrytớixanh/tắtPrometheus/nớiguard. NOT_APPROVED/NOT_RUN; baselineVERIFIED cũngkhôngđóngAC43. Giữsinglewriter/HEAD9567830/stagedrỗng/evidencecũ, khôngGit/Linear/model/healer/cloud/issuekhác.

### Thực hiện baseline-only07 sau Hoàng duyệt — 28/10/2026

[Runtime07](../../../evidence/ZER-43/runtime-07/README.md): preflight120s13mẫu/maintenance/profile đạt, DNS API/mount/runningSHA512 đổi đúng và10controls pass, reloadfailure0. Nhưng homewarmup3000.8ms timeout, khôngđạt120sbusinessbaseline,0load. Rollbackkey/owner vềmetadata-only xácminhAPI/mount/oldhash;14HTTP/18DNS/16metric+mountread, specs/PVC/restart/tunnel giữđúng. Postbusiness0/3healthy (mộtcomplete2358.97ms vẫn>2000), cleanupINCOMPLETE đượcgiữ. Sourcecandidatefour-namesahead-of-live, khôngclaimdeployed.

Trace sessionkhớp cho thấycartGetCarttới2.622s sauHTTPstart, chỉcòn0.375s trước cancel. CartCPU200mlimit có1.996sthrottle trong118scounterwindow; chỉlàlead, chưaphângiảiđượcđoạntrướccart/client/backend/Redis. OptionalDNS vàPrompressure khôngđủgiảithíchlỗiwarmup07. Cần scope chẩnđoán RPC/CFS hẹp quanhmộtgiao dịch trước khi sửaresources hoặc thửtải. Khôngretrygói07/khôngthêmDNS/nớiguard; ACNOT_MET/publicationNOT_READY, chưaGit/Linear/model/healer/cloud/issuekhác.
