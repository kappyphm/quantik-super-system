# S14 — Time-series momentum (TSMOM) trên VN30F1M

Nghiên cứu, không phải khuyến nghị đầu tư. Mọi số liệu là mô phỏng trên dữ liệu lịch sử.

## 1. Tóm tắt
- Kết luận: **TRƯỢT**. Cấu hình chốt (dấu lợi nhuận 189 phiên × vol mục tiêu 20%, tái cân bằng tuần) có Sharpe PRE 0,45 (t NW 1,2, CI95 bootstrap [-0,33; 1,17]): không có ý nghĩa thống kê, và sau khi tính 15 lần thử thì Deflated Sharpe < 0,5.
- OOS6 Sharpe -1,25 (-216 điểm), OOS3 -0,38. Thị trường đi ngang rồi giảm (VN30F1M khoảng 2.020 → 1.770), có nhiều lần đảo chiều quanh mốc 189 phiên, nên tín hiệu bị whipsaw.
- Trên PRE, TSMOM chỉ nhỉnh hơn buy-and-hold có vol targeting (0,45 so với 0,28). Mức chênh này nằm trong nhiễu, khớp với phản biện của Huang và cộng sự (2020) và Kim-Tse-Wald (2016).

## 2. Nguồn và thực tiễn quỹ
- Moskowitz, Ooi, Pedersen (2012, JFE 104:228–250): vị thế = sign(lợi nhuận 12 tháng) × 40%/σ ex-ante (EWMA com 60 ngày), áp dụng cho 58 hợp đồng tương lai; hiệu ứng mạnh nhất ở lookback 12 tháng, giữ 1 tháng.
- Hurst, Ooi, Pedersen (AQR, 2017 JPM), "A Century of Evidence on Trend-Following": trộn đều tín hiệu 1/3/12 tháng, vol mục tiêu danh mục 10%, 67 thị trường, giai đoạn 1880–2016. https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing (bản PDF: https://fairmodel.econ.yale.edu/ec439/hurst.pdf)
- Huang, Li, Wang, Zhou (2020, JFE 135(3):774–794), "Time series momentum: Is it there?": hồi quy từng tài sản cho thấy rất ít bằng chứng TSM, cả trong lẫn ngoài mẫu; t-stat pooled không vững dưới bootstrap; lợi nhuận chiến lược tương đương chiến lược dựa trên trung bình mẫu lịch sử. https://econpapers.repec.org/RePEc:eee:jfinec:v:135:y:2020:i:3:p:774-794
- Kim, Tse, Wald (2016, J. Financial Markets 30:103–124): alpha của TSMOM chủ yếu đến từ vol scaling; khi không scale, TSMOM xấp xỉ buy-and-hold. https://ideas.repec.org/a/eee/finmar/v30y2016icp103-124.html
- Georgopoulou và Wang (2016, SSRN 2520075): ở thị trường mới nổi, TSMOM ngắn hạn hơn và lợi nhuận tắt nhanh hơn thị trường phát triển. https://openaccess.city.ac.uk/18554/7/SSRN-id2520075.pdf (chỉ đọc phần tóm tắt.)
- Alpha decay sau 2012: chỉ số xu hướng Newedge đạt khoảng -0,8%/năm trong giai đoạn 2009–6/2013 (theo một working paper của O'Brien; chưa kiểm chứng bản gốc). Năm 2022 SG Trend +27%. Từ 5/2024 đến 5/2025, SG Trend sụt -20,4%, mức drawdown lớn thứ 2 kể từ năm 2000 (Cambridge Associates 2025: https://publishedresearch.cambridgeassociates.com/?p=19140). Tóm lại: lợi nhuận theo từng đợt, phụ thuộc khủng hoảng, Sharpe dài hạn thấp hơn số in-sample của MOP.
- Việt Nam: chỉ tìm thấy bằng chứng momentum cắt ngang ở cổ phiếu (Vo và Truong 2018, Finance Research Letters/JBEF: https://ideas.repec.org/a/eee/beexfi/v17y2018icp10-15.html). Không tìm thấy nghiên cứu TSMOM trên chỉ số VN hay VN30F.
- Thực tiễn CTA: trộn nhiều lookback, vol targeting ở cấp tài sản và danh mục, đa dạng hoá trên 50–100 thị trường. Edge của TSMOM chủ yếu đến từ đa dạng hoá; với một tài sản đơn lẻ, Sharpe kỳ vọng chỉ khoảng 0,2–0,4.

## 3. Chuyển thể cho VN30F1M
- Dữ liệu: `data.daily` (VN30F1M liên tục, điều chỉnh ngược). Lợi nhuận ngày r = Δc_adj / raw_c(t-1).
- Tín hiệu: s = sign(c_adj(d) − c_adj(d−189)). Cần đủ 189 phiên nên chiến lược bắt đầu giao dịch từ khoảng 8/2019.
- σ ex-ante = sqrt(EWMA(r², com=60)) × √250.
- Vị thế = clip(s × 0,20/σ, −2, 2) hợp đồng (cho phép phân số). Trên thực tế dao động quanh ±0,8–1,3.
- Quyết định tại ATC 14:45 của ngày d và khớp ở giá mở phiên d+1 (`vnf.daily_to_bars`). Chỉ cập nhật mỗi 5 phiên (bộ đếm phiên neo từ phiên đầu tiên); các ngày còn lại giữ nguyên vị thế.
- Không stop, không đóng vị thế trong ngày. Vị thế giữ qua đêm và qua ngày roll; harness tính phí qua đêm và phí roll.
- Tỉ lệ thời gian có vị thế khoảng 90–100%.

## 4. Chọn tham số và trial count
- Bước A (không phải dev_eval, chỉ dùng dữ liệu trước 2026-06): TSMOM trên VNINDEX dài (`vni_d_long`, 2001–2026/05), 20 cấu hình (L ∈ {5,10,21,42,63,126,189,252} × có/không vol scaling, buy-and-hold, blend 1-3-12). Sharpe gross của lookback 1–12 tháng:
  - 2001–2009: 1,0–2,9. Bị thổi phồng do giao dịch không đồng bộ và biên độ hẹp thời kỳ đầu, nên lookback ngắn lợi thế giả.
  - 2010–2018/09: -0,1–0,8.
  - 2018/10–2026/05: 0,0–0,5.
  - Buy-and-hold: khoảng 0,5.
  - Hiệu ứng suy giảm rõ theo thời gian. Lookback 126–252 phiên ổn định nhất sau 2010.
- Bước B, `vnf.dev_eval` trên PRE (15 cấu hình). Sharpe PRE:

| # | Cấu hình | SR | t NW |
|---|---|---|---|
| 1–5 | L=21/63/126/189/252, scaled, ngày | 0,18/0,36/0,33/0,41/0,12 | ≤1,1 |
| 6 | blend 21/63/252, ngày | 0,31 | 0,82 |
| 7 | L126 tuần | 0,41 | 1,11 |
| 8 | blend tuần | 0,31 | 0,80 |
| 9–10 | L126 / blend không scale | 0,26 / 0,27 | ~0,7 |
| 11–12 | long-only (chỉ lấy tín hiệu dương) L126 / L252 | 0,43 / 0,22 | |
| 13 | **L189 tuần (chốt)** | **0,45** | 1,20 |
| 14 | buy-and-hold có vol targeting, tuần | 0,30 | 0,81 |
| 15 | L189 không scale (biến thể) | 0,38 | 1,05 |

- Chọn L189 tuần vì có SR PRE cao nhất, đồng thời ổn định trên VNINDEX 2010–2018 (0,39), và rebalance tuần giảm số lệnh từ khoảng 1.700 xuống 340.
- Trial count: 15 (futures) + 20 (VNINDEX dài).
- Với 15 lần thử trong khoảng 7,5 năm, kỳ vọng SR tối đa dưới giả thuyết không có edge là khoảng 0,6. SR 0,45 thấp hơn mức này, nên DSR < 0,5.
- Bốn biến thể được chọn trước khi xem OOS: blend 1-3-12 tuần, L126 tuần, L189 không scale, buy-and-hold có vol targeting.

## 5. Kết quả (`vnf.run`, chạy 1 lần, lookahead.ok = true)

| Cửa sổ | Sharpe | t NW | Điểm | Số lệnh | Tỉ lệ thắng | Max DD (ký quỹ) |
|---|---|---|---|---|---|---|
| PRE | 0,45 (CI [-0,33; 1,17]) | 1,21 | +852 | 340 | 54% | -240% |
| OOS6 | -1,25 (CI [-4,27; 1,57]) | -0,87 | -216 | 26 | 42% | -103% |
| OOS3 | -0,38 | -0,20 | -38 | 13 | 46% | -55% |

- Số lệnh đếm theo từng lần đổi kích thước (vị thế phân số), nên tỉ lệ thắng chỉ mang tính tham khảo.
- Độ nhạy chi phí (Sharpe PRE / OOS6 / OOS3):

| Trượt giá | PRE | OOS6 | OOS3 |
|---|---|---|---|
| 0 tick | 0,46 | -1,24 | -0,36 |
| 2 tick | 0,44 | -1,27 | -0,39 |

  Chi phí gần như không ảnh hưởng.
- Lãi lỗ từng tháng trong OOS (điểm):

| 6/26 | 7/26 | 8/26 | 9/26 | 10/26 | 11/26 | 12/26 (đến ngày 7) |
|---|---|---|---|---|---|---|
| -5 | -211 | +37 | -119 | -26 | +119 | -13 |

- Sharpe từng năm trong PRE:

| 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (đến 5/2026) |
|---|---|---|---|---|---|---|---|
| 0,03 | 1,00 | 1,27 | 0,20 | -0,82 | 0,74 | 0,48 | -0,14 |

- Các biến thể (Sharpe PRE / OOS6 / OOS3):

| Biến thể | PRE | OOS6 | OOS3 |
|---|---|---|---|
| Blend 1-3-12 | 0,31 | -2,41 | -0,93 |
| L126 | 0,41 | -1,48 | +0,42 |
| L189 không scale | 0,38 | -1,39 | -0,54 |
| Buy-and-hold có vol targeting | 0,28 | -1,58 | -2,98 |

- Diễn biến OOS: chiến lược long khoảng 1 hợp đồng từ tháng 6 đến tháng 7 trong khi giá giảm từ 2.010 về 1.811. Sau đó tín hiệu lật dấu ít nhất 4 lần (cuối 7, đầu 8, giữa 9, giữa 10). Chiến lược short từ giữa tháng 10 nên có lãi tháng 11.
- So với buy-and-hold, OOS3 tốt hơn (-0,38 so với -2,98). Nghĩa là TSMOM có giảm lỗ trong pha giảm, nhưng vẫn không có lãi tuyệt đối.

## 6. Rủi ro và giới hạn
- Chỉ có 1 tài sản. Một mẫu PRE khoảng 7 năm chỉ chứa vài "xu hướng" độc lập (2020–21 tăng, 2022 giảm, 2025 tăng), nên sai số Sharpe khoảng ±0,36 mỗi năm.
- Lựa chọn lookback dựa trên 35 cấu hình, nên có thiên lệch chọn. Sharpe từng năm đảo dấu giữa các năm.
- Chuỗi liên tục điều chỉnh cộng dồn: dấu của tín hiệu đúng với lợi nhuận futures (gồm basis). Còn σ dùng raw_c làm mẫu số, nên lệch nhẹ khi basis lớn.
- Vị thế phân số chỉ dùng để mô phỏng. Thực tế phải làm tròn về 1–2 hợp đồng, khi đó tương đương biến thể không scale.
- Rủi ro gap qua đêm và chạm biên độ ±7% đã nằm trong dữ liệu đóng cửa và mở cửa. Chiến lược không đặt stop.
- Nghi vấn dữ liệu (nhỏ): raw_c ngày 2026-09-10 và 2026-09-17 bằng nhau (1.975,5). Có thể là trùng hợp, chưa kiểm tra. Không thấy lỗi harness.

## 7. Kết luận và độ "tươi" của edge
- TSMOM thuần trên một chỉ số VN: **edge đã chết hoặc chưa từng có ý nghĩa thống kê** ở tần suất 1–12 tháng.
- Trên VNINDEX, Sharpe giảm từ khoảng 1–2 (2001–2009, phần lớn do vi cấu trúc) xuống khoảng 0,3 sau 2010, ngang hoặc dưới buy-and-hold.
- Trên VN30F1M (PRE), không vượt nhiễu. OOS6 lỗ.
- Phần có giá trị duy nhất là vol targeting và việc cắt long trong pha giảm (giảm drawdown so với buy-and-hold). Phần này đúng như Kim-Tse-Wald (2016) và Huang và cộng sự (2020) mô tả, và không phải alpha.
- Không đề xuất triển khai độc lập. Nếu dùng, chỉ nên làm bộ lọc chế độ (regime filter) hoặc lớp phân bổ rủi ro cho các chiến lược khác.
