# Nguồn tham khảo cho lớp `.agent`

Đọc ngày 17/12/2026. Chỉ lấy ý, không cài framework và không chép mã. Số sao lấy từ GitHub cùng ngày.

## Đã áp dụng

| Nguồn | Ý lấy | Nằm ở |
|---|---|---|
| [Claude Code best practices](https://code.claude.com/docs/en/best-practices) | Luật không có ngoại lệ thì dùng hook, không viết to hơn; file nạp sẵn phải ngắn | `hooks/guard.cjs`, context-governance |
| [How Claude Code works](https://code.claude.com/docs/en/how-claude-code-works) | Mục "Compact Instructions" quyết định giữ gì khi nén | `CLAUDE.md` |
| [obra/superpowers](https://github.com/obra/superpowers) (339k) | Mô tả skill chỉ nói khi nào dùng; bằng chứng phải mới hơn lần sửa cuối; tìm nguyên nhân trước khi sửa; chọn dạng luật theo kiểu lỗi | mô tả sáu skill, `verify`, `diagnose-hold`, context-governance |
| [mattpocock/skills](https://github.com/mattpocock/skills) (350k) | Cắt câu không đổi hành vi; phần chỉ một nhánh cần thì tách file; chặn lệnh git nguy hiểm; sau phiên thì sửa môi trường, không chỉ sửa lỗi | context-governance, `diagnose-hold`, `guard.cjs`, `checkpoint` |
| [Austin1serb/agents-md](https://github.com/Austin1serb/agents-md) | Chặn output theo byte, không theo dòng | `AGENTS.md`, tools-and-mcp |
| [humanlayer, context engineering](https://github.com/humanlayer/advanced-context-engineering-for-coding-agents) | Lưu và nén ở ranh giới công việc, không đợi đầy | context-governance |

## Không lấy

| Nguồn | Lý do |
|---|---|
| github/spec-kit, BMAD-METHOD, OpenSpec | Dựng hệ spec/story riêng, trùng Linear và `docs/delivery/` |
| gastownhall/beads | Thêm một sổ việc nữa bên cạnh Linear |
| affaan-m/ECC | Khoảng 5.000 file, quá lớn so với nhu cầu |
| OthmanAdi/planning-with-files | Ý chính (trạng thái nằm trong file) đã có ở `active_context.md`; bộ script nặng |
| Vận hành nhiều agent tự động | Dự án giữ một người ghi trên một checkout và Hoàng duyệt |

## Bằng chứng

Hai nghiên cứu về `AGENTS.md` cho kết quả khác nhau, nên không hứa "có file là nhanh hơn":

- [arXiv 2602.11988](https://arxiv.org/abs/2602.11988): file ngữ cảnh nhìn chung không tăng tỷ lệ làm xong việc và tăng chi phí
  hơn 20%. Agent làm theo chỉ dẫn tốt, nhưng phần mô tả tổng quan repo không giúp ích.
- [arXiv 2601.20404](https://arxiv.org/abs/2601.20404), 124 PR: có `AGENTS.md` đi kèm thời gian chạy trung vị thấp hơn 28,64% và
  ít token đầu ra hơn 16,58%.

Rút ra: chỉ giữ luật và điều không tự tìm được, không mô tả lại repo, và đo trước khi nói là tốt hơn.
