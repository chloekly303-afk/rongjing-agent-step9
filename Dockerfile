# syntax=docker/dockerfile:1
# 融境智航 · 单容器部署（FastAPI + 静态前端 + 本地文件存储）
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PIP_NO_CACHE_DIR=1 \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# 只复制运行所需源码；测试、文档、.venv 与真实线索/记忆文件由 .dockerignore 排除。
COPY backend ./backend
COPY frontend ./frontend

# 非 root 运行，并确保数据卷目录可写；部署时把 /app/backend/data 挂载到持久卷。
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/backend/data/uploads \
    && chown -R appuser:appuser /app/backend/data \
    && chmod -R u+rwX /app/backend/data

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"

# 默认使用平台注入的 PORT；没有 PORT 时回退 8000。只运行 1 个 worker（内存记忆为进程内状态）。
CMD ["sh", "-c", "python -m uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
