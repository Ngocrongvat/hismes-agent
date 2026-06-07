---
name: api-integration
description: Tích hợp một REST API bên thứ ba
---
1. Đọc tài liệu API: endpoint, auth, rate limit (browser_fetch).
2. Lưu khóa qua secret resolver (không hard-code).
3. Thử một request nhỏ; kiểm mã trạng thái và schema trả về.
4. Bọc retry/backoff cho lỗi tạm thời; xử lý phân trang.
5. Viết test với phản hồi giả; ghi chú giới hạn.
