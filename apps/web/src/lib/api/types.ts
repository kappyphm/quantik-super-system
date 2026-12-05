// Kiểu dữ liệu của API /api/v1. Phần engine (screening, analysis, derivatives) khớp JSON do engine
// sinh ra (sample-data/*.json); phần board/job/order/usage là lớp bọc của gateway.
// Thời điểm là chuỗi ISO 8601 (UTC); số tiền là VND nguyên; tỷ lệ là phân số (0,05 = 5%).

// ---------------------------------------------------------------- chung
export type Page<T> = { items: T[]; next_cursor: string | null };

export type ApiErrorBody = {
  error: { code: string; message: string; details?: Record<string, unknown> };
};

export type QuotaInfo = {
  /** null: không giới hạn. */
  limit: number | null;
  used: number;
  remaining: number | null;
  reset_at: string | null;
};

// ---------------------------------------------------------------- screening
export type Slot = "AM" | "PM";
export type SlotFilter = "ALL" | Slot;
export type Exchange = "HOSE" | "HNX" | "UPCOM";
export type Tier = "VERIFIED" | "EXPERIMENTAL" | "DESCRIPTIVE";
export type CriterionState = "TRUE" | "FALSE" | "UNAVAILABLE";
export type CriterionGroup = "strong" | "accumulation" | "distribution";
export type Assessment =
  | "STRONG"
  | "ACCUMULATION"
  | "DISTRIBUTION"
  | "LEAN_STRONG"
  | "LEAN_ACCUM"
  | "NEUTRAL";
export type SymbolStatus = "RANKED" | "SCORED" | "REJECTED";
export type SymbolLabel = "KHOE" | "HIDDEN_GEM";
export type InputKind = "PROVISIONAL_DAILY" | "COMPLETED_DAILY";

export type CriterionResult = {
  state: CriterionState;
  reason: string | null;
  min_sessions: number;
  group: CriterionGroup;
};

export type GroupScore = {
  group: CriterionGroup;
  true_count: number;
  false_count: number;
  unavailable_count: number;
  coverage_ratio: number;
  score: number | null;
  ranking_eligible: boolean;
};

export type LabelDetail = {
  khoe?: boolean;
  gem?: boolean;
  strength_score?: number;
  failed_khoe?: string[];
  failed_gem?: string[];
  unavailable?: string[];
  [key: string]: unknown;
};

export type PriceSummary = {
  bar_date: string;
  close: number;
  pct_change_1d: number | null;
  ceiling_locked: boolean;
  floor_locked: boolean;
};

export type VolumeContext = { avg_volume_20: number; adv20_value_vnd: number };

export type FactorName =
  | "ivol63"
  | "amihud63"
  | "max5"
  | "high52"
  | "ceil_freq63"
  | "trend_q"
  | "mom_12_1"
  | "mom_6_1"
  | "rev5"
  | "cmf20"
  | "beta252"
  | "turn_chg"
  | "resid_mom";

/** Kết quả của một mã trong một run (SymbolResult của engine). */
export type SymbolResult = {
  symbol: string;
  exchange: Exchange;
  sector: string | null;
  status: SymbolStatus;
  criteria: Record<string, CriterionResult>;
  groups: Partial<Record<CriterionGroup, GroupScore>>;
  assessment: Assessment | null;
  overall_score: number | null;
  hard_pass: boolean;
  ranking_eligible: boolean;
  factor_z: Partial<Record<FactorName, number | null>>;
  composite: number | null;
  label: SymbolLabel | null;
  label_detail: LabelDetail;
  tier: Tier;
  rejection_reasons: string[];
  price_summary: PriceSummary | Record<string, never>;
  volume_context: VolumeContext | Record<string, never>;
  criteria_layer: "descriptive";
};

/** ScreeningRun của engine (to_json). */
export type ScreeningRun = {
  run_id: string;
  policy_version: string;
  session: string;
  slot: Slot;
  input_kind: InputKind;
  status: string;
  generated_at: string;
  data_session: string | null;
  n_listed: number;
  results: SymbolResult[];
  rankings: { overall: string[]; distribution: string[] };
  rejection_summary: Record<string, number>;
  composite_factors: Partial<Record<FactorName, number>>;
  composite_tier: Tier;
  layers: Record<string, string>;
};

/** Header run đã công bố: GET /screenings/latest. */
export type ScreeningRunHeader = Omit<ScreeningRun, "results" | "rankings"> & {
  n_ranked_overall: number;
  n_ranked_distribution: number;
};

export type ScreeningGroup = "OVERALL" | "DISTRIBUTION";

