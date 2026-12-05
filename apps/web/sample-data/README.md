# Dữ liệu mẫu

JSON do chính engine sinh ra từ dữ liệu giá tổng hợp, seed cố định (`20261204`), phiên `2026-12-04`. Chạy lại cho kết quả giống từng byte.

| File | Nội dung | Engine |
|---|---|---|
| `screening-AM.json`, `screening-PM.json` | `ScreeningRun` (slot AM `PROVISIONAL_DAILY`, PM `COMPLETED_DAILY`), 60 mã trên HOSE/HNX/UPCOM, gồm mã bị loại | `quantik_screening.pipeline.run_screening` |
| `analysis.json` | `options` và `reports` (FPT, VCB, HPG, MWG, SSI, SHS, ABC) | `quantik_analysis.analyze` |
| `derivatives.json` | `futures` (VN30F1M/F2M: giá trị hợp lý, basis, band, spread lịch), `cw_screen` (10 CW), `smile` (SVI của FPT) | `quantik_analysis.derivatives` |
| `plans.json` | Gói Free và QuanTik Pro | không qua engine |
| `manifest.json` | Seed, phiên, run_id | |

Mỗi mã dùng cùng một chuỗi OHLCV (900 phiên) cho screening PM và analysis, nên giá đóng cửa và điểm khớp nhau giữa các màn; screening AM chỉ khác ở phiên cuối tạm tính.

Giá, ký hiệu mã và xếp hạng là tổng hợp, không phản ánh thị trường hay doanh nghiệp thật.

## Sinh lại

```bash
cd services/analysis && uv run --with-editable ../screening python ../../apps/web/sample-data/generate.py
```

Script `generate.py` import `services/screening/tests/synth.py` và `services/analysis/tests/engine_synth.py` qua `sys.path`; không cần mạng.

## Gói

Nguồn: `quantik---design/docs/LAUNCH-OFFER-PRODUCTION.md` và `frontend/src/lib/api/contracts.ts` (production quantik.io.vn, 2026-10-19).

- QuanTik Pro: 149.000 VND/30 ngày (giá niêm yết 229.000), 20 lượt/ngày, 1 yêu cầu đồng thời, plan id `62f64ccf-6ef4-47b7-9627-0b7f1acc9dee`.
- Free: cấp một lần khi đăng ký, 30 ngày, 5 lượt/ngày, 1 yêu cầu đồng thời, không mở bán. Tài liệu không nêu id gói Free nên dùng `free`.
- Quota quét lọc theo gói chưa có trong nguồn nên để `null`.
