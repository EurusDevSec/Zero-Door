# Tài nguyên lab local (Windows 16GB)

Lab dùng chung một VM WSL: 6GB RAM, 4 vCPU, swap 2GB (Hoàng chốt 26/10). Hai node k3d không phải hai máy độc lập.

**Laptop hiện tại, 07/11/2026.** Trần WSL đang đặt 5632MB (5,5 GiB), 4 vCPU, swap 2GB. Agent hiện có dùng reservation RAM 2560Mi, server giữ 4Gi. Cấu hình cục bộ này đã qua kiểm idle 120 giây với Codex mở, Windows thấp nhất 2.961 MiB khả dụng. Các giá trị 6 GiB và reservation 4Gi/3Gi ở dưới là baseline trước thay đổi và thông số của cấu hình repo. Runtime07 đo ở baseline 6 GiB. Bản sao để khôi phục và kết quả kiểm nằm tại `scratch/zer52-checkout/docs/evidence/ZER-52/session-20261107/wsl55-validation/`.

## Dùng hằng ngày

### Chế độ mặc định trên laptop

- **Offline mặc định.** Sửa mã, review, unit test và phân tích dữ liệu đã lưu khi cụm dừng. Nếu không có công việc Docker khác, thoát Docker Desktop sau khi dừng cụm để tránh giữ RAM WSL giữa các phiên. Khi đang dùng Docker cho dự án khác, chỉ dừng cụm ZERO DOOR.
- **Chỉ mở lab theo cửa sổ kiểm chứng.** Dùng `lab` cho kiểm tích hợp; dùng `measurement` khi thật sự cần dashboard Grafana. Chuẩn bị source, test, lịch và giới hạn trước khi bật. Cuối cửa sổ, xác minh cleanup theo issue rồi quay lại `offline`, kể cả khi lượt dừng vì guard.
- **Đo phần còn khả dụng trên Windows.** Docker Desktop hoặc số RAM Linux khả dụng không thay cho số `Available` của Windows. So sánh khi cụm bật, khi đã dừng cụm và sau khi thoát Docker nếu có thể. Tránh hạ trần WSL hoặc đổi thành phần đang được đo dựa trên một ảnh Task Manager.
- **ZER-52.** Runtime07 phải qua gate RAM của gói trước khi claim. Nếu profile cần thiết vẫn không đủ chỗ cho pilot và công việc thường ngày, chuyển lượt đo sang máy đủ tài nguyên và kiểm lại baseline, thay vì giữ cụm nóng chờ hoặc hạ ngưỡng.


Chạy từ Git Bash tại root repo:

```bash
# Sửa mã, chạy unit test: không cần giữ Kubernetes chạy
bash infrastructure/scripts/local-lab-profile.sh offline

# Cần Boutique, Kafka, Prometheus và Elasticsearch để kiểm tích hợp
bash infrastructure/scripts/local-lab-profile.sh lab

# Cần thêm Grafana để xem dashboard
bash infrastructure/scripts/local-lab-profile.sh measurement

# Xem trạng thái, image, replica, PVC và tài nguyên
bash infrastructure/scripts/local-lab-profile.sh status
```

- `offline` dừng đúng ba container k3d hiện có, không xóa cluster, volume, image hay PVC. Docker Desktop vẫn dùng được cho S-cool. Unit test không cần cụm này.
- `lab` giữ 9 dịch vụ Boutique × 1 replica, không HPA, Grafana tắt. Prometheus/Elasticsearch/Kafka/Fluent Bit vẫn chạy. Cả bốn shared agent (Gaia, Hephaestus, Nemesis, chaos-worker) đều tắt để không chạy tự động ngoài lượt được điều phối.
- `measurement` bật thêm Grafana, **chỉ là profile nền**. Không tự chạy actor, chaos, probe hoặc thu dataset. Các lượt R1/R2 vẫn theo runbook, quyền và cấu hình riêng; không đổi profile giữa trial.
- Script từ chối khi còn HPA hoặc namespace ngoài baseline; kết thúc/cleanup lượt đang chạy trước. Không tự xóa chúng để vượt kiểm tra.
- Script kiểm Docker context `desktop-linux`, tên/nhãn container và PVC trước–sau. Không đổi kubeconfig/current-context. Không tạo cluster nếu thiếu.
- Đặt restart policy của đúng ba container thành `no`: mở Docker Desktop sẽ không tự khởi động lại toàn bộ ZERO DOOR. Khi cần dùng, chạy `lab` hoặc `measurement`.
- Receipt ở `scratch/local-lab-profile/`. Nếu một bước lỗi, đọc receipt/status; không xóa lock nếu còn tiến trình giữ nó.

**Build image trước khi bật lab.** Không build nhiều image và chạy full stack cùng lúc trên VM 4 vCPU. Không dùng các script setup/install chỉ để mở lab hằng ngày: chúng build/apply lại manifest và có thể bật lại shared agent hoặc Grafana.

