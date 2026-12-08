# S09: Long VN30F1M có quản trị biến động

Mã: S09. File: `strategies/s09_vol_managed.py`. Kết quả: `results/S09.json`, `results/S09_daily.csv`.

## 1. Tóm tắt
- Kết luận: **trượt**. Trên PRE, quản trị biến động bằng HAR-RV (tỷ trọng ∝ 1/vol, giới hạn [0, 2]) chỉ nâng Sharpe từ 0,64 (buy-and-hold 1 hợp đồng) lên 0,69. Alpha so với buy-and-hold là 2,3%/năm (t = 0,74), không có ý nghĩa thống kê.
- Ngoài mẫu, chiến lược kém hơn benchmark: Sharpe OOS6 −1,94 so với −1,52, OOS3 −3,06 so với −3,03. Phần thua thêm đến từ timing âm: tỷ trọng tăng đúng lúc thị trường giảm (alpha OOS6 −7,7%/năm, t = −1,41). Nó không đến từ việc giữ exposure lớn hơn.
- Phần lớn cải thiện trên PRE là do giảm biến động, cụ thể là cắt giai đoạn biến động cao năm 2022. Đó không phải lợi nhuận timing. Sau khi chuẩn hoá theo exposure trung bình (1,09), lợi nhuận của chiến lược còn thấp hơn danh mục exposure cố định.
- Bộ lọc xu hướng SMA200 giúp giảm drawdown trên PRE. Nó hoạt động y như nhau với buy-and-hold (Sharpe 0,73 so với 0,74), nghĩa là lợi ích đến từ lọc xu hướng chứ không phải quản trị biến động.

## 2. Nguồn và thực tiễn quỹ
- Moreira & Muir (2017), "Volatility-Managed Portfolios", Journal of Finance 72(4). Tỷ trọng = c / RV tháng trước. Alpha lớn với thị trường và các factor. Hằng số c được chọn trên toàn mẫu.
- Cederburg, O'Doherty, Wang & Yan (2020), JFE 138(1), 95–117, https://www.lehigh.edu/~xuy219/research/COWY.pdf . Kiểm định trên 103 chiến lược: phiên bản thời gian thực không vượt danh mục gốc một cách hệ thống. Sharpe ngoài mẫu thường thấp hơn, do hồi quy spanning thiếu ổn định. Ngoại lệ là momentum, profitability và BAB.
- Barroso & Detzel (2021), JFE 140(3), 744–767, https://econpapers.repec.org/RePEc:eee:jfinec:v:140:y:2021:i:3:p:744-767 . Sau chi phí giao dịch, quản trị biến động các factor cho alpha bằng 0. Thị trường chung là ngoại lệ, nhưng lợi ích chỉ xuất hiện khi tâm lý nhà đầu tư cao.
- Harvey, Hoyle, Korgaonkar, Rattray, Sargaison & Van Hemert (Man AHL, 2018), "The Impact of Volatility Targeting", JPM 45(1), 14–33, https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf ; https://www.man.com/maninstitute/the-impact-of-volatility-targeting . Vol targeting cải thiện Sharpe với cổ phiếu và tín dụng, nhờ hiệu ứng đòn bẩy (biến động cao đi kèm lợi nhuận thấp). Nó giảm đuôi rủi ro và drawdown một cách nhất quán. Với trái phiếu, FX và hàng hoá, tác động lên Sharpe gần bằng 0. Thực tiễn CTA: dùng vol EWMA ngắn, có giới hạn đòn bẩy và chặn tốc độ điều chỉnh tỷ trọng.
- DeMiguel, Martín-Utrera & Uppal (2024), JF, "A Multifactor Perspective on Volatility-Managed Portfolios", https://lbsresearch.london.edu/id/eprint/3716/ . Theo kết quả tìm kiếm, bài này dẫn lại rằng chiến lược quản trị từng factor riêng lẻ không sống sót sau chi phí. Tôi chưa đọc toàn văn.
- Wang & Yan (2021, JBF): co tỷ trọng theo biến động phía giảm cho kết quả tốt hơn co theo tổng biến động, trong kiểm định thời gian thực. Nguồn là bản tóm tắt; tôi chưa đọc toàn văn.
- Thị trường mới nổi: một bài trên Empirical Economics (2023) về Trung Quốc, https://link.springer.com/content/pdf/10.1007/s00181-023-02493-9.pdf , cho rằng kết hợp dự báo vol với rủi ro đuôi tốt hơn vol thuần. Tôi chưa kiểm chứng thiết kế ngoài mẫu của bài này. Tôi không tìm được nghiên cứu nào cho Việt Nam.
- Alpha decay: bằng chứng 2020–2024 nhất quán rằng lợi ích "alpha" ban đầu phần lớn do chọn c trên toàn mẫu và bỏ qua chi phí. Lợi ích còn lại và đáng tin cậy là kiểm soát rủi ro (giảm đuôi, drawdown, vol of vol), không phải tăng lợi nhuận kỳ vọng.

