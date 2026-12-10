# S19 — Dual Thrust (breakout biến động trong ngày) trên VN30F1M

Nghiên cứu, không phải khuyến nghị đầu tư. Toàn bộ kết quả là mô phỏng.

## 1. Tóm tắt
- Kết luận: **có điều kiện**. Dual Thrust N=1, k1=0,3, k2=0,4 (điểm giữa vùng tham số ổn định trên PRE) cho Sharpe PRE 1,93 (t NW 5,7), OOS6 2,29 (+257 điểm, 145 lệnh), OOS3 2,42. Năm nào trong PRE cũng dương, và vùng tham số ổn định ở N nhỏ (N=1–2, k từ 0,2 đến 0,5).
- Điều kiện: OOS chỉ có 6 tháng nên t NW chỉ 1,79 và CI95 của Sharpe là [0,01; 4,5]. Lợi nhuận ngày tương quan 0,70–0,76 với baseline S00 (ORB15), nên đây là cùng một edge momentum trong ngày của VN30F chứ không phải nguồn alpha mới. Gộp hai chiến lược thì lợi ích đa dạng hoá rất ít.
- Bộ tham số "sách giáo khoa" (N=4, k=0,5) yếu hẳn (PRE 0,93, OOS3 −1,84). Trên VN30F, edge chỉ còn ở ngưỡng hẹp và nhạy.

