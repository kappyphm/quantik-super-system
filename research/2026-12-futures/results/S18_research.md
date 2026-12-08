# S18 — Hiệu ứng lịch và đáo hạn trên VN30F1M

## 1. Tóm tắt
- Kết luận: **trượt** (với cấu hình chính đã chốt). Cấu hình chính "mua Thứ Ba ATC, bán Thứ Tư ATC" có PRE Sharpe 1,60 (t NW 4,5, dương cả 9 năm) nhưng OOS6 chỉ còn Sharpe 0,23 (+20 điểm, 26 lệnh), OOS3 −0,54.
- Trên PRE, các hiệu ứng lịch kinh điển (turn-of-the-month, pre-holiday chung, ngày đáo hạn) yếu và không ổn định; chỉ hiệu ứng ngày trong tuần (Thứ Hai âm, Thứ Tư dương) có ý nghĩa thống kê.
- Biến thể "bán Thứ Hai trong phiên + mua Thứ Ba ATC→Thứ Tư ATC" (chọn trước khi xem OOS) cho OOS6 Sharpe 2,07 (+228 điểm), nhưng 6 tháng quá ngắn để kết luận (t NW 1,45) và Thứ Hai trên PRE không ổn định theo năm.
- Mẫu OOS chỉ 26 phiên Thứ Tư: sai số chuẩn Sharpe ~1,4, nên OOS6 không bác bỏ được cả "edge còn" lẫn "edge đã chết".

## 2. Nguồn và thực tiễn quỹ
- Ariel (1987); Lakonishok & Smidt (1988); McConnell & Xu (2008), "Equity Returns at the Turn of the Month", FAJ 64(2) — TOM giải thích gần hết phần bù rủi ro thị trường Mỹ 1926–2005. https://ideas.repec.org/a/taf/ufajxx/v64y2008i2p49-64.html
- Han, Han & Tian (2025), "The disappearing turn-of-month effect", Finance Research Letters 71 — TOM biến mất hẳn sau 2001 ở Mỹ, quy cho chi phí giao dịch giảm (theo tóm tắt; chưa đọc toàn văn). https://ideas.repec.org/a/eee/finlet/v71y2025ics1544612324014909.html
- Fed Atlanta WP (2000): TOM trên S&P 500 futures biến mất sau 1990. https://fedinprint.org/item/fedawp/13394/original
- Marquering, Nisser & Valla (2006), Applied Financial Economics: hiệu ứng cuối tuần, ngày lễ, tháng Giêng suy yếu/biến mất sau khi công bố. https://econpapers.repec.org/RePEc:taf:apfiec:v:16:y:2006:i:4:p:291-302
- Quantpedia: TOM trên chỉ số (ngày cuối tháng → ngày thứ 3 tháng sau), pre-holiday; ghi nhận hiệu ứng lịch giảm từ cuối thập niên 1980, hay "trôi" sang ngày khác. https://quantpedia.com/strategies/turn-of-the-month-in-equity-indexes , https://quantpedia.com/strategies/pre-holiday-effect
- Stoll & Whaley (1987) về expiration-day; với VN: Nguyen, Truong & Friday (2021), IJFS 10(1):3 — lợi suất VN30 ngày đáo hạn thấp hơn ~0,13%/ngày (2017–2020), không ảnh hưởng biến động/khối lượng. https://mdpi.com/2227-7072/10/1/3
- Truong & Friday (2021), IJFS 9(3):43 — hiệu ứng ngày trong tuần ở HOSE chỉ có trước khi có phái sinh. https://mdpi.com/2227-7072/9/3/43
- Tết: nghiên cứu 2010–2019 (Tạp chí ĐH Mở TP.HCM, 2020) thấy lợi suất dương trước Tết; Truong, Friday & Nguyen (2025, JRFM 18(8):448) không thấy khác biệt sau Tết. https://doaj.org/article/1c7d666a3a7e405c9b48b43d12762135 , https://mdpi.com/1911-8074/18/8/448
- ETF/VN30 rebalancing: quỹ ETF giao dịch ở phiên trước ngày hiệu lực rổ mới (theo các báo cáo ETF của VNDirect/KIS); không tìm được nguồn về áp lực ATC lên chỉ số (chưa kiểm chứng). Một lần đọc báo cáo ACBS bị chặn do giới hạn kiểm tra an toàn tên miền.
- Thực tiễn quỹ: không tìm được whitepaper quỹ quant lớn triển khai hiệu ứng lịch như chiến lược độc lập; thường chỉ dùng làm bộ lọc/điều chỉnh thời điểm thực thi (chưa kiểm chứng). Bằng chứng chung: ở thị trường phát triển các hiệu ứng lịch đã suy giảm mạnh hoặc biến mất sau khi công bố.

