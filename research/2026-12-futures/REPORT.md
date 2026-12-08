# VN30F1M: 20 chiến lược futures, kiểm định liên tục 3–6 tháng

Nghiên cứu, không phải khuyến nghị đầu tư. Mọi con số là mô phỏng trên dữ liệu lịch sử với giả định chi phí và khớp lệnh nêu ở `README.md`.

## 1. Kết luận

- Thị trường trong 6 tháng kiểm định (01/06 → 07/12/2026) giảm. Mua giữ 1 hợp đồng: Sharpe −1,52 (−244 điểm); 3 tháng cuối −3,03.
- **Chỉ còn một họ edge sống rõ:** quán tính trong phiên sau khi phá vỡ khung đầu phiên. Họ này gồm ORB15 (S00), ORB cải tiến (S04), Dual Thrust (S19), meta-labeling (S07), LightGBM nội ngày (S03) và một phần order flow (S11). Các chiến lược này tương quan 0,35–0,87 với nhau nên thực chất là **một nguồn lợi nhuận**, không phải sáu.
- **Hầu hết chiến lược theo ngày đã chết hoặc chưa từng có ý nghĩa thống kê.** Gồm trend/TSMOM, vol-managed, overnight drift, IBS, hiệu ứng lịch, jump model. Một số rất mạnh trên PRE nhưng âm hoặc bằng 0 ngoài mẫu.
- **Bằng chứng suy giảm alpha rõ nhất:**
  - S01 (noise area, 2024) có Deflated Sharpe trên PRE cao nhất cả bộ (0,90), nhưng âm ở cả OOS6 và OOS3.
  - S06 (overnight drift) và S18 (hiệu ứng thứ Tư) dương suốt các năm PRE rồi mất ở OOS.
- Không chiến lược nào đạt Deflated Sharpe ≥ 0,95 trên PRE khi tính toàn bộ 774 lần thử đã khai báo. 6 tháng OOS là mẫu ngắn: khoảng tin cậy 95% của Sharpe OOS6 rộng khoảng ±2.

## 2. Cách làm

- **20 agent nghiên cứu song song**, mỗi agent một họ chiến lược, xếp từ mới (2024) đến cũ (1983). Mỗi agent:
  1. Tìm tài liệu gốc, phản biện, thực tiễn quỹ và bằng chứng alpha decay 2022–2026.
  2. Chuyển thể quy tắc cho VN30F1M.
  3. Kiểm định trên cùng một harness.
- **Harness** (`harness/vnf.py`):
  - Chuỗi VN30F1M liên tục, nến 5 phút từ 10/2018.
  - Lệnh quyết định ở giá đóng nến, khớp ở giá mở nến kế tiếp.
  - Chi phí 0,157 điểm mỗi chiều (phí cộng 1 tick trượt giá), phí qua đêm, thêm phí khi giữ qua ngày đổi hợp đồng.
  - Lợi nhuận tính trên giá hợp đồng chưa điều chỉnh.
- **Chống nhìn trước:** chạy lại mỗi chiến lược trên dữ liệu bị cắt tại 6 thời điểm ngẫu nhiên (một nửa trong OOS) và yêu cầu vị thế trùng tuyệt đối. Cả 20 đạt. S03 được kiểm thêm 8 mốc cắt khác và cũng đạt.
- **Chọn tham số chỉ trên PRE** (10/2018 → 05/2026). Cấu hình chốt chạy trên OOS một lần. Mọi lần chạy chốt ghi trong `results/run_log.jsonl`. S03, S04 và S05 chạy lại một lần vì lỗi code của chính agent, không tinh chỉnh theo OOS; lý do ghi trong báo cáo từng chiến lược.

## 3. Kết quả (xếp từ mới đến cũ)

Sharpe tính trên lợi nhuận ngày theo danh nghĩa 1 hợp đồng, phí 1 tick. "Tháng +" là số tháng OOS có lãi. DSR (Deflated Sharpe) tính trên PRE với N = 774 lần thử.

