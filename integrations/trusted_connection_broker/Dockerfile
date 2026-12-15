FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-runtime.txt ./requirements-runtime.txt
RUN python -m pip install --no-cache-dir --disable-pip-version-check --requirement requirements-runtime.txt
COPY integrations ./integrations
COPY config ./config
EXPOSE 8002
USER 10001:10001
CMD ["uvicorn", "integrations.trusted_connection_broker.app:create_app_from_environment", "--factory", "--host", "0.0.0.0", "--port", "8002"]
