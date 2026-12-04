# Kế hoạch sản phẩm và tăng trưởng

Phạm vi tài liệu: lõi engine Python (phần thuật toán của `services/screening`, `services/analysis`) và frontend (`apps/web`, Next.js). Backend identity/billing, DB, gateway là phụ thuộc do Khánh hoặc team khác làm; tài liệu chỉ nêu điểm giao tiếp và hợp đồng.

Thực trạng repo: chỉ có tài liệu và file `.gitkeep`, chưa có mã nguồn. Mọi phase bên dưới bắt đầu từ trạng thái này.

Ràng buộc cố định (nguồn: `AGENTS.md`, `docs/scope.md`): không đổi gói, giá, quota (giữ chính sách production tại quantik.io.vn/plans); trang chủ đóng băng; không lưu dữ liệu giá ([ADR 0002](../decisions/0002-no-price-storage.md)); đổi hợp đồng API phải qua PR riêng được duyệt trước; không đưa chữ giữ chỗ, lời kể AI hay bình luận thiết kế lên giao diện người dùng cuối.

## 1. Mục tiêu và chỉ số

**North Star:** số người dùng trả phí đang còn hiệu lực gói.

| Chỉ số phụ | Định nghĩa | Nguồn đo |
|---|---|---|
| Activation | Người dùng mới chạy ít nhất 1 phân tích (hoặc mở 1 board screening) trong 24 giờ sau đăng ký | Sự kiện FE + `GET /api/v1/me/usage` |
| Trial → paid | Tỷ lệ tài khoản dùng hết quota miễn phí rồi mua gói trong 14 ngày | Đơn PAID từ identity |
| Retention tuần | Tỷ lệ người dùng quay lại ít nhất 1 lần ở tuần kế tiếp | Sự kiện FE |
| Độ trễ engine | p50/p95 thời gian từ `POST /api/v1/analyses` đến báo cáo; thời gian từ slot đến công bố board | Log engine |
| Độ đúng engine | Tỷ lệ golden test đạt; chênh lệch giữa engine và giá trị tham chiếu độc lập; tỷ lệ run lỗi dữ liệu | CI, backtest ngoài prod |

Chỉ tiêu số liệu cụ thể (ví dụ activation bao nhiêu phần trăm) chưa đặt vì chưa có dữ liệu nền; đặt sau 4 tuần đo đầu tiên và chờ Khánh/Long duyệt.

## 2. Thị trường và khách hàng

