// Nhãn tiếng Việt cho mã trạng thái do engine trả về. Chỉ là bản dịch hiển thị.
export const tierLabels: Record<string, { name: string; note: string }> = {
  VERIFIED: { name: "Đã kiểm định", note: "Mọi cổng kiểm định ngoài mẫu đều đạt." },
  EXPERIMENTAL: { name: "Thử nghiệm", note: "Bằng chứng ngoài mẫu đạt ngưỡng chính nhưng còn cổng khác chưa đạt hoặc chưa đánh giá." },
  DESCRIPTIVE: { name: "Mô tả", note: "Sàng lọc mô tả trạng thái giá và khối lượng, không phải dự báo." },
};
export const assessmentLabels: Record<string, string> = { STRONG: "Mạnh", ACCUMULATION: "Tích lũy", DISTRIBUTION: "Phân phối", NEUTRAL: "Trung tính" };
export const statusLabels: Record<string, string> = { RANKED: "Đã xếp hạng", SCORED: "Đã chấm điểm", REJECTED: "Bị loại" };
export const stateLabels: Record<string, string> = { TRUE: "Đạt", FALSE: "Không đạt", UNAVAILABLE: "Thiếu dữ liệu" };
export const groupLabels: Record<string, string> = { strong: "MẠNH", accumulation: "TÍCH LŨY", distribution: "PHÂN PHỐI" };
export const labelNames: Record<string, string> = { KHOE: "Khỏe", HIDDEN_GEM: "Hidden gem", GEM: "Hidden gem" };
export const factorNames: Record<string, string> = {
  ivol63: "Biến động riêng 63 phiên", amihud63: "Amihud 63 phiên", max5: "Lợi suất ngày cao nhất 5 phiên", high52: "Độ gần đỉnh 52 tuần",
  ceil_freq63: "Tần suất khóa trần 63 phiên", trend_q: "Chất lượng xu hướng", mom_12_1: "Động lượng 12-1", mom_6_1: "Động lượng 6-1",
  rev5: "Đảo chiều 5 phiên", cmf20: "Dòng tiền CMF 20", beta252: "Beta 252 phiên", turn_chg: "Biến động vòng quay", resid_mom: "Động lượng phần dư",
};
export const slotLabels: Record<string, string> = { AM: "Ca sáng (AM)", PM: "Ca chiều (PM)" };
export const slotInput: Record<string, string> = { PROVISIONAL_DAILY: "Dữ liệu tạm tính trong phiên; khối lượng chưa phải cả ngày.", COMPLETED_DAILY: "Dữ liệu phiên đã hoàn tất." };
export const rejectionLabels: Record<string, string> = {
  INSUFFICIENT_HISTORY: "Chưa đủ lịch sử giá", LOW_LIQUIDITY: "Thanh khoản thấp", SCREENING_LOW_LIQUIDITY: "Thanh khoản dưới ngưỡng quét",
  PUMP_DUMP_TOP_DECILE: "Nhóm điểm bơm–xả cao nhất", PROCESSING_ERROR: "Lỗi xử lý riêng mã này", UNIVERSE_TOO_SMALL: "Nhóm so sánh quá nhỏ",
  COMPOSITE_FAILED: "Không tính được điểm tổng hợp", STALE_DATA: "Dữ liệu giá đã cũ", DATA_QUALITY_FAIL: "Dữ liệu không đạt kiểm tra",
  TRADABLE_GATE: "Không qua cổng giao dịch được", CEILING_LOCK_STREAK: "Chuỗi khóa trần", FLOOR_LOCK_STREAK: "Chuỗi khóa sàn",
};
export const labelDetailReasons: Record<string, string> = {
  STRENGTH_SCORE: "Điểm sức mạnh chưa đạt", TREND_MA: "Chưa nằm trên đường trung bình", H52: "Chưa gần đỉnh 52 tuần", R2_120: "Xu hướng 120 phiên chưa mượt",
  GEM_TREND_QUALITY: "Chất lượng xu hướng chưa đạt", GEM_MID_SMALL_TIER: "Không thuộc nhóm vốn hóa vừa và nhỏ", GEM_LOW_ATTENTION: "Chưa ở vùng ít được chú ý", GEM_IMPROVING: "Chưa có dấu hiệu cải thiện",
  QUALITY_SCREEN_NOT_AVAILABLE: "Chưa có dữ liệu sàng lọc chất lượng doanh nghiệp",
};
export const actionNames: Record<string, string> = { TICH_CUC: "Tích cực", THEO_DOI: "Theo dõi", THAN_TRONG: "Thận trọng", RUI_RO_CAO: "Rủi ro cao", KHONG_DU_DIEU_KIEN: "Không đủ điều kiện" };
export const actionTone: Record<string, "positive" | "neutral" | "negative" | "muted"> = { TICH_CUC: "positive", THEO_DOI: "neutral", THAN_TRONG: "neutral", RUI_RO_CAO: "negative", KHONG_DU_DIEU_KIEN: "muted" };
export const reportStatus: Record<string, string> = { OK: "Đầy đủ", PARTIAL: "Một phần", DATA_QUALITY_FAIL: "Dữ liệu không đạt" };
export const regimeNames: Record<string, string> = { BULL: "Tăng", BEAR: "Giảm", SIDEWAYS: "Đi ngang", CRISIS: "Khủng hoảng", WEAK: "Yếu", NEUTRAL: "Trung tính" };
export const calibrationStatus: Record<string, string> = { calibrated: "Đã hiệu chỉnh", not_calibrated: "Chưa hiệu chỉnh", insufficient_data: "Chưa hiệu chỉnh (thiếu dữ liệu)", not_run: "Chưa hiệu chỉnh (chưa chạy được kiểm định)" };
export const calibrationReasons: Record<string, string> = {
  VAR_95_FAILED: "VaR 95% không qua kiểm định Kupiec/Christoffersen", VAR_99_FAILED: "VaR 99% không qua kiểm định Kupiec/Christoffersen",
  CONFORMAL_H5_COVERAGE_OFF: "Độ phủ conformal 5 phiên lệch khỏi mức danh nghĩa", CONFORMAL_H10_COVERAGE_OFF: "Độ phủ conformal 10 phiên lệch khỏi mức danh nghĩa",
  CONFORMAL_H21_COVERAGE_OFF: "Độ phủ conformal 21 phiên lệch khỏi mức danh nghĩa", BACKTEST_UNAVAILABLE: "Chưa chạy được kiểm định hậu nghiệm", INSUFFICIENT_DATA: "Chưa đủ dữ liệu để kiểm định",
  PROBABILITY_NOT_CALIBRATED: "Xác suất chưa qua kiểm định hiệu chỉnh",
};
export const dqIssues: Record<string, string> = { SHORT_HISTORY: "Lịch sử ngắn so với khuyến nghị 750 phiên", PRICE_UNIT_SUSPECT: "Nghi sai đơn vị giá", SUSPECT_UNADJUSTED_CORPORATE_ACTION: "Nghi giá chưa điều chỉnh theo sự kiện doanh nghiệp" };
export const basel: Record<string, string> = { green: "Xanh", yellow: "Vàng", red: "Đỏ" };
export const cwValuation: Record<string, string> = { cheap: "Rẻ", fair: "Hợp lý", rich: "Đắt", expensive: "Đắt" };
export const bandFlags: Record<string, string> = { inside: "Trong biên", above: "Trên biên", below: "Dưới biên" };
export const assessmentAll: Record<string, string> = { ...assessmentLabels, LEAN_STRONG: "Nghiêng về mạnh", LEAN_ACCUM: "Nghiêng về tích lũy" };
export const criterionNames: Record<string, string> = {
  S1_RS_market: "Mạnh hơn thị trường 1 phiên", S2_vol_spike: "Khối lượng tăng vọt so với 20 phiên", S3_near_high20: "Giá gần đỉnh 20 phiên",
  S4_vol_dry_pullback: "Nhịp lùi cạn khối lượng", S5_breakout_high20: "Vượt đỉnh 20 phiên", S6_hh_hl_structure: "Cấu trúc đỉnh đáy cao dần", S7_RS_10d: "Mạnh hơn thị trường 10 phiên",
  A1_tight_range: "Biên độ 20 phiên hẹp", A2_vol_declining: "Khối lượng co dần", A3_absorption: "Cung được hấp thụ", A4_above_ma20: "Giá trên MA20",
  A5_near_resistance: "Giá sát vùng kháng cự", A6_long_accumulation: "Tích lũy kéo dài", A7_spring: "Mẫu hình lò xo (spring)",
  D1_vol_no_price_up: "Khối lượng lớn nhưng giá không tăng", D2_long_upper_shadow: "Bóng nến trên dài", D3_failed_breakout: "Vượt đỉnh thất bại",
  D4_vol_on_down: "Khối lượng lớn ở phiên giảm", D5_below_ma20: "Giá dưới MA20", D6_drop_from_peak: "Giảm từ đỉnh 20 phiên", D7_multi_dist_sessions: "Nhiều phiên phân phối",
};
export const criterionReasons: Record<string, string> = {
  INVALID_OR_MISSING_BARS: "Thiếu hoặc sai dữ liệu giá", INSUFFICIENT_HISTORY: "Chưa đủ số phiên lịch sử", INPUT_UNAVAILABLE: "Thiếu dữ liệu đầu vào", NO_COMPARISON_SESSIONS: "Chưa đủ phiên tăng và giảm để so sánh",
};
export const labelExplain: Record<string, string> = {
  KHOE: "Điểm sức mạnh, xu hướng và độ gần đỉnh 52 tuần cùng đạt ngưỡng trong nhóm so sánh.",
  HIDDEN_GEM: "Nhóm vốn hóa vừa và nhỏ, xu hướng tốt, ít được chú ý và đang cải thiện.",
};
export const dqStatus: Record<string, string> = { PASS: "Đạt", WARN: "Cảnh báo", FAIL: "Không đạt" };
export const scoreFactorNames: Record<string, string> = { cmf: "Dòng tiền CMF", data_quality: "Chất lượng dữ liệu", hmm_regime: "Chế độ HMM", liquidity: "Thanh khoản", momentum: "Động lượng", relative_strength: "Sức mạnh tương đối", trend_quality: "Chất lượng xu hướng", vol_calm: "Biến động êm" };
export const scoreValidationReasons: Record<string, string> = { MEAN_IC_BELOW_MIN: "IC trung bình dưới ngưỡng 0,02", NW_T_BELOW_MIN: "Newey-West t dưới ngưỡng 2", FOLD_SHARE_BELOW_MIN: "Tỷ lệ fold có IC dương dưới 60%", FOLDS_BELOW_MIN: "Chưa đủ 4 fold", UNSTABLE_ACROSS_FOLDS: "IC không ổn định giữa các fold" };
export const hurstNames: Record<string, string> = { TRENDING: "Có xu hướng", MEAN_REVERTING: "Hồi quy", RANDOM: "Ngẫu nhiên", PERSISTENT: "Có quán tính", ANTI_PERSISTENT: "Đảo chiều", UNKNOWN: "Chưa xác định" };
export const bindingCaps: Record<string, string> = { position: "Giới hạn tỷ trọng vị thế", risk: "Giới hạn rủi ro mỗi lệnh", adv: "Giới hạn thanh khoản (ADV)" };
export const regimeStatus: Record<string, string> = { ok: "HMM đã hiệu chỉnh theo BIC", insufficient_history: "Chưa đủ lịch sử cho HMM; dùng quy tắc theo lợi suất 20 phiên" };
