# Đặc tả định giá chứng quyền có bảo đảm (CW) trên HOSE

Phạm vi theo [ADR 0014](../decisions/0014-covered-warrant-pricing.md). Mã nguồn: `services/analysis/app/warrants`. Phần tính toán (`terms.py`, `pricing.py`) là hàm thuần nhận giá và tham số; `data.py` nạp dữ liệu từ vnstock vào bộ nhớ cho một lần chạy; không lưu giá.

## Quy cách CW (`terms.py`)

| Nội dung | Quy định | Nguồn |
| --- | --- | --- |
| Văn bản gốc | Thông tư 122/2025/TT-BTC (ban hành 22/12/2025, hiệu lực 06/02/2026), thay Thông tư 107/2016/TT-BTC | SSC, thuvienphapluat |
| Loại hỗ trợ | Chứng quyền mua, kiểu châu Âu, thanh toán bằng tiền, cơ sở là một cổ phiếu | Bản cáo bạch tổ chức phát hành ("C.EU.Cash") |
| Tỷ lệ chuyển đổi N | N chứng quyền đổi 1 cổ phiếu, có thể lẻ (ví dụ 2,5204:1) | Thông báo HOSE |
| Giá thanh toán S_settle | Bình quân giá đóng cửa của cổ phiếu cơ sở trong 5 ngày giao dịch liền trước ngày đáo hạn, không gồm ngày đáo hạn | Thông tư 122/2025/TT-BTC; FPTS; PHS; thông báo HOSE từng mã |
| Sự kiện quyền trong cửa sổ | Nếu cổ phiếu cơ sở điều chỉnh giá trong 5 ngày đó, giá đóng cửa các ngày trước ngày giao dịch không hưởng quyền được điều chỉnh tương ứng | Thông tư 122/2025/TT-BTC |
| Tiền thanh toán mỗi CW | max(S_settle − K, 0) / N | SSI, VNDIRECT, ABS |
| Ngày giao dịch cuối | Trước ngày đáo hạn 2 ngày giao dịch | FPTS; thông báo HOSE (CSTB2315: 22/03/2024 → 26/03/2024; CHPG2342: 19/11/2024 → 21/11/2024) |
| Điều chỉnh K, N khi cổ phiếu cơ sở thực hiện quyền | K và N cùng nhân a = giá tham chiếu điều chỉnh / giá đóng cửa liền trước; K làm tròn đồng, N làm tròn 4 chữ số; giá CW không điều chỉnh; giá trị nội tại mỗi CW không đổi | Tài liệu HOSE do FPTS đăng (ví dụ 133.000 → K × 146.300/148.300, 2:1 → 1,973:1); HSC |

Giá tham chiếu điều chỉnh: P_r = (P_c − D + p_r·k_r) / (1 + k + k_r), với D cổ tức tiền mỗi cổ phiếu, k tỷ lệ cổ phiếu thưởng hoặc cổ tức bằng cổ phiếu, k_r tỷ lệ quyền mua và p_r giá mua quyền.

Ví dụ: K = 24.000, N = 2, cổ tức tiền 1.000, P_c = 25.000 → P_r = 24.000, a = 0,96 → K = 23.040, N = 1,9200. Nội tại trước (25.000 − 24.000)/2 = 500; sau (24.000 − 23.040)/1,92 = 500.

Hàm có trong module:
- `infer_last_trading_date`: ngày đáo hạn lùi 2 ngày giao dịch, dùng khi nguồn không có ngày giao dịch cuối (`last_trading_date_inferred = true`).
- `settlement_window`: 5 ngày giao dịch trước ngày đáo hạn. Các ngày đã qua lấy theo phiên cổ phiếu cơ sở thực có, nên ngày nghỉ chưa khai trong lịch không làm lệch cửa sổ; ngày tương lai theo lịch giao dịch (cuối tuần, 1/1, 30/4, 1/5, 2/9 và danh sách nghỉ truyền vào).
- `adjust_terms`, `adjust_fixings`, `settlement_price`, `cash_settlement`, `parse_ratio` (nhận `5`, `"5:1"`, `"2,5204:1"`).

K, N lấy từ nguồn là giá trị hiện hành, đã gồm các điều chỉnh đã qua; engine không điều chỉnh lại. Cổ tức của cổ phiếu cơ sở trước đáo hạn coi như được tổ chức phát hành điều chỉnh vào K, N, nên định giá với tỷ suất cổ tức bằng 0.

## Quy ước

