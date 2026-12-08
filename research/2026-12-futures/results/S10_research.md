# S10: Trend-following EWMAC đa tốc độ, vol-targeting, buffering (VN30F1M)

Nghiên cứu, không phải khuyến nghị đầu tư. Mọi số liệu là mô phỏng trên dữ liệu lịch sử.

## 1. Tóm tắt
- Kết luận: **TRƯỢT.** PRE Sharpe 0,71 (t NW 1,85, CI95 bootstrap [-0,11; 1,47]) không có ý nghĩa thống kê sau khi tính 15 lần thử. OOS6 Sharpe -1,33 (-169 điểm), OOS3 -0,77 (-55 điểm). Cả 4 biến thể chọn trước (nhanh, chậm, nến 1H, chỉ mua) đều âm ở OOS6.
- Chi phí không phải nguyên nhân: chi phí chỉ khoảng 9% lợi nhuận gộp PRE và gần như không ảnh hưởng OOS. Thua lỗ đến từ thị trường đi ngang và đảo chiều liên tục từ 6 đến 10/2026: vị thế lật từ +1,3 xuống -1,2 rồi lật lại.
- Bằng chứng suy giảm alpha: trên VNINDEX 2001–2026/05, Sharpe gộp của mọi tốc độ giảm dần qua từng giai đoạn. Ở VN, trend nhanh (2/8, 4/16) giảm chậm hơn và còn sống trong mẫu PRE. Trend chậm (32/128, 64/256) đã về 0 hoặc âm từ 2023. Điều này ngược với thị trường phát triển, nơi trend nhanh suy giảm mạnh nhất.

## 2. Nguồn và thực tiễn quỹ
- Carver, R. *Systematic Trading* (2015) và *Advanced Futures Trading Strategies* (2023). Mỗi quy tắc EWMAC so sánh EMA nhanh với EMA chậm có span gấp 4 (2/8 … 64/256), rồi chia cho độ lệch chuẩn giá. Forecast được chuẩn hoá để trung bình |forecast| = 10, cap ±20. Các tốc độ được kết hợp với hệ số đa dạng hoá (FDM). Vị thế = forecast/10 × vol-target / vol công cụ, có buffering ±10%. Giá trị forecast scalar trong AFTS (2:12,1; 4:8,53; 8:5,95; 16:4,1; 32:2,79; 64:1,91) chỉ có qua nguồn thứ cấp: https://www.quantconnect.com/forum/discussion/16001 (chưa kiểm chứng trực tiếp trong sách).
- Carver, blog qoppac (2022-06): bỏ 2 quy tắc nhanh nhất vì chi phí quá cao trên nhiều công cụ. https://qoppac.blogspot.com/2022/06/
- Carver (2025-10), "Is the degradation of trend following…": hiệu suất trend following có vẻ suy giảm qua vài thập kỷ. Trong phần bình luận, ông cho rằng trend nhanh hợp với hàng hoá còn trend chậm hợp với tài sản tài chính. https://qoppac.blogspot.com/2025/10/is-degradation-of-trend-following.html (chỉ đọc được qua đoạn trích tìm kiếm vì trang bị chặn mạng).
- Hurst, Ooi, Pedersen (2017), "A Century of Evidence on Trend-Following Investing", JPM: time-series momentum có lãi ổn định từ 1880, trên 67 thị trường, và làm tốt trong 8/10 khủng hoảng lớn của danh mục 60/40. https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing
- Man AHL (2021-12), "Paid to be Paranoid: Trending, Fast and Slow": kết quả phụ thuộc mạnh vào tốc độ đo trend, và vol cao là thách thức. https://www.man.com/insights/paid-to-be-paranoid-trending-fast-and-slow
- Man AHL (2025-06), "Trend Following and Drawdowns: Is This Time Different?": đường lợi nhuận của một hệ trend nhanh (MA crossover, khoảng 100 thị trường, 1960–2025) cho thấy hiệu quả giảm dần. Bài viết nhận định lợi nhuận của trend ngắn hạn đã biến mất do thị trường hiệu quả hơn. Lợi nhuận trend 12 tháng tính đến 30/04/2025 là -18,6%. https://www.man.com/insights/is-this-time-different (chỉ có đoạn trích).
- Man AHL (2023), "Need for speed": sau chi phí, Sharpe dài hạn của trend nhanh thấp hơn rõ rệt, nhưng trend nhanh bổ trợ tốt hơn trong khủng hoảng. Giả định chi phí: 2%/năm cho nhanh, 1%/năm cho chậm. https://www.man.com/insights/need-for-speed-trend-following
- CTA 2025–2026: SG Trend Index -9,3% đến 04/2025, sau đó hồi mạnh đầu 2026 (tháng 1 +4,7%, tháng 2 +3,9%, lợi nhuận 12 tháng đến 04/2026 +24%). Nguồn thứ cấp TTU: https://www.toptradersunplugged.com/trend-following-performance-report-april-2026/ (chưa đối chiếu với SocGen). Theo CFA Institute (01/2026), khoảng 2/3 rủi ro của SG CTA Trend nằm ở trend trung bình/chậm và 1/3 ở trend nhanh khoảng 20 ngày. https://blogs.cfainstitute.org/investor/2026/01/28/decoding-cta-allocations-by-trend-horizon
- Việt Nam: không tìm thấy nghiên cứu học thuật nào về TSMOM trên VN30F. Có tài liệu cho thấy F1M dẫn dắt chỉ số VN30 trong ngắn hạn (HVNH JEBS 12/2025, chưa kiểm chứng chi tiết).
- Bằng chứng suy giảm tự đo trên VNINDEX dài (`vni_d_long`, chỉ dùng dữ liệu trước 2026-06; Sharpe gộp, không phí, vị thế = forecast/10 chuẩn hoá vol):

