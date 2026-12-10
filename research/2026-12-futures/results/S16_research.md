# S16 — Lead-lag futures / chỉ số VN30 / cổ phiếu trụ (VN30F1M)

## 1. Tóm tắt
- Kết luận: **trượt / có điều kiện yếu**. Futures dẫn chỉ số (không khai thác được nếu không giao dịch rổ); chiều ngược lại (chỉ số → futures) có ở khung 1 phút nhưng đã suy giảm mạnh (tương quan trễ 1 phút 0,21 năm 2021 → 0,04 năm 2026) và không dùng được trong harness 5 phút.
- Tín hiệu chọn: độ lệch basis nội ngày (premium F1M − VN30 so với EWM của nó) tiếp diễn 1 nến. PRE Sharpe 0,79 (t NW 1,88; CI95 [0,01; 1,42]), nhưng phân rã rõ: 2020–2021 SR 1,5–1,8, 2023 0,26, 2024 −0,79.
- OOS6 SR 2,12 (+54,3 điểm, 69 lệnh, t NW 1,51 — không có ý nghĩa thống kê); OOS3 SR −1,34 (−9,6 điểm). Toàn bộ lãi OOS nằm ở tháng 7–8/2026. Biên lãi mỏng, nhạy chi phí (2 tick: PRE SR 0,26).

## 2. Nguồn và thực tiễn
- Stoll & Whaley (1990), "The Dynamics of Stock Index and Stock Index Futures Returns", JFQA 25(4): futures S&P 500 dẫn chỉ số ~5 phút, đôi khi chỉ số dẫn ngược. https://www.cambridge.org/core/product/6C0C02141F02160D48AB9CA1FDFB2785
- Hasbrouck (1995) information share, J. Finance: https://www.bauer.uh.edu/rsusmel/phd/hasbrouck95.pdf ; Hasbrouck (2003) E-mini chiếm phần lớn price discovery S&P 500/Nasdaq-100 (bản working paper NYU: https://archive.nyu.edu/jspui/bitstream/2451/27374/2/FIN-00-046.pdf); Hasbrouck (2021, J. Financial Econometrics 19(3)) cho thấy IS phụ thuộc mạnh vào độ phân giải thời gian (1 giây vs micro giây): https://econpapers.repec.org/RePEc:oup:jfinec:v:19:y:2021:i:3:p:395-430.
- CSI 300: futures dẫn chỉ số 0–5 phút, mức dẫn giảm khi biến động cao (kết quả tìm kiếm, chưa đọc toàn văn): https://pmc.ncbi.nlm.nih.gov/articles/PMC9107071
- Việt Nam (dữ liệu ngày, không có nghiên cứu nội ngày nào tìm được): Nhung (2019, IMFI) VECM 2017–2019, price discovery của VN30F rõ khi thị trường giảm: https://businessperspectives.org/images/pdf/applications/publishing/templates/article/assets/12881/IMFI_2019_04_Nhung.pdf ; Nguyễn Thị Huyền Mỹ & Trương Đông Lộc (2022, Tạp chí Ngân hàng 247): Granger một chiều từ cơ sở → futures (dữ liệu ngày 2017–2022): https://hvnh.edu.vn/medias/tapchi/vi/12.2022/system/archivedate/f4ad31b6_2446%20Nguy%E1%BB%85n%20Th%E1%BB%8B%20Huy%E1%BB%81n%20M%E1%BB%B9,%20Tr%C6%B0%C6%A1ng%20%C4%90%C3%B4ng%20L%E1%BB%99c%20s%E1%BB%91%20247%20th%C3%A1ng%2012%20n%C4%83m%202022.pdf ; Tran & Le (2025, JEBS 10): VN30F1M dẫn VN30 ngắn hạn (VECM): https://vjol.vista.gov.vn/TCHVNH-Hanoi/article/view/123890 . Các kết quả này mâu thuẫn và đều dùng dữ liệu ngày.
- KRX lên sóng HOSE 05/05/2025: https://vietnamnews.vn/economy/1717047/krx-system-officially-goes-live.html . Không tìm được nghiên cứu về tác động lên lead-lag (chưa kiểm chứng).
- Thực tiễn quỹ: lead-lag futures–cash là chiến lược HFT/arb (độ trễ ms–giây), không phải chiến lược CTA; không có whitepaper công khai về tham số. Alpha theo tài liệu suy giảm theo tốc độ hạ tầng (Hasbrouck 2021).

## 3. Bằng chứng thực nghiệm lead-lag (dữ liệu repo)
Tương quan chéo lợi nhuận F1M (raw) và VN30, trong phiên 09:20–14:30, cả hai chuỗi đóng dấu giờ mở nến:
| Năm | 5p: corr(f_t, i_{t+1}) futures→index | 5p: corr(f_{t+1}, i_t) | 1p: index→futures (trễ 1) | 1p: đồng thời |
|---|---|---|---|---|
| 2020 | 0,36 | 0,03 | 0,20 | 0,24 |
| 2021 | 0,37 | 0,00 | 0,21 | 0,29 |
| 2022 | 0,23 | 0,01 | 0,10 | 0,44 |
| 2023 | 0,18 | −0,04 | 0,11 | 0,48 |
| 2024 | 0,22 | −0,01 | 0,10 | 0,46 |
| 2025 | 0,15 | −0,05 | 0,05 | 0,54 |
| 2026 | 0,18 | −0,02 | 0,04 | 0,50 |
- Futures dẫn chỉ số 1–3 phút, ổn định. Chỉ số dẫn futures 1 phút giảm từ 0,21 xuống 0,04; tương quan đồng thời tăng 0,24 → 0,54 → thị trường đồng bộ hơn, lead-lag nhanh bị arbitrage. Sau KRX (2025–2026) mức thấp nhất, phù hợp giả thuyết alpha decay, nhưng xu hướng đã bắt đầu từ 2022 (không tách được hiệu ứng KRX).
- Breadth/VNINDEX: chênh lệch lợi nhuận 5p VNINDEX − VN30 dự báo futures dương 2020–2025 (top−bottom 5% ~+0,4–1,1 điểm/3 nến), đảo dấu mạnh 2026.
- data.stocks5 chỉ có từ 2026-09-08 (20/30 mã): kiểm tra phụ trên OOS3 — breadth VN30 (tỉ lệ mã tăng trong nến) và rổ ngân hàng không dự báo futures (corr nến kế tiếp 0,000 và 0,003, n=2.560). Không dùng trong chiến lược.

