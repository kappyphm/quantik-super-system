// Từ điển chữ hiển thị, tách theo khu vực để PR ở các trang khác nhau không sửa chung một file.
// Mỗi chữ có bản vi và en; scripts/check-i18n.mjs kiểm tra thiếu bản dịch, key lạ và key trùng.
// Key sinh từ chữ tiếng Việt; đổi key phải sửa cả nơi gọi t("...").
import { ACCOUNT } from "./account";
import { ANALYSIS } from "./analysis";
import { COMMON } from "./common";
import { DASHBOARD } from "./dashboard";
import { PLANS } from "./plans";
import { PORTFOLIO } from "./portfolio";
import { SCREENER } from "./screener";

type ACCOUNT_KEYS = keyof typeof ACCOUNT;
type ANALYSIS_KEYS = keyof typeof ANALYSIS;
type COMMON_KEYS = keyof typeof COMMON;
type DASHBOARD_KEYS = keyof typeof DASHBOARD;
type PLANS_KEYS = keyof typeof PLANS;
type PORTFOLIO_KEYS = keyof typeof PORTFOLIO;
type SCREENER_KEYS = keyof typeof SCREENER;

// Một key chỉ được khai báo ở một khu vực: trùng key làm tsc báo lỗi ở đây.
type DuplicateKeys =
  | (ACCOUNT_KEYS & ANALYSIS_KEYS)
  | (ACCOUNT_KEYS & COMMON_KEYS)
  | (ACCOUNT_KEYS & DASHBOARD_KEYS)
  | (ACCOUNT_KEYS & PLANS_KEYS)
  | (ACCOUNT_KEYS & PORTFOLIO_KEYS)
  | (ACCOUNT_KEYS & SCREENER_KEYS)
  | (ANALYSIS_KEYS & COMMON_KEYS)
  | (ANALYSIS_KEYS & DASHBOARD_KEYS)
  | (ANALYSIS_KEYS & PLANS_KEYS)
  | (ANALYSIS_KEYS & PORTFOLIO_KEYS)
  | (ANALYSIS_KEYS & SCREENER_KEYS)
  | (COMMON_KEYS & DASHBOARD_KEYS)
  | (COMMON_KEYS & PLANS_KEYS)
  | (COMMON_KEYS & PORTFOLIO_KEYS)
  | (COMMON_KEYS & SCREENER_KEYS)
  | (DASHBOARD_KEYS & PLANS_KEYS)
  | (DASHBOARD_KEYS & PORTFOLIO_KEYS)
  | (DASHBOARD_KEYS & SCREENER_KEYS)
  | (PLANS_KEYS & PORTFOLIO_KEYS)
  | (PLANS_KEYS & SCREENER_KEYS)
  | (PORTFOLIO_KEYS & SCREENER_KEYS);
const noDuplicateKeys: [DuplicateKeys] extends [never] ? true : DuplicateKeys = true;
void noDuplicateKeys;

export const DICTIONARY = {
  ...ACCOUNT,
  ...ANALYSIS,
  ...COMMON,
  ...DASHBOARD,
  ...PLANS,
  ...PORTFOLIO,
  ...SCREENER,
} as const;

export type DictionaryKey = keyof typeof DICTIONARY;
