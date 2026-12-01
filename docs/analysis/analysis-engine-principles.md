# Nguyên lý hoạt động bộ phân tích gốc

Tài liệu này mô tả bộ máy tính toán trong prototype (backend/src/service/quant/) đủ chi tiết để cài đặt lại. Mọi hằng số nằm ở `service/quant/configuration.py` (QuantConfig), trích nguyên văn ở mục 10.

## 1. Đầu vào và cổng chất lượng dữ liệu
- Đầu vào: chuỗi OHLCV ngày của 1 mã, tối đa 252 phiên gần nhất (LOOKBACK_DAYS), tối thiểu 120 phiên (MIN_HISTORY). Giá chuẩn hoá về VND.
- DataQualityEngine.audit (engines.py:89): FAIL ngay nếu thiếu cột OHLCV, giá trị không hữu hạn, volume âm, index ngày không tăng dần, có dữ liệu tương lai. Trừ điểm: lịch sử ngắn -35, trùng ngày -2/ngày (tối đa -20), OHLC vô lý -5/dòng (tối đa -35), giá không dương -10/dòng (tối đa -40), tỷ lệ volume 0 trong 20 phiên > 20% thì -20, thiếu phiên làm việc > 15% thì -15, dữ liệu cũ hơn 5 ngày làm việc thì -35. Baseline trả error DATA_QUALITY_FAIL nếu status FAIL (baseline.py:24).
- Thanh khoản (LiquidityEngine, engines.py:168): phân hạng A/B/C/D theo giá trị giao dịch trung bình 20 phiên (ADV20). Ngưỡng tối thiểu ADV20 = 5 tỷ VND (MIN_ADV20_VALUE_VND). Trượt giá theo hạng: A 4bps, B 7bps, C 12bps, D 25bps mỗi chiều (CostEngine, engines.py:65).

## 2. Feature engine cho sàng lọc (screening_legacy.py:8)
compute_features tính trên từng mã: MA5/10/20/50; vol_avg5/10/20; vol_ratio_20 = volume / vol_avg20; high20/low20 (cực trị 20 phiên), high52 (260 phiên); pct_of_high20 = close/high20; pct_change 1/5/10/20 phiên; range_20d = (high20-low20)/low20; thân nến, râu trên/dưới, upper_shadow_ratio; đỉnh/đáy cục bộ (high lớn hơn 2 phiên kề). Relative strength: rs_vs_index_h = pct_change_h của mã trừ pct_change_h của VNINDEX, h thuộc {1,10}, ghép theo ngày, không forward-fill phiên chỉ số thiếu (quant/screening.py:52).

## 3. Ba bộ tiêu chí sàng lọc, 21 tiêu chí (screening_legacy.py:234)
Điểm mỗi nhóm = số tiêu chí đạt / 7 x 100. Mỗi tiêu chí là boolean.

Nhóm MẠNH (screen_strong, dòng 247):
- S1_RS_market: rs_vs_index_1d > 0.
- S2_vol_spike: vol_ratio_20 >= 1.5.
- S3_near_high20: pct_of_high20 >= 0.95.
- S4_vol_dry_pullback: vol_avg5 < vol_avg20.
- S5_breakout_high20: close >= high20.
- S6_hh_hl_structure: trong 20 phiên, đỉnh cục bộ sau cao hơn đỉnh trước và đáy sau cao hơn đáy trước (detect_higher_highs_higher_lows, dòng 114).
- S7_RS_10d: rs_vs_index_10d > 0.

Nhóm TÍCH LŨY (screen_accumulation, dòng 317):
- A1_tight_range: range_20d <= 0.15.
- A2_vol_declining: vol_avg5 < vol_avg20.
- A3_absorption: tồn tại phiên trong 20 phiên gần nhất có vol_ratio >= 2.0 và pct_change_1d > -0.02 (detect_absorption, dòng 207).
- A4_above_ma20: close > ma20.
- A5_near_resistance: pct_of_high20 >= 0.90.
- A6_long_accumulation: ít nhất 15 trong 20 phiên gần nhất có range_20d <= 0.15 (cần >= 40 phiên dữ liệu).
- A7_spring: tồn tại phiên trong 10 phiên gần nhất có low < low20 của phiên trước và close > open (detect_spring, dòng 131).

