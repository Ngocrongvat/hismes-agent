---
name: dependency-upgrade
description: Nâng cấp phụ thuộc an toàn
---
1. Liệt kê phụ thuộc và phiên bản hiện tại.
2. Đọc changelog/breaking (semver_compare).
3. Nâng từng nhóm nhỏ; chạy test mỗi bước.
4. Sửa API đã đổi; soát deprecation.
5. Khóa phiên bản và ghi chú.
