# Mô hình dữ liệu prototype (service/models.py, 44 bảng)

## Miền identity/billing (giữ, chuyển sang identity service)
accounts (15), demo_codes (39), refresh_sessions (51), used_refresh_tokens (63), login_throttles (69), audit_events (77), oauth_flows (86), plan_versions (363), purchase_orders (383), purchase_intents (404), bank_payments (411), subscriptions (431), quota_buckets (98), quota_refunds (445), usage_ledger (190), screening_usages (354).

## Miền job/phân tích (giữ khái niệm, viết lại ở analysis service)
jobs (118), job_attempts (144), inbox (155), dependency_requests (162), dependency_waiters (175), reservations (181), outbox (200), analysis_reports (209).

## Miền dữ liệu thị trường (bỏ lưu giá ở hệ mới)
history_revisions (217) — lịch sử giá thô lưu bền, BỎ ở hệ mới theo rule không lưu giá. universe_versions (227), data_manifests (235), market_revision_clock (248), provider_gates (254), provider_calls (260) — giữ khái niệm cổng gọi nhà cung cấp và manifest phiên, bỏ phần lưu payload giá.

## Miền snapshot/model (bỏ ở hệ mới)
model_versions (267), published_models (281), component_results (287), market_snapshots (296), published_snapshots (313). Hệ mới không có snapshot dùng chung; LightGBM nếu giữ thì huấn luyện trong analysis service, không qua snapshot.

## Miền quét lọc (giữ, thuộc screening service)
screening_runs (319), screening_results (336), published_screenings (347).

## Vận hành (giữ khái niệm)
runtime_config_versions (457), active_runtime_configs (466), scheduler_cursors (472), scheduled_tasks (480), scheduled_lanes (503), process_heartbeats (510), integration_configs (521).

## Danh mục
portfolios (536), portfolio_positions (544).

## Quan hệ chính
Subscription thuộc Account và PlanVersion; QuotaBucket thuộc Subscription theo ngày; Job thuộc Account, sinh AnalysisReport; ScreeningRun sinh nhiều ScreeningResult, PublishedScreening trỏ tới run theo slot; PurchaseOrder thuộc Account/PlanVersion, BankPayment khớp PurchaseOrder, grant sinh Subscription.