Nhóm PHÂN PHỐI (screen_distribution, dòng 393):
- D1_vol_no_price_up: vol_ratio_20 >= 2.0 và |pct_change_1d| <= 0.01.
- D2_long_upper_shadow: upper_shadow_ratio >= 0.5.
- D3_failed_breakout: tồn tại phiên trong 10 phiên gần nhất có high > high20 tính đến phiên trước nhưng close < high20 đó (detect_failed_breakout, dòng 156).
- D4_vol_on_down: trong 10 phiên gần nhất, volume trung bình phiên giảm > volume trung bình phiên tăng.
- D5_below_ma20: close < ma20.
- D6_drop_from_peak: (high20 - close)/high20 >= 0.05.
- D7_multi_dist_sessions: đếm phiên trong 10 phiên gần nhất có vol_ratio >= 1.5 và |pct_change_1d| <= 0.015; đạt khi đếm >= 3 (count_distribution_sessions, dòng 179).

Lớp tristate (quant/screening.py:30, POLICY_VERSION screening-tristate-1): mỗi tiêu chí có trạng thái TRUE/FALSE/UNAVAILABLE kèm mã lý do (INVALID_OR_MISSING_BARS, INSUFFICIENT_HISTORY, INPUT_UNAVAILABLE, NO_COMPARISON_SESSIONS) và số phiên tối thiểu riêng (RULES, dòng 9: S1 cần 2, S6 cần 21, A3 cần 39, A6 cần 40, A7 cần 30, D3/D7 cần 29...). ranking_eligible chỉ khi hard_pass (volume trung bình 20 phiên >= 100.000 cổ phiếu) và không tiêu chí nào UNAVAILABLE. overall_score = max(điểm MẠNH, điểm TÍCH LŨY).

## 4. Tín hiệu tổng hợp (AnalysisEngine.generate_assessment, screening_legacy.py:480)
- STRONG khi điểm MẠNH >= 57 và PHÂN PHỐI < 43; ACCUMULATION khi TÍCH LŨY >= 57 và PHÂN PHỐI < 43; DISTRIBUTION khi PHÂN PHỐI >= 57; LEAN_STRONG khi MẠNH >= 43; LEAN_ACCUM khi TÍCH LŨY >= 43; còn lại NEUTRAL. (57 = 4/7 tiêu chí, 43 = 3/7.)
- Luận điểm dòng tiền theo vol_ratio và pct_change_1d (ngưỡng 2.0x, ±1%); xu hướng theo vị trí giá so MA20/MA50 và cấu trúc HH-HL; sức mạnh theo rs_10d (ngưỡng ±0.03) và pct_of_high20 (0.90/0.95).

## 5. Baseline phân tích sâu 1 mã (baseline.py:13)
compute_baseline chạy song song 13 thành phần, lỗi từng thành phần ghi vào component_errors, không làm hỏng toàn bộ:
- dist: DistributionAnalyzer.full_test (engines.py:471) — 5 kiểm định chuẩn hoá lợi suất, verdict is_gaussian, reject_count.
- stats: StatEngine.returns (engines.py:528) — lợi suất, Sharpe (lãi suất phi rủi ro 4.5%/năm), thống kê mô tả.
- vol: StatEngine.vol_regime — biến động cửa sổ 10/20/60 phiên, vol_ratio.
- ac: StatEngine.autocorr — tự tương quan tối đa 10 độ trễ.
- arima: ARIMAEngine.fit (engines.py:600) — bậc tối đa 4, kiểm định dừng, hệ số kèm p-value.
- garch: GARCHEngine.fit (engines.py:633) — GARCH(1,1), tham số kèm p-value.
- hmm: HMMEngine (mục 6).
- alpha: AlphaEngine.extract (engines.py:779) — alpha tổng hợp so với chỉ số.
- sr: StructureEngine.sr_levels (engines.py:837) — hỗ trợ/kháng cự bằng cực trị bậc 3 (SR_EXTREMA_ORDER), lookback 120.
- trend: StructureEngine.trend — hiệu quả xu hướng (ER) và độ dốc.
- flow: StructureEngine.flow — CMF (Chaikin Money Flow) 20 phiên.
- momentum_alpha: MomentumAlphaEngine (engines.py:904) — điểm momentum [-1,1], hướng, proj_pct theo horizon 10 phiên.
- hurst: HurstRegimeEngine (engines.py:948) — số mũ Hurst; > 0.55 PERSISTENT, < 0.45 MEAN_REVERTING.
Sau đó simulation_risk = FcastEngine.ensemble (engines.py:1230): mô phỏng Monte Carlo 1000 đường, horizon 10 phiên, độ tin cậy 95%, seed xác định theo mã; cho prob_up, phân phối lợi suất, lock_risk (prob_loss_gt_3pct). Kelly và meta-label bị tắt theo chính sách sản phẩm (baseline.py:60).