export type BoardRow = {
  rank: number;
  symbol: string;
  exchange: Exchange;
  sector: string | null;
  status: SymbolStatus;
  assessment: Assessment | null;
  overall_score: number | null;
  composite: number | null;
  label: SymbolLabel | null;
  tier: Tier;
  group_scores: Partial<Record<CriterionGroup, number | null>>;
  price_summary: PriceSummary | Record<string, never>;
  volume_context: VolumeContext | Record<string, never>;
  rejection_reasons: string[];
};

export type ExcludedSymbol = {
  symbol: string;
  exchange: Exchange;
  sector: string | null;
  status: SymbolStatus;
  rejection_reasons: string[];
};

/** GET /screenings/{run_id}/board: một lần gọi cho màn /screener. */
export type ScreeningBoard = {
  run: ScreeningRunHeader;
  quota: QuotaInfo;
  groups: Record<ScreeningGroup, BoardRow[]>;
  excluded: ExcludedSymbol[];
};

/** GET /screenings/{run_id}/results?group= (fallback). */
export type ScreeningPage = Page<BoardRow> & { run: ScreeningRunHeader; group: ScreeningGroup };

/** GET /screenings/{run_id}/symbols/{symbol}. */
export type ScreeningDetail = {
  run: ScreeningRunHeader;
  result: SymbolResult;
  ranks: { overall: number | null; distribution: number | null };
};

// ---------------------------------------------------------------- analysis
export type ActionLabel = "TICH_CUC" | "THEO_DOI" | "THAN_TRONG" | "RUI_RO_CAO" | "KHONG_DU_DIEU_KIEN";
export type CalibrationStatus = "calibrated" | "not_calibrated" | "insufficient_data" | "not_run";
export type ReportStatus = "OK" | "PARTIAL" | "DATA_QUALITY_FAIL";
export type ScoreKind = "validated" | "descriptive";

export type Reason = { code: string; text: string };

export type DataQuality = {
  status: "PASS" | "WARN" | "FAIL" | string;
  score: number;
  n_rows: number;
  flags: string[];
  issues: string[];
  fail_reasons: string[];
  last_day_lock: number;
  n_lock_ceiling: number;
  n_lock_floor: number;
  details: Record<string, number>;
};

export type Liquidity = {
  adv20_vnd: number;
  avg_volume20: number;
  tier: "A" | "B" | "C" | "D" | string;
  tradable: boolean;
  traded_days_20: number;
  reasons: string[];
};

export type CostReport = {
  breakeven_gross_return: number;
  commission_bps_per_side: number;
  roundtrip_bps: number;
  sell_tax_bps: number;
  slippage_bps_per_side: number;
  tier: string;
  verified: boolean;
};

export type VolatilityModel = {
  kind: string;
  alpha: number;
  beta: number;
  gamma: number;
  mu: number;
  nu: number;
  omega: number;
  persistence: number;
  fallback_reason: string | null;
};

export type VolatilitySection = {
  model: VolatilityModel;
  next_day_sigma: number;
  next_day_sigma_annualized: number;
  sigma_percentile_vs_oos_history: number;
  n_oos: number;
  n_refits: number;
  n_fallback_ewma: number;
  n_lock_days_excluded_from_fit: number;
  std_resid_excess_kurtosis: number;
  std_resid_skew: number;
  warning: string;
  fallback_events: unknown[];
};

export type RegimeSection = {
  status: string;
  current_state: string;
  k: number;
  low_confidence: boolean;
  fallback: boolean;
  n_obs: number;
  probability_kind: string;
  filtered_probabilities: Record<string, number>;
  recent_labels: string[];
  state_stats: {
    label: string;
    expected_duration_days: number;
    mean_ln_rv: number;
    mean_return: number;
    occupancy: number;
    return_std: number;
  }[];
  transition_matrix: number[][];
  [key: string]: unknown;
};

export type MarketRegime = {
  label: string;
  ma20: number;
  ma50: number;
  ret_1d: number;
  ret_5d: number;
  ret_20d: number;
};

export type ConePoint = { p5: number; p50: number; p95: number };

export type ForecastSection = {
  last_close: number;
  drift_kind: string;
  price_limit_pct: number;
  cone: { method: string; horizons: Record<string, ConePoint>; path: { p5: number[]; p50: number[]; p95: number[] } };
  conformal: {
    horizon: number;
    alpha: number;
    lower: number;
    upper: number;
    q: number;
    n_cal: number;
    status: string;
    coverage_check: {
      horizon: number;
      coverage: number;
      nominal: number;
      ci: [number, number];
      n_test: number;
      within_tolerance: boolean;
      q: number;
    };
  }[];
  arima_test: {
    order: [number, number, number];
    dm_stat: number;
    p_value: number;
    n_eval: number;
    beats_random_walk: boolean;
  } | null;
};