## Ngân sách node

Kubelet reservation cho profile laptop được lưu trong `infrastructure/k3d-config.yaml`:

| Node | Reservation | Allocatable quan sát (26/10) |
| --- | --- | --- |
| server | 3000m CPU, 4Gi RAM | 1 CPU, 1874532Ki (~1.79GiB) |
| agent | 1500m CPU, 3Gi RAM | 2.5 CPU, 2923108Ki (~2.79GiB) |

Tổng allocatable ~3.5 CPU / 4.58GiB, chừa phần VM cho runtime/control plane. Reservation lớn ở mỗi node **bao gồm phần dành cho node còn lại trong cùng VM**, không phải RSS đo được của daemon. Đây là workaround lập lịch cho topology k3d dùng chung kernel. Nó không tăng RAM vật lý, không phải giới hạn CPU Docker và không đảm bảo mọi pod cùng dùng tới limits sẽ vừa máy.

Quan trọng: cấu hình này đi kèm `enforce-node-allocatable=none` ở cả hai node. Nếu giữ mặc định `pods`, kubelet còn đặt hard cap lên cgroup cha `kubepods`, có thể ép cache của cả nhóm dù VM vẫn còn RAM. Profile kiểm thực tế `kubepods/memory.max` phải là `max` hoặc ít nhất bằng capacity VM (K3s hiện đặt bằng capacity), thay vì phần allocatable đã chia nhỏ. Giới hạn từng container/pod và trần WSL 6GB vẫn giữ; không có việc tắt mọi giới hạn bộ nhớ. Chỉ áp dụng cách chia này cho lab k3d dùng chung VM, không sao chép sang cluster production.

Cluster hiện tại nhận cùng reservation qua `/etc/rancher/k3s/config.yaml` trong từng container, đã restart tuần tự và kiểm Ready. File này tồn tại qua stop/start container; lần dựng mới dùng extraArgs trong cấu hình repo. Đổi số node/RAM/vCPU cần tính lại ngân sách, không sao chép con số này sang máy khác.

Không giảm memory requests chỉ để vượt scheduler. Khi run cần thêm actor/pod, kiểm tổng requests theo node, quota và actual usage trước; Pending do hết ngân sách phải được xử lý công khai.

## Image và baseline

Ngày 26/10 phát hiện shared Hephaestus chạy image legacy dù source đã khóa đường legacy. Đã thay bằng image RT2 có toàn bộ source Python khớp commit `7db9d9f9bc265b07a4cb361923ee535f707adeda`, tag `zero-door/hephaestus:baseline-7db9d9f9bc26-2205e294287d`, pull policy Never; shared deployment mặc định đang tắt. Không dùng `:latest` làm bằng chứng mã đang chạy. Không tự bật lại các shared agent còn chưa kiểm source parity; các runtime R1/R2 triển khai actor riêng theo gói được review.

Nếu chạy lại setup/Helm/apply, các override profile có thể bị ghi đè. Chạy profile phù hợp sau setup khi không có trial; kiểm lại image trước khi bật actor. Script profile không sửa source, RBAC, Secret, policy, requests/limits hoặc dữ liệu.

## Kiểm chứng và giới hạn

Báo cáo sửa và số đo: [local-resource-repair](../evidence/local-resource-repair/README.md). Số đo này là kiểm vận hành, không thay nghiệm thu milestone hoặc kết quả MTTD/MTTR. Không trộn dataset trước/sau thay baseline.

Nếu sau warm-up vẫn tăng RAM liên tục, CPU stall cao hoặc pod restart mới, giữ status/receipt/log trước khi restart. Không suy CPU burst lúc startup thành memory leak. WSL cache có thể còn sau khi dừng container; không chạy drop_caches định kỳ hoặc wsl --shutdown để che workload. Trần WSL được đổi riêng từ 7GB xuống 6GB sau khi Hoàng cấp quyền; CPU/swap giữ nguyên. Backup gốc: `C:/Users/ACER/.wslconfig.zero-door-backup-20261026T174905`. Muốn khôi phục 7GB phải khôi phục đồng thời ngân sách node tương ứng và restart có kiểm soát; không chỉ chép một nửa cấu hình.

Lượt sửa 26/10 đã restart Docker Desktop một lần **sau khi** kiểm không có container dự án khác và không có distro WSL khác đang chạy. Đây là bước trả cache của lượt sửa, không phải thao tác script tự lặp mỗi lần đổi profile. Không restart Docker Desktop khi S-cool hoặc công việc khác đang chạy. Máy 16GB vẫn có thể đạt RAM host cao khi bật full stack cùng nhiều ứng dụng AI; số đo offline không chứng minh mức RAM của full stack.

Tham khảo: [K3s configuration](https://docs.k3s.io/installation/configuration), [Kubernetes node allocatable](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/), [Docker WSL](https://docs.docker.com/desktop/features/wsl/).
