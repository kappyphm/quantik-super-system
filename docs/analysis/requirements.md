# Yêu cầu hệ thống

## Yêu cầu chức năng
### Quét lọc toàn sàn
- FR-SCR-01: Hệ thống chạy sàng lọc theo lịch 2 slot AM/PM mỗi phiên giao dịch. Đầu vào: dữ liệu OHLCV toàn sàn từ vnstock. Đầu ra: run có trạng thái, kết quả từng mã.
- FR-SCR-02: Mỗi mã được chấm 21 tiêu chí thuộc 3 nhóm MẠNH/TÍCH LŨY/PHÂN PHỐI, mỗi tiêu chí TRUE/FALSE/UNAVAILABLE kèm mã lý do khi UNAVAILABLE.
- FR-SCR-03: Mã chỉ vào xếp hạng khi volume trung bình 20 phiên >= 100.000 và đủ 21 tiêu chí.
- FR-SCR-04: Công bố board gồm top mã mạnh và mã phân phối theo run_id; FE đọc board trong 1 lần gọi.
- FR-SCR-05: Đọc kết quả quét trừ quota screening của tài khoản; hết quota trả mã lỗi SCREENING_QUOTA_EXCEEDED và giữ nguyên dữ liệu đã tải.
- FR-SCR-06: Dữ liệu phiên cũ tối đa 5 phiên được dùng khi phiên đích chưa có dữ liệu, kèm cờ stale và lý do.
### Phân tích chuyên sâu
- FR-ANA-01: Người dùng yêu cầu phân tích bất kỳ mã nào; hệ thống cào lại dữ liệu mã đó từ vnstock và chạy toàn bộ pipeline từ đầu.
- FR-ANA-02: Kết quả cache 20-30 phút; request trùng mã trong thời gian cache nhận kết quả cache.
- FR-ANA-03: Nhiều request cùng mã khi đang chạy dùng chung 1 job và 1 kết quả (single-flight).
- FR-ANA-04: Báo cáo phân tích lưu bền để xem lại; dữ liệu tính toán trung gian bị xoá sau khi xong.
- FR-ANA-05: Mỗi lần phân tích trừ quota analysis theo ngày của gói; hết quota trả lỗi rõ ràng.
- FR-ANA-06: Báo cáo gồm: điểm cuối, xếp hạng, hành động, dự báo, kế hoạch giao dịch (vào/dừng lỗ/chốt lời/khối lượng), các module thành phần, radar hiển thị.
- FR-ANA-07: Thiếu dữ liệu hoặc lỗi thành phần thì báo cáo ghi rõ thành phần lỗi, không bịa số.
### Tài khoản, gói, thanh toán
- FR-ID-01: Đăng nhập Google OAuth và mã demo; phiên làm việc bằng refresh token xoay vòng.
- FR-ID-02: Gói gồm giá VND, thời hạn ngày, quota phân tích/ngày, quota quét, giới hạn đồng thời, tính năng screening/analysis. Chính sách giữ nguyên.
- FR-ID-03: Tạo đơn mua gói, thanh toán PayOS, webhook xác nhận, cấp gói tự động, ghi ledger.
- FR-ID-04: Admin quản lý gói, đơn, đối soát thủ công, backfill dữ liệu.
### Danh mục
- FR-POR-01: Người dùng lưu danh mục theo tài khoản; giá và nến lấy từ API thị trường; mô phỏng danh mục chạy phía client theo dữ liệu thật.

## Yêu cầu phi chức năng
- NFR-01 Hiệu năng: board đọc 1 request; phân tích 1 mã hoàn thành trong thời gian chờ chấp nhận được của job nền, có trạng thái tiến trình.
- NFR-02 Dữ liệu: không lưu lịch sử giá; chỉ lưu kết quả, báo cáo, đơn, ledger.
- NFR-03 Bảo mật: token nội bộ giữa các service; webhook thanh toán xác thực chữ ký/API key; cookie phiên httpOnly, SameSite strict.
- NFR-04 Vận hành: health/ready kiểm tra schema; backup DB định kỳ có kiểm chứng; cảnh báo khi thiếu dữ liệu phiên.
- NFR-05 Kiểm chứng: mọi release kiểm chứng qua domain công khai theo đường người dùng thật.