export type VarBacktest = {
  level: number;
  n: number;
  exceedances: number;
  expected: number;
  rate: number;
  basel_zone: string;
  status: string;
  kupiec_lr: number;
  kupiec_p: number;
  independence_lr: number;
  independence_p: number;
  cc_lr: number;
  cc_p: number;
};

export type BacktestsSection = {
  var: VarBacktest[];
  conformal_coverage: ForecastSection["conformal"][number]["coverage_check"][];
};

export type ProbabilityEstimate = { n: number; n_raw: number; k: number; p: number; ci95: [number, number]; status?: string };

export type ProbabilitySection = {
  by_horizon: {
    horizon: number;
    kind: string;
    note: string;
    current_setup_known: boolean;
    similar: ProbabilityEstimate;
    unconditional: ProbabilityEstimate;
  }[];
  calibration: {
    status: string;
    passes_gate: boolean;
    n: number;
    brier: number;
    brier_skill: number;
    ece: number;
    reliability_slope: number;
    slope_in_range: boolean;
    reliability: { freq: number; mean_pred: number; n: number }[];
  };
};

export type StructureSection = {
  cmf20: number;
  efficiency_ratio: number;
  hurst: number;
  hurst_regime: string;
  trend_quality: number;
  support_resistance: {
    lookback: number;
    levels: { price: number; touches: number }[];
    support: { price: number; touches: number } | null;
    resistance: { price: number; touches: number } | null;
  };
};

export type RiskPlan = {
  account_size_vnd: number;
  atr: number;
  atr_pct: number;
  board_lot: number;
  entry: number;
  stop: number;
  target: number;
  ceiling_price: number;
  floor_price: number;
  reward_risk: number;
  exit_days: number;
  exit_days_without_adv_cap: number;
  settlement: string;
  flags: string[];
  sizing: {
    shares: number;
    value_vnd: number;
    risk_amount_vnd: number;
    risk_per_share: number;
    binding_cap: string;
    shares_by_cap: { adv: number; position: number; risk: number };
    shares_without_adv_cap: number;
  };
};

export type MetricPercentile = { value: number; percentile: number; band: string; n: number; window_days: number };

export type ScoringSection = {
  score: number;
  raw_score: number;
  regime: string;
  regime_multiplier: number;
  score_kind: ScoreKind;
  score_note: string;
  factors: Record<string, number>;
  factors_unit: Record<string, number>;
  weights: Record<string, number>;
  percentile_vs_own_history: number;
  percentile_basis: string;
  percentile_window_days: number;
  metric_percentiles: Record<string, MetricPercentile>;
  validation_basis: string;
  validation: {
    passed: boolean;
    n: number;
    n_folds: number;
    mean_ic: number;
    nw_t: number;
    positive_fold_share: number;
    fold_ics: number[];
    horizon: number;
    reasons: string[];
    [key: string]: unknown;
  };
};

export type ActionSection = { label: ActionLabel; reasons: Reason[] };

export type CalibrationSection = { status: CalibrationStatus; label: string; reasons: string[] };

/** AnalysisReport của engine (to_json). Phần thiếu dữ liệu có thể là object rỗng. */
export type AnalysisReport = {
  schema_version: number;
  engine_version: string;
  symbol: string;
  as_of: string | null;
  config_fingerprint: string;
  status: ReportStatus;
  component_errors: Record<string, string>;
  disclaimer_key: string;
  data_quality: DataQuality;
  liquidity: Partial<Liquidity>;
  costs: Partial<CostReport>;
  volatility: Partial<VolatilitySection>;
  regime: Partial<RegimeSection>;
  market_regime: Partial<MarketRegime>;
  forecast: Partial<ForecastSection>;
  backtests: Partial<BacktestsSection>;
  probability: Partial<ProbabilitySection>;
  structure: Partial<StructureSection>;
  risk_plan: Partial<RiskPlan>;
  scoring: Partial<ScoringSection>;
  action: ActionSection;
  calibration: CalibrationSection;
};

export type AnalysisOptionItem = { symbol: string; exchange: Exchange; eligible: boolean; session: string };
export type AnalysisOptions = { target_session: string; items: AnalysisOptionItem[] };

export type AnalysisRequest = {
  symbol: string;
  target_session?: string;
  sizing?: { account_size_vnd?: number; risk_per_trade?: number };
};

export type JobStatus = "QUEUED" | "RUNNING" | "DONE" | "FAILED";

