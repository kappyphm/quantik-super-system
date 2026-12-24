import type { Tone } from "./types";

/* Words for the codes of the analysis payload. */

export const VALIDATED_POLICY = "absolute-deep-2";
/** Average simulated share of paths falling more than 3% across the validation sample. */
export const TYPICAL_LOSS_PROB = 0.33;

export const ACTIONS: Record<string, { text: string; tone: Tone }> = {
  BUY_NOW: { text: "Tín hiệu tích cực", tone: "positive" },
  WATCH: { text: "Theo dõi", tone: "neutral" },
  AVOID: { text: "Điểm thấp", tone: "negative" },
};

export const RANKS: Record<string, { text: string; tone: Tone }> = {
  "SWING BUY": { text: "Rất tích cực", tone: "positive" },
  "BUY & HOLD": { text: "Tích cực", tone: "positive" },
  "THEO DÕI": { text: "Trung tính", tone: "neutral" },
  "YẾU": { text: "Yếu", tone: "negative" },
  "TRÁNH": { text: "Tiêu cực", tone: "negative" },
};

export const RANK_BANDS = [
  { from: 0, label: "Tiêu cực" },
  { from: 35, label: "Yếu" },
  { from: 50, label: "Trung tính" },
  { from: 65, label: "Tích cực" },
  { from: 80, label: "Rất tích cực" },
];

export const REGIMES: Record<string, { text: string; tone: Tone }> = {
  BULL: { text: "Xu hướng tăng", tone: "positive" },
  NEUTRAL: { text: "Trung tính", tone: "neutral" },
  WEAK: { text: "Suy yếu", tone: "negative" },
  BEAR: { text: "Xu hướng giảm", tone: "negative" },
  CRISIS: { text: "Biến động mạnh", tone: "negative" },
};

export const STATES: Record<string, { text: string; tone: Tone }> = {
  BULL: { text: "Pha tăng", tone: "positive" },
  SIDEWAY: { text: "Đi ngang", tone: "neutral" },
  BEAR: { text: "Pha giảm", tone: "negative" },
};

export const REASONS: Record<string, string> = {
  SCORE_REGIME_PLAN_OK: "điểm số, thị trường chung và kế hoạch giao dịch cùng đạt điều kiện",
  SCORE_BELOW_80: "điểm chưa tới mốc 80",
  SCORE_BELOW_35: "điểm dưới 35",
  TIMING_BLOCKED_LOW_SCORE: "điểm dưới 50 và các mô hình dự báo không ủng hộ chiều tăng, hoặc bối cảnh thị trường không cho phép",
  REGIME_BEAR: "VN-Index đang trong xu hướng giảm",
  REGIME_CRISIS: "VN-Index đang biến động mạnh",
  REGIME_UNKNOWN: "chưa xác định được trạng thái VN-Index",
};

export const PLAN_REASONS: Record<string, string> = {
  NON_POSITIVE_NET_EXPECTANCY: "kỳ vọng mô phỏng sau phí không dương ở mọi cặp dừng lỗ và mục tiêu đã thử",
  SIZE_BELOW_BOARD_LOT: "khối lượng theo giới hạn rủi ro nhỏ hơn một lô 100 cổ phiếu",
  ATR_UNAVAILABLE: "chưa tính được biên độ dao động ATR",
  SIMULATION_UNAVAILABLE: "chưa có kết quả mô phỏng",
  GRID_FAILED: "không tìm được cặp dừng lỗ và mục tiêu phù hợp",
};

export const DATA_ISSUES: Record<string, string> = {
  STALE_DATA: "Dữ liệu chưa cập nhật phiên gần nhất",
  MISSING_SESSIONS: "Thiếu một số phiên giao dịch",
  SHORT_HISTORY: "Lịch sử giá ngắn",
  INSUFFICIENT_HISTORY: "Lịch sử giá ngắn",
  ZERO_VOLUME: "Có phiên không có khối lượng",
  ZERO_VOLUME_RATIO: "Có phiên không có khối lượng",
  OHLC_INCONSISTENT: "Có nến giá bất thường",
  NON_POSITIVE_PRICE: "Có nến giá bất thường",
  DUPLICATE_DATES: "Có nến giá trùng ngày",
  BAD_DATES: "Có nến giá sai ngày",
  FUTURE_DATA: "Có nến giá sai ngày",
};

export const COMPONENTS: Record<string, string> = {
  dist: "phân phối lợi suất",
  stats: "thống kê lợi suất",
  vol: "biến động thực tế",
  ac: "tự tương quan",
  arima: "mô hình ARIMA",
  garch: "mô hình GARCH",
  hmm: "trạng thái xu hướng",
  alpha: "sức mạnh so với VN-Index",
  sr: "hỗ trợ và kháng cự",
  trend: "xu hướng 20 phiên",
  flow: "dòng tiền",
  momentum_alpha: "dự báo động lượng",
  hurst: "chỉ số Hurst",
  mean_reversion: "dự báo hồi quy về trung bình",
  simulation_risk: "mô phỏng rủi ro",
  research: "chuỗi số liệu biểu đồ",
};

export const COMPONENT_REASONS: Record<string, string> = {
  INDEX_UNAVAILABLE: "thiếu dữ liệu VN-Index",
  INSUFFICIENT_HISTORY: "lịch sử giá chưa đủ dài",
  NO_COMPARISON_SESSIONS: "không đủ phiên chung với VN-Index",
  ZERO_VARIANCE: "giá không biến động",
  ZERO_VOLUME: "không có khối lượng",
};

export const FACTORS: Record<string, { label: string; measures: string }> = {
  lock_safety: { label: "Rủi ro giảm giá", measures: "Tỷ lệ kịch bản giảm hơn 3% sau 10 phiên; thấp thì điểm cao" },
  trend_quality: { label: "Chất lượng xu hướng", measures: "Độ thẳng và độ dốc của giá 20 phiên" },
  liquidity: { label: "Thanh khoản", measures: "Giá trị giao dịch bình quân 20 phiên" },
  forecast_ret: { label: "Dự báo lợi suất", measures: "Dự báo 10 phiên trước phí" },
  data_quality: { label: "Chất lượng dữ liệu", measures: "Độ đầy đủ và hợp lệ của dữ liệu giá" },
  alpha_composite: { label: "Sức mạnh tương đối", measures: "Lợi suất chênh lệch với VN-Index" },
  cmf: { label: "Dòng tiền", measures: "Chaikin Money Flow 20 phiên" },
  hmm_regime: { label: "Trạng thái xu hướng", measures: "Vị trí giá so với MA20 và MA50" },
  vol_regime: { label: "Trạng thái biến động", measures: "Biến động 10 phiên so với 60 phiên" },
  sharpe: { label: "Sharpe", measures: "Lợi suất trên biến động trong quá khứ" },
  forecast_conf: { label: "Độ tin cậy dự báo", measures: "Mức ủng hộ giữa các mô hình dự báo" },
  distribution_quality: { label: "Dạng phân phối", measures: "Độ gần với phân phối chuẩn" },
};

export const VOTERS: Record<string, string> = {
  momentum: "Động lượng",
  conditional_mean_reversion: "Hồi quy về trung bình",
};
