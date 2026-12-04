# Analysis service

## Engine phân tích sâu 1 mã (`quantik_analysis`)

Engine on-demand cho đúng 1 mã. Đầu vào là DataFrame OHLCV của mã và của VNINDEX do
nơi gọi cung cấp (lấy trực tiếp từ vnstock); engine không gọi mạng, không đọc đồng hồ
hệ thống, không lưu giá. Không có thành phần cross-sectional hay toàn sàn (ADR 0004).
Kết quả là `AnalysisReport` bất biến, serialize JSON, xác định (seed từ mã bằng blake2b).

```python
from quantik_analysis import AnalysisConfig, analyze

report = analyze("FPT", ohlcv, index_ohlcv, AnalysisConfig(exchange="HOSE"))
report.to_json()
```

Hợp đồng đầu vào: `DatetimeIndex` tăng dần; cột `open, high, low, close, volume`; giá bằng
VND tuyệt đối (không phải nghìn đồng), đã điều chỉnh cổ tức/chia tách; khối lượng bằng cổ phiếu.
Khuyến nghị >= 750 phiên (3 năm). Dưới ngưỡng từng thành phần, thành phần đó ghi lỗi vào
`component_errors` và báo cáo vẫn được tạo (`status = "PARTIAL"`).

### Module

| Module | Nội dung |
| --- | --- |
| `market_rules` | Biên độ HOSE 7% / HNX 10% / UPCOM 15%, bước giá, lô 100, T+2, phí 0,15%/chiều, thuế bán 0,1%, trượt giá theo hạng ADV. Mọi hằng số ghi nguồn và đánh dấu unverified. |
| `quality` | Audit dữ liệu: FAIL cứng (thiếu cột, không hữu hạn, volume âm, index không tăng, dữ liệu tương lai) và điểm trừ (lịch sử ngắn, trùng ngày, OHLC vô lý, giá không dương, volume 0, thiếu phiên, dữ liệu cũ). Cờ ngày khoá trần/sàn. |
| `liquidity`, `costs` | ADV20, hạng A/B/C/D, cổng giao dịch được; chi phí khứ hồi và lợi nhuận ròng. |
| `volatility` | GJR-GARCH(1,1) Student-t bằng `arch`, rolling (cửa sổ 1000, refit mỗi 21 phiên), ràng buộc ổn định (a + b + g/2 < 1), fallback EWMA khi fit lỗi hoặc không ổn định. |
| `regime` | HMM với đặc trưng [r, ln realized vol 10d], K ∈ {2,3} theo BIC, >= 10 khởi tạo, hiển thị xác suất filtered (forward algorithm). Chế độ VNINDEX: CRISIS/BULL/BEAR/WEAK/NEUTRAL. |
| `forecast` | Nón giá Filtered Historical Simulation cắt theo biên độ ngày; split conformal; drift 0 hoặc momentum co ngót; ARIMA chỉ dùng khi thắng random walk theo Diebold-Mariano p < 0,05. |
| `backtests` | VaR Kupiec POF, Christoffersen independence và conditional coverage, Basel traffic light; coverage conformal; Brier, Brier skill, ECE, reliability; Wilson CI. |
| `probability` | Xác suất tăng N phiên dạng tần suất thực nghiệm của setup tương tự trong lịch sử mã (n, k, Wilson CI); mẫu chồng lấn được thưa hoá. |
| `structure` | Hỗ trợ/kháng cự, trend quality (R² x dấu độ dốc), ER Kaufman, CMF, Hurst. |
| `risk_plan` | ATR14, dừng lỗ/chốt lời làm tròn theo bước giá đúng sàn và nằm trong biên độ phiên kế tiếp, sizing, ngày thoát thanh khoản. |
| `scoring` | Điểm tuyệt đối 0-100 (trọng số cấu hình, nhân hệ số regime VNINDEX) và percentile so với lịch sử 3 năm của chính mã; nhãn hành động. |
| `pipeline` | `analyze(symbol, ohlcv, index_ohlcv, config)`. |

### Quy tắc đáng chú ý

- Nhãn hành động trung tính: `TICH_CUC`, `THEO_DOI`, `THAN_TRONG`, `RUI_RO_CAO`, kèm lý do
  (mã + câu tiếng Việt). Khi dữ liệu không qua cổng chất lượng: `KHONG_DU_DIEU_KIEN`.
  Engine không phát ra nhãn mua/bán.
- `scoring.score_kind = "descriptive"` cho tới khi cấu hình `score_validated=True` (chỉ đặt khi
  điểm đã qua cổng kiểm định). Percentile tính trên điểm lõi kỹ thuật (chỉ các yếu tố có chuỗi
  lịch sử: trend quality, momentum, relative strength, CMF, độ biến động thấp) trong tối đa 756 phiên.
- Hiệu chuẩn: `calibration.status` là `calibrated`, `not_calibrated` (trượt Kupiec/Christoffersen
  hoặc coverage conformal) hoặc `insufficient_data` (OOS ít hơn 500 phiên cho cổng VaR);
  hai trạng thái sau mang nhãn `model not calibrated`.
- HMM: fit tại mốc (hmm_min_obs + m x hmm_refit_every) gần cuối nhất, rồi lọc toàn chuỗi bằng
  forward algorithm; trạng thái sắp theo mean lợi suất sau mỗi lần fit.
- Conformal: điểm |tổng h lợi suất| / sigma_h tại các gốc OOS; hiệu chuẩn trên tối đa 500 điểm cuối;
  kiểm coverage bằng cách hiệu chuẩn trên 60% đầu và đo trên 40% cuối.
- Xác định: seed từ mã bằng blake2b; HMM chạy 1 luồng BLAS/OpenMP để không lệch số học giữa các lần chạy.
- Thành phần phụ thuộc lỗi ghi `DEPENDENCY_FAILED:<tên>` thay vì chạy tiếp.

### Cấu hình

Mọi hằng số nằm ở `AnalysisConfig` (`config.py`): sàn, ngày tham chiếu `as_of` (tuỳ chọn, để kiểm
dữ liệu cũ/tương lai), cửa sổ GARCH/HMM, mức conformal, tham số tài khoản (500 triệu VND, rủi ro
2%, vị thế tối đa 15%, tối đa 5% ADV20), bội số ATR, trọng số điểm và hệ số regime.

### Kiểm thử

```bash
uv run pytest -q
uv run pytest -q --cov=quantik_analysis
uv run ruff check .
```

Test dùng dữ liệu tổng hợp seed cố định (`tests/engine_synth.py`), không mạng.
