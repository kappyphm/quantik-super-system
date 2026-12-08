# S12 — Lan truyền tín hiệu Mỹ → VN30F1M (lead-lag xuyên thị trường)

Nghiên cứu, không phải khuyến nghị đầu tư. Kết quả là mô phỏng trên dữ liệu lịch sử.

## 1. Tóm tắt
- Kết luận: **có điều kiện**. Tín hiệu rủi ro qua đêm của Mỹ (đo bằng −Δlog VIX vì không tải được S&P 500) giải thích mạnh gap mở cửa VN30F1M (tương quan 0,41 trên PRE) nhưng phần này đã nằm trong giá ở 09:00, không giao dịch được. Phần còn khai thác được là **phần lan truyền trễ sang phiên kế tiếp**: tín hiệu sáng ngày T dự báo lợi nhuận đóng cửa T → đóng cửa T+1 (t ≈ 3,7 khi kiểm soát lợi nhuận VN ngày T).
- Cấu hình chốt: PRE Sharpe 0,68 (t NW 1,92, CI95 −0,02…1,43), OOS6 Sharpe 2,41 (+300 điểm, 58 lệnh), OOS3 1,43. Lookahead OK.
- Yếu điểm: PRE chỉ biên giới có ý nghĩa, 14 lần thử, OOS chỉ 132 phiên (t NW OOS6 1,95). Không có dữ liệu châu Á (Nikkei/KOSPI/HSI/A50) và không có S&P 500 trực tiếp.

## 2. Nguồn và thực tiễn
- Rapach, Strauss & Zhou (2013), "International Stock Return Predictability: What Is the Role of the United States?", Journal of Finance 68(4):1633–1662, https://doi.org/10.1111/jofi.12041 — lợi nhuận trễ của Mỹ dự báo lợi nhuận các thị trường khác (tháng), phù hợp giả thuyết thông tin khuếch tán chậm.
- Eun & Shim (1989), JFQA 24(2) "International Transmission of Stock Market Movements"; Becker, Finnerty & Gupta (1990), Journal of Finance 45(4) "The Intertemporal Relation between the U.S. and Japanese Stock Markets"; Hamao, Masulis & Ng (1990), RFS 3(2) — cú sốc Mỹ truyền sang phiên mở cửa châu Á kế tiếp; ở thị trường phát triển phần lớn hấp thụ ngay khi mở cửa. (Trích dẫn theo hiểu biết, chưa mở lại URL trong phiên này.)
- Thực tiễn quỹ: tín hiệu "global lead" thường dùng trong mô hình nowcast/khớp giá mở cửa và điều chỉnh fair value hợp đồng tương lai châu Á theo ES qua đêm; whitepaper cụ thể của AQR/Man về VN: **chưa kiểm chứng**.
- Alpha decay: với thị trường phát triển, lead-lag ngày gần như biến mất (giá mở cửa hấp thụ ES qua đêm, futures châu Á giao dịch phiên đêm). Bằng chứng định lượng 2022–2026 cho ASEAN/VN: **chưa kiểm chứng** (không tìm thêm do giới hạn hạn mức). Dữ liệu PRE của chính chúng tôi: phản ứng trong ngày sau 09:05 đảo chiều nhẹ 2018–2020 rồi ≈0 từ 2021 (đã chết); phần trễ sang ngày T+1 vẫn dương ở 6/8 năm.

## 3. Dữ liệu ngoài và căn chỉnh thời gian
- Đã thử: Yahoo chart API, stooq CSV, FRED SP500, MSN, Nasdaq, Investing… đều bị proxy chặn (403 / không kết nối). DNSE không có chỉ số nước ngoài (mã NDX/VIX trên DNSE là cổ phiếu VN).
- Dùng được: CBOE VIX ngày (1990 → 2026-12-04) qua `https://raw.githubusercontent.com/datasets/finance-vix/main/data/vix-daily.csv` (dataset tự cập nhật từ CBOE). Lưu tại `/tmp/claude-0/s/056851791734/scratchpad/data/ext_VIX_1D.csv`.
- Proxy: s = −Δlog(VIX close) ≈ lợi nhuận S&P 500 cùng phiên (tương quan lịch sử khoảng −0,7 đến −0,8, nhận định chung, không đo trong phiên này).
- VIX đóng cửa ngày Mỹ D (16:15 ET) gán thời điểm có sẵn = D + 1 ngày 05:00 giờ VN (sau giờ đóng cửa Mỹ ở cả giờ mùa hè/đông). Tín hiệu phiên T = tổng s của các dòng có sẵn trong (ATC phiên VN trước, 09:00 ngày T]; Mỹ nghỉ → 0. Bên trong `positions()` cắt dữ liệu ngoài theo `data.bars.index[-1]`.
- Không dùng Nikkei/KOSPI: không có nguồn, và giá mở cửa trước 09:00 cũng không có nội ngày.

