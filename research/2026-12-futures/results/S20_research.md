# S20: Donchian channel / Turtle Trading trên VN30F1M

## 1. Tóm tắt
- Kết luận: **đạt có điều kiện**. Bản Turtle trên nến 1H (kênh 20/10 giờ, pyramiding tối đa 2 đơn vị, sizing theo N) có Sharpe PRE 1,15 (t NW 3,31), OOS6 2,19 (+507 điểm), nhưng OOS3 chỉ 0,14 (+11 điểm). Gần như toàn bộ lãi OOS6 đến từ tháng 6–8/2026.
- Bản ngày kinh điển (System 1 20/10 có bộ lọc, System 2 55/20) yếu trên PRE (Sharpe 0,25–0,48, t < 1,4) và **lỗ ở OOS6**. Ở khung ngày trên VN30F1M, edge Turtle gốc gần như đã chết. Phần còn sống là phiên bản nhanh hơn: kênh khoảng 4 ngày tính bằng nến giờ.
- Phải chọn trong 24 cấu hình, nên Deflated Sharpe ở mức ranh giới (xem mục 6). Khoảng tin cậy 95% của Sharpe OOS6 là [-0,08; 4,38], nghĩa là chưa có ý nghĩa thống kê.

## 2. Nguồn và thực tiễn quỹ
- Luật gốc (Dennis & Eckhardt 1983, do Curtis Faith công bố trong "The Original Turtle Trading Rules" 2003 và "Way of the Turtle" 2007): System 1 vào khi phá đỉnh/đáy 20 ngày, thoát theo 10 ngày, bỏ qua tín hiệu nếu breakout trước là lệnh thắng, có failsafe 55 ngày; System 2 vào 55 ngày, thoát 20 ngày. N = ATR(20), 1 unit = 1% vốn / (N × giá trị điểm), stop 2N, cộng thêm unit mỗi 0,5N, tối đa 4 unit/thị trường. Nguồn: https://www.turtletrader.com/rules ; trendfollowing.com/whitepaper/Trend_Following_2004-11-15.pdf (chưa mở trực tiếp, chưa kiểm chứng nguyên văn).
- Suy giảm sau 1990s: bài "Tuning up the Turtle" của Garner (trích qua kết quả tìm kiếm, chưa đọc bản gốc) cho thấy hệ gốc lãi mạnh giai đoạn 1983–1988 rồi gần như không lãi từ đầu 1990s. Kaufman (bản tóm tắt thứ cấp) ghi nhận S1 nhanh ngừng hiệu quả sớm còn S2 chậm vẫn có lãi. Nguồn tổng hợp: https://learning-ta.pages.dev/learn/turtle-trading , https://blog.syzgroup.com/slow-food-for-thought/wall-streets-turtle-traders (giả thuyết QE sau 2008 chỉ là suy đoán). Luận văn KTH 2022 (Larsson & Lövgren) báo cáo Turtle trên các chỉ số lớn cho kết quả kém; chỉ thấy qua trích dẫn thứ cấp, chưa kiểm chứng.
- Clenow (2013, "Following the Trend"): module xu hướng đơn giản (breakout 50 ngày, lọc bằng MA, stop theo ATR) trên rổ futures đa dạng tái tạo được phần lớn lợi nhuận CTA. Các bảng số liệu chưa kiểm chứng trực tiếp: https://www.prorealcode.com/prorealtime-trading-strategies/following-the-trend/
- Breakout và MA crossover gần như tương đương: theo Graham Capital (2018), mỗi tín hiệu MA crossover có một breakout tương quan khoảng 95%: https://www.cmegroup.com/education/files/speed-of-trend-graham-research-march-2018.pdf . Man AHL coi breakout là tín hiệu phản ứng nhanh, nhị phân, tốn chi phí thực thi hơn: https://www.man.com/insights/need-for-speed-trend-following
- Nền tảng xu hướng dài hạn: Hurst, Ooi & Pedersen (2017), "A Century of Evidence on Trend-Following Investing": https://www.aqr.com/insights/research/journal-article/a-century-of-evidence-on-trend-following-investing
- Bằng chứng gần đây: SG Trend Index giảm 20,4% từ 5/2024 đến 5/2025, mức sụt giảm lớn thứ hai kể từ năm 2000 (Cambridge Associates: https://publishedresearch.cambridgeassociates.com/?p=19140). Cùng giai đoạn, nhóm CTA ngắn hạn chịu lỗ ít hơn hẳn (LPL 2025: https://www.lpl.com/research/blog/a-tale-of-two-ctas.html). Điều này khớp với việc bản 1H tốt hơn bản ngày ở đây.
- Thị trường mới nổi và Việt Nam: không tìm thấy nghiên cứu học thuật về Donchian/Turtle trên VN30F. Chỉ có các script TradingView tự báo cáo kết quả, không đáng tin.

## 3. Chuyển thể cho VN30F1M (`strategies/s20_turtle.py`)
- Nến quyết định 1H gộp từ nến 5 phút, đóng tại 09:55, 10:55, 11:25, 13:55 và nến ATC 14:45 (5 nến/ngày). Quyết định tại giá đóng nến giờ, khớp ở giá mở nến 5 phút kế tiếp. Lệnh quyết định ở ATC khớp vào giá mở phiên sau.
- N = ATR Wilder(20) của nến giờ.
- Vào lệnh: long khi close > max(high của 20 nến giờ trước), short khi close < min(low của 20 nến giờ trước). Không dùng bộ lọc S1.
- Thoát: long thoát khi close < min(low của 10 nến giờ trước), short ngược lại. Stop: close chạm giá vào của unit gần nhất ∓ 2N (kiểm tra theo giá đóng, không đặt lệnh stop trong nến).
- Pyramiding: cộng 1 unit khi giá đi thuận +0,5N so với lần vào gần nhất, tối đa 2 unit; stop dời theo unit mới.
- Sizing: unit = min(1, median lịch sử mở rộng của N/P chia cho N/P hiện tại), với P là giá chưa điều chỉnh. Unit cố định suốt lệnh. Tổng vị thế nằm trong [-2, 2]. Vị thế giữ qua đêm và qua ngày roll (harness đã tính phí roll và phí qua đêm).
- Bản ngày (biến thể) dùng cùng engine trên `data.daily`, map qua `vnf.daily_to_bars` (vào lệnh ở giá mở phiên sau).

## 4. Chọn tham số (chỉ bằng `vnf.dev_eval`, PRE)
Lưới 2 khung (ngày, 1H) × 3 hệ (20/10 có lọc, 20/10 không lọc, 55/20) × max unit {1, 2} × sizing {cố định, vol} = **24 cấu hình (trial count = 24)**. Sharpe PRE:

| Hệ | Ngày: 1u cố định / 1u vol / 2u cố định / 2u vol | 1H: 1u cố định / 1u vol / 2u cố định / 2u vol |
|---|---|---|
| 20/10 có lọc S1 | 0,42 / 0,37 / 0,35 / 0,32 | 0,86 / 0,91 / 0,75 / 0,85 |
| 20/10 không lọc | 0,48 / 0,42 / 0,33 / 0,36 | 1,16 / 1,24 / 1,03 / **1,15** |
| 55/20 | 0,34 / 0,30 / 0,25 / 0,23 | 0,83 / 0,98 / 0,93 / 1,09 |

Cấu hình chốt là 1H 20/10, không lọc, 2 unit, sizing vol. Lý do chọn: đúng tinh thần Turtle có pyramiding, nằm giữa vùng ổn định (mọi cấu hình 1H đều có Sharpe PRE ≥ 0,75), và chỉ có 2 năm PRE âm nhẹ (2024 là -0,02). Cấu hình 1 unit có Sharpe cao hơn một chút (1,24) nhưng bị loại vì không có pyramiding. Bộ lọc "bỏ qua sau lệnh thắng" làm giảm Sharpe ở mọi khung. 4 biến thể được chọn trước khi xem OOS: D_S1 20/10 có lọc, D_S2 55/20, H_S1 20/10 có lọc, H_S2 55/20. Chỉ chạy `vnf.run` một lần.

## 5. Kết quả (chi phí chuẩn: phí + 1 tick)

| Cửa sổ | Sharpe | t NW | Điểm | Số lệnh* | Tỉ lệ thắng | Max DD (ký quỹ) | PF |
|---|---|---|---|---|---|---|---|
| PRE | 1,15 [CI 0,53; 1,75] | 3,31 | +2.587 | 502 | 60% | -135% | 1,74 |
| OOS6 | 2,19 [CI -0,08; 4,38] | 1,62 | +507 | 27 | 70% | -37% | 2,83 |
| OOS3 | 0,14 | 0,07 | +11 | 15 | 60% | -37% | 1,26 |

\*Harness đếm mỗi đoạn có vị thế không đổi là 1 lệnh, nên một lần pyramiding tách thành 2 lệnh. Max DD tính trên tổng lợi nhuận/ký quỹ của 1 hợp đồng; vị thế tối đa 2 hợp đồng nên con số lớn hơn 100%. Phơi nhiễm khoảng 70% thời gian.

- Độ nhạy chi phí: 0 tick cho Sharpe PRE / OOS6 / OOS3 là 1,19 / 2,23 / 0,18; 2 tick cho 1,10 / 2,16 / 0,10. Chiến lược ít nhạy với chi phí (chi phí PRE 234 điểm so với lãi gộp khoảng 2.820 điểm).
- Lãi lỗ OOS theo tháng (điểm): 06: +109; 07: +292; 08: +95; 09: -127; 10: +114; 11: +77; 12 (đến 7/12): -52.
- Sharpe từng năm PRE: 2018 0,23; 2019 0,71; 2020 2,84; 2021 0,67; 2022 0,74; 2023 1,28; 2024 -0,02; 2025 1,51; 2026 (đến tháng 5) 0,56.
- Biến thể (Sharpe PRE / OOS6 / OOS3, điểm OOS6): D_S1 20/10 có lọc 0,35 / -0,75 / -0,10 (-174 điểm); D_S2 55/20 0,25 / -0,86 / 0,55 (-126 điểm); H_S1 có lọc 0,85 / 2,15 / 0,53 (+416 điểm); H_S2 55/20 1,09 / 0,75 / -0,26 (+150 điểm).
- Lookahead: ok = true (6 điểm cắt, 3 trong OOS, không có sai lệch).

## 6. Rủi ro và giới hạn
- Quá khớp: 24 cấu hình có tương quan cao. Kỳ vọng Sharpe lớn nhất của 24 chiến lược nhiễu độc lập trong khoảng 7,6 năm xấp xỉ sqrt(2 ln 24)/sqrt(7,6) ≈ 0,9/năm. Vì các trial tương quan, ngưỡng thực tế thấp hơn, nhưng Sharpe PRE 1,15 chỉ vượt ngưỡng ở mức vừa phải. DSR ước tính khoảng 0,7–0,9, chưa phải bằng chứng mạnh.
- Lãi tập trung: năm 2020 (Covid V-shape) đóng góp lớn trong PRE. OOS6 dựa vào đợt xu hướng tháng 6–8/2026; từ tháng 9 kết quả gần hòa vốn (OOS3 có t ≈ 0).
- Thực thi: stop và breakout kiểm tra theo giá đóng nến giờ, khớp ở giá mở nến 5 phút sau, nên kém hơn lệnh stop thật trong nến khi biến động mạnh. Không mô phỏng việc chạm trần/sàn ±7% hay thiếu thanh khoản. Giữ qua đêm chịu gap. Giá trị điều chỉnh liên tục (back-adjusted) có thể làm lệch nhẹ kênh quanh ngày roll.
- Dữ liệu chỉ có OHLCV của một tài sản. Turtle gốc dựa vào đa dạng hóa trên khoảng 20 thị trường; trên một thị trường duy nhất, rủi ro chuỗi lỗ dài (như năm 2024) cao hơn nhiều.
- Không nghi vấn lỗi harness. Chỉ lưu ý rằng cách đếm "trades" theo đoạn q không đổi làm tăng số lệnh khi có pyramiding hoặc sizing phân số.

## 7. Kết luận và độ "tươi" của edge
- Turtle khung ngày (20/10, 55/20): **đã chết** trên VN30F1M. PRE yếu và không có ý nghĩa, OOS6 lỗ. Điều này khớp với bằng chứng suy giảm từ sau 1990s và với giai đoạn khó khăn của CTA trung hạn trong 2024–2025.
- Donchian trên nến 1H (kênh khoảng 4 ngày): **còn sống nhưng đang suy giảm hoặc chập chờn**. Edge bền trên PRE (8/9 năm dương) và OOS6 mạnh, nhưng OOS3 về gần 0. Phù hợp làm thành phần trend ngắn hạn trong danh mục với tỷ trọng nhỏ. Cần theo dõi thêm 3–6 tháng trước khi tăng vốn.
