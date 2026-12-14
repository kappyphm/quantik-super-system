# Phạm vi

## Trong phạm vi
1. Quét lọc toàn sàn: chạy theo lịch, cào toàn sàn, chấm tiêu chí, công bố kết quả theo run_id.
2. Phân tích chuyên sâu: chạy theo yêu cầu từng mã bất kỳ, cào lại từ đầu, cache 20-30 phút, hàng chờ dùng chung 1 kết quả cho nhiều request, báo cáo lưu DB, dữ liệu tính toán xoá sau khi xong.
3. Tài khoản, gói sử dụng, quota: giữ nguyên chính sách hiện tại.
4. Thanh toán qua PayOS.
5. Frontend giữ giao diện sát production hiện tại; trang chủ đóng băng.
6. Lõi tính toán phân tích hợp đồng tương lai chỉ số VN30 và VN100 trong Analysis (ADR 0013); nhãn tín hiệu theo mức kiểm định (ADR 0017), thư viện chiến lược trong phiên để theo dõi, người dùng tự đặt lệnh (ADR 0018).
7. Phòng phái sinh trên web (`/phai-sinh`) chỉ cho tài khoản gói Pro, chỉ phục vụ hợp đồng tương lai chỉ số (ADR 0015, ADR 0027): tab Hợp đồng tương lai lấy dữ liệu thật từ API futures, tab Mô hình & kiểm định chạy trên CSV người dùng nạp và dữ liệu trong phiên từ API, tab Code riêng là bản nháp lưu trên trình duyệt.

## Ngoài phạm vi (giai đoạn đầu)
- Dashboard/charts dữ liệu mẫu: cắt hoặc nối API thật ở giai đoạn sau, quyết định riêng.
- Chứng quyền có bảo đảm (ADR 0016).
- Công cụ quyền chọn (ADR 0027).
- Snapshot dùng chung và tiền xử lý chung giữa 2 hệ: bỏ hẳn.
