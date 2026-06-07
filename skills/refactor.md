---
name: refactor
description: Tái cấu trúc code an toàn mà không đổi hành vi
---
1. Đảm bảo có test xanh trước khi sửa.
2. Xác định "mùi" code: lặp lại, hàm dài, ghép chặt.
3. Sửa từng bước nhỏ, chạy test sau mỗi bước.
4. Giữ public API ổn định; cập nhật chỗ gọi nếu cần.
5. Đo lại độ phức tạp/độ dài; cập nhật tài liệu.
