# derivatives — thư viện định giá phái sinh Việt Nam

Thư viện thuần Python (numpy/scipy/pandas). Không lưu trữ dữ liệu giá, không gọi mạng: mọi hàm nhận giá/lãi suất/cổ tức làm đầu vào và trả kết quả.

## Mô-đun

| Mô-đun | Nội dung |
|---|---|
| `rules.py` | Luật thị trường dạng dataclass cấu hình (`FuturesSpec`, `WarrantSpec`, `CalendarRules`), `VN30F`, `VN100F`, trần/sàn futures và CW, làm tròn theo tick |
| `calendar.py` | `TradingCalendar` (ngày nghỉ truyền vào), thứ Năm thứ 3, dời ngày đáo hạn khi nghỉ, đếm ngày giao dịch, ngày cuộn, year fraction ACT/365 |
| `curves.py` | `RateCurve` (phẳng hoặc nội suy tuyến tính theo lãi zero liên tục, ngoại suy phẳng), `DividendSchedule` (cổ tức rời rạc quy ra điểm chỉ số, PV/FV, tỷ suất tương đương) |
| `futures.py` | Biên giá trị hợp lý không arbitrage (`fair_value_band`: phí, thuế, trượt giá, chênh lãi vay/gửi, cổ tức) và cờ basis ngoài band (`basis_band_check`); cost-of-carry `F = (S − PV(div))·e^{rT}`, basis, mispricing, implied carry (Brent, có cổ tức rời rạc), implied dividend, spread lịch, lịch cuộn, P&L điểm/VND, ký quỹ, phí VSDC theo đêm, biên độ, giá thanh toán cuối |
| `vanilla.py` | Black-Scholes-Merton (tỷ suất cổ tức) và Black-76; Greeks giải tích (delta, gamma, vega, theta, rho, vanna, vomma, charm); IV bằng Brent với kiểm tra biên không arbitrage (`PriceBoundsError`); put-call parity |
| `jumps.py` | Merton jump-diffusion, chuỗi Poisson cắt khi cả khối lượng Poisson và khối lượng đã nghiêng theo số đo forward đạt `1 − tol` |
| `warrants.py` | CW thanh toán theo trung bình giá đóng cửa CKCS 5 phiên: moment matching (Levy/Turnbull-Wakeman) có fixing đã biết; Monte Carlo antithetic + control variate hình học với sai số chuẩn; chia theo tỷ lệ chuyển đổi; Greeks sai phân hữu hạn dùng chung số ngẫu nhiên; IV của CW; điểm hoà vốn; độ đắt/rẻ; điều chỉnh quyền lợi khi cổ tức |
| `volsurface.py` | Mặt cong SVI raw fit từ IV các CW cùng CKCS: ràng buộc butterfly (Durrleman g(k) ≥ 0, w_min ≥ 0) và calendar (phạt khi tổng phương sai giảm theo kỳ hạn); nội suy tuyến tính tổng phương sai theo T; `check()` báo vi phạm; `warrants` nhận `VolSurface` thay cho vol |
| `cw_screen.py` | `screen_cw(listings, ctx)`: premium, đòn bẩy, đòn bẩy hiệu dụng (delta·S/(P·ratio), delta trên 1 cổ phiếu), điểm hoà vốn, IV và percentile so với mẫu vol lịch sử/GARCH truyền vào (đắt/rẻ), ngày còn lại, xác suất ITM rủi ro trung tính |
| `scenarios.py` | Ma trận P&L spot × vol × thời gian cho danh mục futures + CW + vanilla; delta tiền mặt; tỷ lệ hedge bằng futures |
| `strategies/orb.py` | ORB15/ORB30 trên nến 5 phút: stop cạnh đối diện, đóng trước ATC, chi phí theo `FuturesSpec` |
| `strategies/walkforward.py` | Walk-forward chọn biến thể ORB15/30 × stop opposite/mid theo Sharpe train; báo cáo OOS gộp, NW t, max drawdown trên ký quỹ, DSR theo số trial; chính sách ngày đáo hạn/cuộn (`SpecialDayPolicy`) |
| `strategies/stats.py` | Sharpe, Newey-West t, stationary bootstrap CI, Deflated Sharpe, max drawdown trên ký quỹ |

## Quy ước

- Thời gian là năm ACT/365; lãi suất và tỷ suất cổ tức liên tục; lãi suất và cổ tức luôn là đầu vào.
- Greeks thô: vega theo 1,00 vol, theta theo năm, rho theo 1,00 lãi suất; `Greeks.scaled()` đổi sang vega theo điểm vol, theta theo ngày, rho theo 1%.
- Giá CW luôn là giá của một CW (đã chia tỷ lệ chuyển đổi n:1).
- Cổ tức chỉ số tính bằng điểm chỉ số, đặt theo ngày giao dịch không hưởng quyền.
- Nến ORB: `DatetimeIndex` giờ địa phương, nhãn là giờ bắt đầu nến, cột `open/high/low/close`; ngày thiếu nến khoảng mở cửa bị bỏ qua.
- Chi phí mặc định: 5.700 đ/hợp đồng/chiều, trượt giá 1 tick/chiều (0,314 điểm khứ hồi), VSDC 2.550 đ/hợp đồng/đêm lịch.

