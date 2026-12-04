# Kiến trúc engine

Tài liệu mô tả phần engine tính toán hiện có trong `services/screening` (`quantik_screening`) và `services/analysis` (`quantik_analysis`). Engine là thư viện Python thuần: nhận dữ liệu OHLCV làm tham số, trả kết quả bất biến, không gọi mạng, không ghi file giá, không đọc đồng hồ hệ thống trong code lõi. Kiến trúc tổng thể của hệ thống nằm ở [overview.md](overview.md).

## 1. Vị trí engine trong hệ thống

```mermaid
flowchart LR
    V[(vnstock)] --> P[PriceSource<br/>do nơi gọi cung cấp]
    P --> ES[Engine screening<br/>run_screening]
    P --> EA[Engine analysis<br/>analyze]
    ES --> RS[ScreeningRun<br/>theo run_id]
    EA --> RA[AnalysisReport]
    subgraph SV[Lớp service bọc engine - chưa triển khai]
        API[API theo packages/contracts]
        DB[(DB riêng mỗi service)]
        GW[Gateway, identity, quota]
    end
    RS -.-> SV
    RA -.-> SV
```

- Engine nằm bên trong ranh giới của từng service. Hai engine không dùng chung module, không tiền xử lý chung, không gọi nhau ([AGENTS.md](../../AGENTS.md), [ADR 0004](../decisions/0004-drop-cross-sectional.md)).
- Engine không lưu giá ([ADR 0002](../decisions/0002-no-price-storage.md)). Dữ liệu vào là tham số hàm; dữ liệu trung gian chỉ tồn tại trong tiến trình gọi. Ngoại lệ duy nhất là cache fit GARCH theo nội dung dữ liệu (LRU 256, trong tiến trình, `volatility.clear_fit_cache`).
- API, DB, gateway, identity, quota, lịch chạy slot, lưu báo cáo thuộc lớp service bọc engine. Lớp này chưa triển khai; `apps/web`, `packages/contracts`, `services/identity` mới có file giữ chỗ thư mục. Hợp đồng API đổi qua PR riêng.

## 2. Engine screening

### 2.1 Sơ đồ module

```mermaid
flowchart TD
    MR[market_rules<br/>MarketRules, DEFAULT_RULES]
    D[data<br/>PriceSource, Listing, validate_ohlcv,<br/>flag_lock_days, prepare -> Prepared]
    F[features<br/>compute_features]
    C[criteria<br/>evaluate_criteria, score_groups,<br/>overall_score, assess, hard_pass]
    FA[factors<br/>compute_factors, factor_panel]
    U[universe<br/>tradable_gate, pump_dump_score,<br/>apply_universe]
    CO[composite<br/>cross_section_z, build_composite]
    L[labels<br/>assign_labels]
    PL[pipeline<br/>run_screening -> ScreeningRun]
    VA[validation<br/>stats, portfolio, fama_macbeth, dsr, pbo,<br/>splits, bootstrap, registry, gates]
    H[validation.harness<br/>run_study, HoldoutLock]
    S[serialize<br/>jsonable]
    MR --> D
    D --> F --> C
    D --> FA --> CO
    D --> U --> CO --> L
    C --> PL
    CO --> PL
    L --> PL
    U --> PL
    PL --> S
    D --> H
    CO --> H
    VA --> H
    H -->|GateReport| PL
```

