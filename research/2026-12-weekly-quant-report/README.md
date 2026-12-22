# Báo cáo định lượng tuần cho từng cổ phiếu

Bản mẫu 11 trang khổ 16:9, dựng từ engine nguyên bản `services/analysis/app/deep.py` (chính sách `absolute-deep-2`). Chữ trên trang sinh bằng luật từ số liệu, không có nhận định vĩ mô, ngành hay định giá cơ bản. Đề xuất đưa vào sản phẩm nằm ở `docs/decisions/0028-weekly-quant-report.md`.

## Chạy

Cần Python 3.12 trở lên, Node, `playwright` và hai gói phông `@fontsource/ibm-plex-sans`, `@fontsource/source-serif-4` (giấy phép OFL) cài ở một thư mục ngoài repo.

| Biến | Ý nghĩa |
|---|---|
| `WEEKLY_DATA_DIR` | Thư mục tạm ngoài repo chứa nến ngày. Xoá sau khi dựng xong. |
| `WEEKLY_FONT_DIR` | Thư mục `node_modules` chứa hai gói phông |
| `WEEKLY_SOURCE` | Tên nguồn giá in ở chân trang |

1. `python3 fetch.py 2024-07 2026-12 ACV VNINDEX`: tải nến ngày từ CafeF.
2. `python3 report.py ACV UPCOM /tmp/acv.html`: chạy engine và dựng HTML, khoảng 15 giây một mã.
3. `node render.js /tmp/acv.html /tmp/acv.pdf`: soát chữ rồi xuất PDF. Có lỗi thì không ghi PDF.

`render.js` dừng khi có chữ dưới sàn cỡ, tràn lề, đè nguồn, chữ chồng chữ, đường biểu đồ chạy qua chữ, tương phản thấp, giá trị hỏng hoặc trang bỏ trống.

## Kết quả đo

`cadence.py`: 18 mã, 1.367 lần chấm cuối tuần, 04/07/2025 đến 18/12/2026.

| Khoảng cách hai kỳ | Trung vị mức đổi điểm | Đổi xếp hạng | Đổi khuyến nghị |
|---|---|---|---|
| 1 tuần | 4,7 | 41% | 27% |
| 2 tuần | 7,4 | 53% | 36% |
| 4 tuần | 10,1 | 65% | 48% |

Dải 90% chứa lợi suất thật sau 10 phiên ở 93,5% số lần (1.244/1.331).

`replay_check.py`: 150 tuần của ACV, FPT, VIC, HPG, VCB, SSI. Điểm thật tuần sau nằm trong dải 5–95% của phép phát lại ở 87% số lần. Phép phát lại hơi lạc quan: đổi điểm trung bình +1,7 so với thực tế −0,6.

## Giới hạn

- Giá CafeF có bước điều chỉnh sai ở GMD, KDH, MWG và VPB; bốn mã này không nằm trong phép đo.
- Engine được kiểm định trên HOSE và HNX, chưa kiểm định trên UPCOM.
- Các cửa sổ 10 phiên và các khối 5 phiên chồng nhau, nên số quan sát độc lập ít hơn số dòng.
