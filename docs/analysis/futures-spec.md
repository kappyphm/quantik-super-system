# Đặc tả phân tích hợp đồng tương lai chỉ số VN30 và VN100

Phạm vi theo [ADR 0013](../decisions/0013-index-futures-analytics.md). Mã nguồn: `services/analysis/app/futures`. Phần tính toán là hàm thuần nhận nến và tham số; `data.py` nạp dữ liệu từ vnstock (nguồn DNSE) vào bộ nhớ cho một lần chạy; không lưu giá.

## Quy cách hợp đồng (`contracts.py`)

| Thông số | VN30 | VN100 |
| --- | --- | --- |
| Tài sản cơ sở | Chỉ số VN30 | Chỉ số VN100 (VN30 và VNMidcap) |
| Tiền tố mã HNX | `41I1` | `41I2` |
| Hệ số nhân | 100.000 VND/điểm | 100.000 VND/điểm |
| Bước giá | 0,1 điểm | 0,1 điểm |
| Biên độ | ±7% giá tham chiếu | ±7% giá tham chiếu |
| Kỳ hạn niêm yết | Tháng hiện tại, tháng kế, tháng cuối hai quý tiếp theo | Như VN30 |
| Ngày giao dịch cuối | Thứ Năm thứ ba của tháng đáo hạn, lùi về ngày giao dịch liền trước nếu là ngày nghỉ | Như VN30 |
| Thanh toán | Tiền mặt, ngày làm việc liền sau ngày giao dịch cuối | Như VN30 |
| Giá thanh toán cuối | Trung bình chỉ số 30 phút cuối ngày giao dịch cuối, loại 3 giá trị cao nhất và 3 thấp nhất của phiên liên tục | Như VN30 |

`ExpiryCalendar` tính ngày giao dịch cuối và bốn kỳ hạn F1M, F2M, F1Q, F2Q đang niêm yết tại một ngày. Ngày nghỉ cố định (1/1, 30/4, 1/5, 2/9) và cuối tuần có sẵn; nghỉ Tết, Giỗ Tổ và ngày nghỉ bù nằm trong `app/futures/market_holidays.json` theo từng năm, mỗi năm có `confirmed` (đã đối chiếu thông báo chính thức của HNX hoặc HOSE) và `source` (ADR 0026). Ngày trong `QUANTIK_MARKET_HOLIDAYS` (cùng biến với Screening) được cộng thêm cho ngày nghỉ đột xuất và không làm năm thành `confirmed`; giá trị sai định dạng bị bỏ qua và ghi log. Ngày thanh toán là ngày giao dịch liền sau ngày giao dịch cuối. Thiếu một ngày nghỉ thì ngày đáo hạn có thể sai: thứ Năm thứ ba 18/04/2024 trùng Giỗ Tổ nên ngày giao dịch cuối là 17/04/2024. Hôm đáo hạn, hợp đồng đáo hạn vẫn là F1M; từ hôm sau F1M chuyển sang tháng kế.

Ví dụ ngày 07/12/2026: F1M 17/12/2026, F2M 21/01/2027, F1Q 18/03/2027, F2Q 17/06/2027.

Hệ số nhân của VN100 có một nguồn công ty chứng khoán ghi 10.000 VND; mẫu hợp đồng HNX và các nguồn khác ghi 100.000 VND. `ContractSpec.multiplier_vnd` là tham số, mặc định 100.000.

## Fair value, basis và cấu trúc kỳ hạn (`pricing.py`)

