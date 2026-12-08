# -*- coding: utf-8 -*-
"""Build strategy_cards.json (QuanTik TermDefinition schema, Vietnamese) from committee results."""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "..", "lib"))
import numpy as np, pandas as pd
from core import sharpe, nw_t, dsr, trials_matrix
G = json.load(open(f"{H}/gates.json")); HO = pd.Timestamp("2024-07-01")
T = trials_matrix(); dev = T[T.index < HO]; NP, V = G["meta"]["N_primary"], G["meta"]["V_prim"]
r = lambda x, n=2: None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)

def ev_c(k):
    v = G["cands"][k]
    return dict(dev_sharpe=r(v["dev_sr"]), dev_nw_t=r(v["dev_nwt"]), holdout_sharpe=r(v["ho_sr"]), holdout_nw_t=r(v["ho_nwt"]),
                dsr=r(v["dsr_Nprim"], 3), pbo=r(v["pbo_family"], 3), latency5_2tick_sharpe=r(v["dev_sr_lat5_t2"]))
def ev_f(key, fam):
    x = dev[key].values
    return dict(dev_sharpe=r(sharpe(x)), dev_nw_t=r(nw_t(x)), holdout_sharpe=None, holdout_nw_t=None,
                dsr=r(dsr(x, NP, V)[0], 3), pbo=r(G["pbo"][fam]["pbo"], 3) if fam in G["pbo"] else None, latency5_2tick_sharpe=None)
NULL = dict(dev_sharpe=None, dev_nw_t=None, holdout_sharpe=None, holdout_nw_t=None, dsr=None, pbo=None, latency5_2tick_sharpe=None)
COST = "Chi phí: 1 tick mỗi chiều + phí 5.700 đ/hợp đồng/chiều (0,314 điểm một vòng)."
GEN_LIM = "Số liệu là kiểm định lịch sử trên VN30F1M 2018-10 đến 2026-12, một hợp đồng, chưa gồm thuế và ký quỹ. Kết quả quá khứ không bảo đảm kết quả tương lai."
SRC_ORB = ["Zarattini, Barbon, Aziz (2024), A Profitable Day Trading Strategy for the U.S. Equity Market, SFI RP 24-98, SSRN 4729284",
           "Crabel, T. (1990), Day Trading with Short Term Price Patterns and Opening Range Breakout"]
SRC_VAL = ["Bailey & López de Prado (2014), The Deflated Sharpe Ratio, JPM 40(5):94-107",
           "Bailey, Borwein, López de Prado, Zhu (2017), The Probability of Backtest Overfitting, J. Computational Finance 20(4)",
           "Harvey, Liu, Zhu (2016), …and the Cross-Section of Expected Returns, RFS 29(1):5-68"]
cards = []
def card(id, en, vi, short, f, variables, example, conditions, usage, limitations, params, status, evidence, sources, kind):
    cards.append(dict(id=id, en=en, vi=vi, short=short, formulaLatex=f, variables=variables, example=example, conditions=conditions,
                      usage=usage, limitations=limitations, parameters=params, status=status, evidence=evidence, sources=sources, kind=kind))
V_ = lambda *a: [dict(symbol=s, vi=m) for s, m in a]
P_ = lambda *a: [dict(name=n, value=v) for n, v in a]

# ------------------------------------------------------------------ candidates
card("orb15", "Opening Range Breakout 15 min (ORB15)", "Phá vỡ biên độ 15 phút đầu phiên",
     "Lấy cao/thấp của 3 nến 5 phút đầu phiên (09:00-09:15). Nến 5 phút đóng trên đỉnh thì mua, dưới đáy thì bán, khớp ở giá mở nến kế tiếp; đóng cửa về phía biên đối diện thì thoát; đóng hết lúc 14:25. Đây là quy tắc tham chiếu, chưa đạt chuẩn kiểm định của hội đồng.",
     r"pos_t=\begin{cases}+1 & C_t>H_{OR}\\-1 & C_t<L_{OR}\end{cases},\; H_{OR}=\max_{09:00..09:10}H,\; L_{OR}=\min_{09:00..09:10}L",
     V_(("H_{OR},L_{OR}", "đỉnh/đáy 15 phút đầu"), ("C_t", "giá đóng nến 5 phút t"), ("pos_t", "vị thế")),
     "OR 1.250,0-1.256,0. Nến 09:35 đóng 1.256,8 > 1.256,0 → mua ở giá mở nến 09:40. Nến 10:50 đóng 1.249,5 < 1.250,0 → thoát ở giá mở nến 10:55.",
     "Phiên có đủ dữ liệu 15 phút đầu; mỗi phiên tối đa một lệnh; không vào lệnh sau 14:15; không giao dịch ATC.",
     "Dùng làm mốc so sánh cho mọi biến thể ORB. Người dùng tự đặt lệnh: holdout trễ 5 phút + trượt 2 tick còn Sharpe 1,12.",
     "Không suy ra quy tắc này đã được kiểm định: DSR với 88 phép thử ≈ 0 và việc chọn 15 hay 30 phút không ổn định trên DEV (PBO 0,475). Không suy ra lợi nhuận đều: nửa cuối 2024 Sharpe 0,30. " + GEN_LIM,
     P_(("số nến OR", "3 (15 phút)"), ("vào lệnh muộn nhất", "14:15"), ("đóng vị thế", "14:25")), "experimental", ev_c("baseline__ORB15"), SRC_ORB, "strategy")
