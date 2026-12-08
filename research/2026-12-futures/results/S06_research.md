# S06 — Overnight drift trên VN30F1M (giữ ATC → 09:05, có điều kiện theo biến động trong ngày)

## 1. Tóm tắt
- Kết luận: **TRƯỢT**. PRE Sharpe 1,03 (t NW 2,71) nhưng OOS6 Sharpe −1,06 (−50,8 điểm, 90 lệnh), OOS3 Sharpe −3,33 (t NW −2,20).
- Trên PRE, lợi nhuận qua đêm (ATC → mở cửa) chiếm toàn bộ lợi nhuận close-to-close của VN30F1M (trung bình +0,76 điểm/đêm, t ≈ 4,2; phiên sáng âm). Lợi nhuận này mạnh hơn sau ngày tăng: qua đêm có tính động lượng, ngược với cơ chế "sau ngày giảm" của Boyarchenko–Larsen–Whelan (BLW).
- Ngoài mẫu, lợi nhuận qua đêm không điều kiện về ≈ 0 (OOS6 −0,10 điểm/đêm), còn OOS3 âm (−1,41 điểm/đêm). Lợi thế gộp trước đây (~0,6 điểm/lệnh) chỉ gấp khoảng 1,7 lần chi phí khứ hồi, nên không đủ biên an toàn khi hiệu ứng yếu đi.

