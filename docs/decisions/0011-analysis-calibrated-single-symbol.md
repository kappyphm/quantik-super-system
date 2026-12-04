# Phân tích một mã: tuyệt đối, hiệu chỉnh, nhãn trung tính

Trạng thái: đề xuất, chờ Khánh duyệt.

- Không có thành phần so chéo toàn sàn (theo 0004): bỏ LightGBM cross-sectional và nửa điểm cross-sectional; thay bằng percentile so với lịch sử chính mã.
- Biến động dùng GJR-GARCH(1,1) Student-t; chế độ thị trường dùng HMM với xác suất filtered, chọn số trạng thái theo BIC.
- Nón giá dùng Filtered Historical Simulation và khoảng conformal; mô hình VaR được kiểm định Kupiec/Christoffersen, xác suất trình bày dạng tần suất thực nghiệm kèm khoảng tin cậy Wilson. Thành phần không qua kiểm định được đánh dấu chưa hiệu chỉnh.
- Nhãn hành động trung tính (TICH_CUC, THEO_DOI, THAN_TRONG, RUI_RO_CAO); không dùng nhãn mua/bán.
