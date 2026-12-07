# Đặc tả kỹ thuật Quant Screening toàn sàn

## Trạng thái và mục tiêu

Đặc tả này điều chỉnh lõi nghiên cứu và thiết kế tích hợp. Scheduler, API và board public hiện hành tiếp tục chạy đường phục vụ của chúng cho đến khi có bản phát hành được nghiệm thu. Mô hình này là đích của board public, thứ tự tích hợp ghi tại [ADR 0012](../decisions/0012-screening-quant-board.md).

Screening xếp hạng cổ phiếu HOSE, HNX và UPCoM theo cơ hội và rủi ro. Board có tối đa năm mã mỗi nhóm cùng mốc dữ liệu, lý do chọn và thao tác mở Quant. Đơn vị nghiên cứu là một mã tại một mốc ra quyết định. Hiệu quả được đo trên quyết định có thể thực thi sau phí và rủi ro.

Screening sở hữu pipeline, lịch, adapter, kho đánh giá và phiên bản mô hình. Web chuyển symbol qua đường dẫn Analysis hiện hành khi người dùng bấm mã. Analysis lấy dữ liệu riêng, xác thực quota qua Identity và tạo báo cáo bằng engine riêng. Các kết nối nguồn được cấp trong từng container. Quyền dùng chung một key vnstock cần được xác minh trên hai SDK home độc lập.

## Dữ liệu và mốc quyết định

Mỗi lần quan sát mang định danh mã ổn định, sàn, thời điểm hiệu lực, thời điểm thông tin khả dụng, nguồn, phiên bản và đơn vị. Mỗi lượt có scheduled cutoff, watermark dữ liệu và thời điểm công bố. Dùng lịch thực tế từng sàn gồm nghỉ lễ, các giai đoạn khớp lệnh và đóng cửa bất thường.

| Cutoff giờ Việt Nam | Thông tin đủ điều kiện | Khớp mô phỏng sớm nhất |
| --- | --- | --- |
| 09:00 | Phiên hoàn tất trước đó và thông tin đã công bố trước cutoff | Sau khi board được công bố và qua độ trễ phản ứng |
| 12:00 | Dữ liệu buổi sáng đã sẵn sàng trước cutoff | Sau khi phiên chiều mở lại và board được công bố |
| 16:00 | Dữ liệu cuối ngày hoàn tất đã sẵn sàng trước cutoff | Cơ hội giao dịch hợp lệ ở phiên sau |

Universe được dựng theo thời điểm, gồm các mã chuyển sàn và hủy niêm yết trong lịch sử. Kiểm tra OHLCV, dữ liệu trùng, giá và khối lượng, đồng tiền và đơn vị, sự kiện quyền, chênh thời gian giữa mã và benchmark. Phân biệt không có giao dịch, tạm ngừng và thiếu nguồn. Tín hiệu giá dùng dữ liệu điều chỉnh đúng vintage. Định giá khớp dùng giá giao dịch thực và tham chiếu theo sàn. Thanh khoản dùng giá trị khớp thực nếu khả dụng. Spike khối lượng tại 12:00 dùng cửa sổ phiên sáng tương đương.

Market data, nhãn từng mã và danh mục mô phỏng chỉ dùng trong bộ nhớ. Metadata lineage, thống kê tổng hợp và điểm đã công bố được lưu theo phạm vi ADR. Digest manifest chỉ giúp xác minh input khi có thể tải lại đúng vintage. Nguồn chỉ cấp lịch sử mới nhất được dùng cho khảo sát tái dựng, với trạng thái riêng so với backtest đúng vintage.

### Adapter dữ liệu point-in-time

`app/research/data.py` nạp danh sách niêm yết và nến ngày một lần cho mỗi lượt, giữ trong bộ nhớ.