## 6. HMM chế độ thị trường của mã (engines.py:679)
- Đặc trưng 4 chiều chuẩn hoá z-score: lợi suất ngày, biến động trượt 10 phiên, tỷ lệ volume 5/20, momentum ngắn 5 phiên. Cần >= 100 mẫu.
- GaussianHMM 3 trạng thái, covariance full, 100 vòng lặp, 10 lần khởi tạo với seed suy từ mã (blake2b), chọn mô hình BIC thấp nhất.
- Đặt tên trạng thái theo trung bình lợi suất: thấp nhất BEAR, giữa SIDEWAY, cao nhất BULL. Đầu ra: trạng thái hiện tại, xác suất từng trạng thái, ma trận chuyển đổi, 20 nhãn gần nhất, cảnh báo khi xác suất lớn nhất < 0.6.
- Fallback khi thiếu hmmlearn/dữ liệu: so giá với MA20/MA50 và lợi suất 20 phiên (ngưỡng ±2%).

## 7. Chế độ VNINDEX (AdaptiveScorer._detect_vni_regime, engines.py:1779)
- CRISIS: (ret_1d < -2% và ret_5d < -5%) hoặc ret_5d < -7.5% hoặc ret_1d < -3%.
- BULL: close > MA20 > MA50 và ret_20d > 2%. BEAR: close < MA20 < MA50 và ret_20d < -2%. WEAK: close < MA20 và ret_5d < -1%. Còn lại NEUTRAL; thiếu dữ liệu UNKNOWN.

## 8. Hợp nhất hướng (AgreementEngine.combine, engines.py:1130)
Chỉ 3 mô hình hướng được bỏ phiếu: momentum (trọng số gốc 0.40), LightGBM cross-sectional (0.45), conditional residual reversion (0.15). Mô hình rủi ro/phân phối không bỏ phiếu hướng.
- Điều chỉnh trọng số: Hurst PERSISTENT thì momentum x1.25, MR = 0; MEAN_REVERTING thì momentum x0.75, MR x1.50. HMM: momentum x(0.75 + 0.50 x P(BULL+BEAR)), MR x(0.50 + P(SIDEWAY)).
- direction chỉ khác 0 khi hướng phiếu và hướng lợi suất dự báo (ngưỡng trung hoà ±0.50%) khớp nhau.
- signal_strong khi direction > 0, forecast_ret > 2%, số mô hình active >= 2, coverage >= 60%, agreement >= 65%, support >= 25%.
- Chặn theo regime: CRISIS cắt forecast về [-6%, +2%], BEAR cắt [-20%, +4%].
- timing: BLOCKED khi direction <= 0 hoặc regime UNKNOWN/CRISIS; WATCH khi regime BEAR/WEAK hoặc chưa signal_strong hoặc lock_risk prob_loss_gt_3pct >= 20; còn lại READY.
- LightGBM (engines.py:1068): huấn luyện cross-sectional, cần >= 400 dòng huấn luyện và >= 5 mã; thiếu mô hình thì available=false và action bị hạ BUY_NOW xuống WATCH (assembly.py:50).

