# S08 — Carry / basis timing trên VN30F1M

Nghiên cứu, không phải khuyến nghị đầu tư. Mọi số liệu là mô phỏng trên dữ liệu lịch sử.

## 1. Tóm tắt
- Kết luận: **trượt (có thể theo dõi như tín hiệu phụ)**. Basis F1M − VN30 chuẩn hoá z-score có dấu dự báo đúng như tài liệu (chiết khấu sâu → futures tăng sau đó), nhưng yếu: PRE Sharpe 0,56 (t NW 1,60, CI95 bootstrap [-0,10; 1,30]); sau Deflated Sharpe với 11 cấu hình thì không có ý nghĩa thống kê.
- OOS6 Sharpe 1,04 (+79,5 điểm, t NW 0,76), OOS3 Sharpe 2,16 (+67,5 điểm, t 1,36). Dương nhưng mẫu ngắn, t thấp; các biến thể chọn trước cho OOS lệch nhau nhiều (OOS3 từ -0,19 đến 2,16), cho thấy kết quả nhạy với tham số.
- Chi phí gần như không ảnh hưởng (giao dịch theo ngày, thay đổi vị thế nhỏ dần): Sharpe OOS6 1,07 / 1,04 / 1,01 ở 0 / 1 / 2 tick.

## 2. Nguồn và thực tiễn quỹ
- Koijen, Moskowitz, Pedersen, Vrugt (2018), "Carry", JFE 127(2):197–225. Carry = lợi nhuận futures nếu giá giao ngay không đổi (= −basis cho chỉ số). Carry dự báo lợi nhuận cả cắt ngang lẫn chuỗi thời gian; danh mục carry đa tài sản Sharpe ~0,8; thua lỗ tập trung trong suy thoái toàn cầu. https://econpapers.repec.org/RePEc:eee:jfinec:v:127:y:2018:i:2:p:197-225 ; bản NBER 2013: https://www.nber.org/papers/w19325
- Hazelkorn, Moskowitz, Vasudevan (2023), "Beyond Basis Basics: Liquidity Demand and Deviations from the Law of One Price", JF 78(1):301–345. Basis futures–cash phản ánh nhu cầu đòn bẩy/thanh khoản, **dự báo âm** lợi nhuận futures và spot; phần bù cung thanh khoản ~5–6%/năm. https://www.nber.org/papers/w26773
- Cao, Li, Koedijk, Gao (2022), "The emotional cost-of-carry: Chinese investor sentiment and equity index futures basis", CFRI. Tâm lý nhà đầu tư cá nhân giải thích biến động bất thường của basis futures chỉ số Trung Quốc 2010–2019; yếu hơn ở vốn hoá lớn/thị trường trưởng thành. https://doi.org/10.1108/CFRI-07-2021-0144
- Bhardwaj, Gorton, Rouwenhorst, Tang (tóm tắt của Alpha Architect, 2021): carry hàng hoá không cho thấy crowding tăng hay lợi nhuận giảm như momentum. https://alphaarchitect.com/2021/09/23/crowding-and-factor-premiums/ (chưa kiểm chứng trực tiếp cho futures chỉ số).
- McLean–Pontiff: lợi nhuận anomaly giảm khoảng 1/3–1/2 sau công bố (số liệu trích lại qua nguồn thứ cấp ở trên, chưa đọc bản gốc trong lần này).
- Việt Nam: chưa tìm thấy nghiên cứu học thuật kiểm định basis VN30F dự báo lợi nhuận. Nghiên cứu JEBS (12/2025) cho thấy đồng liên kết dài hạn VN30–VN30F 2019–2024. Bản tin CTCK (MBS 2025) và báo chí (VnEconomy) diễn giải basis chiết khấu sâu là tâm lý bi quan/phe bán chiếm ưu thế — tức góc nhìn thực hành nhỏ lẻ ngược chiều với kết quả học thuật (chiết khấu sâu → lợi nhuận kỳ vọng cao hơn).
- Thực tiễn quỹ: AQR/CTA dùng carry chủ yếu cắt ngang giữa nhiều chỉ số (long carry cao, short carry thấp) với vol-targeting; timing chuỗi thời gian trên một chỉ số đơn lẻ là phiên bản yếu hơn. Không tìm được số liệu cập nhật 2022–2026 riêng cho carry futures chỉ số (chưa kiểm chứng mức decay hiện tại).

## 3. Chuyển thể cho VN30F1M (quy tắc chính xác)
- Quyết định mỗi ngày tại nến ATC 14:45, khớp giá mở phiên sau (`vnf.daily_to_bars`), giữ qua đêm.
- basis_t = giá RAW (không điều chỉnh) của hợp đồng sẽ nắm giữ ngày mai − VN30 đóng cửa (cả hai là giá ATC). Ngày đáo hạn (thứ Năm tuần 3) dùng F2M (giá 5 phút cuối ≤ 14:45) vì hôm sau F1M đã là hợp đồng mới.
- b_t = 100·basis_t / VN30_t (%). z_t = (b_t − mean_250)/std_250 trên 250 phiên gần nhất, cắt [-3, 3], rồi lấy trung bình 5 phiên gần nhất (SMOOTH = 5).
- Vị thế = clip(−1·z̄_t, −2, 2) hợp đồng (phân số). Không stop, không dead band.
- Dữ liệu VN30 bắt đầu 2020-05, cần 250 phiên → giao dịch từ khoảng 2021-05. Chân duy nhất: VN30F1M.

