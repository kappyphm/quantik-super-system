# Mô hình dữ liệu BE cũ (`service/models.py`, 551 dòng, 40+ bảng)

## Miền tài khoản/gói (identity)
`accounts` (:16), `demo_codes` (:39), `refresh_sessions` (:51), `used_refresh_tokens` (:63), `login_throttles` (:69), `audit_events` (:77), `oauth_flows` (:86), `plan_versions` (:363), `purchase_orders` (:383), `purchase_intents` (:404), `bank_payments` (:411), `subscriptions` (:431), `quota_refunds` (:445), `quota_buckets` (:98), `usage_ledger` (:190).

## Miền dữ liệu thị trường (dùng chung, gây chồng chéo)
`history_revisions` (:217) lưu lịch sử giá thô, `universe_versions` (:227), `data_manifests` (:235), `market_revision_clock` (:248), `provider_gates` (:254), `provider_calls` (:260). Đây là kho tiền xử lý chung của cả quét và phân tích; `history_revisions` là bảng lớn nhất DB.

## Miền mô hình/snapshot (dùng chung)
`model_versions` (:267), `published_models` (:281), `component_results` (:287), `market_snapshots` (:296), `published_snapshots` (:313).

## Miền quét lọc
`screening_runs` (:319), `screening_results` (:336), `published_screenings` (:347), `screening_usages` (:354).

## Miền phân tích
`analysis_reports` (:209), `jobs` (:118), `job_attempts` (:144), `inbox` (:155), `dependency_requests` (:162), `dependency_waiters` (:175), `reservations` (:181), `outbox` (:200).

## Miền vận hành
`runtime_config_versions` (:457), `active_runtime_configs` (:466), `scheduler_cursors` (:472), `scheduled_tasks` (:480), `scheduled_lanes` (:503), `process_heartbeats` (:510), `integration_configs` (:521).

## Miền danh mục
`portfolios` (:536), `portfolio_positions` (:544).

## Bảng dùng chung gây chồng chéo
Nhóm dữ liệu thị trường + mô hình/snapshot được cả 2 luồng đọc ghi: quét ghi manifest/snapshot, phân tích đọc snapshot và baseline. Đây là điểm phải cắt khi tách 2 hệ: hệ mới không lưu giá, không snapshot dùng chung.
