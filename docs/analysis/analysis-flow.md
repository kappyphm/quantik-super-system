# Luồng phân tích chuyên sâu hiện tại

## Ràng buộc snapshot (`service/analysis_worker.py:40-103`)
- Job phân tích chỉ chạy trên mã thuộc snapshot đã công bố: `resolve_inputs` lấy `market_snapshot` từ con trỏ `published_snapshots` (`analysis_worker.py:46-52`), mã ngoài snapshot bị từ chối SYMBOL_SNAPSHOT_INELIGIBLE (`analysis_worker.py:72`), snapshot chưa sẵn sàng trả SNAPSHOT_NOT_READY (`:51,65`).
- Job ghim phiên bản: data_manifest, market_snapshot, model (`analysis_worker.py:103`).

## Pipeline dùng chung
- Dùng chung dữ liệu tiền xử lý với hệ quét: `history_revisions`, `data_manifests`, `market_snapshots`, `component_results`, `model_versions` (xem `data-model.md`).
- Baseline từng mã được tính trong lúc dựng snapshot và cache theo khoá (`service/snapshots.py:33` `cached_baseline`).
- Báo cáo lắp ráp qua `finalize_member` (`service/quant/assembly.py`, gọi tại `analysis_worker.py:22`) và `assemble_report` (`service/report_assembly.py`, gọi tại `analysis_worker.py:27`), lưu `analysis_reports` (`models.py:209`).

## Hàng đợi và phụ thuộc
- Job qua bảng `jobs`/`job_attempts` (`models.py:118,144`); khi thiếu snapshot, job đăng ký chờ qua `dependency_requests`/`dependency_waiters` (`analysis_worker.py:113-118`) và được đánh thức khi snapshot sẵn sàng (`wake_waiters:236`).

## Quota
- Quota phân tích theo gói: `quota_buckets` (`models.py:98`), `service/daily_limits.py:37-43` ghi `daily_created` và `analysis_quota` của gói; hoàn quota qua `quota_refunds` (`models.py:445`); sổ sử dụng `usage_ledger` (`models.py:190`).
- FE tra cứu qua `GET /analyses/options`, `GET /analyses/previous-session` (`service/api.py:301-306`).

## Điểm bỏ theo thiết kế mới
- Bỏ ràng buộc snapshot: mọi mã đều phân tích được theo yêu cầu.
- Bỏ pipeline tiền xử lý chung và baseline cache theo snapshot: cào lại dữ liệu mã từ đầu mỗi yêu cầu.
- Thay hàng đợi phụ thuộc snapshot bằng single-flight theo mã + cache kết quả 20-30 phút.
- Giữ: lưu báo cáo phân tích để xem lại; xoá dữ liệu tính toán trung gian sau khi xong.