- Fair value theo cost of carry với cổ tức rời rạc: F* = S·e^(rτ) − Σ Dᵢ·e^(r(τ − tᵢ)), τ = số ngày lịch tới ngày giao dịch cuối / 365, Dᵢ là điểm chỉ số mất đi khi cổ phiếu trong rổ giao dịch không hưởng quyền trước đáo hạn, r là lãi suất phi rủi ro liên tục. Cổ tức sau đáo hạn không tính.
- Basis = F − S, basis % = (F − S)/S, basis năm hoá = (F/S − 1)·365/ngày (không tính khi còn dưới 1 ngày). Mispricing = F − F*; `outside_band` khi |mispricing| vượt chi phí arbitrage khứ hồi (mặc định 0,4% S).
- Carry hàm ý = ln(F/S)·365/ngày, tức lãi suất trừ tỷ suất cổ tức mà giá thị trường đang phản ánh.
- Cấu trúc kỳ hạn sắp theo ngày đáo hạn: `CONTANGO` khi giá tăng đơn điệu, `BACKWARDATION` khi giảm đơn điệu, còn lại `MIXED`; F1M so với S là `PREMIUM`, `DISCOUNT` hoặc `FLAT`. Mỗi cặp kỳ hạn liền nhau có chênh lệch điểm và roll yield năm hoá (F_gần/F_xa − 1)·365/khoảng cách ngày.

Ví dụ: S = 1.350, r = 4%, 30 ngày, không cổ tức: F* = 1.350·e^(0,04·30/365) ≈ 1.354,44. Với F = 1.355: basis 5 điểm, basis năm hoá ≈ 4,51%, mispricing ≈ 0,56 điểm, trong dải 5,4 điểm.

## Xu hướng ngày (`signals.py`)

Bối cảnh thị trường chưa kiểm định, không phải tín hiệu giao dịch (ADR 0017).

Chuỗi F1M đổi hợp đồng mỗi tháng nên giá hai hợp đồng không so được với nhau. Lợi suất ngày chỉ tính trong cùng một hợp đồng: close/close hôm trước; ngày đầu của hợp đồng mới tính close/open. Chuỗi điều chỉnh là tích luỹ các lợi suất này. Khoảng chênh giữa hai hợp đồng không bao giờ thành biến động giá. True range ngày đầu hợp đồng mới chỉ dùng high − low.

Ba phiếu, mỗi phiếu +1 hoặc −1, tính trên chuỗi điều chỉnh tại giá đóng cửa:

| Phiếu | Quy tắc mặc định |
| --- | --- |
| EMA | EMA 20 trên EMA 50 |
| Breakout | Đóng cửa vượt cao nhất 20 phiên trước thì +1, thủng thấp nhất 20 phiên thì −1, giữ trạng thái đến khi có breakout ngược; trong thị trường đi ngang phiếu này có thể giữ hướng cũ nhiều tháng |
| Động lượng | Đóng cửa so với 10 phiên trước |

Trung bình ba phiếu đạt ±2/3 trở lên thì có hướng, dưới mức đó đứng ngoài (`NO_AGREEMENT`). Biến động thực hiện 20 phiên năm hoá vượt 45% thì đứng ngoài (`VOLATILITY_TOO_HIGH`). Tín hiệu đầu tiên có sau 50 phiên. Mọi quy tắc so giá trong cùng chuỗi nên tín hiệu tại một ngày không đổi khi có thêm nến sau ngày đó.

## Ký quỹ, chi phí và khối lượng (`risk.py`)

| Tham số | Mặc định | Ghi chú |
| --- | --- | --- |
| Tỷ lệ ký quỹ ban đầu | 17% giá trị danh nghĩa | Mức VSDC, điều chỉnh định kỳ. Công ty chứng khoán thường thu cao hơn (khoảng 20–21,25%), nên khối lượng gợi ý theo 17% thấp hơn số tiền mặt người dùng thực cần |
| Phí HNX | 2.700 VND/hợp đồng/chiều | |
| Phí quản lý vị thế VSDC | 2.550 VND/hợp đồng/đêm | |
| Phí môi giới | 0 | Theo công ty chứng khoán |
| Thuế | 0,1% giá trị chuyển nhượng mỗi lần mua hoặc bán | Giá trị chuyển nhượng = danh nghĩa × tỷ lệ ký quỹ ban đầu / 2 |
| Trượt giá | 1 bước giá/chiều | |

