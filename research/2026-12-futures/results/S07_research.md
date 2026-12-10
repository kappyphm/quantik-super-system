# S07: Meta-labeling + triple-barrier trên VN30F1M

## 1. Tóm tắt
- Kết luận: **đạt có điều kiện**. Tín hiệu sơ cấp (breakout Donchian 30 phút trên nến 5 phút) đứng một mình chỉ hoà vốn sau phí ở OOS (Sharpe OOS6 0,31; OOS3 −0,17). Thêm bộ lọc thứ cấp random forest (walk-forward theo quý, purge + embargo) nâng Sharpe lên 1,57 (PRE), 3,41 (OOS6), 2,47 (OOS3). Lookahead ok.
- Điều kiện: kích cỡ López de Prado rất nhỏ (trung bình 0,15 hợp đồng), nên lãi tuyệt đối chỉ 38,5 điểm trong OOS6. Bản thực thi được là `meta_filter_1lot` (vào 1 hợp đồng khi p > 0,5): OOS6 Sharpe 2,70, +235 điểm, 143 lệnh. OOS chỉ 6 tháng, OOS3 có t NW 1,2 (chưa có ý nghĩa thống kê).
- Giá trị nằm ở lớp meta: cải thiện so với primary xuất hiện ở mọi năm PRE có mô hình và ở cả hai cửa sổ OOS, với cả RF lẫn LightGBM.