| Mã | Họ chiến lược (năm) | Kết luận |
|---|---|---|
| S01 | Noise area intraday momentum (2024) | Trượt: edge đã mất |
| S02 | Statistical jump model (2024) | Trượt; dùng được làm lọc rủi ro |
| S03 | LightGBM dự báo 30 phút (2020s) | Đạt có điều kiện |
| S04 | ORB 2023–24 (ATR stop, RVOL) | Đạt có điều kiện, không hơn S00 |
| S05 | Quán tính cuối phiên (2021) | Trượt: đang suy giảm |
| S06 | Overnight drift (2019–2023) | Trượt: edge đã mất |
| S07 | Meta-labeling + triple barrier (2018) | Đạt có điều kiện |
| S08 | Basis/carry (2018) | Yếu: PRE không có ý nghĩa |
| S09 | Vol-managed (2017) | Trượt |
| S10 | EWMAC đa tốc độ (2015–2023) | Trượt |
| S11 | Order flow từ OHLCV (2014) | Yếu: thực chất là quán tính giá |
| S12 | Lan truyền từ Mỹ qua VIX (2013) | Yếu, có điều kiện |
| S13 | Realized skewness/jump (2015) | Yếu |
| S14 | TSMOM cổ điển (2012) | Trượt |
| S15 | Chu kỳ nội ngày (2010) | Trượt |
| S16 | Lead-lag futures–VN30 (1990s–2010s) | Trượt: lead-lag đã mất |
| S17 | IBS / RSI(2) / VWAP reversion (2008) | Trượt |
| S18 | Hiệu ứng lịch, đáo hạn (1987–2008) | Trượt |
| S19 | Dual Thrust (1990s) | Đạt có điều kiện, trùng S00 |
| S20 | Turtle trên nến 1H (1983) | Có điều kiện: 3 tháng cuối ≈ 0 |
| S00 | ORB15 (mốc so sánh) | Đạt có điều kiện |

| Mã | Sharpe PRE | PRE 2024 / 2025 / 2026 | Sharpe OOS6 [CI95] | Điểm OOS6 | Lệnh OOS6 | Sharpe OOS3 | Tháng + | OOS6 2 tick | Lần thử | DSR PRE |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 1,91 | 0,67 / 1,59 / -0,66 | -0,40 [-2,89; 1,54] | -46 | 116 | -0,23 | 5/7 | -0,66 | 24 | 0,90 |
| S02 | 0,52 | 0,08 / 1,09 / -2,28 | 0,00 (không vào lệnh) | +0 | 0 | 0,00 | 0/7 | 0,00 | 17 | 0,00 |
| S03 | 1,54 | 2,22 / 2,95 / 1,22 | 5,48 [3,48; 7,43] | +440 | 152 | 4,17 | 7/7 | 5,11 | 10 | 0,54 |
| S04 | 1,72 | 0,98 / 1,64 / 1,00 | 1,69 [-0,87; 4,05] | +162 | 130 | 3,03 | 4/7 | 1,41 | 24 | 0,74 |
| S05 | 1,54 | 1,33 / 2,19 / -0,87 | 0,37 [-2,11; 3,49] | +31 | 72 | -0,21 | 3/7 | 0,16 | 13 | 0,54 |
| S06 | 1,15 | 0,80 / 2,23 / 2,61 | -1,06 [-3,55; 2,30] | -51 | 90 | -3,33 | 1/7 | -1,45 | 11 | 0,18 |
| S07 | 1,57 | 1,01 / 0,73 / 1,42 | 3,41 [1,56; 5,16] | +39 | 108 | 2,47 | 6/7 | 3,15 | 6 | 0,58 |
| S08 | 0,57 | 0,80 / 1,34 / -1,96 | 1,04 [-1,27; 3,55] | +80 | 132 | 2,16 | 6/7 | 1,01 | 11 | 0,00 |
| S09 | 0,73 | 0,94 / 1,33 / -0,28 | -1,94 [-4,55; 0,47] | -339 | 23 | -3,07 | 3/7 | -1,96 | 24 | 0,02 |
| S10 | 0,72 | -0,91 / 1,45 / -1,39 | -1,33 [-3,27; 0,74] | -169 | 85 | -0,77 | 1/7 | -1,34 | 15 | 0,02 |
| S11 | 1,68 | 1,10 / 0,33 / 0,38 | 1,03 [-2,70; 4,11] | +78 | 67 | -1,29 | 3/7 | 0,85 | 29 | 0,71 |
| S12 | 0,73 | 1,52 / 0,33 / 0,29 | 2,41 [0,20; 4,84] | +300 | 58 | 1,43 | 6/7 | 2,32 | 14 | 0,02 |
| S13 | 1,15 | 0,68 / 0,68 / 0,62 | 0,66 [-1,30; 2,41] | +110 | 71 | 0,05 | 5/7 | 0,56 | 11 | 0,16 |
| S14 | 0,45 | 0,75 / 0,51 / -0,13 | -1,26 [-4,27; 1,57] | -216 | 26 | -0,38 | 2/7 | -1,27 | 15 | 0,00 |
| S15 | 0,79 | 2,21 / 2,40 / 0,59 | 0,56 [-1,66; 2,05] | +13 | 8 | 0,00 | 1/7 | 0,49 | 81 | 0,02 |
| S16 | 0,79 | -0,79 / 0,53 / 1,42 | 2,12 [-1,01; 4,16] | +54 | 69 | -1,34 | 5/7 | 1,59 | 35 | 0,01 |
| S17 | 1,14 | 1,24 / 0,88 / 0,51 | -0,92 [-2,65; 1,07] | -70 | 31 | -0,36 | 4/7 | -1,01 | 23 | 0,15 |
| S18 | 1,60 | 1,71 / 2,25 / 3,99 | 0,23 [-2,37; 2,72] | +20 | 26 | -0,54 | 3/7 | 0,17 | 158 | 0,61 |
| S19 | 1,93 | 1,25 / 1,67 / 1,42 | 2,29 [0,01; 4,52] | +257 | 145 | 2,42 | 5/7 | 2,02 | 229 | 0,89 |
| S20 | 1,12 | -0,03 / 1,52 / 0,55 | 2,19 [-0,08; 4,38] | +507 | 27 | 0,14 | 5/7 | 2,16 | 24 | 0,14 |
| S00 | 1,63 | 0,78 / 2,27 / 0,54 | 2,29 [0,03; 4,34] | +258 | 130 | 3,31 | 4/7 | 2,06 | — | 0,64 |

