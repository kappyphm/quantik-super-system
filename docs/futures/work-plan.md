# Kế hoạch chia việc phòng phái sinh VN30F

Nhánh tính năng `feature/futures-desk` sinh từ develop; mỗi gói việc là 1 issue, 1 nhánh con, 1 PR vào nhánh tính năng. Mỗi agent giữ 1 gói tại một thời điểm.

## Cổng duyệt
G0. Hợp đồng `packages/contracts/futures.openapi.yaml` được Khánh hoặc Long duyệt qua PR riêng. Chưa qua G0 thì không gói nào bắt đầu code.

## Gói việc
| Gói | Agent | Phụ thuộc | Tiêu chí chấp nhận |
|---|---|---|---|
| F1 Nguồn dữ liệu | data | G0 | Lấy nến OHLCV 5 phút và 1 ngày cho hợp đồng VN30F cụ thể và VN30; xác định F1M theo lịch đáo hạn; không ghi giá vào DB; test với dữ liệu ghi sẵn. |
| F2 Engine ORB | quant | G0 | Hàm thuần nhận nến, trả lệnh theo `docs/futures/spec.md`; tái lập đúng `trades_ORB15_opp_slip1.csv` của nghiên cứu; test đơn vị cho biên, ATC, 14:15, ngày thiếu nến. |
| F3 Giám sát edge | quant | F2 | Tính kỳ vọng và t Newey-West 250 phiên; chuyển `active`/`paused` theo spec; test ngưỡng. |
| F4 Khung service | backend | G0 | `services/futures` Python, DB riêng, endpoint đúng hợp đồng, kiểm tra quyền Pro qua identity; test hợp đồng tự động so với OpenAPI. |
| F5 Tín hiệu trong phiên | backend | F1, F2, F3, F4 | `/signals/today` cập nhật mỗi nến 5 phút trong giờ giao dịch; trạng thái đúng enum. |
| F6 Backtest | backend | F1, F2, F4 | `/backtests` bất đồng bộ, lưu kết quả theo run_id, xoá dữ liệu tính toán sau khi xong, trừ quota qua identity. |
| F7 Giao diện | web | G0 (dùng mock theo hợp đồng), F5, F6 | Màn hình Pro-gated: báo giá, basis, tín hiệu ORB, trạng thái edge, backtest; không có chữ giữ chỗ hay bình luận thiết kế. |
| F8 Kiểm chứng toàn trình | qa | F5, F6, F7 | Qua domain công khai, proxy FE và đăng nhập tài khoản Pro thật; tài khoản không Pro nhận 403. |

## Thứ tự chạy song song
- Sau G0: F1, F2, F4, F7 chạy song song (4 agent).
- Sau F2: F3.
- Sau F1–F4: F5 và F6 song song.
- Cuối: F8, rồi PR nhánh tính năng vào develop.