export type AnalysisJob = {
  job_id: string;
  symbol: string;
  target_session: string | null;
  status: JobStatus;
  progress: number;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  report_id: string | null;
  error: { code: string; message: string } | null;
  /** Có khi status = DONE ở GET /analyses/{job_id}. */
  report?: AnalysisReport;
};

// ---------------------------------------------------------------- gói, đơn, tài khoản
export type Plan = {
  plan_id: string;
  name: string;
  price_vnd: number;
  /** Giá niêm yết gạch ngang; null khi không có. */
  list_price_vnd: number | null;
  duration_days: number;
  analysis_quota: number;
  daily_request_limit: number;
  active_limit: number;
  screening_quota: number | null;
  currency: "VND";
  available: boolean;
  purchasable: boolean;
  features: Record<string, boolean>;
};

export type OrderStatus = "PENDING" | "PAID" | "CANCELLED" | "EXPIRED" | "MISMATCH";

export const TERMINAL_ORDER_STATUSES: readonly OrderStatus[] = ["PAID", "CANCELLED", "EXPIRED", "MISMATCH"];

export type Order = {
  order_id: string;
  plan_id: string;
  status: OrderStatus;
  amount: number;
  currency: "VND";
  order_code: number;
  checkout_url: string;
  qr_code: string;
  created_at: string;
  expires_at: string;
  paid_at: string | null;
  cancelled_at: string | null;
  failure_reason: string | null;
  /** Giờ server, dùng cho đồng hồ đếm ngược. */
  server_now: string;
};

export type CreateOrderRequest = { plan_id: string };

export type Me = {
  id: string;
  role: "user" | "admin";
  display_name: string | null;
  email: string | null;
  profile_required: boolean;
};

export type Usage = {
  active: boolean;
  plan: Plan;
  subscription_valid_until: string | null;
  daily_limit: number;
  created_today: number;
  remaining: number;
  daily_reset_at: string;
  active_limit: number;
  active_jobs: number;
  screening: QuotaInfo;
};

// ---------------------------------------------------------------- derivatives
export type BandFlag = "above" | "below" | "inside";

export type FuturesContract = {
  symbol: string;
  expiry: string;
  calendar_days: number;
  trading_days: number;
  t_years: number;
  price: number;
  reference_price: number;
  ceiling: number;
  floor: number;
  spot: number;
  basis: number;
  theoretical_basis: number;
  fair_value: number;
  mispricing: number;
  implied_carry: number;
  band: { lower: number; upper: number; width: number; carry_fair: number };
  band_flag: BandFlag;
  band_excess_points: number;
  initial_margin_vnd: number;
  overnight_fee_vnd: number;
  round_trip_cost_points: number;
};

export type FuturesBoard = {
  asof: string;
  contracts: FuturesContract[];
  calendar_spread: { near: string; far: string; market: number; fair: number; mispricing: number };
  spec: Record<string, string | number>;
  assumptions: {
    spot: number;
    spot_label: string;
    carry_rate: number;
    borrow_rate: number;
    deposit_rate: number;
    dividends_points: { ex_date: string; t_years: number; points: number }[];
    arbitrage_costs: Record<string, number>;
    notes: string[];
  };
};

export type CwRow = {
  symbol: string;
  underlying: string;
  status: "ok" | "expired" | "invalid_price" | "no_iv" | "missing_fixings";
  issuer: string;
  settlement: string;
  strike: number;
  ratio: number;
  expiry: string;
  spot: number;
  market_price: number;
  calendar_days: number;
  trading_days: number;
  premium: number | null;
  leverage: number | null;
  effective_leverage: number | null;
  delta: number | null;
  breakeven_price: number | null;
  breakeven_pct: number | null;
  implied_vol: number | null;
  reference_vol: number | null;
  vol_spread: number | null;
  iv_percentile: number | null;
  valuation: "rich" | "cheap" | "fair" | null;
  prob_itm: number | null;
};

export type CwScreen = {
  asof: string;
  rows: CwRow[];
  assumptions: { rate: number; div_yield: number; reference_vol_note: string; model: string };
};

export type SviSlice = {
  t: number;
  expiry: string;
  params: { a: number; b: number; rho: number; m: number; sigma: number };
  rmse_vol: number;
  n_points: number;
  butterfly_free: boolean;
  curve: { k: number; iv: number }[];
};

export type VolSmile = {
  underlying: string;
  spot: number;
  model: "SVI";
  slices: SviSlice[];
  market_points: { expiry: string; t: number; strike: number; k: number; iv: number }[];
  skipped_maturities: number[];
  arbitrage_free: boolean;
  butterfly_min_g: Record<string, number>;
  calendar_violations: number;
  assumptions: { rate: number; div_yield: number; notes: string[] };
};