- Nến ngày khả dụng lúc 15:00 cộng độ trễ công bố của nguồn, mặc định 30 phút (cấu hình `QUANTIK_PUBLICATION_LAG_MINUTES`). Đây là giả định chưa kiểm chứng theo nguồn: DNSE công bố dữ liệu cuối ngày sau giờ đóng cửa nhưng không tài liệu hoá thời điểm chính xác; độ trễ quá ngắn sẽ gây look-ahead trong backtest, phải kiểm chứng lại theo từng nguồn trước khi gate nào dựa vào nó. Giá trong adapter là VND: chuẩn hoá đơn vị diễn ra ở tầng provider theo `price_unit` nguồn khai báo, không suy luận theo độ lớn giá (mã penny dưới 1.000 VND không phân biệt được với báo giá nghìn đồng bằng độ lớn). Kiểm tra biên độ giá chỉ áp dụng với phiên liền kề; qua khoảng trống (tạm ngừng, thiếu phiên) thì bỏ qua vì biến động tích lũy nhiều phiên và sự kiện doanh nghiệp không phải biến động một phiên. Cutoff 16:00 thấy nến của ngày, cutoff 09:00 và 12:00 chỉ thấy nến phiên trước. `bars_as_of(mã, cutoff)` chỉ trả nến có `known_at` không muộn hơn cutoff.
- Giá quy về VND. Nến bị loại kèm mã lý do khi trùng phiên mâu thuẫn, rơi vào ngày không giao dịch, giá không dương, OHLC không nhất quán, khối lượng âm hoặc biến động vượt biên độ sàn của ngày đó.
- Trạng thái phiên trong thời gian niêm yết: `TRADED`, `NO_TRADE` (khối lượng 0) và `MISSING` (nguồn không có nến). Chưa có nguồn tạm ngừng giao dịch nên tạm ngừng và thiếu nguồn cùng mang `MISSING`.
- Universe theo cutoff dựa trên các giai đoạn niêm yết. Mã hủy niêm yết có ngày hủy. Mã chuyển sàn có một bản ghi cho mỗi giai đoạn, biên độ giá theo sàn của từng ngày.
- `listing_coverage` ghi phạm vi của nguồn niêm yết. `VnstockAdapter` chỉ có danh sách hiện tại nên mang `CURRENT_ONLY`, phù hợp khảo sát tái dựng. `ListingHistoryAdapter` nhận lịch sử niêm yết từ bộ dữ liệu được cấp và mang `POINT_IN_TIME`, là điều kiện của backtest.
- Mã lỗi khi tải được ghi trong `failed`, các mã khác vẫn nạp. `coverage(cutoff)` trả tỷ lệ mã có phiên mới nhất theo từng sàn.

### Factor và nhãn

`app/research/factors.py` tính từ nến đã khả dụng tại cutoff. Phiên bản đang dùng là `pit-v2`, cần ít nhất 121 phiên trùng với VNINDEX. `pit-v1` gồm 7 factor đầu, cần 61 phiên, giữ lại để so sánh trong walk-forward.

| Factor | Định nghĩa |
| --- | --- |
| rs_20 | Lợi suất 20 phiên trừ beta × lợi suất VNINDEX 20 phiên, beta hồi quy trên 60 lợi suất ngày trước đó |
| return_5 | Lợi suất 5 phiên, đầu vào reversal |
| volatility_20 | Độ lệch chuẩn lợi suất ngày 20 phiên |
| log_value_20 | Log giá trị giao dịch trung bình 20 phiên (VND) |
| amihud_20 | Trung bình \|lợi suất ngày\| trên giá trị giao dịch tính bằng tỷ VND, 20 phiên |
| market_return_20, market_volatility_20 | Lợi suất và độ lệch chuẩn VNINDEX 20 phiên |
| momentum_120_20 | Lợi suất từ 120 phiên trước đến 20 phiên trước: động lượng trung hạn, bỏ tháng gần nhất để tách khỏi reversal ngắn hạn |
| high_120_gap | Giá đóng cửa chia giá đóng cửa cao nhất 120 phiên trừ 1: khoảng cách tới đỉnh gần |
| idio_vol_60 | Độ lệch chuẩn phần dư mô hình thị trường (alpha + beta × lợi suất VNINDEX) trên 60 lợi suất ngày |
| max_return_20 | Lợi suất ngày lớn nhất trong 20 phiên: nhu cầu kiểu xổ số |
| value_trend_5_60 | Log của giá trị giao dịch trung bình 5 phiên chia 60 phiên: dòng tiền vào gần đây |
| trend_quality_60 | R² hồi quy log giá đóng cửa theo thời gian trên 60 phiên, mang dấu của độ dốc: xu hướng đều hay giật cục |

