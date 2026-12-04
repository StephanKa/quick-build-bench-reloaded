FROM python:3.15-slim

COPY --from=ghcr.io/astral-sh/uv:0.6.14 /uv /uvx /bin/
WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

COPY pyproject.toml uv.lock ./
COPY src ./src
RUN uv sync --frozen --no-dev

COPY compilers.toml ./
COPY docker ./docker

EXPOSE 4000
CMD ["uv", "run", "--frozen", "gunicorn", "--bind", "0.0.0.0:4000", "--workers", "1", "--threads", "4", "quickbench:create_app()"]