Khối lượng một lệnh là số nhỏ hơn giữa ngân sách rủi ro và ngân sách ký quỹ, tối đa 500 hợp đồng:
- theo rủi ro: ⌊vốn × 1% / (2 × ATR14 × 100.000)⌋;
- theo ký quỹ: ⌊vốn × 50% / ký quỹ một hợp đồng⌋.

Kèm đòn bẩy (danh nghĩa/vốn) và mức lỗ trên ký quỹ khi chỉ số đi 1% (1%/tỷ lệ ký quỹ, ≈ 5,9% với 17%).

Ví dụ: 1 hợp đồng VN30 ở 1.350: danh nghĩa 135.000.000, ký quỹ 22.950.000, giá trị chuyển nhượng 11.475.000, chi phí một chiều 2.700 + 11.475 + 10.000 = 24.175 VND. Vốn 1 tỷ, ATR 15 điểm: dừng lỗ 30 điểm = 3.000.000 VND/hợp đồng, ngân sách rủi ro 10.000.000, được 3 hợp đồng.

## Backtest (`backtest.py`)

- Tín hiệu đọc tại giá đóng cửa ngày t, khớp tại giá mở cửa ngày t+1.
- Vị thế giữ cố định số hợp đồng đến khi tín hiệu đổi hướng; đổi hướng thì đóng rồi mở theo khối lượng tính lại.
- Ngày cuối của một hợp đồng: đóng vị thế tại giá đóng cửa, dùng làm xấp xỉ giá thanh toán cuối. Mở lại ở giá mở cửa đầu tiên của hợp đồng mới nếu tín hiệu còn.
- Mỗi chiều trừ phí, thuế và trượt giá; mỗi đêm giữ vị thế trừ phí VSDC.
- Kết quả: danh sách giao dịch (điểm và VND ròng), lãi lỗ gộp và ròng, tổng chi phí, tỷ lệ thắng, drawdown lớn nhất, Sharpe năm hoá từ lợi suất vốn ngày (từ 20 phiên), tỷ lệ phiên có vị thế, cờ `insufficient_trades` khi dưới 10 giao dịch.

Dữ liệu đầu vào là chuỗi nến ngày của hợp đồng gần nhất, mỗi nến mang mã hợp đồng. Kết quả trên dữ liệu tổng hợp chỉ xác nhận hành vi phần mềm; hiệu quả của tín hiệu phải đo trên lịch sử thật của VN30F và VN100F.

## Chiến lược trong phiên (`orb.py`, `strategies.py`)

Chạy trên nến 5 phút liên tục (09:00–11:25, 13:00–14:25, nhãn theo giờ mở nến) của hợp đồng tháng gần nhất VN30F. Tín hiệu đọc ở giá đóng nến, khớp ở giá mở nến kế tiếp; một lệnh mỗi phiên cho mỗi chân; không vào sau 14:15; đóng ở giá đóng nến 14:25, không giữ qua ATC. Chi phí mỗi chiều 0,057 điểm phí và 1 bước giá trượt; 1 điểm = 100.000 VND một hợp đồng. Phiên đã kết thúc có dưới 40 nến (thiếu dữ liệu) không giao dịch.

| Chiến lược | Trạng thái | Quy tắc |
| --- | --- | --- |
| `orb15` | Tham chiếu | Biên H, L = cao nhất, thấp nhất của nến 09:00, 09:05, 09:10. Đóng trên H thì Long, dưới L thì Short. Thoát khi giá đóng quay qua cạnh đối diện |
| `orb15_atr_trail` | Chưa kiểm định | Như ORB15, cắt lỗ dời: Long thoát khi giá đóng < đỉnh cao nhất từ lúc vào − D, D = 1,0 × ATR5 × √12; ATR5 là true range trung bình của nến 5 phút trong 14 phiên trước. 14 phiên đầu không có ATR thì không giao dịch |
| `orb15_atr_trail_sized` | Chưa kiểm định | Như trên, số hợp đồng = min(trung vị độ rộng biên của 60 phiên trước / độ rộng biên hôm nay, 2); dưới 20 độ rộng trong cửa sổ thì 1 |
| `orb15_afternoon_addon` | Chưa kiểm định | ORB15 cộng chân chiều (biên 13:00, 13:05, 13:10, cùng quy tắc). Chân chiều bỏ qua khi lệnh sáng đang mở lúc chân chiều vào; khi chân chiều đã vào trước, không nhận phá biên buổi sáng sau đó |

