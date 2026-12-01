# Luồng quét lọc toàn sàn hiện tại

## Lịch chạy (`service/scheduling.py:104-112`)
Mỗi phiên giao dịch tạo 5 task theo slot:
- INGEST AM 11:30, INGEST PM 16:00: nạp dữ liệu.
- SCREEN AM 11:30, SCREEN PM 15:00: chấm điểm.
- SNAPSHOT PM 16:10: dựng snapshot cho phân tích.
- TRAIN cuối tuần 18:00: huấn luyện mô hình.

## Cào dữ liệu (`service/ingestion.py`, `service/vnstock_provider.py`)
- Nguồn: vnstock thế hệ 6, nguồn DNSE (`vnstock_provider.py:1,34`), có cổng giới hạn tần suất theo phút/giờ/ngày/tháng (`ingestion.py:98-99`, bảng `provider_gates`, `provider_calls`).
- Universe toàn sàn lấy từ `VnstockProvider.universe()` (`vnstock_provider.py:117`); lịch sử giá từng mã từ `history()` (`vnstock_provider.py:149`).
- Lịch sử giá được chuẩn hoá (`service/market_data.py:60` `normalize_history`) rồi LƯU vào bảng `history_revisions` (`market_data.py:176` `save_history`, `models.py:217`). Manifest phiên lưu ở `data_manifests` (`models.py:235`), universe ở `universe_versions` (`models.py:227`).
- VI PHẠM rule mới: toàn bộ lịch sử giá thô được lưu trữ bền trong DB. Hệ mới không lưu giá, lấy trực tiếp từ vnstock khi cần.

## Chấm điểm (`service/screening.py:99` `run_screening`, `service/quant/screening_legacy.py`)
- `FeatureEngine.compute_features` (`screening_legacy.py:15`) tính đặc trưng; `ScreeningEngine` chấm 3 nhóm: mạnh (`screen_strong:247`), tích luỹ (`screen_accumulation:317`), phân phối (`screen_distribution:393`); `MarketAnalyzer` (`:643`) cho bối cảnh thị trường và điều chỉnh theo chế độ (`RegimeAdjustment:1051`).
- Kết quả lưu `screening_results` (`models.py:336`), run ở `screening_runs` (`models.py:319`), công bố qua `published_screenings` (`models.py:347`).

## Snapshot (`service/snapshots.py:64`, `service/quant/snapshot_selection.py:7`)
- Chọn tối đa TOP_N = 300 mã theo thanh khoản (`snapshot_selection.py:7-10`), dựng baseline cho từng mã (`snapshots.py:33` `cached_baseline`), lưu `market_snapshots` (`models.py:296`) và con trỏ công bố `published_snapshots` (`models.py:313`).
- Snapshot là đầu vào bắt buộc của luồng phân tích (xem `analysis-flow.md`).

## Công bố và quota đọc
- FE đọc qua `GET /screenings/latest`, `/board`, `/results`, `/symbols/{symbol}` (`service/api.py:358-447`).
- Đọc kết quả bị trừ quota theo gói: `service/screening_access.py` (`require_access:33`, `consume_view:64`, `quota_status:50`), ghi nhận ở `screening_usages` (`models.py:354`). Hết quota trả mã SCREENING_QUOTA_EXCEEDED.
