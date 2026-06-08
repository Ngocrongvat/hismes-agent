---
name: security-review
description: Rà soát bảo mật một thay đổi code
---
1. Tìm secret lộ (grep key/token/password) và input chưa kiểm.
2. Kiểm injection: SQL, command, path traversal, XSS.
3. Soát xác thực/phân quyền và xử lý lỗi rò rỉ thông tin.
4. Kiểm crypto: thuật toán yếu, random không an toàn.
5. Đề xuất khắc phục + test tái hiện.
