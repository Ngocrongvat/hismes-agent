---
name: triage-incident
description: Phân loại và xử lý một sự cố vận hành
---
1. Xác định phạm vi ảnh hưởng và mức nghiêm trọng.
2. Thu thập bằng chứng: log, traces, metric gần thời điểm lỗi.
3. Hình thành giả thuyết; kiểm chứng nhanh nhất trước.
4. Giảm thiểu (rollback/feature-flag) trước khi sửa gốc.
5. Ghi lại post-mortem: nguyên nhân, mốc thời gian, hành động ngăn tái diễn.
