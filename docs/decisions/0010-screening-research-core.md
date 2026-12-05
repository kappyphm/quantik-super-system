# Lõi Screening dùng chung giữa nghiên cứu và inference

Screening sở hữu phép tính factor, quy tắc đủ điều kiện, dự báo, hiệu chuẩn và chọn mã. Nghiên cứu và worker suy luận dùng chung logic này trong cùng codebase. Adapter dữ liệu, đồng hồ và công bố được kết nối ở entry point tương ứng. Cách tổ chức này cho phép kiểm định cùng quy tắc sẽ chạy trong shadow hoặc live.

Mỗi lượt dự báo dùng một phiên bản cố định của factor, model, quy tắc chọn và chi phí. Dữ liệu giá là đầu vào trong bộ nhớ. Evidence và metadata phục vụ phê duyệt tuân theo quy định lưu dữ liệu của Screening. Nghiên cứu và shadow dùng đường công bố nội bộ. Board public chỉ nhận phiên bản đã qua các gate mô tả trong [đặc tả Quant Screening](../analysis/screening-quant-spec.md).

Analysis mở theo mã từ Web, tải dữ liệu và dự báo theo pipeline riêng.
