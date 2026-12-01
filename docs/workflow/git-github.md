# Quy ước Git và GitHub

Mô hình nhánh theo GitFlow (Vincent Driessen, 2010), giới hạn WIP theo Kanban, thông điệp commit theo Conventional Commits.

## Nhánh thường trực
- main: chỉ chứa code đã release. Không commit trực tiếp, không force push.
- develop: dòng tích hợp, chứa mọi thứ đã hoàn thành và được chấp nhận cho release kế tiếp.

## Nhánh hỗ trợ
- feature/<ten>: sinh từ develop, merge về develop. Tính năng lớn tách nhánh con theo hoạt động, nhánh con merge vào nhánh tính năng.
- release/<phien-ban>: sinh từ develop khi đóng băng tính năng, chỉ sửa lỗi và hoàn thiện bản release; merge vào cả main và develop, gắn tag phiên bản trên main.
- hotfix/<phien-ban>: sinh từ main để vá production, merge vào cả main và develop.
- fix/<ten>: sửa lỗi thường, sinh từ develop, merge về develop.

## Pull Request
- PR vào main chỉ là PR release hoặc hotfix, khối lượng ở mức trung bình cao: đủ một lát cắt hoàn chỉnh, không vụn vặt, không ôm quá nhiều thay đổi không liên quan.
- PR tính năng vào develop: 1 issue 1 PR, có tiêu chí chấp nhận, CI xanh mới xét merge.
- Chỉ Khánh hoặc Long duyệt và merge. AI không tự merge.
- Trước merge: pull nhánh đích về branch, kiểm tra hoạt động và conflict, sạch mới merge.

## Giới hạn WIP (Kanban)
- Mỗi AI chỉ giữ 1 việc đang làm tại một thời điểm; xong việc này mới kéo việc tiếp theo.
- Giới hạn scope: đang làm việc nào chỉ làm việc đó, không nhảy sang việc khác.
- Việc bị chặn: ghi rõ điểm chặn, không tự mở việc mới để lấp chỗ.

## Commit (Conventional Commits)
- Định dạng: <loai>(<pham-vi>): <mô tả ngắn>. Loai: feat, fix, docs, chore, refactor, test.
- Mỗi commit 1 thay đổi logic, build được.

## Issue
- Mỗi việc 1 issue: bối cảnh, phạm vi, ngoài phạm vi, tiêu chí chấp nhận, service liên quan.
- Không bắt đầu code khi issue chưa có tiêu chí chấp nhận.

## Cập nhật thường xuyên
- Push branch lên GitHub trong ngày làm việc để các AI khác không làm trùng.
- Không giữ code chỉ ở máy local quá 1 ngày làm việc.