| Tốc độ | 2001–06 | 2007–12 | 2013–18/09 | 2018/10–22 | 2023–26/05 |
|---|---|---|---|---|---|
| 2/8 | 3,63 | 2,55 | 1,50 | 1,01 | 1,09 |
| 4/16 | 3,54 | 1,91 | 1,16 | 0,80 | 0,85 |
| 8/32 | 3,23 | 1,31 | 0,96 | 0,58 | 0,55 |
| 16/64 | 2,76 | 0,71 | 0,76 | 0,44 | 0,25 |
| 32/128 | 2,47 | 0,12 | 0,67 | 0,37 | -0,13 |
| 64/256 | 1,96 | -0,32 | 0,74 | -0,15 | -0,67 |

Giai đoạn đầu bị thổi phồng do giá cổ phiếu ít giao dịch (stale prices) và biên độ hẹp tạo tự tương quan giả. Tuy vậy xu hướng giảm vẫn rõ ở mọi tốc độ.

## 3. Chuyển thể cho VN30F1M (cấu hình chính)
- Tín hiệu ngày trên giá đóng cửa (ATC) của chuỗi F1M liên tục đã điều chỉnh, quyết định tại nến 14:45 và khớp ở giá mở phiên sau (`daily_to_bars`). Vị thế giữ qua đêm và qua ngày roll, chịu đủ phí qua đêm và phí roll của harness.
- raw_k = (EMA_f − EMA_4f)/σ_pts, với f ∈ {2,4,8,16,32,64}. σ_pts là độ lệch chuẩn EWMA (span 25) của thay đổi giá ngày, tính bằng điểm.
- Forecast scalar_k được hiệu chỉnh để mean|fc| = 10 trên VNINDEX 2000-07 → 2018-09 (trước khi có dữ liệu futures, nên hoàn toàn là quá khứ): 2:10,22; 4:6,77; 8:4,48; 16:2,95; 32:1,85; 64:1,14. fc_k = clip(raw_k·scalar_k, ±20).
- F = clip(FDM·mean_k fc_k, ±20), với FDM = 1,22 tính từ tương quan forecast trên cùng cửa sổ.
- N* = (F/10)·τ/σ_ann%, τ = 20%/năm; σ_ann% = σ_pts/giá chưa điều chỉnh·√250. Cap N* trong [-2, 2].
- Buffering: chỉ giao dịch khi vị thế hiện tại nằm ngoài [N* − B, N* + B], với B = 0,1·τ/σ_ann%, và chỉ đưa vị thế về mép gần nhất của dải. Không dùng stop: thoát lệnh nhờ chính forecast.
- Biến thể nến 1H (`res="H"`): cùng quy tắc trên nến giờ ghép từ 5 phút (6 nến/ngày), với span = số ngày × 6.

## 4. Chọn tham số (chỉ `dev_eval` trên PRE), trial count = 15

| # | Cấu hình | Sharpe PRE |
|---|---|---|
| 1 | speeds 4–64 (mặc định ban đầu) | 0,58 |
| 2 | speeds 2–64 (đủ bộ Carver) | 0,71 |
| 3 | 16,32,64 | 0,37 |
| 4 | 2,4,8 | 0,82 |
| 5 | 2–64, buffer 0,2 | 0,64 |
| 6 | 2–64, chỉ mua | 0,72 |
| 7 | 2–64, vol span 35 | 0,69 |
| 8 | 2–64, nến 1H | 0,71 |
| 9 | 4–64, nến 1H | 0,54 |
| 10–15 | từng tốc độ riêng 2/4/8/16/32/64 | 0,76 / 0,81 / 0,63 / 0,43 / 0,41 / 0,07 |

Cấu hình chính là bộ đủ 2–64 của Carver. Không chọn bộ 2,4,8 dù Sharpe PRE cao hơn: chênh lệch nhỏ so với nhiễu, và kết hợp đa tốc độ là thiết kế tiên nghiệm của họ chiến lược. Bốn biến thể đã chốt trước khi chạy `vnf.run`: fast_2_4_8, slow_16_32_64, hourly_all_speeds, long_only. Chỉ chạy `vnf.run` một lần.
Deflated Sharpe (ước lượng thô): với 15 lần thử và khoảng 7,6 năm, Sharpe tối đa kỳ vọng dưới giả thuyết không có edge là khoảng 0,6. PRE 0,71 chỉ nhỉnh hơn ngưỡng này, DSR khoảng 0,6, không đạt mức 0,95.