- Giá theo VND: giá cổ phiếu và K theo VND/cổ phiếu, giá CW và mọi Greeks theo VND/CW.
- Thời gian ACT/365 theo ngày lịch cho biến động, drift và chiết khấu; mốc chiết khấu là ngày đáo hạn.
- Lãi suất r liên tục (tham số, mặc định 4%).
- Biến động lịch sử: độ lệch chuẩn lợi suất log 60 phiên gần nhất × √252. Lợi suất vượt 7,5% (biên độ HOSE 7% cộng 0,5%) coi là nến chưa điều chỉnh sự kiện quyền, bị loại và đếm vào `unadjusted_returns`; còn dưới 80% số lợi suất thì không tính.

## Mô hình định giá (`pricing.py`)

Black-Scholes tham chiếu, mỗi CW:
F = S·e^{(r−q)T}, d1 = [ln(F/K) + σ²T/2]/(σ√T), d2 = d1 − σ√T,
C_cw = e^{−rT}[F·Φ(d1) − K·Φ(d2)] / N.

Mô hình chính theo giá thanh toán bình quân: payoff/CW = max(A − K, 0)/N, A là trung bình 5 giá đóng cửa tại t_1..t_5. Giá đã biết vào tổng Σ_known; các giá chưa biết:
- F_j = S·e^{(r−q)t_j}/5, M = Σ F_j
- Var = Σ_i Σ_j F_i F_j (e^{σ² min(t_i, t_j)} − 1), V = ln(1 + Var/M²)
- K_eff = K − Σ_known/5
- C_cw = e^{−rT}·Black(M, K_eff, √V)/N; K_eff ≤ 0 thì C_cw = e^{−rT}(M − K_eff)/N; không còn giá chưa biết thì C_cw = e^{−rT}·max(−K_eff, 0)/N.

Xấp xỉ lognormal khớp hai moment (Levy). `monte_carlo_price` mô phỏng GBM rủi ro trung tính với biến đối xứng (antithetic), seed cố định 10007, 20.000 cặp, trả giá và sai số chuẩn để đối chiếu. Mô hình trùng `warrantPrice` và `simulateWarrant` của bàn phái sinh phía client (`apps/web/private/derivatives/option-pricing.js`); test so khớp tới 1e−8 VND.

Khi 5 thời điểm dồn về ngày đáo hạn, giá bình quân hội tụ về Black-Scholes; với một thời điểm tại đáo hạn hai mô hình trùng nhau.

## Greeks

Theo mô hình chính, sai phân hữu hạn trung tâm, các biến khác giữ nguyên:

| Greek | Định nghĩa | Đơn vị |
| --- | --- | --- |
| Delta | (C(S+h) − C(S−h))/2h, h = 0,1% S | VND CW trên 1 VND cơ sở |
| Gamma | (C(S+h) − 2C(S) + C(S−h))/h² | trên 1 VND cơ sở |
| Vega | (C(σ+0,001) − C(σ−0,001))/0,002/100 | VND trên 1 điểm % biến động |
| Theta | C sau 1 ngày lịch − C hiện tại; giá chưa biết đến hạn trong ngày đó được chốt bằng S hiện tại | VND mỗi ngày lịch |
| Rho | (C(r+0,0001) − C(r−0,0001))/0,0002/100 | VND trên 1 điểm % lãi suất |

`bs_greeks` cho công thức giải tích Black-Scholes (theta là đạo hàm tức thời chia 365) dùng để kiểm tra. Greeks báo cáo tính ở biến động hàm ý nếu có, không thì ở biến động tham chiếu (`vol_source`).

## Biến động hàm ý

Tìm σ để giá mô hình chính bằng giá đóng cửa gần nhất của CW (`implied_vol_bs` là IV theo Black-Scholes tham chiếu):
1. Kiểm tra: không có giá → `IV_NO_PRICE`; không còn giá đóng cửa chưa biết → `IV_NO_TIME_VALUE`; giá ≤ giá mô hình tại σ = 0,1% (tức giá trị nội tại chiết khấu theo forward của bình quân) → `IV_BELOW_INTRINSIC`; giá ≥ giá tại σ = 500% hoặc ≥ S/N → `IV_ABOVE_UPPER`. Khi có mã lỗi, `vol = null`.
2. Newton từ σ = 0,3 với vega số; dừng khi |C − P| < 1e−7·max(P, 1).
3. Chuyển sang chia đôi trên [0,001; 5] khi vega < 1e−10, bước Newton ra ngoài khoảng hoặc quá 50 vòng. Giá tăng đơn điệu theo σ nên chia đôi luôn hội tụ khi giá nằm trong biên.
4. Kết quả ghi `method` (`newton` hoặc `bisection`) và số vòng.

## So sánh với giá thị trường

Với P là giá CW, S, K, N như trên:
- Nội tại = max(S − K, 0)/N; giá trị thời gian = P − nội tại; moneyness = S/K.
- Hoà vốn = K + P·N (VND/cổ phiếu); premium = (P·N + K − S)/S.
- Gearing = S/(P·N); effective gearing = gearing × delta·N (delta theo cổ phiếu).
- Mispricing = P / giá lý thuyết − 1 (giá lý thuyết ở biến động tham chiếu).

