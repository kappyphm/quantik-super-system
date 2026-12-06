# Board Screening dùng mô hình quant thay 21 tiêu chí

Board public của Screening được tạo bằng lõi quant mô tả trong [đặc tả Quant Screening](../analysis/screening-quant-spec.md): factor theo cutoff, dự báo ridge sau chi phí, dải phần dư, chọn nhóm Tốt và Tránh tối đa năm mã. Bộ 21 tiêu chí đúng/sai không phải là mô hình đích, không dùng làm nhãn, đối chứng hay fallback của mô hình quant.

Bộ 21 tiêu chí tiếp tục phục vụ board public cho đến khi bản quant qua đủ bốn gate Nguồn, Dự báo, Chính sách và Vận hành của đặc tả. Khi board public chuyển sang bản quant, 21 tiêu chí và phần xếp hạng gắn với chúng được gỡ khỏi codebase. Hạ tầng vận hành của đường phục vụ hiện tại (lịch giao dịch, khoá lượt, cổng công bố, con trỏ chỉ tiến, lọc thanh khoản và biên độ giá) được giữ và dùng cho bản quant.

Thứ tự tích hợp, mỗi bước một issue và một PR:

1. Quyết định này.
2. Adapter dữ liệu point-in-time: mốc khả dụng, nguồn, universe gồm mã chuyển sàn và hủy niêm yết.
3. Factor và nhãn theo đặc tả, tính trong bộ nhớ từ adapter.
4. Nguồn điểm rủi ro holder cho nhóm Tránh, có định nghĩa và mốc khả dụng riêng.
5. Walk-forward trên lịch sử, so với các đối chứng của đặc tả, holdout được khóa trước khi so mô hình.
6. Worker shadow chạy ba slot 09:00, 12:00, 16:00, không cập nhật con trỏ public.
7. PR hợp đồng API board, được duyệt trước khi code.
8. Chuyển board public sang bản quant, gỡ 21 tiêu chí, kiểm chứng qua domain công khai, proxy FE và xác thực.

Nghiệm thu gate do người duyệt theo [ADR 0009](0009-owners.md), không PR nào tự tuyên bố qua gate:

| Gate | Người nghiệm thu | Bằng chứng |
|---|---|---|
| Nguồn | Khánh | Lượt chạy nguồn thật có quyền dữ liệu, universe point-in-time (`POINT_IN_TIME`), mốc khả dụng đã đối chiếu với nguồn |
| Dự báo | Khánh và Long | Báo cáo walk-forward trên lịch sử thật với universe `POINT_IN_TIME`, holdout khóa trước, chỉ số và khoảng tin cậy theo đặc tả |
| Chính sách | Long | Báo cáo nhóm Tốt, Tránh so với các đối chứng của đặc tả trên cùng holdout |
| Vận hành | Khánh | Shadow chạy trên staging đủ số phiên của đặc tả, thời gian một lượt đo được, không lượt nào ghi vào con trỏ public |

Universe `CURRENT_ONLY` mắc survivorship bias, kết quả trên universe này không dùng làm bằng chứng cho gate nào.

Bước 5 và 6 cần dữ liệu lịch sử từ nguồn đã được cấp quyền. Kết quả kiểm định trên fixture tổng hợp chỉ xác nhận hành vi phần mềm, không thay thế gate Dự báo và Chính sách.