## 9. Chi phí, dừng lỗ, khối lượng, điểm cuối
- CostEngine (engines.py:65): roundtrip_bps = 2x15 (hoa hồng) + 10 (thuế bán) + 2x trượt giá theo hạng; net_forecast = gross - cost. Ngưỡng lợi nhuận ròng tối thiểu 1.0%.
- RiskEng.stops (engines.py:1503): ATR 14 phiên, lưới tìm hệ số dừng lỗ/chốt lời theo kỳ vọng, làm tròn theo bước giá sàn (HOSE: <10.000đ bước 10, <50.000đ bước 50, còn lại 100; HNX/UPCOM bước 100), biên độ ngày HOSE ±7%, HNX ±10%, UPCOM ±15% (VNMarketRules, engines.py:12). Thanh toán T+2, nắm giữ tối thiểu 2 phiên, lô 100.
- RiskEng.sizing (engines.py:1694): rủi ro mỗi lệnh tối đa 2% tài khoản (mặc định 500 triệu VND), vị thế tối đa 15% tài khoản, tham gia tối đa 5% ADV20.
- Điểm cuối score_member (scoring.py:23, policy snapshot-robust-blend-1): 12 yếu tố với trọng số (sharpe .08, forecast_ret .12, forecast_conf .05, cmf .08, trend_quality .10, alpha_composite .10, hmm_regime .07, lock_safety .07, vol_regime .05, distribution_quality .04, liquidity .12, data_quality .12 — engines.py:1732). Điểm = 50% điểm tuyệt đối (cộng dồn có cắt biên từng yếu tố, nhân hệ số regime BULL 1.08/NEUTRAL 1.0/WEAK .92/BEAR .85/CRISIS .70) + 50% điểm cross-sectional (z robust theo median/IQR của phân phối tham chiếu toàn sàn, cắt [-1,1], quy về thang 50 ± 40). Xếp hạng: >=80 SWING BUY, >=65 BUY & HOLD, >=50 THEO DÕI, >=35 YẾU, còn lại TRÁNH.
- ActionEngine.decide (engines.py:207): quyết định hành động cuối cùng từ điểm, timing, kế hoạch giao dịch hợp lệ.
- Radar hiển thị (radar.py): 7 điểm module 0-100 do BE cấp (distribution, arima, garch, context, directional_alpha, simulation_risk, trade_plan) theo công thức ghi ngay trong code; 7 điểm còn lại FE tự suy. Radar không tham gia cổng quyết định.

## 10. Hằng số cấu hình gốc (configuration.py)
LOOKBACK_DAYS 252; MIN_HISTORY 120; RISK_FREE_RATE 0.045; VOL_WINDOW 10/20/60; GARCH(1,1); ARIMA_MAX_ORDER 4; HMM 3 trạng thái, 100 iter, 10 inits; ATR 14; MAX_POSITION_RISK 0.02; ACCOUNT_SIZE 500.000.000; FORECAST_HORIZON 10; MONTE_CARLO_SIMS 1000; CONFIDENCE 0.95; SWING 7-20 phiên, mặc định 10; SETTLEMENT T+2; BOARD_LOT 100; MAX_STALE 5 ngày làm việc; MIN_ADV20 5 tỷ VND; COMMISSION 15bps/chiều; SELL_TAX 10bps; BASE_SLIPPAGE 8bps/chiều; MIN_NET_FORECAST 1.0%; FORECAST_DRIFT_SHRINK 0.25; trọng số alpha 0.40/0.45/0.15; HURST ngưỡng 0.55/0.45; LIGHTGBM_MIN_TRAIN_ROWS 400, MIN_SYMBOLS 5.

## 11. Thứ tự pipeline phân tích 1 mã
1. Kiểm tra chất lượng dữ liệu (cổng FAIL dừng).
2. Tính baseline 13 thành phần + mô phỏng rủi ro.
3. Bối cảnh ngành/tương quan chéo + conditional MR + LightGBM.
4. Agreement hợp nhất hướng -> forecast.
5. Chi phí -> lợi nhuận ròng.
6. Dừng lỗ/chốt lời -> khối lượng.
7. Điểm cuối (cần phân phối tham chiếu) -> hành động.
Ở hệ mới on-demand, bước 7 dùng phân phối tham chiếu tính trong lần chạy đó hoặc bỏ thành phần cross-sectional; điểm này chưa xác định từ code cũ vì code cũ luôn có snapshot toàn sàn.

## Chưa xác định từ code
- Công thức chi tiết bên trong AlphaEngine.extract, MomentumAlphaEngine.analyze, ConditionalResidualReversionEngine.analyze, CrossSectionalLightGBMEngine._feature_frame: chưa đọc sâu từng dòng trong lần rà soát này.
- Ngưỡng phân hạng thanh khoản A/B/C/D chính xác trong LiquidityEngine.analyze: chưa trích.