Với `pit-v2`, mỗi factor riêng của mã được thay bằng điểm rank-Gaussian trong các mã có quan sát tại cùng cutoff: hạng trung bình khi bằng nhau, quy về phân vị chuẩn tắc (hạng − 0,5)/n. Phép biến đổi chặn ngoại lai, đưa factor về cùng thang qua các cutoff, chỉ dùng dữ liệu của cutoff đó nên không gây look-ahead. Hai factor thị trường giống nhau cho mọi mã nên giữ giá trị gốc; chúng cho phép mô hình điều chỉnh mức lợi suất kỳ vọng theo bối cảnh thị trường. Nhãn giữ lợi suất tuyệt đối vì nhóm Tốt yêu cầu dự báo ròng dương sau chi phí.

Nhãn là lợi suất gộp từ lần mua khả thi đến giá đóng cửa sau 10 phiên. Lần mua khả thi: cutoff trước 09:15 mua giá mở cửa cùng ngày, cutoff trong phiên mua giá đóng cửa cùng ngày, cutoff sau 15:00 mua giá mở cửa phiên kế tiếp. Phiên không có khối lượng hoặc khóa trần (giá thấp nhất bằng cao nhất ở biên độ) không khớp, nhãn mang lợi suất rỗng. Lệnh không khớp không được thử lại ở phiên kế tiếp: quyết định của cutoff đó là không tạo vị thế, nên mã chỉ kẹt một phiên cũng mang nhãn rỗng và làm tăng tỉ lệ abstain. Giá khớp cutoff trong phiên là giá đóng cửa xác định ở phiên ATC kết thúc 14:45; dùng giá này làm giá khớp là giả định lạc quan nhẹ. Nhãn khả dụng khi nến phiên thoát được công bố. Cờ đủ điều kiện mua yêu cầu giá trị giao dịch trung bình 20 phiên từ 1 tỷ VND và phiên gần nhất không khóa trần. `build_samples` quét lại toàn bộ nến của mã ở mỗi cutoff; thời gian chạy walk-forward trên lịch sử dài phải được đo khi chạy dữ liệu thật.

### Điểm rủi ro holder

`app/research/holder_risk.py`, phiên bản `holder-freq-v1`. Với mỗi phiên bắt đầu trong 250 phiên gần nhất mà toàn bộ cửa sổ giữ 10 phiên đã khả dụng tại cutoff, sự kiện là giá đóng cửa giảm từ 10% trở lên so với phiên bắt đầu, hoặc có phiên khóa sàn (giá thấp nhất bằng cao nhất ở biên độ giảm). Điểm là tỷ lệ cửa sổ có sự kiện, cần ít nhất 60 cửa sổ. Đây là tần suất thực nghiệm của chính mã; mức độ khớp với xác suất ngoài mẫu được đo trong walk-forward. Các cửa sổ bắt đầu mỗi phiên nên chồng lấp 9/10 với cửa sổ kề: 250 cửa sổ tương ứng khoảng 25 khối độc lập, ngưỡng 60 cửa sổ yếu hơn con số danh nghĩa, và điểm không được đọc như xác suất. Sụt giảm đo theo giá đóng cửa, bỏ qua giá thấp trong phiên, nên rủi ro người nắm giữ bị đánh giá thấp hơn thực tế; đây là giới hạn của `holder-freq-v1`. `decision_evidence` trả cờ đủ điều kiện mua và điểm rủi ro cho mọi mã niêm yết tại cutoff.

