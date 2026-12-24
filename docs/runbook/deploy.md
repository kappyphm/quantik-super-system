# Deploy VPS

## Chuẩn bị

- VPS: `root@103.90.225.237`, thư mục ứng dụng `/opt/quantik-super`, khoá SSH do người vận hành giữ.
- Repo clone tại `/opt/quantik-super`, file `infra/.env` và thư mục `infra/secrets/` đặt trên VPS, không commit vào git.
- TLS kết thúc tại nginx trên host VPS: cài `infra/host-nginx-quantik.conf` thành `/etc/nginx/sites-available/quantik` (symlink vào `sites-enabled`), chứng chỉ certbot tại `/etc/letsencrypt/live/quantik.io.vn/`, gia hạn bằng `certbot renew` (webroot `/var/www/html`). Gateway container chỉ bind `127.0.0.1:8080` và nhận traffic từ nginx host.

## Deploy tự động

Push vào `develop` chạy `.github/workflows/deploy.yml`:
1. Chạy toàn bộ CI. CI đỏ thì không deploy.
2. `infra/backup-databases.sh` chạy trên VPS: nén mã nguồn, chờ phiên quét đang chạy hoặc sắp chạy (11:30, 15:00 ngày làm việc) kết thúc, tối đa 60 phút, dump 3 database và kiểm tra bản dump đầy đủ. Lỗi ở bất kỳ bước nào thì dừng, VPS giữ nguyên bản đang chạy.
3. Đồng bộ mã, build, chờ `/health/ready`, kiểm tra trang công khai. Lỗi sau khi đã đồng bộ thì khôi phục mã nguồn trước đó.

Bản sao lưu nằm trên cùng VPS nên không bảo vệ được khi mất máy.

## Deploy bằng tay

Chạy từ máy người vận hành khi GitHub Actions không dùng được. Đường này không chờ CI:

```
DEPLOY_KEY=<đường dẫn khoá SSH> infra/deploy.sh --dry-run develop   # xem trước các lệnh
DEPLOY_KEY=<đường dẫn khoá SSH> infra/deploy.sh develop             # deploy thật
```

Script thực hiện: tạo thư mục backup theo thời gian, ghi ref hiện tại, sao lưu bằng `infra/backup-databases.sh`, checkout ref yêu cầu, build và khởi động stack production (`infra/docker-compose.yml` + `infra/docker-compose.prod.yml`), restart gateway, chờ `/health/ready` của 3 service qua gateway.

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
