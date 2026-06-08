---
name: sql-optimize
description: Tối ưu một truy vấn SQL chậm
---
1. Hiểu truy vấn và schema; xác định bảng/điều kiện chính.
2. Kiểm index trên cột lọc/join/sắp xếp.
3. Tránh SELECT *, hàm trên cột index, subquery lặp.
4. Thử sqlite_query với dữ liệu mẫu để so sánh kế hoạch.
5. Đo lại; ghi rõ thay đổi và lý do.