Lãi lỗ một lệnh: hướng × (giá ra − giá vào) − 0,314 điểm. Trạng thái trong phiên: `forming_range`, `waiting`, `long`, `short`, `exited`, `no_trade`; `entry_price` null khi đang chờ khớp ở nến kế tiếp. Sức khoẻ edge tính trên lệnh của 250 phiên gần nhất: `paused` khi t Newey-West (lag 5) < 1 và kỳ vọng < 0,3 điểm/lệnh, `insufficient_data` dưới 30 lệnh. Trạng thái trong phiên làm mới qua `GET /api/v1/futures/VN30/intraday` (gói Pro, không trừ quota, ADR 0019), kết quả dùng chung và giữ tối đa 60 giây; desk gọi lại mỗi phút trong giờ giao dịch. Nghiên cứu cho thấy edge của họ ORB còn khi khớp trễ 5 phút. Số liệu kiểm định cố định của từng chiến lược nằm trong `evidence` (giai đoạn phát triển trước 2024-07-01, ngoài mẫu từ 2024-07-01).

## Dữ liệu và chạy thật (`data.py`, `run.py`)

- Nến ngày lấy bằng `vnstock.Market().futures("VN30F1M" | "VN100F1M").ohlcv(...)` và chỉ số bằng `Market().index("VN30" | "VN100")`, nguồn DNSE. Chuỗi F1M là hợp đồng gần nhất của từng phiên; mỗi nến được gắn hợp đồng theo lịch đáo hạn (ví dụ `41I1-2026-12`, chuyển sang `41I1-2027-01` từ 18/12/2026). Giá phải mang đơn vị điểm chỉ số, khác thì báo `UNEXPECTED_PRICE_UNIT`.
- DNSE ký HMAC từng request nên `DNSE_API_KEY` và `DNSE_API_SECRET` phải có trong biến môi trường của tiến trình; thiếu thì báo `DNSE_CREDENTIAL_MISSING`. Mạng phải cho phép `openapi.dnse.com.vn`.
- Nến 5 phút lấy bằng `Market().futures("VN30F1M").ohlcv(interval="5m")` cho khoảng 400 ngày gần nhất, giờ không kèm múi giờ hiểu là giờ Việt Nam.
- Chạy: `python -m app.futures.run --underlying VN30 --start 2023-01-01` (hoặc `VN100`, có từ 10/10/2025). In tóm tắt gồm hợp đồng gần nhất, basis so với chỉ số, ATR, biến động, tín hiệu hôm nay, khối lượng gợi ý, kết quả backtest và 10 giao dịch gần nhất. Các tham số `--capital`, `--rate`, `--margin`, `--holidays`, `--out`.

## API

`GET /api/v1/futures/{underlying}/expiries` (`expiries.py`, schema `FuturesExpiries`) trả lịch bốn kỳ hạn F1M, F2M, F1Q, F2Q: tháng đáo hạn, ngày giao dịch cuối, ngày thanh toán, số ngày và số phiên còn lại, trạng thái `TRADING`, `LAST_TRADING_DAY` (ngày giao dịch cuối, trước 14:45 giờ Việt Nam) hoặc `CLOSED_PENDING_SETTLEMENT` (từ 14:45), và `holidays_confirmed`; `calendar_status` là `UNCONFIRMED` khi có kỳ hạn rơi vào năm chưa xác nhận lịch nghỉ. Tham số `as_of` tuỳ chọn (ISO, giờ Việt Nam khi không có múi giờ). Chỉ gói Pro, không trừ quota, không dùng dữ liệu giá (ADR 0026). Desk hiển thị bảng "Lịch đáo hạn" từ endpoint này và lấy số ngày còn lại của F1M trên thẻ giá từ đây.

