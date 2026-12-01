# Deploy VPS

## Chuẩn bị

- VPS: `root@103.90.225.237`, thư mục ứng dụng `/opt/quantik-super`, khoá SSH do người vận hành giữ.
- Repo clone tại `/opt/quantik-super`, file `infra/.env` và thư mục `infra/secrets/` đặt trên VPS, không commit vào git.
- Chứng chỉ TLS cho `quantik.io.vn` cấp bằng certbot (webroot), đặt tại `/etc/letsencrypt/live/quantik.io.vn/`. Gateway production đọc chứng chỉ qua mount read-only trong `infra/docker-compose.prod.yml`.

## Deploy

Chạy từ máy người vận hành:

```
DEPLOY_KEY=<đường dẫn khoá SSH> infra/deploy.sh --dry-run main   # xem trước các lệnh
DEPLOY_KEY=<đường dẫn khoá SSH> infra/deploy.sh main             # deploy thật
```

Script thực hiện: tạo thư mục backup theo thời gian, ghi ref hiện tại, dump 3 database (identity, screening, analysis) bằng `pg_dump`, checkout ref yêu cầu, build và khởi động stack production (`infra/docker-compose.yml` + `infra/docker-compose.prod.yml`), restart gateway, chờ `/health/ready` của 3 service qua gateway.

## Kiểm chứng sau deploy

- `curl https://quantik.io.vn/api/identity/health/ready`
- `curl https://quantik.io.vn/api/screening/health/ready`
- `curl https://quantik.io.vn/api/analysis/health/ready`
- Mở `https://quantik.io.vn/` và chạy thử 1 phiên screening + 1 phân tích theo yêu cầu qua giao diện.

## Rollback

Ref trước deploy nằm tại `/opt/quantik-super/backups/<thời gian>/previous-ref.txt`, kèm 3 file dump cùng thư mục.

```
cd /opt/quantik-super
git checkout $(cat backups/<thời gian>/previous-ref.txt)
docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml --env-file infra/.env up -d --build
docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml --env-file infra/.env restart gateway
```

Khôi phục dữ liệu khi cần: `docker compose ... exec -T <service>-db psql -U postgres <db> < backups/<thời gian>/<db>.sql`.