| Module | Vai trò |
|---|---|
| `market_rules` | Dataclass `MarketRules` bất biến (biên độ, bước giá, lô, thuế, phí, T+2, dung sai khoá trần/sàn, biên lỗi dữ liệu, bậc trượt giá theo ADV20). Mọi module khác import từ đây. |
| `data` | Protocol `PriceSource` (`listing()`, `fetch_ohlcv(symbols, end)`, `fetch_index(end)`), `Listing`, `validate_ohlcv`, `flag_lock_days`, `prepare` trả `Prepared` (lợi suất đã làm sạch, giá dựng lại, giá trị giao dịch). |
| `features`, `criteria` | `compute_features` và 21 tiêu chí tristate (`State`: TRUE/FALSE/UNAVAILABLE) kèm `Reason` và số phiên tối thiểu; `score_groups` gộp theo ba nhóm; `hard_pass` kiểm thanh khoản tối thiểu. |
| `factors` | 13 factor (`FACTOR_NAMES`): ivol63, amihud63, max5, high52, ceil_freq63, trend_q, mom_12_1, mom_6_1, rev5, cmf20, beta252, turn_chg, resid_mom. Giá trị tại ngày t chỉ dùng dữ liệu đến t. |
| `universe` | `UniverseConfig`, `tradable_gate` (lịch sử, giá, ADV20, tỷ lệ ngày giao dịch, chuỗi khoá trần/sàn, volume explosion), `pump_dump_score` và loại decile cao nhất trong `apply_universe`. |
| `composite` | `winsorize`, `rank_gauss`, `neutralize_sector`, `equal_weights`, `ic_weights`, `cap_weights`, `merge_correlated` (PC1 cho cặp tương quan > 0,7), `build_composite`. |
| `labels` | `assign_labels`: nhãn "Khỏe" và "Hidden gem" theo phần tính được từ OHLCV. |
| `pipeline` | `run_screening(source, session, slot, config) -> ScreeningRun`; `ScreeningConfig`, `Slot` (AM/PM), `ScreeningError`. |
| `validation/*` | `stats` (`ic_series`, `ic_summary`, `nw_t`), `portfolio` (`quantile_portfolios`), `fama_macbeth`, `dsr` (`deflated_sharpe`), `pbo` (`pbo_cscv`), `splits` (`purged_kfold`, `walk_forward`), `bootstrap`, `registry` (`TrialRegistry`), `gates` (`evaluate_gates`, `Tier`). |
| `validation.harness` | `run_study(panel, index, StudyConfig) -> StudyReport`, `HoldoutLock`. |

### 2.2 Luồng một run

```mermaid
flowchart TD
    A[source.listing, fetch_index, fetch_ohlcv] -->|lỗi toàn nguồn| X[ScreeningError, không tạo run]
    A --> B[Cắt bar đến phiên session, history_bars = 400]
    B --> C{Từng mã}
    C -->|ngoại lệ| R1[PROCESSING_ERROR cho riêng mã đó]
    C --> D[evaluate_criteria, hard_pass]
    D --> E[validate_ohlcv, kiểm dữ liệu cũ max_stale_sessions]
    E --> F[prepare -> Prepared]
    F --> G[apply_universe: tradable_gate + loại pump-dump]
    G --> H{Đủ min_scoring_universe = 5 mã?}
    H -->|không| R2[UNIVERSE_TOO_SMALL]
    H -->|có| I[factor_panel -> cross_section_z -> build_composite]
    I --> J[assign_labels]
    I -->|ngoại lệ| R3[COMPOSITE_FAILED, giữ kết quả tiêu chí]
    D --> K[score_groups, overall_score, assess]
    J --> L[Gắn tier từ gate_report]
    K --> L
    L --> M[Xếp hạng top_n = 70: overall và distribution]
    M --> N[ScreeningRun bất biến, to_json]
```

Một mã lỗi chỉ sinh `rejection_reasons` cho mã đó (`SymbolResult.status` là `RANKED`, `SCORED` hoặc `REJECTED`). `ScreeningRun` mang `run_id`, `policy_version`, `session`, `slot`, `input_kind` (`PROVISIONAL_DAILY` cho slot AM, `COMPLETED_DAILY` cho slot PM), `data_session`, danh sách `SymbolResult`, `rankings`, `rejection_summary`, `composite_tier`. Screening chỉ giữ kết quả chấm điểm theo `run_id`; giá không nằm trong kết quả ngoài bản tóm tắt giá/khối lượng của từng mã.

### 2.3 Hai lớp

- Lớp mô tả (`criteria`, `LAYER = "descriptive"`): 21 tiêu chí chia ba nhóm MẠNH, TÍCH LŨY, PHÂN PHỐI, mô tả trạng thái giá–khối lượng. Không phải dự báo; tier luôn `DESCRIPTIVE`.
- Lớp xếp hạng (`factors` + `composite`): composite so chéo toàn sàn. Hướng dấu mặc định: âm cho ivol63, amihud63, max5, ceil_freq63; dương cho high52. Các factor còn lại được tính nhưng không nằm trong dấu mặc định của composite ([ADR 0010](../decisions/0010-screening-scoring-evidence.md)). Trọng số EW hoặc IC co về đều, trần 40% mỗi factor.

