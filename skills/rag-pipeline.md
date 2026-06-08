---
name: rag-pipeline
description: Xây pipeline RAG truy hồi-tăng-cường
---
1. ingest_file/ingest_text tài liệu → chunk vào memory.
2. Chọn kích thước/overlap chunk hợp ngữ cảnh.
3. Truy hồi hybrid (FTS5 + semantic) theo câu hỏi.
4. Ghép ngữ cảnh vào prompt; trích nguồn.
5. Đánh giá độ chính xác; điều chỉnh top-k.
