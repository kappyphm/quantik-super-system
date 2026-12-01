# Kế hoạch Ngày 1 — Nền móng (Release 0.1)

## Việc và thứ tự
1. Khung 3 service Python (FastAPI): app factory, /health, cấu hình qua env, Dockerfile, test khói.
2. Identity: mô hình gói/quota dạng stub, giao diện thanh toán PayOS (chưa cài đặt).
3. Screening: stub lịch chạy AM/PM, endpoint board.
4. Analysis: Redis cache + khoá single-flight dạng stub, endpoint tạo job.
5. Web Next.js: cấu trúc route theo docs/ui-reference, API client stub.
6. Contracts: OpenAPI stub cho 3 service.
7. Infra: compose (3 Postgres, Redis, 3 service, web, Nginx), .env.example.
8. CI/CD: GitHub Actions CI; deploy thủ công qua workflow_dispatch + SSH.
9. Runbook: hướng dẫn chạy local và quy trình deploy.

## Tiêu chí hoàn thành
- docker compose up chạy được; /health của 3 service trả ok qua cổng Nginx.
- Web tải được trang chủ qua cổng.
- Test khói của 3 service xanh; CI xanh.