### 2.4 Tier và cổng

`validation.gates.evaluate_gates(GateInputs, GateConfig)` trả `GateReport` với `Tier`:

| Tier | Điều kiện |
|---|---|
| `VERIFIED` | Mọi gate được đánh giá và đạt. |
| `EXPERIMENTAL` | Cả ba gate bằng chứng (`nw_t`, `mean_ic_21`, `icir_monthly`) đạt, nhưng còn gate khác trượt hoặc chưa đánh giá. |
| `DESCRIPTIVE` | Các trường hợp còn lại. |

Các gate: NW t (>= 3,0 cho composite, >= 2,0 cho factor đơn), IC trung bình 21 phiên >= 0,02, ICIR tháng >= 0,3, vượt trội top quintile so với EW >= 3%/năm sau chi phí và so với chỉ số >= 0, tỷ lệ Sharpe OOS/IS >= 0,5, DSR >= 0,95, PBO <= 0,2, đơn điệu quantile (rho >= 0,7), turnover tháng <= 100%, sụt giảm tối đa <= 1,2 lần chỉ số. Ngưỡng nằm ở `GateConfig`.

Trong `run_screening`, tier của composite và nhãn lấy từ `ScreeningConfig.gate_report`; không có `gate_report` thì `DESCRIPTIVE` (hiển thị "sàng lọc mô tả, không phải dự báo"). Mã nằm ngoài universe hoặc chưa có composite luôn là `DESCRIPTIVE`.

### 2.5 Harness kiểm định và holdout lock

`run_study(panel, index, StudyConfig)` chạy trên panel `dict[symbol, Prepared]` và chuỗi VNINDEX, trả `StudyReport` chứa `GateInputs`, `GateReport` và tier. Harness chạy ngoài production; dữ liệu giá của nghiên cứu không được lưu trong hệ thống production.

- Tín hiệu hàng tuần (`rebalance = 5`), vào lệnh ở close t+1, giữ tối thiểu T+2.
- `holdout_sessions = 504` phiên cuối bị cắt khỏi mọi đầu vào. `HoldoutLock.unlock()` mở khoá; `consume()` chỉ đọc được một lần, lần hai ném `HoldoutAlreadyUsed`, đọc khi chưa mở ném `HoldoutLocked`.
- Trọng số composite (và dấu factor nếu `learn_signs`) học từ in-sample, hoặc walk-forward mở rộng (`walk_forward`, `refit_every`); dữ liệu học bị cắt tại điểm học.
- Mọi trial đăng ký trong `TrialRegistry`; `effective_n` theo cụm tương quan; DSR dùng phương sai Sharpe OOS giữa các trial; PBO qua CSCV.
- Robustness: tỷ lệ năm IC dương >= 70%, lag +1 ngày, chi phí x2, bỏ 5% ADV hai đầu, CI bootstrap của IC. Trượt robustness thì tier tối đa `EXPERIMENTAL`.
- Bằng chứng nghiên cứu nội bộ hiện có (DSR thấp) chưa đủ cho `VERIFIED`; harness chưa được chạy trên dữ liệu vnstock thật trong repo này.

## 3. Engine analysis một mã

`analyze(symbol, ohlcv, index_ohlcv, AnalysisConfig) -> AnalysisReport`. Đầu vào: `DatetimeIndex` tăng dần, cột `open, high, low, close, volume`, giá VND tuyệt đối đã điều chỉnh, khối lượng bằng cổ phiếu, khuyến nghị >= 750 phiên. Không có thành phần so chéo toàn sàn ([ADR 0011](../decisions/0011-analysis-calibrated-single-symbol.md)).

