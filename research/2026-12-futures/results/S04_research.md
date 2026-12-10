# S04 — ORB thế hệ 2023–2024 (range 5/15/30, RVOL, stop theo ATR) trên VN30F1M

## 1. Tóm tắt
- Kết luận: **có điều kiện**. Cấu hình chốt (ORB15, stop 0,2×ATR14 ngày, mục tiêu 5R, thoát cuối phiên) có PRE Sharpe 1,69 (t NW 4,76), OOS6 1,69 (+161,6 điểm, 130 lệnh), OOS3 3,03. Edge ORB trên VN30F1M vẫn còn, nhưng OOS6 chưa có ý nghĩa thống kê (t 1,19).
- Các cải tiến 2023–2024 **không thêm giá trị so với baseline S00** (ORB15 stop cạnh đối diện). Trên PRE, cấu hình tốt nhất chỉ hơn baseline 0,07 Sharpe, nằm trong nhiễu khi đã thử 24 cấu hình. Trên OOS6, baseline lại tốt hơn (2,29 so với 1,69).
- Bộ lọc relative volume ("stocks in play") **làm xấu đi** trên PRE (Sharpe giảm từ 1,64 xuống 0,80 với RVOL ≥ 1). Ngày mở cửa có khối lượng cao trên VN30F1M breakout kém hơn. Stop 10% ATR như bài gốc quá chặt so với tick và chi phí của VN30F1M.

