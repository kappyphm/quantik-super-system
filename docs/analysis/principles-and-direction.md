# Phương châm phát triển và định hướng

## Mục đích sản phẩm
Quantik giúp nhà đầu tư cá nhân Việt Nam trả lời 2 câu hỏi: hôm nay toàn sàn mã nào đáng chú ý (quét lọc toàn sàn) và một mã cụ thể có đáng mua không, mua ở đâu, cắt lỗ ở đâu, mua bao nhiêu (phân tích chuyên sâu). Hệ thống chỉ hỗ trợ quyết định, không đặt lệnh thay người dùng.

## Phương châm
1. Tách 2 hệ độc lập: quét lọc toàn sàn và phân tích chuyên sâu là 2 service, 2 DB riêng, không dùng chung kho dữ liệu, không tiền xử lý chung, không snapshot chung.
2. Không bao giờ lưu trữ dữ liệu giá. Nguồn dữ liệu giá duy nhất là vnstock (nguồn DNSE). Cần lúc nào lấy lúc đó.
3. Chính sách dịch vụ giữ nguyên: gói sử dụng, người dùng, cơ cấu giá, quota như production hiện tại.
4. Thanh toán qua PayOS.
5. Giao diện giữ sát production hiện tại; trang chủ đóng băng, cấm thay đổi. Giữ giao diện không đồng nghĩa giữ cách tổ chức code cũ.
6. Mọi tính toán nghiệp vụ ở backend; frontend chỉ trình bày.
7. Chỉ lấy đúng dữ liệu cần, tránh N+1, có index, giới hạn và cache rõ ràng; quy mô cá nhân không miễn trừ chuẩn công nghiệp.

## Định hướng kiến trúc đích
- services/screening: chạy theo lịch, chấm điểm toàn sàn, lưu kết quả theo run_id, công bố board.
- services/analysis: chạy theo yêu cầu từng mã bất kỳ, cào lại dữ liệu từ đầu, cache 20-30 phút, single-flight theo mã, lưu báo cáo, xoá dữ liệu tính toán sau khi xong.
- services/identity: tài khoản, gói, quota, thanh toán PayOS. Hai service còn lại kiểm tra quyền dùng qua API của identity.
- apps/web: Next.js, gọi API qua cổng chung.
- packages/contracts: hợp đồng API, đổi phải duyệt trước khi code.

## Tiêu chí chất lượng
- Mọi con số hiển thị truy vết được về công thức và dữ liệu đầu vào.
- Thiếu dữ liệu thì báo UNAVAILABLE kèm mã lý do, không bịa số.
- Kiểm chứng qua đường người dùng thật (domain công khai + proxy + xác thực).