## Mô hình và quy tắc chọn

Ký hiệu F(t) là thông tin khả dụng tại cutoff, X(i,t) là vector factor. Mỗi họ factor có định nghĩa, đơn vị, độ phủ, kiểm soát thiếu và giả thuyết kinh tế. Bắt đầu với sức mạnh tương đối, reversal, biến động, liquidity và bối cảnh thị trường. Factor doanh nghiệp và vi cấu trúc có cổng riêng theo độ phủ và thời điểm công bố.

Ví dụ sức mạnh tương đối là **RS(20) = return(20) − beta × benchmark_return(20)**. Beta được tính trên dữ liệu quá khứ. Dự báo kỳ chính 10 phiên tính từ lần mua khả thi, kỳ 5 và 20 để kiểm độ nhạy. Huấn luyện bằng nhãn lợi suất gộp trên giao dịch khớp. Dùng mô hình chi phí để suy ra dự báo ròng, tính phí, thuế, trượt giá và impact một lần trong mỗi phép đo. Timestamp khả dụng của nhãn phải muộn hơn thời điểm tạo tín hiệu và đến trước hoặc đúng cutoff huấn luyện. Tình huống kẹt bán giữ nguyên vị thế trong sổ mô phỏng và định giá lại theo chính sách đã khóa.

Mô hình là ridge với intercept độc lập khỏi hệ số phạt. Fit scaling và hệ số bằng tập train. Cấu hình board (`RECOMMENDED_MODEL_CONFIG`) đặt trọng số mỗi dòng train giảm một nửa sau mỗi 60 ngày giao dịch tính lùi từ ngày train gần nhất (trọng số chuẩn hoá trung bình 1, áp vào trung bình, độ lệch chuẩn, intercept và hệ phương trình chuẩn). Hệ số phạt chọn trong lưới 0,3; 1; 3; 10; 30; 100: fit trên 80% ngày train đầu, chấm bằng rank IC trung bình theo cutoff trên 20% ngày train cuối, rồi fit lại toàn bộ tập train với hệ số đã chọn. Khi chọn, dòng train trong cửa sổ trong có nhãn khả dụng sau cutoff đầu tiên của phần kiểm tra bị loại (purge). Ma trận Gram tính một lần cho mọi hệ số phạt; một lần fit cỡ 1.500 mã × 120 ngày mất khoảng 7 giây so với 4,4 giây khi dùng hệ số phạt cố định. Hệ số phạt đã chọn ghi trong `RidgeModel.ridge`. Nhãn train phải khả dụng trước hoặc đúng cutoff đầu tiên của tập hiệu chuẩn. Phân vị phần dư dùng nhãn hiệu chuẩn đã khả dụng tại cutoff đánh giá. Mỗi nguồn phải xác nhận thứ tự khả dụng khi hai sự kiện đồng timestamp. Gradient-boosted trees là ứng viên so sánh sau khi có benchmark ngoài mẫu. Mô hình xác suất khớp cần dữ liệu thực thi phù hợp. Với dữ liệu OHLCV, dùng các kịch bản khớp bảo thủ.

Gọi F là biến nhị phân khớp lệnh, R là lợi suất ròng khi khớp và Rc là lợi suất tiền mặt. Kết quả chính sách là **X = F × R + (1 − F) × Rc**. Nhóm Tốt yêu cầu kỳ vọng ròng khi khớp dương, khả năng mua và rủi ro trong giới hạn. Xếp theo lợi ích ròng điều chỉnh khả năng khớp và tổn thất đuôi. So chính sách xếp lợi suất tuyệt đối với chính sách xếp lợi suất vượt chuẩn đã co ước lượng khi dữ liệu theo ngành mỏng. Giữ tối đa năm mã sau giới hạn tập trung đã đăng ký.

