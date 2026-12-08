# S13 — Mô-men thực hiện bậc cao (realized skewness / signed jump variation) trên VN30F1M

## 1. Tóm tắt
- Quy tắc: tính RSJ = (RS+ − RS−)/RV từ lợi nhuận 5 phút trong phiên ngày d; giữ vị thế −sign(RSJ) (1 hợp đồng) từ mở cửa d+1 đến mở cửa d+2.
- PRE: Sharpe 1,11 (t NW 3,09, CI95 bootstrap 0,51–1,74), dương mọi năm 2018–2026. OOS6: Sharpe 0,66 (t 0,60), +109,7 điểm, 71 lệnh. OOS3: Sharpe 0,04 (+8,9 điểm), tháng 11/2026 lỗ −95 điểm.
- Kết luận: **có điều kiện / yếu**. Dấu dự báo ổn định và khớp tài liệu (mô-men lệch dương → lợi nhuận kế tiếp thấp hơn), nhưng trên PRE tín hiệu gần như trùng với đảo chiều lợi nhuận trong phiên (tương quan 0,75; khi đưa cả hai vào hồi quy, RSJ mất ý nghĩa). OOS dương nhưng không có ý nghĩa thống kê, 3 tháng gần nhất bằng 0.

## 2. Nguồn và thực tiễn
- Amaya, Christoffersen, Jacobs & Vasquez (2015, JFE 118:135–167), "Does realized skewness predict the cross-section of equity returns?": mua thập phân vị RSK thấp, bán RSK cao → ~19 bp/tuần (t 3,70). Đây là kết quả cross-section cổ phiếu, theo tuần. https://ideas.repec.org/a/eee/jfinec/v118y2015i1p135-167.html
- Barndorff-Nielsen, Kinnebrock & Shephard (2010): định nghĩa realized semivariance. Patton & Sheppard (2015, REStat 97(3):683–697), "Good volatility, bad volatility": signed jump variation chủ yếu dự báo **biến động** (bad vol làm tăng vol tương lai), không phải lợi nhuận. https://econpapers.repec.org/RePEc:tpr:restat:v:97:y:2015:i:2:p:683-697
- Bollerslev, Li & Zhao (2020, JFQA 55(3):751–781): relative signed jump variation (RSJ) dự báo cross-section lợi nhuận cổ phiếu (RSJ cao → lợi nhuận thấp). https://ideas.repec.org/a/cup/jfinqa/v55y2020i3p751-781_2.html ; tổng quan Bollerslev (2022, JFEC) https://public.econ.duke.edu/~boller/Papers/Semi_JFEC_2022.pdf
- Chuỗi thời gian chỉ số: Fang, Jiang & Luo (2017, Emerging Markets Finance & Trade 53(3):563–586) — Trung Quốc, semivariance và hiệu số signed jump variation dự báo lợi nhuận chỉ số tốt hơn mô-men bậc cao (mẫu đến 2013). https://ideas.repec.org/a/mes/emfitr/v53y2017i3p563-586.html . Jondeau, Wang, Yan & Zhang (2020, J. Futures Markets 40(11)): độ lệch trung bình cổ phiếu (tháng) dự báo âm lợi nhuận S&P 500 futures. https://ideas.repec.org/a/wly/jfutmk/v40y2020i11p1648-1664.html
- Alpha decay: không tìm được nghiên cứu nhân bản riêng cho realized skewness sau công bố (chưa kiểm chứng). Bằng chứng chung McLean & Pontiff (2016): lợi nhuận anomaly giảm ~26% ngoài mẫu, ~58% sau công bố (dẫn trong Harvey et al. 2022, https://cfr.ivo-welch.info/published/papers/harvey2022conditional.pdf). Không có whitepaper công khai của quỹ quant dùng RSK/RSJ làm tín hiệu định hướng chỉ số; thực tiễn công khai (AQR, Man) dùng semivariance chủ yếu cho dự báo vol / sizing (chưa kiểm chứng nguồn cụ thể).
- Hàm ý: trên một tài sản, RSJ ngày phần lớn là thước đo "phiên tăng/giảm theo kiểu nào", nên edge dễ là biến thể của đảo chiều ngắn hạn (short-term reversal) — vốn phổ biến ở thị trường nhỏ lẻ chiếm đa số.

## 3. Chuyển thể cho VN30F1M
- Dữ liệu: nến 5 phút liên tục VN30F1M (`data.bars`), log-return close-to-close trong phiên, gồm cả bước 14:25 → ATC 14:45, bỏ gap qua đêm. Chỉ dùng phiên đã có nến ATC.
- RV = Σr², RS+ = Σr²·1{r>0}, RS− = RV − RS+, RSJ = (RS+ − RS−)/RV. (RSK = √N·Σr³/RV^1,5; RKU; tỉ lệ nhảy BNS max(RV−BV,0)/RV tính để nghiên cứu.)
- Vị thế ngày d = −sign(RSJ_d) × 1 hợp đồng, đặt tại ATC ngày d qua `vnf.daily_to_bars` → khớp mở cửa d+1, giữ qua đêm đến quyết định kế tiếp (gần như luôn có vị thế, exposure 99,9%). Không stop, không vol-target (vol-target thử trên PRE làm kém đi).
- Chi phí theo harness (0,157 điểm/chiều + phí qua đêm + vòng phí roll). Chi phí chiếm ~16% lãi gộp PRE.

## 4. Chọn tham số (chỉ PRE, `vnf.dev_eval`)
Khảo sát hồi quy trên PRE (y = lợi nhuận mở d+1→mở d+2, HAC t): RSK t −2,0; RSJ t −2,5; RKU t −0,8; jump BNS t +0,8; lợi nhuận trong phiên t −2,3; trung bình 5/22 ngày của RSK/RSJ không ý nghĩa; dự báo 5 ngày không ý nghĩa. Hồi quy RSJ + lợi nhuận trong phiên: RSJ t +0,5, intraday t −1,6 → RSJ không có thông tin riêng ngoài đảo chiều.

Cấu hình dev_eval (Sharpe PRE): rsj sign 1,11 | rsk sign 0,96 | rsj ewm2 1,18 | rsj ewm3 0,46 | rsj z-score 0,90 | rsj thr 0,1 1,01 | rsj thr 0,2 0,76 | rsj long/flat 1,19 | rsj sign vol-target 15% 0,89 | rsk z 0,82 | rsj z vol-target 0,71.
**Trial count = 11** (cộng ~9 phép hồi quy khám phá). Chọn rsj sign span 1: đơn giản nhất, đúng định nghĩa gốc; ewm2 cao hơn chút nhưng ewm3 sụp → làm mịn dễ vỡ; long/flat dựa vào drift tăng của VN30 nên không chọn làm chính. Với 11 thử và t PRE 3,1, Sharpe PRE vẫn qua được mức deflate vừa phải (ước lượng thô, chưa tính chính thức DSR).

## 5. Kết quả (`vnf.run`, 1 lần, lookahead.ok = true)
| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Thắng | Max DD (ký quỹ) |
|---|---|---|---|---|---|---|
| PRE | 1,11 | 3,09 | 2128,9 | 1011 | 62,7% | −135% |
| OOS6 | 0,66 | 0,60 | 109,7 | 71 | 57,7% | −37,7% |
| OOS3 | 0,04 | 0,03 | 8,9 | 36 | 55,6% | −37,7% |

CI95 Sharpe OOS6: [−1,30; 2,41]. Độ nhạy chi phí (Sharpe PRE/OOS6/OOS3): 0 tick 1,22/0,76/0,15; 2 tick 0,99/0,56/−0,07.
Lãi lỗ OOS theo tháng (điểm): 06: +13,8 | 07: +52,4 | 08: +34,7 | 09: +54,5 | 10: +52,1 | 11: −95,5 | 12 (đến 07/12): −2,2.
Sharpe từng năm PRE: 2018 0,42 | 2019 0,50 | 2020 1,07 | 2021 1,11 | 2022 2,07 | 2023 1,92 | 2024 0,68 | 2025 0,72 | 2026(T1–5) 0,61.
Biến thể (chọn trước OOS), Sharpe PRE/OOS6/OOS3: rsk sign 0,96/0,37/−0,89; rsj long/flat 1,19/−0,62/−2,34; rsj ewm2 1,17/0,58/−0,23; rsj z 0,90/−0,07/−0,81.

## 6. Rủi ro và giới hạn
- Tín hiệu trùng lặp với đảo chiều lợi nhuận ngày (S khác trong bộ 20 có thể đã khai thác) — không phải edge "mô-men" độc lập.
- Max DD theo ký quỹ PRE −135% với 1 hợp đồng luôn có vị thế: cần giảm đòn bẩy thực tế (≤0,5 hợp đồng/ đơn vị vốn ký quỹ).
- Sharpe theo năm giảm từ đỉnh 2022–2023 (~2) xuống ~0,6–0,7 (2024–2026) → dấu hiệu suy giảm.
- Dữ liệu chỉ OHLCV 5 phút; nhiễu vi cấu trúc (bid-ask bounce) ảnh hưởng RSK/RKU; nến ATC là giá đơn. Không kiểm định 1 phút (nhiễu lớn hơn).
- Thực thi: vào lệnh ở mở cửa phiên sau — giá mở VN30F1M có thể trượt hơn 1 tick vào ngày biến động mạnh; giữ qua đêm chịu gap.
- Không phát hiện lỗi harness.

## 7. Kết luận — độ tươi của edge
Edge **đang suy giảm**: dương mọi năm PRE nhưng Sharpe giảm từ ~2 (2022–23) về ~0,65 (2024–OOS6), OOS3 ≈ 0. Có thể dùng như một thành phần đảo chiều ngắn hạn tỉ trọng nhỏ trong danh mục, không đủ để giao dịch độc lập.
