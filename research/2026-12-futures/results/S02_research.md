# S02 — Chuyển trạng thái thị trường bằng Statistical Jump Model (VN30F1M)

## 1. Tóm tắt
- Kết luận: **TRƯỢT** (không đủ điều kiện làm chiến lược sinh lời độc lập). PRE Sharpe 0,52 (t NW 1,49), thấp hơn mua và giữ (0,66); chỉ hơn ở max DD (−117% so với −240% ký quỹ).
- OOS6/OOS3: mô hình báo "bear" suốt từ 2026-05-28, nên chiến lược long/flat đứng ngoài toàn bộ, 0 điểm, 0 lệnh. Trong cùng giai đoạn mua và giữ lỗ −244 điểm, nên tín hiệu tránh lỗ đúng như thiết kế, nhưng không có lãi để đánh giá alpha.
- Chiều short không có giá trị trên PRE (Sharpe −0,13) vì VN30 có xu hướng tăng dài hạn. Jump model tốt hơn HMM trên PRE (0,52 so với 0,30), giống kết quả trong bài gốc.

## 2. Nguồn và thực tiễn
- Shu, Yu & Mulvey (2024), "Downside risk reduction using regime-switching signals: a statistical jump model approach", Journal of Asset Management 25(5). https://arxiv.org/abs/2402.05272
  - K=2 trạng thái. Đặc trưng: downside deviation EWM (hl 10), Sortino EWM (hl 20, 60).
  - Fit trên cửa sổ 3000 ngày, refit 6 tháng/lần. Trạng thái online là trạng thái cuối của DP.
  - λ chọn theo Sharpe của chiến lược 0/1 trên cửa sổ validation 8 năm. Trễ 1 ngày, phí 10 bp.
  - OOS 1990–2023: S&P 500 có Sharpe 0,68 (JM), 0,54 (HMM), 0,48 (mua và giữ); MDD −27% (JM) so với −55% (mua và giữ). Kết quả tương tự với DAX và Nikkei.
  - Turnover của JM thấp hơn nhiều so với HMM (44% so với 141%/năm).
- Nystrup, Lindström & Madsen (2020), "Learning hidden Markov models with persistent states by penalizing jumps", Expert Systems with Applications 150 (chưa kiểm chứng URL trong phiên này).
- Nystrup, Kolm & Lindström (2021), "Feature selection in jump models", ESWA 184, 115558, doi:10.1016/j.eswa.2021.115558. Đây là sparse JM. https://dblp1.uni-trier.de/rec/journals/eswa/NystrupKL21.html
- Aydınhan, Kolm, Mulvey & Shu (2024), continuous JM, Annals of OR, doi:10.1007/s10479-024-06035-z. https://papers.ssrn.com/abstract=4556048
- Shu & Mulvey (2024), sparse JM cho phân bổ nhân tố (Black-Litterman). https://arxiv.org/abs/2410.14841
- Thực tiễn quỹ:
  - Chưa tìm thấy whitepaper công khai của quỹ lớn dùng đúng JM. Các tài liệu về regime/timing chủ yếu là học thuật (Princeton ORFE, NYU Courant).
  - Man Group (2025) nhấn mạnh tình trạng whipsaw làm hỏng tín hiệu xu hướng/trạng thái: https://www.man.com/insights/is-this-time-different
  - Graham Capital (2022): việc canh thời điểm vào/ra trend-following không ổn định: https://www.grahamcapital.com/wp-content/uploads/2023/08/Timing-Trend-Following_July-2022.pdf
- Alpha decay:
  - Đây là tín hiệu quản trị rủi ro beta (cắt exposure), không phải alpha cắt ngang, nên ít bị crowding theo nghĩa thông thường.
  - Lợi ích chủ yếu đến từ vài đợt thị trường giảm sâu và kéo dài. Ở thị trường có các nhịp giảm ngắn, hồi nhanh (whipsaw), tín hiệu trễ thường mất tiền.
  - Chưa có nghiên cứu đo trực tiếp suy giảm sau công bố cho JM (chưa kiểm chứng).