Nhóm Tránh đánh giá vị thế đang nắm giữ. Đo phần lỗ kỳ vọng vượt ngưỡng, và xác suất chưa thoát được sau một cửa sổ hợp lệ. Nhãn trên các lệnh mua đã khớp không đại diện cho mọi người đang giữ mã. Lõi nhận điểm rủi ro holder có nguồn và mốc khả dụng riêng. Phân vị phần dư của mô hình lợi suất không tự tạo xác suất kẹt bán. Chỉ gộp hai thành phần khi cách quy đổi chi phí còn thiếu vào đơn vị lợi suất được chốt. So giá trị cảnh báo với đối chứng rủi ro và nhóm cuối của chính sách chọn Tốt. Mã thiếu dữ liệu nhận mã lý do và trạng thái chưa đánh giá. Hai nhóm tối đa năm mã, mỗi mã xuất hiện một lần. Một lượt đủ dữ liệu nhưng ít tín hiệu có thể công bố ít hơn năm mã mỗi bên.

## Walk-forward và mô phỏng thực thi

- Các fold theo ngày giao dịch và giữ ba slot cùng ngày trong một fold. Fit trên phần quá khứ. Purge nhãn chồng lấn theo horizon. Hiệu chuẩn trên phần dữ liệu sau train và trước kỳ dự báo. Holdout cuối được khóa trước khi so mô hình.
- Đối chứng gồm tiền mặt, danh mục đồng trọng số khả giao dịch, momentum đơn giản và hồi quy điều chuẩn. Ablation dùng tập overlap và đo lại toàn bộ universe phục vụ để phát hiện tác động của dữ liệu thiếu. Mỗi lần thử ghi giả thuyết, horizon, chi phí, tiêu chí chấp nhận, phiên bản và seed nếu có.
- Đo rank IC, sai số dự báo, độ bao phủ phân vị và hiệu chuẩn trên toàn universe lẫn top được chọn. Đo utility ròng, drawdown, turnover, concentration, khả năng khớp và tỷ lệ abstain. So baseline trên cùng ngày, cơ hội, giả định vốn và thực thi. Dùng khoảng tin cậy paired theo khối ngày và kiểm soát thử nhiều mô hình. Ngưỡng hiệu quả kinh tế tối thiểu và chi phí stress được đăng ký trước.
- Sổ mô phỏng dùng chung tiền và vị thế cho các lượt 09:00, 12:00 và 16:00. Khớp từ thời điểm công bố cộng độ trễ. Kịch bản thực thi cung cấp giá đủ điều kiện theo bước giá và trần sàn, công suất khớp theo chiều và thời điểm chứng khoán hoặc tiền khả dụng. Sổ áp lô, sức mua, settlement, partial fill và no-fill trên đầu vào này. Giá định giá cuối kỳ cần có mốc khả dụng. Khi thiếu giá, NAV để ở trạng thái chưa định giá. Lệnh trùng chỉ được tính trên phần chênh vị thế còn cần giao dịch. Board là danh sách theo dõi. Sổ là công cụ kiểm định chính sách.
- Lát cắt nghiên cứu nhận feature, outcome và sự kiện khớp từ dữ liệu trong bộ nhớ. Bộ 21 tiêu chí nằm ngoài đường nghiên cứu, nhãn, đối chứng và fallback của mô hình này. Fixture tổng hợp kiểm tính tất định, cách ly thời gian, giới hạn hai nhóm và tính nhất quán dòng tiền. Kiểm định alpha và kiểm định chất lượng fill yêu cầu dữ liệu lịch sử phù hợp.

### Chạy nghiên cứu nội bộ

