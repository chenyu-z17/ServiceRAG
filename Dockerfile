# ServiceRAG FastAPI 后端镜像
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

# 构建时使用的 PyPI 镜像源，可通过 docker compose build --build-arg 覆盖
ARG UV_DEFAULT_INDEX=https://pypi.org/simple

# 使用字节码缓存，复制虚拟环境文件，日志实时输出
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 1. 导出锁定依赖并通过指定 PyPI 镜像安装
# uv.lock 中的文件地址固定指向官方 PyPI，直接 uv sync 无法切换镜像源
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --no-emit-project --no-hashes -o /tmp/requirements.txt \
    && uv venv /app/.venv \
    && UV_DEFAULT_INDEX="${UV_DEFAULT_INDEX}" uv pip install \
        --python /app/.venv/bin/python \
        -r /tmp/requirements.txt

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
