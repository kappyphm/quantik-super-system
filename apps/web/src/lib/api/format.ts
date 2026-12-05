// Định dạng hiển thị: số VND, phần trăm, ngày giờ theo múi giờ Asia/Ho_Chi_Minh (locale vi-VN).

const TZ = "Asia/Ho_Chi_Minh";
const LOCALE = "vi-VN";
const DASH = "—";

type Maybe = number | null | undefined;

const isNum = (v: Maybe): v is number => typeof v === "number" && Number.isFinite(v);

const nf = new Map<string, Intl.NumberFormat>();
function numberFormat(min: number, max: number, extra: Intl.NumberFormatOptions = {}): Intl.NumberFormat {
  const key = `${min}|${max}|${JSON.stringify(extra)}`;
  let f = nf.get(key);
  if (!f) {
    f = new Intl.NumberFormat(LOCALE, { minimumFractionDigits: min, maximumFractionDigits: max, ...extra });
    nf.set(key, f);
  }
  return f;
}

/** Số thường, tách nghìn kiểu Việt Nam (1.234.567,89). */
export function formatNumber(v: Maybe, digits = 0): string {
  return isNum(v) ? numberFormat(digits, digits).format(v) : DASH;
}

/** Tiền VND nguyên: 149.000 ₫. */
export function formatVnd(v: Maybe): string {
  return isNum(v) ? numberFormat(0, 0, { style: "currency", currency: "VND" }).format(Math.round(v)) : DASH;
}

/** Giá cổ phiếu VND, không ký hiệu tiền tệ: 118.500. */
export function formatPrice(v: Maybe): string {
  return isNum(v) ? numberFormat(0, 0).format(Math.round(v)) : DASH;
}

/** Giá trị lớn rút gọn: 1,2 nghìn tỷ, 530 tỷ, 4,5 triệu. */
export function formatVndCompact(v: Maybe): string {
  if (!isNum(v)) return DASH;
  const abs = Math.abs(v);
  if (abs >= 1e12) return `${numberFormat(0, 1).format(v / 1e12)} nghìn tỷ`;
  if (abs >= 1e9) return `${numberFormat(0, 1).format(v / 1e9)} tỷ`;
  if (abs >= 1e6) return `${numberFormat(0, 1).format(v / 1e6)} triệu`;
  return formatVnd(v);
}

/** Phân số thành phần trăm: 0,0512 -> "5,12%". `signed` thêm dấu + cho số dương. */
export function formatPercent(v: Maybe, digits = 2, signed = false): string {
  if (!isNum(v)) return DASH;
  const s = numberFormat(digits, digits).format(v * 100);
  return `${signed && v > 0 ? "+" : ""}${s}%`;
}

/** Giá trị đã ở thang phần trăm (vd 62 -> "62%"). */
export function formatPercentPoints(v: Maybe, digits = 0): string {
  return isNum(v) ? `${numberFormat(digits, digits).format(v)}%` : DASH;
}

/** Điểm số 0-100, một chữ số thập phân. */
export function formatScore(v: Maybe, digits = 1): string {
  return formatNumber(v, digits);
}

const toDate = (v: string | number | Date): Date | null => {
  const d = v instanceof Date ? v : new Date(v);
  return Number.isNaN(d.getTime()) ? null : d;
};

function dateFormat(opts: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  return new Intl.DateTimeFormat(LOCALE, { timeZone: TZ, ...opts });
}

/** "04/12/2026". Chuỗi YYYY-MM-DD thuần được coi là ngày lịch, không đổi múi giờ. */
export function formatDate(v: string | number | Date | null | undefined): string {
  if (v == null) return DASH;
  if (typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v)) {
    const [y, m, d] = v.split("-");
    return `${d}/${m}/${y}`;
  }
  const d = toDate(v);
  return d ? dateFormat({ day: "2-digit", month: "2-digit", year: "numeric" }).format(d) : DASH;
}

/** "10:30". */
export function formatTime(v: string | number | Date | null | undefined): string {
  const d = v == null ? null : toDate(v);
  return d ? dateFormat({ hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(d) : DASH;
}

/** "04/12/2026 17:30" theo giờ Việt Nam. */
export function formatDateTime(v: string | number | Date | null | undefined): string {
  const d = v == null ? null : toDate(v);
  return d
    ? dateFormat({ day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(d)
    : DASH;
}

/** Thời gian còn lại dạng "12:34" (phút:giây) cho đồng hồ hết hạn đơn; "00:00" khi đã qua. */
export function formatCountdown(msRemaining: number): string {
  const total = Math.max(0, Math.floor(msRemaining / 1000));
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}