```mermaid
flowchart TD
    IN[ohlcv + index_ohlcv] --> Q[quality.audit]
    Q -->|FAIL| F0[status DATA_QUALITY_FAIL<br/>action KHONG_DU_DIEU_KIEN]
    Q --> LQ[liquidity.analyze_liquidity<br/>costs.cost_report]
    Q --> VOL[volatility.rolling_garch<br/>GJR-GARCH Student-t]
    VOL --> FC[forecast: fhs_paths, price_cone,<br/>conformal_interval, ARIMA vs random walk]
    FC --> BT[backtests: var_backtest, conformal_coverage,<br/>calibration_status]
    Q --> RG[regime.analyze_regime HMM<br/>detect_index_regime]
    Q --> ST[structure.analyze_structure]
    Q --> PR[probability: empirical_up_probability,<br/>probability_calibration]
    LQ --> RP[risk_plan.build_risk_plan]
    RG --> SC[scoring.build_scoring<br/>+ score_validation.validate_score]
    ST --> SC
    LQ --> SC
    SC --> AC[scoring.decide_action]
    BT --> REP[AnalysisReport]
    PR --> REP
    RP --> REP
    AC --> REP
```

Các bước và hàm chính:

- `quality`: `audit` (FAIL cứng và điểm trừ), `lock_flags`, `price_adjustment_flags` (`PRICE_UNIT_SUSPECT`, `SUSPECT_UNADJUSTED_CORPORATE_ACTION`).
- `liquidity`, `costs`: `analyze_liquidity` (ADV20, hạng A/B/C/D), `cost_report`, `roundtrip_bps`, `net_return`.
- `volatility`: `fit_gjr_garch`, `rolling_garch` (cửa sổ 1000, refit mỗi 21 phiên), fallback `ewma_variance`; ngày khoá trần/sàn bị loại khỏi mẫu fit.
- `regime`: `fit_hmm` (K thuộc {2,3} theo BIC), `filter_probs` (xác suất filtered), `align_to_previous` (ghép nhãn Hungarian), `forward_vol_test`, `rule_based_regime` khi thiếu lịch sử, `detect_index_regime` (CRISIS/BULL/BEAR/WEAK/NEUTRAL).
- `forecast`: `fhs_paths` (Filtered Historical Simulation), `price_cone`, `conformal_interval`, `diebold_mariano`, `arima_vs_random_walk`, `choose_drift`.
- `backtests`: `kupiec_pof`, `christoffersen_independence`, `christoffersen_cc`, `basel_traffic_light`, `var_backtest`, `conformal_coverage`, `brier`, `ece`, `reliability_slope`, `wilson_ci`, `calibration_status`.
- `probability`: xác suất tăng N phiên dạng tần suất thực nghiệm của setup tương tự (n, k, Wilson CI), mẫu chồng lấn được thưa hoá.
- `structure`: `support_resistance`, `trend_quality_series`, `efficiency_ratio_series`, `cmf_series`, `hurst_exponent`.
- `risk_plan`: `atr`, `stop_target` (làm tròn theo bước giá đúng sàn, nằm trong biên độ phiên kế tiếp), `position_size`, `exit_days`.
- `scoring`: `build_scoring` (điểm 0-100 và percentile so với lịch sử chính mã, tối đa 756 phiên), `decide_action`. `score_validation.validate_score` kiểm điểm của chính mã theo thời gian (rank IC chuỗi thời gian, NW t, walk-forward theo fold 63 phiên); `score_kind = "validated"` chỉ khi qua cổng (>= 250 quan sát, IC trung bình >= 0,02, NW t >= 2, >= 4 fold với >= 60% fold IC dương), ngược lại `"descriptive"`.

Quy tắc xuyên suốt:

- `component_errors`: mỗi thành phần chạy qua `run(...)` cô lập lỗi. Lỗi ghi `TênLỗi: thông điệp`; thành phần phụ thuộc thành phần lỗi ghi `DEPENDENCY_FAILED:<tên>`. Có lỗi thì `status = "PARTIAL"`; không lỗi thì `"OK"`. Không qua cổng chất lượng thì `status = "DATA_QUALITY_FAIL"`.
- Hiệu chỉnh: `calibration.status` là `calibrated`, `not_calibrated` hoặc `insufficient_data`; hai trạng thái sau mang nhãn `model not calibrated`; `not_run` khi không chạy được backtest.
- Tính xác định: `determinism.seed_from_symbol` và `rng_from_symbol` (blake2b theo mã); HMM chạy một luồng BLAS/OpenMP; báo cáo mang `config_fingerprint`, `engine_version`, `schema_version`; `to_json` dùng `sort_keys=True`, `allow_nan=False`.
- Nhãn trung tính: `TICH_CUC`, `THEO_DOI`, `THAN_TRONG`, `RUI_RO_CAO`, kèm lý do (mã và câu tiếng Việt); `KHONG_DU_DIEU_KIEN` khi dữ liệu không đạt cổng. Engine không phát nhãn mua/bán. Báo cáo mang `disclaimer_key`.
- Bất biến: `AnalysisReport` là dataclass frozen, các section là `MappingProxyType`.

