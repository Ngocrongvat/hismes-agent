# Hismes Agent — multi-stage build, lõi zero-dependency (stdlib).

# ── Stage 1: builder — dựng wheel ──
FROM python:3.11-slim AS builder
WORKDIR /build
RUN pip install --no-cache-dir build hatchling
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m build --wheel --outdir /dist

# ── Stage 2: runtime — chỉ cài wheel, ảnh gọn ──
FROM python:3.11-slim AS runtime
WORKDIR /app
RUN useradd -m -u 1000 hismes

COPY --from=builder /dist/*.whl /tmp/
RUN pip install --no-cache-dir /tmp/*.whl && rm -rf /tmp/*.whl

# Skills + plugins đóng gói sẵn (đọc lúc runtime từ cwd)
COPY skills ./skills
COPY plugins ./plugins

ENV HISMES_DATA_DIR=/data \
    HISMES_HOST=0.0.0.0 \
    PYTHONUNBUFFERED=1
RUN mkdir -p /data && chown hismes:hismes /data
VOLUME ["/data"]
USER hismes

EXPOSE 8800
# Mặc định mở web dashboard; override command để chạy gateway/REPL.
CMD ["python", "-m", "hismes.web.server", "8800"]
