# Quy ước Git và GitHub

## Branch
- main: luôn chạy được, chỉ nhận merge qua PR đã duyệt.
- Branch việc: <loai>/<ma-issue>-<mo-ta-ngan>, loai gom feat, fix, docs, chore, refactor.
- Branch xếp chồng: chuyển đích về main trước khi merge PR cha.

## Commit
- Định dạng: <loai>: <mô tả ngắn ở thể mệnh lệnh>.
- Mỗi commit 1 thay đổi logic, build được.

## Issue
- Mỗi việc 1 issue: bối cảnh, phạm vi, ngoài phạm vi, tiêu chí chấp nhận, service liên quan.
- Không bắt đầu code khi issue chưa có tiêu chí chấp nhận.

## Pull Request
- 1 issue 1 PR. Mô tả: làm gì, kiểm chứng thế nào, ảnh hưởng hợp đồng API hay không.
- CI xanh mới xét merge. Chỉ Khánh hoặc Long duyệt và merge. AI không tự merge.
- Đổi hợp đồng API: PR riêng, duyệt trước khi code phần phụ thuộc.

## Cập nhật thường xuyên
- Push branch lên GitHub trong ngày làm việc để các AI khác không làm trùng.
- Không giữ code chỉ ở máy local quá 1 ngày làm việc.

## Quy trình merge (Khánh chốt 2026-12-01)
1. Luôn pull main về branch trước.
2. Kiểm tra hoạt động và kiểm tra conflict trên branch.
3. Sạch conflict và chạy được mới đẩy merge.
4. Không push trực tiếp vào main, không force push vào main.

## Giới hạn scope và WIP (Khánh chốt 2026-12-01)
- Luôn giới hạn scope công việc: đang làm việc nào chỉ làm việc đó, không nhảy sang việc khác.
- Luôn giữ WIP thấp: mỗi AI chỉ giữ 1 việc đang làm tại một thời điểm.

## Mô hình nhánh và release (Khánh chốt 2026-12-01)
- PR vào main thường là PR release: khối lượng code ở mức trung bình cao, không quá lớn cũng không quá nhỏ. Không tạo PR vào main cho thay đổi vụn vặt như sửa 1 comment.
- Nhánh tính năng lớn tách thành các nhánh con theo hoạt động; nhánh fix và hotfix riêng.
- Quy trình riêng cho từng loại: release, dev, fix, hotfix. Không làm kiểu tách nhánh, code, commit rồi đẩy PR thẳng vào main, như vậy không khác push thẳng vào main.
- Nhánh con merge vào nhánh tính năng; nhánh tính năng hoàn chỉnh mới mở PR release vào main.
