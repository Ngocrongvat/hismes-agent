---
name: secrets-audit
description: Rà soát rò rỉ bí mật trong code
---
1. grep mẫu key/token/password/secret.
2. Kiểm lịch sử git và file cấu hình.
3. Xác nhận bí mật ngoài mã (secret resolver).
4. Thu hồi và xoay vòng bí mật đã lộ.
5. Thêm rào chặn (pre-commit, .gitignore).
