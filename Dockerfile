# Hismes Agent — image gọn, lõi zero-dependency (stdlib).
FROM python:3.11-slim

WORKDIR /app

# Cài extras LLM (openai SDK không bắt buộc — provider dùng urllib; giữ slim).
# Copy mã nguồn.
COPY pyproject.toml README.md ./
COPY src ./src
COPY skills ./skills

# Cài gói (lõi không có dependency; build-backend hatchling).
RUN pip install --no-cache-dir . || pip install --no-cache-dir -e .

ENV HISMES_DATA_DIR=/data \
    HISMES_HOST=0.0.0.0 \
    PYTHONUNBUFFERED=1
VOLUME ["/data"]

# Mặc định mở web dashboard; đổi command để chạy gateway/REPL.
EXPOSE 8800
CMD ["python", "-m", "hismes.web.server", "8800"]