`GET /api/v1/futures/{underlying}` (`api.py`), schema `FuturesSummary` trong `packages/contracts/analysis.openapi.json`. Chỉ tài khoản gói Pro được dùng: route đọc gói hiệu lực từ `GET /api/v1/me` của identity bằng chính token người gọi, gói khác nhận 403 `PLAN_REQUIRED` và không bị trừ quota (`access.py`). Sau đó trừ 1 quota `analysis` qua identity trước khi nạp dữ liệu và hoàn lại khi không tạo được kết quả vì bất kỳ lỗi nào (lỗi nguồn trả mã của nguồn, lỗi khác trả 503 `FUTURES_UNAVAILABLE`). Ngày cuối là ngày hiện tại theo giờ Asia/Ho_Chi_Minh. Kết quả giữ trong bộ nhớ tiến trình `QUANTIK_FUTURES_CACHE_TTL_SECONDS` (mặc định 20 phút) theo underlying, khoảng ngày và vốn; request trùng trong lúc đang tính chờ kết quả của request đầu, cache hit vẫn trừ quota như phân tích. Mọi lượt gọi vnstock đi qua bộ giới hạn tốc độ provider dùng chung của Analysis. `start` mặc định 3 năm trước, tối đa 10 năm; `capital` mặc định 1 tỷ VND. Trả cùng nội dung với `run.py`, không kèm đường vốn, kèm `intraday`: thư viện chiến lược trong phiên với trạng thái hôm nay, sức khoẻ edge, backtest khoảng 400 ngày, 10 lệnh gần nhất và số liệu kiểm định (null với VN100; lỗi nến 5 phút trả mã lỗi trong `intraday.error` mà không làm hỏng phần còn lại), kèm `bars`: tối đa 250 phiên gần nhất (OHLCV hợp đồng tháng gần nhất và giá đóng cửa chỉ số) chỉ trả cho request đó, không ghi xuống đĩa hay cơ sở dữ liệu. API chỉ trả hợp đồng tháng gần nhất (F1M): `term_structure` và `implied_carry` chưa được gọi trên đường live, nên chế độ xem đường cong kỳ hạn của desk chưa có dữ liệu thật.

## Nguồn

- HNX, sản phẩm giao dịch: https://hnx.vn/vi-vn/huong-dan/chi-tiet-thu-tuc-36-65.html
- VNDIRECT, HĐTL chỉ số VN100: https://www.vndirect.com.vn/hop-dong-tuong-lai-chi-so-vn100/
- VnEconomy, HĐTL VN100: https://vneconomy.vn/hop-dong-tuong-lai-vn100-buoc-tien-moi-cua-thi-truong-phai-sinh-viet-nam.htm
- Vietstock, mã 41I2G8000 (VN100 tháng 08/2026): https://finance.vietstock.vn/chung-khoan-phai-sinh/41I2G8000/hdtl-tong-quan.htm
- Vietstock, mã 41I1G9000 (VN30 tháng 09/2026): https://finance.vietstock.vn/chung-khoan-phai-sinh/41I1G9000/hdtl-tong-quan.htm
- 24hMoney, giới hạn vị thế VN100: https://24hmoney.vn/news/cong-bo-gioi-han-vi-the-nam-giu-hop-dong-tuong-lai-vn100-cao-nhat-20-000-hop-dong-tai-khoan-c1a2486847.html
- VnEconomy, cách tính giá thanh toán đáo hạn: https://vneconomy.vn/tu-16-6-se-ap-dung-cach-tinh-gia-thanh-toan-dao-han-moi-cho-hop-dong-tuong-lai-chi-so-vn30.htm
- luatvietnam.vn, thuế phái sinh từ 01/7/2026: https://luatvietnam.vn/tin-van-ban-moi/tu-01-7-2026-thue-tncn-voi-chuyen-nhuong-chung-khoan-phai-sinh-la-01-moi-lan-chuyen-nhuong-186-110281-article.html
- VSDC, tin thị trường phái sinh (ký quỹ): https://vsdc.vn/vi/tin-thi-truong-phai-sinh
