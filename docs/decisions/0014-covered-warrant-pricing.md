# Định giá chứng quyền có bảo đảm thuộc Analysis

Định giá chứng quyền có bảo đảm (CW) niêm yết trên HOSE thuộc phạm vi hệ thống và nằm trong services/analysis (`app/warrants`). Phần này gồm: điều khoản CW (giá thực hiện, tỷ lệ chuyển đổi, ngày giao dịch cuối, ngày đáo hạn), giá lý thuyết theo giá thanh toán bình quân 5 phiên, Black-Scholes tham chiếu, Greeks, biến động hàm ý, chỉ số so sánh với giá thị trường (premium, hoà vốn, gearing) và điều chỉnh khi cổ phiếu cơ sở thực hiện quyền.

Mô hình chính là quyền chọn mua kiểu châu Âu trên bình quân số học 5 giá đóng cửa trước ngày đáo hạn, xấp xỉ lognormal khớp hai moment; Monte Carlo seed cố định dùng để kiểm tra. Mô hình trùng với mô hình phía client của bàn phái sinh.

Phần này theo nguyên tắc của Analysis: tính toán thuần trên dữ liệu được nạp cho một yêu cầu, dữ liệu giá chỉ nằm trong bộ nhớ (ADR 0002), không dùng chung dữ liệu hay tiền xử lý với screening. Điều khoản CW và nến CW lấy qua vnstock nguồn SSI vì nguồn DNSE không có nến CW và không có điều khoản CW; nến cổ phiếu cơ sở lấy qua DNSE như phần còn lại của Analysis. Lãi suất phi rủi ro và biến động tham chiếu là tham số đầu vào.

API chỉ dành cho gói Pro như hợp đồng tương lai: định giá một mã trừ 1 quota `analysis`, danh sách CW không trừ quota.