Ghi chú:
- Năm 2026 trong PRE chỉ gồm tháng 1–5.
- 1 điểm = 100.000 VND một hợp đồng.
- S07 có kích cỡ trung bình 0,15 hợp đồng nên số điểm nhỏ. Bản 1 hợp đồng có lọc meta đạt Sharpe OOS6 2,70 (+235 điểm).
- Với chiến lược vị thế phân số (S08, S09, S10, S14), số lệnh đếm mỗi lần đổi kích cỡ là một lệnh.

## 4. Đọc kết quả

**Cụm breakout và quán tính trong phiên** (S00, S03, S04, S07, S11, S19):
- Tương quan lợi nhuận ngày OOS: S00–S04 0,87, S00–S19 0,76, các cặp còn lại 0,34–0,69.
- Đây là nguồn lợi nhuận duy nhất dương nhất quán ở cả PRE lẫn OOS, qua cả 0 và 2 tick.
- Sharpe theo năm của S00 và S19 giảm từ khoảng 1,5–2,7 (2021–2022) xuống khoảng 0,5–1,7 (2024–2026). Edge còn sống nhưng mỏng dần.
- Trên index futures Mỹ, ORB đã gần hết edge sau chi phí (các bản tái lập 2026 mà agent S04 dẫn).

**S03 (LightGBM):**
- Kết quả OOS mạnh nhất: Sharpe 5,48, lãi cả 7 tháng.
- Kiểm tra độc lập: đọc lại code (đặc trưng ngày chỉ lấy từ phiên đã đóng, huấn luyện trước mốc refit có embargo) và chạy thêm 8 mốc cắt. Không thấy rò rỉ.
- Vẫn nên neo kỳ vọng vào PRE (Sharpe 1,54, max DD −86% ký quỹ với 1 hợp đồng):
  - 6 tháng là mẫu ngắn.
  - Giai đoạn OOS có xu hướng giảm với quán tính nội ngày rõ, thuận lợi cho cụm này.
  - Lãi mỗi lệnh đã giảm từ 2,9 điểm (OOS6) xuống 1,55 điểm (OOS3).

**Các chiến lược ngày có OOS dương** (S12 VIX, S08 basis, S20 Turtle 1H, S16):
- S08, S12, S16: PRE yếu (Sharpe 0,57–0,79, t NW ≤ 2,1, DSR ≈ 0). S16 âm ở OOS3.
- S20: PRE có ý nghĩa (t 3,25) nhưng DSR chỉ 0,14. Lãi OOS +507 điểm dồn vào tháng 6–8; 3 tháng cuối Sharpe 0,14.
- Chưa đủ bằng chứng để tin.