## Ví dụ tính

S = 25.000, K = 24.000, N = 2, σ = 30%, r = 4,5%, còn 90 ngày lịch, 5 giá đóng cửa tại ngày 84..88, P = 1.050:
- Black-Scholes: 1.083,02 VND/CW. Bình quân 5 phiên: 1.060,59 VND/CW (Monte Carlo 1.056,48 ± 4,31).
- Greeks (bình quân): delta 0,3325; gamma 5,02e−5; vega 21,98; theta −4,78; rho 16,97.
- IV bình quân 29,52% (Newton, 3 vòng); IV Black-Scholes 28,54%.
- Premium 4,40%; hoà vốn 26.100; gearing 11,90; effective gearing 7,92.
- Trong cửa sổ: 4 giá đã biết 26.100; 26.300; 25.900; 26.500, S = 26.200, còn 2 ngày tới đáo hạn → 1.100,05 VND/CW. Khi đủ 5 giá (thêm 26.200): S_settle = 26.200, thanh toán (26.200 − 24.000)/2 = 1.100 VND/CW.

## Dữ liệu (`data.py`)

Bảng route vnstock 6.0.2 đọc được cho CW, lấy từ gói cài trong venv của analysis (`vnstock.sources.readers`, `vnstock._core.contract_route`):

| Dữ liệu | Lời gọi | Nguồn đọc được | Cột |
| --- | --- | --- | --- |
| Danh sách CW và điều khoản | `Reference("ssi").warrant.list()` | ssi; dnse chỉ có mã, tên, sàn, ngày niêm yết | `symbol, name, underlying_symbol, exercise_price, conversion_ratio, listing_date, last_trading_date, maturity_date, listed_shares, exchange` |
| Thông tin CW | `Reference("tcbs").warrant(symbol).info()` | tcbs | `symbol, warrant_type, conversion_ratio, listing_date, listed_shares, isin` |
| Nến ngày CW | `Market("ssi").warrant(symbol).ohlcv(start, end, interval="1D")` | ssi, tcbs; DNSE báo "dnse không có asset 'warrant'" | `time, open, high, low, close, volume` |
| Bảng giá CW (có tổ chức phát hành, bid/ask) | `Market("tcbs").warrant.quote(symbols)` | tcbs | |
| Nến ngày cổ phiếu cơ sở | `Market("dnse").equity(symbol).ohlcv(...)` | dnse, fhsc, ssi, tcbs | `time, open, high, low, close, volume` |

- Điều khoản và nến CW dùng SSI FastConnect: cần `SSI_API_KEY` và `SSI_API_SECRET` trong biến môi trường, mạng cho phép `api.ssi.com.vn`; thiếu khoá báo `SSI_CREDENTIAL_MISSING`. Cổ phiếu cơ sở dùng DNSE như phần còn lại của Analysis (`DNSE_API_KEY`, `DNSE_API_SECRET`, `openapi.dnse.com.vn`; thiếu báo `DNSE_CREDENTIAL_MISSING`). TCBS cần phiên OTP nên không dùng.
- Nguồn được chỉ định trong từng lời gọi, không đặt quy tắc nguồn toàn cục.
- vnstock trả giá và `exercise_price` theo nghìn đồng (đơn vị chuẩn của route); `data.py` quy về VND. `attrs["price_unit"]` khác `thousand_vnd`, `dong`, `vnd` thì báo `UNEXPECTED_PRICE_UNIT`.
- Dòng điều khoản thiếu mã cơ sở, giá thực hiện, tỷ lệ chuyển đổi hoặc ngày đáo hạn: `CW_TERMS_MISSING` (danh sách bỏ qua dòng đó). Mã không có trong danh sách: `UNKNOWN_WARRANT`. Không có nến cơ sở: `NO_DATA`. Lỗi khác của nguồn: `PROVIDER_AUTH_FAILED`, `SOURCE_UNSUPPORTED`, `PROVIDER_ERROR`; chưa cài vnstock: `VNSTOCK_NOT_INSTALLED`.
- Dạng số của `conversion_ratio` và cột tổ chức phát hành từ SSI chưa xác nhận bằng lời gọi thật; `parse_ratio` nhận cả số và dạng "N:1", `issuer` lấy khi nguồn có cột `issuer`, không thì null.

Chạy: `python -m app.warrants.run --symbol CFPT2601` (tham số `--rate`, `--vol`, `--holidays`, `--out`) hoặc `python -m app.warrants.run --underlying FPT` để liệt kê CW còn lưu hành.

## API