card("orb30", "Opening Range Breakout 30 min (ORB30)", "Phá vỡ biên độ 30 phút đầu phiên",
     "Giống ORB15 nhưng biên độ lấy từ 6 nến 5 phút đầu (09:00-09:30). Bị loại: kém ORB15 rõ rệt trên holdout.",
     r"H_{OR}=\max_{09:00..09:25}H,\; L_{OR}=\min_{09:00..09:25}L", V_(("H_{OR},L_{OR}", "đỉnh/đáy 30 phút đầu")),
     "OR 09:00-09:30 là 1.248-1.258; nến 10:05 đóng 1.258,6 → mua ở giá mở 10:10.", "Như ORB15.",
     "Chỉ dùng để giải thích rằng độ dài biên độ là một tham số dễ bị chọn quá khớp.",
     "Không suy ra ORB30 thay được ORB15: trên holdout nó kém ORB15 176 điểm/năm (t −2,49). " + GEN_LIM,
     P_(("số nến OR", "6 (30 phút)")), "rejected", ev_c("baseline__ORB30"), SRC_ORB, "strategy")
card("noise_area_30", "Noise-area intraday momentum (30-min checks, VWAP stop)", "Động lượng vượt vùng nhiễu (kiểm tra 30 phút, dừng theo VWAP)",
     "Vùng nhiễu của từng khung giờ là trung bình |giá/giá mở − 1| của 14 phiên trước, nhân với giá mở/giá đóng hôm trước. Mỗi mốc 30 phút: đóng trên biên trên thì mua, dưới biên dưới thì bán; thoát khi giá cắt lại biên hoặc VWAP. Bị loại vì sụp trên holdout.",
     r"UB_t=\max(O,PC)(1+\sigma_t),\;LB_t=\min(O,PC)(1-\sigma_t),\;\sigma_t=\tfrac{1}{14}\sum_{d=1}^{14}|C_{t,d}/O_d-1|",
     V_(("O", "giá mở 09:00"), ("PC", "giá đóng phiên trước"), ("\\sigma_t", "biên nhiễu theo khung giờ"), ("VWAP", "giá trung bình theo khối lượng")),
     "O = PC = 1.250, σ_10:00 = 0,4% → UB 1.255,0; nến 10:25 đóng 1.255,6 → mua ở 10:30.", "Chỉ quyết định ở các mốc :00/:30; không vào lệnh sau 14:15.",
     "Tài liệu học: ví dụ về quy tắc tốt trên DEV (Sharpe 2,0) nhưng không giữ được ngoài mẫu.",
     "Không suy ra động lượng vượt vùng nhiễu có hiệu quả trên VN30F: holdout Sharpe 0,16; trễ 5 phút + 2 tick còn −0,44. " + GEN_LIM,
     P_(("lookback", "14 phiên"), ("check", "30 phút"), ("VWAP stop", "có")), "rejected", ev_c("intraday_noisearea__NA_chk30_vwap1"),
     ["Zarattini, Aziz, Barbon (2024), Beat the Market: An Effective Intraday Momentum Strategy for SPY, SSRN 4824172"], "strategy")