## 3. Chuyển thể cho VN30F1M (cấu hình chốt)
- RV ngày d = tổng bình phương log-return các nến 5 phút trong phiên d, cộng bình phương gap qua đêm (log từ đóng cửa phiên trước đến mở cửa nến đầu). Dùng chuỗi liên tục đã điều chỉnh roll.
- Dự báo: HAR-RV trên log RV với các thành phần ngày, trung bình 5 ngày và trung bình 22 ngày. Ước lượng lại bằng OLS mỗi đầu tháng trên cửa sổ mở rộng, chỉ dùng cặp (x_j, x_{j+1}) đã biết trước ngày refit. Dự báo phương sai = exp(ŷ + s²/2). Cần tối thiểu 200 quan sát để fit.
- Tỷ trọng: w_d = clip((s̄_d / σ̂_d)^p, 0, 2), với p = 1 (1/vol). s̄_d là trung vị mở rộng của σ̂ trên các ngày trước d (cần ≥ 250 ngày), nên mức scale được tính theo thời gian thực, khác với Moreira–Muir chọn c trên toàn mẫu. Khi chưa đủ lịch sử, w = 1.
- Dải tái cân bằng: chỉ đổi vị thế khi |w_mới − w_đang giữ| > 0,25.
- Quyết định tại nến ATC 14:45 ngày d qua `vnf.daily_to_bars`, khớp ở giá mở nến đầu ngày d+1 và giữ qua đêm. Vị thế phân số trong [0, 2]. Không dùng stop.
- Benchmark: giữ liên tục 1 hợp đồng (có tính phí roll và phí qua đêm).
- Biến thể chọn trước khi xem OOS:
  - HAR với p = 2 (đúng 1/phương sai như Moreira–Muir);
  - HAR p = 1 kèm lọc xu hướng (w = 0 khi giá đóng cửa < SMA200);
  - buy-and-hold kèm lọc SMA200, để tách tác động của lọc xu hướng.

## 4. Chọn tham số (chỉ dùng `vnf.dev_eval`, trên PRE)
Trial count = **24**, trong đó 2 lần đầu của "buy-and-hold + trend" bị lỗi thứ tự code và đã chạy lại. Các cấu hình đã thử và Sharpe PRE:

| Cấu hình | p = 1 | p = 2 |
|---|---|---|
| EWMA, half-life 5 | 0,47 | 0,46 |
| EWMA, half-life 10 | 0,39 | 0,32 |
| EWMA, half-life 22 | 0,28 | 0,15 |
| Trung bình trượt 22 ngày | 0,44 | 0,46 |
| HAR-RV | **0,69** | 0,67 |

Các thử nghiệm khác:
- Dải tái cân bằng (EWMA10, p = 2): dải 0,1 cho 0,28; dải 0,5 cho 0,35. HAR p = 1 với dải 0,5 cho 0,69.
- Lọc xu hướng với EWMA10: p = 2 cho SMA50 0,46, SMA100 0,34, SMA200 0,47; p = 1 cho SMA100 0,45, SMA200 0,50. HAR p = 1 + SMA200 cho 0,74.
- Buy-and-hold: không lọc 0,64; kèm SMA100 0,71; kèm SMA200 0,73.

Nhận xét: mọi biến thể dùng EWMA hoặc trung bình trượt đều *kém* buy-and-hold trên PRE. Chỉ HAR nhỉnh hơn một chút, và chênh lệch nằm trong nhiễu. Với 24 lần thử, mức chênh 0,05 Sharpe không vượt ngưỡng Deflated Sharpe.

## 5. Kết quả (`vnf.run`, chạy 1 lần, lookahead.ok = true)

| Cửa sổ | Sharpe | t NW | Điểm | Số lệnh | Tỉ lệ thắng | Max DD theo ký quỹ | Buy-and-hold: Sharpe / điểm |
|---|---|---|---|---|---|---|---|
| PRE | 0,69 (CI95 −0,12 đến 1,48) | 1,80 | +1.283 | 356 | 55,6% | −350% | 0,64 / +1.256 |
| OOS6 | −1,94 (CI95 −4,54 đến 0,47) | −1,33 | −339 | 23 | 43,5% | −103% | −1,52 / −244 |
| OOS3 | −3,06 | −1,77 | −255 | 14 | 35,7% | −77% | −3,03 / −226 |

"Lệnh" ở đây là một đoạn giữ cùng một mức vị thế; mỗi lần đổi tỷ trọng tính là một lệnh. Max DD theo ký quỹ tính bằng lũy kế lợi nhuận trên ký quỹ 20%. Với w tối đa bằng 2, mức −350% trên PRE là đợt sụt năm 2022 của chuỗi cộng dồn.

Biến thể:

