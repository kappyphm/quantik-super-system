This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.

## Dữ liệu và API

Lớp dữ liệu nằm ở `src/lib/api` (dùng cả ở FE) và `src/lib/server` (chỉ route handler). FE không tính điểm hay diễn giải: mọi số liệu lấy từ `/api/v1/*`.

- `src/lib/api/types.ts`: kiểu TypeScript khớp JSON thật của engine (`ScreeningRun`, `SymbolResult`, `AnalysisReport`, `FuturesBoard`, `CwScreen`, `VolSmile`) và các kiểu bọc của gateway (`ScreeningBoard`, `AnalysisJob`, `Plan`, `Order`, `Usage`).
- `src/lib/api/client.ts`: `api` (client mặc định cho trình duyệt), `createApiClient({ baseUrl, headers })` cho server, `ApiError` có `code`, `isQuotaError`, helper polling `poll` / `pollJob` / `pollOrder` (backoff, dừng ở trạng thái cuối, chịu lỗi tạm thời, huỷ bằng `AbortSignal`).
- `src/lib/api/format.ts`: định dạng VND, phần trăm, điểm số, ngày giờ theo `Asia/Ho_Chi_Minh` (locale `vi-VN`).

### Chế độ dữ liệu

| Biến môi trường | Ý nghĩa |
|---|---|
| `QUANTIK_DATA_MODE` | `sample` hoặc `gateway`. Không đặt: `sample` khi chưa có `GATEWAY_URL`, `gateway` khi đã có. |
| `GATEWAY_URL` | Gốc của gateway; ở chế độ `gateway`, mọi `/api/v1/*` được chuyển tiếp nguyên đường dẫn, query, header (kể cả cookie, `Idempotency-Key`) và body. Thiếu thì trả 503 `GATEWAY_NOT_CONFIGURED`. |
| `QUANTIK_SAMPLE_ORDER_TTL_SECONDS` | Thời hạn đơn mô phỏng (mặc định 900 giây). |
| `QUANTIK_SAMPLE_SCREENING_LIMIT` | Số run được đọc mỗi ngày ở chế độ sample (không đặt: không giới hạn); vượt thì 429 `SCREENING_QUOTA_EXCEEDED`. |

Chế độ `sample` đọc `sample-data/*.json` do chính engine sinh ra từ dữ liệu giá tổng hợp seed cố định (xem `sample-data/README.md`). Dữ liệu này không phải thị trường thật; ký hiệu mã chỉ là nhãn. Trạng thái tài khoản, quota, job phân tích và đơn giữ trong bộ nhớ tiến trình và mất khi khởi động lại server.

### Endpoint (`/api/v1`)

Lỗi có dạng `{ "error": { "code", "message", "details"? } }`. Thời điểm là chuỗi ISO 8601 (UTC), tiền là VND nguyên, tỷ lệ là phân số.

| Phương thức và đường dẫn | Nội dung |
|---|---|
| `GET /screenings/latest?slot=ALL\|AM\|PM` | Header run đã công bố. |
| `GET /screenings/{run_id}/board` | `ScreeningBoard`: `run`, `quota`, `groups.OVERALL`, `groups.DISTRIBUTION`, `excluded`. `run_id` nhận `latest` (kèm `?slot=`). Trừ một lượt đọc mỗi run mỗi ngày; header `x-quota-limit`, `x-quota-remaining`, `x-quota-reset`. |
| `GET /screenings/{run_id}/results?group=OVERALL\|DISTRIBUTION&cursor=&limit=` | Trang kết quả (fallback). |
| `GET /screenings/{run_id}/symbols/{symbol}` | `ScreeningDetail`: kết quả đầy đủ 21 tiêu chí, factor, nhãn, hạng. |
| `GET /analyses/options` | Mã phân tích được và phiên. |
| `POST /analyses` | Body `{ symbol, target_session? }`, trả 202 và job (`QUEUED`). Lỗi: `INVALID_SYMBOL`, `SYMBOL_SNAPSHOT_INELIGIBLE`, `ANALYSIS_QUOTA_EXCEEDED` (429), `ACTIVE_LIMIT_REACHED` (409). |
| `GET /analyses/{job_id}` | Job `QUEUED` → `RUNNING` → `DONE` theo thời gian (1,5 giây rồi 4,5 giây); khi `DONE` kèm `report`. |
| `GET /analyses`, `GET /reports/{report_id}` | Danh sách job (cursor), báo cáo. |
| `GET /plans` | Gói (`Plan`). |
| `POST /orders` | Body `{ plan_id }`, header `Idempotency-Key` bắt buộc; trả `Order` `PENDING` với `order_code`, `checkout_url` (`/orders/{id}`), `qr_code` (chuỗi VietQR), `expires_at`. Cùng khoá trả lại đơn cũ (200). |
| `GET /orders/{id}`, `GET /orders` | Chi tiết đơn (đơn quá hạn thành `EXPIRED` khi đọc), danh sách (cursor). |
| `POST /orders/{id}/simulate-paid` | Chỉ chế độ sample: thay webhook PayOS, đơn thành `PAID`, cấp gói. |
| `POST /orders/{id}/simulate-status` | Chỉ chế độ sample: body `{ status }` với `PAID`, `CANCELLED`, `EXPIRED`, `MISMATCH`. |
| `GET /me`, `GET /me/usage` | Tài khoản mẫu; quota theo gói hiện tại, `subscription_valid_until`, `screening`. |
| `GET /derivatives/futures`, `/derivatives/cw`, `/derivatives/smile?underlying=` | Bảng VN30F1M/F2M (giá trị hợp lý, basis, band), bảng CW, mặt cong SVI. |

Gói và giá lấy từ production (xem `sample-data/README.md`), không hard-code trong FE.