**Quy mô.** Số tài khoản chứng khoán đạt khoảng 14,38 triệu tính đến cuối tháng 10/2026 (VSDC, theo [Thời báo Tài chính Việt Nam](https://thoibaotaichinhvietnam.vn/so-luong-tai-khoan-nha-dau-tu-dat-14-4-trieu-tai-khoan-tinh-den-cuoi-thang-10-2026-206477.html)), trong đó khoảng 99,8% là cá nhân. Số tài khoản hoạt động (có giao dịch định kỳ) ít hơn nhiều, một tài khoản không đồng nghĩa một người, và người cần công cụ trả phí là phần nhỏ hơn nữa.

Ước tính của team (chưa có dữ liệu kiểm chứng, cần xác minh bằng khảo sát và số liệu CTCK):

| Tầng | Ước tính | Căn cứ |
|---|---|---|
| Tổng tài khoản | 14,38 triệu | VSDC 10/2026 |
| Có giao dịch thường xuyên | vài trăm nghìn đến dưới 2 triệu | Ước tính, thiếu số công bố |
| Sẵn sàng trả cho công cụ phân tích | vài chục nghìn đến vài trăm nghìn | Ước tính theo mức chi trả đối thủ |

Các con số trên chỉ dùng để xác định thứ tự ưu tiên, không dùng làm cam kết doanh thu.

**Ba persona.**

| | A. F0 / trader ngắn hạn, 25-40 tuổi | B. NĐT giá trị, 35-50 tuổi, 3-5 năm kinh nghiệm | C. Người dùng AI chatbot tự phát |
|---|---|---|---|
| Nhu cầu | Lọc nhanh mã đang mạnh, cảnh báo | Chấm điểm có giải thích, báo cáo để ra quyết định | Cần câu trả lời có nguồn, kiểm chứng được |
| Tính năng phù hợp | Screener, bộ lọc cột, cảnh báo (P4) | Chi tiết tiêu chí, mã lý do, báo cáo phân tích | Trang phương pháp, minh bạch tiêu chí và giả định |
| Kênh | Nhóm Facebook, TikTok, YouTube Shorts | YouTube dài, Zalo OA, email | SEO, nội dung giải thích phương pháp |
| Rủi ro | Kỳ vọng "mã tăng chắc chắn" | Đòi hỏi độ sâu, nhạy cảm với sai số | Quen câu trả lời miễn phí, khó chuyển đổi |

Persona A và B là trọng tâm bán hàng; C là kênh vào phễu qua nội dung phương pháp. Mô tả persona là giả thuyết, cần phỏng vấn 15-20 người dùng thật trước khi khoá thông điệp.

## 3. Đối thủ

Giá lấy từ nguồn công khai tại thời điểm viết; mọi mục có đánh dấu "cần xác minh" phải kiểm tra lại trước khi dùng trong tài liệu bán hàng.

| Đối thủ | Định vị | Giá công khai | Ghi chú |
|---|---|---|---|
| FireAnt | Nền tảng dữ liệu, biểu đồ, tin | App Store: 149k / 299k / 399k (có AI) / 599k; chu kỳ thanh toán chưa rõ ([App Store](https://apps.apple.com/vn/app/fireant-%C4%91%E1%BA%A7u-t%C6%B0-ch%E1%BB%A9ng-kho%C3%A1n/id1060422890?l=vi)) | Cần xác minh chu kỳ |
| Simplize | Phân tích, dữ liệu, gói chuyên nghiệp | Khoảng 599k/tháng gói Professional ([trang giá](https://simplize.vn/pricing)) | Cần xác minh |
| Vietstock | Tin, dữ liệu tài chính | Chưa thu thập | Cần xác minh |
| 24HMoney | Tin, cộng đồng, công cụ | Chưa thu thập | Cần xác minh |
| WiChart | Dữ liệu vĩ mô, ngành | Chưa thu thập | Khác phân khúc (vĩ mô) |
| TCBS / SSI / VNDirect | Công cụ miễn phí cho khách CTCK | Miễn phí khi có tài khoản | Đối thủ về chi phí, đồng thời là đối tác tiềm năng; TCBS dùng Zalo làm kênh chăm sóc ([The Leader](https://theleader.vn/zalo-cau-noi-chien-luoc-trong-hanh-trinh-so-hoa-cua-tcbs-d41676.html)) |
| TradingView | Biểu đồ, kỹ thuật, chỉ báo cộng đồng | Tính bằng USD ([trang giá](https://vn.tradingview.com/scripts/pricing/)) | Mạnh về kỹ thuật, không có chấm điểm theo thị trường Việt Nam |
| Finhay | AI agent, cảnh báo 24/7 | Xem [hướng dẫn Finhay Market](https://www.finhay.com.vn/huong-dan-finhay-market) | Cần xác minh gói và giá |
| Miquant | Định giá bằng AI cho khoảng 1.600 mã | Chưa xác minh | Cần xác minh số mã và phương pháp |

Khoảng giá phổ biến: 150.000 đến 600.000 đồng/tháng. Chính sách giá Quantik giữ nguyên theo production; bảng trên chỉ để định vị thông điệp, không để đổi giá.

**Cần xác minh trước khi dùng công khai:** chu kỳ và giá FireAnt; giá thực tế Simplize; giá Vietstock, 24HMoney; phạm vi và phương pháp Miquant; gói Finhay. Cách làm: một thành viên mở từng trang giá, chụp màn hình có ngày, ghi vào issue; không sao chép nội dung đối thủ vào sản phẩm.

## 4. Định vị và khác biệt của Quantik

Câu định vị: công cụ hỗ trợ quyết định, minh bạch tiêu chí, cho thị trường cổ phiếu Việt Nam.

1. **Chấm điểm tri-state minh bạch.** 21 tiêu chí chia 3 nhóm (MẠNH, TÍCH LŨY, PHÂN PHỐI), mỗi tiêu chí trả TRUE/FALSE/UNAVAILABLE kèm mã lý do (`INVALID_OR_MISSING_BARS`, `INSUFFICIENT_HISTORY`, `INPUT_UNAVAILABLE`, `NO_COMPARISON_SESSIONS`). Người dùng thấy vì sao một mã được điểm cao hay bị loại (`SCREENING_INSUFFICIENT_HISTORY`, `SCREENING_LOW_LIQUIDITY`). Nguồn: `docs/analysis/screening-spec.md`, `docs/analysis/analysis-engine-principles.md` mục 3.
2. **Phân tích định lượng có kế hoạch giao dịch.** Báo cáo có vùng vào lệnh, cắt lỗ theo ATR, chốt lời, khối lượng theo giới hạn rủi ro (`analysis-engine-principles.md` mục 9). Giả định (chi phí giao dịch, bước giá, biên độ) hiển thị trong báo cáo.
3. **Công khai kết quả kiểm chứng.** Track record theo `run_id`: chỉ lưu kết quả điểm và báo cáo (đúng [ADR 0002](../decisions/0002-no-price-storage.md)), không lưu giá. Việc so sánh kết quả sau này với giá thực tế dùng dữ liệu lấy trực tiếp từ vnstock tại thời điểm tính, không lưu lại. Chỉ số công bố phải kèm phương pháp, không chọn mẫu.
4. **Ngôn ngữ hỗ trợ quyết định, không tư vấn đầu tư.** Căn cứ pháp lý cần xét: Luật Chứng khoán 2019; Nghị định 155/2020/NĐ-CP được sửa đổi bởi Nghị định 245/2025/NĐ-CP. Cần luật sư rà soát trước khi ra mắt công khai. Các nhãn như "SWING BUY", "BUY & HOLD" trong engine phải được rà soát; hiển thị người dùng dùng ngôn ngữ trung tính (ví dụ "tín hiệu mạnh", "theo dõi") và disclaimer ở mọi màn có kết quả. Không dùng ngôn ngữ cam kết lợi nhuận. Nội dung này là kế hoạch, chưa phải kết luận pháp lý.

Bài học thị trường cần tránh: kỳ vọng "AI chọn cổ phiếu thắng thị trường" ([VnBusiness](https://vnbusiness.vn/ai-chon-co-phieu-cong-nghe-co-thang-duoc-thi-truong.html)) và việc siết tư vấn trái phép ngay cả với KOL tài chính ([Stockbiz](https://stockbiz.vn/tin-tuc/siet-tu-van-chung-khoan-chui-kho-nhat-van-la-kol-tai-chinh-tren-khong-gian-so/40550995)). Cả hai đều ủng hộ cách định vị minh bạch, có kiểm chứng.

## 5. Kiến trúc mục tiêu (engine và frontend)

Kiến trúc tổng thể theo `docs/architecture/overview.md` và [ADR 0007](../decisions/0007-frontend-gateway.md): hai hệ tách biệt, không dùng chung DB, không gọi nhau; FE gọi từng API riêng và không trộn dữ liệu hai hệ ở client; kiểm tra quyền và quota qua identity.

```mermaid
flowchart LR
    B[Browser] --> N[Next.js<br/>BFF/proxy + auth session]
    N --> G[Gateway<br/>Traefik/Nginx<br/>rate limit]
    G --> S[Screening service]
    G --> A[Analysis service]
    G --> I[Identity service<br/>do Khánh/team khác]
    S -. kiểm tra quota .-> I
    A -. kiểm tra quota .-> I
    S --> E1[Engine thuần<br/>screening]
    A --> E2[Engine thuần<br/>analysis]
    S --> V[(vnstock)]
    A --> V
    A --> R[(Redis cache + single-flight)]
```

Phần do team này làm: Next.js, `engine` bên trong screening và analysis. Gateway, identity, DB, Redis vận hành là phụ thuộc.

### 5.1 Cấu trúc engine

Nguyên tắc: tách hàm thuần (không I/O, không đọc đồng hồ, không ngẫu nhiên ngoài seed truyền vào) khỏi lớp I/O, để kiểm thử được bằng dữ liệu tổng hợp. Mỗi service tự chứa engine của mình; không có package engine dùng chung giữa hai hệ (xem `docs/scope.md`: không tiền xử lý chung).

```
data_adapter  (I/O: vnstock, cooldown, retry, giới hạn tần suất)
      |
quality_checks (thuần: kiểm tra OHLCV, điểm chất lượng)
      |
criteria / models (thuần: 21 tiêu chí tri-state; 13 thành phần baseline)
      |
scoring (thuần: gộp điểm, xếp hạng, quyết định)
      |
publisher (I/O: ghi kết quả theo run_id / lưu báo cáo)
```

- `data_adapter`: cho phép hoán đổi nguồn; áp dụng cooldown theo mã lỗi (`VNSTOCK_AUTH_*` 300 giây, lỗi retryable khác 60 giây) và giới hạn tần suất theo cấu hình, theo `docs/analysis/screening-spec.md`. Không ghi lịch sử giá xuống đĩa/DB.
- `quality_checks`: cổng FAIL dừng pipeline (`DATA_QUALITY_FAIL`), trừ điểm theo bảng trong `analysis-engine-principles.md` mục 1.
- `criteria`: mỗi tiêu chí khai báo số phiên tối thiểu riêng (bảng RULES) và trả mã lý do khi UNAVAILABLE. `ranking_eligible` chỉ khi `hard_pass` (volume trung bình 20 phiên >= 100.000) và không có tiêu chí UNAVAILABLE.
- `models` (analysis): 13 thành phần baseline chạy song song, lỗi từng thành phần ghi vào `component_errors` và không làm hỏng toàn bộ (dist, stats, vol, ac, arima, garch, hmm, alpha, sr, trend, flow, momentum_alpha, hurst), sau đó mô phỏng rủi ro Monte Carlo (1000 đường, horizon 10 phiên, seed xác định theo mã).
- `scoring` (analysis): hợp nhất hướng (chỉ momentum, cross-sectional LightGBM, conditional residual reversion bỏ phiếu hướng; điều chỉnh trọng số theo Hurst và HMM; chặn theo regime VNINDEX), chi phí giao dịch, ATR stop 14 phiên làm tròn theo bước giá, khối lượng theo rủi ro 2% và ADV20, điểm cuối và hành động. Nguồn: `analysis-engine-principles.md` mục 5-9, 11.
- `publisher`: screening công bố nguyên tử `screening_results` + `published_screenings` theo run_id; analysis lưu báo cáo, xoá dữ liệu tính toán sau khi xong (`AGENTS.md`).

Phần lõi chấm điểm viết lại theo miền, không mang nguyên khối `engines.py` (1.806 dòng) và `screening_legacy.py` (1.079 dòng): xem `docs/analysis/overlap-and-debt.md`.

### 5.2 Mâu thuẫn cần chốt (đề xuất ADR, chờ Khánh/Long duyệt)

Mỗi mục là một file ADR riêng trong `docs/decisions/`, 1 file 1 quyết định. Dưới đây là đề xuất, chưa có hiệu lực cho đến khi được duyệt.

| # | Mâu thuẫn | Tài liệu liên quan | Đề xuất |
|---|---|---|---|
| 1 | Điểm cuối có 50% cross-sectional (z robust theo phân phối toàn sàn) và LightGBM cross-sectional cần tối thiểu 5 mã, 400 dòng huấn luyện; nhưng [ADR 0004](../decisions/0004-drop-cross-sectional.md) bỏ điểm tương đối, không cào tập mã tham chiếu, không đọc phân phối từ screening | `analysis-engine-principles.md` mục 8, 9, 11; ADR 0004 | Theo ADR 0004: điểm cuối 100% điểm tuyệt đối, chuẩn hoá lại trọng số 12 yếu tố; bỏ LightGBM khỏi bỏ phiếu hướng, chia lại trọng số momentum và MR (tổng 1); định nghĩa lại bảng xếp hạng ngưỡng 80/65/50/35 bằng backtest ngoài prod vì thang điểm thay đổi |
| 2 | Screening còn bước snapshot top-300 và mã loại `SCREENING_OUTSIDE_TOP300`; scope và ADR bỏ snapshot dùng chung, analysis không phụ thuộc snapshot | `screening-spec.md` bước 6; `docs/scope.md` | Bỏ snapshot khỏi mọi luồng; analysis chấp nhận mã bất kỳ có đủ lịch sử và thanh khoản; bỏ mã lỗi `SYMBOL_SNAPSHOT_INELIGIBLE`, `SNAPSHOT_*` khỏi hợp đồng (cần PR contract riêng); `SCREENING_OUTSIDE_TOP300` bỏ nếu không còn top-300 |
| 3 | Tên policy tristate: `screening-tristate-1` (principles) và `screening-tristate-3` (screening-spec) | Hai file nói trên | Chốt tên policy mới theo bộ quy tắc được cài đặt; mỗi kết quả lưu kèm `policy_version`; tên policy là hằng trong một nơi duy nhất |
| 4 | Request trúng cache vẫn trừ quota | [ADR 0003](../decisions/0003-cache-quota.md) đã chốt trừ | Giữ nguyên. Engine/FE phải hiển thị rõ "kết quả dùng chung, vẫn tính 1 lượt" ở mức phù hợp ngôn ngữ người dùng. Không cần ADR mới |

Điểm mở thêm cho ADR 1: công thức bên trong `AlphaEngine.extract`, `MomentumAlphaEngine`, `ConditionalResidualReversionEngine` và ngưỡng phân hạng thanh khoản A/B/C/D chưa được trích trong tài liệu hiện có (mục "Chưa xác định từ code"); phải đọc đủ trước khi cài đặt.

### 5.3 Kiểm thử

- **Golden fixtures.** Dữ liệu tổng hợp (synthetic) là ưu tiên: chuỗi OHLCV sinh bằng hàm có seed, cố ý dựng mẫu (breakout, tích lũy, phân phối, lịch sử ngắn, bar lỗi). Nếu cần fixture từ dữ liệu thật của vnstock thì chỉ ghi tạm trong thư mục fixtures của test, không đưa vào production, không dùng làm kho dữ liệu; điều này phải được Khánh duyệt vì cần đối chiếu [ADR 0002](../decisions/0002-no-price-storage.md) và điều khoản dữ liệu vnstock/DNSE.
- **Property tests.** Ví dụ: điểm nhóm luôn trong [0, 100]; số tiêu chí đạt chia 7 đúng; kết quả bất biến khi thêm phiên không ảnh hưởng cửa sổ; stop luôn thấp hơn giá vào cho lệnh mua và đúng bước giá sàn; seed cố định cho kết quả lặp lại.
- **Backtest harness** nằm ngoài production (thư mục riêng, không triển khai), dùng để hiệu chỉnh ngưỡng và tạo số liệu track record. Không lưu giá trong prod.
- CI: lint, kiểm kiểu, test engine, test FE, kiểm tra hợp đồng (`packages/contracts`) khớp client sinh ra.

### 5.4 Frontend

- Next.js App Router; trang chủ đóng băng, các màn khác giữ sát production (`docs/ui-reference/index.md`).
- API client có kiểu, sinh từ `packages/contracts` (OpenAPI); không viết tay kiểu response.
- Một helper chung cho định dạng số và một helper chung cho polling (hiện tại định dạng số rải ở 11 file, polling ở 8 file theo `overlap-and-debt.md`).
- Bỏ tính toán trùng backend (`quant-radar-scoring.ts`, `quant-interpretation.ts`, tính portfolio ở client): logic chấm điểm và diễn giải chỉ ở backend, FE chỉ trình bày (`docs/architecture/overview.md`). Đổi này cần các trường radar và diễn giải do BE trả đủ, thuộc PR contract riêng.
- Bỏ mock hai tầng; không dùng chữ giữ chỗ hay dữ liệu mẫu trên giao diện. Dashboard, charts, phái sinh nằm ngoài bản đầu ([ADR 0008](../decisions/0008-cut-mock-screens.md)).
- Phiên đăng nhập bằng cookie httpOnly, SameSite strict; BFF/proxy của Next.js chỉ chuyển tiếp các đường dẫn nằm trong allowlist.

## 6. Luồng thanh toán PayOS

Backend identity (tạo đơn, gọi PayOS, webhook, cấp gói) do Khánh/team khác làm. Team này làm phía FE và đề xuất hợp đồng. Mô hình đơn, cấp gói, quota giữ nguyên; chỉ thay phần tạo link/QR, xác thực webhook và đối soát tự động (`docs/analysis/identity-billing-spec.md`, mục "Phạm vi đổi PayOS").

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant FE as Next.js FE
    participant ID as Identity
    participant P as PayOS
    U->>FE: Mở /plans, chọn gói
    FE->>ID: POST tạo đơn (plan_id, idempotency key)
    ID->>P: createPaymentLink
    P-->>ID: checkoutUrl, qrCode, orderCode
    ID-->>FE: order_id, status PENDING, checkoutUrl, qrCode, orderCode
    FE->>U: Chuyển /orders/[id], hiển thị QR
    loop polling
        FE->>ID: GET đơn theo id
        ID-->>FE: trạng thái
    end
    U->>P: Thanh toán
    P->>ID: Webhook (kèm signature)
    ID->>ID: Verify HMAC-SHA256 bằng checksumKey, khớp số tiền/orderCode
    ID->>ID: Cấp subscription, cập nhật quota
    FE->>ID: GET đơn
    ID-->>FE: PAID
    FE->>ID: GET /api/v1/me/usage
    ID-->>FE: quota theo gói
    FE->>U: Hiển thị đã kích hoạt
```

Phương án thay thế khi người dùng thanh toán ở trang PayOS: PayOS chuyển về `returnUrl` hoặc `cancelUrl`.

**Trạng thái đơn trên FE:** `PENDING`, `PAID`, `CANCELLED`, `EXPIRED`, `MISMATCH`.

**Nguyên tắc FE:**
- `returnUrl` và `cancelUrl` không đáng tin: tham số trên URL chỉ dùng để biết đang ở đơn nào; trạng thái luôn lấy lại từ server qua `GET` đơn. Không bao giờ hiển thị "đã thanh toán" chỉ dựa vào URL.
- `PENDING`: hiện QR, đồng hồ hết hạn, polling với backoff, dừng khi trạng thái cuối. Dùng helper polling chung.
- `PAID`: làm mới `/api/v1/me/usage` và thông tin gói.
- `CANCELLED`/`EXPIRED`: nút tạo đơn lại cùng gói.
- `MISMATCH` (lệch tiền hoặc nội dung): thông báo trung tính đơn đang được đối soát và cách liên hệ hỗ trợ; xử lý thủ công do identity/admin, ngoài phạm vi team.
- Tạo đơn dùng idempotency key để bấm hai lần không sinh hai đơn.

**Trường dữ liệu hợp đồng cần đề xuất (PR contract riêng, duyệt trước khi code):**
- Plans: `plan_id`, `name`, `price_vnd`, `duration_days`, `analysis_quota`, `screening_quota`, `features`, `available` (giữ nguyên mô hình `PlanInput`).
- Tạo đơn: request `plan_id`, `Idempotency-Key`; response `order_id`, `status`, `amount`, `currency`, `order_code`, `checkout_url`, `qr_code`, `expires_at`, `created_at`.
- Chi tiết đơn: thêm `paid_at`, `cancelled_at`, `failure_reason`, `status` thuộc 5 giá trị trên.
- Danh sách đơn và thanh toán: phân trang theo `cursor`.
- Mã lỗi: `ORDER_NOT_FOUND`, `ORDER_EXPIRED`, `PLAN_UNAVAILABLE`, `PAYMENT_PROVIDER_UNAVAILABLE`.
- Usage: giữ `GET /api/v1/me/usage`; bổ sung `subscription_valid_until` để hiển thị banner gia hạn.

Biểu phí PayOS và hạn mức link chưa có trong repo: xem mục 9.

**Màn FE:** `/plans` (giữ chính sách giá production), `/orders/[id]` (QR + trạng thái), `/account/orders`, `/account/payments`, paywall khi `SCREENING_QUOTA_EXCEEDED` hoặc hết quota phân tích (dẫn tới `/plans`), banner gia hạn khi gói sắp hết hạn.

## 7. Chiến lược bán hàng

**Phễu:**
1. Nội dung miễn phí: bảng xếp hạng top screening công khai, trễ 1 phiên (đọc kết quả đã công bố theo `run_id`, không cần lưu giá), có trang chia sẻ được và tối ưu SEO. Hiển thị top và lý do, ẩn chi tiết đầy đủ sau đăng ký. Việc công khai bảng trễ 1 phiên cần quyết định riêng vì đụng đến quota đọc screening (hiện trừ qua `consume_view`); đề xuất cần Khánh/Long duyệt.
2. Đăng ký (Google OAuth).
3. Dùng thử theo quota hiện hành của gói.
4. Trả phí qua PayOS khi chạm quota.

**Kênh và thông điệp:**

| Persona | Kênh | Nội dung |
|---|---|---|
| A | Nhóm Facebook, TikTok, YouTube Shorts | Clip ngắn "mã nào vượt đỉnh 20 phiên hôm nay và vì sao" |
| B | YouTube dài, Zalo OA, email | Phân tích mẫu, giải thích tiêu chí, bản tin tuần |
| C | SEO, trang phương pháp | "Cách Quantik chấm điểm 21 tiêu chí", giả định và giới hạn |

Các kênh khác:
- **Referral:** mời bạn nhận thêm lượt dùng thử; cơ chế thưởng liên quan quota nên là đề xuất cần Khánh/Long duyệt, không tự đổi quota.
- **Zalo OA:** gửi bản tin kết quả phiên và nhắc gia hạn; Zalo là kênh các CTCK lớn dùng để chăm sóc khách ([The Leader](https://theleader.vn/zalo-cau-noi-chien-luoc-trong-hanh-trinh-so-hoa-cua-tcbs-d41676.html)).
- **Cộng đồng:** nhóm người dùng, thu phản hồi sản phẩm.
- **KOL có kiểm soát pháp lý:** chỉ hợp tác với người hiểu ranh giới tư vấn; nội dung duyệt trước, có disclaimer, không hứa lợi nhuận (xem mục 4 và [Stockbiz](https://stockbiz.vn/tin-tuc/siet-tu-van-chung-khoan-chui-kho-nhat-van-la-kol-tai-chinh-tren-khong-gian-so/40550995)).
- **Đối tác CTCK:** thảo luận tích hợp hoặc đồng thương hiệu; cần Khánh/Long dẫn dắt.

**Giá:** không đổi. Nếu muốn thử nghiệm giá (ví dụ gói năm, ưu đãi), ghi là **đề xuất cần Khánh/Long duyệt** và không thuộc phạm vi team này.

## 8. Lộ trình theo phase

Quy trình: mỗi việc một issue có tiêu chí chấp nhận, một branch, một PR; CI xanh mới xét merge; không AI nào tự merge, Khánh hoặc Long duyệt. Nhánh con → nhánh tính năng → `develop` → PR release khối lượng trung bình cao vào `main`; không PR vụn vào `main`; luôn pull `main` về branch và kiểm tra conflict trước khi merge. Làm một việc tại một thời điểm.

Lộ trình 3 ngày trong `docs/roadmap/3-day-plan.md` là khung thời gian tổng thể; các phase dưới đây chi tiết phần engine và FE.

### P0. Nền móng engine, khung FE, CI
Issue gợi ý:
- Khung `services/screening/engine` và `services/analysis/engine` (cấu trúc `data_adapter`, `quality_checks`, `criteria/models`, `scoring`, `publisher`).
- Khung `apps/web` Next.js App Router, layout, trang chủ nguyên trạng.
- Pipeline CI: lint, kiểu, test.
- Sinh client TypeScript từ `packages/contracts`.
- Bộ sinh dữ liệu OHLCV tổng hợp cho test.
- ADR đề xuất cho 3 mâu thuẫn ở mục 5.2.

Tiêu chí chấp nhận: CI xanh trên repo trống chức năng; client sinh ra khớp hợp đồng; test mẫu chạy với dữ liệu tổng hợp; ADR có file riêng và được duyệt.
Phụ thuộc: `packages/contracts` có hợp đồng (Khánh); cách cài package qua CLI, không sửa tay manifest.

### P1. Screening một phiên thật, FE screener
Issue gợi ý:
- Cài đặt 21 tiêu chí tri-state có mã lý do và số phiên tối thiểu.
- Xếp hạng top 70, công bố theo `run_id`.
- `data_adapter` vnstock với cooldown và retry.
- `/screener`: bảng kết quả, bộ lọc cột, trạng thái hết quota.

Tiêu chí chấp nhận: golden test cho từng tiêu chí; property test cho điểm nhóm; chạy một slot thật và công bố board qua API; `/screener` hiển thị board qua domain thật, có đăng nhập.
Phụ thuộc: khoá API vnstock/DNSE; DB screening và gateway (Khánh); identity kiểm tra quota.

### P2. Analysis một mã, FE analysis
Issue gợi ý:
- Cổng chất lượng dữ liệu và thanh khoản.
- 13 thành phần baseline và mô phỏng rủi ro.
- Hợp nhất hướng, chi phí, ATR stop, khối lượng, điểm cuối theo ADR đã duyệt.
- `/analysis`: form chọn mã, báo cáo, polling job.

Tiêu chí chấp nhận: một mã chạy trọn pipeline; kết quả tái lập với cùng seed; dữ liệu tính toán bị xoá sau khi xong, chỉ báo cáo được lưu; lỗi từng thành phần không làm hỏng báo cáo.
Phụ thuộc: Redis cho cache 20-30 phút và single-flight ([ADR 0006](../decisions/0006-redis.md)); quyết định ADR mục 5.2; identity trừ quota kể cả khi trúng cache ([ADR 0003](../decisions/0003-cache-quota.md)).

### P3. PayOS FE, paywall, e2e qua domain thật
Issue gợi ý:
- PR contract riêng cho đơn hàng và thanh toán (mục 6).
- `/plans`, `/orders/[id]`, `/account/orders`, `/account/payments`.
- Paywall và banner gia hạn.
- Kiểm thử e2e qua domain công khai + proxy FE + xác thực.

Tiêu chí chấp nhận: contract PR được duyệt trước; mọi trạng thái 5 loại hiển thị đúng; returnUrl không làm đổi trạng thái; luồng mua gói chạy trọn trên domain thật và `/api/v1/me/usage` cập nhật.
Phụ thuộc: identity tích hợp PayOS, webhook, cấp gói (Khánh/team khác); khoá PayOS.

### P4. Tăng trưởng
Issue gợi ý:
- Trang track record công khai theo `run_id`, kèm phương pháp.
- Cảnh báo (kênh, tần suất cần quyết định riêng).
- Bảng xếp hạng top trễ 1 phiên công khai, SEO, trang phương pháp.
- Đo activation, trial → paid, retention.

Tiêu chí chấp nhận: số liệu track record tái lập từ harness ngoài prod; không lưu giá; trang công khai có disclaimer và đạt kiểm tra SEO cơ bản.
Phụ thuộc: quyết định pháp lý (mục 9); quyết định quota đọc công khai; hạ tầng gửi cảnh báo (team khác).

## 9. Rủi ro và câu hỏi mở

| Rủi ro / câu hỏi | Tác động | Hướng xử lý |
|---|---|---|
| Giá production chưa có trong repo | FE `/plans` không thể dựng chính xác | Lấy từ nguồn production qua identity; không hard-code giá trong FE; xin Khánh bảng gói |
| Khoá API vnstock/DNSE và giới hạn tần suất | Chặn screening toàn sàn và analysis | Xác nhận khoá, hạn mức, điều khoản; cooldown và giới hạn ở `data_adapter`; kế hoạch khi nhà cung cấp lỗi |
| Điều khoản dùng dữ liệu cho fixture và track record | Vi phạm [ADR 0002](../decisions/0002-no-price-storage.md) hoặc điều khoản nhà cung cấp | Ưu tiên dữ liệu tổng hợp; fixture thật cần duyệt |
| Pháp lý tư vấn đầu tư | Rủi ro xử phạt, mất uy tín | Luật sư rà soát nhãn, disclaimer, nội dung marketing, KOL |
| Biểu phí và hạn mức PayOS chưa có trong repo | Ảnh hưởng chi phí, thời hạn link, UX hết hạn | Xác nhận với PayOS qua Khánh; `expires_at` do identity trả |
| Độ tin cậy dữ liệu đối thủ | Thông điệp so sánh sai | Xác minh từng nguồn (mục 3), ghi ngày chụp |
| Thang điểm sau khi bỏ cross-sectional | Ngưỡng xếp hạng không còn ý nghĩa | Hiệu chỉnh bằng backtest ngoài prod, ADR riêng |
| Độ trễ analysis (cào lại, 13 thành phần, Monte Carlo) | Người dùng bỏ dở | Đo p50/p95 từ P2; tối ưu song song; hiển thị tiến độ qua polling |
| Số liệu thị trường là ước tính | Sai lệch kỳ vọng doanh thu | Gắn nhãn ước tính, đo thật sau ra mắt |
| Một số tên mã lỗi trong hợp đồng còn tham chiếu snapshot | Mâu thuẫn với ADR 0004 và scope | PR contract riêng sau khi ADR được duyệt |

Câu hỏi mở cần Khánh/Long trả lời: quota đọc cho bảng công khai trễ 1 phiên; cơ chế referral; có làm cảnh báo ở P4 không và kênh nào; gói/giá hiển thị cho đối tác CTCK; quy trình duyệt nội dung marketing.

## 10. Nguồn tham khảo

- Thời báo Tài chính Việt Nam, số tài khoản nhà đầu tư: https://thoibaotaichinhvietnam.vn/so-luong-tai-khoan-nha-dau-tu-dat-14-4-trieu-tai-khoan-tinh-den-cuoi-thang-10-2026-206477.html
- FireAnt trên App Store: https://apps.apple.com/vn/app/fireant-%C4%91%E1%BA%A7u-t%C6%B0-ch%E1%BB%A9ng-kho%C3%A1n/id1060422890?l=vi
- Simplize, bảng giá: https://simplize.vn/pricing
- Finhay, hướng dẫn Finhay Market: https://www.finhay.com.vn/huong-dan-finhay-market
- VnBusiness, AI chọn cổ phiếu: https://vnbusiness.vn/ai-chon-co-phieu-cong-nghe-co-thang-duoc-thi-truong.html
- Stockbiz, siết tư vấn chứng khoán và KOL tài chính: https://stockbiz.vn/tin-tuc/siet-tu-van-chung-khoan-chui-kho-nhat-van-la-kol-tai-chinh-tren-khong-gian-so/40550995
- The Leader, TCBS và Zalo: https://theleader.vn/zalo-cau-noi-chien-luoc-trong-hanh-trinh-so-hoa-cua-tcbs-d41676.html
- TradingView, giá: https://vn.tradingview.com/scripts/pricing/

Tài liệu nội bộ liên quan: `AGENTS.md`, `docs/scope.md`, `docs/architecture/overview.md`, `docs/decisions/` (0002, 0003, 0004, 0006, 0007, 0008), `docs/analysis/screening-spec.md`, `docs/analysis/analysis-engine-principles.md`, `docs/analysis/identity-billing-spec.md`, `docs/analysis/api-contracts.md`, `docs/analysis/overlap-and-debt.md`, `docs/roadmap/3-day-plan.md`, `docs/ui-reference/index.md`.
