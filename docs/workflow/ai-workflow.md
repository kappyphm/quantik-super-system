# Quy trình làm việc

1. Mỗi việc là 1 issue có tiêu chí chấp nhận rõ ràng.
2. Mỗi issue 1 branch, 1 PR. CI xanh mới xét merge.
3. Không AI nào tự merge; Khánh hoặc Long duyệt.
4. Không tự mở rộng scope; không tự đổi hợp đồng API.
5. Definition of Done: code + test + kiểm chứng chạy thật + docs cập nhật nếu đổi hành vi.
6. Quyết định kiến trúc ghi vào docs/decisions, 1 file 1 quyết định.
7. Package chỉ cài qua package manager CLI, không sửa tay manifest, không ghim version.
8. Tài liệu chỉ ghi trạng thái hiện tại, không ghi lịch sử thay đổi trong nội dung.