## 4. Quy tắc chiến lược (strategies/s16_lead_lag.py)
- basis_t = F1M raw close − VN30 close (nến 5p cùng nhãn; nến ATC bỏ). bdev = basis − EWM(basis, span 6) reset mỗi phiên. z = bdev / std cuộn 2.000 nến của bdev (chỉ quá khứ).
- 09:20 ≤ nhãn ≤ 14:10: z > 2,5 → long 1 HĐ; z < −2,5 → short 1 HĐ; giữ 1 nến (gia hạn nếu có trigger mới); phẳng từ 14:20; không qua đêm. Không stop riêng (giữ 5–10 phút). Trước 2020-05 không có idx5 → không giao dịch.
- Biến thể (chọn trước OOS): basis_K3 (ngưỡng 3,0); breadth_vni_vn30_K3H6 (z của chênh lệch lợi nhuận 5p VNINDEX − VN30, ngưỡng 3, giữ 6 nến).

## 5. Chọn tham số (chỉ dev_eval/PRE)
- Lưới basis: span {6,12,24} × K {2,2,5,3} × H {1,3,6} = 27; lưới breadth: span {1,6} × K {2,5,3} × H {3,6} = 8. **Trial count = 35.**
- H=3/6 hầu hết lỗ; H=1 với K≥2,5 dương. Chọn span 6, K 2,5, H 1 (SR PRE cao nhất 0,80). Với 35 lần thử, SR 0,79 trên ~6 năm thực có không vượt Deflated Sharpe.

## 6. Kết quả (vnf.run, 1 lần, lookahead ok = true)
| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Thắng | MaxDD ký quỹ |
|---|---|---|---|---|---|---|
| PRE | 0,79 | 1,88 | 276,6 | 1.027 | 50,2% | −28,6% |
| OOS6 | 2,12 | 1,51 | 54,3 | 69 | 50,7% | −4,1% |
| OOS3 | −1,34 | −0,64 | −9,6 | 36 | 41,7% | −4,1% |
- Chi phí: 0 tick PRE/OOS6/OOS3 SR 1,29/2,64/−0,34; 2 tick 0,26/1,59/−2,24. PRE: lãi gộp 599 điểm, chi phí 322 điểm.
- OOS theo tháng (điểm): 06: +1,4; 07: +32,4; 08: +30,2; 09: −6,6; 10: +5,7; 11: −11,1; 12 (đến 07/12): +2,3.
- Sharpe PRE theo năm: 2020 1,46; 2021 1,80; 2022 0,68; 2023 0,26; 2024 −0,79; 2025 0,53; 2026 (đến 05) 1,42.
- Biến thể: basis_K3 PRE 0,65 / OOS6 3,24 (26 lệnh) / OOS3 1,30; breadth PRE 0,40 / OOS6 −2,07 / OOS3 −1,12.
- Exposure ~1,4% số nến; CI95 Sharpe OOS6 [−1,0; 4,2].

## 7. Rủi ro và giới hạn
- Harness cắt dữ liệu 1 phút tại nhãn nến 5p (cut), nên quyết định ở đóng nến 5p không dùng được 4 nến 1 phút cuối đã đóng — loại bỏ đúng phần lead-lag 1 phút còn sót. Đây là thận trọng của harness, không phải lỗi, nhưng làm họ chiến lược này bị đánh giá ở độ phân giải quá thô.
- Chỉ số VN30 là giá tính toán, có thể "stale" do cổ phiếu khớp không liên tục; basis 5p mang nhiễu vi cấu trúc, giá khớp ở open nến kế tiếp có thể đã hấp thụ tín hiệu (thực tế trượt có thể > 1 tick đúng lúc tín hiệu mạnh).
- OOS6 dương dựa vào 2 tháng (07–08), số lệnh ít, không có ý nghĩa thống kê; OOS3 âm. Quá khớp lưới (35 thử) khả dĩ.
- stocks5 chỉ có 3 tháng → không kiểm định được lead-lag cổ phiếu trụ/ngân hàng trên PRE.

## 8. Kết luận về độ "tươi" của edge
- Lead-lag index → futures: **đã chết** ở khung 1–5 phút (suy giảm liên tục 2020 → 2026, thấp nhất sau KRX).
- Futures → index: còn sống nhưng chỉ khai thác được qua giao dịch rổ cổ phiếu (ngoài phạm vi).
- Tín hiệu tiếp diễn basis 5p: **đang suy giảm**, biên lãi xấp xỉ chi phí; không khuyến nghị đưa vào danh mục, cùng lắm theo dõi biến thể K=3 với khối lượng nhỏ.