## 2. Nguồn và thực tiễn quỹ
- Dual Thrust (Michael Chalek, thập niên 1980–90) là hệ breakout range kinh điển của CTA. Ở Trung Quốc nó trở thành chiến lược mẫu trên nền tảng quant (BigQuant, JoinQuant, FMZ), thường chạy với N≈4, k≈0,5–0,7 trên IF/IC. Mô tả: https://www.quantconnect.com/tutorials/dual-thrust-trading-algorithm ; https://bigquant.com/experimentshare/7a5e4d98e3b648ca921cc9cbc7133a76 (2021).
- R-Breaker: tương truyền do Richard Saidenberg công bố năm 1994 và từng nằm trong top hệ thống của Futures Truth. Nguồn: https://www.fmz.com/bbs-topic/5707 — **chưa kiểm chứng** từ nguồn gốc.
- Larry Williams volatility breakout (open ± k × range hôm trước): chủ yếu có trong sách và script cộng đồng (https://www.tradingview.com/script/vzWeDyXd-Volatility-Breakout-Strategy). Tôi không tìm được nghiên cứu học thuật kiểm định trên KOSPI200.
- Gao, Mao, Xu, Luo (2023), *Technological and Economic Development of Economy*: Dual Thrust có k1/k2 điều chỉnh theo chỉ số chú ý Baidu trên hợp đồng CSI500 (https://journals.vilniustech.lt/index.php/TEDE/article/view/18672). Tôi chưa đọc full text, nên chưa kiểm chứng con số lợi nhuận.
- Bằng chứng về suy giảm alpha và cấu trúc thị trường:
  - Tháng 9/2015 Trung Quốc siết hợp đồng chỉ số CSI300/500: giới hạn 10 hợp đồng mở mới mỗi ngày, ký quỹ 40%, phí đóng trong ngày tăng từ 0,015% lên 0,23%, khối lượng giảm khoảng 90% (https://www.qianzhan.com/indynews/detail/284/150907-de4e5046.html ; https://www.caixinglobal.com/2017-01-23/china-plans-to-relax-curbs-on-stock-index-futures-101048182.html). Với chiến lược trong ngày như Dual Thrust trên IF, mức phí này gần như xoá sạch edge trong 2015–2017. Các đợt nới lỏng 2017–2023 giảm phí dần. Tôi chưa tìm được backtest công bố nào đo riêng Dual Thrust sau năm 2015 (**chưa kiểm chứng**).
  - Kurth, Eisler, Rej, Bouchaud (2026), arXiv:2607.01550: sau 2008, lợi nhuận trend ngắn hạn gần như biến mất ở các hợp đồng tick nhỏ (do market making HFT) nhưng vẫn giữ được ở hợp đồng tick lớn (https://arxiv.org/abs/2607.01550). VN30F có tick 0,1 điểm trên mức giá khoảng 1.300–2.000 và tỉ trọng nhỏ lẻ cao, tức gần nhóm "tick lớn / ít HFT". Đây là lý do cấu trúc để edge còn sống.
  - Baltussen và cộng sự (JFE 2021): momentum trong ngày (nửa giờ cuối) bền vững trên hơn 60 hợp đồng, gắn với phòng hộ gamma (URL chưa kiểm chứng; tóm tắt qua kết quả tìm kiếm). Zarattini, Aziz, Barbon (2024), "Beat the Market" (SFI 24-97): breakout "noise area" trên SPY đạt Sharpe 1,33 net giai đoạn 2007–2024 (https://www.sfi.ch/de/publications/n-24-97-beat-the-market-an-effective-intraday-momentum-strategy-for-s-p500-etf-spy). Ngược lại, arXiv:2605.04004 (2026) ra kết quả null cho ORB và các tín hiệu OHLCV trong ngày trên Micro Nasdaq giai đoạn 2021–2025 (https://arxiv.org/abs/2605.04004).
  - Tổng hợp: trên thị trường phát triển, thanh khoản cao, nhiều HFT, breakout trong ngày thuần OHLCV phần lớn đã mất edge. Ở thị trường mới nổi, nhỏ lẻ chiếm đa số và chi phí thấp so với biến động, edge còn tồn tại.

## 3. Chuyển thể cho VN30F1M (`strategies/s19_dual_thrust.py`)
- Range = max(HH − LC, HC − LL), tính trên N=1 phiên đã hoàn tất gần nhất (daily điều chỉnh roll, build từ nến 5 phút có ATC). Với N=1: Range = max(H − C, C − L) của phiên trước; không dùng thông tin trong ngày.
- Open = giá mở nến 09:00. Ngưỡng trên = Open + 0,3·Range, ngưỡng dưới = Open − 0,4·Range.
- Tại giá đóng mỗi nến 5 phút: đóng cửa trên ngưỡng trên thì vị thế +1, dưới ngưỡng dưới thì −1, nếu không thì giữ trạng thái cuối, nghĩa là đảo chiều khi chạm ngưỡng đối diện. Khớp ở giá mở nến kế tiếp.
- Không có tín hiệu mới sau 14:15. Lệnh đóng phẳng quyết định lúc 14:20 (khớp 14:25), không giữ qua đêm hay qua ATC, không có stop riêng (ngưỡng đối diện đóng vai stop và đảo chiều). Kích thước cố định 1 hợp đồng.
- Biến thể (chốt trước khi chạy OOS): Larry Williams (N=1, range H−L, k=0,3); R-Breaker với hệ số cổ điển 0,35/0,07/0,25; Dual Thrust "sách giáo khoa" N=4, k=0,5; điểm đỉnh của lưới N=3, k=0,2.

## 4. Chọn tham số (chỉ bằng `vnf.dev_eval` trên PRE)
- Lưới Dual Thrust: N ∈ {1,2,3,4,5,7} × k1 ∈ {0,1; 0,2; 0,3; 0,4; 0,5; 0,7} × k2 cùng tập, tổng 216 cấu hình. Larry Williams: N ∈ {1,3} × k ∈ {0,2; 0,3; 0,4; 0,5; 0,6; 0,8}, 12 cấu hình. R-Breaker cổ điển: 1. **Trial count = 229.**
- Độ ổn định vùng tham số:
  - Sharpe trung vị toàn lưới 1,28; 71% cấu hình có Sharpe > 1.
  - Sharpe giảm đơn điệu khi N và k tăng: N=7, k1 ≥ 0,4 chỉ còn khoảng 0–0,5. Cả mặt N=1 nằm trong khoảng 1,0–2,0, phần lớn 1,6–2,0.
- Cách chọn: lấy cấu hình có Sharpe trung bình lân cận 3×3×3 cao nhất, không lấy điểm đỉnh. Kết quả là N=1, k1=0,3, k2=0,4: Sharpe tại điểm 1,90, trung bình lân cận 1,88, lân cận thấp nhất 1,71. Điểm đỉnh của lưới (N=3, k=0,2; Sharpe 2,04) nằm cạnh vùng có Sharpe 1,2–1,4 nên kém ổn định hơn.
- Deflated Sharpe ước tính với 229 trial: độ lệch chuẩn Sharpe giữa các trial là 0,45, nên Sharpe tối đa kỳ vọng do may mắn khoảng 1,27. DSR ≈ 0,97. Ước tính này bảo thủ vì các trial tương quan mạnh với nhau.
- Tham chiếu: S00 (ORB15) chạy bằng dev_eval cho Sharpe PRE 1,62.

## 5. Kết quả (`vnf.run`, phí 0,057 + trượt 1 tick mỗi chiều)

| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Tỉ lệ thắng | Điểm/lệnh | Max DD (ký quỹ) |
|---|---|---|---|---|---|---|---|
| PRE | 1,93 (CI95 1,39–2,46) | 5,68 | +2.562 | 1.970 | 49,9% | 1,30 | −63,6% |
| OOS6 | 2,29 (CI95 0,01–4,52) | 1,79 | +257,3 | 145 | 51,0% | 1,77 | −17,0% |
| OOS3 | 2,42 | 1,13 | +127,9 | 72 | 56,9% | 1,78 | −17,0% |

- Chi phí PRE 619 điểm, tức khoảng 24% lãi gộp. Profit factor 1,42 (PRE) và 1,40 (OOS6). Tỉ lệ thời gian có vị thế 54–61%.
- Độ nhạy chi phí (Sharpe):

| Kịch bản | PRE | OOS6 | OOS3 |
|---|---|---|---|
| 0 tick | 2,24 | 2,56 | 2,71 |
| 1 tick | 1,93 | 2,29 | 2,42 |
| 2 tick | 1,61 | 2,02 | 2,14 |

- Lãi/lỗ từng tháng OOS (điểm): 06: +27,6 · 07: +17,3 · 08: +84,4 · 09: +77,5 · 10: −10,8 · 11: +116,4 · 12 (đến ngày 07): −55,2.
- Sharpe từng năm PRE: 2018 4,01 (chỉ khoảng 3 tháng) · 2019 1,66 · 2020 1,53 · 2021 2,75 · 2022 2,48 · 2023 1,96 · 2024 1,25 · 2025 1,67 · 2026 (T1–T5) 1,42.
- Biến thể (Sharpe PRE / OOS6 / OOS3; điểm OOS6):

| Biến thể | PRE | OOS6 | OOS3 | Điểm OOS6 |
|---|---|---|---|---|
| Larry Williams N1 k0,3 | 1,81 | 3,04 | 3,67 | +307 |
| R-Breaker cổ điển | 1,12 | 2,35 | 1,71 | +143 (48 lệnh) |
| DT sách giáo khoa N4 k0,5 | 0,93 | 1,36 | −1,84 | +70 |
| DT điểm đỉnh lưới N3 k0,2 | 2,03 | 1,70 | 1,83 | +182 |

- So với S00: OOS6 gần như trùng (Sharpe 2,29, +258 điểm). Tương quan lợi nhuận ngày 0,70 (PRE) và 0,76 (OOS).
- Look-ahead: ok = true (6 lần cắt, trong đó 4 lần trong OOS). Chạy `vnf.run` một lần duy nhất, không chạy lại.

## 6. Rủi ro và giới hạn
- Quá khớp: 229 trial. Trong PRE vùng tham số tốt rộng và DSR cao, nhưng OOS chỉ khoảng 130 phiên, t NW 1,8, chưa đủ để khẳng định thống kê.
- Max DD theo ký quỹ trong PRE là −64% với 1 hợp đồng trên ký quỹ 20%. Nếu chạy đúng 1:1 với ký quỹ thì đòn bẩy quá cao, cần ít nhất 2–3 lần ký quỹ hoặc giảm size.
- Khớp ở giá mở nến 5 phút kế tiếp với 1 tick trượt. Ngày biến động mạnh có thể trượt nhiều hơn; ở mức 2 tick chiến lược vẫn dương.
- Dữ liệu chỉ có OHLCV 5 phút, chuỗi liên tục điều chỉnh ngược. Range của ngày đổi hợp đồng dùng chênh F2M−F1M nên có thể lệch nhẹ.
- Khoảng 1 lệnh mỗi ngày nên nhạy với thay đổi phí/thuế phái sinh và với vi cấu trúc. Nếu HFT hoặc market maker tham gia VN30F (ví dụ khi KRX vận hành ổn định hay có sản phẩm mới), edge có thể suy giảm như cơ chế Kurth et al. mô tả.
- Không thêm được tính đa dạng: chiến lược trùng edge với ORB15 (S00).

## 7. Kết luận: độ "tươi" của edge
- **Còn sống, có dấu hiệu suy giảm nhẹ.** Sharpe năm giảm từ 2,5–2,75 (2021–2022) xuống 1,25–1,67 (2024–2026). OOS6 vẫn dương 5/7 tháng.
- Trên CSI300/IF, Dual Thrust gần như bị vô hiệu hoá sau 2015, nhưng nguyên nhân chính là chi phí và quy định, không phải crowding. Trên thị trường phát triển, breakout trong ngày thuần OHLCV phần lớn đã chết. VN30F vẫn là thị trường tick lớn, nhỏ lẻ chiếm đa số, nên momentum trong ngày còn tồn tại.
- Đề xuất: xem Dual Thrust/Larry Williams như một cách triển khai khác của cùng edge ORB, không cộng dồn vốn với S00. Theo dõi Sharpe cuốn chiếu 6 tháng và dừng nếu dưới 0 trong 2 quý liên tiếp.
