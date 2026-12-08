# S01: Intraday momentum "noise area" trên VN30F1M

Nghiên cứu, không phải khuyến nghị đầu tư. Mọi kết quả là mô phỏng trên dữ liệu lịch sử.

## 1. Tóm tắt
- Kết luận: **TRƯỢT**. PRE rất mạnh (Sharpe 1,94; t NW 5,8; 1.502 lệnh). Ngoài mẫu thì âm: OOS6 Sharpe −0,40 (−46 điểm, 116 lệnh), OOS3 Sharpe −0,22.
- Edge đã suy giảm từ trước OOS. Sharpe theo năm: 2022 là 3,7; 2023 là 1,2; 2024 là 0,7; 2025 là 1,6; 5 tháng đầu 2026 là −0,6. OOS tiếp tục xu hướng đó.
- Kết quả không phụ thuộc tham số. Cả 4 biến thể chọn trước (bước 15/60 phút, 1 hợp đồng cố định, thoát 14:25 thay ATC) đều có OOS6 Sharpe trong khoảng −0,7 đến +0,1.

## 2. Nguồn và thực tiễn
- Bài gốc: Zarattini, Aziz & Barbon (2024). "Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)". SSRN 4824172, SFI Research Paper 24-97, bản sửa tháng 2/2025.
  - https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4824172
  - https://ideas.repec.org/p/chf/rpseri/rp2497.html
  - Kết quả tác giả báo cáo cho SPY 2007–2024: lợi nhuận năm 19,6% sau phí, Sharpe 1,33.
  - Slide của chính tác giả (bearbulltraders.com, 2024) báo cáo QQQ Sharpe 2,03 (https://bearbulltraders.com/wp-content/uploads/2024/08/Money_Show_Final.pdf). Con số này chưa được bên thứ ba kiểm chứng.
  - Chi tiết quy tắc (σ = trung bình |move từ giá mở| cùng giờ trong 14 ngày; biên neo theo max/min(Open, PrevClose); quyết định mỗi HH:00/HH:30; trailing stop max(UB, VWAP); vol-target theo biến động ngày 14 phiên, đòn bẩy tối đa 4) lấy từ tóm tắt và slide. Không tải được PDF đầy đủ vì máy chủ alexandria.unisg.ch bị chặn mạng, nên phần này **chưa kiểm chứng trên toàn văn**.
- Bản kế tiếp: Maróy (2025), "Improvements to Intraday Momentum Strategies Using Parameter Optimization and Different Exit Strategies", SSRN 5095349.
  - Tối ưu toàn bộ tham số cùng các kiểu thoát VWAP/Ladder; báo cáo Sharpe > 3.
  - Nguồn đọc được chỉ là tóm tắt trên diễn đàn (https://forums.bearbulltraders.com/topic/4002-...). Đây là tối ưu in-sample, rủi ro quá khớp cao.
- Phản biện và kiểm định độc lập:
  - Mesfin (2026), arXiv 2605.04004 (https://arxiv.org/abs/2605.04004). Thử 14 họ tín hiệu momentum nội ngày OHLCV trên MNQ 2021–2025, walk-forward. Không họ nào qua được tiêu chí sau ma sát: phần lớn có lãi gộp nhỏ hơn chi phí.
  - Một bản tái lập ORB của Zarattini-Aziz trên 5 chỉ số (blog MQL5, https://www.mql5.com/en/blogs/post/776235, chưa kiểm chứng): lãi gộp tái lập được, nhưng ròng ≈ 0 trong 2021–2026.
- Cơ chế và crowding:
  - Baltussen, Da, Lammers & Martens (JFE 2021) giải thích momentum nội ngày trên hơn 60 hợp đồng futures bằng hedging gamma âm (https://www3.nd.edu/~zda/intramom.pdf).
  - 0DTE chiếm trên 60% khối lượng quyền chọn SPX vào một số tháng năm 2025. Hedging của dealer có thể khuếch đại hoặc triệt tiêu xu hướng tuỳ dấu gamma (risk.net 2025, https://www.risk.net/markets/7960641/traders-dredge-0dte-data-for-intraday-gamma-insights).
  - Chưa tìm thấy nghiên cứu học thuật đo trực tiếp crowding của chiến lược noise area. Kể từ năm 2024 có nhiều script mã nguồn mở trên TradingView, nên quy tắc này đã phổ biến rộng.
- Việt Nam: một bài trên VNU Journal (2025, VNINDEX 1 phút, 2022–2025) báo cáo momentum nội ngày mạnh, giải thích bằng thông tin lan toả chậm và thanh khoản (https://jeb.ueb.edu.vn/index.php/jeb/article/download/395/295/2162). Chưa có nghiên cứu cho VN30F.
- Thực tiễn quỹ: không tìm thấy whitepaper của quỹ lớn công bố chiến lược này. Phía CTA/HFT, intraday momentum trên index futures là chiến lược phổ biến, nhưng thông tin tham số không công khai (chưa kiểm chứng).

## 3. Chuyển thể cho VN30F1M (`strategies/s01_noise_area.py`)
- Giá mở O = giá mở nến 09:00 (giá thô, sau ATO). PrevClose = giá ATC phiên trước (thô).
- Biên độ nhiễu tại nhãn nến t: σ_t = trung bình 14 phiên đã hoàn tất trước đó của |c_t/O − 1|, tính cùng nhãn giờ.
  - UB = max(O, PrevClose)·(1+σ_t); LB = min(O, PrevClose)·(1−σ_t).
- Mốc quyết định là đóng nến tại 09:30, 10:00, 10:30, 11:00, 11:30 (đóng nến 11:25), 13:30, 14:00. Đồng hồ đếm lại từ 13:00 sau nghỉ trưa.
  - Vào long nếu c > max(UB, VWAP); vào short nếu c < min(LB, VWAP).
  - Đang long thì thoát khi c < max(UB, VWAP), đang short thì thoát khi c > min(LB, VWAP). Chỉ kiểm tra tại các mốc quyết định, như bài gốc.
  - VWAP tính lũy kế từ 09:00 bằng giá điển hình (h+l+c)/3.
- Đóng vị thế bằng quyết định ở đóng nến 14:25, khớp tại giá ATC. Không giữ qua đêm.
- Sizing: vị thế = min(2, 1,2% / σ_ngày). σ_ngày là độ lệch chuẩn lợi nhuận ATC→ATC của 14 phiên trước. Vị thế phân số được phép.

## 4. Chọn tham số (chỉ `dev_eval`, PRE)
- **Trial count = 24 lần đánh giá.**
  - Lượt 1 (13 lần, gồm mặc định): mult ∈ {1,0; 1,5}, bước ∈ {15, 30, 60}, VWAP bật/tắt. Lượt này có lỗi: tín hiệu vào lệnh ghi đè stop VWAP, nên cờ VWAP không có tác dụng. Đã sửa để điều kiện vào lệnh cũng đòi vượt VWAP.
  - Lượt 2 (11 lần): mult ∈ {0,75; 1; 1,5}, bước ∈ {15, 30, 60}, stop kiểm tra mỗi nến, không vol-target, thoát 14:20 thay ATC, lookback 20.
- Kết quả PRE là một vùng phẳng: Sharpe 1,7–2,0 cho mọi cấu hình mult ≤ 1 (cao nhất 2,03). Mult 1,5 cho 1,7.
- Chốt **tham số mặc định của bài gốc** (14 ngày, mult 1, bước 30 phút), không lấy cấu hình PRE tốt nhất, để giảm quá khớp.
- Bốn biến thể được chọn trước khi xem OOS.
- Deflated Sharpe: với 24 lần thử và SR năm 1,94 trên 7,6 năm, PRE vẫn có ý nghĩa thống kê. SR kỳ vọng của cấu hình tốt nhất trong 24 lần thử với SR thật = 0 là khoảng 0,8 (ước lượng thô).

## 5. Kết quả (`vnf.run`, phí 1 tick)
| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Tỉ lệ thắng | Max DD (ký quỹ) | PF |
|---|---|---|---|---|---|---|---|
| PRE | 1,94 (CI95 1,41–2,48) | 5,82 | +2.111 | 1.502 | 36,5% | −41,7% | 1,55 |
| OOS6 | −0,40 (CI95 −2,89–1,54) | −0,35 | −46,0 | 116 | 35,3% | −24,9% | 0,93 |
| OOS3 | −0,22 | −0,12 | −11,4 | 60 | 38,3% | −24,9% | 0,96 |

- Phơi nhiễm khoảng 24–28% số nến. Lãi trung bình mỗi lệnh ở PRE là +1,4 điểm, ở OOS6 là −0,4 điểm.
- Độ nhạy chi phí (Sharpe):

| Chi phí | PRE | OOS6 | OOS3 |
|---|---|---|---|
| 0 tick | 2,29 | −0,14 | +0,04 |
| 2 tick | 1,60 | −0,66 | −0,49 |

- Lãi/lỗ theo tháng trong OOS (điểm):

| 2026-06 | 07 | 08 | 09 | 10 | 11 | 12 (6 phiên) |
|---|---|---|---|---|---|---|
| −53,6 | +16,1 | +2,9 | +2,9 | +14,9 | +30,7 | −59,9 |

- Sharpe từng năm PRE: 2018 (từ tháng 10) 0,20 · 2019 1,65 · 2020 2,93 · 2021 2,44 · 2022 3,71 · 2023 1,17 · 2024 0,68 · 2025 1,58 · 2026 (tháng 1–5) −0,64.
- Biến thể (Sharpe PRE / OOS6 / OOS3):

| Biến thể | PRE | OOS6 | OOS3 |
|---|---|---|---|
| Bước 60 phút | 2,01 | 0,06 | −0,73 |
| Bước 15 phút | 1,94 | −0,45 | −0,95 |
| 1 hợp đồng, không vol-target | 1,85 | −0,72 | −0,69 |
| Thoát 14:25 thay ATC | 1,67 | 0,11 | −0,17 |

- Kiểm tra look-ahead: ok = true (6 điểm cắt, 3 điểm trong OOS).

## 6. Rủi ro và giới hạn
- Dữ liệu chỉ có OHLCV 5 phút. VWAP là xấp xỉ bằng giá điển hình nhân khối lượng nến.
- Giá 09:00 là giá sau ATO, có thể lệch so với lệnh thực đặt ngay lúc mở cửa.
- Khớp tại giá ATC được giả định không trượt thêm. Biến thể thoát 14:25 cho thấy ATC đóng góp khoảng 0,3 Sharpe ở PRE, nghĩa là có một phần tác động từ phiên ATC.
- Chuỗi giá điều chỉnh ngược. σ được tính trên giá thô nên không bị méo bởi điều chỉnh.
- PRE bị chi phối bởi giai đoạn 2020–2022 có biến động cao và dòng tiền nhỏ lẻ bùng nổ. Hiệu quả theo chế độ thị trường không đồng đều.
- Rủi ro quá khớp thấp: tham số mặc định, vùng PRE phẳng. Tuy vậy, OOS chỉ 132 phiên nên khoảng tin cậy rất rộng. Không thể bác bỏ SR thật ≈ 0,5 nhưng cũng không ủng hộ triển khai.
- Nghi vấn harness/dữ liệu: không phát hiện lỗi.

## 7. Kết luận: độ "tươi" của edge
**Đang suy giảm, gần như đã chết ở dạng nguyên bản.**
- Từ 2023 Sharpe giảm còn khoảng 0,7–1,6. Từ 2026 thì âm cả trong PRE lẫn OOS.
- Lãi gộp ngoài mẫu xấp xỉ 0 (0 tick: OOS6 Sharpe −0,14), nên vấn đề không nằm ở chi phí: tín hiệu đã mất.
- Phù hợp với bằng chứng quốc tế: momentum nội ngày trên index futures phổ biến, quy tắc công khai từ 2024, và các kiểm định độc lập 2025–2026 cho lãi ròng ≈ 0.
- Không đề xuất triển khai. Có thể giữ làm thành phần theo chế độ biến động cao (2020–2022), nhưng việc này cần kiểm định riêng.
