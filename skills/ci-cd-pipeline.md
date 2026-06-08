---
name: ci-cd-pipeline
description: Thiết lập pipeline CI/CD
---
1. Stage: lint → test → build → deploy.
2. Chạy test trên nhiều runtime.
3. Build artifact tái lập (dockerfile_lint).
4. Deploy có cổng phê duyệt + rollback.
5. Thông báo kết quả và theo dõi.