**Các chiến lược long-bias** (S09 vol-managed, S10 EWMAC, S14 TSMOM): lỗ vì thị trường giảm trong giai đoạn đổi chiều liên tục. Vol-targeting còn tăng đòn bẩy đúng lúc giá giảm êm.

**Danh mục chọn theo quy tắc chỉ dùng PRE** (t NW PRE ≥ 3 và DSR PRE ≥ 0,5):
- 9 chiến lược được chọn: S00, S01, S03, S04, S05, S07, S11, S18, S19.
- Danh mục đồng tỷ trọng: Sharpe PRE 2,56, OOS6 2,34, OOS3 1,96.
- Quy tắc này đặt ra sau khi đã xem OOS, nên chỉ là thông tin tham khảo, không phải kiểm định độc lập.

## 5. Giới hạn

- **OOS chỉ 6 tháng, một chế độ thị trường (giảm).** Khoảng tin cậy Sharpe rộng; kết quả có thể đảo khi thị trường chuyển sang tăng hoặc đi ngang.
- **Nhiều lần thử:** 774 cấu hình được khai báo; chưa tính các phân tích khám phá không đếm. Không chiến lược nào vượt DSR 0,95 trên PRE.
- **Chỉ có OHLCV**, không có sổ lệnh hay dữ liệu khối ngoại. Order flow và lead-lag chỉ đo được qua proxy.
- Khi cắt dữ liệu tại một nến 5 phút, các nến 1 phút đã đóng bên trong nến đó bị bỏ. Điều này thận trọng hơn thực tế, không gây rò rỉ.
- **Chuỗi giá điều chỉnh cộng dồn:**
  - Mức giá quá khứ chứa chênh lệch roll của các lần đổi hợp đồng về sau. Chênh lệch điểm không bị ảnh hưởng, nhưng đặc trưng dạng tỷ lệ trên mức giá chịu ảnh hưởng nhẹ.
  - Kiểm tra cắt dữ liệu không phát hiện được loại ảnh hưởng này.
- **Dữ liệu:**
  - Nến 5 phút cổ phiếu chỉ có từ 09/2026 và mới tải được 20/30 mã VN30 (chỉ dùng cho kiểm tra phụ của S16).
  - Nến 1 phút VN30F1M thiếu khoảng 03–10/2023.
  - VN30 theo ngày chỉ có từ 05/2020.
  - Proxy mạng chặn dữ liệu chỉ số nước ngoài (S12 phải dùng VIX thay S&P 500).
- **Giả định thực thi:**
  - Khớp ở giá mở nến kế tiếp với 1 tick trượt giá; khớp được ở giá ATC.
  - Không mô hình hoá trần/sàn hay thiếu thanh khoản.
  - Max DD tính theo ký quỹ 20% với 1 hợp đồng: nhiều chiến lược có DD PRE từ −60% đến −135%, nên cần giảm quy mô.
- **Nguồn tài liệu:** một số trang (NY Fed, Man AHL, Quantpedia, SSRN mirrors…) bị chặn mạng. Phần trích dẫn từ đó ghi "chưa kiểm chứng" trong từng `results/SNN_research.md`.

## 6. Đề xuất

1. Nếu tiếp tục, chỉ theo dõi cụm breakout/quán tính trong phiên. Chọn một đại diện đơn giản (S00 hoặc S19) và một đại diện học máy (S03 hoặc S07). Không cộng dồn các chiến lược trong cụm như thể chúng độc lập.
2. Paper-trade tiếp ít nhất 6 tháng (đến 06/2027), cố định cấu hình hiện tại. Mục tiêu là có một giai đoạn OOS khác chế độ thị trường trước khi xét vốn thật.
3. Dùng S02 (jump model) làm lớp lọc rủi ro cho mọi chiến lược long, không giao dịch độc lập.
4. Bổ sung dữ liệu có giá trị cao nhất: sổ lệnh/khớp lệnh VN30F (order flow thật), dữ liệu khối ngoại, chỉ số châu Á mở cửa trước VN.

## 7. Tệp

- Báo cáo từng chiến lược: `results/SNN_research.md`. Code: `strategies/sNN_*.py`. Số liệu: `results/SNN.json`, `results/SNN_daily.csv`.
- Bảng tổng hợp: `results/leaderboard.csv`. Tương quan: `results/oos6_corr.csv`, `results/pre_corr.csv`.
- Chạy lại: `python3 harness/fetch.py` (tải dữ liệu vào `VN_DATA_DIR`), `python3 strategies/sNN_*.py`, `python3 harness/aggregate.py`.