`api.py`, schema trong `packages/contracts/analysis.openapi.json`. Cả hai route chỉ cho tài khoản gói Pro: đọc gói hiệu lực từ `GET /api/v1/me` của identity bằng token người gọi (`app.futures.access.PlanReader`); gói khác nhận 403 `PLAN_REQUIRED`.

- `GET /api/v1/warrants/{symbol}?rate=&vol=` → `WarrantSummary`. Mã CW dạng `C` + 7 ký tự, sai dạng nhận 404 `UNKNOWN_WARRANT` không trừ quota. Trừ 1 quota `analysis` qua identity trước khi nạp dữ liệu, hoàn lại khi nạp thất bại. Nạp 200 ngày lịch giá cổ phiếu cơ sở và CW. Trả điều khoản, giá CW gần nhất, giá đóng cửa cơ sở, cửa sổ thanh toán và giá đã biết, giá lý thuyết (bình quân, Black-Scholes, Monte Carlo), IV, Greeks, premium/hoà vốn/gearing, và tối đa 120 phiên gần nhất của CW (`bars`, kèm giá đóng cửa cơ sở cùng phiên) và của cổ phiếu cơ sở (`underlying_bars`), chỉ trả cho request đó, không lưu. `vol` mặc định là biến động lịch sử 60 phiên.
- `GET /api/v1/warrants?underlying=` → `WarrantList`: điều khoản các CW chưa qua ngày đáo hạn, sắp theo ngày đáo hạn rồi mã. Không trừ quota.

## Nguồn

- SSC, nội dung chính Thông tư 122/2025/TT-BTC: https://ssc.gov.vn/webcenter/portal/ubck/pages_r/l/chitit?dDocName=APPSSCGOVVN1620162186
- Thông tư 122/2025/TT-BTC (thuvienphapluat): https://thuvienphapluat.vn/van-ban/Chung-khoan/Thong-tu-122-2025-TT-BTC-huong-dan-ve-chung-quyen-co-bao-dam-686234.aspx
- Thông tư 122/2025/TT-BTC (luatnguyen): https://luatnguyen.vn/van-ban-phap-luat/thong-tu-122-2025-tt-btc-cua-bo-tai-chinh-huong-dan-ve-chung-quyen-co-bao-dam-4178.html
- Thông tư 107/2016/TT-BTC (MBS): https://www.mbs.com.vn/media/ct3pl3mh/so-107-tt-2016-btc.pdf
- FPTS, quy định giao dịch CW: https://fpts.com.vn/customer-service/derivative-securities-trading/covered-warrant-trading/trading-regulation
- FPTS, quy chế CW: https://fpts.com.vn/media/5160/quy-che-cw.pdf
- FPTS, tài liệu CW (ví dụ điều chỉnh khi chia cổ tức): https://fpts.com.vn/media/9536/slider-chungquyencobaodam.pdf
- PHS, quy định giao dịch CW trên HOSE: https://www.phs.vn/cn/products/trading-regulation-for-cw-on-secondary-market/15
- ABS, hướng dẫn giao dịch chứng quyền: https://www.abs.vn/wp-content/uploads/2022/11/huong_dan_giao_dich_chung_quyen.pdf
- HOSE, quy chế niêm yết và công bố thông tin CW (MBS đăng): https://mbs.com.vn/files/uploads/2025/04/34_qd-sgdhcm_quy-che-niem-yet-va-cbtt-chung-quyen-co-bao-dam-tai-hsx.pdf
- HOSE qua Vietstock, giá thanh toán CSTB2315: https://vietstock.vn/2024/03/hose-thong-bao-gia-thanh-toan-vao-ngay-dao-han-cua-chung-quyen-co-bao-dam-chung-quyen-cstb2315-4308-1168301.htm
- HOSE qua Vietstock, giá thanh toán CHPG2342: https://vietstock.vn/2024/11/hose-thong-bao-gia-thanh-toan-vao-ngay-dao-han-cua-chung-quyen-co-bao-dam-chung-quyen-chpg2342-4308-1246829.htm
- SSI, kiến thức CW: https://www.ssi.com.vn/khach-hang-ca-nhan/kien-thuc-chung-quyen-co-bao-dam
- VNDIRECT, cách thức giao dịch CW: https://www.vndirect.com.vn/cach-t-huc-giao-dich-chung-quyen-co-bao-dam/
- HSC, giá chứng quyền khi chia cổ tức: https://online.hsc.com.vn/tin-tuc/de-dau-tu-chung-khoan-hieu-qua/gia-chung-quyen-thay-doi-the-nao-khi-chia-co-tuc.html
- Shinhan, bản cáo bạch CW SHB (C.EU.Cash): https://shinhansec.com.vn/api/media/old-uploads/Covered_Warrant_SHB.6M.SSV.C.EU.Cash.26.02.pdf
- Levy (1992), Pricing European average rate currency options, Journal of International Money and Finance 11(5).
