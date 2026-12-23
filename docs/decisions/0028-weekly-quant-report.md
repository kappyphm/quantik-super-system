# Báo cáo định lượng tuần cho từng cổ phiếu

Analysis dựng báo cáo định lượng tuần cho từng cổ phiếu, khổ 16:9, chốt ở phiên cuối của tuần gần nhất đã kết thúc. Nội dung chỉ gồm kết quả của engine phân tích; không có nhận định vĩ mô, ngành hay định giá cơ bản. Bản mẫu nằm ở `research/2026-12-weekly-quant-report/`.

## Quyền tạo và quyền xem
- Chỉ người vận hành tạo báo cáo, qua `POST /internal/weekly-reports` với token nội bộ. Đường dẫn `/internal` không mở ra internet. Không có lịch tự chạy, người dùng cuối không tạo được.
- Báo cáo dựng xong là phát hành ngay. Tạo lại cho cùng mã và cùng tuần thì bản mới thay bản cũ.
- Chỉ gói Pro xem được, qua `GET /api/v1/weekly-reports`. Gói đọc từ identity như phòng phái sinh (ADR 0015).
- Mở báo cáo trừ một quota analysis, một lần cho mỗi tài khoản, mã và tuần. Mở lại không trừ thêm, kể cả khi báo cáo đã được dựng lại. Identity giữ việc trừ một lần này bằng `reference`, như bảng quét.
- Danh sách không trừ quota và không có điểm hay kết luận, để người xem biết trước báo cáo nào sẽ trừ quota.
- Lệnh tạo không gắn với tài khoản người dùng nên không trừ quota của ai.

## Nhịp báo cáo
- Mỗi kỳ ứng với một tuần giao dịch đã kết thúc. Giữa hai tuần liền nhau, trung vị mức đổi điểm là 4,7 và 41% số lần đổi xếp hạng, nên mỗi kỳ có nội dung mới.
- Mức đổi dưới 5 điểm được ghi là chưa đáng kể. Khuyến nghị đổi ở 27% số tuần trong khi tầm dự báo là 10 phiên, nên báo cáo trình bày trạng thái và không trình bày việc đổi nhãn như một tín hiệu.
- Mỗi kỳ công khai kết quả các dải dự báo cũ đã đủ 10 phiên.

## Nội dung
- Mười ba trang: bìa, tóm tắt, thay đổi trong tuần, sức mạnh tương đối, cổ phiếu cùng nhịp, biến động, thanh khoản, dự báo 10 phiên, kiểm chứng dự báo, phép thử quy luật lặp lại, kịch bản, mức giá, phương pháp và giới hạn.
- Nhóm cùng nhịp chọn bằng tương quan lợi suất sau khi trừ VN-Index, không dùng phân ngành. Phép đo này chỉ mô tả, không tham gia chấm điểm, nên không trái ADR 0004.
- Mùa vụ và giai đoạn tương tự không đạt kiểm chứng, nên chỉ xuất hiện như phép thử và không tham gia điểm số hay dự báo.
- Chữ sinh bằng luật cố định từ số liệu, không dùng mô hình ngôn ngữ. Cùng dữ liệu đầu vào cho ra cùng báo cáo.
- Xác suất tăng giá không xuất hiện vì chưa được hiệu chỉnh. Trang phương pháp nêu IC từng thành phần và giới hạn kiểm định.

## Dùng lại engine và hợp đồng phân tích
- Engine: gọi `build_deep_report` nguyên bản cho phiên chốt tuần này và tuần trước. Không có công thức chấm điểm thứ hai.
- Hợp đồng: `report` của báo cáo tuần là `AnalysisReport` với `report_type: weekly`. `deep` là `DeepReport` tại phiên chốt. Khối `weekly` (`WeeklyReport`) chỉ mang phần `DeepReport` không có.
- Lời của báo cáo nằm trong `weekly.narrative`, do service sinh, để web và bản in có cùng nội dung.
- Hợp đồng không có PDF. Web dựng các trang từ JSON và bản in là bản in của trang đó. Bước soát chữ tự động chạy trong kiểm thử của web.

| Nội dung | Nguồn |
|---|---|
| Điểm, thành phần, trọng số, hệ số thị trường | `final_score` |
| Dải 10 phiên, phân bố cuối kỳ, VaR, CVaR | `research`, `simulation_risk` |
| Mức giảm từ đỉnh, biến động, GARCH, beta, dòng tiền, hỗ trợ, kháng cự | `research.drawdown`, `modules` |
| Thanh khoản, chi phí, kế hoạch giao dịch | `liquidity`, `cost`, `trade_plan` |
| Thay đổi trong tuần | `weekly.previous`, `weekly.change` |
| Điểm các tuần, dải cũ và kết quả thật | `weekly.history`, `weekly.band_check` |
| So với VN-Index, giao dịch theo tuần | `weekly.relative` |
| Biến động 12 tháng, thời gian thoát vị thế | `weekly.volatility`, `weekly.exit` |
| Nón 10 phiên đã giãn | `weekly.cone` |
| Phát lại 5 phiên | `weekly.scenarios` |
| Bảng kỳ vọng dừng lỗ và mục tiêu | `weekly.plan_grid` |
| Nhóm cùng nhịp, phép thử quy luật | `weekly.peers`, `weekly.patterns`, có thể null |

- `research.cone` là phân vị mô phỏng gốc, còn `simulation_risk` đã giãn 1,28 lần. `weekly.cone` giãn cả nón theo cùng hệ số để hai chỗ khớp nhau.
- `weekly` theo nguyên tắc không chứa giá của ADR 0021: chỉ có lợi suất, tỷ lệ, điểm và ngày. Giao dịch theo tuần ghi bằng tỷ lệ so với ADV20.

## Dữ liệu
- Giá lấy trực tiếp từ nguồn chính thức cho mỗi lần dựng và xoá khi dựng xong.
- Biểu đồ giá thể hiện bằng lợi suất. Báo cáo chỉ nêu bằng đồng giá đóng cửa kỳ báo cáo và các mức giá.
- Kịch bản tuần tới dùng các khối 5 phiên có thật, không dùng đường giá đi đều vì đường đó hạ biến động và làm điểm tăng sai.

## Điều kiện trước khi làm trong service
- Hợp đồng `packages/contracts/analysis.openapi.json` được duyệt qua PR riêng.
- Báo cáo tuần truyền sàn của mã vào engine. Báo cáo phân tích thường tính mọi mã theo biên độ và bước giá HOSE.
- Nguồn giá đáp ứng được khối lượng tải của nhóm cùng nhịp: khoảng 57 mã, 240 phiên mỗi mã, cho mỗi lần dựng. Dữ liệu chỉ nằm trong bộ nhớ của lượt dựng, không lưu lại.
- Engine được kiểm định trên UPCOM trước khi phát hành cho mã UPCOM. Trước đó service từ chối mã UPCOM (`QUANTIK_WEEKLY_EXCHANGES`).
- Danh sách mã dùng để tìm nhóm cùng nhịp được chốt (`QUANTIK_WEEKLY_PEER_SYMBOLS`, để trống là tắt khối này).