## 2. Nguồn và thực tiễn quỹ
- López de Prado (2018), *Advances in Financial Machine Learning*, Wiley, chương 3 (triple-barrier, meta-labeling) và chương 7 (purged k-fold, embargo), chương 10 (bet sizing theo xác suất: kích cỡ = 2Φ(z) − 1 với z = (p − 0,5)/√(p(1 − p))). Sách, không có URL công khai.
- Joubert (2022), "Meta-Labeling: Theory and Framework", *Journal of Financial Data Science* 4(3), DOI 10.3905/jfds.2022.1.043. Mã nguồn chuỗi bài của Hudson & Thames: https://github.com/hudson-and-thames/meta-labeling. Không tải được toàn văn; nội dung kết quả lấy từ phần mô tả trong repo (thí nghiệm có kiểm soát, meta-labeling cải thiện các chỉ số chiến lược). Số liệu cụ thể: chưa kiểm chứng.
- Meyer, Barziy & Joubert (2023), "Meta-Labeling: Calibration and Position Sizing", JFDS 5(2). Theo mô tả trong repo: hiệu chỉnh xác suất (calibration) cải thiện rõ các phương pháp sizing cố định (như hàm Φ ở trên), ít tác dụng với sizing ước lượng từ dữ liệu (ECDF, SOPS). Bài này không hiệu chỉnh xác suất; đây là một điểm có thể cải thiện.
- Thumm, Barucca & Joubert (2023), "Ensemble Meta-Labeling", JFDS (năm/tập theo repo, chưa kiểm chứng trên trang tạp chí): so sánh các phương pháp ensemble cho mô hình thứ cấp.
- Hudson & Thames, "Does Meta Labeling Add to Signal Efficacy?" (2019), https://hudsonthames.org/does-meta-labeling-add-to-signal-efficacy-triple-barrier-method/ : E-mini S&P, primary là giao cắt SMA 20/50 và Bollinger; kết luận meta-labeling cải thiện chỉ số OOS. Không mở được trang (domain bị chặn trong phiên), số liệu chưa kiểm chứng.
- Phản biện: thảo luận "Why meta labeling is not a silver bullet", QuantConnect forum (2023), https://www.quantconnect.com/forum/discussion/14706/ (không mở được). Phê phán thường gặp: meta-label chỉ lọc được khi có đặc trưng chứa thông tin về chế độ thị trường; nếu primary không có edge, lớp meta dễ quá khớp.
- Bằng chứng thực nghiệm 2022–2026 phần lớn là luận văn và blog, chưa thấy bài bình duyệt lớn nào đo trên tiền thật: Nousiainen (2021, Arcada), https://www.theseus.fi/handle/10024/501798 ; luận văn Lund, https://lup.lub.lu.se/student-papers/search/publication/9120301 ; Berger (LMU), https://epub.ub.uni-muenchen.de/69183/1/MA_BergerThomas.pdf. Các nguồn này báo cáo cải thiện, nhưng có thiên lệch công bố.
- Alpha decay: meta-labeling là kỹ thuật, không phải một nguồn alpha, nên không có "post-publication decay" của riêng nó. Edge phụ thuộc tín hiệu sơ cấp và đặc trưng. Mốc chung: McLean & Pontiff (2016) ghi nhận lợi nhuận của anomaly giảm khoảng 58% sau công bố. Các tiền in 2025–2026 về suy giảm do crowding/AI (ví dụ https://arxiv.org/abs/2512.11913) chủ yếu mô hình hoá ở mức nhân tố ngày, không đo trực tiếp alpha nội ngày. Thực tiễn quỹ: dùng mô hình thứ cấp để lọc và định cỡ cho tín hiệu có lý do kinh tế, refit định kỳ, purged CV. Tham số cụ thể của các quỹ: chưa kiểm chứng.

## 3. Chuyển thể cho VN30F1M (cấu hình cuối)
- Dữ liệu: chỉ `data.bars` (5 phút F1M liên tục) và `data.idx5` (VN30 5 phút, để tính basis).
- Biến động: σ5 = độ lệch chuẩn của chênh lệch giá đóng 5 phút trong 240 nến gần nhất.
- Tín hiệu sơ cấp (cố định): tại giá đóng nến i, nếu c_i > max(h của N = 6 nến trước) (nến đầu tiên phá vỡ) thì mua; nếu c_i < min(l của 6 nến trước) thì bán. Chỉ nhận tín hiệu từ 09:30 đến 14:00 và khi đang không có vị thế.
- Triple barrier (tính trên giá đóng): TP = SL = M·σ5·√H với M = 1,5 và H = 24 nến (2 giờ). Barrier dọc là H nến; đóng hết vị thế từ nến 14:20 trở đi (không giữ qua đêm, không giữ qua phiên ATC).
- Nhãn meta: 1 nếu lãi của lệnh primary theo barrier (tính từ c_i đến c_exit) > 0,314 điểm (phí khứ hồi), ngược lại 0.
- Đặc trưng tại thời điểm tín hiệu (16 biến, đều nhân với hướng lệnh nếu có dấu): hướng, giờ trong phiên, σ5/giá, độ rộng kênh/σ5, độ mạnh phá vỡ, lãi từ giá mở cửa, gap qua đêm, lãi 3 nến, tỉ lệ khối lượng 3 nến, lãi 1 ngày và 5 ngày trước (chuẩn hoá theo vol ngày 20 phiên), vol ngày/giá, basis F1M − VN30, số tín hiệu đã có trong ngày, thứ trong tuần, vị trí trong biên độ 20 phiên.
- Mô hình thứ cấp: RandomForest với 300 cây, min_samples_leaf 100, max_features sqrt, class_weight balanced_subsample, n_jobs 1, seed 0. Refit vào phiên đầu mỗi quý (từ 2020-10) trên cửa sổ mở rộng, khi có ít nhất 1500 sự kiện. Chỉ dùng sự kiện có thời điểm thoát trước phiên refit (purge) và bỏ phiên ngay trước đó (embargo 1 phiên). Mô hình được cache theo mốc refit. Trước 2020-10 không giao dịch.
- Sizing: nếu p ≤ 0,5 thì bỏ qua. Nếu không, kích cỡ = 2·(2Φ(z) − 1) với z = (p − 0,5)/√(p(1 − p)), làm tròn bước 0,1 hợp đồng, giới hạn trong [0, 2]. Thực tế trung vị 0,1, trung bình 0,15 hợp đồng.

## 4. Chọn tham số (chỉ `dev_eval`, PRE)
| Cấu hình (RF, sizing LdP) | Sharpe PRE | Ghi chú |
|---|---|---|
| N=12, M=1,0, leaf 100 | 1,10 | primary-only 0,46; lọc 1 lot 1,04 |
| N=12, M=1,0, leaf 300 | 1,05 | lọc 1 lot 1,02 |
| N=12, M=1,5 | 1,30 | primary-only 0,81 |
| N=6, M=1,0 | 1,47 | primary-only 0,54; lọc 1 lot 1,53; LightGBM 1,60 |
| **N=6, M=1,5 (chọn)** | **1,57** | Sharpe PRE cao nhất trong các cấu hình RF |
- Trial count: 6 cấu hình (primary × mô hình), mỗi cấu hình có 2 cách sizing, nên tính bảo thủ khoảng 12 lần thử. H, cửa sổ σ, bộ đặc trưng và ngưỡng 0,5 cố định từ đầu, không tinh chỉnh.
- 4 biến thể chốt trước khi chạy OOS: primary-only 1 lot trên toàn kỳ; primary-only 1 lot chỉ trong giai đoạn có mô hình; lọc meta 1 lot; LightGBM với sizing LdP.
- Chỉ chạy `vnf.run` một lần.

## 5. Kết quả (phí 1 tick)
| Cửa sổ | Sharpe (CI95) | t NW | Điểm | Lệnh | Tỉ lệ thắng | Max DD ký quỹ |
|---|---|---|---|---|---|---|
| PRE | 1,57 (0,91–2,26) | 4,36 | 241,0 | 1375 | 54,0% | −5,6% |
| OOS6 | 3,41 (1,56–5,16) | 2,73 | 38,5 | 108 | 54,6% | −1,5% |
| OOS3 | 2,47 | 1,22 | 11,3 | 54 | 55,6% | −1,5% |

Max DD nhỏ vì kích cỡ trung bình chỉ 0,15 hợp đồng. Sharpe không phụ thuộc quy mô.

Độ nhạy chi phí (Sharpe PRE / OOS6 / OOS3):
- 0 tick: 1,83 / 3,66 / 2,80
- 2 tick: 1,32 / 3,15 / 2,14

Lãi lỗ từng tháng OOS (điểm): 06: +4,1 · 07: +13,3 · 08: +9,8 · 09: +4,9 · 10: +0,5 · 11: +6,9 · 12 (tính đến 07/12): −1,0.

Sharpe từng năm PRE: 2018–2019 không giao dịch (chưa có mô hình) · 2020: 1,24 · 2021: 1,77 · 2022: 3,14 · 2023: 2,13 · 2024: 1,01 · 2025: 0,73 · 2026 (đến tháng 5): 1,42.

So sánh primary và primary + meta:
| Biến thể | PRE SR | OOS6 SR / điểm / lệnh | OOS3 SR / điểm |
|---|---|---|---|
| Primary-only 1 lot (toàn kỳ) | 0,90 | 0,31 / +33,5 / 221 | −0,17 / −7,4 |
| Primary-only 1 lot (từ 2020-10) | 0,96 | 0,31 / +33,5 / 221 | −0,17 / −7,4 |
| Lọc meta RF, 1 lot | 1,85 | 2,70 / +235,4 / 143 | 1,91 / +72,3 |
| **Meta RF + sizing LdP (chính)** | 1,57 | 3,41 / +38,5 / 108 | 2,47 / +11,3 |
| Meta LightGBM + sizing LdP | 1,42 | 2,82 / +55,5 / 115 | 1,59 / +13,7 |

## 6. Rủi ro và giới hạn
- Quá khớp: khoảng 12 lần thử, chọn cấu hình có Sharpe PRE cao nhất. Tuy vậy, mọi cấu hình meta đều vượt primary trên PRE (1,05–1,60 so với 0,46–0,81), nên mức cải thiện không phụ thuộc vào lựa chọn tham số.
- OOS ngắn: OOS3 t = 1,2; CI của OOS6 rộng. Sharpe 3,4 trong OOS6 gần như chắc chắn cao hơn kỳ vọng dài hạn; PRE 2024–2025 chỉ còn 0,7–1,0.
- Sizing phân số: 0,1–0,3 hợp đồng không thực thi được với 1 tài khoản nhỏ. Cần quy mô từ khoảng 10 hợp đồng danh nghĩa trở lên, hoặc dùng bản lọc 1 lot.
- Barrier tính trên giá đóng nến 5 phút và khớp ở giá mở nến sau, nên có trượt giá khi giá vọt qua TP/SL. Chi phí 2 tick vẫn dương.
- Chỉ có OHLCV: không có sổ lệnh và dòng tiền khối ngoại. Đặc trưng basis dùng VN30 5 phút (có từ 2020-05; trước đó là NaN, được mã hoá −999).
- Xác suất RF chưa được hiệu chỉnh. Meyer et al. (2023) cho thấy hiệu chỉnh có ích với sizing Φ cố định.

## 7. Kết luận và độ tươi của edge
- Primary (breakout ngắn hạn) đang suy giảm: PRE 2023–2026 Sharpe khoảng 0 hoặc âm, OOS gần hoà vốn. Đây là hiện tượng quen thuộc của momentum nội ngày đơn giản.
- Lớp meta còn sống. Nó lọc bỏ khoảng 35–50% tín hiệu và giữ được Sharpe dương ổn định ở mọi năm 2020–2026 cũng như trong OOS. Biên lợi nhuận mỗi lệnh mỏng và Sharpe PRE có xu hướng giảm (2022: 3,1 → 2025: 0,7), nên đánh giá là **còn sống nhưng có dấu hiệu suy giảm chậm**.
- Khuyến nghị: theo dõi thêm OOS bằng bản 1 lot và bổ sung bước hiệu chỉnh xác suất trước khi xem xét triển khai.
