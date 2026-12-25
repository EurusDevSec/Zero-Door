# Code cũ, tháng 7/2026

Lưu để tra cứu, không chạy và không bảo trì. Không file nào ở đây còn được code, CI hay tài liệu vận hành hiện tại gọi tới. Đường dẫn bên trong thư mục giữ nguyên như ở gốc kho.

| File | Vì sao lưu trữ |
|---|---|
| `infrastructure/terraform/`, `infrastructure/scripts/deploy.sh`, `patch_manifests.py` | Đường deploy lên DigitalOcean. Không còn tài khoản. Script cài nginx trong khi Ingress hiện dùng Traefik. |
| `infrastructure/scripts/experiment_runner*.py` | Runner của đợt đo cũ. Dựa vào `/heal/history` và các API nay đã khóa. Số liệu của đợt đó không dùng cho nghiên cứu SQLi. |
| `infrastructure/manifests/target-app-raw.yaml` | Bản gốc của Online Boutique. Bản đang dùng là `infrastructure/manifests/target-app.yaml`. |
| `agent-orchestrator/src/` | Khung Java ban đầu, dự án đã chuyển sang Python. |
| `secured_ui.png` | Ảnh giao diện cũ, trước Cloudscape. |
| `docs/` | Ghi chú phiên, quy trình Scrumban, slide và danh mục tài liệu tham khảo của bản đầu, từ tháng 1 đến 6/2026. Trước đây nằm ở gốc `docs/`. |

Muốn chạy đúng như trước, lấy lại commit `c94119e`, là commit cuối còn các file này ở chỗ cũ.

**Nếu dựng lại đường cloud, sửa trước khi chạy:** `cloud-init.yaml` đặt GitHub PAT vào user-data và vào URL `git clone`, nên mã nằm lại trên máy ảo. `variables.tf` mặc định mở SSH cho mọi địa chỉ IP.
