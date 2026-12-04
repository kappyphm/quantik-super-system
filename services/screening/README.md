# quantik-screening

Engine quét toàn sàn của screening service. Nhận dữ liệu OHLCV từ nguồn bên ngoài, trả kết quả chấm điểm theo `run_id`. Engine không lưu giá, không ghi file giá, không gọi mạng trong code lõi.

## Chạy kiểm thử

```
uv sync
uv run pytest -q                                   # toàn bộ test
uv run pytest -q --cov=quantik_screening --cov-report=term-missing
uv run ruff check .
uv run pytest -q --runslow -s tests/test_perf.py     # benchmark 1.500 mã x 400 bar (mặc định bị bỏ qua)
```

Test dùng dữ liệu tổng hợp sinh bằng numpy với seed cố định (`tests/synth.py`), nguồn giả `FakeSource` cho pipeline end-to-end.

## Dùng

```python
from datetime import date
from quantik_screening.pipeline import run_screening, Slot, ScreeningConfig

run = run_screening(source, date(2026, 12, 4), Slot.PM, ScreeningConfig())
run.to_json()          # ScreeningRun bất biến, serialize được JSON
```

`source` là bất kỳ đối tượng nào thỏa `PriceSource` (`data.py`): `listing()`, `fetch_ohlcv(symbols, end)`, `fetch_index(end)`. Giá tính bằng VND, khối lượng bằng cổ phiếu, index là `DatetimeIndex` phiên giao dịch.

## Kiến trúc module

| Module | Vai trò |
|---|---|
| `market_rules.py` | Hằng số thị trường đóng băng (biên độ, bước giá, lô, thuế, phí, trượt giá theo ADV). Mỗi hằng có nguồn và nhãn `unverified`. Mọi nơi khác import từ đây. |
| `data.py` | Protocol `PriceSource`, kiểm tra OHLCV, cờ khóa trần/sàn, lọc lỗi dữ liệu (`|r|` > biên độ cao nhất + biên), `Prepared` (lợi suất đã làm sạch, giá dựng lại, giá trị giao dịch). |
| `features.py`, `criteria.py` | 21 tiêu chí S/A/D tristate (TRUE/FALSE/UNAVAILABLE) kèm mã lý do và số phiên tối thiểu. Lớp `descriptive`: mô tả trạng thái, không phải dự báo. |
| `factors.py` | ivol63, amihud63, max5, high52, ceil_freq63, trend_q, mom_12_1, mom_6_1, rev5, cmf20, beta252 (Vasicek 0.6/0.4), turn_chg, resid_mom. Giá trị tại ngày t chỉ dùng dữ liệu <= t. |
| `universe.py` | Cổng tradable (>= 250 phiên, giá, ADV20 trung vị, tỷ lệ ngày giao dịch, chuỗi khóa trần/sàn, volume explosion, đột biến không xu hướng) và loại top decile điểm pump-dump. |
| `composite.py` | Winsorize 1/99, rank-gauss, trung hòa ngành tùy chọn, trọng số EW hoặc IC co về đều (lambda = T/(T+T0)), trần 40%, gộp factor tương quan > 0.7 bằng PC1. Hướng dấu mặc định: -ivol63, -amihud63, -max5, -ceil_freq63, +high52. |
| `labels.py` | "Khỏe" và "Hidden gem" theo phần tính được từ OHLCV. |
| `validation/` | `harness` (`run_study`, xem mục Study), `stats` (rank IC, Newey-West, ICIR), `portfolio` (quantile long-only có chi phí, không vào lệnh ngày khóa trần, hoãn thoát khi khóa sàn, T+2), `fama_macbeth`, `dsr`, `pbo` (CSCV), `splits` (purged k-fold + embargo, walk-forward), `bootstrap` (stationary block), `registry` (đếm số lần thử), `gates` (PASS GATES và tier). |
| `serialize.py` | Chuyển đối tượng kết quả bất biến sang JSON an toàn. |
| `pipeline.py` | `run_screening(source, session, slot, config) -> ScreeningRun`. |

## Kết quả một lần chạy

