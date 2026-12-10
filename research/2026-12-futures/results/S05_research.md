# S05 — Market intraday momentum cuối phiên (Baltussen r_ROD → ATC) trên VN30F1M

## 1. Tóm tắt
- Kết luận: **có điều kiện / nghiêng về trượt ở OOS**. Dạng Baltussen (lợi nhuận từ ATC hôm trước tới 14:00 dự báo 14:00 → ATC) mạnh trên PRE (Sharpe 1,54, t NW 3,87, 956 lệnh, dương 7/8 năm đủ dữ liệu), nhưng OOS6 chỉ Sharpe 0,37 (+31 điểm, t 0,23) và OOS3 −0,21.
- Dạng Gao (30 phút đầu dự báo cuối phiên) không có hiệu ứng ở VN30F trên PRE (Sharpe ≈ 0), khớp nghiên cứu 2026-11.
- Phần lợi nhuận ở OOS nằm ở đoạn khớp lệnh liên tục 14:00–14:25; đoạn ATC (14:25 → giá ATC) thua lỗ trong OOS. 2026 tháng 1–5 (cuối PRE) đã âm (Sharpe −0,88). Edge: **đang suy giảm**, chưa chết hẳn.

## 2. Nguồn và thực tiễn quỹ
- Gao, Han, Li & Zhou (2018), "Market intraday momentum", JFE 129(2): SPY 1993–2013, lợi nhuận 30 phút đầu dự báo 30 phút cuối (R² ~1,6%). https://c.mql5.com/forextsd/forum/173/intraday_momentum_-_the_first_half-hour_return_predicts_the_last_half-hour_return.pdf
- Baltussen, Da, Lammers & Martens (2021), "Hedging demand and market intraday momentum", JFE 142(1): 377–403. >60 hợp đồng tương lai 1974–2020; lợi nhuận "phần còn lại của ngày" (đóng cửa hôm trước → 30 phút trước đóng cửa) dự báo 30 phút cuối, đảo chiều vài ngày sau; cơ chế: phòng hộ gamma âm của market maker quyền chọn và tái cân bằng leveraged ETF; hiệu ứng mạnh khi gamma dealer âm, yếu khi gamma dương. https://repub.eur.nl/pub/131621 , https://econpapers.repec.org/RePEc:eee:jfinec:v:142:y:2021:i:1:p:377-403
- Bằng chứng châu Á: "Market intraday momentum: APAC evidence" (Pacific-Basin Finance Journal 2023) — có ở Trung Quốc, Nhật; yếu ở Hàn Quốc; không có ở Hong Kong, Singapore. https://ideas.repec.org/a/eee/pacfin/v80y2023ics0927538x2300152x.html
- Suy giảm ở Mỹ: một bài Risks (MDPI, 2024) tổng quan dẫn Rosa cho thấy khả năng dự báo giảm sau 2013 và phụ thuộc chế độ biến động. https://mdpi.com/2227-9091/12/11/180
- 0DTE (từ 2022): nghiên cứu được Quantpedia tóm tắt cho rằng gamma ròng dương của market maker trong ngày có 0DTE làm giảm momentum nội ngày và biến động (https://quantpedia.com/do-sp500-0dtes-options-increase-market-volatility/ — không mở được toàn văn, chưa kiểm chứng chi tiết). Một luận văn Princeton 2026 không ủng hộ kênh gamma là cơ chế chính (chưa kiểm chứng).
- Thực tiễn: Zarattini, Aziz & Barbon (2024, SFI WP 24-97) "Beat the Market" — momentum nội ngày SPY với "noise area" 14 ngày, Sharpe 1,33 net 2007–2024 (số liệu từ tóm tắt, chưa kiểm chứng). https://www.sfi.ch/de/publications/n-24-97-beat-the-market-an-effective-intraday-momentum-strategy-for-s-p500-etf-spy . Không tìm thấy whitepaper quỹ công khai về tham số cụ thể.
- Việt Nam: không tìm thấy nghiên cứu học thuật về 30 phút cuối VN30F. Lưu ý cơ chế gamma/leveraged ETF gần như không tồn tại ở VN (không có quyền chọn chỉ số, không có leveraged ETF), nên nếu có hiệu ứng thì nguồn gốc khác (dòng tiền nhỏ lẻ, phòng hộ chứng quyền có đảm bảo, quỹ ETF khớp ATC).
- WebFetch tới nd.edu và quantpedia.com bị chặn mạng trong phiên, nên chỉ dựa trên tóm tắt kết quả tìm kiếm.

## 3. Chuyển thể cho VN30F1M (cấu hình chốt)
- Tín hiệu: r_ROD = c(nến 13:55, tức giá 14:00) / giá ATC phiên trước − 1 (chuỗi điều chỉnh roll).
- Điều kiện biến động: chỉ vào khi |r_ROD| ≥ 0,75 × trung bình |r_ROD| của 20 phiên trước.
- Vào: quyết định tại đóng nến 13:55 → khớp giá mở nến 14:00. Vị thế = sign(r_ROD) × 1 hợp đồng.
- Thoát (chính): mục tiêu 0 tại nến 14:25 → khớp giá ATC (giữ qua nến ATC). Biến thể thoát 14:25: mục tiêu 0 tại nến 14:20 → khớp mở nến 14:25.
- Không stop, không giữ qua đêm, tối đa 1 lệnh/ngày.

## 4. Chọn tham số (chỉ dev_eval trên PRE)
Trial count = **13** cấu hình dev_eval (+1 phân tích thăm dò tương quan/nhóm ngũ phân vị trên PRE). Sharpe PRE (1 tick):

| Cấu hình | SR | t NW | Lệnh |
|---|---|---|---|
| r_ROD, không lọc, ATC | 1,22 | 3,20 | 1874 |
| r_ROD, không lọc, thoát 14:25 | 0,47 | 1,34 | 1874 |
| Gao (ATC trước→09:30), ATC | 0,01 | 0,03 | 1864 |
| Gao, thoát 14:25 | −0,46 | −1,30 | 1864 |
| K=0,5 / **0,75** / 1,0 / 1,5, ATC | 1,48 / **1,54** / 1,45 / 1,07 | 3,85 / 3,87 / 3,92 / 2,82 | 1190 / 956 / 718 / 440 |
| K=1,0, thoát 14:25 | 0,80 | 2,36 | 718 |
| Lọc khối lượng (vol 09:00–13:55 ≥ TB20) | 0,76 | 1,94 | 827 |
| K=1,0 + lọc khối lượng | 0,85 | 2,26 | 417 |
| Vào 13:45 | 1,20 | 3,12 | 1875 |
| K=1,0, lookback 60 | 1,21 | 3,03 | 657 |

Chọn K=0,75 (giữa vùng ổn định 0,5–1,0). Lọc khối lượng làm xấu đi nên bỏ. 4 biến thể chọn trước OOS: không lọc, thoát 14:25, K=1,0, dạng Gao.

**Chạy lại do lỗi code**: lần `vnf.run` đầu tiên có lỗi thay chuỗi khiến VOLK = 0,75 (lọc khối lượng vô tình bật, cả ở biến thể). Kết quả lần lỗi: PRE 1,40 / OOS6 0,13 / OOS3 −0,64. Đã sửa về cấu hình đã chốt (VOLK = 0) và chạy lại; cả hai lần nằm trong run_log.jsonl. Không thay đổi tham số nào khác.

## 5. Kết quả (lookahead.ok = true, 6 mốc cắt)

| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Tỉ lệ thắng | Điểm/lệnh | Max DD (ký quỹ) |
|---|---|---|---|---|---|---|---|
| PRE | 1,54 (CI95 0,86–2,14) | 3,87 | 1499,6 | 956 | 54,3% | 1,57 | −52,5% |
| OOS6 | 0,37 (CI95 −2,11–3,49) | 0,23 | 31,0 | 72 | 56,9% | 0,40 | −22,1% |
| OOS3 | −0,21 | −0,08 | −7,9 | 39 | 53,8% | −0,20 | −22,1% |

Độ nhạy chi phí (Sharpe PRE / OOS6 / OOS3): 0 tick 1,74 / 0,58 / 0,02; 2 tick 1,34 / 0,16 / −0,44.

Lãi lỗ OOS theo tháng (điểm): 06: −22,3; 07: +23,2; 08: +37,9; 09: −4,0; 10: +30,8; 11: −20,1; 12 (tới 07/12): −14,7.

Sharpe từng năm PRE: 2018 (Q4) 0,05; 2019 1,02; 2020 2,25; 2021 2,69; 2022 1,38; 2023 0,69; 2024 1,34; 2025 2,18; 2026 (T1–5) −0,88.

Biến thể (PRE / OOS6 / OOS3 Sharpe; điểm OOS6):
- Không lọc, ATC: 1,22 / −0,39 / −0,25; −33,5 điểm.
- K=0,75 thoát 14:25: 0,97 / 2,20 / 2,29; +95,6 điểm (t OOS6 1,60).
- K=1,0, ATC: 1,45 / 0,87 / 1,18; +51,4 điểm.
- Gao, ATC: 0,01 / −1,47 / −0,07; −126,4 điểm.

Nhận xét: cùng tín hiệu, thoát 14:25 kiếm +95,6 điểm còn thoát ATC chỉ +31 → đoạn 14:25→ATC mất khoảng −65 điểm trong OOS (ở PRE đoạn này đóng góp ~+900 điểm). Đây là quan sát sau OOS, không dùng để chỉnh lại cấu hình.

## 6. Rủi ro và giới hạn
- Chỉ OHLCV 5 phút; giá ATC giả định khớp toàn bộ với trượt 1 tick (thực tế lệnh ATC không có trượt nhưng không chắc khớp hết khi khối lượng ATC nhỏ).
- Ở VN không có gamma dealer/leveraged ETF, cơ chế Baltussen không áp dụng trực tiếp; hiệu ứng PRE có thể do dòng tiền ATC của quỹ/chứng quyền và tâm lý nhỏ lẻ — không ổn định theo thời gian.
- 13 cấu hình thử: t PRE 3,87 vẫn đáng kể sau hiệu chỉnh đa kiểm định, nhưng K=0,75 là đỉnh trên PRE (thiên lệch chọn nhẹ).
- OOS chỉ 72 lệnh: CI Sharpe OOS6 rất rộng (−2,1 đến 3,5), không đủ để bác bỏ hay xác nhận.
- Lần chạy đầu bị lỗi (xem mục 4).

## 7. Kết luận: độ tươi của edge
- Dạng Gao: **đã chết / chưa từng có** ở VN30F.
- Dạng Baltussen: sống tốt 2019–2025 trên PRE, nhưng suy yếu rõ từ 2026 (T1–5 âm, OOS6 gần hòa, OOS3 âm). Phần ATC — vốn là nguồn lợi nhuận chính trong PRE — đảo dấu ở OOS. Đánh giá: **đang suy giảm**. Không đủ điều kiện triển khai độc lập; nếu theo dõi tiếp thì nên xem phiên bản thoát 14:25 như giả thuyết mới cần kiểm định ngoài mẫu tương lai (không phải kết quả đã chứng minh).