## 2. Nguồn và thực tiễn
- Zarattini & Aziz (2023, sửa 2025), "Can Day Trading Really Be Profitable?", SSRN 4416622, https://papers.ssrn.com/abstract=4416622. ORB 5 phút trên QQQ 2016–2023: theo chiều nến 5 phút đầu, stop 10% ATR(14), thoát cuối ngày, sizing theo rủi ro 1% vốn. Theo tóm tắt thứ cấp: CAGR 33% so với 15% của buy & hold, giả định trượt giá 0 (chưa kiểm chứng trên bản gốc).
- Zarattini, Barbon & Aziz (2024), "A Profitable Day Trading Strategy For The U.S. Equity Market", SSRN 4729284 / SFI RP 24-98. ORB 5 phút trên cổ phiếu "in play": RVOL khung mở cửa ≥ 100% trung bình 14 ngày, lấy top 20 theo RVOL. Bài báo ghi Sharpe 2,81 cho 2016–2023. QuantConnect tái lập được Sharpe khoảng 2,4 (https://www.quantconnect.com/research/18444/opening-range-breakout-for-stocks-in-play/, không mở được trang để kiểm chứng). Lưu ý: đây là bộ lọc **chéo giữa các cổ phiếu**, áp lên 1 hợp đồng chỉ số thì chỉ còn là bộ lọc theo thời gian.
- Tsai và cộng sự (2019), IEEE Access, DOI 10.1109/ACCESS.2019.2899177. Timely ORB trên DJIA, S&P, NASDAQ, HSI, TAIEX futures giai đoạn 2003–2013: probe sớm cho lợi nhuận cao hơn. Nghiên cứu Taiwan futures 2007–2018 cho thấy mục tiêu lợi nhuận làm giảm hiệu quả, còn stop thì giúp (theo tóm tắt, chưa kiểm chứng).
- Bằng chứng alpha decay trên index futures:
  - Mesfin (2026), arXiv 2605.04004, https://arxiv.org/abs/2605.04004. Kiểm định walk-forward 14 họ tín hiệu OHLCV nội ngày trên MNQ 2021–2025: ORB long không qua kiểm định (t 0,88, không ổn định qua các năm), phần lớn edge thô nhỏ hơn chi phí.
  - Blog MQL5 (2026), "ORB paper replicated on five indices: gross reproduced, net zero" (https://www.mql5.com/en/blogs/post/776235, không truy cập được, chỉ đọc tiêu đề và tóm tắt tìm kiếm).
  - Bài trên diễn đàn QuantConnect (2026): ORB NQ đăng ký trước, giao dịch lệnh thật, trượt ngoài mẫu (giai thoại, chưa kiểm chứng).
  - Kết luận: trên index futures Mỹ thanh khoản cao, ORB đã gần như hết edge sau chi phí. Thị trường nhỏ lẻ chiếm đa số như VN có thể còn edge.
- Thực tiễn quỹ: không tìm được whitepaper của CTA hoặc quỹ lớn dùng ORB thuần. Đây chủ yếu là chiến lược của prop trader và nhà giao dịch nhỏ lẻ (Concretum/BBT). Các CTA dùng intraday momentum kiểu Gao-Han-Li-Zhou ở dạng khác (chưa kiểm chứng trong phiên này).
- Giới hạn: mạng phiên làm việc chặn mql5, cxoadvisory và quantconnect, nên các nguồn trên chỉ dựa vào tóm tắt tìm kiếm.

## 3. Quy tắc chuyển thể (cấu hình chốt)
- Opening range (OR): 3 nến 5 phút 09:00–09:15. hi và lo là đỉnh và đáy của OR.
- Vào lệnh: tại nến đầu tiên từ 09:15 đến 14:15 có giá đóng > hi thì mua 1 hợp đồng, < lo thì bán 1 hợp đồng. Khớp ở giá mở nến kế tiếp. Tối đa 1 lệnh mỗi ngày.
- Stop: giá đóng nến vào lệnh ∓ 0,2 × ATR14. ATR14 là trung bình 14 phiên của true range ngày VN30F1M, tính đến phiên trước. Stop được kích hoạt khi high/low của nến chạm, thoát ở giá mở nến sau.
- Mục tiêu: chốt lời ở 5R, với R là khoảng cách đến stop.
- Thoát cuối phiên: vị thế mục tiêu về 0 từ nến 14:20, khớp 14:25. Không giữ qua đêm, không chịu rủi ro roll.
- Sizing: cố định 1 hợp đồng.
- Bộ lọc RVOL có trong code (khối lượng OR / trung bình OR 14 phiên trước) nhưng tắt trong cấu hình chốt.

## 4. Chọn tham số (chỉ `dev_eval`, PRE)
Trial count = **24 cấu hình khác nhau**. Trong đó có 1 lần tái tạo S00 cho kết quả trùng khớp tuyệt đối.

| Nhóm | Cấu hình | PRE Sharpe |
|---|---|---|
| Stop cạnh đối diện | range 5 / 15 (=S00) / 30 | 1,60 / 1,62 / 1,64 |
| Stop ATR, range 5 | k = 0,05 / 0,1 / 0,2 / 0,35 | 0,92 / 1,31 / 1,33 / 1,30 |
| Stop ATR, range 15 | k = 0,05 / 0,1 / 0,2 / 0,35 | 1,03 / 1,44 / 1,64 / 1,59 |
| Stop ATR, range 30 | k = 0,05 / 0,1 / 0,2 / 0,35 | 1,12 / 1,45 / 1,54 / 1,51 |
| RVOL ≥ 1,0 / 1,5 | ORB15 stop cạnh đối diện | 0,68 / 0,28 |
| RVOL ≥ 1,0 / 1,5 | ORB15 stop ATR 0,2 | 0,80 / 0,24 |
| RVOL ≥ 1,0 / 1,5 | ORB5 stop cạnh đối diện | 1,08 / 0,66 |
| Mục tiêu | ORB15 ATR 0,2, 2R / 5R | 1,05 / **1,69** |
| Stop chặt hơn | min(ATR 0,2, cạnh đối diện) | 1,66 |

- Chọn cấu hình 5R vì Sharpe PRE cao nhất, drawdown thấp (-56% so với -82% của S00) và mọi năm PRE đều dương.
- 4 biến thể chọn trước khi xem OOS: bản sao S00, cấu hình bám sát bài gốc (ORB5, stop 0,1 ATR), ORB15 ATR 0,2 + RVOL ≥ 1, và stop chặt hơn.
- Deflated Sharpe (N = 24, độ lệch chuẩn Sharpe giữa các thử nghiệm, skew/kurtosis PRE): SR0 ≈ 0,86 năm hoá, DSR ≈ 0,99. Cảnh báo: các thử nghiệm tương quan cao nên ước lượng này chỉ là thô.

## 5. Kết quả (`vnf.run`, chi phí 1 tick)

| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Tỉ lệ thắng | Max DD (ký quỹ) | Lãi TB/lệnh |
|---|---|---|---|---|---|---|---|
| PRE | 1,69 (CI95 1,13–2,22) | 4,76 | 1820,1 | 1865 | 36,8% | -56,2% | 0,98 |
| OOS6 | 1,69 (CI95 -0,87–4,05) | 1,19 | 161,6 | 130 | 35,4% | -32,6% | 1,24 |
| OOS3 | 3,03 | 1,79 | 142,0 | 66 | 40,9% | -9,4% | 2,15 |

Độ nhạy chi phí (Sharpe):

| Chi phí | PRE | OOS6 | OOS3 |
|---|---|---|---|
| 0 tick | 2,06 | 1,97 | 3,32 |
| 1 tick | 1,69 | 1,69 | 3,03 |
| 2 tick | 1,33 | 1,42 | 2,74 |

Lãi lỗ OOS theo tháng (điểm): 06: -1,5 · 07: +110,2 · 08: -89,1 · 09: +77,7 · 10: +17,1 · 11: +53,2 · 12 (đến 07/12): -6,1.

Sharpe từng năm PRE: 2018 2,28 · 2019 1,91 · 2020 1,40 · 2021 2,96 · 2022 1,92 · 2023 1,59 · 2024 0,98 · 2025 1,64 · 2026 (đến tháng 5) 0,99.
- Theo giai đoạn: 2018–2022 Sharpe 1,91; 2023–05/2026 Sharpe 1,38; OOS6 Sharpe 1,68.
- Baseline S00 cũng suy giảm tương tự: năm 2018 4,5, các năm 2023–2026 từ 0,5 đến 2,3.

Biến thể (OOS6 xem sau khi chốt, không dùng để chọn lại):

| Biến thể | PRE SR | OOS6 SR | Điểm OOS6 | OOS3 SR |
|---|---|---|---|---|
| S00 (ORB15 stop cạnh đối diện) | 1,62 | 2,29 | 257,9 | 3,31 |
| Bài gốc (ORB5, stop 0,1 ATR) | 1,31 | 1,92 | 162,2 | 3,57 |
| ORB15 ATR 0,2 + RVOL ≥ 1 | 0,80 | 2,82 | 207,6 (58 lệnh) | 3,22 |
| Stop chặt hơn (min ATR, cạnh OR) | 1,66 | 2,13 | 218,7 | 3,50 |

- Lookahead: lần chạy đầu `ok = false` do lỗi code. ATR của phiên D được lấy qua `atr.shift(1).get(D)`, nhưng khi dữ liệu bị cắt giữa phiên D thì `data.daily` bỏ phiên D, nên giá trị là NaN và chiến lược bỏ lệnh. Lỗi này làm bản cắt thận trọng hơn bản đầy đủ, không phải rò rỉ dữ liệu tương lai. Đã sửa bằng `atr.reindex(sessions).shift(1)` và chạy lại: **lookahead ok = true**. Kết quả PRE và OOS không đổi vì `dev_eval` cắt ở nến ATC. Cả hai lần chạy đều có trong `run_log.jsonl`.

## 6. Rủi ro và giới hạn
- Mình đã thấy dòng OOS6 Sharpe của S00 (2,29) trong `run_log.jsonl` trước khi chốt. Việc này không ảnh hưởng lựa chọn, vì mọi so sánh chọn cấu hình chỉ dùng PRE.
- OOS 6 tháng chỉ có 130 lệnh, CI95 của Sharpe chứa 0. Lãi OOS tập trung vào tháng 7 và tháng 9, trong khi tháng 8 lỗ -89 điểm.
- Chỉ có dữ liệu OHLCV 5 phút: không biết thứ tự high/low trong nến, stop và mục tiêu khớp ở giá mở nến sau (có thể trượt giá xấu hơn khi thị trường gap). Không mô phỏng hàng chờ hay độ sâu sổ lệnh lúc 09:15.
- Khác biệt giữa các biến thể ORB nhỏ hơn nhiễu. Chọn "cấu hình tốt nhất PRE" trong 24 thử nghiệm có thiên lệch chọn lọc. Thực chất S04 ≈ S00.
- Bộ lọc RVOL trên chỉ số khác bản chất với bộ lọc chéo cổ phiếu trong bài 2024. Trên PRE, nhóm RVOL thấp có lãi trung bình mỗi lệnh khoảng 1,3 điểm, so với 0,8 điểm của nhóm RVOL cao. Mình không đảo bộ lọc vì không có lý thuyết hỗ trợ và sẽ là khai thác dữ liệu.
- Rủi ro cấu trúc: hệ thống KRX, thay đổi tỉ trọng nhà đầu tư tổ chức hoặc nước ngoài, và crowding ORB trong cộng đồng nhỏ lẻ VN.

## 7. Kết luận: độ "tươi" của edge
- Edge ORB trên VN30F1M **còn sống nhưng đang suy giảm**: Sharpe khoảng 1,9 giai đoạn 2018–2022, khoảng 1,4 giai đoạn 2023–2026, và OOS6 khoảng 1,7. Sau chi phí 2 tick vẫn dương.
- Ở thị trường Mỹ, các bản tái lập 2024–2026 cho thấy ORB index futures gần như chết sau chi phí. VN còn edge, phù hợp với đặc điểm dòng tiền nhỏ lẻ chiếm đa số.
- Các cải tiến 2023–2024 (stop theo ATR, mục tiêu theo R, lọc RVOL) không chứng minh được giá trị gia tăng so với ORB15 cổ điển. Khuyến nghị giữ S00 làm cấu hình gốc. Nếu dùng S04 thì chỉ nên xem là biến thể giảm drawdown (DD PRE -56% so với -82%), không phải nguồn alpha mới.
