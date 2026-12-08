# S15 — Tính chu kỳ nội ngày (intraday periodicity) trên VN30F1M

## 1. Tóm tắt
- Kết luận: **TRƯỢT**. Trên VN30F1M, lợi nhuận của một khung 15/30 phút trong N ngày trước gần như không dự báo được khung đó hôm nay (tương quan gộp 0,000–0,019). Lợi nhuận gộp mỗi khung chỉ khoảng 0,0–0,3 điểm, trong khi chi phí khứ hồi là 0,314 điểm.
- Cấu hình chốt (khung 30 phút, cửa sổ lùi 60 ngày, |t| > 3) đạt Sharpe PRE 0,74, nhưng toàn bộ phần lãi nằm ở 2024–2025; các năm 2019–2023 đều âm. OOS6 chỉ có 8 lệnh (+13,2 điểm, Sharpe 0,56, t NW 0,45). OOS3 không có lệnh nào.
- Bản HKS "thuần" (giao dịch mọi khung theo dấu trung bình lùi) lỗ −1.493 điểm trên PRE. Chi phí giết chết hiệu ứng.

## 2. Nguồn và thực tiễn quỹ
- Heston, Korajczyk & Sadka (2010, JF 65(4):1369–1407): trên cổ phiếu NYSE 2001–2005, lợi nhuận nửa giờ tiếp diễn ở các độ trễ đúng bằng bội số một ngày, kéo dài khoảng 40 ngày, mạnh nhất ở nửa giờ đầu và cuối phiên. Tác giả khuyên dùng để canh thời điểm tái cân bằng chứ không phải làm chiến lược độc lập; Kellogg nhận xét hiệu ứng quá nhỏ để nhà đầu tư lẻ khai thác. https://arxiv.org/abs/1005.3535 ; https://insight.kellogg.northwestern.edu/article/picking_up_pennies_for_profit
- Bogousslavsky (2016, JF 71(6):2967–3006): giải thích bằng tái cân bằng không thường xuyên (một nhóm nhà đầu tư giao dịch mỗi ngày một lần vào cùng thời điểm). https://econpapers.repec.org/RePEc:bla:jfinan:v:71:y:2016:i:6:p:2967-3006
- Bogousslavsky (2021, JFE 141(1):172–194): lợi nhuận anomaly dồn vào trong phiên và xấu đi gần giờ đóng cửa do chi phí giữ vị thế qua đêm; mẫu hình này mạnh lên ở nửa sau của mẫu. https://ideas.repec.org/a/eee/jfinec/v141y2021i1p172-194.html
- Serikova (2019, St. Gallen WPF-1914): tính chu kỳ bị chi phối bởi các phiên đấu giá trong ngày và các khung mở cửa, đóng cửa. https://ux-tauri.unisg.ch/RePEc/usg/sfwpfi/WPF-1914.pdf
- Baltussen, Da, Lammers & Martens (2021, JFE 142(1)): ở cấp chỉ số/futures, mẫu hình nội ngày đáng tin hơn là intraday momentum vào 30 phút cuối, do phòng hộ gamma. Đây là hiệu ứng khác với chu kỳ theo khung giờ. https://www3.nd.edu/~zda/intramom.pdf
- Alpha decay: chưa tìm được nghiên cứu 2022–2026 đo trực tiếp mức suy giảm sau công bố của chu kỳ HKS (chưa kiểm chứng). Bằng chứng gần nhất là "overnight drift" của E-mini S&P (khung 2–3 giờ sáng), co hẹp mạnh trong 2021–2025 sau khi công bố, do nhà tạo lập thuật toán chia nhỏ lệnh tốt hơn (NY Fed Liberty Street, 2026). https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/
- Việt Nam: chưa tìm thấy nghiên cứu về chu kỳ theo khung giờ của VN30F. Có một nghiên cứu về VNINDEX 1 phút (2022–2025) cho thấy biến động nội ngày hình chữ U biến dạng, đỉnh ở 13:00–14:00 (MDPI JRFM 2025, https://mdpi.com/1911-8074/18/8/448). Thực tiễn quỹ: không có whitepaper công khai nào dùng chu kỳ HKS làm chiến lược độc lập trên index futures; các quỹ dùng nó như tín hiệu phụ cho thực thi lệnh (chưa kiểm chứng).

## 3. Chuyển thể cho VN30F1M (cấu hình chốt)
- Lưới: 48 đoạn 5 phút, mỗi đoạn tính từ giá mở của nến đến giá mở của nến kế tiếp, 09:00 → 14:25. Đoạn cuối kết thúc tại giá ATC 14:45. Đoạn 11:25 kéo qua giờ nghỉ trưa, kết thúc ở giá mở 13:00.
- Khung 30 phút gồm 8 khung: 09:00, 09:30, …, 11:00, 13:00, 13:30, 14:00. Khung 14:00 đóng ở giá ATC.
- Lợi nhuận khung (bps) = chênh lệch điểm / giá raw đầu ngày × 1e4. Cách tính này không bị ảnh hưởng bởi điều chỉnh roll.
- Tín hiệu cho ngày d, khung s: μ và σ là trung bình và độ lệch chuẩn của lợi nhuận khung s trong 60 phiên hoàn chỉnh trước d; t = μ/(σ/√60).
- Vị thế = sign(μ) nếu |t| > 3, ngược lại bằng 0. Quy mô 1 hợp đồng.
- Vào lệnh ở giá mở của nến đầu khung, ra lệnh ở giá mở của khung kế tiếp (hoặc giữ tiếp nếu khung sau cùng chiều). Không có stop, không giữ qua đêm. Khung 09:00 được đặt mục tiêu trên nến ATC hôm trước nên khớp ở giá mở 09:00, không chịu gap qua đêm.

## 4. Chọn tham số (chỉ dùng PRE), trial count = 81
- Quét nhanh trên ma trận khung trong PRE, có trừ 0,314 điểm mỗi khung:
  - Lưới chính: khung {15, 30} phút × N {20, 40, 60, 120, 250, 500} × ngưỡng |t| {0, 1, 1,5, 2, 2,5, 3} = 72 cấu hình.
  - Cửa sổ mở rộng (tối thiểu 250 ngày) × ngưỡng {2, 2,5, 3} × 2 độ dài khung = 6 cấu hình.
  - Mẫu hình cố định: long 13:00–13:15, short 11:00–11:15, và tổ hợp long 13:00 + short 11:00 + long 09:30 = 3 cấu hình.
- Ngoài ra đã xem bảng mô tả trung bình của 24 khung cố định.
- Kết quả quét: hầu hết cấu hình âm sau chi phí. Chỉ ngưỡng |t| ≥ 2,5–3 với khung 30 phút cho kết quả dương, và đều dồn vào 2024–2025.
- Chọn 30 phút / N = 60 / |t| > 3 vì sát nhất với độ dài khoảng 40 ngày của HKS và có PRE dương. N = 500 cho Sharpe cao hơn một chút nhưng chỉ có tín hiệu từ 2024.
- Đã xác nhận 5 cấu hình bằng `vnf.dev_eval`. Bốn variant được chọn trước khi xem OOS.

## 5. Kết quả (`vnf.run` 1 lần, lookahead.ok = true)
| Cửa sổ | Sharpe | t NW | Điểm (gộp/phí) | Lệnh | Thắng | MaxDD ký quỹ |
|---|---|---|---|---|---|---|
| PRE | 0,74 [CI 0,03; 1,39] | 2,12 | +169,9 (236,2/66,3) | 211 | 52% | −14,3% |
| OOS6 | 0,56 [CI −1,66; 2,05] | 0,45 | +13,2 | 8 | 50% | −4,8% |
| OOS3 | 0,00 | – | 0 | 0 | – | 0 |

- Độ nhạy chi phí (Sharpe PRE / OOS6): 0 tick 0,97 / 0,63; 2 tick 0,50 / 0,49.
- OOS theo tháng (điểm): 06: 0; 07: 0; 08: +13,2; 09–12: 0.
- Sharpe từng năm PRE: 2019 −1,07; 2020 −1,94; 2021 −0,04; 2022 −1,00; 2023 −1,79; 2024 +2,21; 2025 +2,41; 2026 (5 tháng) +0,58.
- Thời gian có vị thế chỉ khoảng 1,4% số nến. Lãi trung bình 0,8 điểm mỗi lệnh.

Các variant (Sharpe; điểm; số lệnh):
| Variant | PRE | OOS6 | OOS3 |
|---|---|---|---|
| 30m N500 \|t\|>3 | 0,78; +319; 506 | 0,50; +28; 132 | −2,80; −71; 67 |
| 15m N60 \|t\|>3 | 0,20; +48; 273 | −0,19; −5; 37 | −2,87; −19; 8 |
| Cố định long 13:00–13:15 | −0,59; −120; 1893 | 0,42; +17; 132 | −2,42; −41; 67 |
| HKS thuần 30m N60 t≥0 | −1,10; −1493; 7936 | 1,17; +167; 630 | 0,50; +39; 336 |

## 6. Rủi ro và giới hạn
- Quá khớp và thiên lệch chọn: 81 cấu hình; cấu hình thắng chỉ dương 2,5 trên 7,5 năm. Sau khi điều chỉnh Deflated Sharpe cho 81 lần thử, Sharpe PRE 0,74 không có ý nghĩa thống kê.
- Ngưỡng |t| > 3 với 60 ngày gần như chỉ bắt các khung có xu hướng kéo dài vài tuần. Đó là bắt chế độ thị trường, không phải chu kỳ HKS: tương quan dự báo gộp ≈ 0.
- Mẫu nhỏ: OOS6 có 8 lệnh, OOS3 không có lệnh nào, nên không thể kết luận gì từ OOS.
- Variant HKS thuần dương ở OOS6 (+167 điểm) nhưng âm cả 7 năm PRE. Đây gần như chắc chắn là nhiễu; không được chọn lại sau khi xem OOS.
- Dữ liệu chỉ có OHLCV 5 phút, không có sổ lệnh. Trượt giá 1 tick ở đầu phiên và đầu phiên chiều có thể bị đánh giá thấp. Khung chứa nghỉ trưa (11:00) mang rủi ro tin tức. Khớp ATC giả định khớp đủ ở giá ATC.
- Không phát hiện lỗi harness. Ghi chú nhỏ: chuỗi giá điều chỉnh cộng dồn dùng thông tin roll tương lai cho mức giá quá khứ. S15 tránh vấn đề này bằng cách dùng chênh lệch điểm chia cho giá raw.

## 7. Kết luận: độ "tươi" của edge
- **Alpha đã chết đối với giao dịch độc lập trên VN30F1M.** Bằng chứng HKS là hiệu ứng cắt ngang trên cổ phiếu Mỹ đầu thập niên 2000, với lợi nhuận chỉ vài bps. Trên một hợp đồng chỉ số, chi phí khứ hồi khoảng 2–3 bps (0,314 điểm) cao hơn trung bình tuyệt đối của hầu hết các khung.
- Các mẫu hình cố định (short 11:00–11:15, long 13:00–13:15) có trung bình 2–5 bps trong một số năm nhưng đổi dấu theo năm. Chúng không ổn định đủ để vượt chi phí.
- Nếu dùng được thì chỉ nên dùng làm tín hiệu phụ cho thực thi lệnh (canh giờ vào/ra của chiến lược khác), không giao dịch riêng.