Entry point Python là app.research.study.build_research_boards. Truyền quan sát feature và nhãn gộp, các cutoff, bằng chứng đủ điều kiện mua và điểm rủi ro holder với timestamp khả dụng. Ridge và dải phần dư dùng một lần fit mỗi ngày với phiên bản cố định chậm nhất 09:00. Chi phí dự báo cố định theo thí nghiệm. Dải phần dư hiện gộp theo cửa sổ hiệu chuẩn. Điểm rủi ro holder và công suất khớp do bộ dữ liệu hoặc kịch bản đưa vào. Sổ app.research.portfolio.replay_portfolio nhận mục tiêu và cơ hội khớp, trả khớp thực hiện, số dư, vị thế và NAV khi định giá đủ.

Chạy fixture tổng hợp từ thư mục services/screening bằng lệnh sau.

    python -m unittest discover -s tests -p 'test_quant_*.py' -v

### Chạy đánh giá walk-forward

`app/research/evaluation.run_study` ghép adapter, factor, điểm rủi ro holder và lõi nghiên cứu cho một dãy cutoff, chấm từng cutoff khi nhãn đã đáo hạn. Mã mua không khớp nhận lợi suất tiền mặt bằng 0. Nhóm ngày cuối (mặc định 20%) là holdout, báo cáo riêng. Các cutoff phát triển trong khoảng một horizon trước ranh giới holdout bị loại (embargo) để cửa sổ nhãn không chạm vào holdout. `gate_evidence` chỉ đúng khi universe là `POINT_IN_TIME`; báo cáo trên `CURRENT_ONLY` thiên lệch lên do survivorship và không dùng làm bằng chứng gate.

| Chỉ số | Cách tính |
| --- | --- |
| mean_rank_ic | Trung bình Spearman giữa dự báo ròng và lợi suất ròng thực hiện, theo cutoff |
| interval_coverage | Tỷ lệ lợi suất thực hiện nằm trong dải 10%–90% |
| mean_excess_vs_equal_weight, excess_ci_95 | Nhóm Tốt trừ rổ đồng trọng số các mã đủ điều kiện mua; khoảng 95% bootstrap theo khối dài bằng horizon (tối thiểu 5 ngày) |
| mean_excess_vs_momentum | Nhóm Tốt trừ 5 mã có rs_20 cao nhất trong các mã đủ điều kiện |
| mean_avoid_minus_universe | Nhóm Tránh trừ trung bình toàn universe |
| abstain_rate | Tỷ lệ cutoff có mô hình nhưng nhóm Tốt rỗng |

Chạy trên dữ liệu nguồn, giá chỉ nằm trong bộ nhớ, chỉ ghi báo cáo tổng hợp:

    python -m app.research.backtest --start 2023-01-01 --end 2025-12-31 --listing-history listings.csv --cost 0.004 --out report.json

`--factor-version pit-v1|pit-v2` (mặc định `pit-v2`) và `--model recommended|plain` (`plain`: ridge 1,0 cố định, trọng số đều) cho phép so bản hiện tại với bản trước trên cùng lịch sử và holdout. `--warmup-days` mặc định 200 ngày lịch để đủ 121 phiên trước cutoff đầu tiên.

Không có `--listing-history` thì universe chỉ gồm mã đang niêm yết (`CURRENT_ONLY`) và kết quả lệch lên do thiếu mã đã hủy.

### Worker shadow

`app/research/shadow.run_shadow` chạy board quant tại cutoff 09:00, 12:00 và 16:00 (slot Q09, Q12, Q16) khi `QUANTIK_QUANT_SHADOW_ENABLED=true`, cùng vòng lịch với scheduler hiện tại.