## 4. Chọn tham số (chỉ `vnf.dev_eval`, PRE) — trial count = 11
| Cấu hình | SR PRE | t NW | Điểm |
|---|---|---|---|
| W60 K1 | 0,10 | 0,27 | 25 |
| W120 K1 | 0,23 | 0,64 | 306 |
| W250 K1 | 0,26 | 0,75 | 333 |
| W120 K0,5 | 0,18 | 0,52 | 111 |
| W120 K2 | 0,36 | 0,98 | 787 |
| W120 band 0,5 max1 | 0,24 | 0,66 | 236 |
| W120 band 1,0 max1 | −0,17 | −0,47 | −241 |
| W120 smooth5 | 0,51 | 1,40 | 738 |
| **W250 smooth5 (chọn)** | **0,56** | **1,60** | **798** |
| W120 smooth10 | 0,26 | 0,76 | 448 |
| W120 K2 smooth5 | 0,48 | 1,36 | 1015 |

Ngoài ra có một bước khám phá tương quan trên PRE (z-score basis với lợi nhuận 1 và 5 ngày: ρ ≈ −0,04 / −0,08 đến −0,10; chênh lệch F2M−F1M và thay đổi basis gần như không dự báo) — đó là lý do bỏ tín hiệu F2M−F1M. Deflated Sharpe: với 11 thử và ~5 năm giao dịch, Sharpe tối đa kỳ vọng do may rủi ≈ √(2 ln 11)/√5 ≈ 0,95 > 0,56 → không vượt ngưỡng.

## 5. Kết quả (`vnf.run`, 1 lần, lookahead ok = true)
| Cửa sổ | Sharpe | t NW | Điểm | Số lệnh* | Thắng | Max DD ký quỹ |
|---|---|---|---|---|---|---|
| PRE | 0,56 | 1,60 | 798,0 | 1211 | 52,2% | −160,5% |
| OOS6 | 1,04 | 0,76 | 79,5 | 132 | 53,8% | −22,9% |
| OOS3 | 2,16 | 1,36 | 67,5 | 67 | 55,2% | −9,6% |

\*Vị thế phân số thay đổi gần như mỗi ngày nên harness đếm mỗi lần đổi là một "lệnh"; đây không phải số vòng vào/ra thực. Max DD tính theo 1 hợp đồng ký quỹ 20% nhưng vị thế lên tới 2 hợp đồng, nên DD PRE lớn (giai đoạn 2026 H1).
- CI95 bootstrap Sharpe: PRE [−0,10; 1,30], OOS6 [−1,27; 3,55].
- Độ nhạy chi phí (Sharpe PRE/OOS6/OOS3): 0 tick 0,58/1,07/2,20; 2 tick 0,55/1,01/2,12.
- Lãi lỗ OOS theo tháng (điểm): 06: +0,7; 07: +56,4; 08: −45,2; 09: +17,1; 10: +36,8; 11: +13,5; 12 (đến 07/12): +0,2.
- Sharpe từng năm PRE: 2021 0,21; 2022 1,12; 2023 0,15; 2024 0,81; 2025 1,31; 2026 (T1–T5) −1,95.
- Biến thể chọn trước (SR PRE/OOS6/OOS3): W120 smooth5 0,51/0,53/1,21; W250 raw 0,26/1,64/0,35; W120 raw 0,23/1,14/−0,19.

## 6. Rủi ro và giới hạn
- Quá khớp: smoothing 5 ngày được chọn sau khi thấy bản thô yếu; cải thiện từ 0,26 lên 0,56 không vượt Deflated Sharpe.
- Lịch sử ngắn: basis chỉ có từ 2020-05, giao dịch thực từ 2021-05; ~5 năm, phụ thuộc vài giai đoạn (2022, 2025).
- Dữ liệu: có điểm lỗi/ngoại lai (ví dụ 2020-05-21 F1M = 864 vs VN30 = 805; F2M thưa thanh khoản với chênh lệch ±70 điểm). Đã giảm ảnh hưởng bằng cắt z ở ±3, nhưng F2M chỉ dùng ngày đáo hạn.
- Basis chịu chu kỳ cổ tức (mùa chia cổ tức tiền mặt T5–T9) và chênh lệch lãi suất; z-score 250 phiên chỉ khử một phần, chưa tách mùa vụ.
- Tín hiệu luôn có vị thế (exposure ~100%) nên mang rủi ro hướng thị trường; tương quan với long/short beta theo pha basis.
- Thực thi: vào/ra tại giá mở, khả thi với thanh khoản VN30F1M; vị thế phân số chỉ là mô phỏng — thực tế phải làm tròn và tăng quy mô.
- Harness: không phát hiện lỗi. Lưu ý idx_d_long cũng chỉ bắt đầu 2020-05 như docstring nói, nên không có basis trước đó.

## 7. Kết luận và độ "tươi" của edge
Dấu của hiệu ứng (basis chiết khấu sâu → lợi nhuận futures cao hơn) nhất quán với Hazelkorn–Moskowitz–Vasudevan (2023) và có mặt ở hầu hết các năm PRE và OOS, nhưng độ lớn nhỏ, không có ý nghĩa sau hiệu chỉnh nhiều lần thử, và nhạy với tham số. Đánh giá: **alpha yếu, chưa chết nhưng không đủ để giao dịch độc lập**; có thể dùng như bộ lọc/overlay hướng cho các chiến lược khác. Cần theo dõi thêm 6–12 tháng OOS trước khi xem xét.
