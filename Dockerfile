FROM python:3.14-slim
# 你的 pytest 输出显示是 Python 3.14.7，所以这里用 3.14；也可以看一下 .python-version

# TODO 1: 装 uv（用上面那句官方写法）
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
WORKDIR /app

# TODO 2: 先只复制 pyproject.toml 和 uv.lock
COPY pyproject.toml uv.lock ./
# TODO 3: RUN 装依赖
RUN uv sync --frozen --no-dev --no-install-project
# TODO 4: 再复制全部代码（COPY . .）
COPY . ./
# TODO 5: CMD 启动 uvicorn，监听 8000 端口
ENV PATH="/app/.venv/bin:$PATH"
# 代码在 src/text_based/，--no-install-project 没把它装进虚拟环境，所以显式加到搜索路径
ENV PYTHONPATH=/app/src
ENV PYTHONUNBUFFERED=1

RUN useradd --create-home appuser
USER appuser

CMD ["uvicorn", "text_based.main:app", "--host", "0.0.0.0", "--port", "8000"]