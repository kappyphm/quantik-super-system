# Thẩm định chiến lược futures VN30F1M theo quy trình nhiều bàn nghiên cứu

Nghiên cứu, không phải khuyến nghị đầu tư. Mọi kết quả là mô phỏng trên dữ liệu lịch sử.

## Tổ chức
- Tổng hợp tài liệu: `out/literature.md` (giả thuyết, nguồn, quy trình kiểm định, công thức sizing).
- Bàn A, giao dịch trong phiên: `desks/intraday/` (vùng nhiễu, bộ lọc ORB, động lượng thị trường trong phiên, ORB phiên chiều, xác nhận bằng chỉ số).
- Bàn B, thoát lệnh và quy mô vị thế: `desks/risk/` (cắt lỗ dời ATR, VWAP, chia khối lượng theo độ rộng biên, mục tiêu biến động, Kelly, độ trễ, chi phí, quy tắc tạm dừng).
- Bàn C, cấu trúc và qua đêm: `desks/structural/` (qua đêm, dẫn dắt futures–chỉ số, carry, lịch, ngày cực đoan).
- Ủy ban rủi ro: `desks/committee/` (`VERDICT.md`, `strategy_cards.json`).
- Quy trình bắt buộc: `PROTOCOL.md`. Harness dùng chung: `lib/core.py`, mốc so sánh `lib/baseline.py`.

## Dữ liệu
- API chart công khai của DNSE, tải bằng `lib/fetch.py` vào `data/` (không có trong repo). Không lưu dữ liệu giá trong repo.
- `out/trials/*.csv` là chuỗi lãi lỗ theo ngày (điểm, một hợp đồng) của từng biến thể đã thử; `out/trials.jsonl` là sổ thử nghiệm.

## Cửa sổ
| Cửa sổ | Khoảng thời gian | Vai trò |
|---|---|---|
| DEV | 2018-10 → 2024-06-30 | Các bàn chọn quy tắc và tham số |
| HOLDOUT | 2024-07-01 → 2026-12 | Chỉ ủy ban đánh giá, một lần |

## Năm cổng để gắn nhãn đã kiểm định
1. t Newey-West ≥ 3 trên DEV.
2. Deflated Sharpe ≥ 0,95 với số lần thử thật (88 lần thử, 32 cụm).
3. PBO (CSCV, 16 khối) < 0,2.
4. Sharpe ≥ 1,0 khi khớp trễ 5 phút và trượt 2 bước (người dùng theo dõi và tự đặt lệnh).
5. Holdout: Sharpe > 0, t ≥ 1,5, không dưới 40% Sharpe DEV.

## Kết luận
Không chiến lược nào qua đủ năm cổng. Họ phá biên mở cửa (ORB) là edge duy nhất đứng vững ngoài mẫu (ORB15 holdout Sharpe 1,58, t 2,52); các cải tiến tốt hơn trên DEV không chứng minh được tốt hơn ORB15 trên holdout. Chi tiết trong `desks/committee/VERDICT.md`. Nghiên cứu độc lập ở `research/2026-12-futures/` cho cùng kết luận trên cửa sổ ngoài mẫu 06–12/2026.