## 4. Thư viện phái sinh

Vị trí `services/analysis/src/quantik_analysis/derivatives`, không có endpoint hay hợp đồng API; giao diện phái sinh chờ duyệt ([ADR 0008](../decisions/0008-cut-mock-screens.md), [ADR 0012](../decisions/0012-derivatives-pricing-library.md)). Lãi suất và cổ tức luôn là đầu vào; thời gian tính theo năm ACT/365.

| Module | Nội dung và API chính |
|---|---|
| `rules` | `FuturesSpec`, `WarrantSpec`, `CalendarRules`, `ArbitrageCosts`, `VN30F`, `VN100F`, `CW_SPEC`, `SettlementMethod`, `futures_price_limits`, `cw_price_limits`, `floor_to_tick`, `ceil_to_tick`. |
| `calendar` | `TradingCalendar`, `third_thursday`, `nth_weekday`, `year_fraction`; dời ngày đáo hạn khi nghỉ, đếm ngày giao dịch. |
| `curves` | `RateCurve` (lãi zero liên tục, nội suy tuyến tính, ngoại suy phẳng), `Dividend`, `DividendSchedule`. |
| `futures` | Carry `theoretical_futures`, `theoretical_futures_from_curve`; `basis`, `basis_mispricing`, `implied_carry`, `implied_dividend`, `calendar_spread_fair`, `roll_schedule`, `front_expiry`; band không arbitrage `fair_value_band` và `basis_band_check`; `initial_margin`, `overnight_fee_vnd`, `net_pnl_vnd`, `final_settlement_price`, `price_limits`. |
| `vanilla` | `bsm_price`, `black76_price`, Greeks (`bsm_greeks`, `black76_greeks`, `Greeks`), `implied_vol_bsm`, `implied_vol_black76` (ném `PriceBoundsError` khi vi phạm biên), `parity_residual`. |
| `jumps` | `merton_price`, `merton_price_forward` (Merton jump-diffusion, chuỗi Poisson cắt theo dung sai). |
| `volsurface` | `fit_svi`, `fit_surface`, `VolSurface`, `SviSlice`, `SviParams`; ràng buộc butterfly (Durrleman `durrleman_g`, `is_butterfly_free`) và calendar; `check()` báo vi phạm; `SviFitError`. |
| `warrants` | CW thanh toán theo bình quân giá đóng cửa CKCS 5 phiên: `fixing_set`, `mm_price` (moment matching), `mc_price` (Monte Carlo antithetic + control variate hình học, `geometric_asian_price`), `warrant_greeks`, `implied_vol_warrant`, `itm_probability`, `breakeven`, `richness`, `adjust_for_dividend`. Cổ tức rời rạc của CKCS theo mô hình escrowed (`dividends=[(t, VND/cổ phiếu)]`): S_t = X_t + PV(cổ tức chưa trả), X_t là GBM. `VolSource` nhận hằng số hoặc `VolSurface`. |
| `cw_screen` | `screen_cw(listings, ctx)` trả `CwRow`: premium, đòn bẩy, đòn bẩy hiệu dụng, hoà vốn, IV và percentile so với mẫu vol, ngày còn lại, xác suất ITM rủi ro trung tính. |
| `scenarios` | `pnl_matrix` (spot x vol x thời gian) cho `FuturesPosition`, `VanillaPosition`, `WarrantPosition`; `cash_delta`, `futures_hedge_ratio`. |
| `strategies.orb` | `OrbConfig`, `run_orb` (ORB15/ORB30 trên nến 5 phút), `daily_pnl`. |
| `strategies.walkforward` | `walk_forward_orb`, `OrbVariant`, `SpecialDayPolicy`, `Fold`, `WalkForwardResult`; chọn biến thể theo Sharpe train, báo cáo OOS gộp. |
| `strategies.stats` | `sharpe`, `nw_t`, `bootstrap_ci`, `deflated_sharpe`, `max_drawdown_on_margin`. |