## 5. Kết quả (`vnf.run`, phí 1 tick)

| Cửa sổ | Sharpe | t NW | Điểm | Chi phí | Số lệnh* | Thắng lệnh | Ngày thắng | MaxDD ký quỹ |
|---|---|---|---|---|---|---|---|---|
| PRE | 0,71 | 1,85 | +1152 | 102 | 1088 | 52,8% | 51,3% | -172% |
| OOS6 | -1,33 | -0,99 | -169 | 6,6 | 85 | 54,1% | 50,8% | -63% |
| OOS3 | -0,77 | -0,49 | -55 | 3,7 | 42 | 59,5% | 58,2% | -36% |

*"Lệnh" theo định nghĩa của harness: mỗi lần buffering điều chỉnh vị thế phân số được tính là một lệnh mới, nên số lệnh bị thổi phồng. Thời gian có vị thế khoảng 99%. MaxDD tính trên 1 hợp đồng ký quỹ 20%; vị thế đến 2 hợp đồng nên DD vượt 100%.
- Độ nhạy chi phí (Sharpe PRE/OOS6/OOS3): 0 tick 0,73/-1,31/-0,75; 2 tick 0,69/-1,34/-0,79.
- Lãi lỗ từng tháng OOS (điểm): 06: -29,2; 07: -47,0; 08: -37,7; 09: -43,7; 10: -27,7; 11: +32,5; 12 (đến 07/12): -16,4.
- Sharpe từng năm PRE: 2018 0,47 · 2019 0,07 · 2020 1,83 · 2021 0,65 · 2022 1,03 · 2023 0,40 · 2024 -0,92 · 2025 1,46 · 2026 (đến 05) -1,39.
- Biến thể (Sharpe PRE / OOS6 / OOS3; điểm OOS6): fast_2_4_8 0,82 / -0,14 / -0,42 (-19); slow_16_32_64 0,37 / -2,47 / -0,58 (-232); hourly 0,71 / -1,42 / -0,59 (-251); long_only 0,72 / -2,60 / -2,73 (-149). Trend nhanh ít tệ nhất và trend chậm tệ nhất, khớp với bảng suy giảm ở mục 2.
- Kiểm tra look-ahead: ok = true (6 lần cắt, 3 lần trong OOS).

## 6. Rủi ro và giới hạn
- Chỉ có 1 công cụ, nên không có lợi ích đa dạng hoá xuyên thị trường, vốn là nguồn chính tạo Sharpe khoảng 0,7–1,0 của CTA. Một thị trường đơn lẻ cho Sharpe trend thấp và nhiễu: CI95 PRE đã bao gồm 0.
- Lợi nhuận PRE tập trung vào vài năm có xu hướng mạnh (2020, 2022, 2025); 2024 và 2026 âm. Bản chất là "long volatility of trend" với drawdown dài.
- Khởi động: dữ liệu futures bắt đầu 2018-10, nên EMA 256 phiên chưa ổn định trong 2018–2019.
- Chuỗi điều chỉnh cộng dồn khiến giá đã điều chỉnh khác xa giá thật (2018: 661 so với 921). Vì vậy vol % được tính trên giá chưa điều chỉnh (raw_c), còn tín hiệu dùng chênh lệch điểm, không bị ảnh hưởng bởi phép cộng.
- Forecast scalar được hiệu chỉnh trên VNINDEX (2000–2018), một thị trường có cấu trúc vi mô khác. Tuy vậy mean|F| trên F1M vẫn hợp lý vì vị thế trung bình khoảng 1 hợp đồng.
- Quá khớp: 15 lần thử trên PRE. Cấu hình chính không phải cấu hình có PRE cao nhất.
- Thực thi: tín hiệu ngày, khớp giá mở phiên sau, thanh khoản F1M dư thừa. Vị thế phân số chỉ là mô phỏng; thực tế cần làm tròn hoặc giao dịch nhiều hợp đồng.

## 7. Kết luận: độ "tươi" của edge
- Trend chậm (≥ 16/64) trên VN30/VNINDEX: **đã chết**. Sharpe gộp về 0 hoặc âm từ 2023, và OOS6 -2,5.
- Trend nhanh (2/8, 4/16): **đang suy giảm nhưng chưa chết** trên lịch sử chỉ số (Sharpe gộp khoảng 1 trong 2023–2026/05, so với hơn 3 đầu những năm 2000). Trên F1M sau phí, PRE khoảng 0,8, OOS6 khoảng -0,1. Edge này mỏng và dễ bị giai đoạn đi ngang xoá sạch.
- Bộ kết hợp Carver đầy đủ không đạt tiêu chí đưa vào danh mục. Nếu muốn giữ một thành phần trend làm phân tán cho các chiến lược nội ngày, chỉ nên cân nhắc nhánh nhanh (2,4,8) với tỷ trọng nhỏ, và cần thêm OOS để xác nhận.
