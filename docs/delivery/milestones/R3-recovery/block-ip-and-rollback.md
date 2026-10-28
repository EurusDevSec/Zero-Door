# Issue — Block IP thực thi được và rollback đúng phiên bản

## Phạm vi hiện hành và bước kế tiếp — 28/10/2026

Theo [SCOPE](../../SCOPE.md), ZER-17 chỉ block IP/TTL/benign cho SQLi; giữ yêu cầu nguồn R3-T02-S01/S02. ZER-47/R3-T02-S03/S04 chuyển bổ sung, chưa đạt rollback. **Gói tiếp theo ZER-46:** audit source/contract từ trusted IP/anti-spoof và private fixture đã nghiệm thu; xác định enforcement point chặn đúng nguồn mà không chặn Traefik/benign. Chốt allowlist source/test và runtime envelope trước triển khai; chưa có quyền chạy probe, thay policy/restart hoặc gọi healer/model từ lượt đổi scope. Không lặp SQLi executor đã đủ evidence. Thực hiện/review/sửa/retest trọn gói, một issue tại một thời điểm; không dùng deadline để bỏ TTL, persistence/restart hoặc cleanup.

Phạm vi phiên thu hẹp: HEAD9567830020954bf3f30fd5a74240747be0c8ec1c, branch zer-42-bounded-sqli; dirty giữ nguyên ngoài12file delivery trong scratch/scope-sqli-20261028/intake.json. Chỉ docs + Linear scope/state/dependency; không lab/code/Git publication. AC live đọc cùng parent/sub-issue ngày28/10; source/evidence hiện có chưa đủ để gọi ZER-46 Ready/Done.

[Milestone R3](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R3-recovery/README.md) · [Checkpoint](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/NOW.md)