card("orb15_nr4", "ORB15 after NR4 day", "ORB15 sau phiên biên độ hẹp nhất 4 phiên (NR4)",
     "Chỉ chạy ORB15 khi biên độ cao-thấp của phiên hôm trước là nhỏ nhất trong 4 phiên gần nhất. Giao dịch khoảng 29% số phiên. Bị loại vì không giữ được ngoài mẫu.",
     r"NR4_d=\mathbb{1}\{R_{d-1}\le\min(R_{d-4},\dots,R_{d-1})\},\;R=H_{phien}-L_{phien}",
     V_(("R_d", "biên độ cả phiên d")), "Biên độ 4 phiên: 22, 18, 25, 15 điểm → phiên trước hẹp nhất → hôm nay chạy ORB15.",
     "Như ORB15, thêm điều kiện NR4.", "Tài liệu học về bộ lọc ngày: tốt nhất trong 12 bộ lọc trên DEV nhưng là kết quả chọn lọc.",
     "Không suy ra biên độ hẹp hôm trước báo trước xu hướng hôm nay: holdout Sharpe 0,69 (t 1,08); trễ 5 phút + 2 tick ≈ 0. " + GEN_LIM,
     P_(("n", "4 phiên")), "rejected", ev_c("intraday_orbfilter__ORB15_NR4"), SRC_ORB, "strategy")
card("mim_1400", "Market intraday momentum 14:00-14:25", "Động lượng cuối phiên 14:00-14:25",
     "Lấy dấu của lợi suất từ giá đóng phiên trước đến 14:00, giữ cùng chiều từ 14:00 đến 14:25, chỉ khi |lợi suất| lớn hơn trung vị 60 phiên. Bị loại.",
     r"r=C_{13:55}/PC-1,\; pos=\operatorname{sign}(r)\cdot\mathbb{1}\{|r|>\mathrm{med}_{60}|r|\}",
     V_(("PC", "giá đóng phiên trước"), ("r", "lợi suất đến 14:00")), "PC 1.250, C_13:55 1.262 → r = +0,96% > trung vị 0,6% → mua 14:00, bán 14:25.",
     "Không giao dịch phiên đáo hạn chuyển kỳ.", "Tài liệu học: hiệu ứng có trên thị trường quốc tế nhưng yếu ở VN30F.",
     "Không suy ra chiều giá buổi sáng/chiều quyết định 25 phút cuối: holdout Sharpe 0,41; trễ 5 phút + 2 tick < 1 ngay trên DEV. " + GEN_LIM,
     P_(("ngưỡng", "trung vị 60 phiên")), "rejected", ev_c("intraday_mim__MIM_pc1400_gtmed"),
     ["Gao, Han, Li, Zhou (2018), Market intraday momentum, JFE 129(2)", "Baltussen, Da, Lammers, Martens (2021), Hedging demand and market intraday momentum, JFE 142(1)"], "strategy")
card("orb15_pm_addon", "ORB15 plus afternoon ORB add-on", "ORB15 kèm lệnh phá vỡ biên độ đầu phiên chiều",
     "ORB15 buổi sáng, cộng thêm một lệnh ORB trên biên độ 13:00-13:15 nếu lệnh sáng không có hoặc đã thoát trước khi lệnh chiều khớp. Chưa kiểm định.",
     r"H^{PM}_{OR}=\max_{13:00..13:10}H,\;L^{PM}_{OR}=\min_{13:00..13:10}L", V_(("H^{PM}_{OR},L^{PM}_{OR}", "đỉnh/đáy 15 phút đầu phiên chiều")),
     "Lệnh sáng thoát lúc 10:55. Biên chiều 1.260-1.264; nến 13:30 đóng 1.264,7 → mua ở 13:35, đóng 14:25.",
     "Lệnh chiều chỉ khi không đang giữ lệnh ORB15 buổi sáng.", "Thư viện chưa kiểm định. Trên holdout tốt hơn ORB15 63 điểm/năm nhưng không có ý nghĩa thống kê (t 1,02).",
     "Không suy ra lệnh chiều là lợi thế độc lập: riêng lệnh chiều có holdout Sharpe 0,60. DSR ≈ 0. " + GEN_LIM,
     P_(("biên chiều", "13:00-13:15")), "experimental", ev_c("intraday_pmorb__ORB15_plus_PMaddon"), SRC_ORB, "strategy")
card("orb15_atr_trail_orw", "ORB15 with ATR trailing stop and inverse opening-range sizing", "ORB15 dừng lỗ trượt theo ATR, khối lượng nghịch với biên độ mở cửa",
     "Vào lệnh như ORB15. Thoát khi giá đóng 5 phút cách mức tốt nhất từ lúc vào hơn D = ATR5·√12. Số hợp đồng = min(trung vị biên OR 60 phiên / biên OR hôm nay, 2). Chưa kiểm định.",
     r"D=1.0\cdot ATR5\sqrt{12},\;w=\min\!\left(\frac{\mathrm{med}_{60}W}{W_d},2\right),\;W_d=H_{OR}-L_{OR}",
     V_(("ATR5", "trung bình biên thực nến 5 phút, 14 phiên trước"), ("W_d", "biên OR hôm nay"), ("w", "số hợp đồng tương đối")),
     "ATR5 = 1,5 → D ≈ 5,2 điểm. Trung vị W = 6, hôm nay W = 4 → w = 1,5. Mua 1.256, đỉnh 1.266 → dừng ở 1.260,8.",
     "Như ORB15; w biết lúc 09:15, trước khi vào lệnh.", "Thư viện chưa kiểm định; ứng viên mạnh nhất trên DEV.",
     "Không suy ra nó tốt hơn ORB15: trên holdout chênh −3 điểm/năm; sụt giảm tối đa holdout −161 điểm, sâu hơn ORB15. DSR 0,007. " + GEN_LIM,
     P_(("k", "1,0"), ("ATR", "14 phiên"), ("trần w", "2")), "experimental", ev_c("risk_size__c10_orw"), SRC_ORB, "strategy")
