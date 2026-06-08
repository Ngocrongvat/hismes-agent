---
name: go-concurrency
description: Lập trình đồng thời trong Go
---
1. Mô hình bằng goroutine + channel.
2. Tránh data race (go test -race).
3. Dùng context để hủy/timeout.
4. Giới hạn song song bằng worker pool.
5. Kiểm deadlock và rò goroutine.
