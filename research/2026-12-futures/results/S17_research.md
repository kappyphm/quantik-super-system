# S17 — Đảo chiều ngắn hạn (IBS / RSI(2) / VWAP z-score) trên VN30F1M

## 1. Tóm tắt
- Kết luận: **TRƯỢT.** Chiến lược chính (IBS ngày, giao dịch phiên kế tiếp từ mở cửa đến ATC, chỉ vào lệnh sau ngày có biên độ lớn) đạt Sharpe 1,15 trên PRE (t NW 2,83) nhưng âm ở OOS6 (−0,92, −69,8 điểm, 31 lệnh) và OOS3 (−0,36).
- RSI(2) kiểu Connors không có edge trên VN30F1M ngay cả ở PRE: ở tần suất ngày, phần chênh lệch giá qua đêm (gap) có tính quán tính. Đảo chiều nội ngày quanh VWAP/Bollinger lỗ nặng và đều qua các năm: thị trường nội ngày VN30F có quán tính, không đảo chiều.
- Edge IBS có thật trong lịch sử (phần trong phiên của ngày kế tiếp đảo chiều), nhưng yếu đi từ 2025 và không sống sót qua OOS. Không nên triển khai.

## 2. Nguồn và thực tiễn quỹ
- Connors & Alvarez (2008), *Short Term Trading Strategies That Work*: RSI(2) <5/10 thì mua, >90/95 thì bán, có lọc theo SMA200; kiểm định 1995–2007 trên cổ phiếu Mỹ và S&P 500, không tính chi phí. Tóm tắt và phản biện: CXO Advisory, https://cxoadvisory.com/technical-trading/a-few-notes-on-short-term-trading-strategies-that-work ; StockCharts, https://chartschool.stockcharts.com/table-of-contents/trading-strategies-and-models/trading-strategies/rsi-2
- Bằng chứng RSI(2) trên S&P 500 sau khi công bố còn mâu thuẫn: một backtest của nhà cung cấp dịch vụ (10/2016–10/2026, có chi phí) cho thấy tỉ lệ thắng cao nhưng CAGR chỉ ~1,7% so với ~13,5% của mua-và-giữ (https://backtrex.com/en/backtests/connors-rsi-2-sp-500); các blog khác vẫn khẳng định chiến lược còn hiệu quả (https://backtest.substack.com/p/the-2-period-rsi-a-simple-system). Chưa có nghiên cứu học thuật nào tách riêng giai đoạn sau công bố (chưa kiểm chứng).
- IBS: Pagonidis (2013/2014) trên ETF chỉ số (mua khi IBS<0,2, bán khi >0,8). Nghiên cứu năm 2023 trên ETF quốc gia: hiệu ứng chỉ kéo dài 1 ngày, suy giảm khi giữ vị thế lâu hơn hoặc khi tính IBS trên 2 ngày (arXiv 2306.12434, https://arxiv.org/abs/2306.12434). Kinlay: hiệu ứng IBS trên ETF chỉ số Mỹ chỉ xuất hiện vào ngày khối lượng cao và đã có dấu hiệu suy giảm (https://jonathankinlay.com/tag/xom). Trên ES/NQ/YM chỉ có backtest dạng blog (https://algotr.substack.com/p/the-mean-reversion-portfolio-that), chưa có nghiên cứu có hệ thống về alpha decay trên futures.
- Thay đổi chế độ tự tương quan: Lewellen (Dartmouth WP) cho thấy tự tương quan của lợi nhuận chuyển từ dương có ý nghĩa sang âm có ý nghĩa giữa hai nửa mẫu 60 năm (https://faculty.tuck.dartmouth.edu/images/uploads/faculty/jonathan-lewellen/Autocorrelations.pdf). Ở mức chỉ số, hiện tượng nội ngày là **quán tính**: Gao, Han, Li & Zhou (2018, JFE 129(2)) cho thấy nửa giờ đầu dự báo nửa giờ cuối, cả trên futures FTSE và EuroStoxx (https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414).
- Thị trường mới nổi: một nghiên cứu năm 2025 tìm thấy đảo chiều chuỗi thời gian theo ngày trên futures chỉ số Trung Quốc (https://bme.vgtu.lt/index.php/TEDE/article/download/22634/12772). Ở Việt Nam, một nghiên cứu về HOSE tìm thấy quán tính nội ngày, gắn với cơ cấu nhà đầu tư nhỏ lẻ và thanh khoản mỏng (https://jeb.ueb.edu.vn/index.php/jeb/article/download/395/295/2162). Chưa tìm thấy nghiên cứu về IBS hay RSI(2) trên VN30F.
- Thực tiễn quỹ: không tìm thấy whitepaper công khai của AQR, Man hay Robeco về IBS/RSI(2) trên chỉ số (chưa kiểm chứng). Các tài liệu dạng practitioner dùng ngưỡng IBS 0,2/0,8, giữ 1 ngày, đôi khi có lọc khối lượng hoặc biến động.

## 3. Chuyển thể cho VN30F1M (cấu hình chính)
- Dữ liệu ngày dựng từ nến 5 phút (`data.daily`, phiên đã hoàn tất, có cả ATC). IBS_d = (C−L)/(H−L) của phiên d; nếu H=L thì IBS = 0,5.
- Tín hiệu: IBS<0,2 thì +1 hợp đồng; IBS>0,8 thì −1; còn lại 0. Lọc phiên sôi động: chỉ giao dịch khi biên độ H−L của phiên d lớn hơn trung vị 20 phiên (tối thiểu 10 phiên).
- Thực thi: tín hiệu chốt tại nến ATC của phiên d, khớp ở giá mở 09:00 của phiên d+1. Mục tiêu về 0 được đặt ở nến 14:25 của phiên d+1, nên lệnh thoát khớp ở giá ATC. Vị thế không giữ qua đêm, nên không chịu phí qua đêm hay rủi ro gap. Lý do thiết kế: trên PRE, gap qua đêm sau ngày IBS cao lại có tính quán tính (+1,2 điểm), còn phần trong phiên kế tiếp mới đảo chiều (−1,5 điểm so với +1,6 điểm ở hai nhóm cực).
- Không dùng stop-loss, kích thước cố định 1 hợp đồng, thời gian có vị thế khoảng 28%.
- Biến thể (chọn trước khi chạy OOS): IBS không lọc; IBS lọc khối lượng (v > trung vị 20 phiên); RSI(2) 10/90 theo ngày qua `vnf.daily_to_bars`; VWAP z>2 nội ngày (fade, thoát khi z về 0 hoặc lúc 14:20).

## 4. Chọn tham số (chỉ dùng `vnf.dev_eval`, PRE). Trial count = 23
| Nhóm | Cấu hình đã thử | Sharpe PRE |
|---|---|---|
| IBS ngưỡng, thoát ATC | 0,2/0,8; 0,3/0,7; 0,15/0,85 | 0,90; 0,89; 0,75 |
| IBS thoát lúc 14:20 | 0,2/0,8 | 0,60 |
| IBS tuyến tính | vùng chết 0,4–0,6; không vùng chết | 0,92; 0,90 |
| IBS sizing theo biến động | voladj = 15 điểm | 0,64 |
| IBS lọc biên độ | 0,2/0,8; 0,3/0,7; tuyến tính 0,4–0,6 | **1,15**; 1,08; 1,11 |
| IBS lọc khối lượng | 0,2/0,8 | 1,07 |
| RSI(2) | 10/90; 10/90 + MA200 | −0,28; −0,41 |
| VWAP z, chuẩn hoá theo căn bậc hai | z 1,5 / 2 / 2,5; lọc vol thấp hoặc cao | −0,42 … −0,08 (rất ít lệnh) |
| VWAP z, chuẩn hoá theo độ lệch chuẩn của chính nó | z 1,5; 2 | −2,35; −1,58 |
| Bollinger 5 phút | z 2 thoát 0; z 2,5 thoát 0,5 | −2,69; −2,28 |

Hai lần chạy thêm ở 2 tick chỉ để kiểm tra chi phí, không tính là cấu hình mới. Bộ lọc "phiên sôi động" được chọn vì cả hai cách đo (biên độ và khối lượng) đều cải thiện kết quả, và phù hợp với quan sát của Kinlay.

## 5. Kết quả (`vnf.run`, một lần, lookahead.ok = true)
| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Tỉ lệ thắng | Max DD (ký quỹ) |
|---|---|---|---|---|---|---|
| PRE | 1,15 (CI95 0,47–1,86) | 2,83 | +1126 | 550 | 56,4% | −92% |
| OOS6 | −0,92 (CI95 −2,65–1,08) | −0,99 | −69,8 | 31 | 54,8% | −36% |
| OOS3 | −0,36 | −0,26 | −13,2 | 13 | 53,8% | −12% |

- Độ nhạy chi phí (Sharpe PRE / OOS6 / OOS3): 0 tick: 1,25 / −0,84 / −0,27; 2 tick: 1,05 / −1,00 / −0,45.
- Lãi lỗ từng tháng trong OOS (điểm): 06: +8,8; 07: −45,6; 08: −19,9; 09: −30,6; 10: +1,5; 11: +2,7; 12 (tính đến 07/12): +13,2.
- Sharpe từng năm PRE: 2018 −0,96 (mẫu ngắn); 2019 −0,45; 2020 2,52; 2021 1,22; 2022 0,65; 2023 2,23; 2024 1,24; 2025 0,92; 2026 (đến 05) 0,49.
- Biến thể (Sharpe PRE / OOS6 / OOS3): IBS không lọc 0,90 / −1,13 / −1,85; IBS lọc khối lượng 1,07 / 0,00 / −0,51; RSI(2) −0,28 / −0,76 / −0,24; VWAP z2 nội ngày −1,58 / −3,44 / −3,09.

## 6. Rủi ro và giới hạn
- Quá khớp: 23 cấu hình thử. Với Sharpe PRE 1,15 trên khoảng 7,6 năm, Deflated Sharpe vẫn có thể dương. Tuy vậy bộ lọc biên độ chỉ cải thiện so với bản gốc (0,90) ở mức nằm trong nhiễu, và kết quả OOS cũng không phân biệt được hai bản.
- OOS ngắn: chỉ 31 lệnh, nên CI95 của Sharpe OOS6 rộng (−2,65 đến 1,08) và vẫn bao gồm giá trị PRE. Tuy vậy cả 4 cách IBS đều không dương ở OOS3, nên đây là dấu hiệu nhất quán chứ không chỉ do xui.
- Max DD theo ký quỹ ở PRE lên tới −92% với 1 hợp đồng: biên độ dao động lớn so với lợi nhuận kỳ vọng khoảng 2 điểm mỗi lệnh.
- Dữ liệu chỉ có OHLCV, không có sổ lệnh. Vào lệnh ở giá mở 09:00 (ATO) có thể trượt giá lớn hơn 1 tick vào ngày biến động mạnh, đúng lúc bộ lọc cho phép vào lệnh. Thoát ở ATC thì khả thi.
- Kết quả âm của chiến lược nội ngày dùng tham số chưa tối ưu, nhưng mức lỗ lớn và đều qua các năm (t ≈ −5 đến −8) cho thấy hiệu ứng ngược chiều có thật: đảo chiều quanh VWAP thua có hệ thống. Kết quả này phù hợp với ORB/quán tính nội ngày.

## 7. Kết luận và độ "tươi" của edge
- IBS trên VN30F1M từng là một hiệu ứng thật (2020–2024: Sharpe 0,65–2,5, phần trong phiên của ngày kế tiếp đảo chiều). Sharpe đã giảm dần trong 2025 và nửa đầu 2026, rồi chuyển âm trong OOS6, với lỗ tập trung ở 07–09/2026.
- RSI(2) chưa từng hoạt động trên VN30F1M. Đảo chiều quanh VWAP trong phiên đi ngược bản chất thị trường, vốn có quán tính.
- Đánh giá: **alpha IBS đang suy giảm, có thể đã chết** ở dạng đơn giản. Tình trạng này giống với các báo cáo về suy giảm của IBS/RSI(2) trên chỉ số Mỹ sau khi được phổ biến. Không triển khai. Nếu theo dõi tiếp thì chỉ nên chạy thử giấy (paper trading) bản lọc khối lượng (OOS6 ≈ 0).