card("orb15_orw", "ORB15 with inverse opening-range sizing", "ORB15, khối lượng nghịch với biên độ mở cửa",
     "Quy tắc ORB15 gốc, chỉ thay số hợp đồng theo w = min(trung vị biên OR 60 phiên / biên OR hôm nay, 2). Chưa kiểm định.",
     r"w=\min\!\left(\frac{\mathrm{med}_{60}W}{W_d},2\right)", V_(("W_d", "biên OR hôm nay")), "Trung vị W = 6, hôm nay W = 12 → w = 0,5 hợp đồng.",
     "Như ORB15.", "Thư viện chưa kiểm định.",
     "Không suy ra định cỡ này cải thiện ORB15: holdout kém ORB15 79 điểm/năm; trễ 5 phút + 2 tick trên holdout còn 0,75. " + GEN_LIM,
     P_(("lookback", "60 phiên"), ("trần w", "2")), "experimental", ev_c("risk_size__a_orw"), SRC_ORB, "strategy")
card("orb15_atr_trail", "ORB15 with ATR trailing stop", "ORB15 dừng lỗ trượt theo ATR",
     "Vào lệnh như ORB15, thay điểm dừng ở biên đối diện bằng dừng trượt D = ATR5·√12 tính từ mức giá tốt nhất. Chưa kiểm định.",
     r"\text{thoát mua khi } C_t<\max_{s\le t}H_s-D",
     V_(("D", "khoảng dừng trượt"), ("\\max H", "đỉnh cao nhất từ lúc vào")), "Mua 1.256, đỉnh 1.270, D = 5 → thoát khi nến đóng < 1.265.",
     "Như ORB15.", "Thư viện chưa kiểm định; holdout sạch tốt nhất (Sharpe 1,96).",
     "Không suy ra cách thoát này ổn định: trong 9 cách thoát, việc chọn trên DEV có PBO 0,282 và DSR ≈ 0. " + GEN_LIM,
     P_(("k", "1,0")), "experimental", ev_c("risk_exit__c10"), SRC_ORB, "strategy")
card("cal_tue_wed", "Calendar: long Tuesday and Wednesday", "Lịch: mua giữ qua thứ Ba và thứ Tư",
     "Mua lúc 14:25 thứ Hai, giữ qua thứ Ba, bán lúc 14:25 thứ Tư. Holdout bị nhiễm vì giả thuyết đến từ nghiên cứu đã xem dữ liệu 2024-2026. Chưa kiểm định.",
     r"pos_d=\mathbb{1}\{\text{phiên } d+1 \in \{\text{T3},\text{T4}\}\}", V_(("pos_d", "vị thế giữ từ 14:25 phiên d")),
     "Mua 14:25 thứ Hai ở 1.250, bán 14:25 thứ Tư ở 1.262 → +12 điểm trước phí.",
     "Giữ qua đêm (phí qua đêm); chuyển kỳ phải đóng/mở lại.", "Thư viện chưa kiểm định; cần dữ liệu mới từ 2027 để đánh giá.",
     "Không suy ra hiệu ứng ngày trong tuần là quy luật: không có cơ chế rõ, PBO họ 0,382, và holdout tốt không được tính vì đã bị nhiễm. " + GEN_LIM,
     P_(("ngày", "T3, T4")), "experimental", ev_c("structural_H4__C2_long_tuewed"), ["Kết quả nội bộ; không có trích dẫn học thuật xác nhận cho VN30F"], "strategy")
