---
name: blue-green-deploy
description: Triển khai blue-green không gián đoạn
---
1. Dựng môi trường green song song.
2. Smoke test trên green.
3. Chuyển traffic dần qua green.
4. Theo dõi lỗi; rollback nhanh.
5. Thu hồi blue khi ổn định.