Giới hạn đã biết (chi tiết ở `services/analysis/src/quantik_analysis/derivatives/README.md`): SVI fit bằng bình phương tối thiểu có phạt; vol từ mặt cong dùng như hằng số (sticky-strike) cho Greeks; CW dùng một vol hằng số cho moment matching và Monte Carlo; ORB không mô phỏng khớp lệnh trong nến, phiên ATC hay ngày đáo hạn/cuộn.

## 5. Tham số thị trường chưa xác minh

Mọi giá trị dưới đây là cấu hình, chưa đối chiếu văn bản gốc (HOSE, HNX, UPCOM, VSDC, UBCKNN). Nguồn trong code là tài liệu thiết kế nội bộ.

Cổ phiếu (`quantik_screening/market_rules.py`, `quantik_analysis/market_rules.py`):

| Tham số | Giá trị |
|---|---|
| Biên độ HOSE / HNX / UPCOM | 7% / 10% / 15% |
| Bước giá HOSE | < 10.000 đ: 10; 10.000 đến < 50.000 đ: 50; >= 50.000 đ: 100 |
| Bước giá HNX, UPCOM | 100 |
| Lô giao dịch | 100 cổ phiếu |
| Thanh toán | T+2 (tối thiểu 2 phiên giữ) |
| Phí môi giới | 0,15%/chiều |
| Thuế bán | 0,1% |
| Trượt giá/chiều theo ADV20 | > 50 tỷ: 0,1%; 10-50 tỷ: 0,3%; 3-10 tỷ: 0,6%; < 3 tỷ: 1,0% (mức cuối là giả định) |
| Dung sai khoá trần/sàn (screening) | 0,1% |
| Biên lỗi dữ liệu (screening) | lợi suất vượt 15% + 0,75% coi là lỗi dữ liệu |
| Hạng thanh khoản analysis | A >= 50 tỷ, B >= 10 tỷ, C >= 3 tỷ, D còn lại |

Phái sinh (`derivatives/rules.py`):

| Tham số | Giá trị |
|---|---|
| VN30F hệ số nhân | 100.000 đ/điểm |
| Bước giá | 0,1 điểm |
| Biên độ | ±7% |
| Đáo hạn | thứ Năm thứ 3; trùng ngày nghỉ thì dời về ngày giao dịch liền trước |
| Ký quỹ ban đầu | 17% (nguồn mâu thuẫn 13% và 17%) |
| Giá thanh toán cuối | `AVG_LAST_30M` (cửa sổ 30 phút), lựa chọn khác `CLOSE` |
| Phí giao dịch | 5.700 đ/hợp đồng/chiều |
| Phí VSDC | 2.550 đ/hợp đồng/đêm |
| Trượt giá | 1 tick/chiều |
| Phiên cuộn | 1 phiên giao dịch sau đáo hạn |
| VN100F | giả định giống VN30F |
| CW | bước giá 10 đ, sàn tối thiểu 10 đ, thanh toán tiền mặt kiểu châu Âu, bình quân 5 phiên CKCS liền trước đáo hạn |
| Trần/sàn CW | tham chiếu CW ± (trần/sàn CKCS − tham chiếu CKCS)/n; trần làm tròn xuống, sàn làm tròn lên |
| `ArbitrageCosts` | phí 0,15%, thuế bán 0,1%, trượt giá 0,05%, lãi vay 8%/năm, lãi gửi 4%/năm, phí vay cổ phiếu 0 |

Quyền chọn chỉ số VN30 chưa niêm yết: chỉ có vanilla generic, không có thông số hợp đồng.

## 6. Chạy kiểm thử

Test dùng dữ liệu tổng hợp seed cố định, không cần mạng.

```bash
cd services/screening && uv sync && uv run pytest -q
cd services/analysis  && uv sync && uv run pytest -q
cd services/analysis  && uv run pytest tests/derivatives -q   # riêng phái sinh
```

Benchmark screening 1.500 mã x 400 bar mặc định bị bỏ qua: `uv run pytest -q --runslow -s tests/test_perf.py`.
