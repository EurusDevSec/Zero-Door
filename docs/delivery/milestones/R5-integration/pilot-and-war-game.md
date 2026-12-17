# Issue — Pilot, khóa protocol và War Game

[Milestone R5](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R5-integration/README.md) · [Checkpoint](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/NOW.md)

**Issue Linear:** [ZER-24](https://linear.app/zero-door/issue/ZER-24/pilot-khoa-protocol-va-war-game). Nguồn đối chiếu: `R5-T02`. Ghi chú này giữ yêu cầu kỹ thuật và bàn giao; AC/trạng thái/lịch hiện hành đọc issue Linear.

## Phạm vi kỹ thuật

Chưa mở bước sửa mã. Khi giao bước cụ thể, ghi danh sách đường dẫn được sửa (kể cả test/probe/schema), owner và base HEAD trong mục Phạm vi phiên này. Bản kế hoạch không tự cấp quyền sửa mọi file liên quan.

## Đầu ra và cách chia issue

| Nguồn | Đầu ra / bước nghiệm thu | Liên kết Linear / checklist |
| --- | --- | --- |
| R5-T02-S01 | Pilot lặp trên case đơn giản và dễ nhầm lẫn để đánh giá độ biến thiên, overhead và lỗi đo. | [ZER-52](https://linear.app/zero-door/issue/ZER-52/pilot-lap-dje-xac-djinh-bien-thien-va-loi-djo) |
| R5-T02-S02 | Khóa RQ, ground truth/action set, số lặp, thứ tự, cấu hình đối chứng và cách tính metric/KPI. | [ZER-53](https://linear.app/zero-door/issue/ZER-53/khoa-protocol-truoc-thuc-nghiem-chinh-thuc) |
| R5-T02-S03 | Chạy War Game mục tiêu 4 giờ theo protocol và budget đã chốt. | [ZER-54](https://linear.app/zero-door/issue/ZER-54/chay-war-game-co-probe-va-budget-dja-duyet) |
| R5-T02-S04 | Tái tính KPI; phân loại pass/fail, thiếu dữ liệu và nguyên nhân. | AC của [ZER-24](https://linear.app/zero-door/issue/ZER-24/pilot-khoa-protocol-va-war-game) |

## Yêu cầu kiểm chứng từ kế hoạch nguồn

### R5-T02-S01

Dữ liệu pilot nguyên bản cho B0/B1/B2 và B3 nếu giữ RQ2; căn cứ chọn số lặp và đánh giá lại thời lượng trong trần nguồn lực.

### R5-T02-S02

Protocol cố định trước formal run; B0/B1/B2/BM, quyết định B3/claim RQ2, profile HPA, biến thể đánh giá và ranh giới không lộ đáp án.

### R5-T02-S03

Timeline/probe raw, giới hạn tác động và bố trí giám sát; ghi rõ nếu run bị dừng.

### R5-T02-S04

Bảng kết quả tái tính; không lọc failure hoặc sửa số để đạt ngưỡng.

## Phụ thuộc cần đối chiếu

[R5-T01](R:/_Projects/Eurus_Workspace/zero_door/docs/delivery/milestones/R5-integration/end-to-end-pipeline.md).

Đây là prerequisite candidate; đọc contract/evidence trước khi tạo relation, không chặn theo thứ tự thư mục.

## Bàn giao kỹ thuật

### ZER-52 — Pilot Runtime07

[Hồ sơ pilot Runtime07](../../../evidence/ZER-52/README.md) lưu 12 ca, hai mẫu mỗi tổ hợp B0/B1/B2 × SQLi/C0, cùng kết quả review, cleanup và ước tính thời lượng cho ZER-53. Hồ sơ đáp ứng phần pilot AC-01 của ZER-24.

### Quy ước bàn giao

Mỗi lượt thực thi cần ghi issue Linear, thời điểm đọc AC, HEAD và thay đổi cục bộ, phạm vi file và thao tác, kết quả kiểm tra, bằng chứng, giới hạn và bước tiếp theo. Xem [quy trình bàn giao](../../WORKFLOW.md). Trạng thái, lịch và phân công cập nhật trên Linear.

## Phạm vi và handoff ZER-52 — 04/11/2026

Codex thực hiện theo yêu cầu Hoàng làm issue kế tiếp; live AC ZER-52 và parent ZER-24 đọc04/11, prerequisite ZER-23 đã merge/nghiệm thu. Ưu tiên pilot lặp vì R4 chỉ1sample/cell; ZER-53 cần đầu ra này để khóa số lặp, ZER-25/55 cần protocol/dataset. Không mở R6 hoặc War Game.

Writer riêng R:/_Projects/Eurus_Workspace/zero_door/scratch/zer52-checkout, branch zer-52-repeated-pilot, main HEAD7f806f13bc989934b7c880dcef5dfb6897c73695, ban đầu sạch. Hai checkout cũ giữ nguyên dirty. Exact files/actions ở docs/evidence/ZER-52/scope.json. Đã triển khai packet mới2block/12cell, analyzer và26test offline PASS, sửa gom2P2 measurement rồi retest độc lập READY. Xem docs/evidence/ZER-52/README.md/protocol.json/runtime-prep/proposal.md/offline-verification.json.

Boundary hiện tại offline: không lab/model/credential/build/deploy/publication/Linear closure. Một review runtime độc lập bị provider content check chặn; giữ receipt và không retry/đổi model. Không dùng lượt đó làm coverage. Review measurement độc lập và kiểm runtime/source trực tiếp được ghi rõ phạm vi. Runtime mới vẫn phải qua authorization pin theo proposal/manifest/protocol, giữ failure/abstention/NOT_RUN và guard/cleanup. Sau runtime mới có dữ liệu để kết luận AC; chưa Done hoặc formal lock.

### Runtime-01 và gói khôi phục — 04/11/2026

Đã thực thi đúng grant mới, dừngpreflight128.625s vì thiếu native policy hook;0model/HTTP/TCP/resources, cleanupCLEAN,2processclosed/reaped,11NOT_RUN.218rawhashkhớp độc lập. Không sửa/bỏ failure, không chạy bù. Đã tái tính0candidate/nullformalrepeat, sửa nhãn lỗi process ở analyzer (failed≠unclosed) bằng7regressionPASS và giữ cả2analysis. Exactcause/inference ở docs/evidence/ZER-52/runtime-01-report.md.

Recovery+runtime02 là gói mới, chưa được phép/chưa thựcthi:1agentrestart ghimID/NodeUID/IP.5,5phút,allnativehooks/Ready/3PVC/specverified rồi1batch12ô cùngcaps2h. Originalgrantcấmbothrestart/retry nên cầnapprovalbổ sung. Delta/test/review/manifest ở runtime-prep-02 và recovery-prep; focused32checks tương ứng10runtime+4recovery+7analysis+11pipeline(unchanged). ChưađóngZER52/ZER24/R5, khôngformal/prodpublication.

### ZD5-CODEX tiếp nối — 04/11/2026

Runtime02 đã chạy trước khi tiếp nhận; NOW cũ chậm. Đã đối chiếu source173/173 và raw, lấy broker history xác minh topic UNKNOWN thực sự tạo SUCCESS cùngID. Cleanup riêng CLEAN,4test attributionPASS; không đổi original UNKNOWN/INCOMPLETE. CurrentIP.4, recovery02 mới đúng1agentrestart đạt19hooks/3PVC+specpreserved46.469s. Freshruntime03 đang chạy12cell dưới protocol/caps gốc;10runtime+4recoverytestPASS/187sourcepins. Grant/biên giới hiện tại ở session-20261104/scope.json và runtime-prep-03/authorization.json. Không cloud/formallock/publication/Done. Hai reviewer độc lập chỉđọc; graphcanonicalstale/untrackedkhôngmapped nên directsource/rawreview, khôngclaimgraphcomplete. Khi tiếp nối kiểm actualprogress/acceptance/process/cleanup, không phát lại consumedattempt.

### Handoff cuối ZD5-CODEX — 04/11/2026

Runtime03 đã kết thúcINCOMPLETE1189.407s:3candidate/1readinessFAIL/8NOT_RUN. Không đủpilotlặp/khôngkhóasốlặp. All4cleanupCLEAN/8ownedprocessclosed;actual24HTTP/6TCP/2modelcalls,known1338input+144output/estimateUSD0.0002058. B0/C0benign,B1/SQLInativecontainment+benignTTL180,B2/C0NO_ACTIONđượcrawreviewđộc lập. Ca4PSI1.18 tại strictsettle>1 chưa gửiworker/traffic/model; giữfailure.1401new+842olderhashesverified. Đọc session-20261104/final-runtime03-review.md/original+corrected+finalanalysis vàhashmanifests tạiwriter.

BáocáoanalyzerđãsửaHealerABSTAIN/allattemptusage/missingbudgetvàbindretainedprotocol;14uniquetestsPASS,reviewREADY. Runtime04sửachờcốđịnh60s trướcgiữnguyên30sgate ởmọica;liveimmutableID+NodeUID+IP/staticloopbackcheckparent/work/cleanup,cleanupquaGOgatekhôngphụthuộcworkauthexpiry.201sourcepins,14runtime+4quiettestsPASS;independentreviewREADY. Source/raw03snapshotbấtbiến;currentREADMEđãđổisau03đượcpinlạichogói04,khôngclaimcurrenttreeđúnghashas-executed03.

Runtime04NOT_APPROVED/NOT_RUN,khôngauthorization;pendingfreshsinglebatchgranttheoproposal/source-manifest/protocol. Khôngrestart/cloud/build/deploy/publication/merge/Done. Khôngchạy bùlượt03,khôngnớiguard;mọirunfailvẫntrongledger. ZER53formalcount/protocol riêng;parentZER24chưađạt. Primarydoneauthorizedscopeđếnđâychờnewgrantafterone-shotstop.


### Runtime04 và bản sửa tối thiểu đã review — 04/11/2026

Hoàng cấp fresh grant một batch04: “được hãy hoàn thành tốt issue này”. Runtime04 kết thúcINCOMPLETE189.75s, planned12/attempted1/candidates0/11NOT_RUN;0provider/worker/fixtureHTTP/TCP. Kafka create observations có partialsuccessstdout nhưng quá10sCLI, sau14s cảtermination bịCOMMAND_TIMEOUT;durableUNKNOWN giữ nguyên. Chưa đếnfixedquiet60 hoặcstrict30gate nên chưa đánh giá được mitigationtài nguyên. Cả2ownedtreesclosed/reaped, exit1 giữ nguyên.

OriginalcleanupINCOMPLETE/UNKNOWN bất biến. BrokerSUCCESS+TopicRecord khớp window/run/topicID được xác minh, separatecleanup04 exactdelete saulivebrokerUID/TopicID/emptyoffset0/staticpin/resourceguard: CLEAN/all3topicsabsent/sharedspec+restarts giữ nguyên, cleanupownedprocess exit0closed/reaped.310original04+1401runtime03+842olderhashes verified. Analyzer4 output riêng candidate0/attempted1/missingbudget1/incompleteaccounting/nullcount+projection. Xem docs/evidence/ZER-52/session-20261104/final-runtime04-review.md và final04-session.json.

Runtime05 chỉprepared/noauthorization/noruntime: overridekube đúngownedcreateCLI10→30s, inheritedownership+guard/deadline/cancellation unchanged,no retry. Protocol3/profile/method ghi đúngsetup; analyzer4 bổsungbinding saufindingđộc lập,2oldFAIL→16uniquePASS.25runtime/quiet/topic testsPASS;216sourcepins khớp cuối sauREADMErepin. Hai lensREADYforfreshgrant;native30scompletion/quietmitigation chưachứngminh. Exactcaps12cell/2h/8calls giữnguyên,khôngrestart/cloud/build/formal/publication. Freshapproval theo consumed04 noimplicitretry boundary;ZER52 vẫnInProgress/ACchưađạt,khôngđóngparent24/53/Done.


### Review RCA Claude — 06/11/2026: PARTIAL, chưa tiếp tục runtime

Scope checkpoint: Hoàng yêu cầu dừng triển khai, để Claude điều tra RCA rồi Codex review trước khi làm tiếp. Phiên này chỉ đọc pasted handoff, retained source/raw và metadata; ghi handoff/NOW. Không native lab/model/key/restart/diagnostic, không sửa runner/test/evidence gốc, không publication hoặc Linear write. Writer HEAD7f806f13bc989934b7c880dcef5dfb6897c73695, branch zer-52-repeated-pilot; dirty notes và ZER23/ZER52 evidence cũ giữ nguyên. Live ZER52 read-back06/11 vẫnInProgress, updated04/11. Skillgitnexus-debugging dùng làm navigation; graph indexed27/10/oldbranch/FTSmissing, queryempty/contexttopicnotfound không được tính coverage. Directsource hashes của ZER21lab và ZER46command khớp snapshot/runtime04manifest.

Kết luận: chưa chấp nhận nhãn “RCA complete”. Đã xác minh đúng cơ chế timeout và UNKNOWN→guardedcleanup, chưa xác minh nguyên nhân latency hoặc root cause xuyên runtime01–04. Bản tăng10→30s trước đây chỉ là mitigation đã kiểmoffline, không phải rootcausefix; giữ runtime05 HOLD và không tự triển khai phương án reconcile thay thế.

1. Chuỗi runtime04 đúng: raw runtime-04/trial-01/raw/0053.json at1793796235.5005496→1793796249.5033014, COMMAND_TIMEOUT/cancelled, partialCreatedtopic. Inherited ZER21lab.py:292–314 persistsUNKNOWN rồi calltimeout10; exception bỏ quaOWNED. ZER46run_component.py:119–165 giữ rawpartial/terminate()/kill(). Cleanup ZER21lab.py:558–587 cố ý khôngdeleteUNKNOWN. Đây là guard an toàn, không tự chứng minh nó là bug gây Kafka chậm.
2. Bảng nguyên nhân trực tiếp cần đủ4lượt: runtime01missingnativepolicyhooks (staleNodeIP là inference đã ghi, khôngmemory-stateproof); runtime02MEMORY_STOP khi tạo topic và unknownorphan; runtime03PSI1.18 strictgatefailfirstsample; runtime04CLIcompletiontimeout. Không suy một rootcause chung hoặc independence từ các stoppingpredicate khác nhau.
3. Runtime04 resource-samples ghi PSI0.48 tại1793796235.3505764 và0.32 tại1793796240.2451277 gần lệnh0053, hostAvailable~3.1GB/VMAvailable~2.2GiB. Hardmemoryguard khôngfired, chưa đủ loại trừ memory/CPU/IO/scheduling contribution. Broker snapshot resourceCPUlimit500m/memory768Mi hỗ trợ giữ CPUthrottling như hypothesis, chưa có cpu.statdelta lúc lỗi để xác nhận. Diagnostic snapshot muộn hơn không chứng minh nguyên nhân lịch sử.
4. Broker-history04/current-logs: controllerSUCCESS+TopicRecord12:43:58.288Z, partitioncreation12:44:05.423Z, configpublication12:44:09.759Z. Clientwindow12:43:55.500–12:44:09.503Z. Không có timestamp từng dòngstdout nên chưa biết dòngCreatedtopic xuất trước hay trong terminationgrace, hoặc clientđang kẹt ở pha nào. Khoảngwall14s bao gồm cancellation/termination, không phải đo latencynativecreate14s. Các đồng hồ host/broker chưa có syncerrorbounds; chỉ timelinecorrelation, không precise crossclockdurationclaim. Hostownedtreeclosed/reaped không tự chứng minh remoteJVM lifecycle. Dùng đúng tên terminate()/kill() trênWindows, không khẳng định UnixSIGTERM/SIGKILL từcodeportable.
5. Reconciliation có thể cải thiện recovery/cleanup cho ambiguousoutcome; chưa giải quyết latency. KhôngpromoteOWNED từ list/describe/name/offset0 alone: cần originalintent+preabsence/brokerUID+brokerSUCCESS/TopicRecord/topicID/timewindow provenance, giữFOREIGN/UNKNOWN khi khôngđủproof; nếuguard/cancel/timeout đãdừng, reconciliation khôngđược tự biến failedsample thànhPASS hoặc tiếp tục batch. Retain originalfailure và receiptbổ sung riêng.

Yêu cầu Claude bổ sung trước triển khai: cung cấp fullpath fileRCA (handoffchỉghi side-session-notes/.../ZER-52-RCA.md, chưa tìm thấy trong3vịtrírepo/writer/workspacesibling đãkiểm); sửa nhãnrootcause/independence; đưa hypothesis→evidence/counterevidence→discriminatingcheck cho Kafka CPUthrottling, memory/IO/scheduling và execstream/remoteJVM lifecycle; phân biệt những điều không thể suy ngược từsnapshothiện tại. Soạn một diagnosticplan read-only exacttarget/ID, sốlệnh/thờilượng/tàinguyên/stop và expecteddiscriminatingresults; chưa tựchạy hoặc tạo topic/model/restart. Chỉ sau khi reviewplan mới xác định thao tác còn cần Hoàng duyệt. Rootuserhold vẫn hiệu lực.


### Review RCA v2 Claude — 06/11/2026: PARTIAL; ưu tiên Tier A sau duyệt

Scope: review file scratch/zer52-rca/ZER-52-RCA-v2.md và retainedraw/source offline, tra primarydocs về PSI/cgroup/Prometheus/kubectllogs. Không native lab/APIproxy/diagnostic/model/key/restart, không sửa runner/test/evidencegốc hoặc Linear. HEAD7f806f13bc989934b7c880dcef5dfb6897c73695; writer/dirty giữ nguyên. Chỉ cập nhật issuehandoff/NOW. Runtime05 vẫnHOLD, khôngauthorization/run.

Bằng chứng mới đã đối chiếu: brokerlogs04 có TopicRecord12:43:58.288→Creatingpartition12:44:05.423 (7.135s, sai khác1ms so bảngv2 là khôngchặn);2heartbeatcancelled4503/4502ms. Runtime02 có6.166s giữaTopicRecordvàCreatingpartition, cùngheartbeatcancel. Đủ chứng minh bất thường xuất hiện trong logbroker, không chỉclientwrapper; chưa chứng minhfsync/GC/CPU/host lànguyênnhân. Không bắt Claude viết lại prose thêmmộtvòng trước khi bảo toànhistory; các giới hạn suy luận dưới phải mang theo diagnostic.

Các điểm còn cần chỉnh/khoanh kết luận:
- RCAv2:17/46/54/87: chưa có timestampdòngstdout, nên khôngkhẳngđịnh Createdtopic/response cótrướcdeadline10s hay teardowncủalượtfailedbìnhthường. HostkubectlexitkhôngchứngminhremoteCLI JVM đãexit; heartbeatthứ2 sauhostexit chưaloại trừCPUcompetition/remoteJVM. Chỉxácnhậnbroker-sidegap+hostcancellation, pha client/remote cònUNKNOWN.
- RCAv2:89/150: không dùng lifetimecounter<7.1s để “refute” CPU/I/O. CFSstat khônghạchtoánmọi loại CPUwaiting hoặcancestorquota; PSIđo stalledtaskscủaphạmviđượctheo dõi, khôngphải mọi latencydo dependency. Giữ lowercounters là phảnchứngcógiớihạn, xétancestor/target/epoch; không gánmemorychắcchắn chỉ làtriệuchứng. Primarydocs: https://docs.kernel.org/admin-guide/cgroup-v2.html#cpu-interface-files và https://docs.kernel.org/accounting/psi.html . Counterlarge trong2ngày cũng khôngquy thuộclỗicũ.
- RCAv2:151: secondJVM hiệntại cần correlate starttime/command với oldattempt, khôngtựgọi làleak của04. KhôngcóJVMhiệntại khôngchứngminh khôngtừngleak lúc04.
- RCAv2:154/157: GCrefuted chỉkhi logcoverage/epoch/timestamp/rotation đủtoànbộinterval. TierD --since-time cũ + --tail400 cóthểtrả400dòngmớinhất và bỏwindowcầnđọc; lọc phía host khôngphụchồiphầnđãbịtailcắt. Cần boundedbytecapture với coveragecheck;thiếu/truncated=UNKNOWN. Primarydocs https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/ .
- Đếm lại raw KafkaCLI02–04:76attempts=74exit0completed+2cancelled (rt02t2/0051=2.224s MEMORYSTOP,rt04/0053=14.003s COMMANDTIMEOUT). Mediancompleted3.0217s;successfuloutlier9.339/5.634s,14.003s là cancelledwalltimekhôngphảicompletionlatency. Khôngtrộn mẫu số74completedvớibaoutliergồmcancelled.

Tier A — hướng review kỹ thuật READY với envelope chỉnh dưới, PROPOSED/NOT_APPROVED/NOT_RUN;B/C/D vẫnchưaduyệt:
1. Một gói đọc lịch sử qua APIserver serviceproxy; tốiđa48GET bao gồmdiscovery/identity/metadata+queries, tuần tự/concurrency1, tốiđa10phút,≤12s/clientrequest và≤5s/queryserver,0retry. Responsecap4MiB/request; vượtcap/lỗi/timedout/targetdrift thì lưu partial+stop, khôngtựtăngcap. Khôngexec/portforward/start/restart/scale/topic/model/key hoặcpublicwrite. Localrawartifactmớichỉghi vào scratch/zer52-rca/tier-a-01/, exclusiveclaim;khôngghiđèhistory hoặcchạytrùng.
2. TrướcGETđầu: xácminh statickubeconfigcontext k3d-zero-door/https127.0.0.1:7356,khôngproxy/execauthprovider;khônggọiendpointtừuntrustedoutput. Discovery chỉnamespace monitoring đểpin expectedPrometheusservice/port9090,recordserviceUID/selectorpodUID/PVC đểđối chiếustorage. Ađọcdatahistorical khôngphụthuộcoldbrokercontainer hiệncònchạy; brokerUID/containerinstancehistorical phải joinqua retainedlabels/id/container_start_time hoặcrecord identityambiguous, khônggánseriescủaincarnationmới vào04. B/C identitygatecũkhôngđượcápdụngđểvôcớchặnhistoryA.
3. ƯutiênW02 03/11T19:18:30Z–19:21:30Z vàW04 04/11T12:42:30Z–12:45:30Z, rồibaselineB04 04/11T12:30:00Z–12:33:00Z. W03optionalchỉnếucònquotaGET/time. Exportrawcounters/samples+timestamplabels trước interpret(rate/increase), giới hạnseriesđểkhôngqueryrộngvôhạn. Q1–Q11 theoClaudev2chỉvớimetric/labelthựcđãdiscover; ghiđúngversion/queryURL/PromQL/timewindow/step. Missingmetric/reset/gap/unknownidentity/truncated/NaN khôngcoilà0hoặcrefuted.
4. A0 /series làmetadata, khôngchứngminh cósamplestrongwindow;lowesttimestampcũngkhôngchứngminhtừngmetricđủcoverage. Dùng actualsampletimestamps/counts/rawcounterresets; node-exporter/GC/raftserieskhôngnhấtthiếtcópodlabelnên cần boundeddiscoverytheo metricfamily/job/instance đúngtarget. Q10 scrape_duration khôngđủchứngminhcalendar-schedulingjitter: kiểmrawup/sampletimestamps/gaps,khôngsuy scrapesmấtmọitarget chỉtừ query_rangeđãresample. Primarydocs https://prometheus.io/docs/prometheus/latest/querying/api/#querying-metadata . Emptyquery=recordUNKNOWN và tiếp phầnđộc lậptrongbudget; khôngthêmfallbackops.
5. Bound10min áp dụng toàn gói, khônghứachắc<2min cho36GETtimeout12s;48làhardcap bao gồmoptionaldiscovery, không48+extras. Chọnsửa saukhicóevidence, khôngsửaquota/storage/heap theo rankinggiảthuyết hoặcresume05.

Nguồnretention repo infrastructure/helm-values/prometheus-values.yaml:19=3d,41=scrape30s,29=2Gi;đâylàsourceconfigchưakiểmliveeffectiveflags/storage. Cửa sổW02 cónguycơhếtlưuquanh02:20sáng07/11giờVN (06/11 19:20UTC),W04quanh19:44ngày07/11VN;khôngphải harddeadlineđãđohoặcclaimdữliệumấtvĩnhviễn. ActualretainedcoveragecầnTierA. Hiện tại chưagọiGETlabnào. Một approvalgóiAđãkhóabounds làđủ;khôngxin duyệt từngGET,khôngmởB/C/DtừA.


### Review attribution §11 / tierA-run5 — 06/11/2026: I/O anomaly supported, nguồn vẫn UNKNOWN

Scope/checkpoint: root Codex review dữ liệu Claude đã thu theo ownergrants tại side-session. Không phát lại6calls hoặc yêu cầu lặp manualcheck. Chỉđọcraw/recomputeoffline/primarydocs, ghi receipt/handoff/NOW; khôngPrometheusGETmới/nativeexec/model/hostdiag, khôngsửarunner/guard/protocol. WriterHEAD7f806f1/dirtyngoàiscope giữ nguyên. RawRCAv2/tierA-run5 pins + computation ở docs/evidence/ZER-52/session-20261106/attribution-review.json; originalkhôngsửa. Runtime05HOLD.

Đãreproduce: ioAPI success/no warnings, merge max cácnode-exporters được579evaluationtimestamps;92timestamps có increase(io_fullstall[2m])>2s; exacthotmatchesepisodes2.json. Gộphotpoints cách≤120s được30nhóm (nếu≤60s thì35),4nhóm overlap1366recordedcommands vớisupport2m. Quan sátlặplạibênngoàirecordedpilotactivity là bằngchứngcógiátrị: khôngphải mọiI/Oepisode đều cần lệnhpilot làmtrigger. Giữ brokerlatency/PSI/disklatencycorrelation đãđối chiếu; khôngbiến nguồnWindows thànhrootcauseđãchứngminh.

Findings chặn kết luận mạnh trong RCAv2§11:
- [P2] lines304–305/313/323:92/579=15.889% POSITIVE EVALUATION POINTS, không92phútphysicalstall hoặc16%uptime. Sliding2m/step60 làmwindows chồngnhau, positivewindow cóthểdo cùngvàigiâystall.579 làtimestamps cóqueryoutput, khônguptimemẫuđộc lập. increaseextrapolatetofullrange; boots/gaps/coverage chưa đầy đủphysicaltimeline. Ghi30nhómtheo explicitthreshold/merge120s, không “fullcoverage/exact30physicalepisodes”. Source https://prometheus.io/docs/prometheus/latest/querying/functions/#increase .
- [P2] lines309/314–315/319:byte-rateflat/correlation−0.01 khôngloạitrừpod/nonpodVMwriters/đưa hoststorage thành lời giải duy nhất. I/O latency/flush/IOPS/queue/accesspattern/asyncwriteback/metadata khác bytevolume; hoànthànhbytethroughput cóthểgiảm khiI/Okẹt. MộtGETnodewritebytes mới cũngkhôngthểbácbỏk3s/containerdtheo logicđềxuất. Chỉkếtluận chưaquythuộcđượcnguồntừbyteseriesnày. Source https://docs.kernel.org/admin-guide/iostats.html .
- [P2] line314:26nhómkhôngoverlaprecordedactivity chỉchứngminhpilotcommandskhônglàđiềukiệncầnchomọinhóm; khôngloạitrừKafka/pod ở4nhómtrùng hoặc Kafka/backgroundfsync chưađượcrecord. steal0/scrapescadence30s cũngkhôngbácbỏpause7s hoặcstealkhôngreported. sdd→mount→DockerVHDX→hostphysicalstoragechưađượcmap (§10thừanhận); attributionbelowVM vẫnUNKNOWN.
- [P2/reporting] line309 “No pod's write rate is higher” khôngđúngraw. PairedfiniteobservedmeansdecimalMB/s: Kafka hot0.026458/cold0.025526 (89/484samples),ESd4b4g0.026238/0.019786 (15/99),ESfsmmd0.022851/0.018890(32/263),fluentbit0.005756/0.005035(89/483). Đây cũngkhôngchứngminhcause; cần ghi perpodcoverage/n cùngwindows, khônggom thiếu=0 hayso sánhtotalmeanvớimeanpodkháclifetime. ReadEScácrevisioncócoveragekhácnhau nên globalcoldmax≤0.027 cũngkhôngđúngmọirevision(s2kv9cold0.06044decimalMB/s). KhôngcầnhỏiGETmớiđểsửanhãn/kếtluậnnày.

Kếtluận review: đủ evidence giữ I/Opressure/latency là disturbance lặp lại quantrọngvàlàứngviênproximatecontributor cácKafkaoutlier; khôngđủcausalattributiontớiWindows/VHDXhoặcbácbỏpods/VMsources. Khôngsuy hostcontention/AV/paging cụthểhoặcthựchiện thayđổihost từRCAhiệntại. Khôngkếtluậnrt03memorygateđộclậpcausal chỉvìpatternkhác; giữdistinctobservedpattern/unknownsharedroot.

Bước ưu tiên: khép phầnscanlab ởmứcbằngchứnghiệncó, sửa kếtluậnnguồn/ngưỡng trongnote; khônglặpGETbyte-only để “loạitrừnguồn”. Nếu cần tìmroot sâu hơn, Claude soạn một gói quan sát chỉđọc cómappingđúngdisk/mount/VHDXvàcorrelateI/Oqueue/latency/flush host–guest trongcùngđợtbackgroundtựnhiên, với exacttarget/bounds vàquyềnriêng; chưachạynativehoặcmởpilot. BổsungI/Otelemetry vàoexistingread cócơsởvềobservability, nhưngngưỡng/stop/NOT_RUN/flag làprotocoldecision riêng, khôngtựdùng16% hoặcchỉgiữcácsampleđẹpgâychọnlọc. Khôngtriểnkhaihoặcauthorize05trongreview.

### Review RCA §12 và draft host–guest §13 — 06/11/2026: corrections ACCEPTED, plan CHANGES_REQUIRED

Scope checkpoint: ZER-52, Hoàng yêu cầu RCA trước runtime. Chỉ đọc RCA, nguồn kỹ thuật chính thức, Git và live issue; chỉ ghi mục này và hai NOW (root/writer). Không chạy Prometheus GET, Docker/kube/WSL/typeperf, sampler hoặc model; không sửa source/test, RCA của Claude, raw hoặc protocol. Writer HEAD 7f806f13bc989934b7c880dcef5dfb6897c73695, branch zer-52-repeated-pilot; giữ dirty note/NOW và untracked ZER-23/ZER-52 evidence. Live Linear đúng zero-door, ZER-52 In Progress, updated04/11/2026, AC-01 chưa đánh dấu. RCA được review: R:/_Projects/Eurus_Workspace/zero_door/scratch/zer52-rca/ZER-52-RCA-v2.md, SHA-256 fadddc45fcf42c74a002760b25ed308e6939a161c95771a9e335257760dd8901, 408 dòng.

**§12 lines328–336 ACCEPTED:** đã rút tỷ lệ uptime, nguồn Windows độc tôn, loại trừ pod/non-pod bằng bytes và khẳng định memory gate độc lập; giữ ngưỡng/gap nhóm, coverage và UNKNOWN. §11 superseded đủ bảo toàn lịch sử; không cần xóa hoặc đo lại. RAM/kernel/flush ở §13 lines344–347 là inventory lịch sử, chưa phải snapshot hiện tại/capability proof.

**Bốn finding cần sửa gom trong §13 trước thực thi:**

1. **[P2] Mapping chưa đủ VERIFIED, Phase0 có phép đo ẩn (lines355–367).** Ops/s trùng trong60s idle và kích thước khớp chỉ là correlation, không duy nhất hóa guest device→VHDX; cache/batching/merge có thể làm rate khác hoặc nhiều thiết bị cùng gần0. Giữ LIKELY trừ khi có liên kết định danh/metadata đủ truy vết độc lập. Mountinfo trong container chưa tự cho bind-source trên Docker VM; bổ sung metadata mounts của đúng hai container nếu cần, không đoán đường PV/containerd. Phase0 hứa<1min nhưng thêm60s co-sample, chưa tính identities/clocks/discovery; chuyển co-sample sang Phase1 hoặc ghi đủ envelope. Dùng typeperf -qx để liệt kê instance: -q không liệt kê instance. Chốt exact counters/device sau discovery; mapping/counter thiếu thì downgrade hoặc dừng, không chọn đại. [Microsoft typeperf](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/typeperf).

2. **[P2] Residual/process I/O không quy thuộc nguồn như đang viết (lines372–379,392–396).** diskstats ops − Σ node-root io.stat ops chưa chứng minh cùng lớp thiết bị/accounting/timing, có merge/writeback/metadata và coverage gap; không gọi phần chênh là I/O ngoài k3d hoặc dùng chọn O3. Đọc mọi cgroup để khảo sát được, nhưng aggregate tránh cộng cha–con; pin maj:min và xác minh hierarchy/scope. /proc/PID syscr/syscw là syscall counts; write_bytes tính lúc làm bẩn page, không phải disk completion. Windows Process IO gồm file/network/device, không gắn riêng đĩa VHDX: spike ở process khác chưa chứng minh tranh đĩa; vmmemWSL flat chưa loại trừ guest writes qua System/cache. Giữ series như tín hiệu hỗ trợ có coverage, không tên thủ phạm; thêm PID/start identity khi theo process. Không cần mở tracing để sửa logic. [Linux proc](https://docs.kernel.org/filesystems/proc.html), [cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html), [I/O stats](https://docs.kernel.org/admin-guide/iostats.html), [Microsoft Process counters](https://learn.microsoft.com/en-us/previous-versions/aa394323(v=vs.85)).

3. **[P2] O1–O5 còn biến đồng thời thành nguyên nhân; cadence không khớp (lines389–400).** Đổi host-origin/guest-origin/virtualization/flush-amplification thành pattern hỗ trợ hoặc chưa phân biệt giả thuyết. Host spike có thể là hậu quả guest I/O; guest spike/host flat có thể do missing counter, averaging/cache/clock gap, chưa quy virtualization. Flush count/ms cao chỉ cho thấy flush liên quan ở thiết bị, chưa chỉ issuer hoặc amplification bằng wios trùng. Giữ UNKNOWN/AMBIGUOUS, không bắt buộc chọn nguồn. SG2/SH2 mỗi5s nên không onset-align mọi nguồn với ±(δ+1s); dùng khoảng lấy mẫu thực tế/duration mỗi read. Định nghĩa baseline trước (cửa sổ/số mẫu/zero floor), xử lý reset/missing/irregular samples; writes=0 là thiếu latency, không latency0. Δwrite_ms/Δwrites là latency request hoàn tất, có thể bỏ phần stall đang treo; giữ in-flight/PSI. Cửa sổ mới không chứng minh nguyên nhân runtime lịch sử.

4. **[P2] Envelope/lifecycle chưa kiểm được chỉ từ loop/-sc (lines350–387,403–406).** -sc là số mẫu, không hard wall-clock deadline; loop kiểm giờ giữa read có thể chậm/kẹt. Chốt monotonic deadline toàn run, timeout từng command/read, watchdog/stop có owner, parent-death/output-block handling, hai node/container IDs chính xác trước exec. Ghi số sampler/process, numeric byte cap và giới hạn PID/cgroup/files; cap/permission/coverage thiếu thì partial/stop rõ ràng. 1%CPU/<50MB là ước tính chưa đo. Cleanup bằng run-marker + PID/start identity trên host/guest, chỉ stop actor của run; tasklist toàn image không phân biệt typeperf người khác. Guest task kẹt chưa xác minh kết thúc thì UNKNOWN/leftover, không CLEAN/kill global/restart. Offline test bắt child/client chết, blocked output/read, reset/missing/zero-baseline và stop/size caps; mock không chứng minh native overhead/lifecycle. Clock bracket là interval-bound với clock-stability assumption; ghi actual collection intervals/jumps/gaps, không suy chính xác hơn cadence.

**Next action:** Claude sửa gom §13 theo bốn finding; giữ thiết kế tối thiểu để thu bằng chứng đồng thời, không hứa truy ra root cause bằng30min counters. Không thêm GET byte-only hoặc tracing. Sau sửa, chuẩn bị orchestrator/test offline trong phạm vi Hoàng cho phép rồi review mã; duyệt thực thi Phase0/Phase1 dựa trên packet/counters/caps cuối, không xin duyệt lặp cho chỉnh wording. Đây là review kỹ thuật, chưa cấp quyền host/guest hoặc đổi môi trường. Runtime05 HOLD/NOT_APPROVED/NOT_RUN; không authorization.json/runtime-05 khi kiểm. Không Linear write/publication/commit/push/merge.

### Retest thiết kế host–guest §14 — 06/11/2026: ACCEPTED_FOR_OFFLINE_IMPLEMENTATION

Scope: tiếp tục review delta ZER-52 theo yêu cầu Hoàng, chỉ đọc §14 và đối chiếu bốn finding ở mục138; ghi review và NOW root/writer. Không native diagnostic/GET/exec/WSL/typeperf/model, không sửa RCA/raw/source/test hoặc cấp quyền runtime. Git HEAD vẫn 7f806f13bc989934b7c880dcef5dfb6897c73695, dirty scope như checkpoint trước, giữ nguyên phần ngoài allowlist. Bản RCA SHA-256 **2e877f427531dec6bbcd248bb3f223e907121c55207869642cbc755ce0ced0bd**, §14 lines411–601 (601 dòng có newline kết thúc). Không xác minh bản sao notes vì không cần cho review này.

**Retest bốn finding:**
- Mapping: §13 có SUPERSEDED; device→VHDX tối đa LIKELY, co-sample không nâng confidence. Metadata-only Phase0 có inspect mounts/-qx và envelope180s; packet riêng trước Phase1.
- Attribution: đã bỏ residual và per-process sampling; giữ io.stat hỗ trợ, không parent/child sums hoặc suy nguồn từ throughput.
- Analysis: patterns mô tả + alternative explanations/AMBIGUOUS; baseline/reset/gap/zero-write và stuck-I/O được định nghĩa; slow series dùng interval riêng, không giải thích ngược các runtime lịch sử.
- Lifecycle: có monotonic envelope, byte caps, owner identity, watchdog, leftover UNKNOWN và mock limits. Đây là thiết kế; chưa chứng minh native lifecycle/overhead.

**Kết luận:** chấp nhận chuyển sang orchestrator/guest loop/analyzer/tests **offline** trong scratch như §14.8. Không cần thêm vòng duyệt wording trước khi viết mã. Review mã sẽ kiểm các điều kiện triển khai dưới đây; chúng không đòi phép đo mới hay mở scope:

1. **Mandatory vs optional:** rule “drop missing series” (line475) chỉ áp dụng telemetry phụ. Thiếu timeout/cancellation, identity/route pin, clock cần cho alignment, host-memory hoặc guest-memory guard thì fail closed/PHASE1_NOT_VIABLE. Reuse Docker context desktop-linux, kube context và static loopback guard hiện có trên mọi native path; pin hai immutable container IDs trước exec. Packet nêu minimum viable host/guest series, exact devices/counters, caps và optional-series omissions; không tự mở rộng sau approval.

2. **Giới hạn cả lượt quét và đọc pipe:** 2000 cgroups × timeout2s mỗi file chưa là budget của cả scan. Chốt whole-scan/iteration deadline và skip/partial khi hết budget để không làm fast stream đói; dùng elapsed time thật cho rate/cadence, không coi “mỗi5th iteration” luôn là5s. Byte caps áp dụng cả stderr, metadata và dữ liệu chưa có newline; dùng chunk/drain có giới hạn, không readline tăng RAM vô hạn. Actor list chính là long-lived actors; short-lived timeout/cat/cleanup/identity helpers cũng cần bounded concurrency/deadline/ownership. Watchdog không bị blocking identity read hoặc lưu output giữ quá deadline; timeout cleanup tính trong envelope, còn leftover ghi UNKNOWN.

3. **Confidence có điều kiện và analyzer coverage:** mountinfo maj:min chỉ VERIFIED cho mount thật sự được resolve, không tự suy overlay/tmpfs/0:* là backing sdX hoặc storage path chính xác. Không đủ kernel/device/bind evidence thì UNKNOWN; packet giữ confidence từng link. Không có episode chỉ NOT_OBSERVED khi coverage tối thiểu hợp lệ; nếu run abort/gaps/guard/cap không đủ, ghi INCOMPLETE/INSUFFICIENT_COVERAGE thay vì kết luận không có episode. Không có baseline/host counterpart đủ thì AMBIGUOUS/PN, không “guest-only” mạnh. PF ratio cần units và nonzero floor rõ cho flush count rate/flush-time rate; không trộn cumulative count với baseline rate.

Offline tests tập trung vào các failure path đã liệt kê cùng ba điều kiện trên, bằng fake CLI/fixtures, không native discovery. Không đòi mock chứng minh kernel stall hoặc Windows overhead. Bước tiếp theo Claude bàn giao trọn mã + offline results + exact proposed invocation/caps để Codex review. Sau đó Hoàng duyệt Phase0, review phase1-packet, Hoàng duyệt một Phase1 window như §14.8. Runtime05 vẫn HOLD/NOT_APPROVED/NOT_RUN; chưa cho chạy host–guest, không Linear write/publication/commit/push.

### Review mã host–guest §15 — 06/11/2026: NOT READY, sửa gom trước Phase 0/1

Scope/provenance: review toàn gói mới R:/_Projects/Eurus_Workspace/zero_door/scratch/zer52-rca/hostguest-tool/ (6 Python/shell implementation files, analyzer, fake/tests, README; không review toàn dirty tree). Writer HEAD7f806f13bc989934b7c880dcef5dfb6897c73695; package ở root scratch gitignored, không có base diff/merge-base áp dụng. RCA SHA d5f694225c551a4f05d3d85a27bf13a9deb81879df092d33455ddf9ee20dc8d6; cả10hash trong §15 khớp. Skill gitnexus-review áp dụng với hai lens read-only lifecycle và measurement; root xác minh trực tiếp source/probes. Graph context(run_bounded) not found; detect_changes chỉ thấy2docfiles/0symbols, không cover scratch package. Không coi đó là low-risk proof; không refresh index vô ích cho ignored package; impact/taint/PDG graph pass không thực hiện được trên surface này. Review process/guard/data-flow bằng source trực tiếp.

Credit retained test receipt:32/32 PASS,285.970s,exit0; không chạy lại toàn suite khi source chưa đổi. Đã giữ log fail cũ và sửa blocked writer, không phủ nhận kết quả đó. Tests có Popen guard cho tool spawns, đồng thời dùng _real_popen cho local sh/fake internals; vì vậy không mô tả guard là bao mọi subprocess. Không có bằng chứng native lab contact trong các test đã đọc. Probe độc lập của reviewer chỉ fake/pure Python/copied fixtures; root probe cấm subprocess.Popen toàn bộ. Không chạy Docker/kube/WSL/typeperf native, không code fix trong review.

**Findings P2, cần sửa gom:**

1. **Cap riêng không stop actor còn sống — phase1.py:157–160,195–196 (common.py:80–101).** out_st/err_st chỉ được update sau drain EOF; watchdog thấy dict rỗng suốt khi actor còn chạy. Qua cap riêng, drain bỏ bytes nhưng không làm shared budget exceeded; on_out còn cập nhật last_rx. Probe Python-only: child sống, phát200B với cap20B, lưu20B nhưng capped=false/out_st={}/budget_exceeded=false. Test flood/no-newline hiện cho phép LINE_TOO_LONG nên bỏ sót. Publish cap event/state ngay khi chạm và vượt cap, stop theo watchdog; test short-line stream vượt cap riêng rồi tiếp tục sống (cả stderr), không dựa EOF/line limit.

2. **Packet malformed có thể spawn rồi bỏ teardown — phase1.py:75–79,377–381.** Validator chỉ kiểm actor names, không role/node bindings. Chỉ đổi node của actor thứ2 thành other vẫn ACCEPTED; run đã spawn server-fast rồi actor_argv ném PACKET_INVALID actor node ngoài spawn try, không gọi teardown. Root pure-stub probe tái hiện đúng; không có actor thật trong probe. Validate toàn schema/bindings trước spawn và bảo vệ toàn active lifetime bằng finally cleanup/report, kể cả exception/SIGINT trong startup. Cùng nhóm validation: bỏ Current Disk Queue Length vẫn pass validate_packet (lines84–87), trái minimum required. Test invalid second actor phải fail trước spawn; test exception sau first spawn phải có owned teardown.

3. **Coverage theo dòng thay vì series tạo kết luận sai — analyze.py:69,137–141,262–277,337–338,396–399.** Root probe packet pin sdd+sde nhưng cả400samples chỉ có sdd vẫn NOT_OBSERVED/coverage0.9975/flush_fields=true; xóa mọi PSI line cũng NOT_OBSERVED. Lens probe có400hostrows, latency/queue trống nhưng Disk Writes/sec hữu hạn: usable có write-rate baseline nên báo PV dù required baselines n0. Đếm finite/valid coverage từng pinned device và mandatory counter/PSI, actual intervals/gaps, cùng aligned host latency+queue; thiếu thì INSUFFICIENT_COVERAGE/PN, không NOT_OBSERVED/PV dựa rows khác. Test thiếu một thiết bị, thiếu PSI, blank required host counter nhưng auxiliary counter còn đủ.

4. **PG dùng slow interval đã đánh dấu gap — analyze.py:315,356–365.** Baseline lọc regular nhưng onset selection không lọc. Probe bỏ8slow samples tạo interval335→380s qua onset349–350; wios tích lũy tăng1000 tạo PG ratio23.22 từ gap45s, vượt gap cutoff7.5s. Loại interval irregular/invalid khỏi PG, giữ thiếu coverage và alternative explanations; test onset nằm trong slow gap, không gán spike45s cho onset.

5. **Inspect lưu thừa trường ngoài metadata đã chốt — phase0.py:339 +322–328; phase1.py:265,280.** Native argv là docker inspect đầy đủ, rồi save_rec lưu toàn stdout trước filtering. Full inspect gồm Config.Env và các trường không cần cho mapping/identity. Probe replay cached transport thêm canary giả vào Config.Env: raw/02-inspect.json giữ nguyên canary. Không khẳng định secret thật đã bị thu (chưa native run). Lấy allowlist fields ngay từ inspect format/output (Name/Id/State cần thiết/Mounts và metadata thật sự dùng), kiểm raw receipts không chứa trường khác; áp dụng cả identity-start/recheck. Không chỉ lọc phase0-parsed sau khi raw đã lưu. Thêm synthetic Env-canary regression.

Evidence: writer docs/evidence/ZER-52/session-20261106/hostguest-review/root-probe.py và root-probe-results.json; isolated lifecycle probes tại root scratch/zer52-rca/review-probes-lifecycle/. Root probe bản đầu thiếu field name của stub gây AttributeError; đã sửa stub và chạy lại, kết quả cuối PacketError đúng source. Analyzer lens dùng temporary fixture copies đã dọn; kết quả và source anchors ghi ở trên.

**Verdict/next:** NOT READY để đề nghị native Phase0/1. Claude sửa cả5 finding và lỗi cùng nguyên nhân, tự kiểm focused regressions + suite cần thiết, cập nhật hashes/README/RCA rồi gửi trọn delta. Không cần xin duyệt lại sửa/test offline đã nằm trong gói. Delta3guestactors/14discoveryreads/caps mới phải ghi đúng proposed envelope cuối; chưa có approval native nên có thể review packet cụ thể sau fixes, không gọi chúng “giữ nguyên” các con số §14. Source/test review chưa chứng minh busybox/typeperf/docker-exec native hoặc overhead. Runtime05 HOLD/NOT_APPROVED/NOT_RUN; không sửa product/protocol/raw gốc, không Linear write/publication/commit/push.


### Retest host–guest r2 và Phase 0 — 06/11/2026: READY FOR PHASE 1 APPROVAL

Scope: ZER-52; writer HEAD 7f806f13bc989934b7c880dcef5dfb6897c73695. Giữ nguyên dirty work ngoài scope. Claude r2 giữ kết quả 41/41 offline PASS, 333.745s; Codex không nhận đó là suite tự chạy lại. Hai lens focused retest đã đóng đủ năm finding cũ: live byte caps được publish trước EOF, actor/counter validation trước spawn và finally teardown, coverage theo mandatory series, PG không dùng slow gap, inspect allowlist trước persistence. Native Phase 0 chỉ thực hiện sau câu duyệt riêng của Hoàng: “Duyệt Phase 0 chỉ đọc”.

Codex sửa thêm một lỗi clock admission: status OK trước đây chưa đòi rc=0 và finite guest/host bracket. phase1.py mới kiểm ba giá trị guest, finite/ordered host bracket <=5s, rc integer zero trước sampling. Regression offline 3 tests/51 cases PASS, mọi command/sampling stubbed và Popen forbidden; source SHA 0ea6aa65efc1cce8eda3a59eb0ef9732c3575858204af92a68d4cacb369935f4. Diff đã kiểm độc lập; không sửa tests/evidence/RCA cũ. Bản r2 trước fix còn tại root scratch/zer52-rca/review-probes-lifecycle-r2/phase1-before-clock-fix.py. Hash §16 cho phase1.py mô tả revision cũ, không phải revision sẽ chạy.

Phase 0: VIABLE, 2.594s, 14 reads gồm 12 command receipts status OK/rc0/không cap và 2 đọc metadata filesystem. Agent container/node/broker UID khớp; server container pin từ allowlisted inspect. Busybox capabilities, PSI, diskstats, clock bracket và mandatory host counters có đủ. Không khởi động/restart lab, đổi config hoặc chạy sampler. Lỗi launcher đường dẫn Python trước đó xảy ra trước khi script mở được; giữ lịch sử approval block và authorization riêng, không tính là native discovery retry.

Packet: SHA 31691324d60901d8bc98018235d1f7b5c98dd2e51976c8c71adfca40a277a71e; validate_packet PASS offline với Popen forbidden. Năm guest devices sda–sde; các mount dữ liệu k3d resolve về sdd (8:48) trong cùng kernel. Guest→VHDX/host volume mapping vẫn UNKNOWN. Counter names Hyper-V có disk/main/swap VHDX nhưng chưa dùng để tự nâng confidence. Vì mapping chưa chắc, packet lấy cả hai PhysicalDisk instances 0 C: R: và 1 D:, tổng 27 host counters gồm memory/CPU/Hyper-V.

Concrete Phase 1 đề nghị (CHƯA DUYỆT/CHƯA CHẠY): Bash entrypoint docs/evidence/ZER-52/session-20261106/hostguest-r2/phase1.sh, pinned source snapshot trong source/, exact packet ở phase0/phase1-packet.json. Một cửa sổ lab idle 1800s, hard envelope 2100s, tổng output <=64MiB; server-fast/server-slow/agent-slow + typeperf, helper concurrency <=2. Guard host available >=1024MB và guest memory PSI avg10 <=5; dừng khi thiếu guard/silence/cap/identity change/operator stop. Chỉ teardown actor thuộc run đã khớp identity, còn không chứng minh được thì LEFTOVER_UNKNOWN. Không workload/model/config/restart; không tự kéo dài nếu không thấy episode. Sau run phân tích offline + kiểm cleanup/report, không tự chạy lại. Hoàng cần duyệt riêng cửa sổ này theo §14.8; approval Phase 0 không bao Phase 1.

Evidence: docs/evidence/ZER-52/session-20261106/hostguest-r2/review.json, phase0/raw/, phase0/phase1-packet.json, clock-admission-test-results.txt và pinned source. Runtime05 HOLD/NOT_RUN. Chưa chốt nguồn nghẽn; chưa commit/push/merge/Linear write/Done.


### Phase 1 native — 06/11/2026: ABORTED/CLEAN; CRLF transport fixed offline

Hoàng trả lời “đưuọc” cho một lượt Phase1 đề nghị. Hash pinned source/packet khớp trước launch. Native run marker zer52hg-20261106T150658Z-7c697ccd, elapsed2.171s, ABORTED/ACTOR_EXIT:server-fast:rc=2, hard deadline respected. Cả3guest actor rc2, stdout0, stderr “sh: set: line 6: illegal option -”. Typeperf đã start nhưng không đủ observation. Owned teardown + posthoc hai pinnedcontainer done=true/left=[]; toàn bộ client exit, cleanup CLEAN. Không rerun native.

RCA của lỗi sampler xác định trực tiếp: guest_loop.sh có55CRLF; Actor dùng read_bytes gửi nguyên CR tới Linux sh. Line6 set -f nhận CR như phần option. Codex sửa một dòng Actor sang read_text(encoding=utf-8).encode(utf-8), để Python universal newline chuyển CRLF/CR về LF trước stdin. Regression2tests PASS0.025s: CRLF/LF/CR fixtures qua Actor và actual script wire không CR; Popen forbidden. Mã phase1.py mới SHA da420ec42e551f774b480b9487829557e77ae56db107761dec84dae9287a7654. Không sửa guest_loop.sh, packet hoặc snapshot/raw lượt failed.

Offline analyzer của lượt failed: INCOMPLETE/0episodes; không suy không có stall hay kết luận nguồn. Evidence tại hostguest-r2/phase1/run.json, *.err, analysis.json, phase1-outcome.json, newline-test-results.txt. Source chạy failed vẫn trong source/, revision fixed riêng source-lf/. Entry phase1-lf.sh đã chuẩn bị cho một cửa sổ mới cùng packet/bounds, target phase1-lf/, CHƯA DUYỆT/CHƯA CHẠY. Cần Hoàng duyệt lượt mới vì grant vừa rồi chỉ một lượt; không tự retry. Runtime05 HOLD. Không config/restart/commit/push/merge/Linear write.


### Phase 1 LF — 06/11/2026: COMPLETED/CLEAN; one shared latency episode

Hoàng duyệt lượt mới bằng “ok”. Source/packet pins checked before launch. Run zer52hg-20261106T151527Z-8fcb7471 completed1801.453s,7,837,964bytes, identity recheckOK,3guest actors EXITED_SELF/rc0, typeperf owned stop, both posthoc scans no leftovers; CLEAN. Evidence/result: docs/evidence/ZER-52/session-20261106/hostguest-r2/result.md and phase1-lf/.

Coverage guest99.56%/host99.17%, no mandatory failure/clock step; slow360valid samples each. Analyzer EPISODES_OBSERVED: one sdd write-latency episode ~5s at22:38:08–12, independently recomputed53–182ms across5deltas (baseline0.4ms). Simultaneous PhysicalDisk0 C:/R:90.893/76.792ms with queue4/13; later host484.621ms at22:38:15 is outside the5s guest episode. Guest flush increments378/849ms. PH/PF AMBIGUOUS; source attribution and guest→VHDX UNKNOWN. Host available >=2599MB in this window, no memory guard fired; do not project this onto historical runtimes.

Planned observation package complete; no extension/rerun. Preserve original CRLF failure. Offline216/216 Runtime05 source hashes reverified, but native admission/permission not consumed or implied. Next is scoped Runtime05 decision under existing proposal12cells/2h/8calls, not more unapproved diagnostics or claiming root process found. Runtime05 HOLD/NOT_RUN; ZER52 AC incomplete; no Linear/publication/commit/push/merge.


### Runtime05 — 07/11/2026

Hoàng duyệt một batch theo proposal và protocol đã pin. Kết quả INCOMPLETE sau 246.797s. B0/C0 dừng lúc setup, 11 NOT_RUN, 0 ứng viên đo và 0 request fixture/TCP/model. Windows Available Physical Memory giảm từ 1.494 xuống 899 MiB, dưới ngưỡng 1.024 MiB. Guest còn 2.317 MiB và memory PSI avg10 bằng 0. Nguồn làm RAM host giảm chưa xác định.

Ba topic Kafka tạo thành công trong 3,12–3,62s. Cleanup CLEAN, namespace và cả ba topic đã vắng mặt qua read-back. Hai process tree đóng và được reap, shared specs và restart counts giữ nguyên. Analyzer INCOMPLETE_DO_NOT_LOCK. 365 file evidence được hash, 216/216 source snapshot khớp. Xem docs/evidence/ZER-52/session-20261107/runtime05-result.md. Grant một batch đã dùng. ZER-52 còn thiếu dữ liệu pilot lặp.


### Runtime06 — 07/11/2026

Conditional fresh batch approval interpreted from Hoàng’s “được” after the Windows headroom proposal. Added gate25samples/120s >=2868MiB, at-claim recheck, prior05 cleanup binding and host-key routing toB2 only. Final30offline testsPASS, source independent reviewREADY, protocol byte-identical05,221pins. Actual admission min3268MiB, claim4138MiB.

Runtime06 INCOMPLETE2622.204s. First6measurement candidates cover all6combinations once. Trial07B2/SQLI stopped during transport dependency check when guestPSI24.97 exceeded5. Host3590MiB andguest2178MiB available then. Raw0094 shows guard cancellation and the handler wraps it as TRANSPORT_DEPENDENCIES_NOT_READY. Source of guest pressure unresolved. Last5NOT_RUN.

Independent raw review accepts6candidates. B1/B2SQLI source containment confirmed, B2/C0 GaiaABSTAIN retained withfirst_action_correct=false. Three known modelcalls/1956input/224outputtokens, budgetmissing07 remains explicit. n1percombination, no repeated variance or formal count. All7cleanupCLEAN/21topicabsence readbacks/14treesclosed/reaped.2516newfiles sealed,365old05unchanged. Report docs/evidence/ZER-52/session-20261107/runtime06-result.md.

LiveZER52AC reread fromcorrectLinear project, still incomplete. Currentnextissue is guest pressure under repeated setup. Batch grant consumed. No new batch/publication/merge/Linear write from this handoff.


### RCA refinement after Runtime06 — 07/11/2026

Hoàng yêu cầu tiếp tục ZER-52. Đã đọc các khóa WSL liên quan và đối chiếu counter có sẵn với tài liệu PSI và Linux v6.18 filemap. WSL cấu hình 6GB RAM, 4 CPU và 2GB swap. Trong interval lỗi, working-set refault file tăng 67, swap/direct reclaim/OOM deltas bằng 0. Linux có đường tính chờ working-set page I/O vào memory PSI. Đây là cơ chế có thể giải thích dữ liệu, nguồn gây stall thực tế vẫn chưa phân biệt được. Gói kế tiếp cần đồng bộ io PSI/diskstats với memory/vmstat và host disk series qua lệnh đọc tài nguyên hiện có. Chi tiết session-20261107/runtime06-rca-refinement.md. Sáu mẫu đã review tiếp tục được giữ.


### ZER-52 pressure diagnostic — 07/11/2026

Hoàng yêu cầu hoàn thành ZER-52. Codex tiếp tục RCA thay vì mở lại pilot thiếu số liệu. Writer HEAD7f806f13bc989934b7c880dcef5dfb6897c73695; tracked dirty trước gói chỉ note/NOW. Package mới tại docs/evidence/ZER-52/session-20261107/pressure-diagnostic/. Sampler common/phase1/phase0/analyze byte-identical LF source đã hoàn tất CLEAN; chỉ mở rộng fast grep với refault/reclaim/swap/OOM và MemAvailable trong lần đọc hiện có. Mười test parser offline PASS; hai lỗi review được sửa gom: giữ avg10 qua gap nhưng không tính rate, và ABORTED_BEFORE_START không có stream vẫn trả INCOMPLETE. Independent review đang hoàn tất. Native chưa chạy tại checkpoint này. Một cửa sổ đề nghị 1800s/hard2100s/64MiB, guard giữ nguyên; không workload/model/config/restart. Sáu ô Runtime06 vẫn n1 mỗi tổ hợp; chưa đủ AC. Không commit/push/merge/Linear write.


### Runtime07 offline preparation — 07/11/2026

Prepared during the read-only observation, no native work from this package. Runtime07 corrects the interrupted transport import label, retains io PSI and diskstats in the existing guard exec using source-tagged output, and passes only the original meminfo/memory/vmstat streams to inherited guard parsing. Review found and closed the risk of falling back to I/O PSI when memory PSI is missing. Known cancellation is INTERRUPTED; other command failures CHECK_FAILED, with import result UNKNOWN and cause retained. No guard/timeout/experimental protocol changes.

39 offline tests passed, independently retested; 265 pins match, including Runtime06 7 CLEAN/14 closed-reaped process trees/21 exact empty topic readbacks. Local package docs/evidence/ZER-52/runtime-prep-07 and evidence session-20261107/runtime07-independent-review.json. READY to present exact fresh one-batch grant only after observation result and clean teardown. No authorization.json/runtime-07, no claim storage source fixed.

### ZER-52 — Chốt RCA và điều kiện chạy Runtime07 — 07/11/2026

- Scope phiên: tiếp tục ZER-52 theo AC-01, writer HEAD `7f806f13bc989934b7c880dcef5dfb6897c73695`, dirty tracked trước cập nhật chỉ note và NOW. Rà evidence và analyzer offline, một snapshot RAM Windows chỉ đọc. File cập nhật: note này, NOW ở writer và root, báo cáo RCA hiện có.
- Sampler idle kết thúc sau 1.803,141 s, CLEAN. Cả ba guest loop tự thoát, typeperf đã dừng qua handle của lượt đo, hai lần posthoc không còn actor. Xác minh lại 33 hash, identity, 1.789 interval guest và 1.785 mẫu host từ raw. Dữ liệu idle không có event theo ngưỡng đã đăng ký.
- Sáu helper lịch sử trả thành công đúng identity và truy vấn. Review độc lập đã tính lại các delta lịch sử trước khi hết quota. Runtime06 trial07 bị guard memory PSI ngắt đúng lúc guest I/O stall. Hai khoảng scrape giao với lỗi có latency ghi sdd khoảng 183 và 23 ms, so với 0,44–0,62 ms ở các khoảng khác. Nguồn upstream vẫn UNKNOWN, không có counter Windows cùng thời điểm. Xem `docs/evidence/ZER-52/session-20261107/pressure-diagnostic/result.md`.
- Host hiện có 750, 736, 711 MiB khả dụng theo ba mẫu PDH, dưới gate 2.868 MiB. Runtime07 HOLD. Xác minh 265 source pins và 6 hash được review khớp, analyzer v4 tương thích với protocol và receipt hiện có. Không tạo authorization hay claim. Không mở workload, restart, sửa tài nguyên hoặc ghi Linear.
- AC-01 còn thiếu pilot lặp. Chạy một batch đã review khi máy đủ RAM ổn định và có quyền cho lượt đó. Cần hai block hoàn chỉnh, n=2 mỗi tổ hợp, xác minh raw và cleanup, báo biến thiên/overhead/lỗi đo và thời lượng/số lặp đề xuất rồi mới nghiệm thu. Sáu mẫu Runtime06 giữ riêng.

### ZER-52 — Tách thời gian làm offline khỏi cửa sổ chạy lab — 07/11/2026

Hoàng yêu cầu xem lại cách vận hành vì Windows lag khi chỉ mở Codex và Docker. Phạm vi phiên: chỉ đọc RAM Windows/WSL và container metadata, cập nhật runbook local ở root và note issue ở writer. Root HEAD `9567830020954bf3f30fd5a74240747be0c8ec1c`, writer HEAD `7f806f13bc989934b7c880dcef5dfb6897c73695`. Writer tracked dirty trước cập nhật gồm NOW và note issue.

Runtime07 chưa claim. Cụm ZERO DOOR vẫn chạy cả server, agent, load balancer và k3d-tools. Một mẫu Docker stats khi chưa chạy pilot ghi agent 2,018 GiB, server 1,452 GiB, load balancer 23,37 MiB và tools 4,73 MiB. Đây là số theo cgroup từ Docker, không cộng trực tiếp với cache hoặc suy thành lượng Windows sẽ thu hồi. Docker Desktop AutoStart đọc được là false, ba container chính có restart policy no.

Chốt cách làm: offline mặc định, chỉ bật lab theo cửa sổ có mục tiêu và dừng sau cleanup. Dùng profile sẵn có, chỉ thêm Grafana nếu cần dashboard. Ưu tiên lấy lại RAM bằng dừng cụm/thoát Docker giữa các phiên, giữ gate và protocol. Nếu cấu hình hiện tại tiếp tục cản trở công việc thường ngày, chạy phần đo trên host đủ RAM sau khi xác minh baseline.

Hoàng đã chọn dừng cụm và thoát Docker nếu an toàn. Profile `offline` hoàn tất, receipt `scratch/local-lab-profile/20261107T162140-23188.json`; ba container chính đọc lại `Running=false`, restart policy `no`. Lệnh thoát Docker Desktop bình thường trả thành công sau khi kiểm Docker/WSL. Distro docker-desktop báo Stopped. Windows Available trước 1.407 MiB, sau 7.070/7.068/7.065 MiB, tăng khoảng 5,5 GiB. Runtime07 HOLD, kiểm lại baseline và gate sau khi mở lab trong cửa sổ đã duyệt.

### Runtime07 — Cửa sổ đo từ trạng thái offline — 07/11/2026

Hoàng yêu cầu tiếp tục. Writer HEAD `7f806f13bc989934b7c880dcef5dfb6897c73695`. Scope offline gồm retest gói đã review, kiểm hash/receipt và chuẩn bị cửa sổ chạy, chỉ cập nhật note này. 39 test offline PASS (2,026 s), CLI PLAN_ONLY, 265 source pins và 6 hash review khớp. Static kube loopback và tất cả receipt cleanup trước đó đạt; lệnh Docker Desktop start có sẵn. Không ghi authorization trước khi được duyệt lượt.

Cửa sổ đề xuất: bật Docker Desktop và cụm hiện có bằng profile `lab`; xác nhận baseline/identity, gate 25 mẫu trong 120 giây đều ≥2.868 MiB và tại claim. Nếu gate đạt, chạy đúng một Runtime07 theo proposal đã khóa (12 ô, ≤7.200 giây, ≤8 model call, 120.000 token reserve, ước tính ≤0,06 USD). Nếu gate không đạt thì không claim. Khi lượt kết thúc hoặc không được nhận và không còn cleanup đang chờ, dừng cụm và thoát Docker nếu an toàn. Không chỉnh guard, pin hay protocol; không thử lại trong cùng lượt.

**Kết quả cửa sổ đã duyệt:** Hoàng chọn “Duyệt một lượt ngay”. Docker Desktop và các container hiện có được bật đúng identity. Profile lab FAILED lúc đọc cgroup chưa hiện (receipt `20261107T162807-16888.json`); một readback cho thấy cả hai node đã có đường `kubepods/memory.max` và limit bằng dung lượng VM 6.214.500.352 byte. Windows Available 1.938 MiB theo đúng API của guard (lúc Docker chưa bật: 9047 MiB). Dưới sàn 2.868 MiB nên dừng trước khi claim. 0 ô, 0 model call, không tạo authorization receipt của runner.

Profile offline và Docker Desktop stop thành công (receipt `20261107T163012-13004.json`), ba node chính stopped/restart=no, WSL docker-desktop Stopped. Windows Available sau đó 7640 MiB. So snapshot trước/sau vòng mở: PVC khớp, deployment khớp. Quyền một cửa sổ đã dùng; không chạy lại tự động.

### ZER-52 — Thu hẹp tải nền trên laptop hiện tại — 07/11/2026

Hoàng chốt chỉ dùng laptop hiện tại, thu hẹp phạm vi ZER-52. Writer HEAD `7f806f13bc989934b7c880dcef5dfb6897c73695`, tracked dirty chỉ note và NOW trước gói. Đọc source và evidence đã lưu, cập nhật note/NOW. Docker giữ offline.

- Runtime07 kế thừa preflight ZER-51 kiểm đúng hai node Ready, chín deployment Boutique một replica khả dụng, cart probe timeout 3 giây, ba PVC Bound và shared agent zero. Giữ nguyên phần này, Kafka, fixture, guard và protocol.
- Observer ghép worker receipt với log Kubernetes đọc trực tiếp từ fixture. Kiểm 1601 command receipt của sáu ca Runtime06, 48 lần đọc log fixture, không call endpoint logging/Prometheus được nhận diện. Elasticsearch + Fluent Bit là đường ship log nền, ứng viên tạm dừng theo cặp. Elasticsearch cấu hình request 512 MiB, limit 1 GiB. Fluent Bit request 64 MiB, limit 256 MiB mỗi pod. Đây là cấu hình, chưa đo được phần Windows thực sự thu hồi.
- Một thay đổi cần kiểm sau khi được duyệt: tạm dừng riêng cặp logging trên cùng cụm, giữ PVC và spec gốc để khôi phục, kiểm đúng baseline còn lại và đo Windows Available theo ngưỡng 2.868 MiB trong 120 giây trước khi xin claim pilot. Nếu thiếu RAM, khôi phục cặp logging và về offline. Nếu đạt, xác nhận profile này trước batch và giữ đồng nhất cả 12 ca, sáu mẫu cũ giữ riêng. Không thêm máy, container, profile chung hay vòng RCA.

**Kết quả phép thử giảm logging:** Hoàng “hãy làm đi”, cho phép một cửa sổ trên laptop hiện tại. Khởi động các container hiện có. Kiểm PVC đầu tiên báo drift giả vì so list với tuple; chuẩn hóa kiểu dữ liệu trước khi chạm spec, kiểm lại PASS trên cùng lần boot. Dùng JSON Patch có UID/spec test, Fluent Bit thêm node selector tạm, Elasticsearch replicas=0. Cả hai nhóm pod vắng mặt; Boutique/Kafka sẵn sàng, cap cgroup và identity đạt. Windows 1.850 MiB trước và 1.845 MiB sau, dưới sàn 2.868 MiB. Không claim batch hoặc gọi model.

Đã khôi phục nguyên spec hai workload, PVC/deployment khớp receipt cũ, profile OFFLINE, WSL Docker Stopped và Windows còn 7939 MiB. Receipt logging `session-20261107/runtime07-logging-pause.json`, receipt dừng `scratch/local-lab-profile/20261107T164442-11676.json`. Không suy mức tác động dài hạn từ một cặp mẫu. Quyền thử đã dùng, Runtime07 giữ nguyên.

### Runtime07 — Bàn giao Git Bash độc lập — 07/11/2026

Hoàng đồng ý chuẩn bị để thoát ứng dụng Codex trong lúc chạy. Writer HEAD `7f806f13bc989934b7c880dcef5dfb6897c73695`, dirty tracked trước gói gồm note/NOW. Chỉ thêm hai file launcher trong session evidence và cập nhật note/NOW. Gói Runtime07 giữ nguyên.

Chạy từ Git Bash do Hoàng mở riêng, sau khi thoát Codex. Entry `session-20261107/run-terminal07.sh --execute`, nhập RUN để duyệt một cửa sổ. Launcher bật đúng các container hiện có, so baseline, chờ workload sẵn sàng trước khi kiểm cgroup, rồi gọi runner đã khóa với gate 120 giây và trần cũ. Một receipt độc quyền, lưu `session-20261107/runtime07-terminal/result.json` và `supervisor.log`; raw runner vẫn ở `runtime-07`. Nếu chưa claim hoặc cleanup có chứng cứ CLEAN, launcher chuyển lab về offline và chỉ thoát Docker khi an toàn. NEEDS_REVIEW giữ hiện trạng để đối chiếu.

Offline `--check` đạt, 7 nhánh mock PASS (cancel, low RAM, incomplete clean/unknown, complete, clean shutdown, giữ workload khác). Native launcher chưa chạy, chưa biết mức RAM sau khi thoát giao diện. SHA-256 Bash `5cbe46929f39398515b31e45459621a4b6eed851b9b015a1a111e65c10f362e2`, Python `1376f58c8f8ac0943dac7a9e251b92318b0da0f404e53b8751dbeab964f90280`.

### Runtime07 terminal — Lỗi Kubernetes 503 lúc khởi động — 07/11/2026

Hoàng chạy launcher Git Bash và gõ RUN. Cửa sổ đầu kết thúc WINDOW_FAILED/OFFLINE. Kubernetes trả `ServiceUnavailable` ở GET nodes trong giai đoạn khởi động, trước gate RAM, claim hoặc model. Windows Available 10.858 MiB trước khi bật Docker và 9.105 MiB sau khi tắt. Biên bản gốc `session-20261107/runtime07-terminal/result.json`; receipt offline `scratch/local-lab-profile/20261107T170625-8144.json`.

Scope vá offline: root HEAD `9567830020954bf3f30fd5a74240747be0c8ec1c`, hai file profile và test đã untracked trước khi vá. Thêm đúng mã `(ServiceUnavailable):` vào lỗi khởi động tạm thời trong cửa sổ chờ hiện có. Thêm một regression; 12 test profile PASS gồm lỗi quyền vẫn fail ngay; launcher `--check` PASS. Runner/pin/guard không đổi. Launcher giữ biên bản lượt cũ và tạo receipt riêng `runtime07-terminal-r2` khi Hoàng gõ RUN mới. Native r2 chưa chạy.

### Runtime07 đang chạy và phương án giảm trần WSL — 07/11/2026

Hoàng thấy khó dùng Codex cùng lab và muốn giảm RAM vmmemWSL. Chỉ đọc receipt/raw của Runtime07 đang chạy và khóa cấu hình hiện có. Admission đạt: 25 mẫu, min 4.098 MiB, lúc claim 4.190 MiB. Khi kiểm có ba ca OBSERVED_PENDING_REVIEW/cleanup CLEAN. Không đổi WSL, cluster, guard hoặc nguồn trong lượt đo.

Từ snapshot Runtime07, requests nền server 704 MiB, agent 2.388 MiB; lúc có fixture agent 2.548 MiB. Allocatable hiện tại server ~1.831 MiB, agent ~2.855 MiB. Giảm trần từ 6 GiB xuống 5,5 GiB với kube-reserved giữ nguyên làm allocatable agent ước còn 2.343 MiB, thấp hơn cả requests nền. Mức xem xét sau lượt: 5,5 GiB cùng điều chỉnh phân bổ memory kube-reserved agent từ 3 GiB xuống 2,5 GiB, server giữ 4 GiB. Phép tính giữ phần agent ~2.855 MiB và server ~1.319 MiB. Chưa có live proof trên trần mới; RAM khả dụng Windows, guest PSI và rollout cần đo lại. Thay đổi phải đợi pilot kết thúc, cleanup và Docker/WSL dừng.

**Trình tự kiểm cấu hình 5,5 GiB sau Runtime07.** Chờ terminal có kết quả cuối và Docker/WSL Stopped. Xác minh không có distro hoặc workload khác đang chạy. Sao lưu nguyên byte `.wslconfig`, đổi đúng memory 6GB thành 5632MB, giữ CPU/swap. Bật Docker Desktop với các node còn dừng, đọc dung lượng có hiệu lực, sao lưu config agent bằng Docker cp rồi chỉ đổi kube-reserved memory 3Gi thành 2560Mi. Server giữ nguyên. Xác minh identity, khởi động lại đúng cụm hiện có, kiểm workload Ready, allocatable, PVC và RAM host/guest trong một cửa sổ ngắn với Codex mở. Không chạy model hoặc pilot để thử cấu hình. Nếu không đạt, dừng cụm, trả nguyên config agent khi container đã dừng, thoát Docker và trả nguyên .wslconfig khi WSL đã dừng.

### Runtime07 hoàn tất và review dữ liệu độc lập — 07/11/2026

Runtime07 hoàn tất 12/12, hai block, n=2 mỗi tổ hợp, batch 4.637,015 giây. Cả 12 CLEAN, 24 owned process trees closed/reaped và 36 topic readback rỗng. Terminal r2 OFFLINE. 265 source snapshot hashes khớp, seal 4.549 file. Independent raw review PASS ở mức pilot mô tả, giữ hai B2/C0 ABSTAIN sai first action và xác minh B1/B2 SQLi containment 4/4. Sáu model call, 3.915 input / 431 output token, chi phí ước tính 0,000607 USD. Không gộp các lượt trước.

Báo cáo `docs/evidence/ZER-52/session-20261107/runtime07-result.md` gồm biến thiên, overhead và lỗi đo. Đề xuất thăm dò n=5 mỗi tổ hợp formal, ngoại suy 30 ca khoảng 186–190 phút chưa gồm overhead phiên, ZER-53 phải khóa trần riêng. AC-01 đủ bằng chứng kỹ thuật, Hoàng còn nghiệm thu và chốt vị trí evidence. Linear live vẫn In Progress, không publication. Phép kiểm WSL 5,5 GiB tách riêng sau pilot, không thay baseline của bộ dữ liệu.

### Kiểm cấu hình 5,5 GiB sau pilot — 07/11/2026

Sau khi Runtime07 hoàn tất và terminal OFFLINE, áp dụng cấu hình đã thống nhất: `.wslconfig` memory 5632MB, giữ CPU 4 và swap 2GB; kube-reserved RAM node agent 2560Mi, server giữ 4Gi. Sao lưu nguyên byte cấu hình WSL và cấu hình K3s agent trong `session-20261107/wsl55-validation/`. Chỉ áp dụng trên laptop hiện tại, không thay protocol hoặc k3d-config.yaml của repo.

Một lượt kiểm idle với Codex mở: Docker báo VM hữu hiệu 5.422,61 MiB; agent allocatable 2.863 MiB, server 1.327 MiB. 21 deployment và 3 PVC khớp, Boutique/Kafka/monitoring sẵn sàng. Windows 25 mẫu trong 120 giây, 2.961–4.463 MiB, đạt ngưỡng 2.868 MiB với dư thấp nhất 93 MiB. Guest cuối kiểm 2.127 MiB, PSI avg10 2,17. Dừng cụm và Docker, shutdown OFFLINE. Giữ cấu hình 5,5 GiB cho vận hành. Kiểm này không chạy pilot/model và chưa xác nhận độ ổn định dưới tải. Runtime07 vẫn dùng baseline 6 GiB.

### Nghiệm thu và bàn giao ZER-52 — 07/11/2026

Hoàng đồng ý hoàn thành phần còn lại sau khi xem kết quả. Phạm vi phiên là báo cáo Runtime07, ghi chú bàn giao, checkpoint NOW và issue ZER-52. Writer HEAD `7f806f13bc989934b7c880dcef5dfb6897c73695`, hai file tracked đang sửa là note này và NOW. Root HEAD `9567830020954bf3f30fd5a74240747be0c8ec1c`; giữ phần dirty khác. Lab, Docker và model giữ offline trong phiên.

Kiểm lại đủ 4.549 hash raw, SHA-256 của biên bản terminal và analyzer. Bản chia sẻ có 12 dòng số liệu, phương pháp, giới hạn và SHA-256 seal. Log gốc giữ tại máy Hoàng. Đọc lại Linear thấy ZER-52 Done lúc 19:10:24 UTC+7, AC-01 đã đánh dấu đạt và tài liệu gắn đúng issue. Lượt này nghiệm thu báo cáo pilot nên merge mã sản phẩm không áp dụng. [Báo cáo Linear](https://linear.app/zero-door/document/zer-52-bang-chung-nghiem-thu-runtime07-070481791812)

Mapping sang ZER-24 AC-01 và ZER-53 nằm trong báo cáo. Năm ca mỗi tổ hợp là mức đề xuất thăm dò, 186–190 phút chưa gồm BM và overhead phiên formal. ZER-53 khóa số lặp, ngân sách và điều kiện chạy riêng. Hai B2/C0 ABSTAIN vẫn tính sai first action.

### Công bố báo cáo Runtime07 — 07/11/2026

Đã công bố hai file tài liệu ZER-52 qua [PR #41](https://github.com/EurusDevSec/Zero-Door/pull/41), merge vào main lúc 19:39:35 UTC+7 tại `22f668a0a3d7aec36fd5a878ef596f06de10dd89`. [CI PR](https://github.com/EurusDevSec/Zero-Door/actions/runs/42372835252) đạt 18/18 job áp dụng. Đã đọc lại cả hai blob trên main và đối chiếu khớp commit đã duyệt. [Báo cáo Runtime07 trên GitHub](https://github.com/EurusDevSec/Zero-Door/blob/22f668a0a3d7aec36fd5a878ef596f06de10dd89/docs/evidence/ZER-52/README.md). Log gốc vẫn lưu cục bộ.

Phạm vi Git là báo cáo đã lọc và liên kết từ ghi chú R5. Nhánh publication tách từ main `7f806f13bc989934b7c880dcef5dfb6897c73695`, commit `eeaee8631e367a54082f4c4b098623c5613c7f23`. Hoàng duyệt công bố công khai trước push. Đây là publication tài liệu pilot.

### ZER-53 — Protocol SQLi sẵn sàng review — 07/11/2026

[Protocol v1](../../../evidence/ZER-53/protocol.md), SHA-256 `84c785915d32dfa5303e86c79ca4214c2115d9502ed13a01dd4fcee5339d07a3`. Outcome là khóa ZER-53 AC-01 và phần ZER-24 AC-02. Base main `22f668a0a3d7aec36fd5a878ef596f06de10dd89`, writer `codex/zer-53-protocol` sạch trước gói. Phạm vi ghi là protocol, note này, NOW writer và con trỏ NOW ở workspace chính. Rà file cục bộ và issue live. Gói offline giữ baseline ZER-52 và không có quyền chạy formal.

Đề nghị 5 block, 40 trial B0/B1/B2/BM × C5/C0, 20 call tối đa, ngân sách 0,15 USD ước tính. Thời lượng 186–190 phút của ZER-52 chỉ cho 30 ca cùng profile pilot. Đo bổ sung cần timeline H/O/S, clock, BM thực và kiểm tải trên 5,5 GiB. C5 một request cho containment, không dùng 403 để kết luận MTTR hoặc uptime P108. Thiết kế giữ ZER-32 D-01…D-05, M1 trên C5 và quyết định ZER-22 bỏ RQ2/B3.

Kiểm offline: 200 lịch giả, đủ 40 trial và 5 lượt mỗi ô, tối đa 132 lần xáo lại trên 1.000 lần cho phép. Hai lịch sai bị từ chối. Đối chiếu số học 4.560 HTTP, 80 TCP, 20 call, 300.000 token, 1.800 s reserve và 516–532 phút trước startup/offline theo kịch bản dự toán. Phản ví dụ cận thiếu dữ liệu giữ chênh lệch M1 trong [0; 0,4]. Các phép kiểm dùng dữ liệu giả và xác nhận thiết kế, không xác nhận runtime.

Bước tiếp: review độc lập toàn protocol, sau đó Hoàng duyệt trần thời gian/traffic/model, BM và phạm vi KPI. Manifest formal, proof sẵn sàng ở 5,5 GiB và quyền chạy riêng phải có trước ZER-58.

### ZER-53 — Tự rà và cập nhật protocol v2 — 07/11/2026

[Protocol v2](../../../evidence/ZER-53/protocol.md), SHA-256 `78e3fab5f5f1442bde10a5f69b9cf6e5d0950959bb8bdf54ae867e0b62d83c51`. Base `22f668a0a3d7aec36fd5a878ef596f06de10dd89`, branch `codex/zer-53-protocol`. Linear ZER-53 AC-01 và ZER-24 AC-02 được đối chiếu trong đúng workspace. Phạm vi ghi gồm protocol, note này và hai con trỏ NOW hiện có. Kiểm Git xác nhận hai tài liệu tracked đã sửa và một protocol mới từ lượt v1. Chỉ xử lý tài liệu offline.

| Kiểm theo AC | Kết quả tự rà v2 |
| --- | --- |
| RQ và đối chứng | RQ1/RQ3 chỉ SQLi+C0. B0/B1/B2/BM và fixture HPA OFF. Giữ B3/RQ2 ngoài phạm vi. Detector B1/B2/BM cùng rule/ngưỡng và evidence trước lớp quyết định. |
| Ground truth, biến thể và BM | Giữ pin fixture/template đã nghiệm thu. Giấu lịch/onset xuyên cohort. Một ô rò hoặc thiếu audit loại cả block khỏi so sánh chính, giữ dữ liệu và báo nhạy cảm. Tách quyết định B2 ban đầu và fallback. |
| Số lặp/thứ tự/ngân sách | Giữ 40 ca từ pilot. Kiểm lại 200 lịch giả, đủ mọi ô, đúng jitter ghép và có thể tái tạo, tối đa 155 lần xáo một block. Giữ 2 giờ/phiên và các trần v1. Kịch bản 516–532 phút trước bật/tắt, chưa có bằng chứng dưới tải ở 5,5 GiB. |
| Phép đo và dữ liệu thiếu | Khóa T_req/T_eff/T_stop, ε và cửa sổ C0. Tách thống kê ghép cặp với tỷ lệ biên. Ví dụ giả gồm block rò và block thiếu một vế chỉ còn hai cặp hợp lệ, chênh lệch 0. KPI mean theo D-01, tỷ lệ báo riêng. Một request C5 cho phép đo containment khi đủ hậu điều kiện, không tự xác minh MTTR dưới tải hoặc P108. |

Việc tiếp theo là một lượt review độc lập chỉ đọc trên đúng hash v2. Reviewer đối chiếu đủ ZER-53 AC-01/ZER-24 AC-02, nhất là cách nối T_eff/T_det/T_stop, M1 trước guard, niêm phong lịch BM và giới hạn trên một laptop. Trả finding có vị trí và đề nghị sửa, hoặc kết luận có thể khóa protocol với các điều kiện HOLD được ghi rõ. Tự rà của tác giả không thay review độc lập. Hoàng duyệt bản đã review trước khi khóa. Build/CI/merge N/A cho lượt tài liệu cục bộ. Chưa chạy lab/model hoặc cập nhật Linear.

### ZER-24 — Tái tính pilot và bàn giao review — 08/11/2026

Gói này đối chiếu AC-01, AC-02, AC-04 trên [ZER-24](https://linear.app/zero-door/issue/ZER-24/pilot-va-khoa-protocol-sqli). Scope ngoại tuyến gồm báo cáo nghiệm thu và ghi chú này. Git HEAD lúc nhận `9567830020954bf3f30fd5a74240747be0c8ec1c`, branch `zer-42-bounded-sqli`, 56 dòng trạng thái có sẵn, gồm NOW đã dirty. Hai đường dẫn trong phạm vi sạch hoặc chưa tồn tại lúc bắt đầu. Dữ liệu gốc và protocol đã khóa được mở chỉ đọc.

[Báo cáo đối chiếu ZER-24](../../../evidence/ZER-24/README.md), SHA-256 `690b1786547bff02527263cad4216caa684e74cfaa2243d272d3bf14db0907e6`. Tái tính đủ 12 ca từ receipt Runtime07, kiểm 4.549 hash và 265 pin. Bảng ghi sai quyết định B2/C0, toàn bộ lượt dừng và KPI nguồn thiếu dữ liệu. Đính chính SD trọn vòng nhỏ nhất là 0,30 s. Dự toán theo sáu ô và lịch 5 block đã khóa giữ được căn cứ. AC-03 là yêu cầu nguồn chuyển bổ sung. FORMAL_HOLD theo §5 ZER-53.

**Bàn giao Claude review độc lập.** Đọc báo cáo đúng SHA-256 ở trên, AC sống của ZER-24 và dữ liệu gốc tại `R:/_Projects/Eurus_Workspace/zero_door/scratch/zer52-checkout/docs/evidence/ZER-52/`. Protocol khóa tại `R:/_Projects/Eurus_Workspace/zero_door/scratch/zer53-checkout/docs/evidence/ZER-53/protocol.md`. Dùng tệp cục bộ chỉ đọc. Đối chiếu ba AC và tái tính độc lập số liệu 12 ca, mẫu số C0/SQLi, các KPI theo D-01…D-05, lượt dừng và dự toán. Xác nhận phạm vi ảnh hưởng của đính chính 0,30 s ở §3. Kiểm phân biệt containment trên fixture với M12 formal, và đề nghị cách ghi phần thiếu dữ liệu trước nghiệm thu. Trả hash đã review, verdict theo từng AC, finding theo mức độ kèm file/dòng/receipt, và điều kiện còn thiếu để Hoàng chấp nhận. Codex sẽ xử lý finding và kiểm lại delta. Bước review dùng evidence sẵn có và không phát sinh lượt lab.

**Checkpoint tiếp theo.** Chờ Claude trả review trên đúng hash, xử lý finding rồi đưa Hoàng nghiệm thu. Bước này mới hoàn tất gói tài liệu cục bộ. Linear và publication xử lý theo quyền ở bước nghiệm thu.


### ZER-24 — Xử lý review độc lập — 08/11/2026

Claude review đúng báo cáo SHA-256 `690b1786547bff02527263cad4216caa684e74cfaa2243d272d3bf14db0907e6`. Biên bản review có SHA-256 `4f05c3623e4d2319771724ab5505dc9c67f5111194c679cd4504aebb40c8bc81`. Claude tái tính khớp 12 ca, 4.549 hash raw và 265 pin, không có P1. AC-01 đạt ở mức pilot mô tả. AC-02 đạt có điều kiện lưu bền bản khóa. AC-04 có ba P2 về diễn giải và trình bày.

Đọc lại AC hiện hành của [ZER-24](https://linear.app/zero-door/issue/ZER-24/pilot-va-khoa-protocol-sqli) ngày 08/11/2026. AC-01/02/04 giữ phạm vi SQLi-only, AC-03 nguồn chuyển bổ sung. Scope của delta ngoại tuyến gồm báo cáo ZER-24, bản sao nguyên byte protocol và ghi chú này. HEAD `9567830020954bf3f30fd5a74240747be0c8ec1c`. Báo cáo và ghi chú đã có thay đổi cục bộ của gói trước, tệp protocol chưa có ở đường dẫn đích khi bắt đầu.

- **P2-01.** Đã đối chiếu sáu ca C0 và hai Gaia receipt. Báo cáo giữ 0/2 và ghi cảnh báo do harness tạo với value=0, threshold=0, cùng giới hạn ngoại suy.
- **P2-02.** Đã dùng nhãn theo nguyên nhân, bổ sung B1 trên cùng định nghĩa D-01. MTTR pilot/formal được ghi theo giới hạn thiết kế C5 một request và thiếu phép đo outage/phục hồi. P108 chưa đo, P179 và War Game ngoài đợt này.
- **P2-04.** Đã sửa hàng phân cách bảng 12 ca và đối chiếu hai bảng số với bản Claude đã review. Bổ sung dẫn chiếu review Runtime07, biên bản đối soát CLEAN riêng của Runtime02 và hai nhãn dừng của Runtime06. SHA-256 báo cáo mới `0633c8cc9b1cfb97c8798d37d5faf96f52f5b7c7b92ae75d1bb95f3b2a5a7dea`. [Báo cáo ZER-24](../../../evidence/ZER-24/README.md)

#### Biên bản khóa ZER-53 và nơi lưu — P2-03

Hoàng duyệt protocol v3 ngày 08/11/2026 sau khi Claude kiểm đúng SHA-256 `c9a6950de02a0d7e33417194da82afef317ee69a3e429e06653cc844b81ecfd8`. Base của bản khóa `22f668a0a3d7aec36fd5a878ef596f06de10dd89`. Đã đặt [bản đúng byte](../../../evidence/ZER-53/protocol.md) tại đường dẫn tài liệu chính thức và đối chiếu với bản lưu trong checkout ZER-53. Biên bản này ghi trạng thái khóa cho đúng revision đó. Tệp chứa hai dòng trạng thái lúc soạn để giữ byte đã duyệt. Tệp đang ở cây làm việc, bước lưu bền còn cần quyền ghi vào Git cùng biên bản này. Base công bố phải chứa báo cáo ZER-52 để liên kết pilot trong protocol trỏ đúng tài liệu. [Biên bản duyệt ZER-53 trên Linear](https://linear.app/zero-door/issue/ZER-53/khoa-protocol-truoc-thuc-nghiem-chinh-thuc)

**Đính chính §3.** SD trọn vòng nhỏ nhất là 0,298399 s ở B1/C0. Khoảng đúng là 0,30–15,08 s. Dự toán lấy min/mean/max từng ô, số lặp lấy theo mục tiêu thăm dò. Claude xác nhận sai lệch chỉ ở phần mô tả.

**Điểm kiểm readiness formal.** Hai ca pilot B2/SQLi có DECISION `ANALYSIS/NO_ACTION` của Gaia trước `PROPOSAL/BLOCK_IP` của Hephaestus. Kiểm scorer chọn quyết định điều phối đúng vai và giai đoạn theo §4, bao gồm ABSTAIN nếu Gaia kết thúc luồng. Chọn bản ghi DECISION sớm nhất theo thời gian có thể chấm sai cả hai ca. Thực hiện phép kiểm ở gói readiness, trong khi formal giữ HOLD.

**Checkpoint tiếp theo.** Claude chỉ cần kiểm hash và delta của báo cáo này. Hoàng duyệt nghiệm thu và quyền ghi Git cho ba tệp thuộc gói trước khi chốt AC trên Linear.

**Nghiệm thu trước công bố — 08/11/2026.** Claude kiểm delta và xác nhận báo cáo đúng SHA-256 `0633c8cc9b1cfb97c8798d37d5faf96f52f5b7c7b92ae75d1bb95f3b2a5a7dea` đủ căn cứ nghiệm thu AC-01, AC-02 và AC-04 sau khi lưu bền protocol. Hoàng duyệt nghiệm thu và công bố ba tệp. Chốt Linear sau khi đọc lại bản merge. Formal vẫn HOLD theo §5.

### ZER-53 — Protocol v3 chờ Claude kiểm delta — 08/11/2026

[Protocol v3](../../../evidence/ZER-53/protocol.md), SHA-256 `842f4c5ac86c0f081301f5e4f26085ad9c1354bf6bf327198b65705fd769c2ad`. Review độc lập v2 nhận qua nội dung Hoàng chuyển, khớp protocol v2 `78e3fab5f5f1442bde10a5f69b9cf6e5d0950959bb8bdf54ae867e0b62d83c51`. Base `22f668a0a3d7aec36fd5a878ef596f06de10dd89`, branch `codex/zer-53-protocol`, writer duy nhất. Scope offline gồm protocol, note và hai con trỏ NOW. ZER-53 AC-01 và ZER-24 AC-02 vẫn chờ khóa.

| Finding | Delta v3 và kết quả kiểm offline |
| --- | --- |
| P1-01 — cohort phục hồi | C5 một request là NOT_EVALUABLE_BY_DESIGN cho MTTR/TotalRecovery/M7/M8. MTTD, reaction và M12 vẫn chấm theo bằng chứng và mẫu số riêng. Ba ví dụ về probe đủ, thiếu hoặc quan sát lỗi giữ đúng dữ kiện mà không tạo verdict MTTR. |
| P1-02 — chấm M1 | M1 trước guard đòi enum và tham số đúng. M1-enum và M1c là phụ. Sáu ví dụ phân biệt tham số sai, resolver trả lỗi, mất bản ghi, ABSTAIN có fallback và NO_TRIGGER. |
| P1-03 — BM và audit | Gắn cờ ở vị trí BM thứ hai của từng block và giữ BM để báo mô tả. Năm ví dụ kiểm audit ở phạm vi ô. Rò BM hoặc thiếu audit giới hạn ở C0 vẫn giữ cặp B1/C5–B2/C5, rò hay thiếu audit ở một vế của chính cặp làm cặp đó không hợp lệ. |
| P2 — tham số, B0, thời lượng và C0 | Bảng đối chiếu F-01/F-05 với ZER-32, cap_det 150 s và bound sync tổng ≤0,5 s. B0 có kết quả probe đối chứng. Trần mỗi ca 1.200 s, reserve 1.800 s, một block/phiên là dự toán. M5 báo episode cùng exposure ngắn 27,5 phút/nhóm. |
| P3 — tái tạo và readiness | Kiểm 200 lịch giả với seed hex = SHA-256 UTF-8 của `zer53-v3-offline:i`, i=0…199. Tất cả đủ ô, đúng biên block/jitter và tái tạo, tối đa 99 lần xáo trong một block. Mục 5 giữ kiểm variant, evaluator/ca trực BM, clock, scorer và sức chịu tải 5,5 GiB ở bước formal readiness. Ngưỡng tài nguyên lấy từ guard Runtime07 và runner kế thừa. |

40 ca, 405 s pha đo/ca, 2 giờ/phiên, 4.560 HTTP, 80 TCP, 20 call, 300.000 token dự trữ. Kiểm số học và phản ví dụ offline chỉ kiểm thiết kế. Chưa chạy lab, model, chứng minh chịu tải 5,5 GiB hoặc ghi Linear.

**Gói review Claude.** Đọc bản v3 đúng hash và kiểm lại delta ở mục 2, 4, 5 so với finding v2. Ưu tiên ba P1, quy tắc cap và clock, cùng chỗ nào đang để HOLD cho readiness. Phân biệt READY_TO_LOCK với FORMAL_HOLD. Chỉ đọc và trả finding còn chặn hoặc kết luận READY_TO_LOCK. Sau review, Hoàng duyệt bản cuối để khóa.

### ZER-53 — Claude đã kiểm delta v3, ba câu đã sửa — 08/11/2026

Claude review độc lập trên SHA-256 `842f4c5ac86c0f081301f5e4f26085ad9c1354bf6bf327198b65705fd769c2ad`, kết luận có thể khóa sau ba câu. Claude tái tạo 200 lịch giả và xác nhận tối đa 99 lần thử khi Fisher–Yates duyệt giảm. [Protocol sau sửa](../../../evidence/ZER-53/protocol.md) SHA-256 `c9a6950de02a0d7e33417194da82afef317ee69a3e429e06653cc844b81ecfd8`.

Đã xác minh diff đúng ba câu ở dòng 39, 46 và 86: Fisher–Yates duyệt i=7 xuống 1 và chọn j đều từ 0 đến i, phiên tiếp nối giữ chuỗi niêm phong từ trial chưa khởi chạy đầu tiên qua biên block, và đóng băng revision/cấu hình resolver trước guard. Đảo ba thay đổi cho lại nguyên văn bản Claude đã review.

Base `22f668a0a3d7aec36fd5a878ef596f06de10dd89`, branch `codex/zer-53-protocol`. Chỉ sửa ba câu protocol, note này và con trỏ NOW. Claude yêu cầu kiểm diff/hash cho ba câu và không cần review lại toàn bộ. Chờ Hoàng duyệt khóa trên hash mới. FORMAL_HOLD vẫn áp dụng. Một vòng B2/C5 chỉ xác minh tải trong một trial, còn guard theo phiên bảo vệ khi chạy nhiều trial. Không chạy lab, model, commit hoặc ghi Linear.

### ZER-53 — Đã khóa protocol v3 — 08/11/2026

Hoàng duyệt khóa trong chat ngày 08/11/2026 (UTC+7). [Protocol v3](../../../evidence/ZER-53/protocol.md) khóa ở SHA-256 `c9a6950de02a0d7e33417194da82afef317ee69a3e429e06653cc844b81ecfd8`. Base `22f668a0a3d7aec36fd5a878ef596f06de10dd89`, branch `codex/zer-53-protocol`. Giữ nguyên byte tài liệu đã review. Biên bản này xác lập trạng thái khóa cho revision đó, còn hai dòng trạng thái trong file ghi bối cảnh soạn thảo.

**Nghiệm thu ZER-53 AC-01.** Claude review độc lập đúng hash cuối, xác nhận cả ba thay đổi đạt và tái tạo 200/200 lịch giả với tối đa 99 lần xáo. Codex đối chiếu lại hash, diff ba câu và phạm vi Git. Protocol khóa RQ1/RQ3, ground truth/action set, lịch ghép 40 ca B0/B1/B2/BM × C5/C0, HPA OFF, biến thể, chống lộ lịch và cách chấm KPI. Phần này là bằng chứng cho AC-02 của ZER-24. Build/CI/merge N/A cho nghiệm thu tài liệu cục bộ.

**FORMAL_HOLD.** Trước formal, cần kiểm detector trên năm variant đã pin, clock, người trực BM và evaluator tách vai, scorer/probe, một vòng tải B2/C5 ở WSL 5,5 GiB và cleanup. Bước này ghi nhận nghiệm thu protocol. [ZER-53 trên Linear](https://linear.app/zero-door/issue/ZER-53/khoa-protocol-truoc-thuc-nghiem-chinh-thuc).
