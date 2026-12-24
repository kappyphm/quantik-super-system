# Chạy local

## Khởi động

1. Sao chép `infra/.env.example` thành `infra/.env` và điền giá trị. PayOS để trống thì identity chạy chế độ stub (endpoint tạo link thanh toán trả `payos_not_configured`).
2. Chạy: `docker compose -f infra/docker-compose.yml --env-file infra/.env up --build`
3. Kiểm tra qua gateway:
   - `curl http://localhost:8080/api/identity/health/ready`
   - `curl http://localhost:8080/api/screening/health/ready`
   - `curl http://localhost:8080/api/analysis/health/ready`
   - Mở `http://localhost:8080/` cho web.
4. Kiểm thử toàn trình qua gateway: `infra/smoke.sh http://localhost:8080` (health của 3 service, đăng nhập demo, gói/đơn, screening mới nhất, 1 job phân tích). Thoát mã 2 nghĩa là DNSE từ chối khoá hiện tại (`VNSTOCK_AUTH_FAILED`): gia hạn khoá DNSE hoặc chạy lại xác thực vnstock rồi chạy lại smoke.
5. Dừng: `docker compose -f infra/docker-compose.yml down`

## Lưu ý vận hành

- Sau khi recreate container service, chạy `docker compose -f infra/docker-compose.yml --env-file infra/.env restart gateway` để nginx phân giải lại địa chỉ container.
- `/health` và `/health/live` chỉ kiểm tra tiến trình sống. `/health/ready` kiểm tra kết nối DB (analysis kiểm tra thêm Redis) và trả 503 khi chưa sẵn sàng.
- Log của 3 service là JSON một dòng trên stdout, kèm `request_id`.
- Giới hạn tần suất đặt ở gateway (`infra/nginx.conf`, ADR 0007): 10 request/giây mỗi địa chỉ khách, dồn tối đa 200, `/health*` được miễn. Quá hạn trả 429 với mã `RATE_LIMITED`. Gateway lấy địa chỉ khách từ `X-Real-IP` do nginx trên host đặt, nên file `infra/host-nginx-quantik.conf` phải được cài đúng trên VPS.
- Môi trường `production` (`QUANTIK_ENVIRONMENT=production`) thiếu biến bắt buộc (database URL, internal token, khoá JWT, identity URL, Redis URL) sẽ dừng ngay khi khởi động.

## Chạy test

Mỗi service có venv riêng:

```
cd services/identity && .venv/bin/python -m pytest tests/ -q
cd services/screening && .venv/bin/python -m pytest tests/ -q
cd services/analysis && .venv/bin/python -m pytest tests/ -q
```
