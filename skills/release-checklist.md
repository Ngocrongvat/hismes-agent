---
name: release-checklist
description: Quy trình phát hành một phiên bản
---
1. Chạy toàn bộ test (xanh) và lint.
2. semver_bump cập nhật version; cập nhật CHANGELOG.
3. Build artifact; kiểm cài đặt sạch trong môi trường mới.
4. Tag git + ghi chú phát hành.
5. Theo dõi sau phát hành; chuẩn bị rollback nếu cần.
