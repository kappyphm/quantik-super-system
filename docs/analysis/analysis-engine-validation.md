# Kiểm định lịch sử bộ phân tích chuyên sâu

Kết quả của chính sách `absolute-deep-2` (`services/analysis/app/deep.py`) khi chạy lùi trên dữ liệu thật. Script tái lập nằm ở `research/analysis-engine-validation/`.

## Cách kiểm định

- **Dữ liệu:** nến ngày từ API chart DNSE cho 711 mã HOSE và HNX đang niêm yết (danh sách trong `research/analysis-engine-validation/symbols.json`) và VNINDEX, từ 2018-01. Dữ liệu giá không lưu trong repo.
- **Mốc chấm:** cứ 10 phiên một lần, từ 2019-03-01 đến 2026-11-11, tổng 190 mốc.
- **Tập mã tại mỗi mốc:** mã có giao dịch tại mốc đó, đủ 252 phiên và có ADV20 ≥ 5 tỷ VND. Trung bình 152 mã mỗi mốc, tổng 28.894 lần chấm.
- **Cách gọi:** gọi `score_symbol` và `build_deep_report` đúng như pipeline, với 252 phiên gần nhất của mã và của VNINDEX tính đến mốc chấm. Không truyền sàn (mặc định HOSE, như pipeline). Điểm khác duy nhất: ngày "hôm nay" của kiểm tra chất lượng dữ liệu được đặt bằng ngày mốc chấm.
- **Kết quả đo:** lợi nhuận 10 phiên, vào ở giá mở phiên sau mốc chấm, ra ở giá đóng phiên thứ 10. Lợi nhuận vượt tính so với trung bình đồng tỷ trọng của các mã trong cùng mốc. Rank IC là tương quan Spearman theo từng mốc; t-stat dùng Newey-West lag 2.
- **Chia giai đoạn:** trong mẫu 2019–2022, ngoài mẫu 2023–2026.

## Kết quả

**Điểm cuối (`final_score.score`):**

| | Toàn kỳ | 2019–2022 | 2023–2026 |
|---|---|---|---|
| Rank IC (t) | 0,047 (3,0) | 0,066 (2,5) | 0,029 (1,8) |

**Lợi nhuận vượt 10 phiên theo nhóm ngũ phân vị của điểm (bps), Q1 thấp → Q5 cao:**

| | Q1 | Q2 | Q3 | Q4 | Q5 |
|---|---|---|---|---|---|
| Toàn kỳ | −73 | +4 | +2 | +15 | +53 |
| 2023–2026 | −49 | +6 | +9 | −3 | +37 |

**Khuyến nghị:**

| Hành động | Tỷ lệ lần chấm | Lợi nhuận vượt 10 phiên |
|---|---|---|
| BUY_NOW | 3,5% | +99 bps (2019–2022: +119, t 1,4; 2023–2026: +78, t 0,9) |
| WATCH | 60,8% | +17 bps |
| AVOID | 35,7% | −39 bps |

**Rank IC của từng thành phần, 2023–2026 (t):**
- `lock_safety` 0,044 (1,9)
- `trend_quality` 0,025 (1,7)
- `cmf` 0,014 (1,0)
- `alpha_composite` 0,005 (0,3)
- `forecast_ret` 0,002 (0,1)
- `hmm_regime` 0,000 (0,0)
- `forecast_conf` −0,014 (−1,6)
- `distribution_quality` −0,022 (−1,2)

**Mô phỏng rủi ro:**
- Dải p05–p95 phủ 92,6% lợi nhuận 10 phiên thực tế (dưới p05: 3,9%; trên p95: 3,4%).
- Hệ số giãn conformal 1,28 được ước lượng trên 2019–2022; độ phủ 2023–2026 là 94%.
- Xác suất lỗ quá 3% trung bình 0,33, tần suất thực 0,31.
- `prob_up` không có kỹ năng so với tỷ lệ nền (Brier skill −0,004), nên gắn `prob_up_calibrated = false`.

**Kế hoạch giao dịch:**
- 54,5% lần chấm có kế hoạch hợp lệ.
- Kết quả thực trong 10 phiên (vào ở giá đóng mốc chấm, chạm cả hai mức cùng phiên thì tính dừng lỗ): trung bình +0,11R trước phí, tỷ lệ có lãi 36%.

## Giới hạn

- Danh sách mã là mã đang niêm yết, nên mã đã huỷ niêm yết bị thiếu (thiên lệch sống sót).
- Trọng số điểm cuối được chọn khi đã biết IC 2023–2026 của từng thành phần (`docs/decisions/0020-analysis-scoring-v2.md`). Kết quả 2023–2026 của điểm cuối vì vậy không phải kiểm định độc lập.
- t-stat của BUY_NOW chưa đạt mức có ý nghĩa thống kê ở từng giai đoạn.
- Rank IC chưa trừ chi phí giao dịch. Kế hoạch giao dịch tính R trước phí.
- Giá DNSE là giá điều chỉnh ngược. Kiểm định không mô phỏng khớp lệnh khi giá trần/sàn.
