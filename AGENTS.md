# AGENTS.md — Quy tắc bắt buộc cho mọi AI làm việc trong repo này

## Kiến trúc
- 3 service tách biệt, mỗi service 1 DB riêng: screening, analysis, identity. Không service nào đọc DB của service khác.
- Giao tiếp duy nhất qua API theo hợp đồng trong packages/contracts. Đổi hợp đồng phải qua PR riêng được duyệt trước khi code.
- Screening và analysis không gọi nhau. Kiểm tra quyền dùng/quota qua identity service.

## Dữ liệu
- KHÔNG BAO GIỜ lưu trữ dữ liệu giá. Dữ liệu giá lấy trực tiếp từ vnstock khi cần.
- Screening chỉ lưu kết quả chấm điểm theo run_id. Analysis cào lại từ đầu mỗi yêu cầu, xoá dữ liệu tính toán sau khi xong, chỉ lưu báo cáo.
- Không snapshot dùng chung, không tiền xử lý chung giữa 2 hệ.

## Nghiệp vụ không đổi
- Gói sử dụng, người dùng, cơ cấu giá, quota: giữ nguyên chính sách dịch vụ hiện tại.
- Thanh toán: PayOS.
- Trang chủ: đóng băng, cấm thay đổi giao diện.
- Giao diện giữ sát production hiện tại; giữ giao diện không đồng nghĩa giữ cách tổ chức code cũ.

## Quy trình
- Mỗi việc 1 issue có tiêu chí chấp nhận, 1 branch, 1 PR. CI xanh mới xét merge. Không AI nào tự merge; Khánh hoặc Long duyệt.
- Không tự mở rộng scope. Không tự đổi hợp đồng API.
- Package chỉ cài qua package manager CLI (pnpm install/add, pip/uv tương đương), không sửa tay manifest, không ghim version, không sửa manifest để vá lỗi cài đặt.
- Tài liệu chỉ ghi trạng thái hiện tại; không ghi lịch sử thay đổi, không ghi chú cũ-mới trong nội dung tài liệu.
- Không đưa lời kể của AI, bình luận thiết kế hay chữ giữ chỗ lên giao diện người dùng cuối.
- Kiểm chứng phải qua đường người dùng thật (domain công khai + proxy FE + xác thực), không chỉ gọi API trực tiếp.
- Mọi quyết định kiến trúc ghi vào docs/decisions, 1 file 1 quyết định.
- Merge: luôn pull main về branch, kiểm tra hoạt động và conflict trước, sạch mới merge. Không push trực tiếp hay force vào main.
- Giới hạn scope, giữ WIP thấp: 1 việc tại một thời điểm, không nhảy việc.
- PR vào main là PR release khối lượng trung bình cao; việc nhỏ đi qua nhánh tính năng và nhánh con, không PR vụn vào main. Có quy trình riêng cho release, dev, fix, hotfix.