## 2. Nguồn và thực tiễn quỹ
- Lou, Polk & Skouras (2019, JFE 134(1):192–213), "A tug of war: overnight versus intraday expected returns": lợi nhuận momentum gần như chỉ đến qua đêm, các yếu tố khác đến trong ngày; nhà đầu tư cá nhân giao dịch qua đêm, tổ chức giao dịch trong ngày. https://personal.lse.ac.uk/polk/research/TugOfWar.pdf . Bản 2026 cùng nhóm tác giả (FMG DP961, "clientele perspective on equity premium"): https://www.fmg.ac.uk/sites/default/files/2026-07/DP961.pdf (mới đọc trang tiêu đề và bản tóm tắt qua công cụ tìm kiếm, nội dung chi tiết chưa kiểm chứng).
- Boyarchenko, Larsen & Whelan (2023, RFS 36(9):3502–3547), "The Overnight Drift": lợi nhuận E-mini S&P tập trung vào khoảng 2–3h sáng ET (giờ mở cửa châu Âu); cơ chế là tồn kho của dealer và mất cân bằng lệnh lúc đóng cửa, drift lớn hơn sau ngày giảm. Staff report: https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf
- **Alpha decay:** Liberty Street Economics (NY Fed, 07/2026), "The Disappearing Overnight Drift": cửa sổ 2–3h sáng ET từng đóng góp hơn 60% lợi nhuận năm 5,9% của E-mini, nhưng đi ngang trong giai đoạn 01/2021–12/2025 (1.245 phiên). Tác giả giải thích một phần bằng việc độ phân tán mất cân bằng lệnh lúc đóng cửa giảm. https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/ (chỉ đọc bản tóm tắt từ tìm kiếm, không truy cập được trang gốc).
- Elm Wealth (03/2025), "Night Shift": overnight của cổ phiếu và ETF Mỹ vẫn dương, gắn với dòng tiền nhỏ lẻ. Advisor Perspectives (2025) ghi nhận các ETF overnight NightShares đóng cửa sau khoảng 1 năm, nghi do chi phí vòng quay gấp 2 lần mỗi ngày. https://elmwealth.com/night-shift/ , https://www.advisorperspectives.com/articles/2025/03/11/working-night-shift-still (chỉ đọc bản tóm tắt).
- Châu Á: overnight âm ở A-share Trung Quốc do quy tắc T+1 (Qiao & Dam 2020; Zhang 2020, Economic Modelling 89:55–71, https://ideas.repec.org/a/eee/ecmode/v89y2020icp55-71.html). Việt Nam (cổ phiếu T+2) có ma sát tương tự, nhưng VN30F1M là T+0. Không tìm thấy nghiên cứu học thuật nào phân rã overnight/intraday cho VN30F.
- Kelly & Clark (2011) chưa kiểm chứng trực tiếp trong đợt này.
- Thực tiễn quỹ: không tìm thấy whitepaper công khai của các CTA về việc chủ động giao dịch overnight drift trên index futures. Họ chủ yếu dùng nó làm gợi ý về thời điểm khớp lệnh (chưa kiểm chứng).

## 3. Chuyển thể cho VN30F1M (cấu hình chính)
- Tín hiệu tại giá đóng nến 14:25: r = C(14:25) − ATC phiên trước; z = r / độ lệch chuẩn của r trong 60 phiên trước (không gồm hôm nay, cần tối thiểu 30 phiên).
- Nếu z > −0,5: mua 1 hợp đồng, khớp tại giá mở nến 14:45 (tức giá ATC). Giữ qua đêm. Mục tiêu về 0 tại nến 09:00, nên lệnh thoát khớp ở giá mở nến 09:05 phiên sau. Ngược lại thì đứng ngoài.
- Không đặt stop vì thời gian nắm giữ trong phiên chỉ khoảng 5 phút; rủi ro gap được chấp nhận. Harness tính đủ phí qua đêm (0,0255 điểm/đêm lịch, cuối tuần 3 đêm) và phí roll.
- Lý do chọn: trên PRE, phiên qua đêm sau ngày giảm mạnh (z < −1) có trung bình âm (−0,35 điểm), sau ngày tăng mạnh (z > 1) là +1,28 điểm. Phiên sáng 09:05–11:25 trung bình âm, phiên chiều 13:00–14:25 dương nhẹ.

## 4. Chọn tham số (chỉ dùng dev_eval trên PRE) — trial count = 11
| Cấu hình | Sharpe PRE | t NW |
|---|---|---|
| Không điều kiện (luôn giữ qua đêm) | 0,50 | 1,28 |
| z_min −1 | 0,82 | 2,25 |
| **z_min −0,5 (chọn)** | **1,03** | **2,71** |
| z_min 0 | 0,89 | 2,37 |
| z_min 0,5 | 0,87 | 2,16 |
| z_min −1, thoát 09:05→09:10 | 0,78 | 2,20 |
| z_min −1, thoát lúc 09:35 | 0,61 | 1,68 |
| z_min −1, thoát lúc 10:05 | 0,87 | 2,33 |
| z_min −1, lookback 20 / 120 | 0,82 / 0,76 | 2,28 / 2,02 |
| z_min −1, bán khi z < −1 | 0,68 | 1,91 |

Chọn z_min = −0,5 vì nằm giữa vùng ổn định từ −1 đến 0. Bốn biến thể được chốt trước khi chạy OOS: không điều kiện, thoát lúc 10:05, z_min −1, long/short tại z −1. Chỉ chạy `vnf.run` một lần.

## 5. Kết quả (1 tick trượt giá)
| Cửa sổ | Sharpe | t NW | Điểm | Số lệnh | Tỉ lệ thắng | Max DD (ký quỹ) | Điểm TB/lệnh |
|---|---|---|---|---|---|---|---|
| PRE | 1,03 [CI95 0,28; 1,81] | 2,71 | +858,0 | 1.433 | 57,9% | −117,8% | +0,60 |
| OOS6 | −1,06 [CI95 −3,55; 2,31] | −0,73 | −50,8 | 90 | 44,4% | −25,7% | −0,54 |
| OOS3 | −3,33 | −2,20 | −89,6 | 43 | 34,9% | −24,0% | −1,92 |

Độ nhạy chi phí (Sharpe PRE / OOS6 / OOS3):
- 0 tick: 1,46 / −0,67 / −2,99
- 2 tick: 0,59 / −1,45 / −3,66

Lãi lỗ từng tháng trong OOS (điểm):

| 06 | 07 | 08 | 09 | 10 | 11 | 12 (đến 07/12) |
|---|---|---|---|---|---|---|
| −12,6 | −11,3 | +62,7 | −18,4 | −22,9 | −39,1 | −9,2 |

Sharpe từng năm trong PRE:

| 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 01–05/2026 |
|---|---|---|---|---|---|---|---|---|
| −0,46 | 1,23 | 0,79 | 1,94 | −0,58 | 2,12 | 0,79 | 2,20 | 2,61 |

Các biến thể (Sharpe PRE / OOS6 / OOS3):
- Không điều kiện: 0,50 / −1,03 / −3,53
- Thoát lúc 10:05: 1,18 / −2,98 / −3,59
- z_min −1: 0,82 / −0,29 / −3,51
- Long/short tại z −1: 0,83 / −0,30 / −2,28

Kiểm tra look-ahead: **ok = true** (6 điểm cắt, không có sai lệch).

Chẩn đoán mô tả, thực hiện sau OOS và không dùng để chỉnh tham số: lợi nhuận qua đêm ATC → 09:05 trung bình +1,07 điểm/đêm (t 3,5) trong 2023 – 05/2026, giảm còn −0,10 điểm (t −0,15) ở OOS6 và −1,41 điểm (t −1,44) ở OOS3.

## 6. Rủi ro và giới hạn
- Quá khớp: 11 lần thử, Sharpe PRE 1,03 với khoảng 7,6 năm dữ liệu. Deflated Sharpe ở mức biên, cận dưới CI95 chỉ 0,28.
- Phơi nhiễm thấp (~3% số nến), nhưng max DD trên PRE vẫn ~118% ký quỹ vì các cú gap lớn (2018, 2022). Rủi ro đuôi do gap là bản chất của chiến lược.
- Chuỗi giá điều chỉnh ngược theo roll: hội tụ basis của F1M (thường chiết khấu so với chỉ số) có thể đóng góp một phần vào "drift". Đây là thành phần cấu trúc, không phải alpha hành vi.
- Dữ liệu chỉ có OHLCV, không có mất cân bằng lệnh ATC nên không kiểm định được trực tiếp cơ chế của BLW. Khớp ở giá ATC là khả thi (đặt lệnh ATC), nhưng ATC có thể trượt giá xa hơn 1 tick khi thị trường biến động mạnh.
- OOS chỉ có 90 lệnh: CI của Sharpe OOS6 rất rộng (−3,5; 2,3), nên chưa đủ để kết luận về mặt thống kê là hiệu ứng đã chết hẳn.

## 7. Đánh giá độ "tươi" của edge
**Đang suy giảm, có thể đã chết.** Overnight drift trên VN30F1M rất mạnh trong 2023 – 05/2026 nhưng mất hẳn từ 06/2026 và đảo chiều trong 3 tháng gần nhất. Diễn biến này giống bằng chứng của NY Fed (2026) về việc drift của E-mini đi ngang trong 2021–2025. Biên lãi gộp mỏng so với chi phí khứ hồi cộng phí qua đêm, nên không khuyến nghị triển khai. Nếu theo dõi tiếp, chỉ nên dùng làm bộ lọc thời điểm cho chiến lược khác, ví dụ ưu tiên giữ vị thế long qua đêm thay vì mở mới vào buổi sáng.
