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
1. Xác định phiên đích (target_session) theo slot. Mỗi (slot, target_session) chỉ có một run được công bố: run đến sau trả lại run đã công bố, các run đồng thời được tuần tự hoá bằng advisory lock (Postgres). Run RUNNING quá 2 giờ được đánh dấu FAILED (ORPHANED_RUN).
   Dữ liệu được lấy đến phiên đích; bar có ngày sau phiên đích (phiên đang giao dịch) bị bỏ.
2. Với từng mã trong universe: kiểm tra tính hợp lệ OHLCV (index ngày duy nhất tăng dần, giá dương, high/low bao open/close), tính features, tính RS so VNINDEX, chấm 21 tiêu chí tristate.
   - hard_pass: giá trị giao dịch trung bình 20 phiên ≥ 1 tỷ VND (giá DNSE đơn vị nghìn đồng được quy đổi khi trung vị giá đóng cửa < 1000).
   - Biên độ theo sàn: HOSE 7%, HNX 10%, UPCOM 15% (sàn lấy từ danh sách niêm yết; không rõ sàn dùng 15%). Có phiên biến động đóng cửa vượt biên độ + 0,5% trong cửa sổ dữ liệu → UNADJUSTED_OR_BAD_BAR, không xếp hạng.
   - Khoá trần: phiên cuối đóng cửa bằng giá cao nhất và tăng ≥ 97% biên độ → ceiling_locked; mã này không vào bảng overall, vẫn có trong bảng distribution. Không rõ sàn thì ceiling_locked = null.
   - Chưa có nguồn trạng thái cảnh báo/kiểm soát/đình chỉ: mỗi dòng ghi listing_status = STATUS_UNKNOWN, run.meta ghi listing_status_source = UNAVAILABLE.
   - Lịch giao dịch: bỏ thứ Bảy, Chủ nhật, 1/1, 30/4, 1/5, 2/9 và các ngày trong QUANTIK_MARKET_HOLIDAYS.
3. Tính sheet_stats và sector_context cho hiển thị (quant/screening.py:131,183).
4. Xếp hạng (rank_results): nhóm overall theo (overall_score, điểm MẠNH, điểm TÍCH LŨY, điểm PHÂN PHỐI tăng dần), nhóm distribution theo điểm phân phối; khi bằng điểm, overall ưu tiên giá trị giao dịch 20 phiên cao hơn, distribution ưu tiên giá trị thấp hơn. Dòng vẫn bằng khoá xếp hạng với dòng kề được gắn rank_overall_tied / rank_distribution_tied. Lấy top_n.
5. data_session là phiên muộn nhất mà ít nhất 80% mã đã có dữ liệu.
6. Chặn công bố (WAITING_DATA, kèm publish_blocked_reasons) khi: không có mã đủ điều kiện (NO_ELIGIBLE_SYMBOLS); dữ liệu chậm quá max_stale_sessions (DATA_SESSION_BEHIND_EXPECTED); universe lấy từ danh sách dự phòng trong cấu hình (UNIVERSE_FALLBACK); hơn 10% mã lỗi khi lấy dữ liệu, không tính mã không hợp lệ (FETCH_FAILURE_RATE_EXCEEDED); không có dữ liệu VNINDEX (INDEX_UNAVAILABLE); phiên đích cũ hơn run đang công bố (OLDER_THAN_PUBLISHED).
7. Công bố nguyên tử: ghi screening_results, đặt published_screenings theo slot AM/PM/ALL. run.meta ghi universe_source, fetch_failure_rate, params_hash, code_version.
8. Snapshot top-300 (snapshot_selection.py): lọc thanh khoản volume trung bình 20 phiên >= 100.000, sắp xếp theo (-điểm MẠNH, -điểm TÍCH LŨY, điểm PHÂN PHỐI, mã), lấy 300 mã làm ứng viên phân tích sâu. Ở hệ mới bước này thuộc screening service nếu còn cần; analysis không phụ thuộc nó nữa.

## Cấu trúc kết quả board
Header: run_id, target_session, slot, status, data_session, stale_sessions, stale_reasons, expected_session, latest_attempt. Mỗi dòng: symbol, groups (3 nhóm, mỗi nhóm criteria/true_count/false_count/unavailable_count/coverage_ratio/score/ranking_eligible), assessment, price_summary, overall_score, rejection_reasons, volume_context, units.

## Quota đọc và lỗi
- Đọc board/results trừ quota screening qua screening_access.consume_view; hết quota trả SCREENING_QUOTA_EXCEEDED.
- Lỗi dữ liệu: HISTORY_NOT_READY (retryable), mã lý do loại trừ SCREENING_INSUFFICIENT_HISTORY / SCREENING_LOW_LIQUIDITY / SCREENING_OUTSIDE_TOP300.