## 3. Chuyển thể cho VN30F1M (cấu hình chính)
- Mục tiêu +1 hợp đồng đặt ở nến 14:25 của phiên **Thứ Ba** (khớp tại giá ATC Thứ Ba), giữ qua đêm và cả phiên **Thứ Tư**, mục tiêu 0 ở nến 14:25 Thứ Tư (khớp tại ATC Thứ Tư). Không stop, không vol-targeting, size 1.
- Chỉ dùng lịch: thứ trong tuần, ngày làm việc kế tiếp suy từ lịch dương + lễ cố định theo luật (01/01, 30/04, 01/05, 02/09) + cửa sổ Tết quanh ngày mùng 1 âm lịch (bảng ngày Tết thiên văn biết trước hàng chục năm). Nếu ngày làm việc kế tiếp không phải Thứ Tư (ví dụ lễ 02/09) thì không vào lệnh. Không dùng giá để ra tín hiệu.
- Biến thể (chọn trước OOS): WED_ID (chỉ trong phiên Thứ Tư, mở cửa→ATC); MON_SHORT+WED_CC (thêm bán 1 HĐ trong phiên Thứ Hai, mở cửa→ATC); TOM (giữ từ ATC phiên trước phiên cuối tháng tới ATC phiên thứ 3 tháng sau); ALL5 (Thứ Hai bán + Thứ Tư mua + TOM + trước Tết + chiều ngày đáo hạn 13:00→ATC, cộng dồn, kẹp ±2).
- Trước Tết: phiên cuối = ngày làm việc cuối cùng ≤ mùng 1 − 3 ngày (khớp 8/8 năm PRE; quy tắc rút ra trên PRE). Không có Tết trong OOS.

## 4. Quy trình chọn tham số và trial count
- Khám phá trên PRE (dữ liệu < 2026-06-01): ~25 cờ lịch (5 thứ, trước/sau lễ, trước/sau Tết, TOM, ngày/tuần đáo hạn, ngày roll, vị trí phiên 1–5 đầu tháng, 1–4 cuối tháng, tuần cuối T1/T7 (rổ VN30), Thứ Sáu tuần 3 tháng quý (review ETF)) × 6 đoạn lợi suất (đóng-đóng, qua đêm, trong phiên, sáng, chiều, ATC) ≈ 150 phép so sánh trung bình.
- dev_eval 8 cấu hình: WED_ID 1,18; WED_CC 1,54; MON_SHORT 0,78; MON+WED_CC 1,61; TOM 1,02; PRETET 0,68 (8 lệnh); EXP_PM 0,47; ALL5 2,04.
- **Trial count = 158** (≈150 so sánh + 8 cấu hình; số phép thử độc lập hiệu dụng thấp hơn nhiều, ước ~30).
- Chọn WED_CC làm chính vì ổn định nhất (Sharpe dương cả 9 năm, không cộng dồn thành phần chọn sau khi xem kết quả), dù ALL5 có Sharpe PRE cao hơn. Ngưỡng Sharpe kỳ vọng tối đa dưới giả thuyết không với N=158 trên ~7,6 năm ≈ √(2 ln 158)/√7,6 ≈ 1,15; PRE 1,60 vượt ngưỡng này nhưng không nhiều.

