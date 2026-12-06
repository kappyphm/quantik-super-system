# Giám sát tín hiệu Screening chỉ lưu số liệu tổng hợp

Mỗi run PM tính lại điểm của mọi mã tại thời điểm 5 phiên trước, từ dữ liệu giá đã tải trong bộ nhớ của chính run đó, rồi so thứ hạng đó với lợi suất thực tế 5 phiên. Không tải thêm dữ liệu.

Chỉ lưu số liệu tổng hợp theo (run_id, board, horizon) trong bảng `screening_signal_monitor`: số mã, rank IC Spearman, IC đã đổi dấu theo chiều kỳ vọng của bảng, chênh lệch lợi suất nhóm ngũ phân vị trên và dưới. Không lưu lợi suất hay giá theo từng mã. Số liệu tổng hợp trên toàn thị trường không dựng lại được chuỗi giá của mã nào, nên phù hợp [0002](0002-no-price-storage.md).

Trạng thái suy giảm chỉ mang tính thông tin, không chặn công bố: `DECAY_WATCH` khi trung bình IC cuốn 250 run < 0,01 và t Newey-West (độ trễ 4) < 1 liên tục 20 run; dưới 60 run là `INSUFFICIENT_HISTORY`.
