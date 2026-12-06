# Đặc tả kỹ thuật luồng quét lọc

Đặc tả này mô tả đường phục vụ board public bằng 21 tiêu chí. Đường này được thay bằng mô hình quant theo [ADR 0012](../decisions/0012-screening-quant-board.md) khi bản quant qua đủ các gate nghiệm thu.

## Lịch và chính sách (service/screening.py:13, POLICY screening-tristate-3)
- Slot AM: trigger 11:30, deadline 12:55, quan sát đến 13:00 (giờ Asia/Ho_Chi_Minh), input PROVISIONAL_DAILY.
- Slot PM: trigger 15:00, deadline 17:30, dữ liệu hoàn chỉnh từ 16:00, input COMPLETED_DAILY.
- minimum_average_volume_shares = 100000; top_n = 70; max_stale_sessions = 5.

## Nguồn dữ liệu (service/vnstock_provider.py)
- Thư viện vnstock thế hệ 6, nguồn DNSE, cần API key của tài khoản qua biến môi trường; nguồn vci/vnd/kbs không còn tồn tại.
- Mọi lần gọi nhà cung cấp đi qua reserve_provider_call: giới hạn tần suất theo cấu hình, ghi provider_calls, lỗi retryable đặt cooldown (VNSTOCK_AUTH_* 300s, khác 60s).
- DNSE không có mã ngành ICB: ngành được mang theo từ phiên trước (carry-forward), mã mới sector=None.
- Ở hệ mới: dữ liệu lấy trực tiếp mỗi lần chạy, không lưu lịch sử giá. Prototype lưu history_revisions — bỏ.

## Các bước xử lý 1 run
1. Chờ manifest dữ liệu phiên đích (WAITING_DATA nếu chưa sẵn).
2. Với từng mã trong universe: kiểm tra tính hợp lệ OHLCV (index ngày duy nhất tăng dần, giá dương, high/low bao open/close), tính features, tính RS so VNINDEX, chấm 21 tiêu chí tristate, hard_pass theo volume.
3. Tính sheet_stats và sector_context cho hiển thị (quant/screening.py:131,183).
4. Xếp hạng (rank_results, quant/screening.py:230): nhóm overall theo overall_score, nhóm distribution theo điểm phân phối; lấy top_n.
5. Công bố nguyên tử: ghi screening_results, đặt published_screenings theo slot AM/PM/ALL.
6. Snapshot top-300 (snapshot_selection.py): lọc thanh khoản volume trung bình 20 phiên >= 100.000, sắp xếp theo (-điểm MẠNH, -điểm TÍCH LŨY, điểm PHÂN PHỐI, mã), lấy 300 mã làm ứng viên phân tích sâu. Ở hệ mới bước này thuộc screening service nếu còn cần; analysis không phụ thuộc nó nữa.

## Cấu trúc kết quả board
Header: run_id, target_session, slot, status, data_session, stale_sessions, stale_reasons, expected_session, latest_attempt. Mỗi dòng: symbol, groups (3 nhóm, mỗi nhóm criteria/true_count/false_count/unavailable_count/coverage_ratio/score/ranking_eligible), assessment, price_summary, overall_score, rejection_reasons, volume_context, units.

## Quota đọc và lỗi
- Đọc board/results trừ quota screening qua screening_access.consume_view; hết quota trả SCREENING_QUOTA_EXCEEDED.
- Lỗi dữ liệu: HISTORY_NOT_READY (retryable), mã lý do loại trừ SCREENING_INSUFFICIENT_HISTORY / SCREENING_LOW_LIQUIDITY / SCREENING_OUTSIDE_TOP300.