## 4. Quy tắc trên VN30F1M (cấu hình chốt)
- zs_T = s_T / std mở rộng(s) ; zr_T = r_T / std mở rộng(r), r_T = lợi nhuận đóng cửa VN30F1M ngày T; cần ≥120 phiên lịch sử.
- z_T = zs_T − 0,5·zr_T (phần tin Mỹ chưa được VN phản ánh trong ngày T).
- Vị thế = sign(z_T) × 1 hợp đồng nếu |z_T| > 0,5, ngược lại 0. Quyết định tại ATC 14:45 ngày T (`daily_to_bars`), khớp giá mở nến đầu T+1, giữ đến ATC T+1. Không stop. Không tránh ngày roll (chịu phí roll của harness).
- Phơi nhiễm ≈ 48–58% số phiên.

## 5. Chọn tham số (chỉ `dev_eval`, PRE)
- Khám phá thống kê trên PRE (≈6 phép thử): tương quan s với gap, với 09:05→14:15, buổi sáng, giờ đầu, phần dư gap, ngưỡng |s| cho đảo chiều trong ngày; với lợi nhuận T+1. Chỉ lag T+1 còn ổn định sau 2021.
- Lưới dev_eval 8 cấu hình (mode sign/lin × k_ret {0; 0,5} × thr {0; 0,5; 1}):

| cấu hình | SR PRE | t NW |
|---|---|---|
| sign k0 thr0 | 0,35 | 0,95 |
| sign k0 thr0,5 | 0,61 | 1,81 |
| sign k0 thr1 | 0,32 | 0,96 |
| sign k0,5 thr0 | 0,36 | 0,99 |
| **sign k0,5 thr0,5** | **0,68** | **1,92** |
| lin k0 thr0 | 0,55 | 1,68 |
| lin k0,5 thr0 | 0,62 | 1,70 |
| lin k0,5 thr0,5 | 0,64 | 1,75 |

- Trial count = 14 (6 khám phá + 8 lưới). Chạy `vnf.run` một lần, không chạy lại.

## 6. Kết quả (chi phí 1 tick)

| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Thắng | MaxDD/ký quỹ |
|---|---|---|---|---|---|---|
| PRE | 0,68 | 1,92 | 1.185 | 698 | 56,3% | −151% |
| OOS6 | 2,41 | 1,95 | 300 | 58 | 58,6% | −26% |
| OOS3 | 1,43 | 0,81 | 95 | 30 | 56,7% | −26% |

- CI95 Sharpe: PRE [−0,02; 1,43], OOS6 [0,20; 4,84].
- Độ nhạy chi phí (Sharpe PRE/OOS6/OOS3): 0 tick 0,77/2,51/1,52; 2 tick 0,58/2,32/1,34 — ít nhạy vì nắm giữ qua đêm, ít lệnh.
- OOS theo tháng (điểm): 06: +7,9; 07: +142,6; 08: +54,8; 09: +29,5; 10: −23,0; 11: +78,4; 12 (đến 07/12): +9,5.
- Sharpe từng năm PRE: 2018 0 (khởi động), 2019 −0,14, 2020 1,32, 2021 0,36, 2022 0,72, 2023 1,03, 2024 1,53, 2025 0,33, 2026(T1–5) 0,28.
- Biến thể (chọn trước OOS): sign k0 thr0,5: 0,61/2,15/0,03; lin k0,5 thr0,5: 0,64/2,53/1,16; sign k0,5 thr0: 0,36/0,90/−0,02.
- Lookahead: ok = true (6 điểm cắt, 3 trong OOS).

## 7. Rủi ro và giới hạn
- VIX là proxy, không phải S&P 500/ES; không có tín hiệu châu Á. Ngày Mỹ nghỉ lễ tín hiệu = 0.
- PRE chỉ ở ngưỡng ý nghĩa (t 1,92) với 14 lần thử → Deflated Sharpe nhiều khả năng không đạt. OOS6 tốt nhưng chủ yếu nhờ tháng 7 (+143 điểm); 132 phiên là quá ngắn.
- Sharpe PRE từng năm dao động mạnh; DD theo ký quỹ PRE −151% (1 hợp đồng, ký quỹ 20%) → cần giảm sizing.
- Giả định thời điểm có sẵn VIX 05:00 giờ VN an toàn; dữ liệu GitHub có thể trễ cập nhật 1–2 ngày khi chạy thực.
- Cơ chế kinh tế (khuếch tán chậm qua nhà đầu tư nhỏ lẻ) hợp lý nhưng chưa tách khỏi các yếu tố VN khác (dòng khối ngoại, đảo chiều ngắn hạn). Hệ số −0,5·zr có thể đang bắt hiệu ứng đảo chiều ngày của VN.

## 8. Kết luận về độ "tươi" của edge
- Phản ứng tức thời (gap) với tin Mỹ: đã nằm trọn trong giá mở cửa — không có alpha.
- Phản ứng trong ngày sau mở cửa: đã chết từ 2021.
- Lan truyền trễ sang phiên T+1: **còn sống nhưng yếu và nhiễu** (PRE Sharpe ~0,7, OOS6 tốt). Chỉ nên dùng như yếu tố phụ/bộ lọc hướng cho chiến lược khác, sizing nhỏ, và cần nguồn S&P 500/ES và Nikkei/KOSPI thật để xác nhận.