## 3. Chuyển thể cho VN30F1M (cấu hình chốt)
- Dữ liệu đặc trưng:
  - Lợi nhuận log ngày của VNINDEX (`data.vni_d_long`, từ 2006; bỏ 2000–2005 vì giao dịch mỏng).
  - Đặc trưng: log(DD EWM hl10), Sortino EWM hl20, Sortino EWM hl60, với DD = sqrt(EWM(min(r,0)²)).
  - Bỏ 60 ngày khởi động EWM.
- Fit:
  - Mô hình 2 trạng thái, loss = ½‖z_t − θ_s‖² + λ·1[s_t ≠ s_{t−1}], **λ = 10**.
  - Coordinate descent: DP (Viterbi) cho chuỗi trạng thái, rồi cập nhật θ = trung bình cụm. Tối đa 30 vòng, 10 lần khởi tạo k-means++ với seed 0; giữ lời giải có mục tiêu nhỏ nhất.
- Walk-forward:
  - Refit tại phiên đầu tiên của tháng 1 và tháng 7, trên 3000 phiên kết thúc trước ngày refit.
  - Chuẩn hoá z-score theo trung bình/độ lệch của cửa sổ huấn luyện.
  - Trạng thái "bear" là cụm có lợi nhuận trung bình trong mẫu thấp hơn.
- Trạng thái online:
  - Đệ quy DP tiến V_t(k) = L_t(k) + min(V_{t−1}(k), min_j V_{t−1}(j) + λ). Trạng thái lọc = argmin V_t (nhân quả).
  - Đệ quy chạy từ đầu cửa sổ huấn luyện của bộ tham số hiện hành.
- Vị thế:
  - Bull → +1 hợp đồng, bear → 0.
  - Quyết định sau ATC ngày d, khớp ở giá mở phiên d+1 (`vnf.daily_to_bars`). Không stop, không vol-targeting.
  - Giữ qua đêm và qua ngày roll (harness tính phí).
- Biến thể khai báo trước khi xem OOS:
  - JM long/short (bear → −1).
  - JM K=3 với ánh xạ (0, +1, +1).
  - HMM Gaussian 2 trạng thái trên lợi nhuận ngày: cùng lịch refit, bộ lọc forward nhân quả, bear nếu P > 0,5 thì đứng ngoài.
  - Mua và giữ.

## 4. Chọn tham số (chỉ `vnf.dev_eval`, PRE). Trial count = 17
| Cấu hình | PRE SR | Điểm | Lệnh | MaxDD |
|---|---|---|---|---|
| λ=5, K2, long/flat | 0,48 | 432 | 21 | −1,39 |
| **λ=10, K2, long/flat** | **0,52** | 497 | 12 | −1,17 |
| λ=25, K2, long/flat | 0,34 | 323 | 9 | −1,22 |
| λ=50, K2, long/flat | 0,13 | 79 | 9 | −1,74 |
| λ=100, K2, long/flat | −0,27 | −149 | 5 | −3,53 |
| λ=10/25/50/100, K2, long/short | −0,12 / −0,32 / −0,56 / −1,04 | | | |
| λ=10, K3, (−1,0,+1) / λ=25 | −0,20 / −0,41 | | | |
| λ=10, K3, (0,1,1) / (0,0.5,1) | 0,55 / 0,51 | 659 / 544 | 12 / 20 | −1,35 / −1,28 |
| λ=10, K2, cửa sổ 5000 / 1500 | 0,39 / 0,45 | | | |
| HMM long/flat (benchmark) | 0,30 | 338 | 72 | −2,06 |
| Tham chiếu: mua và giữ | 0,66 | 1256 | 1 | −2,40 |

- Chọn λ=10, K=2: đúng mô hình gốc, là cấu hình đơn giản tốt nhất.
- K=3 (0,1,1) cao hơn 0,03 nhưng thêm độ phức tạp, không đáng kể.

## 5. Kết quả (`vnf.run`, 1 lần chạy, lookahead ok = true, 6 mốc cắt khớp tuyệt đối)
| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Tỉ lệ thắng | MaxDD ký quỹ | Exposure |
|---|---|---|---|---|---|---|---|
| PRE | 0,52 (CI95 −0,19…1,24) | 1,49 | 497 | 12 | 41,7% | −116,9% | 35% |
| OOS6 | 0,00 | – | 0 | 0 | – | 0 | 0% |
| OOS3 | 0,00 | – | 0 | 0 | – | 0 | 0% |

