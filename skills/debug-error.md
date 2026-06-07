---
name: debug-error
description: Quy trình gỡ một lỗi/exception trong code
---
1. Đọc thông điệp lỗi và stack trace; xác định file + dòng gốc.
2. Tái hiện lỗi bằng bước nhỏ nhất.
3. Đọc code quanh điểm lỗi; kiểm tra giả định về kiểu/giá trị.
4. Thêm log hoặc test thu hẹp nguyên nhân.
5. Sửa, chạy lại test, xác nhận hết lỗi và không gây hồi quy.
