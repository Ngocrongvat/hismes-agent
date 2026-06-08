---
name: debug-performance
description: Chẩn đoán và sửa nút thắt hiệu năng
---
1. Đo trước khi đoán (traces, span time).
2. Tìm hotspot: vòng lặp, I/O, N+1.
3. Tối ưu độ phức tạp trước vi tối ưu.
4. Thêm cache/batch khi hợp lý.
5. Đo lại; xác nhận không hồi quy.
