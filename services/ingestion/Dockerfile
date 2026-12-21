# Ingestion image (AD-23). Build context is the repository root: docker build -f services/ingestion/Dockerfile .

# AD-14: the descriptor set is a build output, never versioned.
FROM bufbuild/buf:1.76.0 AS proto
WORKDIR /contracts
COPY contracts/buf.yaml ./
COPY contracts/proto ./proto
RUN ["buf", "build", "-o", "/rapadura.binpb"]

FROM ghcr.io/astral-sh/uv:0.13.15 AS uv

FROM python:3.15-slim AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
# Same relative layout as the repository: uv.lock points at ../../contracts/python.
WORKDIR /app/services/ingestion
COPY contracts/python /app/contracts/python
COPY services/ingestion/pyproject.toml services/ingestion/uv.lock ./
RUN uv sync --locked --no-dev --no-editable --no-install-project
COPY services/ingestion/src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.15-slim
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin rapadura
COPY --from=build /app/services/ingestion/.venv /app/services/ingestion/.venv
COPY --from=proto /rapadura.binpb /app/rapadura.binpb
ENV PATH=/app/services/ingestion/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    RAPADURA_DESCRIPTOR_SET=/app/rapadura.binpb
USER 10001
ENTRYPOINT ["python", "-m", "rapadura_ingestion"]
