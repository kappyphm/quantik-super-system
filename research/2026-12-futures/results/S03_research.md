# S03 — Dự báo lợi nhuận nội ngày bằng LightGBM (VN30F1M)

Nghiên cứu, không phải khuyến nghị đầu tư. Mọi kết quả là mô phỏng trên dữ liệu lịch sử.

## 1. Tóm tắt
- Kết luận: **đạt có điều kiện**. LightGBM huấn luyện walk-forward (refit theo quý, cửa sổ mở rộng) dự báo lợi nhuận 30 phút tới; vào lệnh khi |z| > 1. PRE Sharpe 1,54 (t NW 4,57, 1.831 lệnh), OOS6 Sharpe 5,48 (+440 điểm, 152 lệnh), OOS3 Sharpe 4,17 (+132 điểm). `lookahead.ok = true`.
- Edge mỏng trên mỗi lệnh (PRE trung bình 1,15 điểm/lệnh sau phí, tỉ lệ thắng 49%) và nhạy chi phí: PRE Sharpe 1,83 / 1,54 / 1,25 ở 0 / 1 / 2 tick.
- OOS6 cao bất thường so với PRE (5,5 so với 1,5); 6 tháng là mẫu ngắn (sai số chuẩn Sharpe khoảng ±1,4), nên coi OOS là "không bác bỏ" chứ không phải ước lượng Sharpe kỳ vọng. Kỳ vọng thực tế nên neo vào PRE ~1–1,5 trước khi trừ suy giảm.

