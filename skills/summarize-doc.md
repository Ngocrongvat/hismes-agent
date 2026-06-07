---
name: summarize-doc
description: Tóm tắt một tài liệu dài có cấu trúc
---
1. ingest_file tài liệu vào memory (chia chunk).
2. Đọc theo phần; rút ý chính mỗi phần (summarize_extractive).
3. Gom thành dàn ý 3 mức: tổng quan → ý chính → chi tiết.
4. Nêu thuật ngữ, số liệu, kết luận quan trọng.
5. Lưu bản tóm tắt vào memory bằng remember.
