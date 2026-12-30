# ServiceRAG FastAPI 后端镜像
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

# 使用字节码缓存，复制虚拟环境文件，日志实时输出
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 1. 先安装运行依赖，利用构建缓存，不安装项目自身
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# 2. 复制后端代码与运维脚本
COPY app ./app
COPY scripts ./scripts

# 3. 使用虚拟环境启动，避免容器运行时再解析依赖
ENV PATH="/app/.venv/bin:$PATH"
RUN mkdir -p /app/logs /app/data

EXPOSE 8000

# 4. 通过应用健康检查接口判断容器状态
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

# 5. 启动 FastAPI 服务；host、port、reload 由 Compose 环境变量控制
CMD ["python", "-m", "app"]