`ScreeningRun` (frozen) gồm `run_id` (uuid), `policy_version`, `session`, `slot`, `input_kind`, `data_session`, danh sách `SymbolResult`, bảng xếp hạng top_n, thống kê lý do loại, tier của composite. Mỗi `SymbolResult`: 21 tiêu chí kèm trạng thái và lý do, 3 nhóm điểm, nhận định, factor z, composite, nhãn, tier, lý do loại.

Atomic: lỗi của một mã (dữ liệu hỏng, thiếu, cũ, ngoại lệ bất ngờ) chỉ tạo rejection reason cho mã đó. Lỗi toàn nguồn (không có listing, không có VNINDEX, nguồn ném lỗi) ném `ScreeningError` và không tạo run. Lỗi ở bước composite không làm mất kết quả tiêu chí.

## Study (kiểm định)

`validation.harness.run_study(panel, index, StudyConfig)` chạy quy trình methodology-spec §3 trên panel `dict[symbol, Prepared]` và VNINDEX, trả `StudyReport` (JSON) chứa `GateInputs`, `GateReport` và tier. Gắn vào pipeline bằng `ScreeningConfig(gate_report=report.gate_report)`.

- Tín hiệu hàng tuần, vào lệnh ở close t+1, giữ `rebalance` phiên (>= T+2).
- 504 phiên cuối (24 tháng) bị khóa: ở chế độ khóa, dữ liệu này bị cắt khỏi mọi đầu vào trước khi tính. Mở khóa một lần bằng `HoldoutLock` (`unlock()`, dùng lần hai ném `HoldoutAlreadyUsed`); kết quả trước holdout giống hệt ở hai chế độ.
- Trọng số composite (và dấu factor nếu `learn_signs`) chỉ học từ IS, hoặc walk-forward mở rộng (`walk_forward`, `refit_every`); dữ liệu học bị cắt tại điểm học nên lợi suất tương lai không vượt qua nó.
- Quantile và top-N có chi phí; mọi trial (Q1/Q5 từng factor, biến thể composite, bài kiểm IC) được đăng ký; `effective_n` theo cụm tương quan lợi nhuận trial; DSR dùng phương sai Sharpe OOS giữa các trial; PBO qua CSCV.
- Robustness: tỷ lệ năm có IC dương >= 70%, lag +1 ngày, chi phí x2, bỏ 5% ADV đầu và cuối, CI bootstrap của IC trung bình. Trượt robustness thì tier tối đa EXPERIMENTAL.

## Tier

- Tiêu chí 21: luôn `DESCRIPTIVE`.
- Composite và nhãn: tier lấy từ `ScreeningConfig.gate_report` (kết quả `validation.gates.evaluate_gates`). Không có bằng chứng kiểm định thì `DESCRIPTIVE`.
- `VERIFIED`: qua mọi gate. `EXPERIMENTAL`: qua các gate bằng chứng thống kê (NW t, IC trung bình, ICIR) nhưng còn gate khác trượt hoặc chưa đánh giá. `DESCRIPTIVE`: còn lại, hiển thị là "sàng lọc mô tả, không phải dự báo".

## Hiệu năng

`run_screening` với 1.500 mã x 400 bar synthetic: khoảng 22 giây (một máy cloud, một lần đo).

## Giới hạn hiện tại

- Hằng số thị trường chưa xác minh từ văn bản gốc.
- Cổng giá tối thiểu 5.000 VND dùng cột `raw_close` nếu nguồn cấp; nếu không chỉ áp cho bar từ `UniverseConfig.price_floor_cutoff` (mặc định 2025-06-01) trở đi.
- Nhãn Hidden gem thiếu bộ lọc chất lượng cơ bản (ROE, dòng tiền, đòn bẩy) và dùng abnormal volume thay cho turnover do không có số cổ phiếu lưu hành.
- Ngành lấy từ `Listing.sector` của nguồn; thiếu ngành thì bỏ qua trung hòa ngành cho mã đó.
- Bằng chứng nghiên cứu hiện tại (DSR thấp) chưa đủ cho tier `VERIFIED`.
