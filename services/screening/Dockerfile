FROM python:3.14-slim
WORKDIR /app
ARG QUANTIK_CODE_VERSION=unknown
ENV QUANTIK_CODE_VERSION=$QUANTIK_CODE_VERSION
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
COPY src ./src
COPY app ./app
RUN uv sync --frozen --no-dev
EXPOSE 8000
CMD ["uv", "run", "--no-dev", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
