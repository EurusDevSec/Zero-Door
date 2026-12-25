# Sổ tay `.agent` của ZERO DOOR

Lớp làm việc chung cho Hoàng, Claude và Codex. Luật bắt buộc ở [AGENTS.md](../AGENTS.md). Muốn bắt đầu ngay, xem
[QUICKSTART](QUICKSTART.md).

## Cấu trúc

```text
.agent/
  README.md                   file này: bản đồ
  QUICKSTART.md               vài câu lệnh Hoàng cần nhớ
  workflows/                  chỉ có trên máy, không lên GitHub
    active_context.md         đang ở đâu, chờ gì, bước kế tiếp (viết lại mỗi lần lưu)
    review-prompts/           yêu cầu review để Hoàng đưa astra
    history_archive.md        mốc đã qua, mỗi mốc một dòng
    archive/                  bản ghi phiên cũ
  memory/cold_memory.md       bài học kỹ thuật còn dùng lâu dài
  references/
    context-governance.md     thông tin nào nằm đâu, nạp gì, lưu và nén ra sao
    tools-and-mcp.md          Linear, GitNexus, shell, Docker
    workflow-sources.md       học gì từ repo nào, bỏ gì và vì sao
  skills/                     bảy việc lặp lại, mỗi việc một quy trình ngắn
  scripts/check-context.sh    kiểm cấu trúc, link và độ dài
  hooks/guard.cjs             chặn cứng vài lệnh nguy hiểm; nối ở .claude/settings.json
```

`.claude/skills/` chỉ chứa đầu mối để Claude Code tự nhận ra skill; nội dung thật ở `.agent/skills/`.

Hook chỉ áp cho phiên Claude mở trong dự án này. Nó chặn sửa, xóa và di chuyển các
đường dẫn niêm phong ghi trong `workflows/sealed-paths.txt`, nhưng không bắt được lệnh shell ghi đè nội dung file; gỡ dòng khi đợt
chạy đã đóng và Hoàng đồng ý. Muốn tắt hook, xóa mục `hooks` trong `.claude/settings.json`.

## Thông tin nào ở đâu

| Câu hỏi | Nơi xem |
|---|---|
| Đang làm gì, bước kế tiếp | `workflows/active_context.md` |
| Đợt thí nghiệm đã chạy ra sao | `local-evidence/<issue>/<đợt>-run-log.md`, chỉ ghi thêm |
| Bài báo, báo cáo Word, biểu mẫu, lời thầy, hồ sơ nộp | `docs/de-tai/DOC_TRUOC_TIEN.md`, chỉ có trên máy |
| Trạng thái, AC, hạn của issue | Linear |
| Phạm vi nghiên cứu | `docs/delivery/SCOPE.md` |
| Cách phối hợp, khi nào Done | `docs/delivery/WORKFLOW.md`, `WORKING-AGREEMENT.md` |
| Thiết kế và bàn giao kỹ thuật | ghi chú issue trong `docs/delivery/milestones/` |
| Bài học kỹ thuật | `memory/cold_memory.md` |
| Git, Docker, RAM lúc này | truy vấn trực tiếp |

Mỗi thông tin chỉ có một nơi gốc; nơi khác chỉ trỏ tới.

## Skill

| Skill | Dùng khi |
|---|---|
| `zero-door-resume` | mở phiên mới, "tiếp tục", sau khi nén chat |
| `zero-door-checkpoint` | lưu lại, cuối ngày, trước khi nén hoặc đổi dự án |
| `zero-door-lab-run` | chạy, tạm dừng, mở lại, đóng một đợt thí nghiệm |
| `zero-door-review` | viết prompt cho astra, xử lý review nhận về |
| `zero-door-figures` | vẽ hoặc sửa hình, biểu đồ cho bài báo, báo cáo, slide, poster |
| `zero-door-verify` | kiểm mã, tài liệu, số liệu trước khi nói là xong |
| `zero-door-publish` | commit, push, PR, Linear |

## Khác Zero-D-Rift ở đâu

ADR, SPEC, ROADMAP và định nghĩa Done không chép sang, vì ZERO DOOR đã có ở `docs/delivery/` và Linear. Chép thêm
sẽ thành hai bản phải giữ khớp nhau. Phần dạy học và Dojo cũng để lại bên đó.