## 5. Kết quả (vnf.run, 1 lần, lookahead.ok = true)
| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Tỉ lệ thắng | Max DD ký quỹ |
|---|---|---|---|---|---|---|
| PRE | 1,60 (CI95 0,97–2,23) | 4,48 | +1394 | 383 | 58,7% | −37,7% |
| OOS6 | 0,23 (CI95 −2,37–2,72) | 0,17 | +20,0 | 26 | 50,0% | −19,3% |
| OOS3 | −0,54 | −0,27 | −21,3 | 13 | 38,5% | −19,3% |

- Độ nhạy chi phí (Sharpe PRE/OOS6/OOS3): 0 tick 1,70/0,30/−0,48; 2 tick 1,50/0,17/−0,61. Chi phí nhỏ so với biên (≈3,6 điểm/lệnh PRE).
- Lãi lỗ tháng OOS (điểm): 06 +23,3; 07 −28,9; 08 +46,9; 09 −16,0; 10 +22,1; 11 −14,6; 12 (đến 07/12) −12,8.
- Sharpe từng năm PRE: 2018 1,30; 2019 0,48; 2020 1,12; 2021 1,90; 2022 1,28; 2023 1,48; 2024 1,71; 2025 2,25; 2026 (T1–T5) 3,99.
- Biến thể (Sharpe PRE / OOS6 / OOS3; điểm OOS6): WED_ID 1,19 / 0,01 / −0,69 (+2); MON_SHORT+WED_CC 1,69 / 2,07 / 2,26 (+228); TOM 1,01 / −0,81 / −1,25 (−64); ALL5 2,10 / 1,27 / 0,55 (+166).

## 6. Rủi ro và giới hạn
- Data mining: hiệu ứng Thứ Tư được tìm ra sau khi quét ~150 phép so sánh; không có cơ chế kinh tế được kiểm chứng (giả thuyết: chu kỳ thanh toán T+2 cổ phiếu và dòng tiền nhỏ lẻ — chưa kiểm chứng). Biến thể tốt nhất OOS (MON_SHORT) dựa trên thành phần Thứ Hai vốn không ổn định theo năm trên PRE — không nên coi là bằng chứng.
- Mẫu nhỏ: OOS6 chỉ 26 lệnh; pre-Tết chỉ 8 sự kiện; ngày đáo hạn 88 sự kiện.
- Lịch lễ: cửa sổ Tết và danh sách lễ cố định là xấp xỉ; ngày nghỉ bù thực tế (do Chính phủ công bố trước) có thể khác, gây vào lệnh sai vài ngày/năm. Không dùng danh sách lễ tương lai.
- Chuỗi liên tục điều chỉnh ngược; giữ qua đêm Thứ Ba có rủi ro gap; quy mô 1 HĐ khớp ATC là khả thi về thanh khoản.
- Harness: không phát hiện lỗi. Lưu ý dev_eval (Sharpe 1,54) và vnf.run PRE (1,60) chênh nhẹ do dev_eval cắt dữ liệu ở nến PRE cuối.

## 7. Kết luận về độ "tươi" của edge
- TOM: **đã chết/đảo chiều** trên VN30F1M (Sharpe năm 2024–2026 ≤ 0, OOS âm) — khớp với tài liệu quốc tế.
- Pre-holiday chung, đáo hạn, tái cơ cấu rổ: không có edge đáng kể trên PRE.
- Ngày trong tuần (Thứ Tư dương): mạnh và ổn định trên PRE nhưng OOS6 gần 0 — **đang suy giảm hoặc là sản phẩm quá khớp**; chưa đủ dữ liệu để kết luận đã chết. Không đề xuất giao dịch độc lập; có thể dùng như bộ lọc lịch phụ và theo dõi thêm ≥ 12 tháng.
