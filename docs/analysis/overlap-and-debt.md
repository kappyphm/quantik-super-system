# Chồng chéo và nợ kỹ thuật

## Chồng chéo screening/analysis
- Analysis phụ thuộc screening: `analysis_worker.py:14-23` import QuantConfig, SNAPSHOT_POLICY, `finalize_member`; chỉ phân tích mã trong snapshot.
- Screening phụ thuộc quant: `service/screening.py` dùng `quant/screening.py` và `RegimeAdjustment` từ `quant/screening_legacy.py` (1.079 dòng).
- Dữ liệu chung: `history_revisions`, `data_manifests`, `market_snapshots`, `component_results`, `model_versions` (xem `data-model.md`).
- FE: screener truyền target_session sang quant-request; FE tính lại điểm radar/diễn giải (`quant-radar-scoring.ts`, `quant-interpretation.ts`) trùng logic BE (`quant/scoring.py`, `quant/radar.py`, `quant/commentary.py`).

## Code chết, lặp, mock (audit 2026-12-01)
- Bỏ: 5 component chết (industry-watchlist, quant-model-visual, quant-plots, quant-simple-report, sample-chart), glossary legacy 1.107 dòng, tools/preview, mock 2 tầng (`backend/mock` 460K + `lib/mock-data.ts`), test kiểm tra dữ liệu mẫu.
- Lặp: khoảng 15 component trình bày báo cáo quant, định dạng số tự chế ở 11 file, polling rải 8 file, 5 file tính toán portfolio ở client.
- God module: `quant/engines.py` 1.806 dòng, `quant/screening_legacy.py` 1.079 dòng, `models.py` 551 dòng 40+ bảng.
- Mock còn tồn: dashboard, charts, shell, phái sinh tĩnh. Screener/Quant/Portfolio dùng API thật.

## Quyết định cho hệ mới
- Screening service: viết lại theo miền từ logic chấm điểm hiện có, không mang nguyên khối screening_legacy; không lưu giá; chỉ lưu kết quả theo run_id.
- Analysis service: viết mới theo cơ chế on-demand; bỏ ràng buộc snapshot, bỏ baseline cache; giữ mô hình báo cáo.
- Identity service: mang nguyên chính sách gói/giá/quota/ledger; thay SePay/VietQR bằng PayOS.
- Web: giữ giao diện, đóng băng trang chủ; bỏ code chết và mock 2 tầng; logic chấm điểm chỉ ở backend.
