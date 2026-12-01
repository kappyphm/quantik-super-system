# Phạm vi

## Trong phạm vi
1. Quét lọc toàn sàn: chạy theo lịch, cào toàn sàn, chấm tiêu chí, công bố kết quả theo run_id.
2. Phân tích chuyên sâu: chạy theo yêu cầu từng mã bất kỳ, cào lại từ đầu, cache 20-30 phút, hàng chờ dùng chung 1 kết quả cho nhiều request, báo cáo lưu DB, dữ liệu tính toán xoá sau khi xong.
3. Tài khoản, gói sử dụng, quota: giữ nguyên chính sách hiện tại.
4. Thanh toán qua PayOS.
5. Frontend giữ giao diện sát production hiện tại; trang chủ đóng băng.

## Ngoài phạm vi (giai đoạn đầu)
- Dashboard/charts dữ liệu mẫu: cắt hoặc nối API thật ở giai đoạn sau, quyết định riêng.
- Phái sinh tĩnh: giữ nguyên trạng thái Pro-gated hiện tại, không phát triển thêm.
- Snapshot dùng chung và tiền xử lý chung giữa 2 hệ: bỏ hẳn.
