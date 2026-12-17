# ZER-43 — HTTP-load qua đúng route được giám sát — READY_FOR_CODEX_REVIEW_OFFLINE / PARTIAL

**Verdict: READY_FOR_CODEX_REVIEW_OFFLINE — 27/10/2026 (+07).** Gói **chỉ offline**: nguồn + guard + trace + kiểm
thử + CI wiring + runbook, cho [ZER-43](https://linear.app/zero-door/issue/ZER-43/djua-http-flood-qua-djung-route-djuoc-giam-sat)
(ZER-14 AC-01). **PARTIAL / chưa Done**: AC runtime chưa đạt — chưa có lab chạy thật nên chưa có bằng chứng
metric/log latency/error trên đúng đường giao dịch; CI Linux/`-race` và owner acceptance chưa có. Source ready
không đánh dấu AC runtime hay Done. ZER-44/45/15 không mở.

## Baseline Git

- HEAD `9567830020954bf3f30fd5a74240747be0c8ec1c`, nhánh `zer-42-bounded-sqli`; origin/main fetch
  `26872976813c83699973d9e42235c2e985175d76` (tree trùng HEAD).
- Dirty ngoài allowlist (tài liệu R0/R1/resource/AGENTS, note SQLi/NOW, publication receipt, learning/…) **giữ
  nguyên**. Không reset/stash/clean/stage toàn bộ. Staged rỗng khi bàn giao. Scratch (`scratch/zer43/…`) gitignore.
- Hash nguồn thay đổi: [source-hashes.txt](source-hashes.txt).

## Phạm vi file (đúng allowlist gói)

| File | Thay đổi |
| --- | --- |
| `chaos-worker/internal/validation/target.go` (+`target_test.go`) | Thêm `ValidateHTTPRoute` (route ingress giám sát, canonical) + test parity fixture. Parser frontend legacy giữ nguyên. |
| `chaos-worker/internal/guard/policy.go` (+`http_route_test.go`) | `HTTPRouteCapability` opt-in; validate endpoint; nhánh `admitHTTPRoute` additive. |
| `chaos-worker/internal/attack/executor.go`, `http_flood.go` (+`http_route_test.go`) | `HTTPLoadObservation` raw F summary (additive, omitempty); executor recheck route pin + User-Agent correlation trung lập. Legacy byte-identical. |
| `chaos-worker/cmd/main.go` | Wiring `ApprovedRoute` từ policy khi capability bật. |
| `agent-orchestrator/nemesis/command_guard.py` (+`tests/test_command_guards.py`) | Parity `http_route_valid`, khối `httpRoute`, `http_route_command`. |
| `tests/test_http_route.py`, `tests/fixtures/zer43/http-route-cases.json` | Parity canonicalization hai ngôn ngữ + test reconciler offline. |
| `docs/evidence/ZER-43/runtime-prep/http_route_reconciler.py` | Checker/reconciler offline (thuần, stdlib). |
| `.github/workflows/ci.yml` | Thêm `tests/test_http_route.py` (hai pin, `r2-fixture`) + Bandit reconciler vào matrix hiện có. |
| `docs/runbooks/http-load.md`; `docs/evidence/ZER-43/*` | Runbook + receipt/fail-before/hashes/lab-envelope. |

Đọc nhưng **không sửa**: resource profile, WSL, Docker/k3d, Traefik shared values/Ingress/NetworkPolicy,
schema/scorer/probe definition, nguồn SQLi, evidence ZER-41/42.

## AC → test → kết quả

| Yêu cầu AC-01 (ZER-14) | Cơ chế | Test |
| --- | --- | --- |
| Metric/log trên **đúng đường giao dịch** | Route pin duy nhất `traefik.kube-system.svc.cluster.local/` → backend `target-app-frontend-80@kubernetes`; correlation UA access log giữ | `TestHTTPRouteCanonicalizationParity`, `TestHTTPRouteCorrelationAndRawSummary`, `test_http_route.py` reconciler attribution |
| RPS và thời lượng **giới hạn** | Budget dùng chung + cap cũ; cancel/deadline join; redirect deny; mỗi error tiêu budget | `TestHTTPRouteRedirectDeniedAndLegacyUnchanged`, `TestHTTPRouteCancelledNoSend`, `TestHTTPSharedBudgetErrorsAndRedirectDeny` |
| Tác động latency/error **tái hiện được** | Reconciler từ probe độc lập + Traefik raw ba cửa sổ; UNKNOWN khi thiếu/reset; không từ SUCCESS executor | `ReconcileTests.*` (CONFIRMED / CONFIRMED_NO_EFFECT / UNKNOWN / PROBE_GAP / MISROUTED / dropped / never-from-executor) |
| Không giảm AC thành "gửi được request" | SUCCESS chỉ là việc gửi; effect là verdict độc lập; AC runtime vẫn PARTIAL | receipt này + [lab-envelope](runtime-prep/lab-envelope.md) |

## Actual-before / after

[fail-before.md](fail-before.md): trên bản committed, Python từ chối ingress (`TARGET_URL`) và không có
`http_route_valid`; Go không compile test hợp đồng (`undefined: ValidateHTTPRoute`). Sau sửa, cùng hợp đồng đạt.

## Log kiểm offline (tự chạy)

- Go: `cd chaos-worker && go test ./...` 6 package **ok**; `go vet ./...` sạch; `gofmt -l` rỗng. Race: **chỉ Linux
  CI** (toolchain Windows thiếu cgo; không claim đã race trên Windows).
- Python hai production pin (`scratch/zer12/production-{nemesis,hephaestus}`): `test_command_guards` 8/8,
  `test_command_modes` 3/3, `test_command_guard_integration` 13/13, `test_sqli_executor` 24/24 (regression không
  đổi), `test_http_route` 12/12 — mỗi pin.
- Bandit `-lll -iii` reconciler: **No issues identified**.

## Giới hạn và bước tiếp theo

- Chứng minh source-IP/effect thật tại fixture là việc của một **lab bounded duyệt riêng**
  ([lab-envelope](runtime-prep/lab-envelope.md)); envelope + stop conditions + checker đã chuẩn bị, chưa chạy.
- Còn: CI Linux + `-race`, image build/import, broker/runtime topology, parent ZER-13/ZER-14 AC runtime, owner
  acceptance. ZER-43 và cha ZER-14 giữ **In Progress / không Done**.
- Codex review độc lập cả package + consumer trực tiếp, gom finding; Claude sửa gom rồi Codex retest; sau đó mới
  quyết định review/runtime/publication theo quyền thực sự.

## Codex audit + sửa trực tiếp — 27/10/2026

**Kết luận: OFFLINE_CORRECTIONS_VERIFIED / PARTIAL_RUNTIME.** Hoàng cho phép Codex audit rồi sửa trực tiếp. Review local unstaged + untracked ZER-43 trên HEAD `9567830020954bf3f30fd5a74240747be0c8ec1c`; staged rỗng. Live AC ZER-43 và cha ZER-14 đã đối chiếu trên kết nối Zero Door, đều còn In Progress tại lúc đọc; không sửa Linear.

### Finding đã sửa và retest

| Mức | Vị trí sau sửa | Tình huống thực tế trước sửa → xử lý |
| --- | --- | --- |
| HIGH | `runtime-prep/http_route_reconciler.py:181` và `:219` | Metric thiếu/NaN/reset vẫn có thể CONFIRMED; series không giữ identity backend. Nay chặn verdict khi metric bất kỳ cửa sổ không usable, yêu cầu service/counter đúng, kiểm timestamp/coverage và mâu thuẫn counter load=0 với log. |
| HIGH | `runtime-prep/http_route_reconciler.py:80` | Dòng probe trùng/dồn cùng thời điểm được tính đủ coverage; thiếu latency hoặc error field có thể thành NO_EFFECT. Nay đếm slot cadence, từ chối duplicate/malformed, NO_EFFECT cần đủ cả latency/error. |
| MEDIUM | `runtime-prep/http_route_reconciler.py:102` | Log trùng hoặc sequence ngoài attempts, attempts âm/lẻ vẫn có thể được attribute OK. Nay kiểm prefix/sequence duy nhất và miền số nguyên, status/time; thiếu log giữ unobserved, không suy network drop. |
| MEDIUM | `runtime-prep/http_route_reconciler.py:142` | Ngưỡng 0/âm và cửa sổ chồng lấn có thể xác nhận sai; NaN/string gây exception. Nay kiểm cấu hình hữu hạn/đúng miền/thứ tự trước tính toán, giữ UNKNOWN khi sai. |
| MEDIUM | `agent-orchestrator/nemesis/command_guard.py:102` | Python urlsplit bỏ C0 đầu URL nên nhận chuỗi Go từ chối. Nay từ chối control trên raw trước parse; thêm vector cùng fixture Go/Python. |

Actual-before: giữ bản reconciler Claude gốc trong scratch và đối chiếu SHA-256 baseline; 17 regression methods trên source đó cho 44 subcase failures + 2 errors, exit 1. [Log before](audit-offline/fail-before.log); hash nguồn Claude trước audit được giữ tại [manifest cũ](audit-offline/source-hashes-claude.txt). Không sửa mutant để tạo bằng chứng.

### Phạm vi review và kiểm chứng

- Đã đọc route validators, policy/admission hai ngôn ngữ, main wiring, executor/summary và fake-transport tests, dispatcher/ledger/publish/ack cùng Nemesis result consumer, Traefik values/Ingress, CI và checker/evidence. Giới hạn tải cũ, redirect-deny và legacy route được giữ; Codex không sửa executor Go hoặc tăng capability.
- Go test 6 package + vet + gofmt đạt. Windows không có cgo nên race chưa chạy; Linux CI chưa có. Python trên **mỗi pin**: guards 8, modes 3, integration 13, SQLi 24, route/reconciler 18, tất cả đạt. Bandit dùng venv kiểm thử sẵn có: 0 finding; production pin không cài Bandit nên không coi lần gọi module thiếu là PASS. [Receipt máy đọc](audit-offline/checks.json) và các log cùng thư mục.
- GitNexus đã refresh local PDG; context/impact xác nhận caller admission/executor/reconciler. Graph có interface/receiver boundaries, FTS từng báo hết buffer và MCP còn hiển thị metadata stale; không dùng zero findings làm bằng chứng đầy đủ. Kết luận dựa thêm diff/source/consumer và regression thực chạy.
- Startup guide được bắt buộc ở AGENTS, CLAUDE, delivery README/WORKFLOW; CLAUDE import trực tiếp runbook. Hướng dẫn không phải cơ chế bảo đảm provider không chặn.

### Còn thiếu để nghiệm thu

Không đạt AC runtime và không sẵn sàng publication chỉ từ lượt offline này. Cần hoàn thiện envelope (inventory, exact image/workload/topic/ownership, ngưỡng/cadence/memory stop, collector/query/raw), review rồi thực hiện lab trong quyền riêng để có latency/error thật và cleanup. Còn Linux CI/race, review delta sửa khi cần, merge và Hoàng acceptance theo workflow. Không mở ZER-44/45/15.

Không lab/build/import/Kafka/model/cloud/Git publication/Linear write. Source/evidence ZER-41/42 và dirty ngoài scope được giữ; hash manifest ZER-43 được làm mới sau audit.

### Kiểm nhất quán cuối sau tiếp tục — 27/10/2026

Đã chạy xong bước bị usage limit ngắt: startup entrypoints/import, CI YAML/test wiring, toàn bộ source-hash
manifest và `git diff --check` đều PASS; staged rỗng, HEAD vẫn `9567830`. Đối chiếu hash toàn bộ baseline dirty
không thấy thay đổi ngoài file scope; ZER-41/42 được bảo toàn. [Receipt cuối](audit-offline/checks.json).
GitNexus refresh cuối hoàn tất nhưng FTS/BM25 vẫn lỗi; không claim graph đầy đủ. Chỉ xác minh tĩnh đường nạp
hướng dẫn, chưa mở phiên Claude/Codex mới để kiểm context thực nạp; Markdown/import không bảo đảm tuân thủ 100%.


## Bounded runtime Codex — 27/10/2026, 21:33–21:43 +07

[Runtime receipt](runtime-02/README.md): route thật ghi492/493 attempt đúng backend, 20RPS/concurrency2/30s. Chưa AC: fixed-window harness trễ Kafka13.43s (128 log ngoài window) và memory guard cắt recovery khi host còn929MiB; verdict INVALID/UNKNOWN_EFFECT. Không retry/tăng tải. Cleanup live CLEAN, topic chung/deployment/PVC/restart nguyên, giao dịch sau cleanup3/3 đạt. Đã sửa driver/window anchoring cho tương lai, regression hai pin đạt; chưa chạy lại. **NOT_READY_FOR_PUBLICATION / NOT_DONE**. Không Git/Linear/model/healer/shared rollout.


## ZER-43 sau giải phóng RAM và gói DNS đã duyệt — 27/10/2026

[Runtime03](runtime-03/README.md):RAM đủ, timing F-clock đúng;20RPS chưa effect và recovery không đạt. Hoàng duyệt [gói DNS +80RPS](runtime-03/next-run-proposal.md). [Runtime04](runtime-04/README.md):DNS exact metadata baseline đã auto-reload,12/12 baseline khỏe,source/binary parity;2087attempt/30s,2086log đúng backend. Guard PSI8.06>5 dừng recovery dù RAM còn đủ; không chạy lượt2. Cleanup live CLEAN,business3/3,topic/deployment/PVC/restart nguyên; giữ DNS baseline mới được duyệt. Verdict UNKNOWN_EFFECT/NOT_MET, chưa publication/Done. Đã censor1guard-cancelled sample trong derived revision, raw/failure/thresholds nguyên. Idle120s PSI0 không chứng minh nguồn spike; cần delta cgroup/VM lúc hoạt động trước lượt mới. Không Git/Linear/model/healer/cluster restart hoặc hạguard.
