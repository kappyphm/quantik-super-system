# Quy trình deploy

1. Merge PR release vào main (Khánh hoặc Long duyệt).
2. Chạy workflow Deploy (workflow_dispatch) trên GitHub Actions, hoặc infra/deploy.sh trên VPS.
3. Secrets cần có trên GitHub: VPS_HOST, VPS_USER, VPS_SSH_KEY.
4. Trên VPS: pull main, docker compose build, up -d, kiểm tra /health qua domain công khai.