- Cổ tức rời rạc của CKCS trong CW theo escrowed dividend (`dividends=[(t, VND/cổ phiếu)]`): S_t = X_t + PV_t(cổ tức chưa trả đến đáo hạn), X_t là GBM; áp dụng cho moment matching, Monte Carlo, Greeks, IV và xác suất ITM. Cổ tức quá khứ hoặc sau đáo hạn bị bỏ qua.
- ORB là chiến lược trong ngày nên không áp phí VSDC qua đêm; ngày đáo hạn mặc định bị bỏ qua trong walk-forward (cấu hình `SpecialDayPolicy`).

## Giả định thị trường chưa xác minh

Tất cả giá trị trong `rules.py` chưa được đối chiếu với văn bản gốc (HNX, VSDC, UBCKNN, HOSE) và là cấu hình, không viết cứng trong công thức:

- VN30F: hệ số nhân 100.000 đ/điểm, bước giá 0,1 điểm, đáo hạn thứ Năm thứ 3, biên độ ±7%.
- Ký quỹ ban đầu: nguồn mâu thuẫn giữa 13% và 17%; mặc định 17%. Nghiên cứu backtest dùng 20%.
- Giá thanh toán cuối cùng: `CLOSE` hoặc `AVG_LAST_30M`; mặc định `AVG_LAST_30M` theo nguồn mới hơn.
- Ngày đáo hạn trùng ngày nghỉ: mặc định dời về ngày giao dịch liền trước (`holiday_shift`).
- Phiên cuộn hợp đồng: phiên giao dịch kế tiếp sau ngày đáo hạn.
- VN100F: giả định giống VN30F.
- CW: thanh toán tiền mặt, kiểu châu Âu, giá thanh toán là bình quân giá đóng cửa CKCS 5 phiên liền trước ngày đáo hạn, bước giá 10 đ, sàn tối thiểu 10 đ, trần/sàn CW = tham chiếu CW ± (trần/sàn CKCS − tham chiếu CKCS)/n (trần làm tròn xuống, sàn làm tròn lên).
- `ArbitrageCosts`: phí môi giới 0,15%, thuế bán 0,1%, trượt giá 0,05%, lãi vay 8%, lãi gửi 4%, phí vay cổ phiếu 0 (đều là giá trị minh hoạ). Bán khống rổ cổ phiếu tại Việt Nam hạn chế thực tế nên cận dưới chỉ là cận lý thuyết.
- Phí giao dịch 5.700 đ/chiều và phí VSDC 2.550 đ/đêm lấy từ quy ước nghiên cứu nội bộ.
- Quyền chọn chỉ số VN30 chưa niêm yết (dự kiến 2027): chỉ hỗ trợ vanilla generic, không có thông số hợp đồng.

## Giới hạn hiện tại

- Fit SVI dùng bình phương tối thiểu có phạt (không phải bài toán tối ưu có ràng buộc cứng); `SviSlice.butterfly_free` và `VolSurface.check()` kiểm tra lại sau khi fit. Kỳ hạn ít điểm (3-4) cố định m=0, σ=0,1; ít hơn 3 điểm bị bỏ.
- Vol từ mặt cong được giải một lần tại (strike, T) rồi dùng như một số (sticky-strike) cho Greeks.
- Xác suất ITM dùng khớp lognormal cho trung bình fixing.
- Walk-forward chỉ thử 4 biến thể; DSR dùng số biến thể làm số trial (không đếm các thử nghiệm ngoài thư viện).
- Moment matching là xấp xỉ lognormal; sai số so với Monte Carlo nhỏ nhưng không bằng 0.
- Monte Carlo một fixing hoặc payoff hiếm (không đường nào có giá trị) trả sai số chuẩn 0.
- Greeks CW dùng sai phân hữu hạn; theta là sai phân một ngày.
- Mô hình CW dùng GBM với một biến động hằng số; không có smile/skew hay cổ tức rời rạc cho CKCS (điều chỉnh cổ tức đi qua `adjust_for_dividend` với thông số do tổ chức phát hành công bố).
- Kịch bản CW dịch fixing đến hạn về t = 0 tại giá spot kịch bản (xấp xỉ).
- ORB không mô phỏng khớp lệnh trong nến, phiên ATC, hay ngày đáo hạn/cuộn hợp đồng; chỉ tính chi phí theo spec.

## Kiểm thử

```
cd services/analysis
uv run pytest tests/derivatives -q
uv run ruff check src/quantik_analysis/derivatives tests/derivatives
```