**Issue Linear:** [ZER-17](https://linear.app/zero-door/issue/ZER-17/block-ip-thuc-thi-djuoc-va-rollback-djung-phien-ban). Nguồn đối chiếu: `R3-T02`. Ghi chú này giữ yêu cầu kỹ thuật và bàn giao; AC/trạng thái/lịch hiện hành đọc issue Linear.

## Phạm vi kỹ thuật

Chưa mở bước sửa mã. Khi giao bước cụ thể, ghi danh sách đường dẫn được sửa (kể cả test/probe/schema), owner và base HEAD trong mục Phạm vi phiên này. Bản kế hoạch không tự cấp quyền sửa mọi file liên quan.

## Đầu ra và cách chia issue

| Nguồn | Đầu ra / bước nghiệm thu | Liên kết Linear / checklist |
| --- | --- | --- |
| R3-T02-S01 | Chốt enforcement point và nguồn IP; xử lý NAT/header tin cậy. | [ZER-46](https://linear.app/zero-door/issue/ZER-46/kiem-chung-block-ip-ttl-va-benign-traffic) |
| R3-T02-S02 | Chặn attacker, giữ traffic benign, có TTL và gỡ chặn. | [ZER-46](https://linear.app/zero-door/issue/ZER-46/kiem-chung-block-ip-ttl-va-benign-traffic) |
| R3-T02-S03 | Tạo phiên bản lỗi/known-good và case C3 có kiểm soát, tách nhãn đáp án khỏi telemetry. | [ZER-47](https://linear.app/zero-door/issue/ZER-47/rollback-ve-known-good-release-va-kiem-chung-nghiep-vu) |
| R3-T02-S04 | Khôi phục image/config/revision thật và xác minh rollout lẫn probe. | [ZER-47](https://linear.app/zero-door/issue/ZER-47/rollback-ve-known-good-release-va-kiem-chung-nghiep-vu) |

## Yêu cầu kiểm chứng từ kế hoạch nguồn

### R3-T02-S01

Sơ đồ request, selector/nhãn pod và thử xác nhận IP; không dùng IP mặc định 0.0.0.0. Đối chiếu controller K3s/args thực tế; không suy Flannel bỏ policy hoặc thay CNI khi chưa có bằng chứng.

### R3-T02-S02

Request bị chặn/được phép đúng đối tượng; hiệu lực và hết hạn được kiểm tra sau restart. Không dựa duy nhất vào threading.Timer; tách endpoint reset (không xóa policy), runner reset (có lệnh xóa theo nhãn) và TTL; hậu điều kiện cleanup phải đo được.

### R3-T02-S03

Image/config/revision, triệu chứng và ground truth có danh tính rõ; bên chữa lỗi nhận lịch deploy/log thật, không nhận đáp án rollback.

### R3-T02-S04

Danh tính trước/sau và dịch vụ hồi phục; thay annotation riêng lẻ không đủ.

## Phụ thuộc cần đối chiếu

[R1-T02](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R1-measurement/probes-and-metrics.md), [R2-T01](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R2-chaos-scenarios/sqli-fixture.md).

Đây là prerequisite candidate; đọc contract/evidence trước khi tạo relation, không chặn theo thứ tự thư mục.

## Bàn giao kỹ thuật

Chưa có bàn giao thực thi mới. Khi thực hiện, ghi issue Linear và thời điểm đọc AC, HEAD/dirty, phạm vi file/thao tác, kiểm tra/kết quả, evidence, giới hạn và bước tiếp theo. Theo [WORKFLOW](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/WORKFLOW.md); trạng thái, lịch và phân công cập nhật trên Linear.


### ZER-46 technical acceptance and publication — 28/10/2026

[Runtime09](../../../evidence/ZER-46/runtime-09/README.md) completed one approved cached-only attempt in517.68s. Raw verification and independent source/raw review satisfy component AC01/02: correct trusted source/anti-spoof and4TCP controls; A blocked/Bcatalog+CRUD preserved before/after fixtureUIDreplacement and writerrestart; replay preserves rule/CM/revision; original180s expiry unblocks A; API and mounted policy cleanup empty; two native writer handles EXITED/launcher0.29HTTP/29joined,83guard samples/PSImax0.36, ownednamespaceUIDabsent/sharedspec+UID/restart/3PVCpreserved. Boutique business remains unhealthy; no formalR1/KPI/productionhealing/LLM/end-to-end claim.

[Publication scope](../../../evidence/ZER-46/publication-package.md) is owner-authorized for commit/push/PR/CI/merge and Done after gates. Preserve all failed/UNKNOWN history and as-executed source snapshots; no new lab run or parentZER17closure follows automatically. This package adds only ZER46 code/evidence and one CI test invocation, preserving unrelated dirty work in the primary checkout.

### Kiểm chứng lượt thu hẹp — 28/10/2026

Đã đọc lại đủ18 cập nhật Linear đúng workspace/project/team:7 nhánh chuyển bổ sung và11 issue cốt lõi cập nhật scope/AC, không issue nào tự chuyển Done. ZER-19 chỉ còn prerequisite ZER-7/13, không chờ ZER-15. Body/AC khớp gói đã chuẩn bị sau chuẩn hóa issue-link markup/trailing whitespace của Linear.4.815 file ngoài allowlist giữ nguyên SHA256; HEAD/branch giữ nguyên và git diff --check đạt. Receipt kỹ thuật: scratch/scope-sqli-20261028/verification.json; bản gốc/gói sửa giữ trong cùng scratch. Không chạy lab, app probe, model, sửa code hoặc Git publication. Chưa đánh G2/G3 hoặc ZER-46 Ready/Done.


## Phiên ZER-46 — Codex triển khai offline, 28/10/2026

Hoàng giao cập nhật Linear rồi bắt đầu riêng ZER-46. AC-01/02 đọc cùng ZER-17 trên workspace zero-door; ZER-46 đã chuyển In Progress, chưa nghiệm thu. HEAD9567830020954bf3f30fd5a74240747be0c8ec1c, branch zer-42-bounded-sqli, one-writer Codex. Dirty ngoài scope giữ nguyên; baseline/hash tại scratch/zer46/{intake,scope,preserved-before}.json.

Allowlist: services/sqli-fixture/{app.py,containment.py,Dockerfile,README.md}; agent-orchestrator/hephaestus/sqli_containment.py; tests/test_sqli_containment.py; infrastructure/manifests/sqli-containment-lab.yaml; note này; NOW; docs/evidence/ZER-46/ và scratch/zer46/. Chỉ source/docs + fake K8s + disposable loopback HTTP/temp DB/policy tests, không gọi lab/API/model/build/deploy/Git publication.

Kết quả audit: legacy action_block_ip chọn target-app/app=service, API create không chứng minh block; ingress policy cho phép có tính cộng gộp, không là deny override. Timer không sống qua process restart, startup hiện không khởi tạo executor. Fixture đã có trusted-source resolver và private-proxy proof; dùng lại, không tạo payload hay đổi detector.

Thiết kế gói offline: chặn toàn /fixture tại ứng dụng bằng attributed client IP đã xác minh; ConfigMap riêng, projected read-only file (không subPath), schema/size bounds và scope pin. Writer CAS pin namespace/name/UID/run/trial/attacker/benign; không create/delete resource, không generic target. TTL tuyệt đối kiểm mỗi request, không phụ thuộc healer/timer; state sống ngoài Pod. Cần đo projection lag, restart, benign/Boutique và cleanup trong runtime sau; invalid/missing state hoặc UNKNOWN source trả lỗi riêng, không thành containment PASS. Giữ production R1_EXECUTOR disabled; nối consumer/mode guard thuộc gói tích hợp sau. Không thay CNI, shared ingress hoặc baseline resources.

Scope extension trước sửa: thêm đúng .github/workflows/ci.yml để chạy test containment trong job fixture hai pin hiện có; giữ nguyên delta ZER-43 đã dirty và không sửa gates khác. Baseline CI lưu scratch/zer46/before/ci.yml.


### Bàn giao gói offline ZER-46 — 28/10/2026

Đã triển khai enforcement opt-in tại fixture + prepared writer ConfigMap pin/CAS/absolute TTL, Docker fixture copy module, RBAC candidate đúng một ConfigMap, CI thêm đúng một test invocation. Backend production chưa copy/wire, R1 executor/consumer/reset không đổi; không suy đây là vòng tự chữa thật. Actor/component lab khác với end-to-end AC.

Kết quả final:102case trên mỗi production pin (204lượt) gồm23containment/42fixture/15HTTP/13integration/3mode/6CI; fail-before HTTP6case có4failures/0errors, final6/6. Bandit0issues ở fixture/backend/renderer. Renderer private17resources/OpenAPI/outer+inner gate compile đạt, chưa execute/apply. Source pin và receipt tại docs/evidence/ZER-46/{source-hashes,verification}.json; logs/AC map/giới hạn ở README.4.657 file ngoài allowlist nguyên SHA256, gồm toàn bộ raw ZER-41/42/43; HEAD giữ9567830, staged rỗng, diff-check đạt. CI delta so với dirty baseline chỉ thêm invocation containment; không mất delta ZER-43.

GitNexus refresh đã thử, thất bại bulkCOPY vì buffer pool256MiB; không nâng RAM/global config. Không coi index sau lỗi fresh; source review trực tiếp và regression là căn cứ hiện tại. Không tạo subagent/review độc lập giả. Linear readback ZER-46 In Progress đúng zero-door/project/team, AC còn unchecked; đã append kết quả và giới hạn.

Tiếp theo cùng ZER-46: review gói offline và gói runtime tại docs/evidence/ZER-46/runtime-prep/next-run-proposal.md, xin quyền build/apply/một Pod fixture replacement theo exact20phút/cleanup5phút, TTL180s,≤152scriptHTTP. Chưa có quyền runtime/model/Git publication. Không mở issue khác; không chạy lạiSQLi executor hoặc ZER-43. Verdict OFFLINE_COMPONENT_VERIFIED, AC_PARTIAL, NOT_READY_FOR_PUBLICATION; runtime/independent review/integration cần theo AC thật trước merge/Hoàng acceptance/Done.


### Runtime-01 đã duyệt, dừng preflight — 28/10/2026

Hoàng duyệt toàn bộ gói20phút/cleanup5phút. 09:52:20+07, HEAD/context đạt nhưng KubernetesAPI127.0.0.1:7356 TCP refused; cleanup inventory cũng không đọc được. Dừng sau0,97s trước pressure/business/namespace/image/containment.0appHTTP/0mutation/0build/0actor. Resource cleanup không có object mới phải dọn; overallreadback INCOMPLETE, không chứng minh sharedspec/PVC hiện trạng. Dockerps chỉ đọc timeout12s; Docker Desktop/backend process đang có, không suy engine/cluster đã tắt hay rootcause. Không restart Docker/WSL hoặc tự retry. Bốn helper guard/counter tests đạt offline. Evidence giữ nguyên ở docs/evidence/ZER-46/runtime-01/.

Tiếp theo vẫn ZER-46: cần xác minh engine/API sẵn sàng; thao tác recovery có ảnh hưởng các project khác chưa được phép. Không đổi DNS/CPU/guard. Lượt runtime01 đã kết thúc; không coi mới dừngpreflight là PASS. Offlinecomponent/regression còn giá trị, ACblock/benign/TTL/restart/cleanup thật chưa đạt, productionintegration chưa có.


### Runtime-02 sau khi Hoàng bật lại container — 28/10/2026

Hoàng nói đã tự bật lại container, tiếp tục gói cũ. API/2node Ready,9targetdeployment available1 vàagents0. Dừng cache gate: pinned distroless base chưa có Docker image cache; chưa inspectproxycache, khôngpull/build. Cleanupsharedspec/UID/restart/PVC nguyên, namespaceabsent; resourceguard hostAvailable455.815.168bytes≈435MiB<1GiB, WSL2,73GiB/PSI0,08.0build/0mutation/0appHTTP/0actor. OverallcleanupINCOMPLETE vìRAMguard, chưabusinessreadback; rawgiữnguyên.

Gom prerequisite thực tế, không mở nhánh sửa hạ tầng: Hoàng cần giải phóng RAMWindows; gói docs/evidence/ZER-46/runtime-prep/readiness-and-retry.md chỉ thêm tốiđa2pull theo digest nếu thiếu, rồi cùng component20phút/cleanup5phút, giữtrần/guard/AC. Chưađượcduyệt/chạygóimới; không tựrestartDocker/WSL hoặc dự ánkhác. ZER-46 vẫn InProgress/ACpartial, chưaDone.


### Quyền tiếp nối có điều kiện — 28/10/2026

Hoàng đã duyệt readiness-and-retry.md, trả lời sẽ giải phóng RAM rồi báo lại. Ghi exact reply+proposal SHA ở docs/evidence/ZER-46/runtime-prep/readiness-authorization.json. Chưa bắt đầu cache prep/runtime mới. Chờ xác nhận đã giải phóng RAM, sau đó vẫn đo guard/120s preflight; approval không biến RAM thành đủ. Không xin lại quyền gói đã duyệt, không tự lặp sau guard fail. Các quyền Git/model/shared recovery vẫn chưa có.


### Tiếp nối runtime03 sau khi Hoàng báo RAM đã giải phóng — 28/10/2026

Đúng gói cache+retry đã duyệt, không xin lại. Mẫu host chỉ đọc≈3,22GiB; chưa thay app/runtime lúc chuẩn bị. Runtime03 dùng một cửa sổ20phút/cleanup5phút, giữ2RPS và trần152scriptHTTP. Runner/sourceSHA và scope tại runtime-03/. Đã sửa offline read-only replay sau restart: evidence cũ chỉ được đọc replay của rule cùng identity; action mới vẫn yêu cầu≤60s, không gia hạnTTL; containment24case×2pin đạt, runner6guard/counter/cleanupcase và preflight4case đạt. Sourcehash đã cập nhật backend/test, fixtureimage candidate không đổi.

Probe pacing được ghi riêng: raw transaction wall elapsed và wall_reference_slo_met giữ nguyên L=2000; component operational gate kiểm đúng fullflow và active time sau trừ khoảng nghỉ do chính scheduler, không gọi đây là healthy/formal R1/KPI hay thay nguồn latency. AC tổng/integration vẫn cần review/bằng chứng riêng. Không dùng legacy2s whole-flow để tuyên bố fail service chỉ vì2RPS của harness, cũng không relabel wallSLO thànhPASS.


### Runtime03 closed / Hoàng duyệt fixture-only — 28/10/2026

Runtime03 raw reconciliation đạt tính toàn vẹn nhưng outcome NOT_MET:28guardmẫu tốt,2exactdigestpulls thành công, home warmup timeout3,012s;9BoutiqueHTTP qua3flow đềuTIMEOUT,0fixtureHTTP/0build/0K8sresourcewrite. Sharedspec/UID/restart/3PVC nguyên, namespaceabsent, overalllabreadbackINCOMPLETE. Không tự rerun. RootcauseBoutique UNKNOWN, không thêm thửDNS/CPU.

Hoàng duyệt fixture-only-proposal.md trongchat; exactreply/hash ở fixture-only-authorization.json. Runtime04 giữhardwareguard120s/IP+spoof+isolation/benignCRUD/TTL180/restart/cleanup và trần20phút/152HTTP, chỉ táchBoutique observer khỏifixture admissiongate. LỗiBoutique/R1/KPI vẫn báo riêng, không coi component làendtoendPASS. Import mode direct theohelp CLI và docs chính thức k3d, không tạotools-node/pullimagekhác. Offlinechecks runner7 +fixtureboundary5 +preflight4 đạt/Bandit0. MộtwriterCodex; HEAD/dirty giữnguyênngoàiscope. Source/runner đóngbăngtại runtime-04/source-manifest.json.


### Runtime04 closed / cached-only được Hoàng duyệt — 28/10/2026

Raw04:1fixturebuild+1directclusterimport thànhcông, namespace+bootstrap tạo rồiPSI15,02 dừng ởproxy rollout;0fixtureHTTP/0writer/0blockrule, chưaDeploymentfixture. Independentverifier xácminhUID-delete/namespaceabsent/sharedspec/restart/3PVC:physicalresourceCLEAN; rawINCOMPLETE giữnguyên vìcollectorlogNotFound khifixturechưađượctạo. ExperimentNOT_MET. Host+node cache đãđọc vàmatchOCIindex/config củaimage;proxy575fa15b… cũngcótrênserver0.

Offline gói cached-only đã bỏbuild/import/pull, strictNevermọiPod vàstartup tuần tự. Cacheadmission kiểm4fileapp/seed/Dockerfile so artifact04, hostindexd850…+nodeconfigd85…+proxy575…; thiếu/drift stopkhôngfallback. Sửa collector ghiN/A choDeploymentchưaattempt; original04rawkhôngđổi. Runner8+fixture5+cached5+preflight4tests/Bandit0đạt. Hoàng duyệt cached-fixture-proposal.md:exactreply/hash ởcached-fixture-authorization.json. Runtime05 khóa source/scope;20phút/cleanup5phút, guard5/requestbudget/TT180/restart/ACgiữnguyên; khôngnewimage/sharedchanges/publication.


### Bàn giao runtime03–05 và policy gate audit — 28/10/2026

Hoàng báo đã giải phóng RAM;03 pull đúng2digest rồi dừng Boutique warmup,0fixturebuild/mutation/HTTP. Owner duyệt fixture-only04: build1/importdirect1 thành công, memoryPSI15,02 cắt startup; raw collector log NotFound trước fixture creation giữ nguyên, reconciliation riêng xác nhận namespace UID absent/shared spec/UID/restart/3PVC nguyên. Owner duyệt cached-only05:0build/import/pull,52mẫu RAM đạt, proxy/sourceA/sourceB Ready tuần tự, fixture Running không restart nhưng32poll không thấy Pod firewall; startup gate không release,0fixtureHTTP/0TCP/0writer.05 kết thúc304,00s; owned cleanup CLEAN theo raw verifier,9BoutiqueHTTP không đạt health. AC chưa PASS, không production/R1/KPI/end-to-end claim.

Read-only gate-audit: server-0 có policy chains/ipsets nhưng không Pod firewall trên legacy/nft sau cleanup. Startup log retrieved-node-IP172.19.0.3 trước netpol start; kubelet/current node+Pod HostIP172.19.0.5. Kube-routerv2.2.1 giữ nodeIP lúc constructor và lọc localPod bằng HostIP; stale node identity là giả thuyết mạnh, chưa trực tiếp đo cached IP. Không quy PodNotReady gây gate hoặc bỏ gate. Agent-0 có18Pod Running không hostNetwork khớp rule/hook và exact fixture/proxycache. Không restart/recreate/sửa shared infra.

Allowlist giữ nguyên docs/evidence/ZER-46/ và scratch/zer46/, note/NOW; thêm offline run_agent_fixture/check_agent_fixture/reconcile_runtime05, tham số renderer node chỉ server-0 hoặc agent-0, default cũ giữ server. Profile mới pin cả4ownedworkload agent-0, đọc cache/gate/cgroup đúng node; kiểm FORWARD→KUBE-ROUTER→Podchain/IP/namespace/REJECT trước release. Existing-pod hook admission trước namespace creation không thay gate/isolation/anti-spoof của fixture.31harness tests đạt (8/5/5/9/4), Bandit high severity+high confidence0; source app image giữ artifact04, không rebuild. Source trực tiếp là căn cứ; GitNexusquery thiếuFTS/stale, không cố refresh gây thêm áp lựcRAM.

Gói agent-fixture-proposal.md đã chuẩn bị một cached-only attempt20phút/cleanup5phút,≤120fixture+32BoutiqueHTTP/≤2RPS/concurrency1,TTL180,1fixture replacement/1writer restart, mọi guard/AC giữ nguyên. **NOT_APPROVED/NOT_RUN**; cần quyền exact gói vì05mộtattempt đã kết thúc và nodepin đổi. Không mở issue khác; chưa Gitpublication/review độc lập/merge/Hoàngacceptance/Done. Evidence05/README và independent-verification.json, gate-audit/README lưu expected/actual/giới hạn.


### Runtime06 kết thúc tại collector — 28/10/2026

Hoàng duyệt toàn bộ gói agent cached-only. Lượt06 có pressure31mẫu đạt,0build/import/pull,existingpolicyadmission và fixturehook đúng; fixtureReady trênagent-0. Dừng199,46s trướcHTTP vì docker top -eo args thiếu cộtPID, daemonexit1; lỗi harness do Codex để sót. Raw06 giữ nguyên, không coi Ready là AC PASS.0fixtureHTTP/TCP/writer;9BoutiqueHTTP chưa đạt. Cleanup namespaceUIDabsent/sharedspec/UID/restart/3PVC nguyên theo raw reconciliation, ownedCLEAN; aggregateINCOMPLETE vì business giữ nguyên.

Sửa futurecollector thành pid,args; chạy command chỉđọc trênagent thành công cóPID.31harness regressions và Bandit high/high đạt lại. Đã rà phần protocol/writer/consumer còn lại; chưa chứng minh live block/benign/TTL/restart. Thêm wrapperrun_agent_retry.py/.sh, manifest+authorization riêng07 (inert import, explicitexecute/hash/oneattempt). Gói agent-retry-proposal.md giữ exact20phút/cleanup5phút/0imageoperations/≤120+32HTTP/≤2RPS/TTL180/1replacement/1writerrestart/mọiAC; NOT_APPROVED/NOT_RUN, không reuse quyền06. Scope vẫn evidenceZER46+scratch/note/NOW, không sửa app/sharedinfra/Gitpublication/issuekhác.


### Runtime07 partial và sửa collector Pod/UID — 28/10/2026

Owner duyệt tiếp nối sau sửa PID. Lượt07 dừng320,30s:16fixtureHTTP/15joins, spoof+2TCP controls và blockA403/benignB200+CRUD trước replacement đạt. Pod thay UID và có hook/Ready; HTTP16 trả403 nhưng kubectl logs deployment chọn Pod cũ (raw0166/0168 stderr Found2pods). Dừng ACCESS_JOIN, không suy missing trace thành PASS. Writer replay/expiry/unblock/API+mount cleanup chưa chạy tới. Namespace UIDabsent/shared spec/UID/restart/3PVC nguyên;16BoutiqueHTTP chưa đạt health. Cả launcher21076 và actualRPCwriter17444 ABSENT qua Windows process read-back. Đọc lại known owned container log một lần trảNotFound, giữ receipt; không tạo thêm request.

Sửa future collector lấy exactPodname+UID+owner+node, không deployment selector; chờ oldPod absent bằng read-only UID-pinned polling≤45s trước hậu restart, không force-delete hoặc tăngTTL.35 harness tests đạt (12/5/5/9/4), gồm haiPod/UIDdrift/absent/timeout. Đã phân biệt PID venv launcher với actualRPCPID trong verifier; không giả định bằng nhau. Raw07/scripts giữ nguyên; full protocol verifier future08 không thay reconciliation partial07.

Gói logs-retry-proposal.md giữ exactcached-only/nodeagent/20phút gồm5cleanup/≤120+32scriptHTTP/≤2RPS/TTL180/1replacement/1writerrestart, mọi guard/AC. Entrypoint reuse run_agent_retry.sh nhưng trỏ receipt/auth/source manifest riêng08, NOT_APPROVED/NOT_RUN; quyền07 mộtattempt đã kết thúc. Chưa runtime08/review độc lập/Gitpublication/merge/Hoàngacceptance/Done; chỉ ZER-46.


### Runtime08 đã duyệt, dừng guard và cleanup sạch — 28/10/2026

Hoàng duyệt gói collector Pod/UID.23file nguồn/hash và scripts được khóa trước thực thi; HEAD9567830, một writer, dirty ngoài phạm vi giữ nguyên. Lượt08 kết thúc203,05giây, không build/import/pull. Preflight120giây đạt và fixture có hook/Ready.33mẫu guard ghi một PSI16,37>5 trong khi host available3.533.672.448byte và WSL2.339.372KiB vẫn đủ.

Một remote client exec đã dispatch rồi bị guard hủy; không có client response receipt hoặc record tương ứng trong cleanup log. HTTP UNKNOWN, không được ghi0sent hoặc PASS. Không writer/rule/TCP control; chưa kiểm block/TTL/replacement/replay/expiry trong08.

Snapshot đúng4ownedPod: sourceA PSI48,64, ba Pod khác bằng0; memory.events max/oom/oom_kill bằng0. SourceA current17,53MB/max48MiB và CPU throttle44/56periods xuất hiện đồng thời. Thiếu counter delta để quy nguyên nhân duy nhất cho CPU hoặc RAM. Không đổi shared infrastructure/limits/CNI/WSL hoặc nới guard; raw, cancellation và missing receipts giữ nguyên.

Cleanup xác nhận namespace UID096728fe-7e47-497b-bf01-bb2a8043a548 absent; shared spec/UID/restart/3PVC nguyên, owned CLEAN.15BoutiqueHTTP và ba flow function/active-time đạt, nhưng formal R1/KPI/end-to-end vẫn false. Reconciliation offline tại runtime-08/independent-verification.json xác minh approval/hash/script/cgroup/cancellation/UID inventory, không thay reviewer độc lập.

App/backend/image/harness không đổi trong lượt08;35regressions offline trước chạy còn giá trị. ZER-46 vẫn In Progress/AC partial/NOT_READY_FOR_PUBLICATION. Còn trace đầy đủ sau replacement, writer restart/replay, expiry/unblock, policy API+mount cleanup trong một lượt hợp lệ, review/merge và Hoàng acceptance.08đã đóng, chưa có gói/quyền/lượt09 hoặc Git publication. Chốt readiness clientA từ evidence trước khi đề nghị containment run mới; giữ một issue hiện hành.


### Audit theo điểm dừng Hoàng yêu cầu — 28/10/2026

Gói offline đã khép tại [stop-audit](../../../evidence/ZER-46/gate-audit/stop-audit.md): raw08 được kiểm lại không ghi đè, cleanup CLEAN và HTTP UNKNOWN giữ đúng. Ba defect runner được tái hiện trước sửa (3 failures/1 error trên3 test methods), sửa gom và38/38 offline đạt; Bandit high/high không finding. HEAD9567830, không staging/publication/lab. Handoff này là self-audit, chưa review bởi agent/người khác.

NO_GO cho lượt runtime mới: root cause PSI client A chưa chứng minh; cận chờ projection90 + old-Pod45 + release115 vượtTTL180 trước overhead; full verifier còn thiếu veto failure-history/actualRPCPID exit proof. Các điểm được gom thành một điều kiện Ready trước GO; không nối chuỗi retry theo số lượt. Không tăng TTL/guard hoặc gọi codefix offline là labfix. Bản sửa mới chỉ là candidate offline, manifest/approval08 nguyên trạng và đã tiêu thụ.

Kết luận: blocker nghiệm thu, ACpartial/NOT_READY_FOR_PUBLICATION; chưa có gói/quyền/lượt09. Chưa đủ căn cứ kết luận máy không thể chạy SQLi. Nếu không chứng minh được lab đáp ứng trong thời gian còn lại, bàn giao phần đã làm/chưa làm và chốt thay đổi phạm vi với Hoàng; không tự Done/cắt AC/mở issue khác. Scope/dirty baseline và receipts tại scratch/zer46/stop-audit/; nguồn và hashes tại docs/evidence/ZER-46/gate-audit/stop-audit-verification.json.


### Bàn giao gói runner và một chẩn đoán đã khép — 28/10/2026

Hoàng giao sửa hoàn chỉnh, sau đó duyệt một diagnostic riêng. [Gói runner](../../../evidence/ZER-46/gate-audit/runner-complete.md):59/59offline đạt, gồm20case mới TTL/actual writer process handle/guard-dispatch-verifier/log raw và một UTF8/cp1258 regression. TTL180 giữ nguyên;6pha tổng160s+15reserve (5s overhead), phaseoverrun fail-fast, oldPodUIDabsent vẫn bắt buộc trong TTLidle. Writer hello+retainedWindows handle/pid/creation/executable/instance và EXITED receipt tách launcher. Full verifier chặn missing/canceled/unknown/guard/failure/unsupportedjoin. Native contract và fullphase timeline còn mới kiểmmock, chưa fullAC.

[Diagnostic01](../../../evidence/ZER-46/client-diagnostic-01/README.md)234,89s,0build/import/pull/writer/rule/TTL/replacement,1GET200 có joinedlog đúngPodUID;39guard samples đạt/PSImax0,12. Imports3,195s,CPUthrottle2,269s nhưng memorystall chỉ1,710ms,HTTP≈0,106s. Không chứng minh CPUthrottle là PSIrootcause;08 không tái hiện trong sample.9BoutiqueHTTP không đạt business probe; không labhealth/KPI/endtoendPASS.

Owned namespace UID05ed21d1-8292-49c9-a8bf-3bbd65987557 deleteprecondition+absent,sharedspec/UID/restart/3PVCgiữ nguyên. OriginalaggregateINCOMPLETE doBoutique giữ nguyên; componentresourceCLEAN. Rawreconciler offline chứng minh snapshot32file/operativeauthorityhash; displayreply bịUTF8/cp1258mojibake giữnguyênraw,đãsửa explicitUTF8 sau khi lượtđóng.59offlinepass;6filecurrentdrift so consumed snapshot được liệt kê, không ghép source mới vào quyền cũ.

Gói sửa runner đã khép, SELF_AUDIT chưa reviewđộc lập. **Dừngruntime/NO_GO_fullcontainment; ZER-46ACpartial/NOT_READY_FOR_PUBLICATION.** Còn causalreadinessPSI, một fullACrun hợp lệ, review/merge/Hoàngacceptance. Không activeactor/lượt09/quyềnretry/Gitpublication; chỉmộtissueSQLi. Bàn giao blocker cùng phần đãlàm/chưalàm, không nối chuỗi thử. HEAD9567830/dirtyngoàiscopegiữnguyên; finalhash/manifest tại evidence.


### Điều tra PSI và review độc lập đã khép — 28/10/2026

Hoàng yêu cầu nghiên cứu kỹ, báo từng mở/đóng Chrome/Claude rồi giải phóng tài nguyên. [Kết luận](../../../evidence/ZER-46/gate-audit/psi-resolution.md): không đủ timestamp/process telemetry để quy nguyên nhân lịch sử;08 PSI thật/HTTPUNKNOWN giữ nguyên. Current25mẫu/120,11s chỉ đọc PSI0, không appHTTP/mutation, không OOM/direct reclaim tăng; không đồng nhất RAM free với PSI hoặc CPU throttle.

Reviewerđộc lập tìm HIGH venv logical executable khác kernelimage (đã tái hiện native helper) và MEDIUM phase/log deadline rò sang watchdog (mock interleaving). Sửa tách native/logical+PID/creation/nonce, giữ global/work/stop guard và giới hạn phase riêng cho foreground.64caseofflineđạt; native helper launcher13148/RPC21592 ALIVE→EXITED/launcher0,0writer/API/lab. Thêm4case wrapper/admissionđạt, tổng68. Reviewdelta READY để đề nghị một fullACrun riêng; graph/PDG không đầy đủ, không gọi selfaudit là independent.

[Gói nghiệm thu](../../../evidence/ZER-46/runtime-prep/acceptance-proposal.md) nguồn38filekhóa, thêm reconcile_runtime03 helper theo finding cuối. NOT_APPROVED/NOT_RUN; cần Hoàng chấp nhận rationale GO hiện tại với unknownChromecausality và fullbounded20phút/cleanup5/29+32HTTP/4TCP/2RPS/TTL180/1replacement/1writerrestart/0imageops, mọi guard và AC giữ nguyên. Không giữ tác nhân lịch sử chưa xác định như AC bổ sung; không tự xóa điểm dừng hoặc reusequyền. Nếu lỗi thì khép blocker, không tựattempt10.


### Nghiệm thu kỹ thuật ZER-46 đã đạt — runtime09, 28/10/2026

Hoàng duyệt đúng một full AC run và rationale readiness. [Runtime09](../../../evidence/ZER-46/runtime-09/README.md)517,68giây,0build/import/pull/sharedchanges,29fixtureHTTP/29joins,7Boutique observerHTTP,4TCP controls,2writers. [Raw verifier](../../../evidence/ZER-46/runtime-09/independent-verification.json) và [review độc lập](../../../evidence/ZER-46/runtime-09/independent-review.md) xác nhận AC01/02 component đã đáp ứng kỹ thuật, không còn blocker; không cần thêm runtime.

Attribution/spoof đúng nguồnA10.42.0.188/B10.42.0.189 qua trustedproxy10.42.0.187;4TCPdirect denied. A403/Bcatalog+CRUD hoạt động trước và sau fixture UIDreplacement. HTTP16 có rawlog đúng Pod mới; oldUIDabsence được đọc. Writer restart replay giữ nguyên rule/CM/resourceVersion174913;TTL180 gốc, HTTP22 chỉ200 sauexpiry. API+mountedpolicy rỗng và A/B200 ở HTTP28/29.

NamespaceUIDcede07df-cf17-4eb4-a3df-528efc96ad1b UID-precondition delete+absent; sharedDeployment/PVCspec+UID,PodUID/restart/3PVC giữ nguyên. Cả actualRPCPID17952/10876 và launcher19064/18848 có identity/exit proof, nativehandlesEXITED/launcher0.83guard samples/PSImax0,36, không failure/cancel hoặc guardviolation. ComponentresourcecleanupCLEAN.

Giới hạn:7BoutiqueHTTP không đạt business; originalaggregateINCOMPLETE giữ nguyên, không suy labhealth/R1/KPI/LLM/productionhealing/endtoendPASS. CausalityChrome/Claude lịch sử vẫnUNKNOWN, không đổi raw08 hoặc ghép partial07 vào09.68offline và independent source review trước chạy là provenance; review raw kết quả đã hoàn tất.

**READY_FOR_PUBLICATION_REVIEW.** [Publication package](../../../evidence/ZER-46/publication-package.md) giữ allowlist/hunkZER46; CInewdelta đúng một invocation trên baseline đã dirty, không stage cảfile kéoZER43. Chưacommit/push/PR/CIremote/merge, chưaHoàngacceptance/Done; parentZER17khôngtựkhép. Source38filekhóa, raw cũ giữ nguyên, finalmanifest/preservation tại evidence. Không activeactor/quyềnretry/runtime10 hoặc issuekhác.


### ZER-46 publication đã khép — 28/10/2026

PR #31: https://github.com/EurusDevSec/Zero-Door/pull/31 ; merge6bf7d558d569b75af8d85ab108984d1ecd96623d,18CIjobsđạt, independentpublicationreviewREADY. Merge tree khớp head73ebead;12sourcepins/1796evidenceblobs giữ byte. Hoàng duyệt publication và đóngDonekhiđủgate; Linear read-back Done/AC01+02checked. Canonical runtime09 và publication.json dưới docs/evidence/ZER-46/. Không chạy thêm lab hoặc mở issue tiếp; parentZER17riêng/BoutiqueNOT_MET/không KPI,LLM,end-to-endPASS. PrimaryHEAD9567830 cùng unrelateddirtywork giữ nguyên; publication ở checkout/branchriêng.

### ZER-17 — đối chiếu đủ AC cha, 28/10/2026

Hoàng giao tiếp tục riêng ZER-17. [Ma trận AC→evidence](../../../evidence/ZER-17/README.md) đối chiếu AC01/02 sống trên Linear với source/runtime09 của PR31 đã merge6bf7d55. Checkout publication HEAD73ebead/branchzer-46-containment-evidence, tracked tree sạch trước phiên; scope/hash trước sửa tại scratch/zer17/scope.json. Chỉ sửa evidence ZER17, note này và NOW; không ứng dụng/test/lab/model/Git publication, không tác động primaryR.

Kiểm lại1795artifact SHA256,12source pins,324raw receipt thành công và29HTTP/access joins; merge tree khớp head đã review. K3s node-args/controller hook, trusted IP/anti-spoof, blockA/benignBCRUD trước-sau fixture/writer restart, TTL180/replay/expiry và API+mount+namespaceUID+actual writer cleanup đủ AC01/02. Endpoint reset409, order reset không xóa policy; runner cleanup pin ownership/UID/scope/CAS, TTL độc lập. Dùng lại review độc lập/CI/merge của đúng source, không tạo thêm review hoặc runtime giả.

Kết luận kỹ thuật: đủ hai AC hiện hành, chưa tự Done; chờ Hoàng acceptance riêng issue cha. Boutique NOT_MET/aggregate cleanup INCOMPLETE giữ nguyên; không production/KPI/LLM/end-to-end PASS. Rollback/scale/HPA ngoài đợt SQLi vẫn chưa nghiệm thu. ZER16/18 và gateR3 còn riêng; không mở issue kế tiếp trong gói này.


### ZER-17 — owner acceptance và read-back hoàn tất — 28/10/2026

Hoàng chấp nhận trực tiếp: “Chấp nhận nghiệm thu ZER-17 và chuyển Done”. Linear read-back Done tại 2026-10-28T09:51:50.797Z, AC01/02 checked; AC03/04 bổ sung vẫn unchecked. [Receipt](../../../evidence/ZER-17/verification.json) và [ma trận](../../../evidence/ZER-17/README.md) đã cập nhật. Không thêm mã/lab/Git publication, không đổi evidence ZER46 hoặc primaryR. ZER16/18 và gateR3 còn riêng; chưa mở issue kế tiếp.