card("overnight_trend", "Overnight long when 20-day trend is up", "Mua qua đêm khi xu hướng 20 phiên tăng",
     "Nếu tổng lợi suất 20 phiên (tính đến 14:20) dương thì mua lúc 14:25, bán ở giá mở 09:00 phiên sau. Bị loại.",
     r"pos=\mathbb{1}\{\textstyle\sum_{i=1}^{19}r_{d-i}+(C_{14:20}/PC-1)>0\}", V_(("r", "lợi suất đóng-đóng đã điều chỉnh chuyển kỳ")),
     "Tổng 20 phiên +3,1% → mua 14:25 ở 1.250, bán 09:00 hôm sau ở 1.253.", "Bỏ đêm đáo hạn.",
     "Tín hiệu xu hướng ngày gần nhất đã kiểm định; dùng để giải thích vì sao không hiển thị xu hướng ngày như tín hiệu.",
     "Không suy ra xu hướng ngày tăng là tín hiệu mua: DEV t 2,67 < 3; holdout 0,78 (t 1,35); trễ 5 phút + 2 tick 0,90. " + GEN_LIM,
     P_(("lookback", "20 phiên")), "rejected", ev_c("structural_H1__O4_long_trendup"), ["Lou, Polk, Skouras (2019), A tug of war: Overnight versus intraday expected returns, JFE 134(1)"], "strategy")
card("overnight_after_up", "Overnight long after an up session (post-hoc)", "Mua qua đêm sau phiên tăng (hậu kiểm)",
     "Nếu giá 14:20 cao hơn giá mở 09:00 thì mua 14:25, bán ở giá mở 09:00 phiên sau. Quy tắc được chọn sau khi xem dữ liệu. Bị loại.",
     r"pos=\mathbb{1}\{C_{14:20}/O_{09:00}-1>0\}", V_(("O_{09:00}", "giá mở phiên")), "Mở 1.250, 14:20 là 1.258 → mua 14:25, bán 09:00 hôm sau.",
     "Bỏ đêm đáo hạn.", "Tài liệu học về rủi ro quy tắc hậu kiểm.",
     "Không suy ra phiên tăng thì đêm tăng tiếp: holdout 0,82 (t 1,42), trễ 5 phút + 2 tick trên DEV chỉ 0,68. " + GEN_LIM,
     P_(), "rejected", ev_c("structural_H1__O9_long_intrapos_POSTHOC"), ["Lou, Polk, Skouras (2019), JFE 134(1)"], "strategy")

# ------------------------------------------------------------------ rejected families worth teaching
card("fam_rvol_filter", "Relative-volume ('in play') ORB filter", "Bộ lọc khối lượng tương đối cho ORB",
     "Chỉ chạy ORB15 khi khối lượng 15 phút đầu ≥ 1; 1,5; 2 lần trung bình 14 phiên. Kết quả càng tệ khi ngưỡng càng cao.",
     r"RV=V_{09:00-09:15}/\overline{V}_{14}", V_(("RV", "khối lượng tương đối")), "RV = 1,8 → theo bộ lọc thì giao dịch; thực tế đây thường là phiên đảo chiều.",
     "—", "Giải thích: khối lượng mở cửa cao ở VN30F thường là phiên nhiễu/đảo chiều.",
     "Không suy ra khối lượng lớn đầu phiên báo hiệu xu hướng. DEV Sharpe 0,56 / 0,05 / −0,42.", P_(("ngưỡng", "1; 1,5; 2")), "rejected",
     ev_f("intraday_orbfilter__ORB15_rvol_ge1.0", "intraday_orbfilter"), SRC_ORB, "family")
card("fam_index_confirm", "VN30 index confirmation of ORB", "Xác nhận ORB bằng chỉ số VN30",
     "Chỉ vào lệnh ORB khi chỉ số VN30 cũng phá biên cùng chiều. Làm chậm lệnh và giảm Sharpe vì hợp đồng tương lai đi trước chỉ số.",
     r"C^{F}_t>H^{F}_{OR}\;\wedge\;C^{I}_t>H^{I}_{OR}", V_(("F", "hợp đồng tương lai"), ("I", "chỉ số VN30")), "—", "Từ 2020-05 (có dữ liệu chỉ số).",
     "Giải thích vì sao không chờ chỉ số xác nhận.", "Không suy ra chờ chỉ số giúp lọc phá vỡ giả. PBO họ 0,961.", P_(), "rejected",
     ev_f("intraday_orbidx__ORB15_idx_concurrentOR", "intraday_orbidx"), SRC_ORB, "family")