- Mỗi lượt nạp khoảng 480 ngày lịch sử, fit ridge trên các cutoff 16:00 của `QUANTIK_QUANT_TRAINING_DAYS` phiên trước, hiệu chuẩn 20 ngày, dự báo cho cutoff với chi phí `QUANTIK_QUANT_ROUNDTRIP_COST`.
- Khoá theo cutoff; cutoff đã có lượt COMPLETED trả lại lượt đó.
- Lượt ở trạng thái WAITING_DATA khi thiếu VNINDEX, lỗi tải vượt 10% universe hoặc độ phủ một sàn dưới 90%.
- Lưu `quant_shadow_runs` (tham số, `params_hash`, `code_version`, nguồn, phạm vi universe, độ phủ, kết quả fold) và `quant_shadow_picks` (nhóm, hạng, dự báo ròng và dải, điểm rủi ro holder). Không lưu giá. Không đọc hay ghi `published_screenings`.

## Công bố và nghiệm thu

Một codebase Screening cho nghiên cứu, worker quét và API đọc. Tính forecast và ranking bằng cùng code thuần. Phiên bản gắn với schema factor, model, hiệu chuẩn, quy tắc chi phí và chọn mã. Promotion sau walk-forward, đánh giá holdout và shadow có đủ nhãn đã đáo hạn. Một lần retry giữ nguyên định danh lượt, cutoff và phiên bản.

Khi tích hợp live, kết quả, membership và con trỏ board cập nhật trong cùng giao dịch có fencing token. Con trỏ chỉ tiến theo thứ tự cutoff. Slot thiếu độ phủ giữ board hợp lệ gần nhất cùng timestamp và trạng thái. Smoke, backtest và shadow không cập nhật con trỏ public. Thay đổi API board cần PR hợp đồng riêng được duyệt trước khi tích hợp.

| Gate | Điều kiện nghiệm thu |
| --- | --- |
| Nguồn | Hai adapter độc lập được cấp quyền hợp lệ. Có quota còn dư khi quét và Analysis chạy đồng thời. Kiểm chứng PIT và độ phủ mỗi sàn, riêng cho từng slot. |
| Dự báo | Hiệu chuẩn và sai số ngoài mẫu đạt tiêu chí đăng ký trước. Mẫu thiếu và trường hợp chưa đủ số sự kiện có trạng thái rõ. |
| Chính sách | Cận dưới khoảng tin cậy của hiệu quả tăng thêm sau chi phí vượt ngưỡng đã khóa. Nhóm Tránh cải thiện giá trị cảnh báo so với đối chứng. Có đo stress chi phí và lệnh mắc kẹt. |
| Vận hành | Qua replay, retry, duplicate trigger, worker hết lease, dữ liệu đến muộn và rollback. Qua đường domain, proxy, xác thực và mở Analysis bằng mã đã chọn. |

## Tài liệu nghiên cứu

- Dự báo cross-sectional và kiểm thử mô hình. [Gu–Kelly–Xiu](https://academic.oup.com/rfs/article/33/5/2223/5758276) · [Jane Street Real-Time Market Data Forecasting](https://www.kaggle.com/competitions/jane-street-real-time-market-data-forecasting/overview/abstract/abstract)
- Kiểm soát factor dư thừa và thử nghiệm nhiều giả thuyết. [Feng–Giglio–Xiu](https://doi.org/10.1111/jofi.12883) · [Harvey–Liu](https://arxiv.org/abs/2006.04269)
- Tính chi phí và xây danh mục qua nhiều mốc. [AQR Trading Costs](https://www.aqr.com/insights/research/working-paper/trading-costs) · [Boyd và cộng sự](https://arxiv.org/abs/1705.00109) · [Citadel Equity Quantitative Research](https://www.citadel.com/careers/career-perspectives/inside-eqr-alpha-research/)
- Điều kiện dữ liệu và kiểm thử hệ thống. [Kết nối Vnstock](https://www.vnstocks.com/docs/vnstock/v6/cai-dat) · [Jane Street Engineering](https://blog.janestreet.com/getting-from-tested-to-battle-tested/)
