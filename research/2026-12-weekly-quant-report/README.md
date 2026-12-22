# Báo cáo định lượng tuần cho từng cổ phiếu

Bản mẫu 13 trang khổ 16:9, dựng từ engine nguyên bản `services/analysis/app/deep.py` (chính sách `absolute-deep-2`). Chữ trên trang sinh bằng luật từ số liệu, không có nhận định vĩ mô, ngành hay định giá cơ bản. Đề xuất đưa vào sản phẩm nằm ở `docs/decisions/0028-weekly-quant-report.md`.

## Chạy

Cần Python 3.12 trở lên, Node, `playwright` và hai gói phông `@fontsource/ibm-plex-sans`, `@fontsource/source-serif-4` (giấy phép OFL) cài ở một thư mục ngoài repo.

| Biến | Ý nghĩa |
|---|---|
| `WEEKLY_DATA_DIR` | Thư mục tạm ngoài repo chứa nến ngày. Xoá sau khi dựng xong. |
| `WEEKLY_FONT_DIR` | Thư mục `node_modules` chứa hai gói phông |
| `WEEKLY_SOURCE` | Tên nguồn giá in ở chân trang |

1. Tải nến ngày từ CafeF:
   - `python3 fetch.py 2013-01 2026-12 VNINDEX ACV`: lịch sử dài cho trang quy luật lặp lại. Mã có ít hơn khoảng 4 năm dữ liệu thì báo cáo bỏ trang này.
   - `python3 fetch.py 2025-08 2026-12 HVN SCS ...`: các mã để tìm nhóm cùng nhịp, cần ít nhất 240 phiên. Mọi file trong thư mục dữ liệu đều được đưa vào so sánh.
2. `python3 report.py ACV UPCOM /tmp/acv.html`: chạy engine và dựng HTML, khoảng 15 giây một mã.
3. `node render.js /tmp/acv.html /tmp/acv.pdf`: soát chữ rồi xuất PDF. Có lỗi thì không ghi PDF.

`render.js` dừng khi có chữ dưới sàn cỡ, tràn lề, đè nguồn, chữ chồng chữ, đường biểu đồ chạy qua chữ, tương phản thấp, giá trị hỏng hoặc trang bỏ trống.

`python3 payload.py ACV UPCOM /tmp/acv.json` xuất cùng kỳ báo cáo theo hợp đồng `packages/contracts/analysis.openapi.json` và dừng khi dữ liệu không khớp hợp đồng. Cần gói `jsonschema`.

## Kết quả đo

`cadence.py` (dữ liệu từ 2024-07): 18 mã, 1.367 lần chấm cuối tuần, 04/07/2025 đến 18/12/2026.

| Khoảng cách hai kỳ | Trung vị mức đổi điểm | Đổi xếp hạng | Đổi khuyến nghị |
|---|---|---|---|
| 1 tuần | 4,7 | 41% | 27% |
| 2 tuần | 7,4 | 53% | 36% |
| 4 tuần | 10,1 | 65% | 48% |

Dải 90% chứa lợi suất thật sau 10 phiên ở 93,5% số lần (1.244/1.331).

`replay_check.py`: 150 tuần của ACV, FPT, VIC, HPG, VCB, SSI. Điểm thật tuần sau nằm trong dải 5–95% của phép phát lại ở 87% số lần. Phép phát lại hơi lạc quan: đổi điểm trung bình +1,7 so với thực tế −0,6.

`context_check.py`: ACV, FPT, VIC, HPG, VCB, SSI, so với 57 mã.

| Phép đo | Kết quả | Cách dùng trong báo cáo |
|---|---|---|
| Nhóm cùng nhịp | Tương quan phần riêng ở hai nửa 120 phiên liên hệ với nhau 0,58–0,83. Nhóm giữ được liên hệ ở 5/6 mã, trừ VIC. | Một trang riêng |
| Giai đoạn tương tự | 757 thời điểm: điểm Brier của hướng giá 0,271, kém tỷ lệ nền 0,246. Độ rộng không hơn biến động 20 phiên. | Chỉ trình bày như phép thử |
| Mùa vụ | p của tháng mạnh nhất: 0,46; 0,86; 0,04; 0,28; 0,06; dưới 0,01 (SSI). Thứ tự tháng ở hai nửa lịch sử liên hệ yếu, từ −0,43 đến 0,41. | Chỉ trình bày như phép thử |

## Giới hạn

- Giá CafeF có bước điều chỉnh sai ở GMD, KDH, MWG và VPB; bốn mã này không nằm trong phép đo.
- Engine được kiểm định trên HOSE và HNX, chưa kiểm định trên UPCOM.
- Các cửa sổ 10 phiên và các khối 5 phiên chồng nhau, nên số quan sát độc lập ít hơn số dòng.
- Danh sách mã so nhịp là danh sách chọn tay các mã thanh khoản cao, chưa phải toàn thị trường.
- VIC chiếm tỷ trọng lớn trong VN-Index, nên phần riêng của các mã khác lệch âm so với VIC một cách cơ học.
