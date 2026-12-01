# Chạy local

1. Sao chép infra/.env.example thành infra/.env và điền giá trị.
2. Chạy: docker compose -f infra/docker-compose.yml --env-file infra/.env up --build
3. Kiểm tra: curl http://localhost:8080/api/identity/health (tương tự screening, analysis); mở http://localhost:8080/ cho web.
4. Dừng: docker compose -f infra/docker-compose.yml down
