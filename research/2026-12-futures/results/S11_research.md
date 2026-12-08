# S11: Order flow imbalance (proxy từ OHLCV): tiếp diễn nội ngày trên VN30F1M

Nghiên cứu, không phải khuyến nghị đầu tư. File: `strategies/s11_order_flow.py`, kết quả `results/S11.json`.

## 1. Tóm tắt
- Kết luận: **trượt** (có thể xếp "có điều kiện" như một tín hiệu phụ, nhưng không phải chiến lược độc lập).
- Trên PRE, dòng lệnh tích luỹ từ đầu phiên (BVC + tick rule 1 phút) dự báo lợi nhuận 5–60 phút tới theo chiều **tiếp diễn**, không thấy đảo chiều ở cửa sổ tích luỹ ≥ 30 phút. PRE Sharpe 1,68 (t NW 4,8).
- Edge suy giảm rõ: Sharpe theo năm giảm từ 2,0–3,6 (2018–2023) còn 1,1 / 0,3 / 0,4 (2024 / 2025 / 2026 trước OOS). OOS6 Sharpe 1,03 (78 điểm, t 0,67, gần như toàn bộ lãi đến từ tháng 7), OOS3 Sharpe −1,29.
- Proxy dòng lệnh **không thêm gì đáng kể so với momentum giá nội ngày**: biến thể đối chứng chỉ dùng giá cho kết quả tương đương (PRE 1,37, OOS6 1,19). Với OHLCV, BVC/CLV về bản chất là một hàm biến đổi của lợi nhuận.

## 2. Nguồn và thực tiễn quỹ
- Cont, Kukanov, Stoikov (2014), "The price impact of order book events", J. Financial Econometrics 12(1): biến động giá mid ngắn hạn tuyến tính theo OFI ở mức giá tốt nhất, hệ số tỉ lệ nghịch độ sâu sổ lệnh. Quan hệ này **đồng thời** (contemporaneous), không phải dự báo. https://arxiv.org/abs/1011.6402
- Easley, López de Prado, O'Hara (2012), "Flow toxicity and liquidity in a high frequency world", RFS 25(5): VPIN và bulk volume classification (BVC). https://ideas.repec.org/a/oup/rfinst/v25y2012i5p1457-1493.html
- Easley, López de Prado, O'Hara (2016), "Discerning information from trade data", JFE 120(2): tick rule và BVC đều phân loại phía chủ động tương đối tốt; BVC gắn với giao dịch có thông tin hơn. https://ideas.repec.org/a/eee/jfinec/v120y2016i2p269-285.html
- Andersen, Bondarenko (2015, Review of Finance; WP CREATES 2013-42/43): trên E-mini S&P, BVC phân loại kém tick rule; khả năng dự báo của VPIN đến từ sai số phân loại tương quan với biến động. https://repec.econ.au.dk/repec/creates/rp/13/rp13_43.pdf
- Kolm, Turiel, Westray (2023), "Deep order flow imbalance", Mathematical Finance 33(4): OFI đa cấp + LSTM trên 115 mã Nasdaq; tầm dự báo hiệu quả chỉ khoảng **2 lần thay đổi giá trung bình** (giây đến phút với cổ phiếu thanh khoản). https://papers.ssrn.com/abstract=3900141
- Cont, Cucuringu, Zhang (2023), "Cross-impact of order flow imbalance in equity markets", Quantitative Finance 23(10): OFI chéo cải thiện dự báo ngoài mẫu nhưng hiệu ứng ngắn hạn và **suy giảm nhanh**. https://arxiv.org/abs/2112.13213
- Thị trường mới nổi: CSI 300 futures (arXiv 2505.17388, 2025) và BankNifty (arXiv 2507.22712, 2025) dùng dữ liệu tick/sổ lệnh; hiệu quả OFI phụ thuộc mạnh vào thời gian phản ứng, lọc tín hiệu không cải thiện ổn định. Chưa tìm thấy nghiên cứu OFI trên VN30F.
- Thực tiễn quỹ: OFI là nguyên liệu của market-making/HFT với độ trễ micro–mili giây, dữ liệu L2/L3 và nắm giữ giây–phút (theo các bài trên; quy mô cụ thể ở các quỹ chưa kiểm chứng). Ở tần suất 5 phút với OHLCV, thứ còn lại chủ yếu là thành phần momentum nội ngày chậm, không phải alpha vi cấu trúc.
- Alpha decay: trong tài liệu, nửa đời của OFI ở cấp sổ lệnh tính bằng giây; ở dữ liệu của ta xem mục 5.3.

