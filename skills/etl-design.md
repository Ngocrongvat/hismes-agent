---
name: etl-design
description: Thiết kế pipeline ETL
---
1. Xác định nguồn, đích, tần suất.
2. Trích xuất + xử lý lỗi nguồn.
3. Biến đổi: làm sạch, chuẩn hóa, gộp.
4. Tải idempotent; theo dõi chất lượng.
5. Lập lịch (cron) + cảnh báo.
