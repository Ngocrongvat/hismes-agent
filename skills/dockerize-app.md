---
name: dockerize-app
description: Đóng gói ứng dụng bằng Docker
---
1. Base image gọn, phiên bản cố định.
2. Multi-stage: build → runtime tối thiểu.
3. Chạy non-root, khai báo VOLUME/EXPOSE.
4. dockerfile_lint kiểm best practice.
5. Kiểm image chạy sạch + kích thước hợp lý.
