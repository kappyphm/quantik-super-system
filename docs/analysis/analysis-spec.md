# Đặc tả luồng phân tích chuyên sâu

## Hiện trạng prototype (để đối chiếu)
- Job phân tích chỉ chạy khi mã thuộc snapshot đã công bố; ngoài snapshot trả SYMBOL_SNAPSHOT_INELIGIBLE (analysis_worker.py:72). Snapshot chưa sẵn trả SNAPSHOT_NOT_READY (retryable).
- Baseline tính trước cho từng mã trong snapshot (component_results), job của người dùng lắp ráp báo cáo từ baseline + bối cảnh snapshot (assembly.py).
- Quota: quota_buckets theo ngày (daily_limits.py), đếm job tạo trong ngày theo giờ Asia/Ho_Chi_Minh, kẹp trong thời hạn gói.

## Thiết kế hệ mới (đã chốt)
1. Nhận yêu cầu 1 mã bất kỳ (không còn ràng buộc snapshot).
2. Kiểm tra cache: còn hạn 20-30 phút thì trả kết quả cache (có thể giữ trạng thái chờ tối thiểu vài giây).
3. Kiểm tra job đang chạy cho mã: có thì cho người dùng vào hàng chờ chung 1 kết quả (single-flight).
4. Chưa có: tạo job, cào lại dữ liệu mã + VNINDEX từ vnstock, chạy pipeline theo analysis-engine-principles.md, lưu báo cáo vào DB analysis, xoá dữ liệu tính toán trung gian, ghi cache.
5. Trừ quota analysis khi tạo job mới; request dùng cache/hàng chờ không trừ thêm — điểm này cần Khánh chốt cuối vì code cũ trừ theo job tạo trong ngày.

## Trạng thái job
PENDING -> RUNNING -> SUCCEEDED/FAILED. Lỗi dữ liệu nhà cung cấp retryable thì thử lại có cooldown; lỗi chất lượng dữ liệu thì FAILED kèm mã lý do, hoàn quota theo cơ chế quota_refunds của prototype.

## API (giữ hợp đồng cũ, đổi nội bộ)
- POST /api/v1/analyses (202): tạo yêu cầu, trả job_id.
- GET /api/v1/analyses/{job_id}: trạng thái + report_id khi xong.
- GET /api/v1/reports/{report_id}: báo cáo đầy đủ.
- GET /api/v1/analyses/options: danh sách mã chọn được (hệ mới: toàn bộ mã niêm yết).
- GET /api/v1/analyses/previous-session: phiên phân tích được gần nhất trước 1 ngày cho 1 mã.