## 3. Chuyển thể cho VN30F1M (cấu hình chốt)
- BVC trên nến 5 phút: `bvc = (2·Φ(Δp/σ) − 1)·V`, Δp = thay đổi giá đóng cửa (nến đầu phiên: c − o), σ = độ lệch chuẩn của 1000 Δp 5 phút trước đó (nhân quả).
- Tick rule trên nến 1 phút (`data.bars1`): `sign(Δc)` (bằng 0 thì giữ dấu trước), nhân V; chỉ dùng nến 1 phút có nhãn ≤ nhãn nến 5 phút ra quyết định.
- Imbalance tích luỹ từ đầu phiên `I = Σsigned/ΣV`, chuẩn hoá `z = I·√n` (n = số nến 5 phút đã qua trong phiên). Tín hiệu = trung bình z_BVC và z_tick (ngày thiếu dữ liệu 1 phút thì dùng z_BVC).
- Vào lệnh 1 hợp đồng theo dấu z khi |z| > 1,0, chỉ trong 09:30–14:00, tối đa 1 vị thế mở; thoát khi z quay về dưới +0,5 (long) / trên −0,5 (short), có thể vào lại sau đó; buộc đóng từ nến 14:20 (khớp 14:25), không giữ qua đêm, không qua ATC.
- Không stop cứng (thoát theo tín hiệu là stop). Không vol-targeting.

## 4. Chọn tham số (chỉ `dev_eval` trên PRE)
- Phân tích IC trước khi viết chiến lược: 3 proxy (BVC, CLV×V, tick rule 1m) × cửa sổ {5, 15, 30, 60, 120 phút, từ đầu phiên} × tầm {5, 15, 30, 60 phút}, có kiểm soát lợi nhuận cùng cửa sổ (chỉ để định hướng; CLV yếu nhất nên bỏ).
- Lưới dev_eval: sig {avg, bvc, tr} × thr_in {0,75; 1,0; 1,5; 2,0} × thr_out {0; 0,5} (24) + giờ bắt đầu {09:15, 10:00} (2) + 1 lần chạy đầu + 2 đối chứng momentum giá = **29 cấu hình (trial count)**.
- Kết quả PRE nổi bật: tr 0,75/0 SR 1,74; avg 1,0/0,5 SR 1,71; avg 0,75/0,5 SR 1,63; avg 0,75/0 SR 1,50; ngưỡng ≥ 1,5 SR ≤ 0,85, ngưỡng 2,0 âm. Chọn avg 1,0/0,5 (dùng cả hai proxy, láng giềng ổn định, DD thấp hơn tr-only ở thr_out 0,5). 3 biến thể chọn trước OOS: tick-rule-only, BVC-only, đối chứng momentum giá.
- Với 29 lần thử, SR kỳ vọng max của nhiễu khoảng 2,3·σ(SR) ≈ 0,8 (σ ≈ 1/√7,5 năm); PRE SR 1,68 vẫn vượt, nhưng sự suy giảm sau 2023 quan trọng hơn kiểm định này.

## 5. Kết quả (1 tick trượt giá, phí 0,057/chiều)
| Cửa sổ | Sharpe | t NW | Điểm | Số lệnh | Tỉ lệ thắng | TB/lệnh | Max DD ký quỹ |
|---|---|---|---|---|---|---|---|
| PRE | 1,68 (CI95 1,09–2,27) | 4,80 | 1258,7 | 865 | 45,7% | 1,46 | −50,3% |
| OOS6 | 1,03 (CI95 −2,70–4,11) | 0,67 | 78,4 | 67 | 43,3% | 1,17 | −18,7% |
| OOS3 | −1,29 | −0,54 | −41,6 | 30 | 33,3% | −1,39 | −18,7% |

Độ nhạy chi phí (Sharpe PRE / OOS6 / OOS3): 0 tick 1,90 / 1,21 / −1,12; 2 tick 1,46 / 0,85 / −1,47.

Lãi lỗ từng tháng OOS (điểm): 06: −15,6; 07: +114,5; 08: +21,1; 09: −4,4; 10: −37,6; 11: +41,4; 12 (đến 07/12): −40,9.

Sharpe từng năm PRE: 2018 3,59; 2019 2,03; 2020 2,20; 2021 2,63; 2022 1,88; 2023 2,17; 2024 1,10; 2025 0,33; 2026 (đến 05) 0,38.