| Biến thể | Sharpe PRE | Sharpe OOS6 | Sharpe OOS3 | Điểm OOS6 |
|---|---|---|---|---|
| Buy-and-hold 1 hợp đồng | 0,64 | −1,52 | −3,03 | −244 |
| HAR, p = 2 (1/phương sai) | 0,67 | −1,89 | −2,87 | −398 |
| HAR, p = 1 + SMA200 | 0,74 | −2,07 | −1,37 | −249 |
| Buy-and-hold + SMA200 | 0,73 | −2,07 | −1,47 | −203 |

Độ nhạy chi phí: Sharpe PRE là 0,71 với 0 tick và 0,68 với 2 tick; OOS6 là −1,93 và −1,95. Chi phí không phải vấn đề, vì vòng quay thấp.

Lãi lỗ từng tháng trong OOS (điểm):

| 2026-06 | 2026-07 | 2026-08 | 2026-09 | 2026-10 | 2026-11 | 2026-12 |
|---|---|---|---|---|---|---|
| +1 | −182 | +96 | −74 | −84 | −104 | +8 |

Sharpe từng năm trên PRE:

| 2018* | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (đến tháng 5) |
|---|---|---|---|---|---|---|---|---|
| −1,94 | 0,35 | 1,20 | 1,63 | −1,40 | 1,32 | 0,93 | 1,31 | −0,30 |

*Năm 2018 chưa đủ lịch sử nên w = 1, trùng với buy-and-hold.

### Phân rã: timing hay chỉ giảm exposure?
Hồi quy lợi nhuận ngày của chiến lược lên lợi nhuận buy-and-hold (HAC, lag 5). Cột "Danh mục w̄ cố định" là danh mục giữ cố định tỷ trọng w̄ (bằng w̄ × buy-and-hold).

| Cửa sổ | w̄ | Lợi nhuận năm: chiến lược | Lợi nhuận năm: w̄ cố định | Vol: chiến lược / w̄ cố định | Alpha năm (t) | Beta |
|---|---|---|---|---|---|---|
| PRE | 1,09 | 18,0% | 18,7% | 26,0% / 29,5% | +2,3% (0,74) | 0,91 |
| OOS6 | 1,12 | −32,7% | −26,1% | 16,9% / 17,2% | −7,7% (−1,41) | 1,07 |
| OOS3 | 1,11 | −49,5% | −48,5% | 16,3% / 16,1% | −1,8% (−0,30) | 1,09 |

Trên PRE, lợi nhuận của chiến lược *thấp hơn* danh mục giữ cố định cùng exposure trung bình. Sharpe tăng chỉ vì vol giảm, chủ yếu nhờ né một phần năm 2022. Không có timing lợi nhuận.

Trong OOS6, tương quan giữa w và |r| ngày hôm sau là −0,15 (đúng hướng, w thấp khi biến động cao), nhưng tương quan giữa w và r là −0,12 (sai hướng: tỷ trọng cao trúng những ngày giảm). Thị trường giảm đều với vol thấp, nên chiến lược tăng đòn bẩy vào đúng xu hướng giảm.

## 6. Rủi ro và giới hạn
- Hiệu ứng đòn bẩy (biến động cao đi kèm lợi nhuận thấp) trên VN30 không ổn định. Các giai đoạn giảm với vol thấp và kéo dài, như 2026 hay một phần 2022, khiến quy tắc 1/vol *tăng* tỷ trọng.
- Chỉ có một chuỗi tài sản và khoảng 1.900 ngày PRE. CI95 của Sharpe PRE chứa 0. Có thiên lệch chọn mô hình: HAR được chọn sau 24 lần thử.
- Bản thân buy-and-hold chịu chi phí roll, phí qua đêm và basis. OOS 2026 là giai đoạn thị trường đi xuống, nên mọi chiến lược chỉ long đều thua; S09 không có cơ chế đứng ngoài.
- Vị thế phân số chỉ là mô phỏng; thực tế phải làm tròn theo số hợp đồng trên quy mô tài khoản. Ký quỹ cần cho w = 2 gấp đôi buy-and-hold.
- Dữ liệu chỉ có OHLCV 5 phút. RV bỏ qua nhiễu vi cấu trúc và thời gian nghỉ trưa (bỏ nến 11:30 và 12:55).

## 7. Kết luận và độ "tươi" của edge
Quản trị biến động trên VN30F1M **không tạo alpha**: trên PRE cải thiện nằm trong nhiễu và đến từ giảm vol, còn ngoài mẫu timing âm. Điều này khớp với phản biện của Cederburg et al. (2020) và Barroso & Detzel (2021). Giá trị còn lại là công cụ kiểm soát rủi ro và sizing (giảm vol, giảm đuôi trong khủng hoảng kiểu 2022), không phải nguồn lợi nhuận. Đánh giá: **alpha đã chết**, hoặc chưa từng tồn tại ở dạng thời gian thực, với tư cách chiến lược độc lập. Có thể dùng như lớp sizing cho chiến lược khác. Bộ lọc xu hướng SMA200 hữu ích hơn vol scaling trong việc giảm drawdown trên PRE, nhưng cũng âm trong OOS6.