card("fam_leadlag_fade", "Futures-index basis fade", "Đánh ngược chênh lệch tương lai - chỉ số",
     "Khi chênh lệch lợi suất tương lai - chỉ số trong vài nến lệch quá 2-3 độ lệch chuẩn thì đánh ngược. Lỗ ngay cả trước phí.",
     r"z=\frac{\sum_{k}(r^F-r^I)}{\sigma_{20}},\;pos=-\operatorname{sign}(z)\mathbb{1}\{|z|>z^*\}", V_(("z", "độ lệch chuẩn hoá")), "—", "Nến 5 phút, từ 2020-05.",
     "Giải thích: chỉ số đuổi theo tương lai, không phải ngược lại; phần lợi nằm ở chỉ số, không giao dịch được.",
     "Không suy ra chênh lệch lớn sẽ đóng lại bằng giá tương lai. 8/8 biến thể Sharpe âm.", P_(("z*", "2; 3"), ("k", "1; 3 nến")), "rejected",
     ev_f("structural_H2__LL_k3_z2_h3", "structural_H2"), ["Kết quả nội bộ desk structural"], "family")
card("fam_carry", "Basis / term-structure carry", "Carry theo basis và cấu trúc kỳ hạn",
     "Giữ vị thế theo dấu của basis (chỉ số - tương lai) hoặc chênh F1-F2 năm hoá. Không biến thể nào đạt t 2.",
     r"c_1=\frac{I-F_1}{F_1}\cdot\frac{365}{\tau_1}", V_(("I", "chỉ số"), ("F_1", "giá F1M"), ("\\tau_1", "số ngày đến đáo hạn")), "—", "—",
     "Giải thích vì sao basis không là tín hiệu giao dịch.", "Không suy ra basis chiết khấu là tín hiệu mua. PBO họ 0,724.", P_(("ngưỡng", "0; 5%")), "rejected",
     ev_f("structural_H3__carry_c1_th5_d", "structural_H3"), ["Koijen, Moskowitz, Pedersen, Vrugt (2018), Carry, JFE 127(2)"], "family")
card("fam_overnight_reversal", "Overnight reversal of the intraday move", "Đảo chiều qua đêm của biến động trong phiên",
     "Bán qua đêm sau phiên tăng (hoặc mua sau phiên giảm). Ở VN30F qua đêm tiếp diễn chiều trong phiên, nên quy tắc lỗ nặng.",
     r"pos=-\operatorname{sign}(C_{14:20}/O-1)", V_(), "—", "—", "Giải thích hiện tượng tiếp diễn qua đêm.",
     "Không suy ra phiên tăng mạnh thì sáng hôm sau giảm. DEV Sharpe −2,50.", P_(), "rejected",
     ev_f("structural_H1__O3_short_intrapos", "structural_H1"), ["Lou, Polk, Skouras (2019), JFE 134(1)"], "family")
card("fam_exit_targets", "Profit targets and time stops on ORB", "Chốt lời cố định và dừng theo thời gian cho ORB",
     "Chốt lời ở 1 hoặc 2 lần biên OR, hoặc thoát nếu sau N nến chưa lãi. Đều làm giảm Sharpe vì cắt mất các phiên xu hướng mạnh.",
     r"TP=entry\pm mW,\;m\in\{1,2\}", V_(("W", "biên OR")), "—", "—", "Giải thích: lợi nhuận ORB tập trung ở ít phiên xu hướng dài.",
     "Không suy ra chốt lời sớm làm chiến lược an toàn hơn.", P_(("m", "1; 2"), ("N", "6; 12")), "rejected",
     ev_f("risk_exit__f1", "risk_exit"), SRC_ORB, "family")
card("fam_regime_kelly", "Regime filters, Kelly and drawdown-control sizing", "Lọc chế độ thị trường, Kelly và cắt khối lượng khi sụt giảm",
     "Bỏ phiên sau cú sốc >5% hoặc khi biến động ở top 10%; định cỡ Kelly 1/4; giảm nửa khi lỗ 60 phiên. Không cải thiện ORB15.",
     r"L=\mathrm{clip}(0.25\,\mu/\sigma^2,0,5)", V_(("\\mu,\\sigma^2", "trung bình, phương sai lợi suất quá khứ")), "—", "—",
     "Giải thích vì sao không dùng các lớp phủ này.", "Không suy ra né phiên biến động mạnh giúp ORB tốt hơn: ORB kiếm nhiều nhất ở chính các phiên đó.", P_(), "rejected",
     ev_f("risk_size__a_kelly", "risk_size"), ["Thorp (2006), The Kelly Criterion in Blackjack, Sports Betting and the Stock Market"], "family")