- Độ nhạy chi phí:
  - 0 tick: PRE SR 0,53 (507 điểm).
  - 2 tick: PRE SR 0,52 (488 điểm).
  - OOS bằng 0 trong cả hai trường hợp. Chi phí gần như không ảnh hưởng vì chỉ có 12 lệnh trong 7,5 năm.
- Lãi lỗ tháng OOS (2026-06 → 2026-12): 0 ở mọi tháng. Trạng thái bear bắt đầu từ 2026-05-28, đã trải qua lần refit 2026-07.
- Sharpe từng năm PRE:

| 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 (đến T5) |
|---|---|---|---|---|---|---|---|
| −0,24 | 2,64 | 1,16 | −1,04 | 0,66 | 0,08 | 1,09 | −2,28 |

- Biến thể (PRE / OOS6 / OOS3, Sharpe; điểm OOS6):

| Biến thể | PRE | OOS6 | OOS3 | Điểm OOS6 |
|---|---|---|---|---|
| JM long/short | −0,13 | 1,43 | 2,94 | +230 |
| JM K3 (0,1,1) | 0,55 | −3,21 | −2,96 | −407 |
| HMM long/flat | 0,30 | −1,82 | −3,76 | −268 |
| Mua và giữ | 0,66 | −1,52 | −3,04 | −244 |

- Biến thể long/short giữ short suốt OOS và có lãi, nhưng đã bị loại trên PRE và không được chọn lại sau khi xem OOS.
- Số "lệnh" của biến thể đếm theo ngày vào lệnh. Vị thế mở từ trước 2026-06 không được tính vào OOS.

## 6. Rủi ro và giới hạn
- Mẫu nhỏ: chỉ 12 lệnh trên PRE, CI95 của Sharpe chứa 0. Kết quả phụ thuộc vào vài đợt (2020, 2021, 2022). 17 cấu hình thử nên Deflated Sharpe còn thấp hơn.
- Mô hình xếp khoảng 65% thời gian vào "bear": cụm "bull" chỉ là giai đoạn Sortino cao. Vì vậy chiến lược thực chất là "chỉ long khi xu hướng mạnh", exposure thấp và bỏ lỡ phần lớn drift tăng.
- Đặc trưng lấy từ VNINDEX, không phải VN30F1M. Basis và khác biệt rổ không được mô hình hoá.
- Cửa sổ 3000 phiên gồm giai đoạn 2006–2012 có cấu trúc khác: biên độ hẹp, thanh khoản thấp.
- λ cố định chọn trên PRE, khác với bài gốc (chọn λ hằng tháng bằng validation lăn). Cách này dễ quá khớp hơn khi chỉ có ~7 năm futures.
- Chỉ dùng OHLCV ngày. Không có dữ liệu dòng tiền hay định giá để nhận diện trạng thái.
- Khả năng thực thi tốt: 1 lệnh mỗi vài tháng, khớp giá mở, thanh khoản VN30F1M đủ.
- Nghi vấn harness/dữ liệu: không có. Một lưu ý: số lệnh OOS của biến thể giữ vị thế từ trước OOS hiển thị 0 vì trades được lọc theo ngày vào lệnh.

## 7. Kết luận và độ "tươi" của edge
- JM là bộ lọc rủi ro beta hợp lý: giảm DD khoảng một nửa so với mua và giữ trên PRE, tốt hơn HMM, và tránh được đợt giảm OOS 2026-06→12.
- Tuy vậy, trên VN30F1M nó không tạo Sharpe cao hơn mua và giữ ở PRE, và không có lãi OOS để kiểm chứng.
- Đánh giá: **edge dạng alpha không tồn tại hoặc đã chết** trên thị trường này. Giá trị còn lại là công cụ cắt exposure/overlay rủi ro cho chiến lược long khác, chứ không phải chiến lược độc lập.
