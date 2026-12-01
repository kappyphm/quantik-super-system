# Không lưu trữ dữ liệu giá

Dữ liệu giá lấy trực tiếp từ vnstock khi cần. Không service nào lưu lịch sử giá thô.
Screening chỉ lưu kết quả chấm điểm và công bố theo run_id. Analysis cào lại từ đầu mỗi yêu cầu, xoá dữ liệu tính toán sau khi xong, chỉ lưu báo cáo.