# ------------------------------------------------------------------ validation concepts
card("sharpe", "Sharpe ratio (annualised, daily)", "Tỷ số Sharpe",
     "Lãi trung bình mỗi phiên chia độ lệch chuẩn lãi mỗi phiên, nhân √252. Tính cả các phiên không giao dịch (lãi 0). Đây là lãi trên một đơn vị biến động, không phải mức lãi.",
     r"SR=\frac{\bar{x}}{s_x}\sqrt{252}", V_(("x", "lãi/lỗ ròng mỗi phiên (điểm)"), ("s_x", "độ lệch chuẩn")),
     "ORB15 trên DEV: lãi TB 1,17 điểm/phiên, độ lệch chuẩn 10,4 → SR = 1,17/10,4·15,87 ≈ 1,78.", "Cần ít nhất vài năm dữ liệu; nên đọc kèm t Newey-West.",
     "So sánh chiến lược có mức rủi ro khác nhau.", "Không suy ra Sharpe cao nghĩa là không lỗ: Sharpe 1,8 vẫn có thể có năm lỗ và sụt giảm trên 150 điểm.",
     P_(("hệ số năm", "√252")), "validated", NULL, ["Sharpe (1994), The Sharpe Ratio, JPM 21(1)", "Lo (2002), The Statistics of Sharpe Ratios, FAJ 58(4)"], "concept")
card("nw_t", "Newey-West t-statistic", "Thống kê t Newey-West",
     "Lãi trung bình chia sai số chuẩn có hiệu chỉnh tự tương quan 5 phiên. Ngưỡng 3 (thay cho 2) vì đã thử nhiều quy tắc.",
     r"t=\frac{\bar{x}}{\sqrt{\hat{\Omega}/T}},\;\hat{\Omega}=\hat\gamma_0+2\sum_{k=1}^{5}\left(1-\tfrac{k}{6}\right)\hat\gamma_k",
     V_(("\\hat\\gamma_k", "tự hiệp phương sai trễ k"), ("T", "số phiên")), "SR 1,78 trên 5,6 năm → t ≈ 4,4.", "Phiên độc lập yếu; mẫu đủ dài.",
     "Kiểm tra lãi trung bình có khác 0 thật không.", "Không suy ra t > 3 là đủ: t không tính việc đã thử 88 quy tắc; xem DSR và PBO.",
     P_(("lag", "5"), ("ngưỡng", "3,0")), "validated", NULL, ["Newey & West (1987), Econometrica 55(3)", SRC_VAL[2]], "concept")
card("dsr", "Deflated Sharpe Ratio", "Tỷ số Sharpe giảm phát (DSR)",
     "Xác suất Sharpe thật lớn hơn Sharpe cao nhất kỳ vọng do may mắn khi đã thử N quy tắc. Đạt khi ≥ 0,95. Vòng này N = 88, ngưỡng Sharpe năm ≈ 3,2; không ứng viên nào đạt.",
     r"DSR=\Phi\!\left(\frac{(\widehat{SR}-SR_0^*)\sqrt{T-1}}{\sqrt{1-\gamma_3\widehat{SR}+\frac{\gamma_4-1}{4}\widehat{SR}^2}}\right),\;SR_0^*=\sqrt{V}\left((1-\gamma_E)\Phi^{-1}(1-\tfrac1N)+\gamma_E\Phi^{-1}(1-\tfrac{1}{Ne})\right)",
     V_(("N", "số phép thử độc lập"), ("V", "phương sai Sharpe giữa các phép thử"), ("\\gamma_3,\\gamma_4", "độ lệch, độ nhọn")),
     "N = 88, √V = 1,29 → SR0* ≈ 3,20/năm; Sharpe 2,34 cho DSR ≈ 0,007.", "Phải đếm mọi phép thử, kể cả thất bại.",
     "Phạt việc chọn quy tắc tốt nhất trong nhiều lần thử.", "Không suy ra DSR thấp nghĩa là chiến lược vô dụng; nó nghĩa là chưa phân biệt được với may mắn. Kết quả nhạy với cách đếm N và V.",
     P_(("ngưỡng", "0,95"), ("N", "88 (khác: 111; 32 cụm)")), "validated", NULL, [SRC_VAL[0]], "concept")
card("pbo", "Probability of Backtest Overfitting (CSCV)", "Xác suất quá khớp kiểm định lịch sử (PBO)",
     "Chia dữ liệu DEV thành 16 khối, xét mọi cách chia đôi; đo tỷ lệ lần quy tắc tốt nhất nửa trong mẫu rơi xuống dưới trung vị ở nửa còn lại. Đạt khi < 0,2.",
     r"PBO=\frac{\#\{\lambda_c\le0\}}{\binom{16}{8}},\;\lambda_c=\ln\frac{\omega_c}{1-\omega_c}", V_(("\\omega_c", "thứ hạng ngoài mẫu tương đối")),
     "Họ bộ lọc ORB: PBO 0,258 → chọn bộ lọc tốt nhất trên DEV thường không lặp lại.", "Cần ≥ 2 biến thể cùng họ.",
     "Đo độ tin cậy của việc chọn tham số trong một họ quy tắc.", "Không suy ra PBO thấp là có lợi nhuận: họ lead-lag có PBO 0 nhưng mọi biến thể đều lỗ.",
     P_(("S", "16"), ("ngưỡng", "0,2")), "validated", NULL, [SRC_VAL[1]], "concept")