Biến thể (Sharpe PRE / OOS6 / OOS3; số lệnh OOS6):
| Biến thể | PRE | OOS6 | OOS3 | Lệnh OOS6 |
|---|---|---|---|---|
| Tick rule only, 0,75/0 | 1,72 | −0,59 | −1,40 | 115 |
| BVC only, 1,0/0 | 1,25 | 0,86 | −1,10 | 88 |
| Đối chứng momentum giá (không dùng volume), 1,0 | 1,37 | 1,19 | −0,04 | 106 |

Look-ahead: ok = true (6 lát cắt, 3 trong OOS, không lệch).

### 5.3 Alpha decay ở tần suất phút (IC tương quan z với lợi nhuận tương lai từ giá mở nến kế tiếp)
- Imbalance của **riêng 1 nến 5 phút** (BVC) dự báo 5 phút tới: IC 0,068 (2019), 0,070 (2020), 0,045 (2021), 0,025 (2022), ≈ 0 từ 2023. Thành phần nhanh nhất đã chết hoàn toàn.
- Imbalance tích luỹ từ đầu phiên (BVC) với tầm 30 phút: 0,049 / 0,028 / 0,054 / 0,093 / 0,064 / 0,045 / 0,058 (2019–2025), 0,014 (2026-01→05); OOS6 (sau khi chốt, chỉ chẩn đoán) 0,029. Tick rule: 2024–25 0,044, OOS6 0,020 (60 phút: 0,008).
- IC tăng theo tầm 5 → 60 phút (tiếp diễn, không đảo chiều) nhưng phần lớn trùng với momentum giá: khi kiểm soát lợi nhuận cùng cửa sổ, OFI chỉ còn ý nghĩa ở tầm 5–15 phút (t ≈ 3–5) và mất ý nghĩa ở 30–60 phút (t ≈ 1–2). Đảo chiều ngắn chỉ thấy ở lợi nhuận 1 nến (t −4,4 cho tầm 15 phút), không phải ở dòng lệnh.
- Lợi nhuận kỳ vọng mỗi lệnh (~1,2–1,5 điểm) chỉ gấp ~4–5 lần chi phí khứ hồi 0,314; IC giảm một nửa là đủ xoá edge.

## 6. Rủi ro và giới hạn
- **Không có sổ lệnh**: không tính được OFI thật (thay đổi khối lượng ở giá bid/ask tốt nhất, huỷ lệnh), không có phía chủ động thật. BVC và CLV là hàm của Δp nên tương quan cơ học với lợi nhuận; tick rule trên nến 1 phút thô hơn nhiều so với tick rule trên từng giao dịch (Andersen-Bondarenko đã cho thấy BVC kém tick rule trên giao dịch).
- **Dữ liệu 1 phút thiếu 03–10/2023** (chỉ ~50% số nến năm 2023); ngày thiếu dùng BVC.
- **Hạn chế nhỏ của harness** (không phải lỗi rò rỉ): `Data.until(cut)` cắt `bars1` tại nhãn ≤ cut, trong khi nến 5 phút nhãn cut đã chứa các nến 1 phút cut..cut+4. Chiến lược dùng thông tin 1 phút chậm 4 phút so với nến 5 phút để qua look-ahead check. Với tín hiệu tích luỹ, ảnh hưởng nhỏ; với tín hiệu vi cấu trúc thì đáng kể.
- Quá khớp: 29 cấu hình; cấu hình chọn không phải tốt nhất PRE nhưng nằm trong vùng tốt nhất; OOS rất ngắn (67 lệnh), CI Sharpe OOS6 rất rộng.
- Thực thi: 1 hợp đồng, khớp ở giá mở nến kế tiếp với 1 tick trượt giá là hợp lý với thanh khoản VN30F1M; nến nhiều biến động có thể trượt nhiều hơn.

## 7. Kết luận: độ "tươi" của edge
- Thành phần OFI tần suất cao (1 nến 5 phút): **đã chết** từ 2023.
- Thành phần tích luỹ trong phiên (tiếp diễn 15–60 phút): **đang suy giảm**. Sharpe năm từ ~2 xuống 0,3–1,1 từ 2024; OOS6 dương nhờ một tháng, OOS3 âm; về bản chất là momentum nội ngày và không vượt đối chứng chỉ dùng giá.
- Không đưa vào sản xuất như chiến lược độc lập. Nếu dùng thì chỉ làm feature phụ (z_BVC tích luỹ) cho mô hình momentum/ML nội ngày; muốn khai thác OFI đúng nghĩa cần dữ liệu sổ lệnh L1/L2 theo tick.
