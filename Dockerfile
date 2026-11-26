# Image commune aux services MQTT, OPC UA et Edge.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN python -m pip install --no-cache-dir '.[opcua]' \
    && mkdir -p /app/logs /app/data \
    && chown -R 65532:65532 /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 LOG_LEVEL=INFO LOG_DIR=/app/logs DATA_DIR=/app/data LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
USER 65532:65532
