// Method cards for the futures strategy library (TermDefinition fields). Source: research/2026-12-futures-committee.
const futuresStrategyCards = [
 {
  "id": "orb15",
  "en": "Opening Range Breakout 15 min (ORB15)",
  "vi": "Phá vỡ biên độ 15 phút đầu phiên",
  "short": "Lấy cao/thấp của 3 nến 5 phút đầu phiên (09:00-09:15). Nến 5 phút đóng trên đỉnh thì mua, dưới đáy thì bán, khớp ở giá mở nến kế tiếp; đóng cửa về phía biên đối diện thì thoát; đóng hết lúc 14:25. Đây là quy tắc tham chiếu, chưa qua đủ năm cổng kiểm định.",
  "formulaLatex": "pos_t=\\begin{cases}+1 & C_t>H_{OR}\\\\-1 & C_t<L_{OR}\\end{cases},\\; H_{OR}=\\max_{09:00..09:10}H,\\; L_{OR}=\\min_{09:00..09:10}L",
  "variables": [
   {
    "symbol": "H_{OR},L_{OR}",
    "vi": "đỉnh/đáy 15 phút đầu"
   },
   {
    "symbol": "C_t",
    "vi": "giá đóng nến 5 phút t"
   },
   {
    "symbol": "pos_t",
    "vi": "vị thế"
   }
  ],
  "example": "OR 1.250,0-1.256,0. Nến 09:35 đóng 1.256,8 > 1.256,0 → mua ở giá mở nến 09:40. Nến 10:50 đóng 1.249,5 < 1.250,0 → thoát ở giá mở nến 10:55.",
  "conditions": "Phiên có đủ dữ liệu 15 phút đầu; mỗi phiên tối đa một lệnh; không vào lệnh sau 14:15; không giao dịch ATC.",
  "usage": "Dùng làm mốc so sánh cho mọi biến thể ORB. Người dùng tự đặt lệnh: holdout trễ 5 phút + trượt 2 tick còn Sharpe 1,12.",
  "limitations": "Không suy ra quy tắc này đã được kiểm định: DSR với 88 phép thử ≈ 0 và việc chọn 15 hay 30 phút không ổn định trên DEV (PBO 0,475). Không suy ra lợi nhuận đều: nửa cuối 2024 Sharpe 0,30. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "số nến OR",
    "value": "3 (15 phút)"
   },
   {
    "name": "vào lệnh muộn nhất",
    "value": "14:15"
   },
   {
    "name": "đóng vị thế",
    "value": "14:25"
   }
  ],
  "status": "reference",
  "evidence": {
   "dev_sharpe": 1.78,
   "dev_nw_t": 4.37,
   "holdout_sharpe": 1.58,
   "holdout_nw_t": 2.52,
   "dsr": 0.0,
   "pbo": 0.475,
   "latency5_2tick_sharpe": 1.4
  },
  "sources": [
   "Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
   "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"
  ],
  "kind": "strategy"
 },
 {
  "id": "orb30",
  "en": "Opening Range Breakout 30 min (ORB30)",
  "vi": "Phá vỡ biên độ 30 phút đầu phiên",
  "short": "Giống ORB15 nhưng biên độ lấy từ 6 nến 5 phút đầu (09:00-09:30). Bị loại: kém ORB15 rõ rệt trên holdout.",
  "formulaLatex": "H_{OR}=\\max_{09:00..09:25}H,\\; L_{OR}=\\min_{09:00..09:25}L",
  "variables": [
   {
    "symbol": "H_{OR},L_{OR}",
    "vi": "đỉnh/đáy 30 phút đầu"
   }
  ],
  "example": "OR 09:00-09:30 là 1.248-1.258; nến 10:05 đóng 1.258,6 → mua ở giá mở 10:10.",
  "conditions": "Như ORB15.",
  "usage": "Chỉ dùng để giải thích rằng độ dài biên độ là một tham số dễ bị chọn quá khớp.",
  "limitations": "Không suy ra ORB30 thay được ORB15: trên holdout nó kém ORB15 176 điểm/năm (t −2,49). Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "số nến OR",
    "value": "6 (30 phút)"
   }
  ],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": 1.97,
   "dev_nw_t": 4.64,
   "holdout_sharpe": 0.76,
   "holdout_nw_t": 1.31,
   "dsr": 0.001,
   "pbo": 0.475,
   "latency5_2tick_sharpe": 1.38
  },
  "sources": [
   "Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
   "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"
  ],
  "kind": "strategy"
 },
 {
  "id": "noise_area_30",
  "en": "Noise-area intraday momentum (30-min checks, VWAP stop)",
  "vi": "Động lượng vượt vùng nhiễu (kiểm tra 30 phút, dừng theo VWAP)",
  "short": "Vùng nhiễu của từng khung giờ là trung bình |giá/giá mở − 1| của 14 phiên trước, nhân với giá mở/giá đóng hôm trước. Mỗi mốc 30 phút: đóng trên biên trên thì mua, dưới biên dưới thì bán; thoát khi giá cắt lại biên hoặc VWAP. Bị loại vì sụp trên holdout.",
  "formulaLatex": "UB_t=\\max(O,PC)(1+\\sigma_t),\\;LB_t=\\min(O,PC)(1-\\sigma_t),\\;\\sigma_t=\\tfrac{1}{14}\\sum_{d=1}^{14}|C_{t,d}/O_d-1|",
  "variables": [
   {
    "symbol": "O",
    "vi": "giá mở 09:00"
   },
   {
    "symbol": "PC",
    "vi": "giá đóng phiên trước"
   },
   {
    "symbol": "\\sigma_t",
    "vi": "biên nhiễu theo khung giờ"
   },
   {
    "symbol": "VWAP",
    "vi": "giá trung bình theo khối lượng"
   }
  ],
  "example": "O = PC = 1.250, σ_10:00 = 0,4% → UB 1.255,0; nến 10:25 đóng 1.255,6 → mua ở 10:30.",
  "conditions": "Chỉ quyết định ở các mốc :00/:30; không vào lệnh sau 14:15.",
  "usage": "Tài liệu học: ví dụ về quy tắc tốt trên DEV (Sharpe 2,0) nhưng không giữ được ngoài mẫu.",
  "limitations": "Không suy ra động lượng vượt vùng nhiễu có hiệu quả trên VN30F: holdout Sharpe 0,16; trễ 5 phút + 2 tick còn −0,44. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "lookback",
    "value": "14 phiên"
   },
   {
    "name": "check",
    "value": "30 phút"
   },
   {
    "name": "VWAP stop",
    "value": "có"
   }
  ],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": 1.99,
   "dev_nw_t": 5.19,
   "holdout_sharpe": 0.16,
   "holdout_nw_t": 0.29,
   "dsr": 0.001,
   "pbo": 0.286,
   "latency5_2tick_sharpe": 1.45
  },
  "sources": [
   "Zarattini, Aziz, Barbon (2024), Beat the Market: An Effective Intraday Momentum Strategy for SPY, SSRN 4824172"
  ],
  "kind": "strategy"
 },
 {
  "id": "orb15_nr4",
  "en": "ORB15 after NR4 day",
  "vi": "ORB15 sau phiên biên độ hẹp nhất 4 phiên (NR4)",
  "short": "Chỉ chạy ORB15 khi biên độ cao-thấp của phiên hôm trước là nhỏ nhất trong 4 phiên gần nhất. Giao dịch khoảng 29% số phiên. Bị loại vì không giữ được ngoài mẫu.",
  "formulaLatex": "NR4_d=\\mathbb{1}\\{R_{d-1}\\le\\min(R_{d-4},\\dots,R_{d-1})\\},\\;R=H_{phien}-L_{phien}",
  "variables": [
   {
    "symbol": "R_d",
    "vi": "biên độ cả phiên d"
   }
  ],
  "example": "Biên độ 4 phiên: 22, 18, 25, 15 điểm → phiên trước hẹp nhất → hôm nay chạy ORB15.",
  "conditions": "Như ORB15, thêm điều kiện NR4.",
  "usage": "Tài liệu học về bộ lọc ngày: tốt nhất trong 12 bộ lọc trên DEV nhưng là kết quả chọn lọc.",
  "limitations": "Không suy ra biên độ hẹp hôm trước báo trước xu hướng hôm nay: holdout Sharpe 0,69 (t 1,08); trễ 5 phút + 2 tick ≈ 0. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "n",
    "value": "4 phiên"
   }
  ],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": 1.97,
   "dev_nw_t": 4.91,
   "holdout_sharpe": 0.69,
   "holdout_nw_t": 1.08,
   "dsr": 0.0,
   "pbo": 0.258,
   "latency5_2tick_sharpe": 1.81
  },
  "sources": [
   "Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
   "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"
  ],
  "kind": "strategy"
 },
 {
  "id": "mim_1400",
  "en": "Market intraday momentum 14:00-14:25",
  "vi": "Động lượng cuối phiên 14:00-14:25",
  "short": "Lấy dấu của lợi suất từ giá đóng phiên trước đến 14:00, giữ cùng chiều từ 14:00 đến 14:25, chỉ khi |lợi suất| lớn hơn trung vị 60 phiên. Bị loại.",
  "formulaLatex": "r=C_{13:55}/PC-1,\\; pos=\\operatorname{sign}(r)\\cdot\\mathbb{1}\\{|r|>\\mathrm{med}_{60}|r|\\}",
  "variables": [
   {
    "symbol": "PC",
    "vi": "giá đóng phiên trước"
   },
   {
    "symbol": "r",
    "vi": "lợi suất đến 14:00"
   }
  ],
  "example": "PC 1.250, C_13:55 1.262 → r = +0,96% > trung vị 0,6% → mua 14:00, bán 14:25.",
  "conditions": "Không giao dịch phiên đáo hạn chuyển kỳ.",
  "usage": "Tài liệu học: hiệu ứng có trên thị trường quốc tế nhưng yếu ở VN30F.",
  "limitations": "Không suy ra chiều giá buổi sáng/chiều quyết định 25 phút cuối: holdout Sharpe 0,41; trễ 5 phút + 2 tick < 1 ngay trên DEV. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "ngưỡng",
    "value": "trung vị 60 phiên"
   }
  ],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": 1.3,
   "dev_nw_t": 3.16,
   "holdout_sharpe": 0.41,
   "holdout_nw_t": 0.7,
   "dsr": 0.0,
   "pbo": 0.227,
   "latency5_2tick_sharpe": 0.97
  },
  "sources": [
   "Gao, Han, Li, Zhou (2018), Market intraday momentum, JFE 129(2)",
   "Baltussen, Da, Lammers, Martens (2021), Hedging demand and market intraday momentum, JFE 142(1)"
  ],
  "kind": "strategy"
 },
 {
  "id": "orb15_pm_addon",
  "en": "ORB15 plus afternoon ORB add-on",
  "vi": "ORB15 kèm lệnh phá vỡ biên độ đầu phiên chiều",
  "short": "ORB15 buổi sáng, cộng thêm một lệnh ORB trên biên độ 13:00-13:15 nếu lệnh sáng không có hoặc đã thoát trước khi lệnh chiều khớp. Chưa kiểm định.",
  "formulaLatex": "H^{PM}_{OR}=\\max_{13:00..13:10}H,\\;L^{PM}_{OR}=\\min_{13:00..13:10}L",
  "variables": [
   {
    "symbol": "H^{PM}_{OR},L^{PM}_{OR}",
    "vi": "đỉnh/đáy 15 phút đầu phiên chiều"
   }
  ],
  "example": "Lệnh sáng thoát lúc 10:55. Biên chiều 1.260-1.264; nến 13:30 đóng 1.264,7 → mua ở 13:35, đóng 14:25.",
  "conditions": "Lệnh chiều chỉ khi không đang giữ lệnh ORB15 buổi sáng.",
  "usage": "Thư viện chưa kiểm định. Trên holdout tốt hơn ORB15 63 điểm/năm nhưng không có ý nghĩa thống kê (t 1,02).",
  "limitations": "Không suy ra lệnh chiều là lợi thế độc lập: riêng lệnh chiều có holdout Sharpe 0,60. DSR ≈ 0. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "biên chiều",
    "value": "13:00-13:15"
   }
  ],
  "status": "experimental",
  "evidence": {
   "dev_sharpe": 1.99,
   "dev_nw_t": 4.88,
   "holdout_sharpe": 1.7,
   "holdout_nw_t": 2.74,
   "dsr": 0.001,
   "pbo": 0.005,
   "latency5_2tick_sharpe": 1.6
  },
  "sources": [
   "Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
   "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"
  ],
  "kind": "strategy"
 },
 {
  "id": "orb15_atr_trail_orw",
  "en": "ORB15 with ATR trailing stop and inverse opening-range sizing",
  "vi": "ORB15 dừng lỗ trượt theo ATR, khối lượng nghịch với biên độ mở cửa",
  "short": "Vào lệnh như ORB15. Thoát khi giá đóng 5 phút cách mức tốt nhất từ lúc vào hơn D = ATR5·√12. Số hợp đồng = min(trung vị biên OR 60 phiên / biên OR hôm nay, 2). Chưa kiểm định.",
  "formulaLatex": "D=1.0\\cdot ATR5\\sqrt{12},\\;w=\\min\\!\\left(\\frac{\\mathrm{med}_{60}W}{W_d},2\\right),\\;W_d=H_{OR}-L_{OR}",
  "variables": [
   {
    "symbol": "ATR5",
    "vi": "trung bình biên thực nến 5 phút, 14 phiên trước"
   },
   {
    "symbol": "W_d",
    "vi": "biên OR hôm nay"
   },
   {
    "symbol": "w",
    "vi": "số hợp đồng tương đối"
   }
  ],
  "example": "ATR5 = 1,5 → D ≈ 5,2 điểm. Trung vị W = 6, hôm nay W = 4 → w = 1,5. Mua 1.256, đỉnh 1.266 → dừng ở 1.260,8.",
  "conditions": "Như ORB15; w biết lúc 09:15, trước khi vào lệnh.",
  "usage": "Thư viện chưa kiểm định; ứng viên mạnh nhất trên DEV.",
  "limitations": "Không suy ra nó tốt hơn ORB15: trên holdout chênh −3 điểm/năm; sụt giảm tối đa holdout −161 điểm, sâu hơn ORB15. DSR 0,007. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "k",
    "value": "1,0"
   },
   {
    "name": "ATR",
    "value": "14 phiên"
   },
   {
    "name": "trần w",
    "value": "2"
   }
  ],
  "status": "experimental",
  "evidence": {
   "dev_sharpe": 2.34,
   "dev_nw_t": 6.02,
   "holdout_sharpe": 1.64,
   "holdout_nw_t": 2.54,
   "dsr": 0.007,
   "pbo": 0.105,
   "latency5_2tick_sharpe": 1.95
  },
  "sources": [
   "Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
   "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"
  ],
  "kind": "strategy"
 },
 {
  "id": "orb15_orw",
  "en": "ORB15 with inverse opening-range sizing",
  "vi": "ORB15, khối lượng nghịch với biên độ mở cửa",
  "short": "Quy tắc ORB15 gốc, chỉ thay số hợp đồng theo w = min(trung vị biên OR 60 phiên / biên OR hôm nay, 2). Chưa kiểm định.",
  "formulaLatex": "w=\\min\\!\\left(\\frac{\\mathrm{med}_{60}W}{W_d},2\\right)",
  "variables": [
   {
    "symbol": "W_d",
    "vi": "biên OR hôm nay"
   }
  ],
  "example": "Trung vị W = 6, hôm nay W = 12 → w = 0,5 hợp đồng.",
  "conditions": "Như ORB15.",
  "usage": "Thư viện chưa kiểm định.",
  "limitations": "Không suy ra định cỡ này cải thiện ORB15: holdout kém ORB15 79 điểm/năm; trễ 5 phút + 2 tick trên holdout còn 0,75. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "lookback",
    "value": "60 phiên"
   },
   {
    "name": "trần w",
    "value": "2"
   }
  ],
  "status": "experimental",
  "evidence": {
   "dev_sharpe": 2.25,
   "dev_nw_t": 5.9,
   "holdout_sharpe": 1.32,
   "holdout_nw_t": 2.15,
   "dsr": 0.003,
   "pbo": 0.105,
   "latency5_2tick_sharpe": 1.9
  },
  "sources": [
   "Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
   "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"
  ],
  "kind": "strategy"
 },
 {
  "id": "orb15_atr_trail",
  "en": "ORB15 with ATR trailing stop",
  "vi": "ORB15 dừng lỗ trượt theo ATR",
  "short": "Vào lệnh như ORB15, thay điểm dừng ở biên đối diện bằng dừng trượt D = ATR5·√12 tính từ mức giá tốt nhất. Chưa kiểm định.",
  "formulaLatex": "\\text{thoát mua khi } C_t<\\max_{s\\le t}H_s-D",
  "variables": [
   {
    "symbol": "D",
    "vi": "khoảng dừng trượt"
   },
   {
    "symbol": "\\max H",
    "vi": "đỉnh cao nhất từ lúc vào"
   }
  ],
  "example": "Mua 1.256, đỉnh 1.270, D = 5 → thoát khi nến đóng < 1.265.",
  "conditions": "Như ORB15.",
  "usage": "Thư viện chưa kiểm định; holdout sạch tốt nhất (Sharpe 1,96).",
  "limitations": "Không suy ra cách thoát này ổn định: trong 9 cách thoát, việc chọn trên DEV có PBO 0,282 và DSR ≈ 0. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "k",
    "value": "1,0"
   }
  ],
  "status": "experimental",
  "evidence": {
   "dev_sharpe": 2.03,
   "dev_nw_t": 5.16,
   "holdout_sharpe": 1.96,
   "holdout_nw_t": 2.97,
   "dsr": 0.001,
   "pbo": 0.282,
   "latency5_2tick_sharpe": 1.5
  },
  "sources": [
   "Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
   "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"
  ],
  "kind": "strategy"
 },
 {
  "id": "cal_tue_wed",
  "en": "Calendar: long Tuesday and Wednesday",
  "vi": "Lịch: mua giữ qua thứ Ba và thứ Tư",
  "short": "Mua lúc 14:25 thứ Hai, giữ qua thứ Ba, bán lúc 14:25 thứ Tư. Holdout bị nhiễm vì giả thuyết đến từ nghiên cứu đã xem dữ liệu 2024-2026. Chưa kiểm định.",
  "formulaLatex": "pos_d=\\mathbb{1}\\{\\text{phiên } d+1 \\in \\{\\text{T3},\\text{T4}\\}\\}",
  "variables": [
   {
    "symbol": "pos_d",
    "vi": "vị thế giữ từ 14:25 phiên d"
   }
  ],
  "example": "Mua 14:25 thứ Hai ở 1.250, bán 14:25 thứ Tư ở 1.262 → +12 điểm trước phí.",
  "conditions": "Giữ qua đêm (phí qua đêm); chuyển kỳ phải đóng/mở lại.",
  "usage": "Thư viện chưa kiểm định; cần dữ liệu mới từ 2027 để đánh giá.",
  "limitations": "Không suy ra hiệu ứng ngày trong tuần là quy luật: không có cơ chế rõ, PBO họ 0,382, và holdout tốt không được tính vì đã bị nhiễm. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "ngày",
    "value": "T3, T4"
   }
  ],
  "status": "experimental",
  "evidence": {
   "dev_sharpe": 1.31,
   "dev_nw_t": 3.23,
   "holdout_sharpe": 2.38,
   "holdout_nw_t": 3.44,
   "dsr": 0.0,
   "pbo": 0.382,
   "latency5_2tick_sharpe": 1.3
  },
  "sources": [
   "Kết quả nội bộ; không có trích dẫn học thuật xác nhận cho VN30F"
  ],
  "kind": "strategy"
 },
 {
  "id": "overnight_trend",
  "en": "Overnight long when 20-day trend is up",
  "vi": "Mua qua đêm khi xu hướng 20 phiên tăng",
  "short": "Nếu tổng lợi suất 20 phiên (tính đến 14:20) dương thì mua lúc 14:25, bán ở giá mở 09:00 phiên sau. Bị loại.",
  "formulaLatex": "pos=\\mathbb{1}\\{\\textstyle\\sum_{i=1}^{19}r_{d-i}+(C_{14:20}/PC-1)>0\\}",
  "variables": [
   {
    "symbol": "r",
    "vi": "lợi suất đóng-đóng đã điều chỉnh chuyển kỳ"
   }
  ],
  "example": "Tổng 20 phiên +3,1% → mua 14:25 ở 1.250, bán 09:00 hôm sau ở 1.253.",
  "conditions": "Bỏ đêm đáo hạn.",
  "usage": "Tín hiệu xu hướng ngày gần nhất đã kiểm định; dùng để giải thích vì sao không hiển thị xu hướng ngày như tín hiệu.",
  "limitations": "Không suy ra xu hướng ngày tăng là tín hiệu mua: DEV t 2,67 < 3; holdout 0,78 (t 1,35); trễ 5 phút + 2 tick 0,90. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [
   {
    "name": "lookback",
    "value": "20 phiên"
   }
  ],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": 1.13,
   "dev_nw_t": 2.67,
   "holdout_sharpe": 0.78,
   "holdout_nw_t": 1.35,
   "dsr": 0.0,
   "pbo": 0.056,
   "latency5_2tick_sharpe": 0.9
  },
  "sources": [
   "Lou, Polk, Skouras (2019), A tug of war: Overnight versus intraday expected returns, JFE 134(1)"
  ],
  "kind": "strategy"
 },
 {
  "id": "overnight_after_up",
  "en": "Overnight long after an up session (post-hoc)",
  "vi": "Mua qua đêm sau phiên tăng (hậu kiểm)",
  "short": "Nếu giá 14:20 cao hơn giá mở 09:00 thì mua 14:25, bán ở giá mở 09:00 phiên sau. Quy tắc được chọn sau khi xem dữ liệu. Bị loại.",
  "formulaLatex": "pos=\\mathbb{1}\\{C_{14:20}/O_{09:00}-1>0\\}",
  "variables": [
   {
    "symbol": "O_{09:00}",
    "vi": "giá mở phiên"
   }
  ],
  "example": "Mở 1.250, 14:20 là 1.258 → mua 14:25, bán 09:00 hôm sau.",
  "conditions": "Bỏ đêm đáo hạn.",
  "usage": "Tài liệu học về rủi ro quy tắc hậu kiểm.",
  "limitations": "Không suy ra phiên tăng thì đêm tăng tiếp: holdout 0,82 (t 1,42), trễ 5 phút + 2 tick trên DEV chỉ 0,68. Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai.",
  "parameters": [],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": 1.38,
   "dev_nw_t": 3.1,
   "holdout_sharpe": 0.82,
   "holdout_nw_t": 1.42,
   "dsr": 0.0,
   "pbo": 0.056,
   "latency5_2tick_sharpe": 0.68
  },
  "sources": [
   "Lou, Polk, Skouras (2019), JFE 134(1)"
  ],
  "kind": "strategy"
 },
 {
  "id": "fam_rvol_filter",
  "en": "Relative-volume ('in play') ORB filter",
  "vi": "Bộ lọc khối lượng tương đối cho ORB",
  "short": "Chỉ chạy ORB15 khi khối lượng 15 phút đầu ≥ 1; 1,5; 2 lần trung bình 14 phiên. Kết quả càng tệ khi ngưỡng càng cao.",
  "formulaLatex": "RV=V_{09:00-09:15}/\\overline{V}_{14}",
  "variables": [
   {
    "symbol": "RV",
    "vi": "khối lượng tương đối"
   }
  ],
  "example": "RV = 1,8 → theo bộ lọc thì giao dịch; thực tế đây thường là phiên đảo chiều.",
  "conditions": "—",
  "usage": "Giải thích: khối lượng mở cửa cao ở VN30F thường là phiên nhiễu/đảo chiều.",
  "limitations": "Không suy ra khối lượng lớn đầu phiên báo hiệu xu hướng. DEV Sharpe 0,56 / 0,05 / −0,42.",
  "parameters": [
   {
    "name": "ngưỡng",
    "value": "1; 1,5; 2"
   }
  ],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": 0.56,
   "dev_nw_t": 1.33,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": 0.0,
   "pbo": 0.258,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
   "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"
  ],
  "kind": "family"
 },
 {
  "id": "fam_index_confirm",
  "en": "VN30 index confirmation of ORB",
  "vi": "Xác nhận ORB bằng chỉ số VN30",
  "short": "Chỉ vào lệnh ORB khi chỉ số VN30 cũng phá biên cùng chiều. Làm chậm lệnh và giảm Sharpe vì hợp đồng tương lai đi trước chỉ số.",
  "formulaLatex": "C^{F}_t>H^{F}_{OR}\\;\\wedge\\;C^{I}_t>H^{I}_{OR}",
  "variables": [
   {
    "symbol": "F",
    "vi": "hợp đồng tương lai"
   },
   {
    "symbol": "I",
    "vi": "chỉ số VN30"
   }
  ],
  "example": "—",
  "conditions": "Từ 2020-05 (có dữ liệu chỉ số).",
  "usage": "Giải thích vì sao không chờ chỉ số xác nhận.",
  "limitations": "Không suy ra chờ chỉ số giúp lọc phá vỡ giả. PBO họ 0,961.",
  "parameters": [],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": 1.13,
   "dev_nw_t": 3.03,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": 0.0,
   "pbo": 0.961,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
   "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"
  ],
  "kind": "family"
 },
 {
  "id": "fam_leadlag_fade",
  "en": "Futures-index basis fade",
  "vi": "Đánh ngược chênh lệch tương lai - chỉ số",
  "short": "Khi chênh lệch lợi suất tương lai - chỉ số trong vài nến lệch quá 2-3 độ lệch chuẩn thì đánh ngược. Lỗ ngay cả trước phí.",
  "formulaLatex": "z=\\frac{\\sum_{k}(r^F-r^I)}{\\sigma_{20}},\\;pos=-\\operatorname{sign}(z)\\mathbb{1}\\{|z|>z^*\\}",
  "variables": [
   {
    "symbol": "z",
    "vi": "độ lệch chuẩn hoá"
   }
  ],
  "example": "—",
  "conditions": "Nến 5 phút, từ 2020-05.",
  "usage": "Giải thích: chỉ số đuổi theo tương lai, không phải ngược lại; phần lợi nằm ở chỉ số, không giao dịch được.",
  "limitations": "Không suy ra chênh lệch lớn sẽ đóng lại bằng giá tương lai. 8/8 biến thể Sharpe âm.",
  "parameters": [
   {
    "name": "z*",
    "value": "2; 3"
   },
   {
    "name": "k",
    "value": "1; 3 nến"
   }
  ],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": -1.59,
   "dev_nw_t": -3.57,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": 0.0,
   "pbo": 0.0,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Kết quả nội bộ desk structural"
  ],
  "kind": "family"
 },
 {
  "id": "fam_carry",
  "en": "Basis / term-structure carry",
  "vi": "Carry theo basis và cấu trúc kỳ hạn",
  "short": "Giữ vị thế theo dấu của basis (chỉ số - tương lai) hoặc chênh F1-F2 năm hoá. Không biến thể nào đạt t 2.",
  "formulaLatex": "c_1=\\frac{I-F_1}{F_1}\\cdot\\frac{365}{\\tau_1}",
  "variables": [
   {
    "symbol": "I",
    "vi": "chỉ số"
   },
   {
    "symbol": "F_1",
    "vi": "giá F1M"
   },
   {
    "symbol": "\\tau_1",
    "vi": "số ngày đến đáo hạn"
   }
  ],
  "example": "—",
  "conditions": "—",
  "usage": "Giải thích vì sao basis không là tín hiệu giao dịch.",
  "limitations": "Không suy ra basis chiết khấu là tín hiệu mua. PBO họ 0,724.",
  "parameters": [
   {
    "name": "ngưỡng",
    "value": "0; 5%"
   }
  ],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": 0.71,
   "dev_nw_t": 1.52,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": 0.0,
   "pbo": 0.724,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Koijen, Moskowitz, Pedersen, Vrugt (2018), Carry, JFE 127(2)"
  ],
  "kind": "family"
 },
 {
  "id": "fam_overnight_reversal",
  "en": "Overnight reversal of the intraday move",
  "vi": "Đảo chiều qua đêm của biến động trong phiên",
  "short": "Bán qua đêm sau phiên tăng (hoặc mua sau phiên giảm). Ở VN30F qua đêm tiếp diễn chiều trong phiên, nên quy tắc lỗ nặng.",
  "formulaLatex": "pos=-\\operatorname{sign}(C_{14:20}/O-1)",
  "variables": [],
  "example": "—",
  "conditions": "—",
  "usage": "Giải thích hiện tượng tiếp diễn qua đêm.",
  "limitations": "Không suy ra phiên tăng mạnh thì sáng hôm sau giảm. DEV Sharpe −2,50.",
  "parameters": [],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": -2.5,
   "dev_nw_t": -5.6,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": 0.0,
   "pbo": 0.056,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Lou, Polk, Skouras (2019), JFE 134(1)"
  ],
  "kind": "family"
 },
 {
  "id": "fam_exit_targets",
  "en": "Profit targets and time stops on ORB",
  "vi": "Chốt lời cố định và dừng theo thời gian cho ORB",
  "short": "Chốt lời ở 1 hoặc 2 lần biên OR, hoặc thoát nếu sau N nến chưa lãi. Đều làm giảm Sharpe vì cắt mất các phiên xu hướng mạnh.",
  "formulaLatex": "TP=entry\\pm mW,\\;m\\in\\{1,2\\}",
  "variables": [
   {
    "symbol": "W",
    "vi": "biên OR"
   }
  ],
  "example": "—",
  "conditions": "—",
  "usage": "Giải thích: lợi nhuận ORB tập trung ở ít phiên xu hướng dài.",
  "limitations": "Không suy ra chốt lời sớm làm chiến lược an toàn hơn.",
  "parameters": [
   {
    "name": "m",
    "value": "1; 2"
   },
   {
    "name": "N",
    "value": "6; 12"
   }
  ],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": -0.71,
   "dev_nw_t": -1.84,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": 0.0,
   "pbo": 0.282,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
   "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"
  ],
  "kind": "family"
 },
 {
  "id": "fam_regime_kelly",
  "en": "Regime filters, Kelly and drawdown-control sizing",
  "vi": "Lọc chế độ thị trường, Kelly và cắt khối lượng khi sụt giảm",
  "short": "Bỏ phiên sau cú sốc >5% hoặc khi biến động ở top 10%; định cỡ Kelly 1/4; giảm nửa khi lỗ 60 phiên. Không cải thiện ORB15.",
  "formulaLatex": "L=\\mathrm{clip}(0.25\\,\\mu/\\sigma^2,0,5)",
  "variables": [
   {
    "symbol": "\\mu,\\sigma^2",
    "vi": "trung bình, phương sai lợi suất quá khứ"
   }
  ],
  "example": "—",
  "conditions": "—",
  "usage": "Giải thích vì sao không dùng các lớp phủ này.",
  "limitations": "Không suy ra né phiên biến động mạnh giúp ORB tốt hơn: ORB kiếm nhiều nhất ở chính các phiên đó.",
  "parameters": [],
  "status": "rejected",
  "evidence": {
   "dev_sharpe": 1.8,
   "dev_nw_t": 4.32,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": 0.0,
   "pbo": 0.105,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Thorp (2006), The Kelly Criterion in Blackjack, Sports Betting and the Stock Market"
  ],
  "kind": "family"
 },
 {
  "id": "sharpe",
  "en": "Sharpe ratio (annualised, daily)",
  "vi": "Tỷ số Sharpe",
  "short": "Lãi trung bình mỗi phiên chia độ lệch chuẩn lãi mỗi phiên, nhân √252. Tính cả các phiên không giao dịch (lãi 0). Đây là lãi trên một đơn vị biến động, không phải mức lãi.",
  "formulaLatex": "SR=\\frac{\\bar{x}}{s_x}\\sqrt{252}",
  "variables": [
   {
    "symbol": "x",
    "vi": "lãi/lỗ ròng mỗi phiên (điểm)"
   },
   {
    "symbol": "s_x",
    "vi": "độ lệch chuẩn"
   }
  ],
  "example": "ORB15 trên DEV: lãi TB 1,17 điểm/phiên, độ lệch chuẩn 10,4 → SR = 1,17/10,4·15,87 ≈ 1,78.",
  "conditions": "Cần ít nhất vài năm dữ liệu; nên đọc kèm t Newey-West.",
  "usage": "So sánh chiến lược có mức rủi ro khác nhau.",
  "limitations": "Không suy ra Sharpe cao nghĩa là không lỗ: Sharpe 1,8 vẫn có thể có năm lỗ và sụt giảm trên 150 điểm.",
  "parameters": [
   {
    "name": "hệ số năm",
    "value": "√252"
   }
  ],
  "status": "validated",
  "evidence": {
   "dev_sharpe": null,
   "dev_nw_t": null,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": null,
   "pbo": null,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Sharpe (1994), The Sharpe Ratio, JPM 21(1)",
   "Lo (2002), The Statistics of Sharpe Ratios, FAJ 58(4)"
  ],
  "kind": "concept"
 },
 {
  "id": "nw_t",
  "en": "Newey-West t-statistic",
  "vi": "Thống kê t Newey-West",
  "short": "Lãi trung bình chia sai số chuẩn có hiệu chỉnh tự tương quan 5 phiên. Ngưỡng 3 (thay cho 2) vì đã thử nhiều quy tắc.",
  "formulaLatex": "t=\\frac{\\bar{x}}{\\sqrt{\\hat{\\Omega}/T}},\\;\\hat{\\Omega}=\\hat\\gamma_0+2\\sum_{k=1}^{5}\\left(1-\\tfrac{k}{6}\\right)\\hat\\gamma_k",
  "variables": [
   {
    "symbol": "\\hat\\gamma_k",
    "vi": "tự hiệp phương sai trễ k"
   },
   {
    "symbol": "T",
    "vi": "số phiên"
   }
  ],
  "example": "SR 1,78 trên 5,6 năm → t ≈ 4,4.",
  "conditions": "Phiên độc lập yếu; mẫu đủ dài.",
  "usage": "Kiểm tra lãi trung bình có khác 0 thật không.",
  "limitations": "Không suy ra t > 3 là đủ: t không tính việc đã thử 88 quy tắc; xem DSR và PBO.",
  "parameters": [
   {
    "name": "lag",
    "value": "5"
   },
   {
    "name": "ngưỡng",
    "value": "3,0"
   }
  ],
  "status": "validated",
  "evidence": {
   "dev_sharpe": null,
   "dev_nw_t": null,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": null,
   "pbo": null,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Newey & West (1987), Econometrica 55(3)",
   "Harvey, Liu, Zhu (2016), …and the Cross-Section of Expected Returns, RFS 29(1):5-68"
  ],
  "kind": "concept"
 },
 {
  "id": "dsr",
  "en": "Deflated Sharpe Ratio",
  "vi": "Tỷ số Sharpe giảm phát (DSR)",
  "short": "Xác suất Sharpe thật lớn hơn Sharpe cao nhất kỳ vọng do may mắn khi đã thử N quy tắc. Đạt khi ≥ 0,95. Vòng này N = 88, ngưỡng Sharpe năm ≈ 3,2; không ứng viên nào đạt.",
  "formulaLatex": "DSR=\\Phi\\!\\left(\\frac{(\\widehat{SR}-SR_0^*)\\sqrt{T-1}}{\\sqrt{1-\\gamma_3\\widehat{SR}+\\frac{\\gamma_4-1}{4}\\widehat{SR}^2}}\\right),\\;SR_0^*=\\sqrt{V}\\left((1-\\gamma_E)\\Phi^{-1}(1-\\tfrac1N)+\\gamma_E\\Phi^{-1}(1-\\tfrac{1}{Ne})\\right)",
  "variables": [
   {
    "symbol": "N",
    "vi": "số phép thử độc lập"
   },
   {
    "symbol": "V",
    "vi": "phương sai Sharpe giữa các phép thử"
   },
   {
    "symbol": "\\gamma_3,\\gamma_4",
    "vi": "độ lệch, độ nhọn"
   }
  ],
  "example": "N = 88, √V = 1,29 → SR0* ≈ 3,20/năm; Sharpe 2,34 cho DSR ≈ 0,007.",
  "conditions": "Phải đếm mọi phép thử, kể cả thất bại.",
  "usage": "Phạt việc chọn quy tắc tốt nhất trong nhiều lần thử.",
  "limitations": "Không suy ra DSR thấp nghĩa là chiến lược vô dụng; nó nghĩa là chưa phân biệt được với may mắn. Kết quả nhạy với cách đếm N và V.",
  "parameters": [
   {
    "name": "ngưỡng",
    "value": "0,95"
   },
   {
    "name": "N",
    "value": "88 (khác: 111; 32 cụm)"
   }
  ],
  "status": "validated",
  "evidence": {
   "dev_sharpe": null,
   "dev_nw_t": null,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": null,
   "pbo": null,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Bailey & López de Prado (2014), The Deflated Sharpe Ratio, JPM 40(5):94-107"
  ],
  "kind": "concept"
 },
 {
  "id": "pbo",
  "en": "Probability of Backtest Overfitting (CSCV)",
  "vi": "Xác suất quá khớp kiểm định lịch sử (PBO)",
  "short": "Chia dữ liệu DEV thành 16 khối, xét mọi cách chia đôi; đo tỷ lệ lần quy tắc tốt nhất nửa trong mẫu rơi xuống dưới trung vị ở nửa còn lại. Đạt khi < 0,2.",
  "formulaLatex": "PBO=\\frac{\\#\\{\\lambda_c\\le0\\}}{\\binom{16}{8}},\\;\\lambda_c=\\ln\\frac{\\omega_c}{1-\\omega_c}",
  "variables": [
   {
    "symbol": "\\omega_c",
    "vi": "thứ hạng ngoài mẫu tương đối"
   }
  ],
  "example": "Họ bộ lọc ORB: PBO 0,258 → chọn bộ lọc tốt nhất trên DEV thường không lặp lại.",
  "conditions": "Cần ≥ 2 biến thể cùng họ.",
  "usage": "Đo độ tin cậy của việc chọn tham số trong một họ quy tắc.",
  "limitations": "Không suy ra PBO thấp là có lợi nhuận: họ lead-lag có PBO 0 nhưng mọi biến thể đều lỗ.",
  "parameters": [
   {
    "name": "S",
    "value": "16"
   },
   {
    "name": "ngưỡng",
    "value": "0,2"
   }
  ],
  "status": "validated",
  "evidence": {
   "dev_sharpe": null,
   "dev_nw_t": null,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": null,
   "pbo": null,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Bailey, Borwein, López de Prado, Zhu (2017), The Probability of Backtest Overfitting, J. Computational Finance 20(4)"
  ],
  "kind": "concept"
 },
 {
  "id": "holdout",
  "en": "Holdout (out-of-sample) test",
  "vi": "Kiểm tra ngoài mẫu (holdout)",
  "short": "Dữ liệu từ 2024-07-01 không được các nhóm nghiên cứu xem; chỉ QuanTik đánh giá một lần. Đạt khi Sharpe > 0, t ≥ 1,5 và ≥ 40% Sharpe DEV.",
  "formulaLatex": "SR_{HO}>0,\\;t_{HO}\\ge1.5,\\;SR_{HO}\\ge0.4\\,SR_{DEV}",
  "variables": [
   {
    "symbol": "HO",
    "vi": "giai đoạn ngoài mẫu"
   },
   {
    "symbol": "DEV",
    "vi": "giai đoạn phát triển"
   }
  ],
  "example": "ORB15: DEV 1,78; holdout 1,58 (t 2,52) → đạt. Noise area: DEV 1,99; holdout 0,16 → loại.",
  "conditions": "Chỉ có giá trị nếu giả thuyết không đến từ dữ liệu holdout.",
  "usage": "Kiểm tra cuối cùng trước khi công bố.",
  "limitations": "Không suy ra holdout đạt là chắc chắn: 2,4 năm vẫn là mẫu ngắn; holdout đã bị nhiễm (như quy tắc thứ Ba-thứ Tư) thì không có giá trị.",
  "parameters": [
   {
    "name": "bắt đầu",
    "value": "2024-07-01"
   }
  ],
  "status": "validated",
  "evidence": {
   "dev_sharpe": null,
   "dev_nw_t": null,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": null,
   "pbo": null,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "López de Prado (2018), Advances in Financial Machine Learning, Wiley, ch. 11-12"
  ],
  "kind": "concept"
 },
 {
  "id": "breakeven_slippage",
  "en": "Break-even slippage",
  "vi": "Trượt giá hòa vốn",
  "short": "Số tick trượt giá mỗi chiều làm lãi kỳ vọng mỗi lệnh về 0. Yêu cầu ≥ 2 tick vì người dùng tự đặt lệnh.",
  "formulaLatex": "s^*=\\frac{\\bar{g}-2\\cdot0.057}{2\\cdot0.1}\\ \\text{tick/chiều}",
  "variables": [
   {
    "symbol": "\\bar{g}",
    "vi": "lãi gộp TB mỗi lệnh (điểm)"
   },
   {
    "symbol": "0{,}057",
    "vi": "phí mỗi chiều (điểm)"
   }
  ],
  "example": "ORB15: lãi gộp 1,49 điểm/lệnh → s* ≈ 6,9 tick/chiều.",
  "conditions": "Tính trên DEV.",
  "usage": "Cho biết chiến lược chịu được bao nhiêu trượt giá.",
  "limitations": "Không suy ra trượt giá hòa vốn cao là đủ: trễ 5 phút còn làm đổi giá vào/ra; xem Sharpe trễ 5 phút + 2 tick.",
  "parameters": [
   {
    "name": "tick",
    "value": "0,1 điểm"
   },
   {
    "name": "phí",
    "value": "0,057 điểm/chiều"
   }
  ],
  "status": "validated",
  "evidence": {
   "dev_sharpe": null,
   "dev_nw_t": null,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": null,
   "pbo": null,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Harvey & Liu (2015), Backtesting, JPM"
  ],
  "kind": "concept"
 },
 {
  "id": "edge_health",
  "en": "Edge health monitor",
  "vi": "Sức khoẻ edge",
  "short": "Theo dõi Sharpe 250 phiên gần nhất và CUSUM trên lãi chuẩn hoá. Báo động thì giảm nửa khối lượng; báo động lần hai hoặc t 2 năm < 1 thì ngừng.",
  "formulaLatex": "S_t=\\max\\!\\left(0,S_{t-1}+\\frac{\\mu_0}{\\hat\\sigma}-z_t-k\\right),\\;k=0.5\\frac{\\mu_0}{\\hat\\sigma},\\;h=5",
  "variables": [
   {
    "symbol": "z_t",
    "vi": "lãi phiên chuẩn hoá"
   },
   {
    "symbol": "\\mu_0",
    "vi": "lãi kỳ vọng khi edge còn"
   },
   {
    "symbol": "h",
    "vi": "ngưỡng báo động"
   }
  ],
  "example": "Ví dụ minh hoạ: Sharpe 250 phiên giảm từ 1,8 xuống 0,3, CUSUM tăng dần; khi S_t vượt 5 thì giảm nửa khối lượng.",
  "conditions": "Quy tắc phải được đóng băng; chỉ theo dõi, không chỉnh tham số.",
  "usage": "Phát hiện edge suy yếu sau khi công bố.",
  "limitations": "Không suy ra chưa báo động là edge còn nguyên: CUSUM phản ứng chậm, thường sau vài tháng lỗ.",
  "parameters": [
   {
    "name": "cửa sổ",
    "value": "250 phiên"
   },
   {
    "name": "h",
    "value": "5"
   }
  ],
  "status": "validated",
  "evidence": {
   "dev_sharpe": null,
   "dev_nw_t": null,
   "holdout_sharpe": null,
   "holdout_nw_t": null,
   "dsr": null,
   "pbo": null,
   "latency5_2tick_sharpe": null
  },
  "sources": [
   "Page (1954), Continuous inspection schemes, Biometrika 41"
  ],
  "kind": "concept"
 }
];