## 2. Nguồn và thực tiễn quỹ
- Gu, Kelly, Xiu (2020), "Empirical Asset Pricing via Machine Learning", RFS 33(5). Cây và mạng nơ-ron vượt hồi quy tuyến tính nhờ bắt tương tác phi tuyến; tín hiệu trội là momentum, thanh khoản, biến động. https://papers.ssrn.com/abstract=3306110
- Kolm, Turiel, Westray (2023), "Deep Order Flow Imbalance", Mathematical Finance 33(4). Đầu vào dừng (order flow) tốt hơn trạng thái sổ lệnh thô; chân trời dự báo hiệu dụng chỉ khoảng 2 lần thay đổi giá trung bình, tức alpha vi cấu trúc tắt rất nhanh. https://papers.ssrn.com/abstract=3900141 . Với dữ liệu chỉ có OHLCV 5 phút, ta chỉ dùng được proxy (volume bất thường, VWAP, basis), không có order flow thật.
- Avramov, Cheng, Metzker (2023), Management Science 69(5). Lợi nhuận ML tập trung ở nơi khó arbitrage và giảm mạnh khi tính chi phí, do vòng quay cao. https://papers.ssrn.com/abstract=3450322
- Aleti, Bollerslev, Siggaard (2025), "Intraday Market Return Predictability Culled from the Factor Zoo", Management Science 71(9). Có khả năng dự báo lợi nhuận thị trường nội ngày bằng ML có điều chuẩn, Sharpe OOS sau phí đáng kể trên ETF, tập trung ở giai đoạn bất định cao. https://pubsonline.informs.org/doi/epdf/10.1287/mnsc.2023.01657
- Huddleston, Liu, Stentoft (2023), J. Financial Econometrics 21(2), "Intraday Market Predictability: A Machine Learning Approach". Dùng lợi nhuận chỉ số 5 phút; ensemble tốt nhất, Sharpe khoảng 0,98 sau phí (theo tóm tắt, chưa đọc toàn văn). https://econpapers.repec.org/RePEc:oup:jfinec:v:21:y:2023:i:2:p:485-527
- Bằng chứng ngược: preprint arXiv 2605.17724 (2026) dùng GBM/LSTM trên MNQ 5 phút với OHLCV đơn tài sản, không thấy edge có ý nghĩa thống kê (chỉ thấy qua tóm tắt tìm kiếm, chưa kiểm chứng).
- Alpha decay: Chen, Lopez-Lira, Zimmermann (2024–2025) thấy lợi nhuận sau mẫu nhỏ hơn khoảng 50% so với trong mẫu, bất kể loại giải thích (https://arxiv.org/abs/2212.10317); McLean–Pontiff (2016) tìm thấy mức giảm tương tự. Một bài AEA 2025 về chiến lược ML có ma sát thực tế báo cáo hiệu quả giảm khoảng 57% sau khi tính chi phí, suy giảm sau công bố và thời kỳ thanh khoản cao (theo tóm tắt).
- Thực tiễn quỹ: dùng purged/embargoed CV và walk-forward (López de Prado 2018, *Advances in Financial ML*), ensemble nhiều mô hình nhỏ có điều chuẩn mạnh, retrain định kỳ, kiểm soát vòng quay. Không tìm được whitepaper công khai nêu tham số cụ thể cho futures chỉ số nội ngày (chưa kiểm chứng).

## 3. Chuyển thể cho VN30F1M (cấu hình chốt)
- Đặc trưng tại giá đóng mỗi nến 5 phút, tất cả đều nhân quả. Gồm:
  - lợi nhuận 1/3/6/12 nến trong phiên, lợi nhuận từ mở cửa, gap qua đêm;
  - RV 12 nến, RV ngày trung bình 20 phiên và tỉ lệ giữa hai đại lượng này;
  - vị trí và độ rộng range trong ngày, khoảng cách tới VWAP phiên;
  - volume và volume cộng dồn so với trung vị/trung bình cùng khung giờ 20 phiên trước;
  - phút trong phiên;
  - lợi nhuận ngày 1/5/20 phiên trước;
  - basis F1M−VN30 (giá thô, cùng mốc 5 phút; dữ liệu từ 2020-05), thay đổi basis 6 nến, basis so với trung bình 20 phiên;
  - lợi nhuận VN30 3 nến và chênh lệch lead-lag với futures;
  - số ngày tới đáo hạn.
- Nhãn: log-return (bps) từ giá mở nến i+1 đến giá mở nến i+1+H (H = 6 nến = 30 phút), cắt ở nến 14:25. Nhãn được winsorize ở phân vị 1/99, mục tiêu Huber.
- Huấn luyện: refit tại phiên đầu mỗi quý từ 2020Q1, cửa sổ mở rộng từ 2018-10, chỉ lấy phiên trước phiên refit và bỏ 1 phiên cuối (embargo). Nhãn không vượt qua phiên nên purge là tự động. Mẫu huấn luyện chỉ gồm nến quyết định 09:15–14:15.
- LightGBM: 500 cây, learning rate 0,02, num_leaves 7, min_child_samples 800, subsample 0,7, colsample 0,7, lambda 10, seed 42, num_threads=1, deterministic. Mô hình được cache theo hash ma trận huấn luyện.
- Tín hiệu: z = dự báo / độ lệch chuẩn của dự báo trong mẫu trên 250 phiên huấn luyện gần nhất. Nếu |z| > 1,0 thì mở vị thế sign(z) 1 hợp đồng và giữ ít nhất 6 nến; tín hiệu mới cùng chiều thì gia hạn, ngược chiều thì đảo vị thế. Hết hạn mà không có tín hiệu thì về 0.
- Đóng toàn bộ từ nến 14:20 (khớp 14:25). Không giữ qua đêm, không stop riêng. Quyết định cuối lúc 14:15.

## 4. Chọn tham số trên PRE (dev_eval), trial count = 10
| # | Cấu hình | PRE SR | t NW | Lệnh |
|---|---|---|---|---|
| 1 | H12 K1.5 leaves15 n300 | 0,76 | 2,17 | 548 |
| 2 | H12 K1.0 | 0,84 | 2,33 | 1.148 |
| 3 | H12 K2.0 | 0,62 | 1,80 | 275 |
| 4 | H6 K1.5 | 1,22 | 3,37 | 936 |
| 5 | H=đến 14:25 K1.5 | 0,44 | 1,38 | 337 |
| 6 | H6 K1.0 | 1,43 | 4,14 | 1.873 |
| 7 | H6 K2.0 | 1,07 | 2,95 | 490 |
| 8 | H6 K1.5 leaves7 n500 | 1,17 | 3,48 | 901 |
| 9 | H6 K0.75 | 1,57 | 4,39 | 2.511 |
| 10 | **H6 K1.0 leaves7 n500 (chốt)** | 1,54 | 4,57 | 1.784 |

Chọn #10 thay vì #9: t cao hơn, ít lệnh hơn 30% nên bền hơn với chi phí. Các biến thể khai báo trước khi xem OOS: #9, #6 và H12 K1.0.

Ước lượng Deflated Sharpe thô: độ lệch chuẩn Sharpe giữa các trial ≈ 0,37, nên E[max] với N=10 vào khoảng 0,57. Với SR PRE 1,54 trên khoảng 6,4 năm, PSR so với 0,57 đạt xấp xỉ 0,99.

## 5. Kết quả (`results/S03.json`)
| Cửa sổ | Sharpe | t NW | Điểm | Lệnh | Thắng | Điểm/lệnh | Max DD (ký quỹ) |
|---|---|---|---|---|---|---|---|
| PRE (2018-10→2026-05) | 1,54 [CI 0,90; 2,15] | 4,57 | 2.107 | 1.831 | 49,4% | 1,15 | −86% |
| OOS6 (2026-06→12-07) | 5,48 [CI 3,48; 7,43] | 4,09 | 440 | 152 | 58,6% | 2,89 | −7% |
| OOS3 (2026-09→) | 4,17 | 2,21 | 132 | 85 | 61,2% | 1,55 | −7% |

- Độ nhạy chi phí (Sharpe): 0 tick: PRE 1,83 / OOS6 5,86 / OOS3 4,70. 2 tick: PRE 1,25 / OOS6 5,11 / OOS3 3,64.
- Lãi lỗ OOS theo tháng (điểm): 06: +56; 07: +169; 08: +83; 09: +35; 10: +18; 11: +68; 12 (đến ngày 07): +11. Tất cả 7 tháng đều dương; biên lãi thu hẹp từ tháng 9.
- Sharpe từng năm PRE: 2020 0,21; 2021 2,38; 2022 1,89; 2023 1,81; 2024 2,22; 2025 2,95; 2026 (đến tháng 5) 1,22. Năm 2018–2019 là giai đoạn chỉ huấn luyện, không giao dịch.
- Biến thể: H6 K0.75 cho OOS6 4,48 / OOS3 2,61; H6 K1.0 leaves15 cho 5,24 / 4,03; H12 K1.0 cho 3,58 / 1,65. Mọi biến thể đều dương ở OOS; nhãn 30 phút tốt hơn nhãn 60 phút một cách nhất quán.
- Feature importance (gain, mô hình mới nhất): dẫn đầu là ret_d5, ret_d1, ret_d20, rv_d20 (khoảng 44% tổng gain), sau đó là gap, độ rộng range và volume cộng dồn bất thường. Mô hình chủ yếu khai thác bối cảnh ngày (đảo chiều/tiếp diễn theo chế độ biến động); đặc trưng vi cấu trúc 5 phút chỉ đóng góp phụ.

## 6. Rủi ro và giới hạn
- Max DD PRE −86% ký quỹ khi đánh 1 hợp đồng với ký quỹ 20%, chủ yếu do 2020 và các đợt biến động mạnh. Cần giảm quy mô hoặc vol-target trước khi triển khai thật.
- OOS6 vượt xa PRE. Phần lớn có thể do may mắn của chế độ thị trường H2/2026: 6 tháng chỉ có 132 phiên và 152 lệnh. Không nên ngoại suy Sharpe 5.
- Edge mỗi lệnh chỉ khoảng 1–3 điểm so với chi phí 0,31 điểm khứ hồi; trượt giá thực tế 2 tick vẫn còn lãi nhưng Sharpe PRE giảm 19%.
- Dữ liệu chỉ có OHLCV 5 phút, không có sổ lệnh hay dòng tiền khối ngoại. Basis chỉ có từ 2020-05. Đặc trưng "microstructure" ở đây chỉ là proxy.
- Rủi ro quá khớp: 10 trial cộng với chọn họ đặc trưng thủ công (không đếm vào trial). Tham số LightGBM không được tối ưu sâu.
- Lỗi code trong quá trình làm: lần `vnf.run` đầu tiên trượt look-ahead. Nguyên nhân là mốc refit cuối được sinh bằng `QuarterBegin` (mặc định startingMonth=3), làm quý cuối bị thiếu khi dữ liệu bị cắt. Đây không phải rò rỉ dữ liệu tương lai, nhưng khiến vị thế khác nhau giữa dữ liệu đầy đủ và dữ liệu cắt. Lỗi này cũng làm dev_eval bỏ mất 2026Q2. Đã sửa; chạy lại dev_eval cấu hình chốt cho kết quả gần như không đổi (1.784 → 1.831 lệnh, Sharpe 1,54). Lần chạy thứ hai cho kết quả OOS giống hệt lần đầu và `lookahead.ok = true`. Không tinh chỉnh gì sau khi xem OOS; cả 2 lần chạy đều có trong `run_log.jsonl`.
- Khả năng thực thi: lệnh market ở giá mở nến kế tiếp, 1 hợp đồng, thanh khoản VN30F1M đủ. Mô hình cần pipeline đặc trưng realtime và refit theo quý; chạy một lần mất khoảng 10 giây khi đã có cache.

## 7. Kết luận và độ "tươi" của edge
Alpha **còn sống** trên VN30F1M: dương ở mọi năm PRE từ 2021, cả 7 tháng OOS đều dương, và dương ở mọi biến thể. Tuy vậy, edge mỗi lệnh đang thu hẹp: điểm/lệnh giảm từ 2,9 ở OOS6 xuống 1,55 ở OOS3, và lãi tháng 9–12 thấp hơn tháng 6–8. Điều này phù hợp với tài liệu, vốn ghi nhận alpha ML giảm khoảng 50% sau mẫu và tập trung ở giai đoạn biến động cao. Khuyến nghị: coi đây là tín hiệu ứng viên với kỳ vọng Sharpe khoảng 1, kích thước nhỏ, theo dõi điểm/lệnh hàng tháng và dừng nếu điểm/lệnh trượt 3 tháng xuống dưới 0,5 điểm.