card("holdout", "Holdout (out-of-sample) test", "Kiểm tra ngoài mẫu (holdout)",
     "Dữ liệu từ 2024-07-01 không được các nhóm nghiên cứu xem; chỉ hội đồng đánh giá một lần. Đạt khi Sharpe > 0, t ≥ 1,5 và ≥ 40% Sharpe DEV.",
     r"SR_{HO}>0,\;t_{HO}\ge1.5,\;SR_{HO}\ge0.4\,SR_{DEV}", V_(("HO", "giai đoạn ngoài mẫu"), ("DEV", "giai đoạn phát triển")),
     "ORB15: DEV 1,78; holdout 1,58 (t 2,52) → đạt. Noise area: DEV 1,99; holdout 0,16 → loại.", "Chỉ có giá trị nếu giả thuyết không đến từ dữ liệu holdout.",
     "Kiểm tra cuối cùng trước khi công bố.", "Không suy ra holdout đạt là chắc chắn: 2,4 năm vẫn là mẫu ngắn; holdout đã bị nhiễm (như quy tắc thứ Ba-thứ Tư) thì không có giá trị.",
     P_(("bắt đầu", "2024-07-01")), "validated", NULL, ["López de Prado (2018), Advances in Financial Machine Learning, Wiley, ch. 11-12"], "concept")
card("breakeven_slippage", "Break-even slippage", "Trượt giá hòa vốn",
     "Số tick trượt giá mỗi chiều làm lãi kỳ vọng mỗi lệnh về 0. Yêu cầu ≥ 2 tick vì người dùng tự đặt lệnh.",
     r"s^*=\frac{\bar{g}-2\cdot0.057}{2\cdot0.1}\ \text{tick/chiều}", V_(("\\bar{g}", "lãi gộp TB mỗi lệnh (điểm)"), ("0{,}057", "phí mỗi chiều (điểm)")),
     "ORB15: lãi gộp 1,49 điểm/lệnh → s* ≈ 6,9 tick/chiều.", "Tính trên DEV.", "Cho biết chiến lược chịu được bao nhiêu trượt giá.",
     "Không suy ra trượt giá hòa vốn cao là đủ: trễ 5 phút còn làm đổi giá vào/ra; xem Sharpe trễ 5 phút + 2 tick.",
     P_(("tick", "0,1 điểm"), ("phí", "0,057 điểm/chiều")), "validated", NULL, ["Harvey & Liu (2015), Backtesting, JPM"], "concept")
card("edge_health", "Edge health monitor", "Sức khoẻ edge",
     "Theo dõi Sharpe 250 phiên gần nhất và CUSUM trên lãi chuẩn hoá. Báo động thì giảm nửa khối lượng; báo động lần hai hoặc t 2 năm < 1 thì ngừng.",
     r"S_t=\max\!\left(0,S_{t-1}+\frac{\mu_0}{\hat\sigma}-z_t-k\right),\;k=0.5\frac{\mu_0}{\hat\sigma},\;h=5",
     V_(("z_t", "lãi phiên chuẩn hoá"), ("\\mu_0", "lãi kỳ vọng khi edge còn"), ("h", "ngưỡng báo động")),
     "Ví dụ minh hoạ: Sharpe 250 phiên giảm từ 1,8 xuống 0,3, CUSUM tăng dần; khi S_t vượt 5 thì giảm nửa khối lượng.", "Quy tắc phải được đóng băng; chỉ theo dõi, không chỉnh tham số.",
     "Phát hiện edge suy yếu sau khi công bố.", "Không suy ra chưa báo động là edge còn nguyên: CUSUM phản ứng chậm, thường sau vài tháng lỗ.",
     P_(("cửa sổ", "250 phiên"), ("h", "5")), "validated", NULL, ["Page (1954), Continuous inspection schemes, Biometrika 41"], "concept")
json.dump(cards, open(f"{H}/strategy_cards.json", "w"), ensure_ascii=False, indent=1)
print(len(cards), "cards;", {k: sum(c["status"] == k for c in cards) for k in ("validated", "experimental", "rejected")})
